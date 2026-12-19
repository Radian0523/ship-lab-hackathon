"""子エージェントが書いた組（data/generated/lang_parts/*.jsonl）を検査し、学習用の形にする。

    python3 lang/build.py

出力（data/generated/、git 管理外）:
  lang_train.jsonl … {"prompt", "completion"} ＋検査用の情報。Adaption に上げる
  lang_test.jsonl  … 学習に出てこない語の並びだけを取り分けたもの（評価用）
  lang_note.jsonl  … p-victory のノートの本物の108文（評価用。学習には入れない）

仕事は3つ。どの答えも「本体／対応／語順」の3段にそろえる。
  say   日本語の文 → 未知語
  read  未知語 → 日本語
  reply 日本語の話しかけ → 妖精が未知語で返す
"""
import collections, glob, json, pathlib, random, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lang import CODE, JA2CODE, JA2U, NOTE, to_unknown

ROOT = pathlib.Path(__file__).resolve().parents[1]
GEN = ROOT / "data" / "generated"
SFX = "_code" if CODE else ""   # 英字コードのまま書く版は、ファイル名に _code を付ける
I_SAY = "次の日本語の文を、ノートの言語に直してください。"
I_READ = "次のノートの言語の文を、日本語に訳してください。"
I_REPLY = "あなたは、ノートの言語しか話さない妖精です。次の話しかけに、ノートの言語で返事をしてください。"
VERB_AUX = {"ない", "できる", "したい"}

def norm(ws): return ["りん粉" if w == "鱗粉" else w for w in ws]
def gloss(ws): return " / ".join(f"{JA2U[w]}={w}" for w in ws if w != "/")
def order(ws):
    """語順の説明。語の並びから、当てはまる規則だけを機械的に並べる。"""
    n = []
    if ws[0] == "理由": n.append("「理由」を文頭に置いて「なぜなら」を表す")
    if ws[0] in ("でも", "絶対"): n.append(f"「{ws[0]}」は文頭に置く")
    if "なぜ" in ws: n.append("「なぜ」は文頭に置く" if ws[0] == "なぜ" else "「なぜ」で理由をたずねる")
    for a in ("ない", "できる", "したい"):
        if a in ws[1:]: n.append(f"「{a}」は動詞のすぐ後ろに置く")
    if ws[-1] == "場合" or (len(ws) > 1 and ws[-2:] == ["場合", "？"]): n.append("「場合」を文末に置いて「〜なら」を表す")
    if ws[-1] == "？": n.append("疑問は文末の「？」で表す")
    if ws[-1] in ("たくさん", "もう一度"): n.append(f"動詞にかかる「{ws[-1]}」は文末に置く")
    if any(w.isdigit() for w in ws): n.append("数は1桁ずつ並べる")
    n.append("助詞や時制はなく、主語・動詞・目的語の順に並べる。修飾する語と持ち主は名詞の前に置く")
    return "。".join(n) + "。"
def u(ws): return " / ".join(to_unknown(p) for p in split(ws))
def split(ws):
    out, cur = [], []
    for w in ws:
        if w == "/": out.append(cur); cur = []
        else: cur.append(w)
    return [p for p in out + [cur] if p]

def load(kind):
    rows, bad = [], collections.Counter()
    for f in sorted(glob.glob(str(GEN / "lang_parts" / f"{kind}_*.jsonl"))):
        for line in open(f, encoding="utf-8"):
            line = line.strip()
            if not line: continue
            try: d = json.loads(line)
            except Exception: bad["JSONでない"] += 1; continue
            ws = d.get("words")
            if not isinstance(ws, list) or not all(isinstance(w, str) for w in ws) or not isinstance(d.get("ja"), str): bad["形が違う"] += 1; continue
            ws = norm(ws)
            if any(w != "/" and w not in JA2CODE for w in ws): bad["辞書にない語"] += 1; continue
            n = len([w for w in ws if w != "/"])
            if not 2 <= n <= 10 or ws[0] == "/" or ws[-1] == "/": bad["語数"] += 1; continue
            if kind == "say" and "/" in ws: bad["区切り"] += 1; continue
            if kind == "reply" and not isinstance(d.get("q"), str): bad["形が違う"] += 1; continue
            rows.append({**d, "words": ws, "src": pathlib.Path(f).stem})
    return rows, bad

def faithful():
    """語に忠実な訳（2周目）。1周目の訳は意訳が多く、「絶対 見る この ノート」を「絶対に隠さないで」と訳すモデルになったため、
    語の並びごとに、語を足さず落とさない訳を付け直した。{語の並び: 訳}"""
    ids, out = {}, {}
    for f in glob.glob(str(GEN / "lang_v2" / "in_*.jsonl")):
        for l in open(f, encoding="utf-8"): d = json.loads(l); ids[d["id"]] = " ".join(norm(d["words"].split()))
    for f in glob.glob(str(GEN / "lang_v2" / "out_*.jsonl")):
        for l in open(f, encoding="utf-8"):
            try: d = json.loads(l)
            except Exception: continue
            if d.get("id") in ids and isinstance(d.get("ja"), str) and d["ja"].strip(): out[ids[d["id"]]] = d["ja"].strip()
    return out

if __name__ == "__main__":
    rnd = random.Random(0)
    say, bad1 = load("say"); reply, bad2 = load("reply")
    FA = faithful(); print("忠実な訳:", len(FA), "並び")
    seen = set(); say = [r for r in say if not ((k := (r["ja"], tuple(r["words"]))) in seen or seen.add(k))]
    seen = set(); reply = [r for r in reply if not (r["q"] in seen or seen.add(r["q"]))]
    print(f"say {len(say)}組（捨てた {dict(bad1)}） reply {len(reply)}組（捨てた {dict(bad2)}）")
    note = {tuple(l) for l in NOTE}
    # 評価用: 語の並びごとにまとめ、ノートにない並びから300種類を取り分ける。同じ並びは学習に入れない
    keys = sorted({tuple(r["words"]) for r in say if tuple(r["words"]) not in note}); rnd.shuffle(keys)
    test_keys = set(keys[:300])
    train, test = [], []
    for r in say:
        ws, k = r["words"], tuple(r["words"])
        a = {"task": "say", "prompt": f"{I_SAY}\n\n{r['ja']}", "completion": f"ノートの言語: {u(ws)}\n対応: {gloss(ws)}\n語順: {order(ws)}", "words": ws, "ja": r["ja"]}
        fa = FA.get(" ".join(ws), r["ja"])   # 読む仕事の訳は、忠実な訳にする
        b = {"task": "read", "prompt": f"{I_READ}\n\n{u(ws)}", "completion": f"訳: {fa}\n対応: {gloss(ws)}\n語順: {order(ws)}", "words": ws, "ja": fa}
        # 書く仕事には、忠実な訳からの組も足す（言い換えの幅は1周目の訳、正確さは忠実な訳で教える）
        c = {"task": "say", "prompt": f"{I_SAY}\n\n{fa}", "completion": a["completion"], "words": ws, "ja": fa, "faithful": True}
        (test if k in test_keys else train).extend([a, b] + ([c] if fa != r["ja"] else []))
    rnd.shuffle(reply); n_rt = min(100, len(reply) // 10)
    for i, r in enumerate(reply):
        ws = r["words"]; parts = split(ws); r["ja"] = FA.get(" ".join(ws), r["ja"])
        row = {"task": "reply", "prompt": f"{I_REPLY}\n\n{r['q']}", "completion": f"返事: {u(ws)}\n訳: {r['ja']}\n対応: {gloss(ws)}\n語順: {order(parts[0])}", "words": ws, "ja": r["ja"], "q": r["q"]}
        (test if i < n_rt else train).append(row)
    # 読む仕事では、同じ並びに訳が何通りもあると答えが決まらないので、学習では1つの並びにつき訳を1つだけ残す
    seen = set(); train = [r for r in train if r["task"] != "read" or not ((k := tuple(r["words"])) in seen or seen.add(k))]
    seen = set(); test = [r for r in test if r["task"] != "read" or not ((k := tuple(r["words"])) in seen or seen.add(k))]
    seen = set(); train = [r for r in train if not r.get("faithful") or not ((k := tuple(r["words"])) in seen or seen.add(k))]
    seen = set(); test = [r for r in test if not r.get("faithful") or not ((k := tuple(r["words"])) in seen or seen.add(k))]
    rnd.shuffle(train)
    for name, rows in (("lang_train", train), ("lang_test", test)):
        with open(GEN / f"{name}{SFX}.jsonl", "w") as f:
            for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(name, len(rows), dict(collections.Counter(r["task"] for r in rows)))
    with open(GEN / f"lang_note{SFX}.jsonl", "w") as f:
        for l in NOTE: f.write(json.dumps({"task": "read", "prompt": f"{I_READ}\n\n{to_unknown(l)}", "words": l}, ensure_ascii=False) + "\n")
    with open(GEN / f"lang_train_upload{SFX}.jsonl", "w") as f:
        for r in train: f.write(json.dumps({"prompt": r["prompt"], "completion": r["completion"]}, ensure_ascii=False) + "\n")
    use = collections.Counter(w for r in train for w in r["words"] if w != "/")
    print("学習に出てこない語:", [w for w in JA2CODE if w not in use and w != "鱗粉"], " 少ない語:", use.most_common()[-8:])
    print("語数の分布:", sorted(collections.Counter(len(r["words"]) for r in train).items()))
    for r in rnd.sample(train, 3): print("\n[in ]", r["prompt"].split("\n\n", 1)[1], "\n[out]", r["completion"])
