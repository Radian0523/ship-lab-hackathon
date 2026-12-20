"""子エージェントが書いた組（data/generated/own_parts/*.jsonl）を検査し、学習用の形にする。

    python3 lang/build.py

出力（data/generated/、git 管理外）:
  own_train.jsonl        … {"prompt", "completion"} ＋検査用の情報
  own_test.jsonl         … 学習に出てこない語の並びだけを取り分けたもの（評価用）
  own_train_upload.jsonl … Adaption に上げる形（prompt と completion だけ）

仕事は3つ。どの答えも「本体／対応／語順」の段にそろえる。
  say   日本語の文 → 妖精のことば
  read  妖精のことば → 日本語（直訳）
  reply 日本語の話しかけ → 妖精が妖精のことばで返す（訳つき）
"""
import collections, glob, json, pathlib, random, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lang import JA2U, VOCAB, order, to_unknown, words
from check_parts import row_error

ROOT = pathlib.Path(__file__).resolve().parents[1]
GEN = ROOT / "data" / "generated"
I_SAY = "次の日本語の文を、妖精のことばに直してください。"
I_READ = "次の妖精のことばの文を、日本語に訳してください。"
I_REPLY = "あなたは、妖精のことばしか話さない妖精です。次の話しかけに、妖精のことばで返事をしてください。"

def split(ws):
    out, cur = [], []
    for w in ws:
        if w == "/": out.append(cur); cur = []
        else: cur.append(w)
    return [p for p in out + [cur] if p]
def gloss(ws): return " / ".join(f"{JA2U[w]}={w}" for w in dict.fromkeys(w for w in ws if w != "/"))
def rules(ws):
    """文ごとの語順の説明を、重ならないようにつなぐ"""
    seen = []
    for p in split(ws):
        for s in order(p).rstrip("。").split("。"):
            if s not in seen: seen.append(s)
    base = [s for s in seen if s.startswith("述語が文頭")]   # いちばん基本の規則は最後に
    return "。".join([s for s in seen if s not in base] + base) + "。"

def fix_future(s):
    def one(m):
        body, q = m.group(1), ""
        if body.endswith("か") and m.group(2) == "？": body, q = body[:-1], "か"   # 疑問は「〜だろうか？」
        if body.endswith("だ"): body = body[:-1]
        elif body.endswith("である"): body = body[:-3]
        return body + "だろう" + q + m.group(2)
    s = re.sub(r"([^。？]*?)([。？])（未来）", one, s)
    return s.replace("（未来）", "")

def load(kind):
    rows, bad = [], collections.Counter()
    for f in sorted(glob.glob(str(GEN / "own_parts" / f"{kind}_*.jsonl"))):
        for line in open(f, encoding="utf-8"):
            if not line.strip(): continue
            try: d = json.loads(line)
            except Exception: bad["JSONでない"] += 1; continue
            e = row_error(d, kind)
            if e: bad[e.split(":")[0]] += 1; continue
            for k in ("lit", "ja"):   # 仕様書の例に合わせて「…。（未来）」と書いた直訳を、「…だろう。」に直す
                if isinstance(d.get(k), str): d[k] = fix_future(d[k])
            rows.append({**d, "words": words(d["frames"]), "src": pathlib.Path(f).stem})
    return rows, bad

if __name__ == "__main__":
    rnd = random.Random(0)
    say, bad1 = load("say"); reply, bad2 = load("reply")
    seen = set(); say = [r for r in say if not ((k := (r["ja"], tuple(r["words"]))) in seen or seen.add(k))]
    seen = set(); reply = [r for r in reply if not (r["q"] in seen or seen.add(r["q"]))]
    print(f"say {len(say)}組（捨てた {dict(bad1)}） reply {len(reply)}組（捨てた {dict(bad2)}）")
    keys = sorted({tuple(r["words"]) for r in say}); rnd.shuffle(keys)
    test_keys = set(keys[:300])
    train, test = [], []
    for r in say:
        ws, k = r["words"], tuple(r["words"])
        tail = f"対応: {gloss(ws)}\n語順: {rules(ws)}"
        a = {"task": "say", "prompt": f"{I_SAY}\n\n{r['ja']}", "completion": f"妖精のことば: {to_unknown(ws)}\n{tail}", "words": ws, "ja": r["ja"]}
        b = {"task": "read", "prompt": f"{I_READ}\n\n{to_unknown(ws)}", "completion": f"訳: {r['lit']}\n{tail}", "words": ws, "ja": r["lit"]}
        c = {"task": "say", "prompt": f"{I_SAY}\n\n{r['lit']}", "completion": a["completion"], "words": ws, "ja": r["lit"], "lit": True}
        (test if k in test_keys else train).extend([a, b] + ([c] if r["lit"] != r["ja"] else []))
    rnd.shuffle(reply); n_rt = min(100, len(reply) // 10)
    for i, r in enumerate(reply):
        ws = r["words"]
        row = {"task": "reply", "prompt": f"{I_REPLY}\n\n{r['q']}", "completion": f"返事: {to_unknown(ws)}\n訳: {r['ja']}\n対応: {gloss(ws)}\n語順: {rules(ws)}", "words": ws, "ja": r["ja"], "q": r["q"]}
        (test if i < n_rt else train).append(row)
    # 読む仕事・直訳からの書く仕事は、同じ並びにつき1つだけ残す（読む答えが1つに決まるように）
    for rows in (train, test):
        for key in ("read", "lit"):
            seen = set(); keep = []
            for r in rows:
                hit = (r["task"] == "read") if key == "read" else r.get("lit", False)
                if hit and ((k := tuple(r["words"])) in seen or seen.add(k)): continue
                keep.append(r)
            rows[:] = keep
    rnd.shuffle(train)
    for name, rows in (("own_train", train), ("own_test", test)):
        with open(GEN / f"{name}.jsonl", "w") as f:
            for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(name, len(rows), dict(collections.Counter(r["task"] for r in rows)))
    with open(GEN / "own_train_upload.jsonl", "w") as f:
        for r in train: f.write(json.dumps({"prompt": r["prompt"], "completion": r["completion"]}, ensure_ascii=False) + "\n")
    use = collections.Counter(w for r in train for w in r["words"] if w != "/")
    print("学習に出てこない語:", [w for w, _ in VOCAB if w not in use], " 少ない語:", use.most_common()[-10:])
    print("語数の分布:", sorted(collections.Counter(len(r["words"]) for r in train).items()))
    for r in rnd.sample(train, 4): print("\n[in ]", r["prompt"].split("\n\n", 1)[1], "\n[out]", r["completion"])
