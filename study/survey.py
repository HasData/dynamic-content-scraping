"""Survey: how often does a JS-heavy page need a browser?

For each URL: robots check, one Playwright visit (default Chromium, no stealth) that records
JSON XHR/fetch responses and the document request headers, one plain HTTP fetch with the same
headers, inline-data detection on the raw HTML, and a replay of the largest JSON endpoint
without cookies. Writes results/survey.json and prints one line per page.
"""
import json, re, sys, time, pathlib, urllib.robotparser
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

OUT = pathlib.Path(__file__).parent / "results" / "survey.json"
SITES = [
    ("practice", "https://quotes.toscrape.com/js/"),
    ("practice", "https://quotes.toscrape.com/scroll"),
    ("practice", "https://quotes.toscrape.com/js-delayed/"),
    ("practice", "https://www.scrapethissite.com/pages/ajax-javascript/"),
    ("practice", "https://www.scrapethissite.com/pages/forms/"),
    ("practice", "https://books.toscrape.com/"),
    ("practice", "https://quotes.toscrape.com/"),
    ("docs", "https://react.dev/learn"),
    ("docs", "https://vuejs.org/guide/introduction.html"),
    ("docs", "https://angular.dev/overview"),
    ("docs", "https://nextjs.org/docs"),
    ("docs", "https://svelte.dev/docs/svelte/overview"),
    ("docs", "https://docs.astro.build/en/getting-started/"),
    ("docs", "https://tailwindcss.com/docs/installation/using-vite"),
    ("docs", "https://vite.dev/guide/"),
    ("docs", "https://docs.python.org/3/library/asyncio.html"),
    ("docs", "https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API"),
    ("catalog", "https://demo.vercel.store/"),
    ("catalog", "https://www.allbirds.com/collections/mens"),
    ("catalog", "https://www.gymshark.com/collections/all-products"),
    ("catalog", "https://store.steampowered.com/search/?term=strategy"),
    ("catalog", "https://www.ikea.com/us/en/cat/sofas-fu003/"),
    ("catalog", "https://www2.hm.com/en_us/men/products/view-all.html"),
    ("catalog", "https://www.target.com/s?searchTerm=headphones"),
    ("catalog", "https://www.newegg.com/p/pl?d=ssd"),
    ("catalog", "https://www.etsy.com/search?q=lamp"),
    ("news", "https://news.ycombinator.com/"),
    ("news", "https://www.bbc.com/news"),
    ("news", "https://www.theverge.com/"),
    ("news", "https://techcrunch.com/"),
    ("news", "https://www.theguardian.com/international"),
    ("news", "https://www.reuters.com/"),
    ("news", "https://www.nytimes.com/"),
    ("community", "https://github.com/trending"),
    ("community", "https://stackoverflow.com/questions"),
    ("community", "https://dev.to/"),
    ("community", "https://www.producthunt.com/"),
    ("community", "https://pypi.org/project/requests/"),
    ("community", "https://www.npmjs.com/package/express"),
    ("community", "https://crates.io/crates/serde"),
    ("community", "https://hub.docker.com/_/python"),
    ("data", "https://coinmarketcap.com/"),
    ("data", "https://www.coingecko.com/"),
    ("data", "https://finance.yahoo.com/quote/AAPL/"),
    ("data", "https://www.tradingview.com/markets/"),
    ("data", "https://weather.com/weather/today/l/USNY0996:1:US"),
    ("data", "https://www.imdb.com/chart/top/"),
    ("listings", "https://www.indeed.com/jobs?q=python"),
    ("listings", "https://www.glassdoor.com/Job/python-jobs-SRCH_KO0,6.htm"),
    ("listings", "https://remoteok.com/"),
    ("listings", "https://www.zillow.com/homes/for_sale/"),
]

STATE_RE = re.compile(r"window\.(__INITIAL_STATE__|__NUXT__|__NUXT_DATA__|__APOLLO_STATE__|__PRELOADED_STATE__|__INITIAL_DATA__|__remixContext|__DATA__|__STATE__|__reactRouterContext)\s*=")
BLOCK_RE = re.compile(r"just a moment|access denied|are you a human|verify you are human|captcha|attention required|unusual traffic|pardon our interruption|request blocked", re.I)
DROP_HEADERS = {"cookie", "host", "content-length", "accept-encoding"}


def robots_ok(url):
    p = urlparse(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = requests.get(f"{p.scheme}://{p.netloc}/robots.txt", timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code >= 400:
            return True
        rp.parse(r.text.splitlines())
        return rp.can_fetch("*", url)
    except Exception:
        return True


def visible_text(html):
    soup = BeautifulSoup(html, "lxml")
    for t in soup(["script", "style", "noscript", "template", "svg"]):
        t.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


def inline_data(html):
    soup = BeautifulSoup(html, "lxml")
    out = {"next_data_bytes": 0, "next_flight_chunks": 0, "ld_json_count": 0, "ld_json_bytes": 0,
           "json_script_count": 0, "json_script_bytes": 0, "state_var": None}
    nd = soup.find("script", id="__NEXT_DATA__")
    if nd:
        out["next_data_bytes"] = len(nd.string or "")
    out["next_flight_chunks"] = html.count("self.__next_f.push")
    for s in soup.find_all("script", type="application/ld+json"):
        out["ld_json_count"] += 1
        out["ld_json_bytes"] += len(s.string or "")
    for s in soup.find_all("script", type="application/json"):
        if s.get("id") == "__NEXT_DATA__":
            continue
        out["json_script_count"] += 1
        out["json_script_bytes"] += len(s.string or "")
    m = STATE_RE.search(html)
    out["state_var"] = m.group(1) if m else None
    return out


def survey(category, url, pw):
    row = {"category": category, "url": url, "domain": urlparse(url).netloc}
    if not robots_ok(url):
        row["result"] = "skipped (robots.txt)"
        return row
    json_hits, doc_headers = [], {}
    browser = pw.chromium.launch(headless=True, channel="chrome")
    ctx = browser.new_context(viewport={"width": 1366, "height": 900})
    page = ctx.new_page()

    def on_request(req):
        if req.is_navigation_request() and req.resource_type == "document" and not doc_headers:
            doc_headers.update(req.headers)

    def on_response(resp):
        try:
            req = resp.request
            if req.resource_type not in ("xhr", "fetch"):
                return
            ct = resp.headers.get("content-type", "")
            if "json" not in ct and "graphql" not in ct:
                return
            body = resp.body()
            json_hits.append({"url": resp.url, "status": resp.status, "bytes": len(body), "method": req.method,
                              "headers": {k: v for k, v in req.headers.items() if k.lower() not in DROP_HEADERS},
                              "has_cookie": "cookie" in {k.lower() for k in req.headers},
                              "has_auth": any(k.lower() in ("authorization", "x-api-key", "x-csrf-token") for k in req.headers)})
        except Exception:
            pass

    page.on("request", on_request)
    page.on("response", on_response)
    t0 = time.perf_counter()
    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
        row["browser_status"] = resp.status if resp else None
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except PWTimeout:
            row["networkidle"] = "timeout"
        page.wait_for_timeout(1500)
        row["t_browser_s"] = round(time.perf_counter() - t0, 2)
        rendered = page.evaluate("document.body ? document.body.innerText : ''")
        row["title"] = page.title()
        row["rendered_chars"] = len(re.sub(r"\s+", " ", rendered))
        row["blocked_browser"] = bool(BLOCK_RE.search(row["title"] or "")) or (row["browser_status"] or 0) in (403, 429, 503)
    except Exception as e:
        row["browser_error"] = str(e)[:120]
        row["t_browser_s"] = round(time.perf_counter() - t0, 2)
    finally:
        browser.close()

    headers = {k: v for k, v in doc_headers.items() if k.lower() not in DROP_HEADERS} or {"User-Agent": "Mozilla/5.0"}
    t0 = time.perf_counter()
    try:
        r = requests.get(url, headers=headers, timeout=25)
        row["t_http_s"] = round(time.perf_counter() - t0, 2)
        row["http_status"] = r.status_code
        row["html_bytes"] = len(r.content)
        raw_text = visible_text(r.text)
        row["raw_chars"] = len(raw_text)
        row["blocked_http"] = r.status_code in (403, 429, 503) or bool(BLOCK_RE.search(r.text[:5000]))
        row["inline"] = inline_data(r.text)
    except Exception as e:
        row["http_error"] = str(e)[:120]
        row["t_http_s"] = round(time.perf_counter() - t0, 2)

    row["json_xhr_count"] = len(json_hits)
    row["json_xhr_bytes"] = sum(h["bytes"] for h in json_hits)
    big = [h for h in json_hits if h["status"] == 200 and h["bytes"] >= 2000 and h["method"] == "GET"]
    if big:
        top = max(big, key=lambda h: h["bytes"])
        row["endpoint"] = {"url": top["url"][:200], "bytes": top["bytes"], "has_cookie": top["has_cookie"], "has_auth": top["has_auth"]}
        try:
            t0 = time.perf_counter()
            rr = requests.get(top["url"], headers=top["headers"], timeout=20)
            row["endpoint"]["replay_status"] = rr.status_code
            row["endpoint"]["replay_s"] = round(time.perf_counter() - t0, 2)
            try:
                rr.json(); row["endpoint"]["replay_json"] = True
            except Exception:
                row["endpoint"]["replay_json"] = False
        except Exception as e:
            row["endpoint"]["replay_error"] = str(e)[:100]
    return classify(row)


def classify(row):
    if row.get("blocked_browser") and row.get("blocked_http"):
        row["result"] = "blocked (both)"
        return row
    if "http_error" in row and "browser_error" in row:
        row["result"] = "error"
        return row
    raw, rendered = row.get("raw_chars", 0), row.get("rendered_chars", 0)
    row["text_ratio"] = round(rendered / raw, 2) if raw else None
    inl = row.get("inline", {})
    blob = inl.get("next_data_bytes", 0) + inl.get("json_script_bytes", 0) + (5000 if inl.get("state_var") else 0) + (3000 if inl.get("next_flight_chunks", 0) >= 3 else 0)
    ep = row.get("endpoint") or {}
    js_dependent = row.get("blocked_http") or raw < 300 or (row["text_ratio"] or 0) >= 1.25
    row["js_dependent"] = bool(js_dependent)
    if not js_dependent:
        row["result"] = "server-rendered HTML" + (" (+ inline JSON)" if blob >= 5000 else "")
    elif blob >= 5000 and not row.get("blocked_http"):
        row["result"] = "data in inline JSON"
    elif ep.get("replay_json"):
        row["result"] = "open JSON endpoint"
    elif ep and not ep.get("replay_json"):
        row["result"] = "endpoint needs session"
    elif row.get("blocked_browser"):
        row["result"] = "blocked (browser)"
    else:
        row["result"] = "browser needed"
    return row


def main():
    rows = []
    with sync_playwright() as pw:
        for i, (cat, url) in enumerate(SITES, 1):
            try:
                row = survey(cat, url, pw)
            except Exception as e:
                row = {"category": cat, "url": url, "result": "error", "error": str(e)[:120]}
            rows.append(row)
            print(f"{i:2d}/{len(SITES)} {cat:9s} {urlparse(url).netloc:32s} {row.get('result','?'):28s} http={row.get('http_status')} ratio={row.get('text_ratio')} xhr={row.get('json_xhr_count')} tb={row.get('t_browser_s')} th={row.get('t_http_s')}", flush=True)
            OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("done", len(rows))


if __name__ == "__main__":
    main()
