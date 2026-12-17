"""inputs.jsonl の文章を、動いているアプリ（app/server.py）に書き直させる。育てたモデルと、育てる前のモデルの両方。

    python3 experiments/06_real_ai/run.py [tuned] [base]    # → tuned.jsonl, base.jsonl

文章は複数の段落からなるので、アプリの「段落ごとに区切って直す」処理もあわせて試すことになる。
"""
import json, pathlib, sys, urllib.request
HERE = pathlib.Path(__file__).parent
URL = "http://127.0.0.1:8765/api/rewrite"

def rewrite(text, base):
    req = urllib.request.Request(URL, data=json.dumps({"text": text, "base": base}).encode(), headers={"Content-Type": "application/json"})
    outs, sec, n = [], 0.0, 0
    for line in urllib.request.urlopen(req, timeout=1800):
        e = json.loads(line)
        if e["type"] == "start": n = len(e["chunks"])
        if e["type"] == "end": outs.append(e["output"]); sec += e["sec"]
    return "\n\n".join(outs), round(sec, 1), n

rows = [r for r in map(json.loads, open(HERE / "inputs.jsonl")) if r["text"]]
for name, base in [x for x in (("tuned", False), ("base", True)) if len(sys.argv) < 2 or x[0] in sys.argv[1:]]:
    with open(HERE / f"{name}.jsonl", "w") as f:
        for r in rows:
            out, sec, n = rewrite(r["text"], base)
            f.write(json.dumps({"id": r["id"], "kind": r["kind"], "output": out, "sec": sec, "chunks": n}, ensure_ascii=False) + "\n"); f.flush()
            print(name, r["id"], len(r["text"]), "→", len(out), f"{sec}秒 {n}かたまり", flush=True)
