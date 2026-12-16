"""pairs_raw.jsonl を掃除・検査して、学習用と評価用のファイルを作る。標準ライブラリのみ。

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

def clean(slop):
    """チャットの返事の部分（前置き・見出し・補足）を落として、本文だけにする。"""
    s = slop.strip()
    s = WRAP_TAIL.sub("", s)
    s = ASK_TAIL.sub("", s).strip()
    s = re.sub(r"\n\s*[（(][^（）()\n]*(?:メモ|出典|必要に応じて|加えていません)[^（）()\n]*[）)]\s*\Z", "", s).strip()  # 末尾の断り書き
    lines = s.split("\n")
    while lines and (re.match(r"^\s*(#+\s|-{3,}\s*$|\*{3,}\s*$)", lines[0]) or not lines[0].strip()
                     or re.match(r"^\s*\*\*[^*]{1,40}\*\*\s*$", lines[0]) or re.match(r"^[^。]{0,40}(以下|下記)[^。]{0,30}[：:。]?\s*$", lines[0])):
        lines.pop(0)
    while lines and (not lines[-1].strip() or re.match(r"^\s*(-{3,}|\*{3,})\s*$", lines[-1])):
        lines.pop()
    return "\n".join(lines).strip()

def norm(t): return unicodedata.normalize("NFKC", t)
NUM = re.compile(r"\d+(?:[.,]\d+)*")
def nums(t): return collections.Counter(x.replace(",", "") for x in NUM.findall(norm(t)))

def check(rec, slop):
    h = rec["human"]
    if rec["kind"] == "identity": return None
    if not slop: return "empty"
    ratio = len(slop) / len(h)
    if ratio < 0.7: return "too_short"
    if ratio > 2.3: return "too_long"
    missing = nums(h) - nums(slop)
    if sum(missing.values()) > 0: return "number_missing_in_input"
    extra = nums(slop) - nums(h)
    if sum(extra.values()) > 2: return "extra_numbers"
    if difflib.SequenceMatcher(None, h, slop).ratio() > 0.92: return "too_similar"
    if re.search(r"[〇○]{2}|（提案テーマ）|\(提案テーマ\)", slop): return "placeholder"
    return None

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--show", type=int, default=0); a = ap.parse_args()
    recs = [json.loads(l) for l in open(GEN / "pairs_raw.jsonl")]
    keep, drop = [], []
    for r in recs:
        slop = clean(r["slop"]) if r["kind"] != "identity" else r["slop"]
        why = check(r, slop)
        row = {"prompt": INSTRUCTION + "\n\n" + slop, "completion": r["human"], "id": r["id"], "split": r["split"], "kind": r["kind"],
               "style": r.get("style"), "traits": r.get("traits"), "source": r["source"], "url": r["url"]}
        (drop if why else keep).append({**row, "why": why, "slop_raw": r["slop"]} if why else row)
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
    for r in rnd.sample([k for k in keep if k["kind"] != "identity"], min(a.show, len(keep))):
        print("\n---", r["kind"], r.get("style") or r.get("traits")); print("[in ]", r["prompt"].split("\n\n", 1)[1]); print("[out]", r["completion"])
