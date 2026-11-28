# 背景と議論の経緯

## 1. 議論の推移

1. AdaptionでPSD→Live2D専用AIを学習できるか。PSD解析と実ファイル操作は通常プログラム、意味認識・設計判断はAIという分担を想定。
2. 最大の問題は学習データ。既存モデルのLoRA/QLoRAなら少量でも実験可能だが、学習に成功する件数はタスク依存。
3. 企業秘密は外部クラウドへ出せない場合がある。オンプレミス、BYOC、自社GPU、ローカル学習が代替。公開素材でもAI学習・第三者送信の許諾が必要。
4. Live2D公式サンプルから頂点変形等を抽出し、構造を保ったデータ拡張を検討。
5. ShipLab HackathonのAdaptionクレジットを利用したPoCを検討。
6. Bunraku等の先行研究を発見。Live2D専用生成という成果自体より、他領域に転用できる方法論を重視する方針へ。
7. 生成より評価に注目。正常な完成品を意図的に壊すことで欠陥の場所・操作の教師信号が得られる。汎用LLMに修正を任せる。
8. 生成学習と評価学習の比較へ発展。どちらがデータ効率・転用可能性・品質改善に優れる条件を持つかが研究課題。

## 2. Adaptionの位置づけ

AdaptionのAdaptive Dataはデータの適応・改善、AutoScientistはモデル選択・学習・評価等の自動化を担う。今回の独自性は学習基盤ではなく、データ生成と評価の設計に置く。

- [対応モデル・最小データ件数](https://docs.adaptionlabs.ai/autoscientist/supported-models/)
- [AutoScientist quickstart](https://docs.adaptionlabs.ai/autoscientist-quickstart/)
- [データ拡張](https://docs.adaptionlabs.ai/autoscientist/data-augmentation/)
- [アプリ操作手順](https://docs.adaptionlabs.ai/runbooks/autoscientist-app-walkthrough/)

会話時の目安は通常SFT 1,000件、一部大型モデル10,000件、DPO 12,000件。実際はモデルごとの要件に従い、マルチモーダルは1,000行超が必要との案内もある。標準拡張はマルチモーダルに未対応とされるため、自前生成を前提とする。標準拡張で専門領域固有の正解が自動で増えるとは限らない。学習費用・所要時間・対応する画像形式・チェックポイント出力を実行前に確認する。

## 3. データ保護と計算資源

通常のクラウド学習ではデータが事業者の処理環境に渡る。二次利用しないこと、従業員アクセスが制限されること、外部送信そのものが禁止されていないことは別の条件。Adaptionのオンプレミス/BYOC、保存期間、削除、サブプロセッサ、二次学習、契約条件は確証なし。機密データは許可・契約確認なしに送信しない。

自前学習なら [MLX-LM](https://github.com/ml-explore/mlx-lm)、[MLX-VLM](https://github.com/Blaizzy/mlx-vlm)、[Unsloth](https://github.com/unslothai/unsloth)、[TRL](https://github.com/huggingface/trl) が候補。Apple Siliconでも小規模LoRAを試せる場合があるが、モデル・画像解像度・文脈長・メモリ・熱に依存する。自社管理AWS/GCP上で必要時のみGPUを借りる案もある（企業規約が許す場合）。

長期の構想は、学習管理とデータ処理を分離するSelf-hosted Runner型。学習データ・重みは企業管理領域、管理側には承認済みのジョブ情報・集計指標のみ。

## 4. 研究としての価値

生成能力の進歩を競合リスクにせず、未知の専門領域に素早く適応する方法を問う。生成モデルを交換してもCriticが役立つなら、補完的な技術として価値がある。ただし固定Criticが新モデルの足を引っ張る可能性もあるので、転用効果を実験で測る。
