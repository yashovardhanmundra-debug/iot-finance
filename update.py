"""Daily data refresh for the IoT finance project website.

1. Share prices: weekly closes from Screener.in for the five case companies and the Nifty 50.
   New data is merged into the existing data, so a failed or odd download never breaks the site.
2. Headlines: recent news from Google News RSS on security, privacy and fraud in Indian payments and IoT.

Only the Python standard library is used. The script rewrites the data blocks inside site/index.html.
"""
import datetime as dt
import email.utils
import json
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

PAGE = "site/index.html"
UA = {"User-Agent": "Mozilla/5.0 (student project data refresh; weekly prices)", "Accept": "application/json,text/xml,*/*"}

# Screener company ids (checked on screener.in) and the metric each uses
SERIES = {
    "DRREDDY": (852, "Price"),
    "JUBLFOOD": (1658, "Price"),
    "TATAPOWER": (3371, "Price"),
    "SUNPHARMA": (3245, "Price"),
    "STARHEALTH": (1275115, "Price"),
    "NIFTY": (1272594, "Index Price"),
}

NEWS_QUERIES = [
    "IoT payment security India",
    "UPI fraud RBI",
    "bank data breach India",
    "cyber attack India company data leak",
    "DPDP Act data protection banks",
    "digital payment fraud India",
]
KEYWORDS = re.compile(r"fraud|cyber|breach|hack|leak|privacy|security|secure|scam|malware|ransomware|iot|wearable|upi|dpdp|data protection|phishing|cert-in", re.I)
# a headline must also be about money, finance or IoT devices, so general tech news is left out
FINANCE = re.compile(r"\bbank|\bupi\b|payment|fintech|\brbi\b|npci|\bcard|\bsebi\b|insur|\bloan|wallet|financ|\bsbi\b|\bhdfc|\bicici|\baxis\b|\bkotak|paytm|phonepe|india inc|listed|shareholder|share price|\bstock|investor|\biot\b|wearable|smartwatch|connected device|smart device|\batm|\bpos\b|dpdp|cert-in", re.I)
MAX_HEADLINES = 10
NEWS_DAYS = 30


def get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:  # network hiccup: wait and retry
            last = e
            time.sleep(3 * (i + 1))
    raise last


def read_block(page, bid):
    m = re.search(r'(<script type="application/json" id="%s">)(.*?)(</script>)' % bid, page, re.S)
    if not m:
        raise SystemExit("data block %s not found" % bid)
    return m


def write_block(page, bid, obj):
    m = read_block(page, bid)
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return page[: m.start(2)] + text + page[m.end(2):]


def yymmdd(iso):
    return iso[2:4] + iso[5:7] + iso[8:10]


def fetch_series(cid, metric):
    url = "https://www.screener.in/api/company/%d/chart/?q=%s&days=2400" % (cid, urllib.parse.quote_plus(metric))
    data = json.loads(get(url))
    ds = [d for d in data.get("datasets", []) if d.get("metric") == metric]
    if not ds:
        raise ValueError("metric %s missing" % metric)
    vals = [(yymmdd(d), float(p)) for d, p in ds[0]["values"] if p not in (None, "")]
    vals = [(d, p) for d, p in vals if p > 0]
    vals.sort()
    return vals


def merge(old, new):
    """Merge new weekly points into the old series.

    Keeps the old start date, adds newer weeks, lets the latest download correct recent weeks,
    and rescales old-only points if Screener has adjusted for a split or bonus.
    Returns (merged, message) or (None, reason) if the new data looks wrong.
    """
    od = dict(zip(old["d"], old["p"]))
    nd = dict(new)
    if len(nd) < 50:
        return None, "too few points (%d)" % len(nd)
    if max(nd) < max(od):
        return None, "new data ends earlier (%s < %s)" % (max(nd), max(od))
    common = sorted(set(od) & set(nd))
    if len(common) < 20:
        return None, "too little overlap with old data"
    ratios = [nd[d] / od[d] for d in common]
    r = statistics.median(ratios)
    spread = statistics.median(abs(x / r - 1) for x in ratios)
    if spread > 0.02:
        return None, "new prices do not line up with old ones"
    start = min(od)
    out = {}
    first_new = min(nd)
    for d, p in od.items():
        if d < first_new:  # only weeks the new download does not cover
            out[d] = round(p * r, 2) if abs(r - 1) > 0.005 else p
    for d, p in nd.items():
        if d >= start:
            out[d] = p
    ds = sorted(out)
    msg = "%d -> %d points, last %s" % (len(od), len(ds), ds[-1])
    if abs(r - 1) > 0.005:
        msg += ", old prices rescaled x%.4f (split or bonus)" % r
    return {"d": ds, "p": [out[d] for d in ds]}, msg


def update_prices(px):
    ok = 0
    for key, (cid, metric) in SERIES.items():
        try:
            merged, msg = merge(px[key], fetch_series(cid, metric))
        except Exception as e:
            merged, msg = None, "download failed: %s" % e
        if merged:
            px[key]["d"], px[key]["p"] = merged["d"], merged["p"]
            ok += 1
            print("prices %-10s updated: %s" % (key, msg))
        else:
            print("prices %-10s kept old data: %s" % (key, msg))
        time.sleep(2)
    return ok


def update_news():
    now = dt.datetime.now(dt.timezone.utc)
    seen, items = [], []
    for q in NEWS_QUERIES:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": q + " when:%dd" % NEWS_DAYS, "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
        try:
            root = ET.fromstring(get(url))
        except Exception as e:
            print("news query failed (%s): %s" % (q, e))
            continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            src = (it.findtext("source") or "").strip()
            pub = it.findtext("pubDate")
            if not title or not link.startswith("https://"):
                continue
            if src and title.endswith(" - " + src):
                title = title[: -len(" - " + src)].strip()
            try:
                when = email.utils.parsedate_to_datetime(pub)
            except Exception:
                continue
            if (now - when).days > NEWS_DAYS or not KEYWORDS.search(title) or not FINANCE.search(title):
                continue
            words = set(re.findall(r"[a-z0-9]{3,}", title.lower()))
            if any(len(words & w) / max(1, len(words | w)) > 0.5 for w in seen):  # same story from another site
                continue
            seen.append(words)
            items.append({"date": when.date().isoformat(), "title": title, "source": src, "link": link, "_t": when.timestamp()})
        time.sleep(1)
    items.sort(key=lambda x: -x["_t"])
    out = []
    per_source = {}
    for x in items:  # at most 2 headlines from one source, so the list is varied
        if per_source.get(x["source"], 0) >= 2:
            continue
        per_source[x["source"]] = per_source.get(x["source"], 0) + 1
        x.pop("_t")
        out.append(x)
        if len(out) >= MAX_HEADLINES:
            break
    return out


def main():
    page = open(PAGE, encoding="utf-8").read()
    px = json.loads(read_block(page, "px").group(2))
    upd = json.loads(read_block(page, "upd").group(2))
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat()

    if update_prices(px):
        upd["prices"] = today
        page = write_block(page, "px", px)

    news = update_news()
    if len(news) >= 3:
        upd["news"] = today
        page = write_block(page, "hl", news)
        print("news: %d headlines" % len(news))
    else:
        print("news: only %d headlines found, kept the old list" % len(news))

    page = write_block(page, "upd", upd)
    open(PAGE, "w", encoding="utf-8").write(page)


if __name__ == "__main__":
    sys.exit(main())
