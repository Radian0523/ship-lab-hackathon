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
- conlang
- translation
---

# 妖精のことば（Qwen3.5-4B 用 LoRA アダプター）

この世にない言語「妖精のことば」（121語。作者が語彙・語の形・文法・文字を一から作った）を覚えさせた LoRA アダプター。辞書をプロンプトに入れなくても、この言葉と日本語を行き来できる。[Adaption](https://adaptionlabs.ai/) の AutoScientist で学習した。

アプリ、言語の定義、学習データの作り方、評価の記録: https://github.com/Radian0523/ship-lab-hackathon

第2回 ShipLab Hackathon（2026-12-14〜12-21）の個人参加作品。

## できること

指示文を3つ覚えている。答えは「本体／対応／語順」の3段で返る。

| 仕事 | 指示文 |
| --- | --- |
| 日本語 → この言葉 | `次の日本語の文を、妖精のことばに直してください。` |
| この言葉 → 日本語 | `次の妖精のことばの文を、日本語に訳してください。` |
| 話しかけ → 妖精の返事 | `あなたは、妖精のことばしか話さない妖精です。次の話しかけに、妖精のことばで返事をしてください。` |

指示文のあとに空行を1つ置き、本文を続ける。語はローマ字の音節で書く（花 = `nuvora`）。辞書と文法は上のリポジトリの `lang/lang.py`。

## 使い方

`Qwen/Qwen3.5-4B` に重ねて使う。**`AutoModelForImageTextToText` で読み込むこと。** 文章専用の形（`AutoModelForCausalLM`）だと層の名前が合わず、アダプターが警告だけで無視される。

```python
import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

base = "Qwen/Qwen3.5-4B"
tok = AutoTokenizer.from_pretrained(base)
model = AutoModelForImageTextToText.from_pretrained(base, dtype=torch.float16).to("mps")
model = PeftModel.from_pretrained(model, "radian0523/fairy-language-qwen3.5-4b-lora").eval()

msgs = [{"role": "user", "content": "次の日本語の文を、妖精のことばに直してください。\n\n昨日、森で美しい花を見た。"}]
text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
ids = tok(text, return_tensors="pt").to("mps")
out = model.generate(**ids, max_new_tokens=200, do_sample=False)
print(tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True))
```

## 評価

学習に出てこない語の並びで、育てる前のモデル（辞書と文法をプロンプトに丸ごと渡したもの）と比べた。各30問、機械で採点。

| | 辞書を渡した Qwen3.5-4B | このアダプター（辞書なし） |
| --- | --- | --- |
| 日本語を書く：完全に正しい | 0% | 97% |
| 書いた文が文法を守った割合 | 16% | 100% |
| この言葉を読む：語の意味が正しい | 46% | 99% |

Adaption の勝率（育てる前のモデルに勝った割合）は 0.80。

## 学習

- データ: 12,799行（日本語→この言葉 7,751、この言葉→日本語 4,238、妖精の返事 810）。例文は Claude に「日本語の文」と「意味の骨組み」を書かせ、語の並びはスクリプトが文法どおりに作った。
- 設定: LoRA r=64、alpha=128、dropout 0.05、学習率 2e-4、4エポック。

## 限界

- 121語の小さな言葉。返事は問いからずれることがある。
- 動作を確かめたのは Apple Silicon の Mac だけ。
