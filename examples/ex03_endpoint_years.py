import csv

import requests

# The Oscars page loads each year's table with
# GET /pages/ajax-javascript/?ajax=true&year=YYYY (seen in the Network tab).
BASE = "https://www.scrapethissite.com/pages/ajax-javascript/"
session = requests.Session()
session.headers["User-Agent"] = "Mozilla/5.0"

rows = []
for year in range(2010, 2016):
    films = session.get(BASE, params={"ajax": "true", "year": year}, timeout=20).json()
    for film in films:
        rows.append({"year": year, "title": film["title"], "nominations": film["nominations"],
                     "awards": film["awards"], "best_picture": film.get("best_picture", False)})
    print(year, len(films), "films, best picture:", next(f["title"] for f in films if f.get("best_picture")))

with open("oscars.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print(len(rows), "rows written")
