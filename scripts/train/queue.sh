#!/bin/zsh
# 学習を順番に起動する。Adaption は起動を約30分に1本に絞るので、断られたら4分おきに試し直す。
#   zsh scripts/train/queue.sh "データセットID モデル 繰り返し回数 メモ" ...   （設定は環境変数 HP）
cd "$(dirname "$0")/../.."
for job in "$@"; do
  set -- ${=job}
  for t in $(seq 1 60); do
    out=$(uv run scripts/train/adaption_run.py create $1 $2 $3 "$4" 2>&1)
    if echo "$out" | grep -q '"status"'; then echo "$(date +%H:%M) 起動 $2 $4 $(echo "$out" | grep -m1 '"id"')"; break; fi
    if echo "$out" | grep -q "429"; then sleep 240; else echo "$(date +%H:%M) 失敗 $2 $4: $(echo "$out" | tail -1)"; break; fi
  done
  sleep 30
done
echo "$(date +%H:%M) 全部終わり"
