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

解読ゲーム p-victory のノートの言語（82語。助詞も活用もなく、語順だけで意味を作る）を覚えさせた LoRA アダプター。辞書をプロンプトに入れなくても、この言葉と日本語を行き来できる。[Adaption](https://adaptionlabs.ai/) の AutoScientist で学習した。

アプリ、学習データの作り方、評価の記録: https://github.com/Radian0523/ship-lab-hackathon

第2回 ShipLab Hackathon（2026-12-14〜12-21）の個人参加作品。

**単語の答えを含む。** p-victory をこれから遊ぶ人には、ネタバレになる。

## できること

指示文を3つ覚えている。答えは「本体／対応／語順」の3段で返る。

| 仕事 | 指示文 |
| --- | --- |
| 日本語 → この言葉 | `次の日本語の文を、ノートの言語に直してください。` |
| この言葉 → 日本語 | `次のノートの言語の文を、日本語に訳してください。` |
| 話しかけ → 妖精の返事 | `あなたは、ノートの言語しか話さない妖精です。次の話しかけに、ノートの言語で返事をしてください。` |

この言葉は、文字1つに音節1つを当てた「読み」で書く（彼女 = `teyune`、救う = `tekahone`）。ゲームの文字コードとの対応は、上のリポジトリの `lang/lang.py`。

## 使い方

`Qwen/Qwen3.5-4B` に重ねて使う。**`AutoModelForImageTextToText` で読み込むこと。** 文章専用の形（`AutoModelForCausalLM`）だと層の名前が合わず、アダプターが警告だけで無視される。

```python
import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import PeftModel

BASE = "Qwen/Qwen3.5-4B"
tok = AutoTokenizer.from_pretrained(BASE)
model = AutoModelForImageTextToText.from_pretrained(BASE, dtype=torch.float16).to("mps")
model = PeftModel.from_pretrained(model, "radian0523/fairy-words-qwen3.5-4b-lora").eval()

prompt = "あなたは、ノートの言語しか話さない妖精です。次の話しかけに、ノートの言語で返事をしてください。\n\nあなたは誰？"
text = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
ids = tok(text, return_tensors="pt").to("mps")
out = model.generate(**ids, max_new_tokens=220, do_sample=False)
print(tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True))
# 返事: la negiso / la mone nuyulate misalabe
# 訳: 私は妖精だ。私はこの遺跡にいる。
# 対応: la=私 / negiso=妖精 / …
```

## 学習

| 項目 | 内容 |
| --- | --- |
| 元のモデル | Qwen/Qwen3.5-4B（Apache-2.0） |
| 方法 | LoRA（r=64、alpha=128、dropout 0.05）、4エポック、学習率 2e-4 |
| データ | 12,537行（日本語 → この言葉 8,056、この言葉 → 日本語 3,773、妖精の返事 708）。例文と訳は Claude に書かせ、辞書にない語を含む行は機械で落とした |
| 言葉の出典 | p-victory（チーム TOMSNtomsn）の82語と、ノートの108文から読み取った語順の規則。ノートの108文は学習に入れていない |

## 評価

学習に出てこない語の並びと、ノートの本物の文。各30問。答えは辞書と照らして機械で採点した。

| | 書く：語の重なり（F1） | ノートの本物の文：語の意味 | 返事：辞書の語だけ |
| --- | --- | --- | --- |
| 育てる前に、辞書と文法をプロンプトで渡す | 0.33 | 85% | 30% |
| このアダプター（辞書は渡さない） | 0.96 | 99% | 100% |

Adaption の勝率（育てる前のモデルに勝った割合）は 0.92。

## 限界

- 82語の小さな言葉。覚えること自体は難しくない。
- 妖精の返事は、意味が通らないことがある。
- 語順の規則は、ノートの文から作者が読み取って決めたもの。
