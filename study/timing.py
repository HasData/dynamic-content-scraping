"""Timing: the same 100 quotes (10 pages) through four paths on quotes.toscrape.com.

A. JSON endpoint the infinite-scroll page calls, sequential: GET /api/quotes?page=N
B. The same endpoint with 10 concurrent requests (ThreadPoolExecutor)
C. Headless Chrome on /scroll, scrolling until 10 pages (100 quotes) are in the DOM
D. Headless Chrome opening /js/page/N/ one page after another (JS-rendered pagination)
E. Server-rendered HTML /page/N/ parsed with BeautifulSoup (reference, not charted)
Three runs each, per-page cumulative seconds, medians written to results/timing.json.
"""
import json, statistics, time, pathlib
from concurrent.futures import ThreadPoolExecutor
import requests, psutil
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

OUT = pathlib.Path(__file__).parent / "results" / "timing.json"
PAGES = 10
RUNS = 3
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0"


def path_api():
    times, total = [], 0
    for n in range(1, PAGES + 1):
        t0 = time.perf_counter()
        r = S.get(f"https://quotes.toscrape.com/api/quotes?page={n}", timeout=20)
        assert len(r.json()["quotes"]) == 10
        total += time.perf_counter() - t0
        times.append(round(total, 3))
    return times


def path_api_concurrent():
    t0 = time.perf_counter()
    done = []

    def fetch(n):
        r = requests.get(f"https://quotes.toscrape.com/api/quotes?page={n}", headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        assert len(r.json()["quotes"]) == 10
        done.append(time.perf_counter() - t0)

    with ThreadPoolExecutor(max_workers=10) as ex:
        list(ex.map(fetch, range(1, PAGES + 1)))
    return [round(t, 3) for t in sorted(done)]


def path_html():
    times, total = [], 0
    for n in range(1, PAGES + 1):
        t0 = time.perf_counter()
        r = S.get(f"https://quotes.toscrape.com/page/{n}/", timeout=20)
        assert len(BeautifulSoup(r.text, "lxml").select(".quote")) == 10
        total += time.perf_counter() - t0
        times.append(round(total, 3))
    return times


def browser_rss():
    return round(sum(p.memory_info().rss for p in psutil.Process().children(recursive=True)) / 1e6, 1)


def path_browser_scroll(pw):
    times = []
    t0 = time.perf_counter()
    browser = pw.chromium.launch(headless=True, channel="chrome")
    page = browser.new_page()
    page.goto("https://quotes.toscrape.com/scroll", wait_until="domcontentloaded")
    page.wait_for_selector(".quote")
    loaded = 1
    times.append(round(time.perf_counter() - t0, 3))
    while loaded < PAGES:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_function(f"document.querySelectorAll('.quote').length >= {(loaded + 1) * 10}", timeout=20000)
        loaded += 1
        times.append(round(time.perf_counter() - t0, 3))
    rss = browser_rss()
    browser.close()
    return times, rss


def path_browser_pages(pw):
    times = []
    t0 = time.perf_counter()
    browser = pw.chromium.launch(headless=True, channel="chrome")
    page = browser.new_page()
    for n in range(1, PAGES + 1):
        page.goto(f"https://quotes.toscrape.com/js/page/{n}/", wait_until="domcontentloaded")
        page.wait_for_selector(".quote")
        assert len(page.query_selector_all(".quote")) == 10
        times.append(round(time.perf_counter() - t0, 3))
    rss = browser_rss()
    browser.close()
    return times, rss


def median_series(series):
    return [round(statistics.median(vals), 3) for vals in zip(*series)]


def main():
    api, conc, html, scroll, pages, rss_s, rss_p = [], [], [], [], [], [], []
    with sync_playwright() as pw:
        for run in range(RUNS):
            api.append(path_api()); conc.append(path_api_concurrent()); html.append(path_html())
            t, m = path_browser_scroll(pw); scroll.append(t); rss_s.append(m)
            t, m = path_browser_pages(pw); pages.append(t); rss_p.append(m)
            print(f"run {run + 1}: api {api[-1][-1]}s  concurrent {conc[-1][-1]}s  html {html[-1][-1]}s  "
                  f"scroll {scroll[-1][-1]}s ({rss_s[-1]} MB)  pages {pages[-1][-1]}s ({rss_p[-1]} MB)", flush=True)
    res = {"pages": PAGES, "runs": RUNS,
           "api_cum_s": median_series(api), "api_concurrent_cum_s": median_series(conc), "html_cum_s": median_series(html),
           "browser_scroll_cum_s": median_series(scroll), "browser_pages_cum_s": median_series(pages),
           "browser_scroll_rss_mb": statistics.median(rss_s), "browser_pages_rss_mb": statistics.median(rss_p),
           "http_rss_mb": round(psutil.Process().memory_info().rss / 1e6, 1),
           "raw": {"api": api, "concurrent": conc, "html": html, "scroll": scroll, "pages": pages}}
    OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "raw"}, indent=1))


if __name__ == "__main__":
    main()
