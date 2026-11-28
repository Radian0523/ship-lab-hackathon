# Adaption リファレンス（開発者向けまとめ）

> 2026-11-28 に https://docs.adaptionlabs.ai/ を読んでまとめたもの。仕様は変わるので、怪しいときは公式ドキュメントか `list_models()` 等の実行結果を正とする。
> 「未記載」= 読んだページに書かれていなかった項目。推測で埋めない。

## 全体像

| コンポーネント | 役割 |
| --- | --- |
| Adaptive Data | 学習データの分析・改善・拡張（augment / translate / localize / invent 等）と、学習用データセットの書き出し |
| AutoScientist | データ最適化 → 学習（SFT or SFT→DPO）→ 評価 → ハイパラ調整のループを自動で回し、LoRA等のチェックポイントを出す |
| Responses API | ホスト済みモデルでの推論（`client.responses.create`）。**学習済みチェックポイントをここで呼べるかは未記載** |

- Web アプリ: https://adaptionlabs.ai/app
- API キー発行: https://adaptionlabs.ai/app/settings?tab=api_keys （`pt_live_...`、一度しか表示されない）
- REST: `https://api.prod.adaptionlabs.ai/api/v1/...`、`Authorization: Bearer <key>`（Bearer 形式は MCP / キーのページに記載。REST ページ自体には未記載）
- サポート: support@adaptionlabs.ai / Discord https://discord.gg/sHhG8kwVav
- ハッカソン特典: 参加者全員に $1,250 分のクレジット（登録方法は運営から案内）。Adaption活用賞あり → [../hackathon/overview.md](../hackathon/overview.md)

## Claude Code から使う

公式プラグイン `adaption@adaption`（MCP + スキル `adaption-dataset` / `adaption-invent` / `adaption-training`）がある。このrepoの `.claude/settings.json` で有効化済み。

```bash
claude plugin marketplace add adaptionlabs/adaption-claude-plugin
claude plugin install adaption@adaption
```

その後、セッション内で `/reload-plugins` → `/mcp` → Adaption を選んで Authenticate（ブラウザでサインイン、組織を1つ選ぶ）。確認は「Adaption のデータセット一覧を出して」→ `list_datasets` が呼ばれればOK。

- MCP URL: `https://api.prod.adaptionlabs.ai/api/v1/mcp`（Streamable HTTP）。OAuth が既定。ブラウザが使えない環境のみ `Authorization: Bearer` ヘッダで API キー
- スコープ: `adaption-mcp:read`（読み取り）/ `adaption-mcp:write`（データセット作成・**クレジットを使うジョブの起動**）
- プラグインと `adaption.mcpb` を両方入れると `adaption` サーバーが2つになるので片方だけ
- 主な MCP ツール:
  - Dataset: `list_datasets`, `get_dataset`, `get_dataset_status`, `get_dataset_evaluation`, `get_dataset_export_links`, `import_dataset`, `run_dataset_adaptation`, `augment_dataset`, `translate_dataset`, `localize_dataset`, `combine_datasets`
  - Invent: `list_invent_domains`, `generate_dataset`
  - AutoScientist: `list_training_models`, `list_autoscientist_runs`, `get_autoscientist_run`, `recommend_autoscientist_hyperparameters`, `create_autoscientist_run`
- `estimate: true` が使えるのは adaptation / augment / translate / localize / generate。**`create_autoscientist_run` には見積もりモードがない**
- ローカルファイルのアップロードは MCP の `import_dataset`（HF / Kaggle / Google Sheets）ではなく Python SDK の `upload_file` を使う

## Python SDK

```bash
uv add "adaption>=0.16.0"   # 0.16.0 未満だと responses、0.9.0 未満だと download の形が違う
```

```python
from adaption import Adaption
client = Adaption()  # ADAPTION_API_KEY を読む。ADAPTION_LOG=debug でログ
```

### 1. アップロード（学習用にそのまま使うなら raw）

```python
ds = client.datasets.upload_file(
    "data/generated/train.csv",
    processing_mode="raw",
    column_mapping={"prompt": "prompt", "completion": "completion"},
)
client.datasets.wait_for_completion(ds.dataset_id, timeout=600)  # row_count が入るまで待つ
```

- 形式: `.csv` / `.json` / `.jsonl` / `.parquet`。raw はローカルアップロードのみ
- SFT 列: `prompt`, `completion`（任意で `reasoning_trace`）。DPO 列: `prompt`, `chosen`, `rejected`
- `data_format`: `"chat"`（既定）/ `"instruction"`。チャット行の JSON スキーマ、画像の埋め込み方法、ファイルサイズ上限は**未記載**

### 2. （任意）Adaptive Data で改善 — 必ず見積もってから

```python
est = client.datasets.adapt(ds.dataset_id, column_mapping=cm, job_specification={"max_rows": 5000}, estimate=True)
print(est.estimated_credits_consumed)
```

### 3. AutoScientist で学習

```python
print([m.id for m in client.autoscientist.list_models().models])
run = client.autoscientist.create(
    dataset_id=ds.dataset_id,
    model="Qwen/Qwen3.5-2B",            # 省略可。ID は list_models() で確認
    training_method="instruction",      # SFT。"alignment" で SFT→DPO
    max_iterations=1,                   # 1〜5、既定 3。ハッカソン中はまず 1
    augmentation_domain_rows=0,         # 0〜40000（増やすとクレジット消費）
    augmentation_general_rows=0,        # 0〜50000
)
run = client.autoscientist.wait_for_completion(run.id)  # 10→60s バックオフ、既定4時間でタイムアウト
print(run.status, run.best_win_rate, run.download_available)
```

- 状態: `pending` / `running` / `succeeded` / `failed` / `cancelled`。`succeeded` でも目標勝率未達のことがある（最終イテレーションまで回っただけ）
- `batch_size` は指定しない（既定以外は受理後に失敗する）。ハイパラ上書きも非推奨
- DPO データでないのに `alignment` を指定すると黙って `instruction` に落ちる → `run.training_method` を確認
- キャンセル: `client.autoscientist.cancel(run.id)`

### 4. チェックポイントのダウンロード

```python
with client.autoscientist.with_streaming_response.download(run.id) as r:
    r.stream_to_file("checkpoints/best-checkpoint.tgz")
```

`tar xf checkpoints/best-checkpoint.tgz -C checkpoints/best`。中身は通常 LoRA アダプタ（`adapter_config.json`, `adapter_model.safetensors`, tokenizer 等）。**推論はローカルで**（MLX-LM / MLX-VLM / transformers+peft）。

### 5. ホスト推論（ベースモデルのみ）

```python
client.responses.create(model="qwen3.5-397b", input="...").output_text
```

推論用モデルID（`qwen3.5-397b`）と学習用ベースモデルID（`Qwen/Qwen3.5-122B-A10B`）は別物。

## 対応ベースモデルと最低行数

実行時は `list_models()` / MCP `list_training_models` を正とする。**公式ドキュメントの一覧と実際の一覧は食い違っている**（ドキュメントにある `Qwen3.5-0.8B`, `gemma-3-4b-it`, `Llama-3.2-3B`, `Mistral-7B`, `gemma-3-*-VLM` は実際の一覧になかった）。

2026-11-28 に `list_training_models` で取得した一覧:

| モデルID | サイズ | 方式 | 学習種別 | reasoning |
| --- | --- | --- | --- | --- |
| `Qwen/Qwen3.5-2B` | 2B | sft, dpo | lora, full | ○ |
| `Qwen/Qwen3.5-4B` | 4B | sft, dpo | lora, full | ○ |
| `Qwen/Qwen3-4B-Base` | 4B | sft, dpo | lora, full | ○ |
| `google/gemma-3-4b-pt` | 4B | sft のみ | lora, full | |
| `Qwen/Qwen3.5-9B` | 9B | sft, dpo | lora | |
| `openai/gpt-oss-20b` | 20B | sft, dpo | lora | ○ |
| `nvidia/Nemotron-3-Nano-Omni-30B-A3B-Reasoning-BF16` | 30B | sft, dpo | lora | ○ |
| `google/gemma-4-31B-it` | 31B | sft, dpo | lora, full | ○ |
| `google/gemma-4-31B-it-VLM` | 31B | sft, dpo | lora | |
| `Qwen/Qwen3.6-35B-A3B` | 35B | sft, dpo | lora | ○ |
| `mistralai/Mixtral-8x7B-Instruct-v0.1` | 46.7B | sft, dpo | lora, full | |
| `meta-llama/Llama-3.3-70B-Instruct-Reference` | 70B | sft, dpo | lora, full | |
| `meta-llama/Llama-4-Scout-17B-16E-Instruct` | 109B | sft, dpo | lora | |
| `openai/gpt-oss-120b` | 120B | sft, dpo | lora | ○ |
| `nvidia/NVIDIA-Nemotron-3-Super-120B-A12B-BF16` | 120B | sft, dpo | lora | |
| `Qwen/Qwen3.5-122B-A10B` | 122B | sft, dpo | lora | ○ |

- **まず試すならテキストは `Qwen/Qwen3.5-2B`**（最小・最低 1,000 行）
- **画像（VLM）は明示されているのが `google/gemma-4-31B-it-VLM` だけ**。ドキュメントでは `Qwen/Qwen3.5-4B` / `9B` もマルチモーダル扱いだが、一覧上の区別はないので画像データを受け付けるか要確認。31B は最低行数が 10,000 になる可能性がある（ドキュメントの「Gemma 26B 以上は 10,000」ルール）
- ドキュメント上の最低行数ルール: 原則 1,000、Gemma 26B+ / Qwen 35B+ / NVIDIA は 10,000

- SFT 最低 1,000 行、DPO 最低 12,000 行（拡張分込み）。品質目安は 20,000 行
- **マルチモーダルは augmentation 不可** → 自前で 1,000 行超を用意する必要がある
- 長すぎる行は切り詰められる（エラーにはならない）

## エラーとコスト

- 402 = クレジット不足、409 = 重複起動 / DPO 切替中のキャンセル、422 = 実行前にダウンロード、429 = 起動が速すぎ（待って再試行）
- SDK は 408/409/429/5xx を既定で2回リトライ、タイムアウト1分
- クレジットは失効しない。**AutoScientist の学習費用と所要時間は未記載** → 最初に小さなジョブで実測する
- データ保持・二次利用・オンプレ/BYOC は未記載 → 会社の素材や権利不明のデータは送らない

## 未確認事項（ハッカソン前に確かめたい）

- [ ] クレジット登録（運営案内待ち）と残高確認
- [ ] 小さなジョブ（最小行数・小型モデル・`max_iterations=1`）の費用と所要時間
- [ ] VLM データの画像の渡し方、`Qwen/Qwen3.5-4B` / `9B` が画像を受け付けるか、`gemma-4-31B-it-VLM` の最低行数
- [x] MCP 接続（2026-11-28 確認。データセット・学習ジョブともに 0 件）
- [ ] 学習済みモデルをホスト推論できるか（できなければローカル推論）
