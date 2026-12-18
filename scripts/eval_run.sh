#!/bin/zsh
# 1本のアダプターを、白書の120件と実際のAI文章22本で評価する。リポジトリの直下で動かす。
#   zsh scripts/eval_run.sh run6
R=$1; cd "$(dirname "$0")/.."
S=${TMPDIR:-/tmp}
SKIP_BASE=1 uv run experiments/05_eval/infer_hf.py checkpoints/$R data/generated/eval_probe120.jsonl experiments/05_eval/${R}_eval120.jsonl > $S/infer_$R.log 2>&1
ADAPTER=checkpoints/$R PORT=8766 nohup uv run app/server.py > $S/server_$R.log 2>&1 &
SP=$!
for i in $(seq 1 120); do curl -s -o /dev/null http://127.0.0.1:8766/ && break; sleep 5; done
URL=http://127.0.0.1:8766 OUT=_$R python3 experiments/06_real_ai/run.py tuned > $S/real_$R.log 2>&1
kill $SP; P=$(lsof -ti :8766); [ -n "$P" ] && kill $P; sleep 3
echo done $R; ls -l experiments/05_eval/${R}_eval120.jsonl experiments/06_real_ai/tuned_$R.jsonl
