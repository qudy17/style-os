import json
import math
import time
import urllib.parse
import urllib.request
from functools import lru_cache


GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
FORECAST_TTL = 300


class WeatherError(Exception):
    pass


def request_open_meteo(url, params):
    try:
        request = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=8) as response:
            payload = json.loads(response.read(256_000))
        if not isinstance(payload, dict) or payload.get("error"):
            raise ValueError
        return payload
    except (OSError, ValueError, RecursionError):
        raise WeatherError("Open-Meteo не ответил. Проверьте интернет и попробуйте ещё раз.") from None


def clean_field(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ""


def location_fields(value):
    if not isinstance(value, dict):
        return None
    name = clean_field(value.get("name"), 100)
    latitude, longitude = value.get("latitude"), value.get("longitude")
    if (
        not name or type(latitude) not in {int, float} or type(longitude) not in {int, float}
        or not -90 <= latitude <= 90 or not -180 <= longitude <= 180
    ):
        return None
    return {
        "name": name, "region": clean_field(value.get("region"), 100), "country": clean_field(value.get("country"), 100),
        "latitude": round(latitude, 5), "longitude": round(longitude, 5),
    }


def search_cities(name):
    result = request_open_meteo(GEOCODING, {"name": name, "count": 8, "language": "ru", "format": "json"})
    cities = result.get("results", [])
    if not isinstance(cities, list):
        raise WeatherError("Open-Meteo не вернул список городов.")
    locations = []
    for city in cities:
        if isinstance(city, dict):
            location = location_fields({**city, "region": city.get("admin1")})
            if location:
                locations.append(location)
    return locations


def weather_kind(code, wind):
    if code in {71, 73, 75, 77, 85, 86}:
        return "snow", "Снег"
    if code in {95, 96, 99}:
        return "rain", "Гроза"
    if code in {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}:
        return "rain", "Дождь"
    if wind >= 25:
        return "wind", "Сильный ветер"
    return "clear", {0: "Ясно", 1: "Преимущественно ясно", 2: "Переменная облачность", 3: "Пасмурно", 45: "Туман", 48: "Туман"}.get(code, "Без осадков")


@lru_cache(maxsize=128)
def cached_forecast(latitude, longitude, period):
    result = request_open_meteo(FORECAST, {
        "latitude": latitude, "longitude": longitude, "current": "temperature_2m,weather_code,wind_speed_10m", "timezone": "auto",
    })
    try:
        current = result["current"]
        temperature, code, wind = current["temperature_2m"], current["weather_code"], current["wind_speed_10m"]
        if type(temperature) not in {int, float} or not -60 <= temperature <= 60 or type(code) is not int:
            raise ValueError
        if type(wind) not in {int, float} or not math.isfinite(wind):
            raise ValueError
    except (KeyError, TypeError, ValueError, OverflowError):
        raise WeatherError("Open-Meteo не вернул текущую погоду для этого города.") from None
    kind, label = weather_kind(code, wind)
    return {"temperature": round(temperature), "weather": kind, "label": label}


def current_forecast(location):
    return cached_forecast(location["latitude"], location["longitude"], int(time.time()) // FORECAST_TTL)
