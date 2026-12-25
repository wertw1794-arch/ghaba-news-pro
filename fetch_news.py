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
