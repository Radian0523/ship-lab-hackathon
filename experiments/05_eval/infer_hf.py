# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["torch", "transformers", "peft", "accelerate", "pillow", "torchvision"]
# ///
"""育てる前のモデルと、Adaption で育てたアダプターを重ねたモデルで、同じ文章を書き直させて比べる。

    uv run experiments/05_eval/infer_hf.py <アダプターのフォルダ> <入力jsonl> <出力jsonl> [件数]

入力は {"id", "text"} か {"id", "prompt", "completion"}。手元（Apple Silicon の MPS）で動かす。
"""
import json, os, sys, time, torch
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import PeftModel

BASE = "Qwen/Qwen3.5-4B"
INSTRUCTION = "次の文章を、意味・数字・固有名詞を変えずに、人が書いたような自然で簡潔な日本語に書き直してください。書き直した文章だけを出力してください。"
adapter, src, dst = sys.argv[1], sys.argv[2], sys.argv[3]
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 0
rows = [json.loads(l) for l in open(src)]
if limit: rows = rows[:limit]

tok = AutoTokenizer.from_pretrained(BASE)
dev = "mps" if torch.backends.mps.is_available() else "cpu"
# Adaption は画像も読める形（Qwen3_5ForConditionalGeneration）で学習するので、同じ形で読み込む。
# 文章専用の形（AutoModelForCausalLM）だと層の名前が合わず、アダプターが黙って無視される。
model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.float16).to(dev).eval()

def gen(m, prompt):
    msgs = [{"role": "user", "content": prompt}]
    try: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError: text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(text, return_tensors="pt").to(dev)
    t = time.time()
    with torch.no_grad():
        out = m.generate(**ids, max_new_tokens=700, do_sample=False)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip(), time.time() - t

prompts = [r["prompt"] if "prompt" in r else INSTRUCTION + "\n\n" + r["text"] for r in rows]
res = [{"id": r.get("id"), "kind": r.get("kind"), "prompt": p, "reference": r.get("completion")} for r, p in zip(rows, prompts)]
for x in ([] if os.environ.get("SKIP_BASE") else res):  # SKIP_BASE=1 で育てる前の出力を省く
    x["base"], x["base_sec"] = gen(model, x["prompt"]); print("base", x["id"], round(x["base_sec"], 1), flush=True)
import warnings
with warnings.catch_warnings(record=True) as w:
    warnings.simplefilter("always")
    tuned = PeftModel.from_pretrained(model, adapter).eval()
    if any("missing adapter keys" in str(x.message) for x in w):
        sys.exit("アダプターの層の名前が合っていません。読み込み方を確認してください。")
for x in res:
    x["tuned"], x["tuned_sec"] = gen(tuned, x["prompt"]); print("tuned", x["id"], round(x["tuned_sec"], 1), flush=True)
with open(dst, "w") as f:
    for x in res: f.write(json.dumps(x, ensure_ascii=False) + "\n")
print("saved", dst)
