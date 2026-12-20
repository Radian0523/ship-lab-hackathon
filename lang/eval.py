# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["torch", "transformers", "peft", "accelerate", "pillow", "torchvision"]
# ///
"""未知言語の出来を、手元で測る。答えは辞書と照らして機械で採点する。

    uv run lang/eval.py <名前> [--adapter フォルダ] [--base Qwen/Qwen3.5-4B] [--dict] [--n 40]

- --adapter なし … 育てる前のモデル
- --dict       … プロンプトに辞書と文法を丸ごと入れる（「辞書を渡せばいいじゃん」の相手）
- 問題: 学習に出てこない語の並び（say / read / reply を --n 件ずつ）
- 出力: experiments/08_own/<名前>.jsonl と、採点の1行
"""
import argparse, json, pathlib, random, re, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lang as L
from lang import JA2U, U2JA, VOCAB, to_unknown

ROOT = pathlib.Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(); ap.add_argument("name"); ap.add_argument("--adapter"); ap.add_argument("--base", default="Qwen/Qwen3.5-4B")
ap.add_argument("--dict", action="store_true"); ap.add_argument("--n", type=int, default=40); ap.add_argument("--score", action="store_true")
a = ap.parse_args()
OUT = ROOT / "experiments" / "08_own" / f"{a.name}.jsonl"; OUT.parent.mkdir(parents=True, exist_ok=True)

def first(label, text):
    m = re.search(rf"{label}[:：]\s*(.+)", text)
    if m: return m.group(1).strip()
    # 見出しを書かなかった答えは、1行目をそのまま答えとして採点する（辞書を渡しただけのモデルに不利にならないように）
    return text.split("\n")[0].strip() if label in ("妖精のことば", "返事") and text and "=" not in text.split("\n")[0] else ""
def grammar(line):
    """書いた文が文法を守っているか。規則が当てはまる箇所ごとに数え、(守った数, 当てはまる数) を返す。
    見る規則: 述語が先頭（？・なぜ・そして/でも・ない の後）／「ない」の次は述語／できる・したいの前は述語／
    過去・未来は文末／「？」は文頭／「で」の次は名詞。辞書にない語は飛ばす"""
    P = L.POS; ok = tot = 0
    for part in line.split("/"):
        ws = [U2JA[w] for w in part.split() if w in U2JA]
        if not ws: continue
        i = 0
        while i < len(ws) and ws[i] in ("？", "なぜ", "そして", "でも", "ない"): i += 1
        if not (len(ws) == 1 and P.get(ws[0]) == "g"):
            tot += 1; ok += i < len(ws) and P.get(ws[i]) in ("v", "a")
        for k, w in enumerate(ws):
            nxt, prv = (ws[k + 1] if k + 1 < len(ws) else None), (ws[k - 1] if k else None)
            if w == "ない": tot += 1; ok += P.get(nxt) in ("v", "a")
            if w in ("できる", "したい"): tot += 1; ok += P.get(prv) in ("v", "a")
            if w in ("過去", "未来"): tot += 1; ok += k == len(ws) - 1
            if w == "？": tot += 1; ok += k == 0
            if w == "で": tot += 1; ok += P.get(nxt) == "n"
    return ok, tot
def score(rows):
    """say: 未知語の行が正解と一字一句同じか／read: 「対応」の行で、語の意味を正しく書けた割合／どの仕事でも: 未知語として書いた語が辞書にある割合"""
    s = {}
    def lex(line):
        ws = [w for w in line.replace("/", " ").split()]; return (sum(w in U2JA for w in ws), len(ws))
    say = [r for r in rows if r["task"] == "say"]
    if say:
        s["say 完全一致"] = sum(first("妖精のことば", r["out"]) == to_unknown(r["words"]) for r in say) / len(say)
        ok = [lex(first("妖精のことば", r["out"])) for r in say]
        def f1(r):
            g, o = to_unknown(r["words"]).split(), first("妖精のことば", r["out"]).split()
            c = sum((__import__("collections").Counter(g) & __import__("collections").Counter(o)).values())
            return 0 if not c else 2 * c / (len(g) + len(o))
        s["say 語の重なり"] = sum(f1(r) for r in say) / len(say); s["say 辞書にある語"] = sum(x for x, _ in ok) / max(1, sum(y for _, y in ok)); s["say 答えなし"] = sum(y == 0 for _, y in ok) / len(say)
    for t in ("read",):
        rs = [r for r in rows if r["task"] == t]
        if not rs: continue
        hit = tot = 0
        for r in rs:
            g = dict(p.split("=", 1) for p in first("対応", r["out"]).split(" / ") if "=" in p)
            for w in r["words"]:
                if w == "/": continue
                tot += 1; hit += g.get(JA2U[w], "").strip() == w
        s[f"{t} 語の意味"] = hit / max(1, tot)
    for t, lab in (("say", "妖精のことば"), ("reply", "返事")):
        rs = [r for r in rows if r["task"] == t]
        if rs:
            g = [grammar(first(lab, r["out"])) for r in rs]
            s[f"{t} 文法を守った割合"] = sum(x for x, _ in g) / max(1, sum(y for _, y in g))
    rep = [r for r in rows if r["task"] == "reply"]
    if rep:
        ok = [lex(first("返事", r["out"])) for r in rep]; s["reply 辞書にある語"] = sum(x for x, _ in ok) / max(1, sum(y for _, y in ok)); s["reply 全部が辞書の語"] = sum(x == y and y > 0 for x, y in ok) / len(rep)
    s["1問の秒数"] = sum(r["sec"] for r in rows) / len(rows)
    return {k: round(v, 3) for k, v in s.items()}

if a.score:
    print(a.name, json.dumps(score([json.loads(l) for l in open(OUT)]), ensure_ascii=False)); sys.exit()

import torch
from transformers import AutoModelForImageTextToText, AutoModelForCausalLM, AutoTokenizer
rnd = random.Random(0)
test = [json.loads(l) for l in open(ROOT / "data/generated/own_test.jsonl")]
rows = []
for t in ("say", "read", "reply"):
    rs = [r for r in test if r["task"] == t]; rnd.shuffle(rs); rows += rs[:a.n]
# 辞書を渡しただけの相手には、辞書の全語と文法（lang.py の説明文そのもの）をプロンプトに入れる
DICT = ("この言語の辞書（語=意味）: " + "、".join(f"{JA2U[w]}={w}" for w, _ in VOCAB) + "\n"
        + L.__doc__.split("文法", 1)[1] + "\n") if a.dict else ""
FORM = {"say": "妖精のことば: （辞書の語を空白で区切って並べる）", "read": "訳: （日本語の文）", "reply": "返事: （辞書の語を空白で区切って並べる）"}
def form(t): return f"答えは次の2行だけにする。\n{FORM[t]}\n対応: 語=意味 / 語=意味 …（語は問題に出てきた妖精のことばの語）\n\n" if a.dict else ""

tok = AutoTokenizer.from_pretrained(a.base)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
try: model = AutoModelForImageTextToText.from_pretrained(a.base, dtype=torch.float16).to(dev).eval()
except Exception: model = AutoModelForCausalLM.from_pretrained(a.base, dtype=torch.float16).to(dev).eval()
if a.adapter:
    import warnings
    from peft import PeftModel
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always"); model = PeftModel.from_pretrained(model, a.adapter).eval()
        if any("missing adapter keys" in str(x.message) for x in w): sys.exit("アダプターの層の名前が合っていません。")
with open(OUT, "w") as f:
    for i, r in enumerate(rows):
        msgs = [{"role": "user", "content": DICT + form(r["task"]) + r["prompt"]}]
        try: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except TypeError: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        ids = tok(text, return_tensors="pt").to(dev); t = time.time()
        with torch.no_grad(): out = model.generate(**ids, max_new_tokens=260, do_sample=False)
        r["out"] = tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip(); r["sec"] = round(time.time() - t, 1)
        f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
        if i % 20 == 0: print(i, r["task"], r["sec"], r["out"][:80].replace("\n", " | "), flush=True)
print(a.name, json.dumps(score(rows), ensure_ascii=False))
