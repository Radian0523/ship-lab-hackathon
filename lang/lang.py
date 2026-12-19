"""p-victory の未知言語を扱う小さな道具。

- 単語とノートの文は lang/pvictory.json（p-victory から抜き出したもの）。
- ゲームでは、単語は英字コード（彼女 = SHE）を36個の専用の文字の絵で表示する。プレイヤーに見えるのは絵だけ。
- モデルには英字を見せない。英字のままだと英語として読めてしまうので、文字1つに中立な読み（音節）を1つ割り当て、
  単語を読みの並びで書く（SHE → teyune）。同じ文字は同じ読みになるので、文字と単語の関係はゲームと同じ。
"""
import json, os, pathlib
HERE = pathlib.Path(__file__).resolve().parent
D = json.load(open(HERE / "pvictory.json"))
READ = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    "ka mo ri tu ne so hi yu la pe za gi do be fu wa ko mi te nu sa ho ji ro ke pa vo xa xi xu xe xo qa qi qu qe".split()))
SYL = {v: k for k, v in READ.items()}
WORDS = D["words"]
JA2CODE = {w["ja"]: w["code"] for w in WORDS} | {"鱗粉": "DUST"}
CODE2JA = {w["code"]: w["ja"] for w in WORDS}
# 書き方は2通り試す。LANG_NOTATION=code なら英字コードのまま（SHE。画面で文字の絵に置き換えるだけ）、なければ中立な読み（teyune）
CODE = os.environ.get("LANG_NOTATION") == "code"
def read(code): return code if CODE else "".join(READ[c] for c in code)            # SHE → teyune
def unread(word):                                                  # teyune → SHE（読めなければ None）
    out = ""
    for i in range(0, len(word), 2):
        if word[i:i+2] not in SYL: return None
        out += SYL[word[i:i+2]]
    return out if len(word) % 2 == 0 else None
JA2U = {ja: read(c) for ja, c in JA2CODE.items()}
U2JA = {read(c): ja for c, ja in CODE2JA.items()}
def to_unknown(ja_words): return " ".join(JA2U[w] for w in ja_words)   # ["僕","救う"] → "done tekahone"
def to_ja_words(text): return [U2JA.get(w) for w in text.split()]
NOTE = [l for p in D["pages"] for l in p["lines"]]
if __name__ == "__main__":
    for l in NOTE[:5]: print(" ".join(l), "→", to_unknown(l))
    assert len(set(JA2U[w["ja"]] for w in WORDS)) == len(WORDS)
