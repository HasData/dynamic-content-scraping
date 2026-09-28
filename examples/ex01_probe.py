import json
import re
import sys

import requests
from bs4 import BeautifulSoup

STATE_VARS = re.compile(
    r"window\.(__INITIAL_STATE__|__NUXT__|__APOLLO_STATE__|__PRELOADED_STATE__|__remixContext)\s*="
)


def probe(url):
    html = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20).text
    soup = BeautifulSoup(html, "lxml")
    next_data = soup.find("script", id="__NEXT_DATA__")
    ld_json = soup.find_all("script", type="application/ld+json")
    json_scripts = soup.find_all("script", type="application/json")
    state = STATE_VARS.search(html)
    return {
        "html_kb": len(html) // 1024,
        "__NEXT_DATA__ kb": len(next_data.string) // 1024 if next_data else 0,
        "next_flight_chunks": html.count("self.__next_f.push"),
        "ld+json blocks": len(ld_json),
        "application/json scripts": len(json_scripts),
        "state variable": state.group(1) if state else None,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: python ex01_probe.py <url> [url ...]")
    for url in sys.argv[1:]:
        print(url)
        print(json.dumps(probe(url), indent=2))
