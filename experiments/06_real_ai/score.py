"""実際にAIが書いた文章について、直す前・育てる前・大きいモデル・育てたモデルを比べる。

    python3 experiments/06_real_ai/score.py [名前=ファイル名 ...]     # 例: 6本目=tuned_run6

- 見直し候補の数は yomiyasu（MIT）の検査スクリプトで数える。場所は環境変数 YOMIYASU（既定 ~/.claude/skills/yomiyasu/scripts）。
  候補の数は文章の品質の合否ではない。前後を比べる目安として使う。
- 本文の数字: 箇条書きの番号（1. 2.）、「約800字」のような字数、返事の前置き・補足にある数字は数えない。
- 文体が混ざった: 直す前は です・ます調／である調 のどちらかにそろっていたのに、直したあとは少ないほうの文末が15%を超えた文章。
- 日本語にない漢字: 日本語の文字コード（CP932）に無い漢字が新しく出てきた文章（中国語の混入）。
"""
import collections, difflib, json, os, pathlib, re, subprocess, sys, unicodedata
HERE = pathlib.Path(__file__).parent
LINT = pathlib.Path(os.environ.get("YOMIYASU", pathlib.Path.home() / ".claude/skills/yomiyasu/scripts")) / "yomiyasu_lint.py"
NUM = re.compile(r"\d+(?:[.,]\d+)*")
META = re.compile(r"^\s*(?:※|[（(]?(?:補足|注)[）):：]|\*\*[^*\n]*(?:補足|ポイント|調整|注意)[^*\n]*\*\*|以下[、は]?[^。\n]{0,40}(?:です|ます)。\s*$)")
def body(t):
    """本文だけにする。前置き・補足のかたまり、行頭の番号、字数の表記を除く。"""
    blocks = [b for b in re.split(r"\n\s*\n", t) if not META.match(b)]
    t = re.sub(r"(?m)^\s*(?:\*\*)?\d+[.．)）]\s*", "", "\n\n".join(blocks))
    return re.sub(r"約?\d[\d,]*字", "", t)
def nums(t): return set(x.replace(",", "") for x in NUM.findall(unicodedata.normalize("NFKC", body(t))))
def lint(t): return json.loads(subprocess.run([sys.executable, str(LINT), "--json", "-"], input=t, capture_output=True, text=True).stdout)
def minority(t):
    p = len(re.findall(r"(?:ます|です|ました|でした|ません|でしょう)。", t)); q = len(re.findall(r"(?<!まし)(?<!でし)(?<!くださ)(?<!でしょ)(?:である|た|る|い|だ|う)。", t))
    return min(p, q) / max(1, p + q)
def foreign(src, dst):
    for ch in set(dst) - set(src):
        if "\u4e00" <= ch <= "\u9fff":
            try: ch.encode("cp932")
            except UnicodeEncodeError: return True
    return False

src = {r["id"]: r for r in map(json.loads, open(HERE / "inputs.jsonl")) if r["text"]}  # 空で返ってきたものは除く
cols = [("直す前（AIが書いたまま）", None), ("育てる前の Qwen3.5-4B", "base"), ("大きいモデル＋注意書き", "big"), ("育てたモデル（5本目）", "tuned")]
cols += [tuple(a.split("=", 1)) for a in sys.argv[1:]]
print("| | 見直し候補（1,000字あたり） | 太字 | 箇条書きの行（うち文の形） | 入力との一致度 | 長さ（直す前を1として） | 本文の数字が消えた | 数字が増えた | 文体が混ざった | 日本語にない漢字 | 元の文を残した段落 | 1本あたりの秒数 |")
print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
rules = {}
for label, name in cols:
    if name and not (HERE / f"{name}.jsonl").exists(): continue
    out = {i: json.loads(l) for l in (open(HERE / f"{name}.jsonl") if name else []) for i in [json.loads(l)["id"]]}
    cand = chars = bold = lists = slist = lost = new = mix = frn = kept = 0; secs = []; ratio = []; sim = []; rc = collections.Counter()
    for i, s in src.items():
        o = out[i]["output"] if name else s["text"]
        d = lint(o); cand += d["candidate_count"]; chars += len(o); bold += d["metrics"]["bold_count"]; lists += d["metrics"]["list_lines"]
        # 文の形の箇条書き（「。」で終わる行）。項目だけの一覧（「期間：6か月」）は、地の文に直す対象ではないので分けて数える
        slist += len(re.findall(r"^\s*(?:[-・*]|\d+[.)]|[①-⑳])\s*\S.*。\s*$", o, re.M))
        rc.update(f["rule"] for f in d["findings"])
        ratio.append(len(o) / len(s["text"])); sim.append(difflib.SequenceMatcher(None, s["text"], o).ratio())
        if name:
            lost += bool(nums(s["text"]) - nums(o)); new += bool(nums(o) - nums(s["text"]))
            mix += minority(s["text"]) <= 0.15 < minority(o); frn += foreign(s["text"], o); kept += len(out[i].get("kept", []))
            if "sec" in out[i]: secs.append(out[i]["sec"])
    rules[label] = rc
    f = lambda x: x if name else "–"
    print(f"| {label} | {cand / chars * 1000:.1f} | {bold} | {lists}（{slist}） | {sum(sim) / len(sim):.2f} | {sum(ratio) / len(ratio):.2f} | {f(lost)} | {f(new)} | {f(mix)} | {f(frn)} | {f(kept)} | {f'{sum(secs) / len(secs):.0f}' if secs else '–'} |")
print(f"\n{len(src)}本、直す前は平均{sum(len(r['text']) for r in src.values()) // len(src)}字。\n\n多かった見直し候補（規則名: 件数）")
for label, rc in rules.items(): print(f"- {label}: " + "、".join(f"{k} {v}" for k, v in rc.most_common(6)))
