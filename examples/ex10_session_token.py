import re

import requests

# The login form carries a CSRF token. The endpoint call then reuses the session.
session = requests.Session()
session.headers["User-Agent"] = "Mozilla/5.0"

login_page = session.get("https://quotes.toscrape.com/login", timeout=20).text
token = re.search(r'name="csrf_token" value="([^"]+)"', login_page).group(1)
session.post("https://quotes.toscrape.com/login", timeout=20,
             data={"csrf_token": token, "username": "reader", "password": "reader"})
print("cookies after login:", list(session.cookies.get_dict()))

# Headers the browser sends with the XHR and a plain requests call does not.
headers = {"Referer": "https://quotes.toscrape.com/scroll", "X-Requested-With": "XMLHttpRequest",
           "Accept": "application/json, text/plain, */*"}
data = session.get("https://quotes.toscrape.com/api/quotes", params={"page": 1}, headers=headers, timeout=20).json()
print(len(data["quotes"]), "quotes through the logged-in session")
