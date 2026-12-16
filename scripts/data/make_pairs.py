# /// script
# requires-python = ">=3.10"
# dependencies = ["adaption>=0.16.0", "python-dotenv"]
# ///
"""人間の段落から「AIが書いた版 → 人間の段落」の組を作る。

    uv run scripts/data/make_pairs.py [--limit N] [--workers 8] [--models glm-5.3-flash,...]

- Adaption の推論APIを使う（クレジットを消費する）。途中で止めても、続きから再開できる。
- 出力: data/generated/pairs_raw.jsonl（1行1組、捨てる前の全件）。git 管理外。
- --tight を付けると2周目。1周目で学習に残らなかった段落に、内容と分量を変えずに癖だけ付けた版（tight）を作り、
  data/generated/pairs_raw2.jsonl に書く。1周目の入力は正解の約1.7倍の長さがあり、モデルが「削る」ことを覚えたため。
- 種類: natural = メモから自由に書かせる / traits = 癖を指定して全体を書き直させる / identity = 人間の文章のまま（API不要）
"""
import argparse, hashlib, json, pathlib, random, re, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "raw" / "paragraphs.jsonl"
OUT = ROOT / "data" / "generated" / "pairs_raw.jsonl"

NOTES = (
    "次の段落に書かれている事実を、箇条書きのメモにしてください。"
    "数字・固有名詞・年月・引用は正確に写し、元の言い回しや文の順序は残さず、体言止めの短い項目にします。"
    "段落にない情報は足さないでください。メモだけを出力してください。"
)
NO_NEW = "メモにない事実や数字は足さないでください。分量は1〜2段落程度にしてください。"
WRITES = {
    "report": "以下のメモをもとに、大学のレポートの一節を書いてください。読み手に伝わるように、わかりやすくまとめてください。" + NO_NEW,
    "proposal": "以下のメモをもとに、提案資料の「背景」の節を書いてください。説得力のある文章にしてください。" + NO_NEW,
    "explain": "以下のメモの内容を、詳しくない人にもわかるように説明してください。" + NO_NEW,
    "summary": "以下のメモを、社内共有用の報告文にまとめてください。" + NO_NEW,
}
TRAITS = {
    "bold_bullets": "要点を箇条書きにし、各項目の先頭に太字のラベルとコロンを付ける（例: - **背景**: …）。",
    "contrast": "「単なるAではなく、Bである」「AではなくBだ」という対比の言い回しを使う。",
    "stock_phrases": "「鍵となるのは」「注目すべきは」「〜と言えるだろう」「〜が浮き彫りになった」「不可欠である」などの決まり文句を使う。",
    "closing": "最後に、内容を繰り返すだけの締めの一文を足す。",
    "metaphor": "「後押しする」「紐解く」「両輪」「土台」「〜を握る」などの比喩的な言い回しを使う。",
    "hype": "「極めて重要な」「大きな転換点」「力強く」などの大げさな修飾語を使う。",
    "dash": "補足を全角ダッシュ（——）で挟む書き方を使う。",
    "headline": "冒頭に「結論から言えば、」などの前置きを置く。",
}
TRAIT_SYS = (
    "渡された日本語の段落を、生成AIが書いたような文体で、全体を書き直してください。元の文をそのまま写さず、語順や言い回しを変えます。"
    "事実・数字・固有名詞・年月は一切変えず、新しい事実も足さないでください。書き直した文章だけを出力してください。"
)

TIGHT_SYS = (
    "渡された日本語の段落を、生成AIが書いたような文体に書き直してください。"
    "文の数と分量は元の段落とほぼ同じにし、元の長さの1.3倍を超えないでください。内容を増やさず、減らさず、言い回しだけを変えます。"
    "事実・数字・固有名詞・年月は一切変えず、新しい事実も足さないでください。箇条書きや見出しは、指定がない限り使わないでください。書き直した文章だけを出力してください。"
)
TIGHT_TRAITS = ["contrast", "stock_phrases", "metaphor", "hype", "dash", "headline", "closing", "bold_bullets"]
TIGHT_WEIGHTS = [3, 3, 3, 3, 2, 2, 1, 1]

def make_tight(row, models):
    i = pid(row["text"]); rnd = random.Random(i + "tight")
    traits = []
    for t in rnd.choices(TIGHT_TRAITS, TIGHT_WEIGHTS, k=rnd.choice([1, 2, 2, 3])):
        if t not in traits: traits.append(t)
    model = rnd.choice(models)
    user = (f"文体は{register(row['text'])}のままにして、次の癖を持たせてください。\n"
            + "\n".join("- " + TRAITS[t] for t in traits) + "\n\n段落:\n" + row["text"])
    slop, c = ask(model, TIGHT_SYS, user)
    return {"id": i + "-t", "split": split_of(row["url"]), "source": row["source"], "url": row["url"], "human": row["text"],
            "kind": "tight", "traits": traits, "cost": c, "model": model, "slop": slop}

def register(text):
    """元の段落の文体。AI版も同じ文体で書かせて、文体の変換を覚えさせないようにする。"""
    polite = len(re.findall(r"(?:ます|です|ました|でした|ません)。", text))
    plain = len(re.findall(r"(?:である|た|る|い|だ)。", text))
    return "です・ます調" if polite > plain else "である調（常体）"

def pid(text): return hashlib.sha1(text.encode()).hexdigest()[:16]
def split_of(url): return "eval" if int(hashlib.sha1(url.encode()).hexdigest(), 16) % 10 == 0 else "train"

def plan(row):
    """段落ごとに、種類と書かせ方を決める（段落の内容から決まるので、再実行しても同じ）。"""
    rnd = random.Random(pid(row["text"]))
    x = rnd.random()
    if x < 0.2: return {"kind": "identity"}
    if x < 0.7: return {"kind": "natural", "style": rnd.choice(list(WRITES))}
    return {"kind": "traits", "traits": rnd.sample(list(TRAITS), rnd.choice([2, 3, 4]))}

_local = threading.local()
def client():
    if not hasattr(_local, "c"):
        from adaption import Adaption
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        _local.c = Adaption(timeout=240, max_retries=2)
    return _local.c

def ask(model, instructions, text):
    r = client().responses.create(model=model, instructions=instructions, input=text)
    u = getattr(r, "usage", None)
    return r.output_text.strip(), (getattr(u, "cost", 0) or 0)

def make(row, models):
    p = plan(row)
    rec = {"id": pid(row["text"]), "split": split_of(row["url"]), "source": row["source"], "url": row["url"], "human": row["text"], **p, "cost": 0.0}
    if p["kind"] == "identity":
        rec["slop"] = row["text"]; return rec
    model = random.Random(rec["id"] + "m").choice(models); rec["model"] = model
    if p["kind"] == "natural":
        notes, c1 = ask(model, NOTES, row["text"])
        slop, c2 = ask(model, WRITES[p["style"]] + f"文体は{register(row['text'])}にしてください。", notes)
        rec.update(notes=notes, slop=slop, cost=c1 + c2)
    else:
        user = (f"文体は{register(row['text'])}のままにして、次の癖を持たせてください。\n"
                + "\n".join("- " + TRAITS[t] for t in p["traits"]) + "\n\n段落:\n" + row["text"])
        slop, c = ask(model, TRAIT_SYS, user)
        rec.update(slop=slop, cost=c)
    return rec

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--models", default="glm-5.3-flash")
    ap.add_argument("--tight", action="store_true")
    a = ap.parse_args()
    models = a.models.split(",")
    rows = [json.loads(l) for l in open(SRC)]
    random.Random(0).shuffle(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if a.tight:
        gen = OUT.parent
        kept = {json.loads(l)["id"] for n in ("train", "eval") for l in open(gen / f"{n}.jsonl") if json.loads(l)["kind"] != "identity"}
        rows = [r for r in rows if pid(r["text"]) not in kept]
        OUT = gen / "pairs_raw2.jsonl"
        make = make_tight
        pid_out = lambda t: pid(t) + "-t"
    else:
        pid_out = pid
    done = {json.loads(l)["id"] for l in open(OUT)} if OUT.exists() else set()
    todo = [r for r in rows if pid_out(r["text"]) not in done]
    if a.limit: todo = todo[: a.limit]
    print(f"paragraphs={len(rows)} done={len(done)} todo={len(todo)} models={models}", flush=True)
    lock, n, cost, err, t0 = threading.Lock(), 0, 0.0, 0, time.time()
    with open(OUT, "a") as f, ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(make, r, models) for r in todo]
        for fu in as_completed(futs):
            try:
                rec = fu.result()
            except Exception as e:
                err += 1
                if err <= 5 or err % 50 == 0: print("error:", type(e).__name__, str(e)[:120], flush=True)
                continue
            with lock:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
                n += 1; cost += rec["cost"]
                if n % 100 == 0 or n == len(todo):
                    print(f"{n}/{len(todo)} cost={cost:.3f} errors={err} elapsed={time.time()-t0:.0f}s", flush=True)
    print(f"finished: wrote={n} cost={cost:.3f} errors={err} elapsed={time.time()-t0:.0f}s")
