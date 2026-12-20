"""妖精のことばの文字（音節50個）を SVG で描く。

    python3 lang/glyphs.py   → lang/app/static/glyph/<音節>.svg

子音で形が決まり、母音で印が決まる。同じ子音の文字は同じ形をしているので、解読の手がかりになる。
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from lang import CONS, VOWS

SHAPE = {  # 子音 → 形（100×100 の枠の上の方に描く）
    "p": '<circle cx="50" cy="44" r="22"/>',
    "t": '<path d="M50 20 L76 68 L24 68 Z"/>',
    "k": '<path d="M28 24 H72 V66 H28 Z"/>',
    "s": '<path d="M24 26 Q50 92 76 26"/>',
    "m": '<path d="M24 68 Q50 2 76 68"/>',
    "n": '<path d="M50 18 V72 M30 36 H70"/>',
    "r": '<path d="M20 62 L35 28 L50 62 L65 28 L80 62"/>',
    "l": '<path d="M50 44 m-5 0 a5 5 0 1 1 10 0 a12 12 0 1 1 -24 0 a20 20 0 1 1 40 0"/>',
    "v": '<path d="M62 20 A26 26 0 1 0 62 70 A19 19 0 1 1 62 20 Z" fill="currentColor"/>',
    "f": '<path d="M50 16 L76 45 L50 74 L24 45 Z"/>',
}
MARK = {  # 母音 → 印（形の下に付ける）
    "a": "",
    "e": '<circle cx="50" cy="88" r="5" fill="currentColor" stroke="none"/>',
    "i": '<circle cx="38" cy="88" r="5" fill="currentColor" stroke="none"/><circle cx="62" cy="88" r="5" fill="currentColor" stroke="none"/>',
    "o": '<path d="M34 88 H66"/>',
    "u": '<path d="M38 82 L50 94 L62 82"/>',
}

if __name__ == "__main__":
    out = pathlib.Path(__file__).resolve().parent / "app" / "static" / "glyph"
    out.mkdir(parents=True, exist_ok=True)
    for c in CONS:
        for v in VOWS:
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" color="#1d1b18">'
                   f'<g fill="none" stroke="currentColor" stroke-width="7" stroke-linecap="round" stroke-linejoin="round">'
                   f'{SHAPE[c]}{MARK[v]}</g></svg>')
            (out / f"{c}{v}.svg").write_text(svg)
    print(len(CONS) * len(VOWS), "文字を書きました:", out)
