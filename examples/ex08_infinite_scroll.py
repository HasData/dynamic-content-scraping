from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("https://quotes.toscrape.com/scroll")
    page.wait_for_selector(".quote")
    while True:
        count = len(page.query_selector_all(".quote"))
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        try:
            # Stop when a scroll adds nothing within 3 s: the feed is exhausted.
            page.wait_for_function(f"document.querySelectorAll('.quote').length > {count}", timeout=3000)
        except Exception:
            break
    print(len(page.query_selector_all(".quote")), "quotes after scrolling")
    browser.close()
