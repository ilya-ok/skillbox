import json
from urllib.request import urlopen

API_URL = "https://www.cbr-xml-daily.ru/daily_json.js"


def fetch_rates() -> dict:
    with urlopen(API_URL, timeout=10) as response:
        return json.load(response)["Valute"]
