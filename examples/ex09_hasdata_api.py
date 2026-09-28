import os

import requests
from bs4 import BeautifulSoup

response = requests.post(
    "https://api.hasdata.com/scrape/web",
    headers={"x-api-key": os.environ["HASDATA_API_KEY"], "Content-Type": "application/json"},
    json={
        "url": "https://quotes.toscrape.com/js-delayed/?delay=2000",
        "jsRendering": True,          # render in a real browser on HasData's side
        "waitFor": ".quote",          # hold the response until this selector exists
        "outputFormat": ["html"],     # send back the rendered HTML, not a JSON envelope
    },
    timeout=90,
)
response.raise_for_status()
soup = BeautifulSoup(response.text, "lxml")
quotes = soup.select(".quote")
print(len(quotes), "quotes in the rendered HTML")
print(quotes[0].select_one(".author").text, "-", quotes[0].select_one(".text").text[:60])
