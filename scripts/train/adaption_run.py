# /// script
# requires-python = ">=3.10"
# dependencies = ["adaption>=0.16.0", "python-dotenv"]
# ///
"""Adaption へのアップロードと学習の操作。記録は experiments/04_training/runs.json。

    uv run scripts/train/adaption_run.py upload [ファイル] [名前]
    uv run scripts/train/adaption_run.py recommend <dataset_id> <model>
    uv run scripts/train/adaption_run.py create <dataset_id> <model> <max_iterations> [メモ]   ← クレジットを使う
        学習設定を上書きするときは環境変数 HP にJSONで渡す。例: HP='{"n_epochs": 3, "learning_rate": 1e-4}'
    uv run scripts/train/adaption_run.py status [run_id ...]
    uv run scripts/train/adaption_run.py wait <run_id>
    uv run scripts/train/adaption_run.py download <run_id>
"""
import datetime, json, os, pathlib, sys
from adaption import Adaption
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[2]
LOG = ROOT / "experiments" / "04_training" / "runs.json"
load_dotenv(ROOT / ".env")
client = Adaption(timeout=300)

def load(): return json.loads(LOG.read_text()) if LOG.exists() else {"datasets": [], "runs": []}
def save(d): LOG.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
def now(): return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
def dump(o):
    try: return o.model_dump(mode="json")
    except Exception: return str(o)

cmd, args = sys.argv[1], sys.argv[2:]
if cmd == "upload":
    path = args[0] if args else str(ROOT / "data/generated/train_upload.jsonl")
    name = args[1] if len(args) > 1 else "deslop-ja-train"
    rows = sum(1 for _ in open(path))
    ds = client.datasets.upload_file(path, name=name, processing_mode="raw", column_mapping={"prompt": "prompt", "completion": "completion"})
    print("uploaded:", dump(ds))
    st = client.datasets.wait_for_completion(ds.dataset_id, timeout=1800)
    print("status:", dump(st))
    d = load(); d["datasets"].append({"dataset_id": ds.dataset_id, "name": name, "file": pathlib.Path(path).name, "rows": rows, "at": now()}); save(d)
elif cmd == "recommend":
    for fn in ("recommend_hyperparams",):
        try: print(fn, json.dumps(dump(getattr(client.autoscientist, fn)(dataset_id=args[0], model=args[1])), ensure_ascii=False, indent=1)[:3000])
        except Exception as e: print(fn, "failed:", type(e).__name__, str(e)[:300])
    try: print("best_launch_config", json.dumps(dump(client.datasets.get_best_launch_config(args[0])), ensure_ascii=False, indent=1)[:3000])
    except Exception as e: print("best_launch_config failed:", type(e).__name__, str(e)[:300])
elif cmd == "create":
    ds, model, iters = args[0], args[1], int(args[2])
    hp = json.loads(os.environ["HP"]) if os.environ.get("HP") else None
    extra = {"hyperparams": hp} if hp else {}
    run = client.autoscientist.create(dataset_id=ds, model=model, training_method="instruction", max_iterations=iters,
                                      augmentation_domain_rows=0, augmentation_general_rows=0, **extra)
    r = dump(run); print(json.dumps(r, ensure_ascii=False, indent=1)[:3000])
    d = load(); d["runs"].append({"run_id": run.id, "dataset_id": ds, "model": model, "max_iterations": iters, "hyperparams": hp, "note": " ".join(args[3:]), "created_at": now()}); save(d)
elif cmd == "status":
    ids = args or [r["run_id"] for r in load()["runs"]]
    for i in ids:
        r = dump(client.autoscientist.get(i))
        keep = {k: r.get(k) for k in ("id", "status", "model", "training_method", "iterations_completed", "max_iterations", "best_win_rate", "target_win_rate", "download_available", "error", "created_at", "updated_at", "completed_at", "credits_consumed", "cost") if k in r}
        print(json.dumps(keep, ensure_ascii=False))
elif cmd == "wait":
    run = client.autoscientist.wait_for_completion(args[0])
    print(now(), json.dumps(dump(run), ensure_ascii=False, indent=1)[:3000])
elif cmd == "download":
    out = ROOT / "checkpoints"; out.mkdir(exist_ok=True)
    with client.autoscientist.with_streaming_response.download(args[0]) as resp:
        resp.stream_to_file(out / f"{args[0]}.tgz")
    print("saved", out / f"{args[0]}.tgz")
