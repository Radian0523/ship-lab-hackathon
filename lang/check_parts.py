"""データ作りの子エージェントが書いた JSONL を検査する。

    python3 lang/check_parts.py data/generated/own_parts/say_0.jsonl

行ごとに、辞書と骨組みの決まりに合うかを見て、合わない行と理由を出す。最後に件数をまとめる。
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lang import check, words

def row_error(d, kind):
    if not isinstance(d.get("frames"), list) or not 1 <= len(d["frames"]) <= 2: return "frames は1〜2個のリスト"
    if kind == "reply":
        if not isinstance(d.get("q"), str) or not d["q"].strip(): return "q がない"
        if not isinstance(d.get("ja"), str) or not d["ja"].strip(): return "ja がない"
    else:
        if not isinstance(d.get("ja"), str) or not isinstance(d.get("lit"), str): return "ja と lit が要る"
    for f in d["frames"]:
        if not isinstance(f, dict): return "frame がオブジェクトでない"
        try: e = check(f)
        except Exception as ex: e = f"読めない: {ex}"
        if e: return e
    ws = words(d["frames"])
    if not 1 <= len([w for w in ws if w != "/"]) <= 14: return "語が多すぎる"
    return None

if __name__ == "__main__":
    ok = ng = 0
    for path in sys.argv[1:]:
        kind = "reply" if pathlib.Path(path).name.startswith("reply") else "say"
        for i, line in enumerate(open(path, encoding="utf-8"), 1):
            if not line.strip(): continue
            try: d = json.loads(line)
            except Exception: print(f"{path}:{i} JSONでない"); ng += 1; continue
            e = row_error(d, kind)
            if e: print(f"{path}:{i} {e}"); ng += 1
            else: ok += 1
    print(f"合格 {ok} / 不合格 {ng}")
