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
