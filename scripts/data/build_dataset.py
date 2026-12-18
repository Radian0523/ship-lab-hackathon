"""pairs_raw.jsonl（と2周目の pairs_raw2.jsonl）を掃除・検査して、学習用と評価用のファイルを作る。標準ライブラリのみ。

    python3 scripts/data/build_dataset.py [--show N]

出力（data/generated/、git 管理外）:
  train.jsonl / eval.jsonl … {"prompt", "completion", + 検査用の情報}
  dropped.jsonl … 捨てた組と理由
"""
import argparse, collections, difflib, json, pathlib, random, re, unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[2]
GEN = ROOT / "data" / "generated"
INSTRUCTION = "次の文章を、意味・数字・固有名詞を変えずに、人が書いたような自然で簡潔な日本語に書き直してください。書き直した文章だけを出力してください。"

WRAP_TAIL = re.compile(r"\n\s*(?:-{3,}|\*{3,})?\s*\n?\s*(?:\*\*|#+\s*)?(?:補足|ポイント|注記|備考|メモ|工夫した点|修正点|解説|※)[^\n]*\n.*\Z", re.S)
ASK_TAIL = re.compile(r"\n[^\n]*(?:お知らせください|お申し付けください|調整が必要|必要であれば|ご希望があれば)[^\n]*\Z")

def clean(slop, keep_head=False):
    """チャットの返事の部分（前置き・見出し・補足）を落として、本文だけにする。
    keep_head=True（3周目の doc）では、先頭の小見出しを残す。小見出しも入力の一部だから。"""
    s = slop.strip()
    s = WRAP_TAIL.sub("", s)
    s = ASK_TAIL.sub("", s).strip()
    s = re.sub(r"\n\s*[（(][^（）()\n]*(?:メモ|出典|必要に応じて|加えていません)[^（）()\n]*[）)]\s*\Z", "", s).strip()  # 末尾の断り書き
    lines = s.split("\n")
    while not keep_head and lines and (re.match(r"^\s*(#+\s|-{3,}\s*$|\*{3,}\s*$)", lines[0]) or not lines[0].strip()
                     or re.match(r"^\s*\*\*[^*]{1,40}\*\*\s*$", lines[0]) or re.match(r"^[^。]{0,40}(以下|下記)[^。]{0,30}[：:。]?\s*$", lines[0])):
        lines.pop(0)
    while lines and (not lines[-1].strip() or re.match(r"^\s*(-{3,}|\*{3,})\s*$", lines[-1])):
        lines.pop()
    return "\n".join(lines).strip()

def norm(t): return unicodedata.normalize("NFKC", t)
NUM = re.compile(r"\d+(?:[.,]\d+)*")
def nums(t): return collections.Counter(x.replace(",", "") for x in NUM.findall(norm(t)))

MAX_RATIO = 1.8  # 入力の長さ ÷ 正解の長さ の上限（1周目の組）
MIN_MARKERS = 1  # 入力が正解より目印を何個以上多く持つか。2 にすると natural がほぼ残らない（1,350行）
MARKERS = [r"\*\*", r"^\s*[-・]\s", r"^\s*\d+[.)]\s", r"——|―|—", r"ではなく", r"単なる", r"鍵(?:となる|を握る)", r"注目すべき", r"浮き彫り",
           r"不可欠", r"と言える(?:だろう|でしょう)?。", r"このように、|以上のように、|総じて、|つまり、", r"結論から言えば", r"極めて|力強く|大きな転換点",
           r"後押し|紐解|両輪|土台|蝕", r"第[一二三]に、|まず、.*次に、", r"読み取れる|評価できる|示唆して", r"重要(?:です|である)。", r"[🚀💡✅📌🔑]"]
def slop_markers(t):
    """AIっぽさの目印がいくつあるか（粗い数え方）。学習データの選別にだけ使う。"""
    return sum(1 for m in MARKERS if re.search(m, t, flags=re.M | re.S))

def register(t):
    polite = len(re.findall(r"(?:ます|です|ました|でした|ません)。", t)); plain = len(re.findall(r"(?<!まし)(?<!でし)(?<!くださ)(?:である|た|る|い|だ)。", t))  # 「ました。」を、である調に数えない
    return "polite" if polite > plain else "plain" if plain > polite else ""

def check(rec, slop):
    h = rec["human"]
    if rec["kind"] in ("identity", "doc_identity"): return None
    if not slop: return "empty"
    ratio = len(slop) / len(h)
    doc = rec["kind"] == "doc"      # 3周目。文書の形（小見出し、箇条書き、番号付き、短い段落）
    tight = rec["kind"] == "tight" or doc  # 2周目。内容と分量を変えずに癖だけ付けた版
    if ratio < 0.7: return "too_short"
    if ratio > (1.8 if doc else 1.5 if tight else MAX_RATIO): return "too_long"
    if register(h) and register(slop) and register(h) != register(slop): return "register_mismatch"  # 文体の変換を覚えさせない（全種類。作る側のモデルが、です・ます調を、である調に変えることがある）
    if doc: slop = re.sub(r"(?m)^\s*(?:\*\*)?\d+[.．)）]\s*", "", slop)  # 行頭の番号は、余計な数字に数えない
    missing = nums(h) - nums(slop)
    if sum(missing.values()) > 0: return "number_missing_in_input"
    extra = nums(slop) - nums(h)
    if sum(extra.values()) > 2: return "extra_numbers"
    if difflib.SequenceMatcher(None, h, slop).ratio() > (0.97 if tight else 0.92): return "too_similar"
    if re.search(r"[〇○]{2}|（提案テーマ）|\(提案テーマ\)", slop): return "placeholder"
    # 入力がすでに素直な文章だと「別の言い方 → 別の言い方」になり、写すのが一番楽な正解になってしまう（1本目の学習の失敗）
    if not doc and slop_markers(slop) - slop_markers(h) < MIN_MARKERS: return "not_sloppy_enough"
    return None

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--show", type=int, default=0); a = ap.parse_args()
    recs = [json.loads(l) for n in ("pairs_raw.jsonl", "pairs_raw2.jsonl", "pairs_raw3.jsonl") if (GEN / n).exists() for l in open(GEN / n)]
    keep, drop = [], []
    for r in recs:
        slop = r["slop"] if r["kind"] in ("identity", "doc_identity") else clean(r["slop"], keep_head=r["kind"] == "doc")
        why = check(r, slop)
        row = {"prompt": INSTRUCTION + "\n\n" + slop, "completion": r["human"], "id": r["id"], "split": r["split"], "kind": r["kind"],
               "style": r.get("style"), "traits": r.get("traits"), "form": r.get("form"), "source": r["source"], "url": r["url"]}
        (drop if why else keep).append({**row, "why": why, "slop_raw": r["slop"]} if why else row)
    # そのまま返す例は、直す例の1割までに減らす（1本目は3割強あり、入力を写すだけのモデルになった）
    ident = sorted((k for k in keep if k["kind"] in ("identity", "doc_identity")), key=lambda k: (k["kind"] != "doc_identity", k["id"]))  # 短い文の例を先に残す
    fix = [k for k in keep if k["kind"] not in ("identity", "doc_identity")]
    cap = len(fix) // 10
    drop += [{**k, "why": "identity_capped", "slop_raw": ""} for k in ident[cap:]]
    keep = fix + ident[:cap]
    for name in ("train", "eval"):
        with open(GEN / f"{name}.jsonl", "w") as f:
            for r in keep:
                if r["split"] == name: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(GEN / "dropped.jsonl", "w") as f:
        for r in drop: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    c = collections.Counter
    print(f"raw={len(recs)} keep={len(keep)} drop={len(drop)} ({len(drop)/max(1,len(recs)):.0%})")
    print("keep by split:", dict(c(r["split"] for r in keep)), "| by kind:", dict(c(r["kind"] for r in keep)))
    print("drop reasons:", dict(c(r["why"] for r in drop)), "| drop by kind:", dict(c(r["kind"] for r in drop)))
    rnd = random.Random(1)
    for r in rnd.sample([k for k in keep if k["kind"] == "doc"] or keep, min(a.show, len(keep))):
        print("\n---", r["kind"], r.get("style") or r.get("traits")); print("[in ]", r["prompt"].split("\n\n", 1)[1]); print("[out]", r["completion"])
