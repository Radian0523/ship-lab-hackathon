# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["torch", "transformers", "peft", "accelerate", "pillow", "torchvision", "fastapi", "uvicorn"]
# ///
"""未知語しか話さない妖精と話して、言葉を解読する小さなアプリ。手元だけで動く。

    uv run lang/app/server.py            → http://localhost:8770
    ADAPTER=checkpoints/own_r35 PORT=8770 uv run lang/app/server.py

- モデルは Qwen/Qwen3.5-4B に、Adaption で育てたアダプターを重ねたもの。辞書はモデルに渡さない。モデル自身が言語を覚えている。
- モデルは語を音節のローマ字で書く（花 = nila）。画面では音節ごとの文字の絵（lang/glyphs.py で描いたもの）で出す。
- モデルが辞書にない語を書いたら、その語は画面に出さない（何語あったかは返す）。
"""
import json, os, pathlib, re, sys, threading, time
import torch, uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from peft import PeftModel
from pydantic import BaseModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
from lang import JA2U, U2JA, VOCAB

BASE = "Qwen/Qwen3.5-4B"
HUB_ADAPTER = "radian0523/fairy-language-qwen3.5-4b-lora"
# ADAPTER がフォルダならそれを使う。指定がなく checkpoints/own_r35 もなければ、Hugging Face から取ってくる
_a = os.environ.get("ADAPTER", "checkpoints/own_r35")
ADAPTER = str(ROOT / _a) if (ROOT / _a).is_dir() else (_a if "ADAPTER" in os.environ else HUB_ADAPTER)
PROMPT = {
    "reply": "あなたは、妖精のことばしか話さない妖精です。次の話しかけに、妖精のことばで返事をしてください。",
    "say": "次の日本語の文を、妖精のことばに直してください。",
    "read": "次の妖精のことばの文を、日本語に訳してください。",
}
tok = AutoTokenizer.from_pretrained(BASE)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
print("モデルを読み込んでいます…", flush=True)
model = PeftModel.from_pretrained(AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.float16).to(dev), ADAPTER).eval()
lock = threading.Lock()
print("準備ができました", flush=True)

def generate(prompt):
    msgs = [{"role": "user", "content": prompt}]
    try: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, return_tensors="pt").to(dev)
    with lock, torch.no_grad():
        # 画面に要るのは本体と訳だけなので、「対応」の段に入ったら止める（待ち時間が半分ほどになる）
        out = model.generate(**ids, max_new_tokens=160, do_sample=False, stop_strings=["\n対応"], tokenizer=tok)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()

def line(label, text):
    m = re.search(rf"{label}[:：]\s*(.+)", text); return m.group(1).strip() if m else ""
def to_codes(unknown):
    """モデルが書いた語の並びから、辞書にある語だけを残す。"/" は文の区切り。辞書にない語は落として数える。"""
    out, dropped = [], 0
    for w in unknown.split():
        if w == "/": out.append("/"); continue
        if w in U2JA: out.append(w)
        else: dropped += 1
    return out, dropped

class Ask(BaseModel):
    task: str            # reply = 妖精に話しかける / say = この日本語を妖精の言葉で / read = 文字を並べて訳してもらう
    text: str = ""       # reply, say: 日本語
    codes: list[str] = []  # read: 語の並び（音節のローマ字）

app = FastAPI()

@app.post("/api/ask")
def ask(q: Ask):
    t = time.time()
    if q.task not in PROMPT: return {"error": "知らない仕事です"}
    if q.task == "read":
        codes = [c for c in q.codes if c in U2JA][:12]
        if not codes: return {"error": "語がありません"}
        raw = generate(PROMPT["read"] + "\n\n" + " ".join(codes))
        return {"task": "read", "codes": codes, "ja": line("訳", raw), "sec": round(time.time() - t, 1)}
    text = q.text.strip()[:200]
    if not text: return {"error": "文がありません"}
    raw = generate(PROMPT[q.task] + "\n\n" + text)
    codes, dropped = to_codes(line("返事" if q.task == "reply" else "妖精のことば", raw))
    return {"task": q.task, "codes": codes, "ja": line("訳", raw) if q.task == "reply" else text, "dropped": dropped, "sec": round(time.time() - t, 1)}

@app.get("/api/words")
def words():
    """単語の一覧。答え合わせは画面の側でする（手元だけで動くので、答えを隠す相手がいない）。"""
    return [{"code": JA2U[w], "ja": w, "pos": p} for w, p in VOCAB]

@app.get("/")
def index(): return FileResponse(HERE / "static/index.html")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", 8770)), log_level="warning")
