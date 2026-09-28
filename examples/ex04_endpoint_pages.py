import requests

# The infinite-scroll page fetches /api/quotes?page=N as you scroll.
# The JSON carries its own pagination flag, so the loop ends when the API says so.
API = "https://quotes.toscrape.com/api/quotes"
session = requests.Session()

page, quotes = 1, []
while True:
    data = session.get(API, params={"page": page}, timeout=20).json()
    quotes.extend(data["quotes"])
    if not data["has_next"]:
        break
    page += 1

print(f"{len(quotes)} quotes from {page} requests")
print(quotes[0]["author"]["name"], "-", quotes[0]["text"][:50])
