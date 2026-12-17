"""実際にAIが書いた文章について、直す前・育てる前・大きいモデル・育てたモデルを比べる。

    python3 experiments/06_real_ai/score.py

- 見直し候補の数は yomiyasu（MIT）の検査スクリプトで数える。場所は環境変数 YOMIYASU（既定 ~/.claude/skills/yomiyasu/scripts）。
- 「数字が消えた」には、箇条書きの番号（1. 2.）や、AIの返事の前置きにある字数（約800字）が消えた場合も入る。
- 候補の数は文章の品質の合否ではない。前後を比べる目安として使う。
"""
import collections, json, os, pathlib, re, subprocess, sys, unicodedata
HERE = pathlib.Path(__file__).parent
LINT = pathlib.Path(os.environ.get("YOMIYASU", pathlib.Path.home() / ".claude/skills/yomiyasu/scripts")) / "yomiyasu_lint.py"
NUM = re.compile(r"\d+(?:[.,]\d+)*")
def nums(t): return set(x.replace(",", "") for x in NUM.findall(unicodedata.normalize("NFKC", t)))
def lint(t):
    d = json.loads(subprocess.run([sys.executable, str(LINT), "--json", "-"], input=t, capture_output=True, text=True).stdout)
    return d
def register(t):
    p = len(re.findall(r"(?:ます|です|ました|でした|ません)。", t)); q = len(re.findall(r"(?:である|た|る|い|だ)。", t))
    return "polite" if p > q else "plain"

src = {r["id"]: r for r in map(json.loads, open(HERE / "inputs.jsonl")) if r["text"]}  # 空で返ってきたものは除く
cols = [("直す前（AIが書いたまま）", None), ("育てる前の Qwen3.5-4B", "base"), ("大きいモデル＋注意書き", "big"), ("育てたモデル", "tuned")]
print("| | 見直し候補（1,000字あたり） | 太字 | 箇条書きの行 | 長さ（直す前を1として） | 数字が消えた文章 | 数字が増えた文章 | 文体が変わった文章 | 1本あたりの秒数 |")
print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
rules = {}
for label, name in cols:
    if name and not (HERE / f"{name}.jsonl").exists(): continue
    out = {i: r["text"] for i, r in src.items()} if not name else {json.loads(l)["id"]: json.loads(l) for l in open(HERE / f"{name}.jsonl")}
    cand = chars = bold = lists = lost = new = reg = 0; secs = []; ratio = []; rc = collections.Counter()
    for i, s in src.items():
        o = out[i] if not name else out[i]["output"]
        d = lint(o); cand += d["candidate_count"]; chars += len(o); bold += d["metrics"]["bold_count"]; lists += d["metrics"]["list_lines"]
        rc.update(f["rule"] for f in d["findings"])
        ratio.append(len(o) / len(s["text"]))
        if name:
            lost += bool(nums(s["text"]) - nums(o)); new += bool(nums(o) - nums(s["text"])); reg += register(o) != register(s["text"])
            if "sec" in out[i]: secs.append(out[i]["sec"])
    rules[label] = rc
    print(f"| {label} | {cand / chars * 1000:.1f} | {bold} | {lists} | {sum(ratio) / len(ratio):.2f} | {lost if name else '–'} | {new if name else '–'} | {reg if name else '–'} | {sum(secs) / len(secs):.0f} |" if secs else
          f"| {label} | {cand / chars * 1000:.1f} | {bold} | {lists} | {sum(ratio) / len(ratio):.2f} | {lost if name else '–'} | {new if name else '–'} | {reg if name else '–'} | – |")
print(f"\n{len(src)}本、直す前は平均{sum(len(r['text']) for r in src.values()) // len(src)}字。\n\n多かった見直し候補（規則名: 件数）")
for label, rc in rules.items(): print(f"- {label}: " + "、".join(f"{k} {v}" for k, v in rc.most_common(6)))
