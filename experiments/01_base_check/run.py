"""育てる前の小型モデルが、AIっぽい日本語をどこまで直せるかの確認。

    python3 run.py <ollamaのモデル名> [...]

出力は out/<モデル名>.jsonl。標準ライブラリのみ。
"""
import json, re, subprocess, sys, time, urllib.request, pathlib

HERE = pathlib.Path(__file__).parent
LINT = pathlib.Path.home() / ".claude/skills/yomiyasu/scripts/yomiyasu_lint.py"
SYSTEM = (
    "あなたは日本語の文章の校正者です。渡された文章はAIが書いたもので、AIっぽさがあります。"
    "意味・数字・固有名詞は一切変えずに、人が書いたような自然で簡潔な日本語に書き直してください。"
    "太字や絵文字の装飾、決まり文句、大げさな言い回し、中身のない締めの一文は取り除きます。"
    "書き直した文章だけを出力してください。説明は不要です。"
)

def chat(model, text):
    body = {"model": model, "stream": False, "think": False, "options": {"temperature": 0.3, "num_ctx": 4096},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t = time.time()
    r = json.load(urllib.request.urlopen(req, timeout=600))
    out = re.sub(r"<think>.*?</think>", "", r["message"]["content"], flags=re.S).strip()
    return out, time.time() - t

def lint(text):
    r = subprocess.run([sys.executable, "-I", str(LINT), "--json", "-"], input=text, capture_output=True, text=True)
    return json.loads(r.stdout)

def count(d):
    for k in ("findings", "candidates", "issues", "results"):
        if isinstance(d.get(k), list): return len(d[k])
    return None

NUM = re.compile(r"\d[\d,\.]*")
def nums(t): return sorted(x.replace(",", "") for x in NUM.findall(t.translate(str.maketrans("０１２３４５６７８９", "0123456789"))))

if __name__ == "__main__":
    samples = [json.loads(l) for l in open(HERE / "samples.jsonl")]
    (HERE / "out").mkdir(exist_ok=True)
    for model in sys.argv[1:]:
        rows = []
        for s in samples:
            out, sec = chat(model, s["text"])
            b, a = lint(s["text"]), lint(out)
            rows.append({"id": s["id"], "kind": s["kind"], "sec": round(sec, 1), "len_before": len(s["text"]), "len_after": len(out),
                         "lint_before": count(b), "lint_after": count(a), "score_before": b.get("rule_penalty_score"), "score_after": a.get("rule_penalty_score"),
                         "nums_kept": nums(s["text"]) == nums(out), "output": out})
            print(model, s["id"], rows[-1]["sec"], rows[-1]["lint_before"], "->", rows[-1]["lint_after"], "nums_kept" if rows[-1]["nums_kept"] else "NUMS CHANGED", flush=True)
        with open(HERE / "out" / (re.sub(r"[^\w.-]", "_", model) + ".jsonl"), "w") as f:
            for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
