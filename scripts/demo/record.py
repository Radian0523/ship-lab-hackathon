# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright"]
# ///
"""デモ動画を撮る。実物のアプリを動かし、その画面を stage.html の枠の中に映して録画する。

    uv run app/server.py                         （別の端末で。http://localhost:8765）
    uv run scripts/demo/record.py 出力先のフォルダ

- 書き直しは録画中に実際にモデルが行う。早送りも差し替えもしていない。
- 冒頭の「通したあと」の文章も、撮る直前に同じアプリから取ったもの。
- Chrome（インストール済みのもの）を使う。仕上げに ffmpeg で mp4 にする。
"""
import base64, json, pathlib, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = "http://localhost:8765"
OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "demo_out").resolve(); OUT.mkdir(parents=True, exist_ok=True)
SAMPLE_ID = 4  # 提案資料（絵文字・太字・決まり文句が入った231字）
samples = [json.loads(l) for l in open(ROOT / "experiments/01_base_check/samples.jsonl")]
idx = next(i for i, s in enumerate(samples) if s["id"] == SAMPLE_ID)
before = samples[idx]["text"]

def rewrite(text):
    req = urllib.request.Request(APP + "/api/rewrite", json.dumps({"text": text}).encode(), {"Content-Type": "application/json"})
    return [d["output"] for d in map(json.loads, urllib.request.urlopen(req)) if d["type"] == "end"]

parts = rewrite(before)  # 準備運動を兼ねる
after = "\n\n".join(parts).replace(":\n\n-", ":\n-")
MARKS = ["🚀", "💡", "✅", "**", "単なるツール導入ではなく", "力強く後押しする"]
KEEP = ["3,200", "5名", "12分", "7分", "480万円"]

with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=True)
    ctx = br.new_context(viewport={"width": 1920, "height": 1080})
    page = ctx.new_page()
    # 画面の変化を1枚ずつ受け取って保存する（Chrome の screencast）。あとで時刻どおりに並べて動画にする
    RAW = OUT / "raw"; RAW.mkdir(exist_ok=True); [f.unlink() for f in RAW.glob("*.jpg")]
    frames, cdp = [], ctx.new_cdp_session(page)
    def on_frame(ev):
        f = RAW / f"{len(frames):05d}.jpg"; f.write_bytes(base64.b64decode(ev["data"])); frames.append((ev["metadata"]["timestamp"], f))
        cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
    cdp.on("Page.screencastFrame", on_frame)
    page.goto((ROOT / "scripts/demo/stage.html").as_uri())
    page.evaluate("([a,b,m,k]) => { fill('beforeText', a, m); fill('afterText', b, k); }", [before, after, MARKS, KEEP])
    page.evaluate(f"loadApp('{APP}')")
    fr = page.frame_locator("#frame")
    fr.locator("#sample option").nth(idx + 1).wait_for(state="attached")
    n = [0]
    def shot(): n[0] += 1; page.screenshot(path=str(OUT / f"shot{n[0]:02d}.png"))
    def wait(s): page.wait_for_timeout(int(s * 1000))
    def cap(t): page.evaluate("t => cap(t)", t)
    def show(s): page.evaluate("s => show(s)", s)
    def hit(words): page.evaluate("ws => document.querySelectorAll('.scene.on .m').forEach(m => ws.includes(m.textContent) && m.classList.add('hit'))", words)
    def point(sel, dx=0.5, dy=0.5):
        # 枠は1.5倍に拡大して映しているので、枠の中の座標を1.5倍して矢印を動かす。押すのは枠の中の要素そのもの
        b = fr.locator(sel).evaluate("e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }")
        page.evaluate("([x,y]) => cursor(x,y)", [(b[0] + b[2] * dx) * 1.5, (b[1] + b[3] * dy) * 1.5]); wait(0.75)
        page.evaluate("click()"); wait(0.15)
    def press(sel): fr.locator(sel).evaluate("e => e.click()")
    def started(): fr.locator("#go[disabled]").wait_for(timeout=5000)
    def done(): fr.locator("#go:not([disabled])").wait_for(timeout=120000)

    wait(1.0)
    cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 95, "everyNthFrame": 1})
    t0 = time.time()

    # 1. 困りごと：AIっぽい文章
    show("before"); cap("2026年。提案書の下書きは、AIに書かせている。"); wait(2.2)
    hit(["🚀", "💡", "✅"]); wait(0.6); hit(["**"]); wait(0.6); hit(MARKS)
    cap("絵文字、太字、決まり文句。この飾りを落としたい。"); wait(3.0); shot()

    # 2. 先に結果を見せる
    show("after"); cap("ノンスロップに通すと、こうなる。"); wait(2.4)
    hit(KEEP); cap("数字は変えない。"); wait(2.6); shot()

    # 3. 題名
    show("title"); cap("手元のパソコンの中だけで動く、書き直しの道具。"); wait(3.4); shot()

    # 4. 実演
    show("app"); cap("AIが書いた文章を貼って、「書き直す」を押す。"); wait(1.0)
    point("#sample"); fr.locator("#sample").select_option(str(idx)); wait(1.6)
    point("#go"); press("#go"); started()
    cap("Adaption で育てた小さなモデルが、この Mac の中で書き直す。")
    done(); wait(1.2); shot()
    cap("文章は外に送らない。"); wait(2.6)

    # 5. 変えたところ
    point("#tabDiff"); press("#tabDiff")
    cap("消したところは赤、足したところは緑。"); wait(5.0); shot()

    # 6. 育てる前のモデルと比べる
    point("#tabText"); press("#tabText")
    point("#cmp", 0.1); fr.locator("#cmp").evaluate("e => { e.checked = true; }"); wait(0.3)
    point("#go"); press("#go"); started()
    cap("育てる前の同じモデルにも、同じ文章を渡す。")
    done()
    fr.locator("#out").evaluate("""o => {
      o.querySelectorAll('.base .text').forEach(p => ['単なるツール導入ではなく','力強く後押しする'].forEach(w => {
        if (p.textContent.includes(w)) p.innerHTML = p.innerHTML.split(w).join('<mark style="background:#f4d35e;color:#1c1b19">' + w + '</mark>'); }));
      o.scrollTo({top: o.children[1].offsetTop - o.offsetTop - 8, behavior: 'smooth'}); }""")
    cap("育てる前のモデルは「単なる〜ではなく」を残す。"); wait(4.0); shot()
    fr.locator("#out").evaluate("o => o.scrollTo({top: o.scrollHeight, behavior: 'smooth'})")
    cap("「力強く後押しする」も残す。"); wait(3.6); shot()
    page.evaluate("cursor(900, 1200)")

    # 7. 育て方
    show("how"); page.evaluate("row('how1')"); cap("人が書いた白書の段落を、まずAI風に書き換える。"); wait(4.8)
    page.evaluate("row('how2')"); cap("その逆向き、AI風の文から人の文へ、を学習させた。"); wait(4.8)
    page.evaluate("row('how3')"); cap("学習は Adaption。元のモデルは Qwen3.5-4B。"); wait(3.8); shot()

    # 8. 結果
    show("result"); cap("育てる前と後を、同じ文で比べた。"); wait(8.0); shot()

    # 9. 締め
    show("end"); cap("コードとモデルは公開している。"); wait(6.0); shot()

    wait(0.3); t1 = time.time()
    cdp.send("Page.stopScreencast"); ctx.close(); br.close()

# 1枚ごとに「次の1枚までの時間」を付けて並べる
lst = OUT / "frames.txt"
with open(lst, "w") as f:
    for (ts, fp), nxt in zip(frames, [x[0] for x in frames[1:]] + [frames[-1][0] + 0.3]):
        f.write(f"file '{fp}'\nduration {max(nxt - ts, 0.001):.4f}\n")
    f.write(f"file '{frames[-1][1]}'\n")

mp4 = OUT / "nonslop_demo.mp4"
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-shortest",
                "-vf", "fps=30,scale=1920:1080:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-movflags", "+faststart", str(mp4)], check=True)
print(f"{mp4}  {t1 - t0:.1f}秒  {len(frames)}枚")
