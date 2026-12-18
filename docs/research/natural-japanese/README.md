# AIの日本語を「エンジニアが書いた日本語」に直す小型モデル — 事前調査

調査日: 2026-12-14 / ステータス: 案の検討中（未決定）

テーマ「2026」に対する案。Claude Code などのコーディングAIが書く不自然な日本語を、日本人エンジニアが書いたような文章に直す小型モデルを Adaption で学習する。

- 数字と引用は各出典のもの。X の投稿は直接読めず、検索結果や引用記事経由。
- 「推測」と書いた所は出典がない。

## 1. 問題は実在するか

**実在する。2026年に入ってから報告が急増している。** 主に Claude Code（Opus 4.7〜5.5、Fable）と Codex。

### 報告されている不自然さの種類

| 種類 | 例（不自然 → 自然） | 出典 |
| --- | --- | --- |
| A. 定着したカタカナ語・漢語を和語や漢字1字に直訳 | 旗→フラグ、枝→ブランチ、道→path、口→API、印→フラグ、版→バージョン、題→タイトル、門→ゲート、根因→根本原因、基準線→ベースライン | [yomiyasu calques](https://github.com/nanaism/yomiyasu/blob/main/references/calques.md), [mokume#3698](https://github.com/mokume-metal/mokume/issues/3698), [akm#135](https://github.com/akm/claude-plugins/issues/135), [devbasex#1166](https://github.com/devbasex/ai-plugins/issues/1166) |
| B. 英語の用語・慣用句を妙な漢語に直訳 | 正本→定義元、契約→仕様、配線→接続、再試します→再試行します、コストを解消→削減 | [note](https://note.com/tata_15/n/ne474b9c4d58e), [maatlog#19](https://github.com/usaturn/maatlog/issues/19), [claude-code#27347](https://github.com/anthropics/claude-code/issues/27347) |
| C. 比喩の動詞・擬人化 | 静かに壊れる、地味に効く、〜側に倒す、1つずつ潰す、解像度が上がる | [algoartis](https://zenn.dev/algoartis/articles/0b1c731881b25c) |
| D. 圧縮しすぎ・名詞の連続・体言止め | 保守性担保機能の形骸化の防止。／保存先は S3。リージョンは東京。 | [Qiita](https://qiita.com/megmogmog1965/items/4b668265025cf97ea843) |
| E. 古典的な翻訳調・変なカタカナ | 期限をコンファームしてください、〜することができます | [Qiita](https://qiita.com/r-takashi/items/f2d402172e38d929f6f7) |
| F. 書式と言い回しの癖 | 太字ラベル＋コロンの箇条書き、全角ダッシュ、「AではなくB」 | [textlint preset](https://github.com/textlint-ja/textlint-rule-preset-ai-writing), [coji](https://zenn.dev/coji/articles/natural-japanese-ai-smell-lint) |
| G. 読点・敬語の過剰 | 今日は、駅で／させていただくことになりましたので | [nihongo](https://github.com/AnIT012/nihongo) |

- いま一番多い不満は、古典的な翻訳調（E）ではなく、**カタカナ語を和語に訳しすぎる（A）と比喩の動詞（C）**。
- 「英語で書かない」と指示すると、カタカナ語まで避けて A が悪化するという報告が複数ある。

### プロンプトやルールで直るか

**部分的に直るが、副作用と揺り戻しがある。**

- 禁止語リストは機械的な言い換えを生む（地味に効く→効果を発揮する）。
- 禁止した語は21%減ったが、名前のついていない癖は7%増えたという計測がある（[claude-code#77136](https://github.com/anthropics/claude-code/issues/77136) のコメント。同issueは👍445）。
- CLAUDE.md のルールは文脈が長くなると効かなくなる。同じモデルに検査させると自分の文章を通してしまう。
- エージェントはrepo内の既存文書の文体を真似るので、変な言い回しが自己増殖する。
- スキル比較（54回の実行）: AIっぽさをよく消すスキルほど、根拠のない内容を足す。yomiyasu は意味の変化が最も少ないが、約20.6万トークンかかる（[Qiita](https://qiita.com/piro_to9854/items/d9333d5d5f2f26bc71d4)）。

### どのくらい広がっているか

- 対策ツールのスター数: yomiyasu 約3.8k、natural-japanese 約2.1k、textlint プリセット 約1.2k。
- 2026年7〜12月に企業の技術ブログを含む記事が約10本。「Claude語」「AI臭」と名前がついている。
- 推測: 不具合報告よりも、対策ツールの利用という形で表に出ている。

## 2. 手元のログでの確認

過去の Claude Code の日本語応答 約1.9万件（約886万字）を単語で検索した。

- 直訳の実例はある: 「止めておく旗 `Holding` を足す」「煙テスト修正が効いた」「`resultPoster` に配線」「上のノブで調整」「有望なものだけに回す門番」「動作確認用の足場です」。
- **単語検索では数えられない。** 「旗」10件のうち直訳は1件で、残りは本物の旗。「足場」「継ぎ目」「出荷」も大半は正しい用法。辞書の置き換えでは直せないことの裏づけになる。
- 頻度が高いのは記号と構文: 全角ダッシュ 1,533件、「〜ではなく、〜」597件。

## 3. 先行事例

### すでにあるもの

| 種類 | 例 | こちらとの違い |
| --- | --- | --- |
| プロンプト・スキル | [yomiyasu](https://github.com/nanaism/yomiyasu), [natural-japanese](https://github.com/coji/natural-japanese), [japanese-humanizer](https://github.com/geonwoo-jeong/japanese-humanizer), [humanizer-ja](https://github.com/gonta223/humanizer-ja) | 学習したモデルを持たない。直すのは大きいモデル |
| 検出ルール | [textlint-rule-preset-ai-writing](https://github.com/textlint-ja/textlint-rule-preset-ai-writing) | 検出のみ |
| 英語の学習済みモデル | [Unslopper](https://huggingface.co/N8Programs/Unslopper-GGUF)（人間の文章をLLMで崩し、逆向きを学習。Apache-2.0） | 英語の小説のみ。質の点数は 8.60→7.96 に下がった |
| 研究 | [Do LLMs Have an English Accent?](https://arxiv.org/abs/2410.15956)（ACL 2025。英語経由の訳し戻しで不自然な文を作り学習）、[Translationese-index](https://arxiv.org/abs/2507.12260)（自然さの自動指標） | 仏・中のみ。日本語は未検証 |

### 一番近い事例（失敗の報告）

[Qwen3-4B の LoRA で文体を直す実験](https://lilting.ch/articles/qwen3-style-corrector-lora-sft)（個人ブログ、2026-07）。自分の記事の修正履歴799件で学習。モデルは非公開。

| 起きたこと | こちらでの対策 |
| --- | --- |
| `eval_loss` などコード中の名前まで日本語に訳した | コード・識別子・数字の一致をプログラムで検査。「変えてはいけない例」を学習データに入れる |
| 1文ずつ渡すと事実を作り話した | 段落単位で渡す |
| 直し足りない（比喩や決まり文句が残った） | 「そのまま返す」例と強く崩した例を混ぜる |

### 見つからなかったもの（残っている空白）

- 日本語の技術文で「不自然 → 自然」のペアになった公開データ
- 公開された日本語用の小型モデル
- 数字で測った評価（既存の日本語ツールはどれも評価結果を出していない）
- コード・識別子・数字を壊さないことの検証

## 4. 見立て

**やる価値はある。ただし「品質で勝つ」とは言えない。**

- 品質だけなら「大きいモデル＋yomiyasu」が最も強い比較相手で、小型モデルが勝つのは難しい（推測）。
- 小型モデルの売り: 手元で動く、速い、トークンを使わない（yomiyasu は約20万トークン）、自分の文章を自分で通してしまう問題がない、コードを壊さないことを検査済み。
- 評価セットと評価方法を作って公開するだけでも、空白を埋める成果になる。

### 比較対象（評価に入れる）

1. 何もしない（元の出力）
2. 大きいモデル＋yomiyasu（最強の比較相手）
3. 同じ小型モデルを学習なしで、プロンプトだけ（公平な対照）
4. 学習した小型モデル

### 評価方法の候補

- ブラインドの一対比較（人が読んでどちらが自然か）
- textlint プリセットと yomiyasu の検査の指摘数（前後）
- コード・識別子・数字の完全一致チェック
- 実際の Claude Code 出力を評価用に取り分ける（LLM で崩した文だけで評価しない）

### データの権利

| 出典 | 状態 |
| --- | --- |
| [Kubernetes 日本語ドキュメント](https://github.com/kubernetes/website) | CC BY 4.0。翻訳文なので手本としてはやや弱い |
| [MDN 日本語版](https://github.com/mdn/translated-content) | CC BY-SA 2.5。派生データにも同じ条件がかかる。翻訳文 |
| Zenn・Qiita | 著者に権利があり、そのままの再配布は不可。著者のrepoにライセンスがあるものだけ使える |
| 日本語で書かれたOSSのドキュメント、自分の文章 | 手本として最良。repoごとにライセンスを確認 |

### 主なリスク

- LLM で崩した文と、実際の Claude Code の癖がずれる。
- 英語経由の訳し戻しで作れるのは翻訳調だけ。和語への訳しすぎ（A）や書式の癖（F）は、別の崩し方が必要。
- 直しすぎ・直し足りない。
- 対応VLMの問題はない（テキストのみ）が、小型モデルの日本語力が足りない可能性。CyberAgent の翻訳モデルは「Qwen3 より自然」という理由で Sarashina を基にしているという記述がある（検索結果のみ、未確認）。Adaption の対応モデルに日本語特化モデルはない。

## 未確認

- 文賢・Shodo・Typoless の機能ページ
- X の投稿本文（引用経由のみ）
- Qiita 7万記事の調査の原典
- Hugging Face の網羅的な検索（無名の日本語モデルがある可能性は残る）
