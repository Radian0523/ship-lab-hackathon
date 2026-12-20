# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright"]
# ///
"""「妖精のことば」のデモ動画を撮る。実物のアプリを動かし、その画面を stage_fairy.html の枠の中に映して録画する。

    uv run lang/app/server.py                              （別の端末で。http://localhost:8770）
    uv run scripts/demo/record_fairy.py 出力先のフォルダ

- 妖精の返事は、録画中に実際にモデルが作る。早送りも差し替えもしていない。
- 冒頭の読めない文も、撮る直前に同じアプリから取ったもの。
- Chrome（インストール済みのもの）を使う。仕上げに ffmpeg で mp4 にする。
"""
import base64, json, pathlib, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lang"))
from lang import JA2U, U2JA, POS
APP = "http://localhost:8770"
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "demo_out").resolve(); OUT.mkdir(parents=True, exist_ok=True)

def ask(body):
    req = urllib.request.Request(APP + "/api/ask", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))
first = ask({"task": "reply", "text": "あなたは誰？"})["codes"]  # 準備運動を兼ねる
cut = first.index("/") if "/" in first else len(first)
s1, s2 = first[:cut], first[cut + 1:]

with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=True)
    ctx = br.new_context(viewport={"width": 1920, "height": 1080})
    page = ctx.new_page()
    RAW = OUT / "raw"; RAW.mkdir(exist_ok=True); [f.unlink() for f in RAW.glob("*.jpg")]
    frames, cdp = [], ctx.new_cdp_session(page)
    def on_frame(ev):
        f = RAW / f"{len(frames):05d}.jpg"; f.write_bytes(base64.b64decode(ev["data"])); frames.append((ev["metadata"]["timestamp"], f))
        cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
    cdp.on("Page.screencastFrame", on_frame)
    page.goto((ROOT / "scripts/demo/stage_fairy.html").as_uri())
    page.evaluate("([a,s1,s2]) => { sentence('s1', a, s1); sentence('s2', a, s2); loadApp(a); }", [APP, s1, s2])
    fr = page.frame_locator("#frame")
    fr.locator(".chip").first.wait_for()
    n = [0]
    def shot(): n[0] += 1; page.screenshot(path=str(OUT / f"shot{n[0]:02d}.png"))
    def wait(s): page.wait_for_timeout(int(s * 1000))
    def cap(t): page.evaluate("t => cap(t)", t)
    def show(s): page.evaluate("s => show(s)", s)
    def point(loc, dx=0.5, dy=0.5):
        # 枠は1.5倍に拡大して映しているので、枠の中の座標を1.5倍して矢印を動かす。押すのは枠の中の要素そのもの
        b = loc.evaluate("e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }")
        page.evaluate("([x,y]) => cursor(x,y)", [(b[0] + b[2] * dx) * 1.5, (b[1] + b[3] * dy) * 1.5]); wait(0.7)
        page.evaluate("click()"); wait(0.15)
    def press(loc): point(loc); loc.evaluate("e => e.click()")
    def answered(k): fr.locator(".fairy .foot button").nth(k - 1).wait_for(timeout=120000)   # k 個めの返事（「訳を見る」が出たら届いている）
    def guess(code, text):
        box = fr.locator(f'.row[data-c="{code}"] input'); point(box, 0.3); box.evaluate("e => e.focus()")
        box.press_sequentially(text, delay=120); wait(0.4)

    wait(1.0)
    cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 95, "everyNthFrame": 1})
    t0 = time.time()

    # 1. 読めない文
    show("hook"); cap("2026年。AIは、人間の言葉をほとんど話せる。"); wait(3.2)
    cap("これは、どのAIも知らない言葉。"); wait(3.2); shot()

    # 2. 題名
    show("title"); cap("この言葉を、小さなモデルに一から教えた。"); wait(3.6); shot()

    # 3. 話しかける
    show("app"); cap("日本語で話しかけると、妖精は自分の言葉だけで返す。"); wait(0.8)
    press(fr.locator(".chip", has_text="あなたは誰？")); answered(1); wait(2.2); shot()
    press(fr.locator(".chip", has_text="花は好き？")); cap("返事は、手元のモデルがその場で作っている。"); answered(2); wait(2.0); shot()

    # 4. 推理する
    cap("返事から、語の意味を推理して書きこむ。")
    # 書きこむ語は、録画中に妖精が実際に使った語から選ぶ。当たり2つと、外れ1つ（述語を「食べる」と推理する）
    used = [c for m in next(f for f in page.frames if f.url.startswith(APP)).evaluate("() => JSON.parse(localStorage.getItem('fairy-words-v2')).log") if m["who"] == "fairy" for c in m["codes"] if c != "/"]
    hits = [JA2U[w] for w in ("私", "花", "星", "歌", "森", "あなた") if JA2U[w] in used][:2]
    miss = next((c for c in used if POS[U2JA[c]] in ("v", "a") and U2JA[c] != "食べる"), None)
    for c in hits: guess(c, U2JA[c])
    if miss: guess(miss, "食べる")
    press(fr.locator("#check")); cap("当たった語は、会話の中の同じ語すべてに意味が出る。"); wait(4.2); shot()

    # 5. 確かめる
    cap("自分の文を、妖精のことばで言ってもらうこともできる。")
    fr.locator("#mode").select_option("say"); fr.locator("#mode").evaluate("e => e.dispatchEvent(new Event('change'))")
    box = fr.locator("#text"); point(box, 0.3); box.evaluate("e => e.focus()"); box.press_sequentially("明日、森で星を見たい。", delay=90); wait(0.3)
    press(fr.locator("#send")); answered(3); wait(2.8); shot()
    page.evaluate("cursor(900, 1200)")

    # 6. 育て方
    show("how"); page.evaluate("row('how1')"); cap("121語の言葉を一から作り、例文を Adaption で学習した。"); wait(5.5)
    page.evaluate("row('how2')"); cap("辞書は渡していない。モデル自身が言葉を覚えている。"); wait(4.5); shot()

    # 7. 結果
    show("result"); cap("辞書を渡しただけのモデルと、同じ問題で比べた。"); wait(8.5); shot()

    # 8. 締め
    show("end"); cap("コードは公開している。"); wait(5.0); shot()

    wait(0.3); t1 = time.time()
    cdp.send("Page.stopScreencast"); ctx.close(); br.close()

lst = OUT / "frames.txt"
with open(lst, "w") as f:
    for (ts, fp), nxt in zip(frames, [x[0] for x in frames[1:]] + [frames[-1][0] + 0.3]):
        f.write(f"file '{fp}'\nduration {max(nxt - ts, 0.001):.4f}\n")
    f.write(f"file '{frames[-1][1]}'\n")
mp4 = OUT / "fairy_demo.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                "-vf", "fps=30,scale=1920:1080:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-movflags", "+faststart", str(mp4)], check=True)
print(f"{mp4}  {t1 - t0:.1f}秒  {len(frames)}枚")
