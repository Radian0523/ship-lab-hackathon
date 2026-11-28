---
name: adaption-workflow
description: このrepoでAdaption（Adaptive Data / AutoScientist）を使ってモデルを学習・評価するときの手順と注意点。「Adaptionで学習」「AutoScientist」「データセットをアップロード」「チェックポイント」「クレジット」と言われたとき、または学習データを作ってファインチューニングする作業に入るときに使う。公式プラグインのスキル（adaption-dataset / adaption-training）より先にこれを読み、プロジェクト固有のルールに従う。
---

# Adaption ワークフロー（このrepo用）

詳細なAPI・制約は `docs/tools/adaption.md` を読む。ここは「どう進めるか」と「やってはいけないこと」。

## 前提の確認

1. MCP が使えるか: `list_datasets` を呼ぶ。失敗したらユーザーに `/mcp` で Adaption を Authenticate するよう伝える（OAuth はユーザーが行う。キーやコードを聞かない）。
2. SDK を使う場合は `.env` に `ADAPTION_API_KEY` があるか確認（値は表示しない）。なければユーザーに設定してもらう。
3. 疎通確認は `uv run scripts/adaption_smoke.py`（読み取りのみ、クレジットを使わない）。

## クレジットを使う操作のルール

クレジットはハッカソン特典の有限資源。以下は**実行前に必ずユーザーに確認**する（見積もり額・行数・モデル・イテレーション数を提示）:

- `create_autoscientist_run` / `client.autoscientist.create`（見積もりモードがないので特に注意）
- `run_dataset_adaptation` / `augment_dataset` / `generate_dataset` / translate / localize（先に `estimate: true` で見積もる）
- ドキュメント抽出（`get_preprocessing_credits` で見積もってから）

読み取り系（list / get / status / list_models / recommend_hyperparameters）は確認不要。

## 進め方

1. **データを先に作る**: 学習ジョブの前に、データ生成スクリプトとローカル評価（ベースライン推論）が動く状態にする。データは `data/generated/`（gitignore済み）に置き、生成スクリプトはコミットする。
2. **分割はリーク防止**: 学習/評価は「元になった独立成果物」単位で分ける（同じ成果物の拡張・欠陥注入版を両側に入れない）。評価用はAdaptionに送らない。
3. **raw でアップロード**: 自前生成データは `processing_mode="raw"` + `column_mapping`。SFT は `prompt`/`completion`。
4. **小さく1回回す**: 最初は小型モデル（テキストなら `Qwen/Qwen3.5-2B`。画像は `docs/tools/adaption.md` の VLM の注意を読んでから選ぶ。モデルIDは必ず `list_training_models` で確認し、ドキュメントの一覧を信じない）、最低行数ちょうど、`max_iterations=1`、augmentation 0。費用と所要時間を `docs/tools/adaption.md` の未確認事項に追記する。
5. **待ち時間を無駄にしない**: `wait_for_completion` は長時間ブロックするので、バックグラウンド実行にするか run ID を記録して後で `get` する。待つ間に推論ループやUIを進める。
6. **結果の読み方**: `succeeded` でも `best_win_rate < target_win_rate` のことがある。`run.training_method` が意図通りかも確認。
7. **チェックポイント**: `checkpoints/`（gitignore済み）にダウンロード・展開し、ローカル推論（MLX-LM / MLX-VLM / transformers+peft）で自前の評価セットに対してベースラインと比較する。重みはコミットしない。

## やってはいけないこと

- APIキーをコード・ログ・コミット・チャットに出す
- 会社の素材や、AI学習・第三者クラウド送信の許諾が確認できないデータをアップロードする
- `batch_size` やハイパラを根拠なく上書きする
- DPO（12,000行以上・preference_pairs 形式が必要）にいきなり手を出す。まず SFT
