# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["torch", "transformers", "peft", "accelerate", "pillow", "torchvision", "fastapi", "uvicorn"]
# ///
"""AIっぽい日本語を書き直す、手元だけで動く小さなWebアプリ。

    uv run app/server.py            → http://localhost:8765
    ADAPTER=checkpoints/run5 PORT=8765 uv run app/server.py

文章は外に送らない。モデルは Qwen/Qwen3.5-4B に、Adaption で育てたアダプターを重ねたもの。
"""
import json, os, pathlib, re, threading, time, unicodedata
import torch, uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from peft import PeftModel
from pydantic import BaseModel
from transformers import AutoModelForImageTextToText, AutoTokenizer, TextIteratorStreamer

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = "Qwen/Qwen3.5-4B"
ADAPTER = str(ROOT / os.environ.get("ADAPTER", "checkpoints/run5"))
INSTRUCTION = "次の文章を、意味・数字・固有名詞を変えずに、人が書いたような自然で簡潔な日本語に書き直してください。書き直した文章だけを出力してください。"
MAX_CHUNK = 500  # 学習データの入力は1段落ぶん（おおよそ150〜700字）。それに近い大きさに区切って渡す

tok = AutoTokenizer.from_pretrained(BASE)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
print("モデルを読み込んでいます…", flush=True)
# Adaption は画像も読める形で学習するので、同じ形で読み込む（文章専用の形だとアダプターが無視される）
model = PeftModel.from_pretrained(AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.float16).to(dev), ADAPTER).eval()
lock = threading.Lock()
print("準備ができました", flush=True)

def chunks(text):
    """空行で区切り、短いかたまりは次とまとめる。見出しは次の段落に付ける。"""
    blocks = [b.strip("\n") for b in re.split(r"\n\s*\n", text.strip()) if b.strip()]
    out, cur = [], ""
    for b in blocks:
        heading = bool(re.match(r"^\s*#{1,6}\s", b)) and "\n" not in b
        if cur and (heading or len(cur) + len(b) > MAX_CHUNK) and not re.match(r"^\s*#{1,6}\s[^\n]*$", cur):
            out.append(cur); cur = b
        else:
            cur = (cur + "\n\n" + b) if cur else b
    if cur: out.append(cur)
    return out

def norm(t): return unicodedata.normalize("NFKC", t)
NUM = re.compile(r"\d+(?:[.,]\d+)*")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9+\-.]{1,}|[ァ-ヴー]{4,}|「[^」]{2,20}」|『[^』]{2,30}』")
def check(src, dst):
    """数字と固有名詞らしい語が、書き直しで消えたり増えたりしていないかを見る（粗い見張り）。"""
    s, d = norm(src), norm(dst)
    ns, nd = [x.replace(",", "") for x in NUM.findall(s)], [x.replace(",", "") for x in NUM.findall(d)]
    names = [w for w in dict.fromkeys(NAME.findall(s)) if w.strip("「」『』") not in d]
    return {"lost_numbers": [x for x in dict.fromkeys(ns) if x not in nd],
            "new_numbers": [x for x in dict.fromkeys(nd) if x not in ns], "lost_names": names}

def stream(chunk, use_adapter):
    msgs = [{"role": "user", "content": INSTRUCTION + "\n\n" + chunk}]
    try: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, return_tensors="pt").to(dev)
    st = TextIteratorStreamer(tok, skip_prompt=True, skip_special_tokens=True)
    def run():
        with torch.no_grad():
            kw = dict(**ids, max_new_tokens=min(900, int(ids["input_ids"].shape[1] * 1.5) + 50), do_sample=False, streamer=st)
            if use_adapter: model.generate(**kw)
            else:
                with model.disable_adapter(): model.generate(**kw)
    threading.Thread(target=run, daemon=True).start()
    yield from st

class Req(BaseModel):
    text: str
    base: bool = False  # True なら育てる前のモデルで書き直す（比較用）

app = FastAPI()

@app.post("/api/rewrite")
def rewrite(req: Req):
    parts = chunks(req.text)
    def gen():
        yield json.dumps({"type": "start", "chunks": parts}, ensure_ascii=False) + "\n"
        with lock:  # 同時には1件だけ
            for i, c in enumerate(parts):
                t, out = time.time(), ""
                for piece in stream(c, not req.base):
                    out += piece
                    yield json.dumps({"type": "delta", "i": i, "text": piece}, ensure_ascii=False) + "\n"
                out = out.strip()
                yield json.dumps({"type": "end", "i": i, "output": out, "sec": round(time.time() - t, 1), "check": check(c, out)}, ensure_ascii=False) + "\n"
        yield json.dumps({"type": "done"}) + "\n"
    return StreamingResponse(gen(), media_type="application/x-ndjson")

@app.get("/api/samples")
def samples():
    p = ROOT / "experiments/01_base_check/samples.jsonl"
    return [json.loads(l) for l in open(p)] if p.exists() else []

@app.get("/")
def index(): return FileResponse(ROOT / "app/static/index.html")
app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", 8765)), log_level="warning")
