# ship-lab-hackathon

[【第2回】ShipLabHackathon](https://www.craftstadium.com/hackathon/shiplabhackathon-2026-12)（2026-12-14〜12-21, オンライン）への個人参加用リポジトリ。

## スケジュール

| 日時 | 内容 |
| --- | --- |
| 12/14 (月) 18:00 | 参加申込締切 |
| 12/14 (月) 20:00 | キックオフ（テーマ発表） |
| 12/21 (月) 18:00 | 成果物提出締切 |
| 12/21 (月) 20:00–22:00 | デモデイ（1チーム3分 + 質疑） |

## 提出物

チーム名 / 氏名 / 作品名 / キャッチコピー / ソースコード（Git） / デモ動画（30–90秒, YouTube）

## ドキュメント

- [docs/hackathon/](docs/hackathon/) — ハッカソン情報のスナップショット
- [docs/research/artifact-learning/](docs/research/artifact-learning/) — プロダクト案（Artifact Critic）の研究ノート
- [docs/ideas.md](docs/ideas.md) — テーマとの対応表・判定基準
- [docs/tools/adaption.md](docs/tools/adaption.md) — Adaption の使い方まとめ

## セットアップ

```bash
cp .env.example .env   # ADAPTION_API_KEY を設定
uv run scripts/adaption_smoke.py   # 疎通確認（クレジットは使わない）
```

Claude Code では公式 Adaption プラグインが有効になる（`.claude/settings.json`）。初回は `/mcp` から Adaption を Authenticate。

## プロダクト

（テーマ発表後に記載）

## 動かし方（書き直しアプリ）

```bash
uv run app/server.py
```

`http://localhost:8765` を開き、文章を貼って「書き直す」を押す。文章は外に送らない。

- 必要なもの: Apple Silicon の Mac（メモリ16GB以上を想定）、[uv](https://docs.astral.sh/uv/)。初回は `Qwen/Qwen3.5-4B`（約8GB）を取りに行く。
- 育てたアダプターは `checkpoints/run5/` に置く（git には入れていない）。別の場所を使うときは `ADAPTER=checkpoints/別の名前 uv run app/server.py`。
- 「変えたところ」で、消した部分と足した部分が見られる。数字や固有名詞らしい語が消えたときは、注意を出す。
- 「育てる前のモデルとも比べる」で、同じ文章を元のモデルにも書き直させて並べる。
