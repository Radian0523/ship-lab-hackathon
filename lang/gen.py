# /// script
# requires-python = ">=3.10"
# dependencies = ["adaption>=0.16.0", "python-dotenv"]
# ///
"""未知言語の学習データのもとを作る。大きいモデルに、82語だけで言える日本語の文と、その語の並びを書かせる。

    uv run lang/gen.py say 300      日本語の文 → 未知語（82語への言い換え）。1回の呼び出しで20組、300回
    uv run lang/gen.py reply 100    日本語で話しかける → 妖精が未知語で返す

- Adaption の推論APIを使う（クレジットを消費する）。途中で止めても続きから再開できる。
- 出力: data/generated/lang_say.jsonl / lang_reply.jsonl（git 管理外）。辞書にない語を使った行は捨てる。
- 多様さは日本語の側で出す。語の並びの規則は GRAMMAR で固定する（規則がぶれると、正解が一つに決まらない）。
"""
import json, pathlib, random, re, sys, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lang import WORDS, JA2CODE, NOTE

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = "glm-5.3-flash"
LEX = "、".join(f'{w["ja"]}（{w["pos"]}）' for w in WORDS if not w["ja"].isdigit())
GRAMMAR = """この言語の規則:
1. 助詞・活用・時制はない。辞書の語を、辞書に載っている形のまま並べる。
2. 語順は「主語 動詞 目的語」（僕 好き 彼女 = 僕は彼女が好きだ）。
3. 修飾する語は、修飾される名詞の前（違う 世界 / 愛する 彼女 / この ノート / たくさん 花）。
4. 持ち主は前に並べる（彼女 笑顔 = 彼女の笑顔 / 教会 地下 部屋 = 教会の地下の部屋）。
5. 「ない」「できる」「したい」は動詞の直後（わかる ない / 思い出す できる / 話す したい）。「持つ ない 親」= 親がいない。
6. 「理由」は文頭に置き「なぜなら」の意味（理由 彼女 優しい）。「でも」「絶対」も文頭。
7. 「場合」は文末に置き「〜の場合、〜なら」の意味（僕 見る ノート 場合）。
8. 疑問は文末に「？」。「なぜ」は文頭（なぜ 神父 見つける ？）。
9. 「たくさん」「もう一度」が動詞にかかるときは文末（僕 聞く たくさん / 僕 くぐる 門 もう一度）。
10. 数は1桁ずつ並べる（1 5 年 前 = 15年前）。「なる」は「〜になる」（彼女 なる 病 = 彼女は病気になる）。
11. 1文は2〜8語。辞書にない考えは、近い語に言い換える。言い換えられない内容は書かない。"""
EX = "\n".join(" ".join(l) for l in random.Random(0).sample([l for l in NOTE if len(l) >= 3], 25))
SCENES = ["日記の1行", "誰かへの問いかけ", "何かをしたいという願い", "できないこと・ないことの説明", "理由を述べる文", "もし〜ならという条件の文",
          "昔の出来事（何年前かを含む）", "場所についての説明", "人についての説明", "発見や研究のメモ", "決意や約束", "番号を付けた手順の1つ",
          "うわさ話", "忠告", "短いお礼や気持ち", "不思議な出来事の報告", "比べる文（違う・同じでない）", "誰かの好きなもの・嫌いなもの"]
SAY_SYS = f"""あなたは、架空の言語のための例文を作ります。この言語には次の語しかありません（数字 0〜9 と「？」もあります）。

辞書: {LEX}

{GRAMMAR}

ノートにある本物の文の例:
{EX}

指示された場面と必ず使う語に合わせて、20組を作ってください。1組は1行のJSONで、次の形です。
{{"ja": "自然な日本語の文（助詞や時制を補った、ふつうの言い方）", "words": ["辞書の語", "…"]}}
- ja は人が日記や会話で書きそうな自然な文にし、文体（だ・である／です・ます／話し言葉）や言い回しは組ごとに変える。
- words は規則どおりの並びで、辞書の語だけを使う。ja の内容を過不足なく表す。
- 20組は互いに違う内容にする。JSON の行だけを出力する。"""
REPLY_SYS = f"""あなたは、架空の言語しか話さない妖精の返事を作ります。妖精は森の遺跡のそばに住み、ノートを書いた「僕」と、病気の「彼女」のことを知っています。
妖精は親切ですが、この言語の語しか使えません（数字 0〜9 と「？」もあります）。

辞書: {LEX}

{GRAMMAR}

人が日本語で話しかけ、妖精がこの言語で1文か2文を返します。20組を作ってください。1組は1行のJSONで、次の形です。
{{"q": "人の日本語の話しかけ", "words": ["辞書の語", "…"], "ja": "妖精の返事の自然な日本語訳"}}
- q は指示された話題に沿って、質問・あいさつ・頼みごと・感想など、組ごとに変える。辞書にない物事（スマホ、天気、食べ物など）について聞いてもよい。
- 妖精は辞書の語だけで、できる範囲で答える。答えられない話題には「わかる ない」や近い語で返す。
- 2文で返すときは words の中に "/" を1つ入れて区切る。全体で2〜10語。
- JSON の行だけを出力する。"""
TOPICS = ["妖精自身のこと", "ノートを書いた僕のこと", "彼女と病のこと", "門と遺跡のこと", "違う世界のこと", "花と薬とりん粉のこと", "魔法と学校のこと", "教会と神父のこと",
          "記憶のこと", "これからどうするか", "あいさつや気持ち", "辞書にない現代の物事（答えにくい質問）", "数や年のこと", "頼みごと"]

_local = threading.local()
def client():
    if not hasattr(_local, "c"):
        from adaption import Adaption
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
        _local.c = Adaption(timeout=240, max_retries=2)
    return _local.c

def one(kind, i):
    rnd = random.Random(f"{kind}{i}")
    must = rnd.sample([w["ja"] for w in WORDS if not w["ja"].isdigit() and w["ja"] != "？"], 5)
    if kind == "say": sys_, user = SAY_SYS, f"場面: {rnd.choice(SCENES)}\n20組のうち半分以上で、次の語のどれかを使う: {'、'.join(must)}\n語数は2〜8語でばらつかせる。"
    else: sys_, user = REPLY_SYS, f"話題: {rnd.choice(TOPICS)}\n妖精の返事のうち半分以上で、次の語のどれかを使う: {'、'.join(must)}"
    r = client().responses.create(model=MODEL, instructions=sys_, input=user)
    cost = getattr(getattr(r, "usage", None), "cost", 0) or 0
    good, bad = [], 0
    for line in r.output_text.splitlines():
        m = re.search(r"\{.*\}", line)
        if not m: continue
        try: d = json.loads(m.group(0))
        except Exception: bad += 1; continue
        ws = d.get("words")
        if not isinstance(ws, list) or not all(isinstance(w, str) and (w in JA2CODE or w == "/") for w in ws) or not d.get("ja"): bad += 1; continue
        n = len([w for w in ws if w != "/"])
        if not (2 <= n <= 10) or (kind == "reply" and not d.get("q")): bad += 1; continue
        good.append({"call": i, **d})
    return good, bad, cost

if __name__ == "__main__":
    kind, n = sys.argv[1], int(sys.argv[2])
    out = ROOT / "data" / "generated" / f"lang_{kind}.jsonl"; out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["call"] for l in open(out)} if out.exists() else set()
    todo = [i for i in range(n) if i not in done]
    print(f"todo={len(todo)}", flush=True); tot = bad = 0; cost = 0.0
    with ThreadPoolExecutor(8) as ex, open(out, "a") as f:
        for k, fu in enumerate(as_completed([ex.submit(one, kind, i) for i in todo])):
            try: g, b, c = fu.result()
            except Exception as e: print("err", repr(e)[:120], flush=True); continue
            for d in g: f.write(json.dumps(d, ensure_ascii=False) + "\n")
            f.flush(); tot += len(g); bad += b; cost += c
            if k % 20 == 0: print(f"{k+1}/{len(todo)} ok={tot} 捨てた={bad} cost={cost:.2f}", flush=True)
    print(f"done ok={tot} 捨てた={bad} cost={cost:.2f}")
