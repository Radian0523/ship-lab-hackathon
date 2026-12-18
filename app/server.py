# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["torch", "transformers", "peft", "accelerate", "pillow", "torchvision", "fastapi", "uvicorn"]
# ///
"""AIっぽい日本語を書き直す、手元だけで動く小さなWebアプリ。

    uv run app/server.py            → http://localhost:8765
    ADAPTER=checkpoints/run5 PORT=8765 uv run app/server.py   （手元のアダプターを使うとき）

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
HUB_ADAPTER = "radian0523/nonslop-qwen3.5-4b-lora"
# ADAPTER がフォルダならそれを使う。指定がなく checkpoints/run5 もなければ、Hugging Face から取ってくる
_a = os.environ.get("ADAPTER", "checkpoints/run5")
ADAPTER = str(ROOT / _a) if (ROOT / _a).is_dir() else (_a if "ADAPTER" in os.environ else HUB_ADAPTER)
INSTRUCTION = "次の文章を、意味・数字・固有名詞を変えずに、人が書いたような自然で簡潔な日本語に書き直してください。書き直した文章だけを出力してください。"

tok = AutoTokenizer.from_pretrained(BASE)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
print("モデルを読み込んでいます…", flush=True)
# Adaption は画像も読める形で学習するので、同じ形で読み込む（文章専用の形だとアダプターが無視される）
model = PeftModel.from_pretrained(AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.float16).to(dev), ADAPTER).eval()
lock = threading.Lock()
print("準備ができました", flush=True)

META = re.compile(r"^\s*(?:※|[（(]?(?:補足|注)[）):：]|\*\*[^*\n]*(?:補足|ポイント|調整|注意)[^*\n]*\*\*|以下[、は]?[^。\n]{0,40}(?:です|ます|ました)。\s*$|[（(]約?\d[\d,]*字[^）)\n]{0,10}[）)]\s*$)")
OFFER = re.compile(r"お知らせください|お申し付けください|対応できます|作成できます|調整できます|ご指定いただければ")  # AIから利用者への申し出
def keep_as_is(b):
    """モデルに渡さず、そのまま返すかたまり。
    - 見出しや区切り線のような1行だけのもの。
    - AIの返事の前置きや補足（「以下、約500字の報告文です。」「※…書き換えてください」）。文書の本文ではなく、
      渡すと白書ふうの作り話を書いてしまう（experiments/06_real_ai）。"""
    if META.match(b): return True
    if OFFER.search(b) and len(b) < 200 and "\n" not in b: return True
    lines = [x for x in b.split("\n") if x.strip()]
    if len(lines) > 1 and all(BULLET.match(x) for x in lines) and not any(x.rstrip().endswith("。") for x in lines): return True  # 項目だけの一覧（「期間：6か月」）。地の文にすると、予定を「実施した」と書くなどの間違いが出た
    return "\n" not in b and (bool(re.match(r"^\s*(#{1,6}\s|-{3,}\s*$|[■◆●【])", b)) or bool(LABEL.match(b)) or (len(b) < 30 and "。" not in b))

BULLET = re.compile(r"^\s*(?:[-・*]|\d+[.．)）]|[①-⑳])\s*\S")
LABEL = re.compile(r"^\s*(?:[（(]\d+[）)]\s*[^\n。]{1,30}|\*\*[^*\n]{1,40}\*\*[:：]?|#{1,6}\s[^\n]{1,60}|[■◆●▼][^\n。]{1,40}|【[^】\n]{1,40}】|\d+[.．)）]\s*[^\n。]{1,30})\s*$")
def chunks(text):
    """空行で区切る。学習データの入力は1段落ぶんなので、段落をまとめずに1つずつ渡す。
    （500字までまとめて渡していたときは、実際のAIの文章で、複数の段落を1つに要約してしまった。experiments/06_real_ai）
    「小見出しの行＋本文」のかたまりは、小見出しを切り離す。一緒に渡すと、小見出しを消したり残したりして、そろわなかった。"""
    out = []
    for b in (b.strip("\n") for b in re.split(r"\n\s*\n", text.strip()) if b.strip()):
        first, _, rest = b.partition("\n")
        if rest.strip() and re.match(r"^\s*(?:-{3,}|\*{3,})\s*$", first): out += [first, rest.strip("\n")]  # 区切り線の下に注記が続く形。線を切り離さないと、注記が見張りをすり抜ける
        elif rest.strip() and LABEL.match(first) and not META.match(b): out += [first, rest.strip("\n")]
        else: out.append(b)
    return out

EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2705\u2728\u274C\u2757\u2B50\u26A0\u2714\u2716\uFE0F]\\s*")
def plain_label(c):
    """そのまま返すかたまりの飾りを外す。小見出しと、項目だけの箇条書きから、太字の記号と絵文字を取る（補足などはそのまま）。"""
    if "\n" not in c: return re.sub(r"^(\s*)\*\*([^*\n]+)\*\*([:：]?\s*)$", r"\1\2\3", c)
    ls = c.split("\n")
    if all(BULLET.match(l) for l in ls) and not any(l.rstrip().endswith("。") for l in ls):
        return EMOJI.sub("", re.sub(r"\*\*([^*\n]+)\*\*", r"\1", c))
    return c

def foreign(src, dst):
    """日本語の文字コード（CP932）に無い漢字が、書き直しで新しく出てきたか。中国語が混ざった例があったため。"""
    for ch in set(dst) - set(src):
        if "\u4e00" <= ch <= "\u9fff":
            try: ch.encode("cp932")
            except UnicodeEncodeError: return True
    return False

def norm(t): return unicodedata.normalize("NFKC", t)
NUM = re.compile(r"\d+(?:[.,]\d+)*")
NAME = re.compile(r"[A-Za-z][A-Za-z0-9+\-.]{1,}|[ァ-ヴー]{4,}|「[^」]{2,20}」|『[^』]{2,30}』")
def register(t):
    polite = len(re.findall(r"(?:ます|です|ました|でした|ません)。", t)); plain = len(re.findall(r"(?<!まし)(?<!でし)(?<!くださ)(?:である|た|る|い|だ)。", t))  # 「ました。」を、である調に数えない
    return "です・ます調" if polite > plain else "である調" if plain > polite else ""

def check(src, dst):
    """数字と固有名詞らしい語が、書き直しで消えたり増えたりしていないかを見る（粗い見張り）。"""
    s, d = norm(src), norm(dst)
    s = re.sub(r"(?m)^\s*(?:\d+[.．)）]|[①-⑳])\s*", "", s); d = re.sub(r"(?m)^\s*(?:\d+[.．)）]|[①-⑳])\s*", "", d)  # 行頭の番号は数えない
    ns, nd = [x.replace(",", "") for x in NUM.findall(s)], [x.replace(",", "") for x in NUM.findall(d)]
    names = [w for w in dict.fromkeys(NAME.findall(s)) if w.strip("「」『』") not in d]
    return {"lost_numbers": [x for x in dict.fromkeys(ns) if x not in nd],
            "new_numbers": [x for x in dict.fromkeys(nd) if x not in ns], "lost_names": names,
            "register": f"{register(src)} → {register(dst)}" if register(src) and register(dst) and register(src) != register(dst) else "",
            "shrunk": len(dst) < 0.6 * len(src)}

PAST = re.compile(r"(?:した|しました|された|されました|だった|でした|あった|ありました)。")
def lost_body_numbers(src, dst):
    """本文の数字のうち、書き直しで消えたもの。行頭の番号（1. ①）は数えない。"""
    body = re.sub(r"(?m)^\s*(?:\d+[.．)）]|[①-⑳])\s*", "", src)
    nd = {x.replace(",", "") for x in NUM.findall(norm(dst))}
    return [x for x in dict.fromkeys(y.replace(",", "") for y in NUM.findall(norm(body))) if x not in nd]
def repeated(t):
    ss = [x.strip() for x in re.split(r"(?<=。)", t) if len(x.strip()) > 10]
    return any(a == b for a, b in zip(ss, ss[1:]))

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
                for piece in ([plain_label(c)] if keep_as_is(c) else stream(c, not req.base)):
                    out += piece
                    yield json.dumps({"type": "delta", "i": i, "text": piece}, ensure_ascii=False) + "\n"
                out = out.strip()
                # 育てたモデルの出力が怪しいときは、元の文を残す。学習では、入力より長くなる例も文体が変わる例もほぼ無い
                why = ""
                if not req.base and not keep_as_is(c):
                    if "書き直してください" in out and "書き直してください" not in c: why = "指示文が出力に混ざった"
                    elif len(out) > 1.4 * len(c) + 20: why = "書き直しで内容が増えた"
                    elif lost_body_numbers(c, out): why = "数字が消えた（" + "、".join(lost_body_numbers(c, out)[:3]) + "）"
                    elif not PAST.search(c) and PAST.search(out): why = "過去の話に変わった"
                    elif repeated(out): why = "同じ文が2回出た"
                    elif foreign(c, out): why = "日本語にない文字が混ざった"
                    elif register(c) and register(out) and register(c) != register(out): why = f"文体が変わった（{register(c)} → {register(out)}）"
                if why: out = c
                yield json.dumps({"type": "end", "i": i, "output": out, "sec": round(time.time() - t, 1), "check": {**check(c, c if keep_as_is(c) else out), "kept": why}}, ensure_ascii=False) + "\n"
        yield json.dumps({"type": "done"}) + "\n"
    return StreamingResponse(gen(), media_type="application/x-ndjson")

@app.get("/api/samples")
def samples():
    """例文。自作の短い例と、AIに普通に頼んで書かせた文書（experiments/06_real_ai）から数本。"""
    p, q = ROOT / "experiments/01_base_check/samples.jsonl", ROOT / "experiments/06_real_ai/inputs.jsonl"
    out = [json.loads(l) for l in open(p)] if p.exists() else []
    pick = {"ai12": "障害報告（文書まるごと）", "ai07": "提案資料（文書まるごと）", "ai14": "成果報告（文書まるごと）", "ai20": "説明文（文書まるごと）"}
    if q.exists():
        out += [{"id": r["id"], "kind": pick[r["id"]], "text": r["text"]} for r in map(json.loads, open(q)) if r["id"] in pick]
    return out

@app.get("/")
def index(): return FileResponse(ROOT / "app/static/index.html")
app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", 8765)), log_level="warning")
