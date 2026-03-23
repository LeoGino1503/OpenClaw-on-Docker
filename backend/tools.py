import requests


def weather_tool(location: str) -> str:
    place = location.strip() or "your area"
    return f"Weather in {place}: 30C (demo data)"


def crypto_tool() -> dict:
    url = "https://api.coingecko.com/api/v3/simple/price"
    params = {"ids": "bitcoin", "vs_currencies": "usd"}
    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    return response.json()
