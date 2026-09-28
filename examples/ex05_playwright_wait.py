from playwright.sync_api import sync_playwright

# This page renders its quotes with JavaScript two seconds after load.
URL = "https://quotes.toscrape.com/js-delayed/?delay=2000"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto(URL)
    # Block until the first quote exists in the DOM, then read all of them.
    page.wait_for_selector(".quote", timeout=15000)
    quotes = page.query_selector_all(".quote")
    for quote in quotes[:3]:
        text = quote.query_selector(".text").inner_text()
        author = quote.query_selector(".author").inner_text()
        print(f"{author}: {text[:60]}")
    print(len(quotes), "quotes rendered")
    browser.close()
