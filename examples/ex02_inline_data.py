import json
import re

import requests

html = requests.get("https://quotes.toscrape.com/js/", timeout=20).text

# The page renders its quotes from a JavaScript array embedded in the HTML.
match = re.search(r"var data = (\[.*?\]);\s*$", html, re.S | re.M)
quotes = json.loads(match.group(1))

print(len(quotes), "quotes in the inline array")
for q in quotes[:3]:
    print(f"- {q['author']['name']}: {q['text'][:60]}... tags={q['tags']}")
