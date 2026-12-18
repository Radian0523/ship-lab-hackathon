"""人間が書いた段落を、意味を変えずに「AIっぽく」崩す試し。

    python3 experiments/02_corruption/corrupt.py <ollamaのモデル名> [件数]

崩し方を毎回2〜3個選んで指示する。出力は experiments/02_corruption/out/<モデル名>.jsonl。標準ライブラリのみ。
"""
import json, pathlib, random, re, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
TRAITS = {
    "bold_bullets": "要点を箇条書きにし、各項目の先頭に太字のラベルとコロンを付ける（例: - **背景**: …）。",
    "contrast": "「単なるAではなく、Bである」「AではなくBだ」という対比の言い回しを1〜2回入れる。",
    "stock_phrases": "「鍵となるのは」「注目すべきは」「〜と言えるだろう」「〜が浮き彫りになった」「不可欠である」などの決まり文句を入れる。",
    "closing": "最後に、内容を繰り返すだけの締めの一文を足す（例: このように、〜は〜と言える。）。",
    "metaphor": "「静かに蝕む」「後押しする」「紐解く」「両輪」「土台」などの比喩的な言い回しに置き換える。",
    "hype": "「極めて重要な」「大きな転換点」「力強く」などの大げさな修飾語を足す。",
    "dash": "補足を全角ダッシュ（——）で挟む書き方を1回使う。",
    "headline": "冒頭に「結論から言えば、」などの前置きを置く。",
}
SYSTEM = (
    "あなたは文章を書き換える係です。渡された日本語の段落を、指定された癖を持つ文章に書き換えてください。"
    "事実・数字・固有名詞・年月は一切変えず、新しい事実も足さないでください。"
    "書き換えた文章だけを出力してください。説明や前置きは不要です。"
)

def chat(model, system, user):
    body = {"model": model, "stream": False, "think": False, "options": {"temperature": 0.7, "num_ctx": 4096},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=600))
    return re.sub(r"<think>.*?</think>", "", r["message"]["content"], flags=re.S).strip()

if __name__ == "__main__":
    model, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 5
    rows = [json.loads(l) for l in open(ROOT / "data/raw/paragraphs.jsonl")]
    random.seed(7)
    out_dir = pathlib.Path(__file__).parent / "out"; out_dir.mkdir(exist_ok=True)
    with open(out_dir / (re.sub(r"[^\w.-]", "_", model) + ".jsonl"), "w") as f:
        for r in random.sample(rows, n):
            traits = random.sample(list(TRAITS), random.choice([2, 3]))
            user = "次の癖を持たせてください。\n" + "\n".join("- " + TRAITS[t] for t in traits) + "\n\n段落:\n" + r["text"]
            t = time.time(); slop = chat(model, SYSTEM, user)
            f.write(json.dumps({"url": r["url"], "traits": traits, "human": r["text"], "slop": slop, "sec": round(time.time() - t, 1)}, ensure_ascii=False) + "\n")
            print("traits:", traits, f"({time.time()-t:.1f}s)\n[human]", r["text"], "\n[slop ]", slop, "\n", flush=True)
