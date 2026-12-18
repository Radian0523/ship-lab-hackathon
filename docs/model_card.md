---
base_model: Qwen/Qwen3.5-4B
library_name: peft
license: apache-2.0
language:
- ja
pipeline_tag: text-generation
tags:
- lora
- japanese
- rewriting
---

# ノンスロップ（Qwen3.5-4B 用 LoRA アダプター）

AIが書いた日本語の文章を、意味・数字・固有名詞・文体を変えずに、人が書いたように読める文章へ書き直すための LoRA アダプター。[Adaption](https://adaptionlabs.ai/) の AutoScientist で学習した。

アプリ、学習データの作り方、評価の記録: https://github.com/Radian0523/ship-lab-hackathon

第2回 ShipLab Hackathon（2026-12-14〜12-21）の個人参加作品。

## 使い方

`Qwen/Qwen3.5-4B` に重ねて使う。**`AutoModelForImageTextToText` で読み込むこと。** 文章専用の形（`AutoModelForCausalLM`）だと層の名前が合わず、アダプターが警告だけで無視される。

```python
import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import PeftModel

BASE = "Qwen/Qwen3.5-4B"
tok = AutoTokenizer.from_pretrained(BASE)
model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.float16).to("mps")
model = PeftModel.from_pretrained(model, "radian0523/nonslop-qwen3.5-4b-lora").eval()

INSTRUCTION = "次の文章を、意味・数字・固有名詞を変えずに、人が書いたような自然で簡潔な日本語に書き直してください。書き直した文章だけを出力してください。"
msgs = [{"role": "user", "content": INSTRUCTION + "\n\n" + "（1段落ぶんの文章）"}]
text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
ids = tok(text, return_tensors="pt").to("mps")
out = model.generate(**ids, max_new_tokens=600, do_sample=False)
print(tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True))
```

- 指示文は学習時と同じものを使う。
- 入力は1段落ずつ（120〜450字ほど）。複数の段落をまとめて渡すと、要約して内容を落とす。
- 見出し、項目だけの箇条書き、AIから利用者への連絡（「※全体で約530字です」）は渡さない。上のリポジトリのアプリは、これらを切り離し、数字が消えた段落などは元の文を残す。

## 学習

| 項目 | 内容 |
| --- | --- |
| 元のモデル | Qwen/Qwen3.5-4B（Apache-2.0） |
| 方法 | LoRA（r=64、alpha=128、dropout 0.05）、4エポック、学習率 2e-4 |
| データ | 3,383組。人が書いた白書の段落を、別のモデルでAI風に書き換え、「AI風の版 → 元の段落」を学ばせた。約1割は、人の文をそのまま返す組 |
| 手本の出典 | 総務省「情報通信白書」、環境省「環境白書・循環型社会白書・生物多様性白書」（令和元年〜3年版）。公共データ利用規約（第1.0版）にもとづく利用 |

## 評価

学習に使っていない100件（白書の段落をAI風にしたもの）:

| | 数字が消えた | 文体が変わった（81件中） | AIっぽさの目印（1件あたり、入力は2.7） |
| --- | --- | --- | --- |
| 元のモデル | 12 | 27 | 1.9 |
| このアダプター | 5 | 1 | 0.1 |

人が書いた文20件は、19件をそのまま返した。

## 限界

- 手本が官公庁の白書だけなので、文体が報告書に寄る。
- 主語を書き足す、否定や範囲を取り違える（「〜に限らず」→「〜ではなく」）といった、意味の取り違えが起きることがある。出力は人が確かめること。
- 実際にAIが書いた文書では、変える量は少ない。
- 日本語の報告書・提案書の地の文だけを想定している。
