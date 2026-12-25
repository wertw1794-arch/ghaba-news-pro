import os, json, time, calendar, re, hashlib, concurrent.futures
import feedparser, requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone

FEEDS = [
    ("تلفزيون سوريا", "https://syria.tv", "أخبار سوريا"),
    ("عنب بلدي", "https://enabbaladi.net", "أخبار سوريا"),
    ("وكالة سانا", "https://sana.sy", "أخبار سوريا"),
    ("الجزيرة", "https://aljazeera.net", "سياسة"),
    ("فرانس 24", "https://france24.com", "سياسة"),
    ("العربي الجديد", "https://alaraby.co.uk", "سياسة"),
    ("BBC عربي", "https://bbci.co.uk", "عالمي"),
    ("روسيا اليوم", "https://rt.com", "عالمي"),
    ("DW عربية", "https://dw.com", "عالمي"),
    ("CNBC عربية", "https://cnbcarabia.com", "اقتصاد"),
    ("الشرق بلومبرغ", "https://asharqbusiness.com", "اقتصاد"),
    ("الطبي", "https://altibbi.com", "طب وصحة"),
    ("BBC صحة", "https://bbci.co.uk", "طب وصحة"),
    ("في الجول", "https://filgoal.com", "رياضة"),
    ("كووورة", "https://kooora.com", "رياضة"),
    ("التقنية بلا حدود", "https://unlimit-tech.com", "تكنولوجيا"),
    ("عالم التقنية", "https://tech-wd.com", "تكنولوجيا"),
    ("عربي بوست", "https://arabicpost.net", "تريندات منوعات"),
    ("سيدتي", "https://sayidaty.net", "تريندات منوعات"),
    ("فوشيا", "https://foochia.com", "تريندات منوعات"),
]

SYRIA_RE = re.compile(r"سوريا|سوري|دمشق|حلب|حمص|حماة|اللاذقية|طرطوس|إدلب|درعا|السويداء|دير الزور|الحسكة|الرقة|القنيطرة|تدمر|منبج|عفرين|الليرة السورية|سانا")
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0"}

def scrape_rates():
    old = {"usd": "مبيع 14,400 | شراء 14,200", "eur": "مبيع 15,750 | شراء 15,400", "gold": "1,150,000 ل.س"}
    if os.path.exists("rates.json"):
        try:
            old.update(json.load(open("rates.json", encoding="utf-8")))
        except Exception:
            pass
    try:
        r = requests.get("https://syria.tv", headers=HDR, timeout=15)
        txt = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
        u = re.search(r"دولار أمريكي\s*(\d[\d,.]+)\s*(\d[\d,.]+)", txt)
        e = re.search(r"يورو\s*(\d[\d,.]+)\s*(\d[\d,.]+)", txt)
        if u: old["usd"] = f"مبيع {u.group(1)} | شراء {u.group(2)}"
        if e: old["eur"] = f"مبيع {e.group(1)} | شراء {e.group(2)}"
    except Exception:
        pass
    try:
        rg = requests.get("https://sp-today.com", headers=HDR, timeout=12)
        mg = re.search(r"عيار\s*21.*?(\d{1,3}(?:,\d{3})+)", rg.text, re.S)
        if mg: old["gold"] = f"{mg.group(1)} ل.س"
    except Exception:
        pass
    old["updated"] = datetime.now(timezone.utc).isoformat()
    json.dump(old, open("rates.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def find_image(entry, url):
    if entry.get("media_content"):
        u = entry.media_content[0].get("url", "")
        if u.startswith("http"): return u
    if entry.get("media_thumbnail"):
        u = entry.media_thumbnail[0].get("url", "")
        if u.startswith("http"): return u
    for lk in entry.get("links", []):
        if str(lk.get("type", "")).startswith("image/") and str(lk.get("href", "")).startswith("http"):
            return lk["href"]
    soup = BeautifulSoup(entry.get("summary", "") + entry.get("description", ""), "html.parser")
    im = soup.find("img")
    if im and im.get("src", "").startswith("http"):
        return im["src"]
    try:
        pg = requests.get(url, headers=HDR, timeout=6).text
        og = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', pg)
        if og and og.group(1).startswith("http"):
            return og.group(1)
    except Exception:
        pass
    return ""

def pull_feed(item):
    src, link, cat = item
    out = []
    try:
        resp = requests.get(link, headers=HDR, timeout=12)
        parsed = feedparser.parse(resp.content)
        for row in parsed.entries[:15]:
            t = row.get("title", "").strip()
            u = row.get("link", "").strip()
            if not t or not u: continue
            desc = BeautifulSoup(row.get("summary", row.get("description", "")), "html.parser").get_text(" ", strip=True)[:260]
            st = row.get("published_parsed") or row.get("updated_parsed")
            epoch = int(calendar.timegm(st)) if st else int(time.time())
            real_cat = cat
            if cat in ("أخبار سوريا", "سياسة"):
                real_cat = "أخبار سوريا" if SYRIA_RE.search(t + " " + desc) else "سياسة"
            out.append({
                "id": hashlib.md5(u.encode()).hexdigest()[:12],
                "title": t, "summary": desc, "url": u, "image": find_image(row, u),
                "source": src, "category": real_cat, "ts": epoch,
                "iso": datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()
            })
    except Exception:
        pass
    return out

def main():
    scrape_rates()
    os.makedirs("archive", exist_ok=True)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = f"archive/{day}.json"
    saved = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else []
    seen = {x["id"] for x in saved}
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for batch in ex.map(pull_feed, FEEDS):
            for art in batch:
                if art["id"] not in seen:
                    saved.append(art)
                    seen.add(art["id"])
    saved.sort(key=lambda x: x.get("ts", 0), reverse=True)
    json.dump(saved, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(saved[:250], open("news.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    days = sorted([f[:-5] for f in os.listdir("archive") if f.endswith(".json") and f != "index.json"], reverse=True)
    json.dump(days, open("archive/index.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
def build_html():
    css = """
    :root{--p:#0b4f32;--a:#10b981;--bg:#f4f7f5;--c:#fff;--t:#1e293b;--m:#64748b;--b:#e2e8f0}
    body.dark{--bg:#0f172a;--c:#1e293b;--t:#f1f5f9;--m:#94a3b8;--b:#334155}
    *{box-sizing:border-box;margin:0;padding:0;font-family:system-ui,sans-serif}
    body{background:var(--bg);color:var(--t);line-height:1.6}
    header{background:linear-gradient(135deg,#073823,var(--p));color:#fff;padding:16px}
    .hi{max-width:1200px;margin:auto;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:14px}
    .hl{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
    .rb{background:rgba(0,0,0,.3);border:1px solid rgba(255,255,255,.2);border-radius:12px;padding:8px 14px;font-size:12.5px;min-width:240px}
    .clk{background:#fde047;color:#1e293b;padding:2px 8px;border-radius:6px;font-weight:800;display:block;text-align:center;margin-bottom:4px;direction:ltr}
    nav{background:var(--c);position:sticky;top:0;z-index:99;overflow-x:auto;white-space:nowrap;padding:10px;text-align:center;border-bottom:1px solid var(--b)}
    nav button,nav select{background:transparent;border:1px solid transparent;padding:6px 13px;margin:0 2px;font-size:13.5px;font-weight:700;color:var(--t);border-radius:20px;cursor:pointer}
    nav button.active{background:var(--p);color:#fff}
    nav select{border-color:var(--b);background:var(--bg)}
    .box{max-width:1200px;margin:16px auto;padding:0 14px}
    .tk{background:var(--c);border:1px solid var(--b);border-bottom:3px solid var(--a);display:flex;align-items:center;border-radius:10px;overflow:hidden;margin-bottom:18px}
    .tkl{background:#dc2626;color:#fff;padding:10px 14px;font-weight:800;white-space:nowrap}
    .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}
    .card{background:var(--c);border-radius:12px;overflow:hidden;border:1px solid var(--b);display:flex;flex-direction:column}
    .card img{width:100%;height:195px;object-fit:cover;background:#1e293b}
    .cb{padding:14px;flex:1;display:flex;flex-direction:column}
    .bdg{align-self:flex-start;background:#d1fae5;color:#065f46;font-size:11.5px;font-weight:700;padding:2px 10px;border-radius:12px;margin-bottom:8px}
    .card h3{font-size:16.5px;margin-bottom:8px}
    .card p{font-size:13.5px;color:var(--m);margin-bottom:12px;flex:1}
    .cf{display:flex;justify-content:space-between;align-items:center;border-top:1px solid var(--b);padding-top:10px}
    .btn{background:var(--p);color:#fff;border:none;padding:6px 13px;border-radius:8px;font-weight:700;cursor:pointer}
    .tm{color:var(--a);font-weight:700;font-size:12px;display:block}
    .mdl{display:none;position:fixed;inset:0;background:rgba(0,0,0,.78);z-index:999;padding:14px;overflow-y:auto}
    .mc{background:var(--c);max-width:760px;margin:20px auto;border-radius:14px;overflow:hidden}
    .mh{padding:12px 18px;background:var(--p);color:#fff;display:flex;justify-content:space-between;align-items:center}
    """
    lt, gt = chr(60), chr(62)
    tag = lambda name, inner="", attr="": f"{lt}{name}{' '+attr if attr else ''}{gt}{inner}{lt}/{name}{gt}"
    head = tag("meta", "", 'charset="UTF-8"') + tag("title", "الغابة نيوز | Ghaba News") + tag("style", css)
    cats = ["الكل","أخبار سوريا","سياسة","عالمي","اقتصاد","طب وصحة","رياضة","تكنولوجيا","تريندات منوعات"]
    nav_btns = "".join(f'{lt}button class="{"active" if c=="الكل" else ""}" onclick="setCat(\'{c}\',this)"{gt}{c}{lt}/button{gt}' for c in cats)
    arch_sel = f'{lt}select id="arch" onchange="loadArch(this.value)"{gt}{lt}option value="live"{gt}📅 أرشيف اليوم{lt}/option{gt}{lt}/select{gt}'
    hdr = f'{lt}header{gt}{lt}div class="hi"{gt}{lt}div{gt}{lt}h1{gt}الغابة نيوز | Ghaba News{lt}/h1{gt}{lt}/div{gt}{lt}div class="rb"{gt}{lt}span class="clk" id="clk"{gt}--:--:--{lt}/span{gt}{lt}div{gt}💵 الدولار: {lt}b id="u"{gt}...{lt}/b{gt}{lt}/div{gt}{lt}div{gt}💶 اليورو: {lt}b id="e"{gt}...{lt}/b{gt}{lt}/div{gt}{lt}div{gt}🪙 الذهب 21: {lt}b id="g"{gt}...{lt}/b{gt}{lt}/div{gt}{lt}/div{gt}{lt}/div{gt}{lt}/header{gt}'
    nav = f'{lt}nav id="nb"{gt}{nav_btns}{arch_sel}{lt}/nav{gt}'
    main_box = f'{lt}div class="box"{gt}{lt}div class="tk"{gt}{lt}div class="tkl"{gt}عاجل{lt}/div{gt}{lt}marquee id="mq" direction="right" scrollamount="5" style="flex:1;padding:10px;font-weight:700"{gt}جاري التحميل...{lt}/marquee{gt}{lt}/div{gt}{lt}div class="grid" id="gd"{gt}{lt}/div{gt}{lt}/div{gt}'
    modal = f'{lt}div class="mdl" id="md" onclick="if(event.target===this)clsM()"{gt}{lt}div class="mc"{gt}{lt}div class="mh"{gt}{lt}span id="mc"{gt}{lt}/span{gt}{lt}button onclick="clsM()" style="background:none;border:none;color:#fff;font-size:24px;cursor:pointer"{gt}&times;{lt}/button{gt}{lt}/div{gt}{lt}div style="padding:18px"{gt}{lt}img id="mi" style="width:100%;max-height:380px;object-fit:cover;border-radius:8px;margin-bottom:12px"{gt}{lt}h2 id="mt" style="margin-bottom:10px"{gt}{lt}/h2{gt}{lt}p id="mdsc" style="line-height:1.8;margin-bottom:14px"{gt}{lt}/p{gt}{lt}a id="ml" target="_blank" style="color:var(--a);font-weight:700"{gt}المصدر الأصلي ↗{lt}/a{gt}{lt}/div{gt}{lt}/div{gt}{lt}/div{gt}'

        scr = f'{lt}script src="app.js"{gt}{lt}/script{gt}'
    open("index.html", "w", encoding="utf-8").write(f'{lt}!DOCTYPE html{gt}{lt}html lang="ar" dir="rtl"{gt}{lt}head{gt}{head}{lt}/head{gt}{lt}body{gt}{hdr}{nav}{main_box}{modal}{scr}{lt}/body{gt}{lt}/html{gt}')

build_html()

