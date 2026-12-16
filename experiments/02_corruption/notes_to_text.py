# /// script
# requires-python = ">=3.10"
# dependencies = ["adaption>=0.16.0", "python-dotenv"]
# ///
"""人間の段落 → 事実のメモ → 大きいモデルが書いた文章（AIっぽい版）を作る試し。

    uv run experiments/02_corruption/notes_to_text.py <推論モデルID> [件数] [plain|report|proposal|explain]

Adaption の推論API（クレジットを少し使う）。癖は指定せず、モデル本来の書き方を出させる。
出力は experiments/02_corruption/out/n2t_<モデルID>.jsonl。
"""
import json, pathlib, random, re, sys, time
from adaption import Adaption
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
client = Adaption(timeout=240, max_retries=1)

NOTES = (
    "次の段落に書かれている事実を、箇条書きのメモにしてください。"
    "数字・固有名詞・年月・引用は正確に写し、元の言い回しや文の順序は残さず、体言止めの短い項目にします。"
    "段落にない情報は足さないでください。メモだけを出力してください。"
)
# 書かせ方。ふつうの利用者が頼むような指示にして、モデル本来の書き方（AIっぽさ）を出させる
WRITES = {
    "plain": "次のメモの内容を、レポートの本文として1段落の文章にまとめてください。メモにない事実は足さないでください。",
    "report": "以下のメモをもとに、大学のレポートの一節を書いてください。読み手に伝わるように、わかりやすくまとめてください。",
    "proposal": "以下のメモをもとに、提案資料の「背景」の節を書いてください。説得力のある文章にしてください。",
    "explain": "以下のメモの内容を、詳しくない人にもわかるように説明してください。",
}

def ask(model, instructions, text):
    r = client.responses.create(model=model, instructions=instructions, input=text)
    return r.output_text.strip(), getattr(r, "usage", None)

if __name__ == "__main__":
    model, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4
    style = sys.argv[3] if len(sys.argv) > 3 else "report"
    rows = [json.loads(l) for l in open(ROOT / "data/raw/paragraphs.jsonl")]
    random.seed(11)
    out = pathlib.Path(__file__).parent / "out"; out.mkdir(exist_ok=True)
    with open(out / ("n2t_" + re.sub(r"[^\w.-]", "_", model) + "_" + style + ".jsonl"), "w") as f:
        for r in random.sample(rows, n):
            t = time.time()
            notes, u1 = ask(model, NOTES, r["text"])
            slop, u2 = ask(model, WRITES[style], notes)
            f.write(json.dumps({"url": r["url"], "human": r["text"], "notes": notes, "slop": slop, "sec": round(time.time() - t, 1)}, ensure_ascii=False) + "\n")
            cost = sum(getattr(u, "cost", 0) or 0 for u in (u1, u2))
            print(f"({time.time()-t:.1f}s, cost={cost:.5f})\n[human] {r['text']}\n[slop ] {slop}\n", flush=True)
