from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("https://quotes.toscrape.com/js/")
    page.wait_for_selector(".quote")
    # Run JavaScript inside the page and get a Python list back.
    quotes = page.evaluate("""
        () => Array.from(document.querySelectorAll('.quote')).map(q => ({
            text: q.querySelector('.text').textContent,
            author: q.querySelector('.author').textContent,
            tags: Array.from(q.querySelectorAll('.tag')).map(t => t.textContent),
        }))
    """)
    # The page keeps its source array in a global variable, so read it directly.
    raw = page.evaluate("() => window.data ? data.length : null")
    print(len(quotes), "quotes from the DOM,", raw, "objects in the page's data array")
    print(quotes[0])
    browser.close()
