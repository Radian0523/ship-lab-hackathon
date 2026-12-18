# CLAUDE.md

ShipLabHackathon（2026-12-14〜12-21）に個人で出すプロダクトのリポジトリ。

## ハッカソン情報

- `docs/hackathon/` にCraftStadiumページのスナップショットがある。ルール・締切・提出物の確認はまずここを見る。
- **確定ルールは `docs/hackathon/kickoff.md`**（キックオフ配布資料。事前スナップショットより新しい）。
- テーマは「2026」。審査は「技術」「アイデア」「完成度」で、審査員80点＋参加者投票20点。
- Adaption の利用は全員必須。モデル構築に最大2日かかるので、学習は遅くとも 12/18 までに開始する。
- Adaption活用賞は AutoScientist の勝率（ベースモデル比）で決まる。
- 提出物は開催期間中（12/14 キックオフ以降）に作ったものに限る。
- 提出締切は 12/21 18:00。デモ動画（30–90秒）が必須なので、終盤はデモが動く状態を優先する。

## 構想メモ

- `docs/research/artifact-learning/` にプロダクト案（既存成果物から専門Criticを学習する構想）の研究ノートがある。暫定案は `07-hackathon.md`。
- テーマに本案をつなげられるか未定。テーマ別の対応表と判定基準は `docs/ideas.md`。テーマ発表後は `kickoff` スキルで計画を `docs/plan.md` にまとめる。

## Adaption

- 公式プラグイン `adaption@adaption`（MCP）を `.claude/settings.json` で有効化している。API・制約のまとめは `docs/tools/adaption.md`、このrepoでの進め方は `adaption-workflow` スキル。
- クレジットを使う操作（学習ジョブ、データ拡張・生成等）は実行前に必ずユーザーに確認する。
- APIキーは `.env` の `ADAPTION_API_KEY`（`.env.example` 参照）。

## Git 運用

- コミットメッセージ: `prefix(scope): やったこと`（日本語可）
  - prefix: `feat` / `fix` / `docs` / `refactor` / `chore` / `test` / `style` / `perf`
  - 例: `docs(hackathon): 参加者向け情報のスナップショットを追加`
- PRタイトルも同じ形式。`main` に直接pushせず、作業ブランチ → PR → マージ。
- ブランチ名: `prefix/短い説明`（例: `feat/login-page`）
- `.env` などの秘密情報はコミットしない。
