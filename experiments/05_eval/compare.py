"""infer_hf.py の出力（複数）を、同じものさしで比べる。標準ライブラリのみ。

    python3 experiments/05_eval/compare.py 名前=出力.jsonl [名前=出力.jsonl ...]
"""
import collections, difflib, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "data"))
from build_dataset import slop_markers, nums

INS = "書き直した文章だけを出力してください。"
def sim(a, b): return difflib.SequenceMatcher(None, a, b).ratio()
def polite(t): return len(re.findall(r"(?:ます|です|ました|でした|ません)。", t)) > len(re.findall(r"(?<!まし)(?<!でし)(?<!くださ)(?:である|た|る|い|だ)。", t))
for arg in sys.argv[1:]:
    name, path = arg.split("=", 1)
    rows = [json.loads(l) for l in open(path)]
    by = collections.defaultdict(list)
    for r in rows:
        inp, out, ref = r["prompt"].split(INS, 1)[1].strip(), r["tuned"], r.get("reference") or ""
        by[r.get("kind") or "all"].append(dict(
            to_in=sim(inp, out), to_ref=sim(ref, out) if ref else None, length=len(out) / len(ref) if ref else len(out) / len(inp),
            copy=sim(inp, out) > 0.98, lost=sum((nums(inp) - nums(out)).values()), extra=sum((nums(out) - nums(inp)).values()),
            marks_in=slop_markers(inp), marks_out=slop_markers(out), register=polite(inp) != polite(out)))
    by["全体"] = [x for v in list(by.values()) for x in v]
    print(f"\n== {name}（{len(rows)}件）")
    for k, v in by.items():
        m = lambda key: sum(x[key] for x in v if x[key] is not None) / max(1, sum(x[key] is not None for x in v))
        print(f"{k:9} n={len(v):3} 原文との一致 {m('to_ref'):.2f}  入力との一致 {m('to_in'):.2f}  長さ(対原文) {m('length'):.2f}  丸写し {sum(x['copy'] for x in v):2}"
              f"  数字が消えた件数 {sum(x['lost'] > 0 for x in v):2}  増えた件数 {sum(x['extra'] > 0 for x in v):2}  目印 {m('marks_in'):.1f}→{m('marks_out'):.1f}  文体が変わった {sum(x['register'] for x in v):2}")
