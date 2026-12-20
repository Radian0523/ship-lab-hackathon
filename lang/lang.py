"""妖精のことば（自作の言語）の辞書と文法。

- 語彙・語の形・文法・文字は、このリポジトリのために新しく作ったもの。
- 語は音節（子音＋母音）の並び。モデルにはローマ字の音節（velo など）で見せ、画面では音節ごとの文字の絵で表示する。
- 語の形は乱数で作る。日本語や英語の単語に読めないよう、どの語にも l か v を入れる。
- 文は「意味の骨組み」（frame）から、下の文法どおりに機械的に並べる。データ作りの子エージェントは骨組みと日本語だけを書く。

文法（語順は次の枠の順。使わない枠は飛ばす）
    [？] [なぜ] [そして/でも] [ない] 述語 [とても] [できる/したい] 主語 [目的語] [で 場所] [時] [過去/未来]
  1. 述語（動詞・形容詞・「である」）が文頭に来る。「見る 私 花」= 私は花を見る。
  2. 形容詞・持ち主・数は名詞の後ろ。「花 美しい」= 美しい花、「名前 あなた」= あなたの名前、「年 2 0 2 6」= 2026年。
  3. 否定の「ない」は述語の直前。「ない 見る 私 花」= 私は花を見ない。
  4. 「できる」「したい」は述語の直後。「歌う したい 私」= 私は歌いたい。
  5. 時制は文末の「過去」「未来」。なければ今のこと。
  6. 疑問は文頭の「？」。「なぜ」はその直後。誰・何は主語や目的語の場所、「どこ」は場所、「いつ」は時の場所に置く。
  7. 場所は前置きの語「で」を付けて目的語の後ろ（「で 森」= 森で・森へ）。今日・明日・昨日・朝・夜は時の場所。
  8. 「AはBだ」は「である A B」。形容詞が述語なら「美しい 花」= 花は美しい（名詞の後ろなら飾り、文頭なら述語）。
  9. あいさつ（こんにちは・ありがとう・さようなら・はい・いいえ）は1語で文になる。
"""
import os, random

# 語彙（日本語の見出し, 品詞）。品詞: n 名詞, v 動詞, a 形容詞, f 機能語, g あいさつ, d 数字
VOCAB = [
    # 人と生き物
    ("私", "n"), ("あなた", "n"), ("彼", "n"), ("彼女", "n"), ("私たち", "n"), ("みんな", "n"),
    ("妖精", "n"), ("人", "n"), ("子ども", "n"), ("友だち", "n"), ("鳥", "n"), ("猫", "n"), ("魚", "n"),
    # 自然
    ("森", "n"), ("木", "n"), ("花", "n"), ("葉", "n"), ("実", "n"), ("水", "n"), ("川", "n"), ("空", "n"),
    ("星", "n"), ("月", "n"), ("太陽", "n"), ("雨", "n"), ("風", "n"), ("光", "n"), ("石", "n"), ("火", "n"),
    # 時
    ("朝", "n"), ("夜", "n"), ("今日", "n"), ("明日", "n"), ("昨日", "n"), ("年", "n"), ("時間", "n"),
    # もの・こと
    ("家", "n"), ("道", "n"), ("歌", "n"), ("言葉", "n"), ("名前", "n"), ("夢", "n"), ("心", "n"),
    ("本", "n"), ("手紙", "n"), ("贈り物", "n"), ("色", "n"), ("ここ", "n"), ("そこ", "n"),
    ("誰", "n"), ("何", "n"), ("どこ", "n"), ("いつ", "n"),
    # 動き
    ("いる", "v"), ("である", "v"), ("見る", "v"), ("聞く", "v"), ("話す", "v"), ("歌う", "v"), ("行く", "v"),
    ("来る", "v"), ("帰る", "v"), ("食べる", "v"), ("飲む", "v"), ("作る", "v"), ("待つ", "v"), ("探す", "v"),
    ("見つける", "v"), ("知る", "v"), ("忘れる", "v"), ("覚える", "v"), ("教える", "v"), ("好む", "v"),
    ("会う", "v"), ("眠る", "v"), ("遊ぶ", "v"), ("助ける", "v"), ("書く", "v"), ("読む", "v"), ("持つ", "v"),
    ("あげる", "v"), ("飛ぶ", "v"),
    # ようす
    ("大きい", "a"), ("小さい", "a"), ("美しい", "a"), ("新しい", "a"), ("古い", "a"), ("明るい", "a"),
    ("暗い", "a"), ("優しい", "a"), ("楽しい", "a"), ("悲しい", "a"), ("寒い", "a"), ("暖かい", "a"), ("静か", "a"),
    # 文の形を作る語
    ("ない", "f"), ("過去", "f"), ("未来", "f"), ("できる", "f"), ("したい", "f"), ("？", "f"), ("なぜ", "f"),
    ("で", "f"), ("そして", "f"), ("でも", "f"), ("とても", "f"),
    # あいさつ
    ("こんにちは", "g"), ("ありがとう", "g"), ("さようなら", "g"), ("はい", "g"), ("いいえ", "g"),
] + [(str(i), "d") for i in range(10)]

POS = dict(VOCAB)
NOUNS = [w for w, p in VOCAB if p == "n"]
VERBS = [w for w, p in VOCAB if p == "v"]
ADJS = [w for w, p in VOCAB if p == "a"]
TIME = {"朝", "夜", "今日", "明日", "昨日", "いつ"}

# 音節: 子音10 × 母音5。文字の絵も同じ組み立て（子音で形、母音で印）
CONS = "p t k s m n r l v f".split()
VOWS = "a e i o u".split()
SYLS = [c + v for c in CONS for v in VOWS]

def _dist(a, b):
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1]

def _forms():
    """語の形を乱数で作る。どの2語も2文字以上違うようにする（1文字違いだと、学習でも解読でも取り違えやすい）"""
    rnd = random.Random(2026)
    out = {}
    # よく使う語ほど短く（機能語・あいさつ・数字・代名詞は2音節、ほかは2〜3音節）
    short = {w for w, p in VOCAB if p in "fgd"} | {"私", "あなた", "彼", "彼女", "いる", "である"}
    for w, p in VOCAB:
        while True:
            n = 2 if w in short else rnd.choice([2, 3, 3])
            form = "".join(rnd.choice(SYLS) for _ in range(n))
            if ("l" in form or "v" in form) and all(_dist(form, o) >= 2 for o in out.values()):
                out[w] = form; break
    return out

JA2U = _forms()
U2JA = {v: k for k, v in JA2U.items()}
def syllables(form): return [form[i:i + 2] for i in range(0, len(form), 2)]

# ---- 意味の骨組み → 語の並び ----
def np(x):
    """名詞句。"花" か {"n": "花", "adj": ["美しい"], "num": "3", "of": 名詞句}。並びは 名詞 形容詞… 数 持ち主"""
    if x is None: return []
    if isinstance(x, str): return [x]
    out = [x["n"]] + list(x.get("adj") or [])
    if x.get("num") not in (None, ""): out += list(str(x["num"]))
    if x.get("of"): out += np(x["of"])
    return out

def clause(f):
    """1文。f: {"pred", "subj", "obj", "place", "time", "tense", "neg", "modal", "q", "why", "conj", "very"} か {"greet": "こんにちは"}"""
    if f.get("greet"): return [f["greet"]]
    ws = []
    if f.get("q"): ws.append("？")
    if f.get("why"): ws.append("なぜ")
    if f.get("conj"): ws.append(f["conj"])
    if f.get("neg"): ws.append("ない")
    ws.append(f["pred"])
    if f.get("very"): ws.append("とても")
    if f.get("modal"): ws.append(f["modal"])
    ws += np(f.get("subj")) + np(f.get("obj"))
    if f.get("place"): ws += ["で"] + np(f["place"])
    if f.get("time"): ws.append(f["time"])
    if f.get("tense"): ws.append(f["tense"])
    return ws

def check(f):
    """骨組みが辞書と文法に合っているか。合わなければ理由を返す"""
    if f.get("greet"): return None if POS.get(f["greet"]) == "g" else "あいさつでない"
    p = f.get("pred")
    if POS.get(p) not in ("v", "a"): return f"述語が動詞・形容詞でない: {p}"
    if f.get("subj") is None: return "主語がない"
    if POS[p] == "a" and f.get("obj"): return "形容詞の述語に目的語"
    if p == "である" and not f.get("obj"): return "である の後ろがない"
    for k, allowed in (("modal", {"できる", "したい"}), ("tense", {"過去", "未来"}), ("conj", {"そして", "でも"}), ("time", TIME)):
        if f.get(k) not in (None, "") and f[k] not in allowed: return f"{k} が違う: {f[k]}"
    def chk(x):
        if x is None: return None
        if isinstance(x, str): return None if POS.get(x) == "n" else f"名詞でない: {x}"
        if not isinstance(x, dict) or POS.get(x.get("n")) != "n": return f"名詞でない: {x}"
        if any(POS.get(a) != "a" for a in x.get("adj") or []): return f"形容詞でない: {x.get('adj')}"
        if x.get("num") not in (None, "") and not str(x["num"]).isdigit(): return f"数でない: {x['num']}"
        return chk(x.get("of"))
    for k in ("subj", "obj", "place"):
        if (e := chk(f.get(k))): return e
    if f.get("time") and f.get("place") in TIME: return "時が場所に入っている"
    if f.get("place") is not None and isinstance(f["place"], str) and f["place"] in TIME: return "時が場所に入っている"
    return None

def words(frames):
    """骨組みのリスト（1〜2文）→ 語の並び。文の区切りは "/" """
    out = []
    for i, f in enumerate(frames):
        if i: out.append("/")
        out += clause(f)
    return out

def to_unknown(ws): return " ".join("/" if w == "/" else JA2U[w] for w in ws)
def to_ja_words(text): return [U2JA.get(w) for w in text.split()]

def order(ws):
    """語順の説明。語の並びから当てはまる規則だけを機械的に並べる（学習データの3段目）"""
    if len(ws) == 1 and POS.get(ws[0]) == "g": return "あいさつは1語で文になる。"
    n = []
    if ws[0] == "？": n.append("疑問は文頭の「？」で表す")
    if "なぜ" in ws: n.append("「なぜ」は「？」の直後に置く")
    if ws[0] in ("そして", "でも") or (len(ws) > 1 and ws[1] in ("そして", "でも")): n.append("「そして」「でも」は文の前に置く")
    if "ない" in ws: n.append("「ない」は述語の直前に置く")
    for a in ("できる", "したい"):
        if a in ws: n.append(f"「{a}」は述語の直後に置く")
    if "で" in ws: n.append("場所は「で」を前に付けて後ろに置く")
    if ws[-1] in ("過去", "未来"): n.append(f"「{ws[-1]}」は文末に置いて時制を表す")
    if any(w.isdigit() for w in ws): n.append("数は名詞の後ろに1桁ずつ並べる")
    if "である" in ws: n.append("「AはBだ」は「である A B」")
    n.append("述語が文頭、次に主語、目的語の順。形容詞と持ち主は名詞の後ろに置く")
    return "。".join(n) + "。"

if __name__ == "__main__":
    print(len(VOCAB), "語")
    for w in ["私", "見る", "花", "美しい", "ない", "？", "2"]: print(w, JA2U[w])
    ex = [{"pred": "見る", "subj": "私", "obj": {"n": "花", "adj": ["美しい"]}, "place": "森", "time": "昨日", "tense": "過去"},
          {"pred": "行く", "q": True, "modal": "したい", "subj": "あなた", "place": {"n": "家", "of": "私"}},
          {"pred": "いる", "subj": "私", "place": "ここ", "time": None, "neg": False, "obj": {"n": "年", "num": "2026"}}]
    for f in ex: print(check(f), clause(f), "→", to_unknown(clause(f)))
