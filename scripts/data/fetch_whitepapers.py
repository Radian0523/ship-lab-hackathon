# /// script
# requires-python = ">=3.10"
# dependencies = ["beautifulsoup4"]
# ///
"""官公庁の白書（HTML版）から、人間が書いた日本語の段落を集める。

    uv run scripts/data/fetch_whitepapers.py [--max-pages N]

- 対象は 2022 年より前に公表された白書（生成AIの文章が混ざらないようにするため）。
- 総務省・環境省のサイトは「公共データ利用規約（第1.0版）」で、出典を記載すれば編集・加工して利用できる。
- 生のHTMLは data/raw/html/、段落は data/raw/paragraphs.jsonl（どちらも git 管理外）。
- サーバーに負荷をかけないよう、1リクエストごとに待つ。
"""
import argparse, hashlib, json, pathlib, re, time, urllib.parse, urllib.request
from collections import deque
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
UA = "Mozilla/5.0 (compatible; hackathon-research; low-rate)"

SOURCES = [
    {"id": "soumu-ict-r03", "title": "令和3年版 情報通信白書", "org": "総務省", "year": 2021,
     "start": "https://www.soumu.go.jp/johotsusintokei/whitepaper/ja/r03/index.html",
     "prefix": "https://www.soumu.go.jp/johotsusintokei/whitepaper/ja/r03/"},
    {"id": "soumu-ict-r02", "title": "令和2年版 情報通信白書", "org": "総務省", "year": 2020,
     "start": "https://www.soumu.go.jp/johotsusintokei/whitepaper/ja/r02/index.html",
     "prefix": "https://www.soumu.go.jp/johotsusintokei/whitepaper/ja/r02/"},
    {"id": "soumu-ict-r01", "title": "令和元年版 情報通信白書", "org": "総務省", "year": 2019,
     "start": "https://www.soumu.go.jp/johotsusintokei/whitepaper/ja/r01/index.html",
     "prefix": "https://www.soumu.go.jp/johotsusintokei/whitepaper/ja/r01/"},
    {"id": "env-r03", "title": "令和3年版 環境白書・循環型社会白書・生物多様性白書", "org": "環境省", "year": 2021,
     "start": "https://www.env.go.jp/policy/hakusyo/r03/index.html",
     "prefix": "https://www.env.go.jp/policy/hakusyo/r03/"},
    {"id": "env-r02", "title": "令和2年版 環境白書・循環型社会白書・生物多様性白書", "org": "環境省", "year": 2020,
     "start": "https://www.env.go.jp/policy/hakusyo/r02/index.html",
     "prefix": "https://www.env.go.jp/policy/hakusyo/r02/"},
    {"id": "env-r01", "title": "令和元年版 環境白書・循環型社会白書・生物多様性白書", "org": "環境省", "year": 2019,
     "start": "https://www.env.go.jp/policy/hakusyo/r01/index.html",
     "prefix": "https://www.env.go.jp/policy/hakusyo/r01/"},
]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
    for enc in ("utf-8", "cp932", "euc_jp"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "ignore")

JP = re.compile(r"[ぁ-んァ-ヶ一-龠]")
def paragraphs(html):
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "nav", "header", "footer", "table", "figure", "figcaption"]):
        t.decompose()
    for t in soup(["sup", "sub"]):  # 脚注番号
        t.decompose()
    for p in soup.find_all("p"):
        s = re.sub(r"\s+", " ", p.get_text()).strip()
        s = re.sub(r"(?<=[^A-Za-z0-9]) | (?=[^A-Za-z0-9])", "", s)  # 英単語どうしの間以外の空白を消す
        s = re.sub(r"[*＊※]\d+", "", s)  # 脚注の印
        if not (120 <= len(s) <= 450): continue
        if not s.endswith("。"): continue
        if len(JP.findall(s)) / len(s) < 0.6: continue
        if s.startswith(("出典", "（出典", "資料", "注", "※", "*")): continue
        yield s

def crawl(src, max_pages, delay):
    out_dir = RAW / "html" / src["id"]; out_dir.mkdir(parents=True, exist_ok=True)
    seen, q, rows = {src["start"]}, deque([src["start"]]), []
    n = 0
    while q and n < max_pages:
        url = q.popleft()
        cache = out_dir / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".html")
        try:
            if cache.exists():
                html = cache.read_text()
            else:
                html = fetch(url); cache.write_text(html); time.sleep(delay)
        except Exception as e:
            print("  skip", url, e); continue
        n += 1
        for s in paragraphs(html):
            rows.append({"source": src["id"], "org": src["org"], "title": src["title"], "year": src["year"], "url": url, "text": s})
        for a in BeautifulSoup(html, "html.parser").find_all("a", href=True):
            u = urllib.parse.urljoin(url, a["href"]).split("#")[0]
            if u.startswith(src["prefix"]) and u.endswith((".html", ".htm")) and u not in seen:
                seen.add(u); q.append(u)
    print(f"{src['id']}: pages={n} paragraphs={len(rows)} queued_left={len(q)}")
    return rows

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-pages", type=int, default=400)
    ap.add_argument("--delay", type=float, default=0.7)
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    allrows, seen = [], set()
    for src in SOURCES:
        for r in crawl(src, a.max_pages, a.delay):
            h = hashlib.sha1(r["text"].encode()).hexdigest()
            if h in seen: continue
            seen.add(h); allrows.append(r)
    with open(RAW / "paragraphs.jsonl", "w") as f:
        for r in allrows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("total unique paragraphs:", len(allrows))
