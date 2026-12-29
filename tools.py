import json
import os
from datetime import date, timedelta
from typing import Type

import requests
from pydantic import BaseModel, Field
from crewai.tools import BaseTool
from tavily import TavilyClient


# ------------------------------ Destination search ------------------------------

class DestinationSearchInput(BaseModel):
    query: str = Field(..., description="Destination and travel research query.")
    destination: str = Field("", description="City, region, or country, if known.")
    search_depth: str = Field("basic", description="Use basic for ordinary travel research.")


class DestinationSearchTool(BaseTool):
    name: str = "DestinationSearchTool"
    description: str = (
        "Search the web for tourist attractions, historical places, restaurants, "
        "popular destinations, local travel tips, and relevant travel information. "
        "Returns summaries and source URLs. Use only when current or sourced research is needed."
    )
    args_schema: Type[BaseModel] = DestinationSearchInput
    api_key: str | None = None

    def _run(self, query: str, destination: str = "", search_depth: str = "basic") -> str:
        key = self.api_key or os.getenv("TAVILY_API_KEY")
        if not key:
            return "Destination search unavailable: add a Tavily API key in the sidebar."
        try:
            client = TavilyClient(api_key=key)
            full_query = f"{query} in {destination}" if destination else query
            response = client.search(
                query=full_query,
                search_depth=search_depth if search_depth in ("basic", "advanced") else "basic",
                max_results=6,
                include_answer=True,
                include_raw_content=False,
            )
            items = []
            for item in response.get("results", []):
                items.append({
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": (item.get("content") or "")[:1000],
                    "score": item.get("score"),
                })
            return json.dumps({
                "query": full_query,
                "answer": response.get("answer", ""),
                "results": items,
                "notice": "Search summaries are sourced web information; verify details with the venue/provider.",
            }, ensure_ascii=False)
        except Exception as exc:
            return f"Destination search error ({type(exc).__name__}): {exc}"


# ------------------------------ Weather ------------------------------

class WeatherCheckerInput(BaseModel):
    location: str = Field(..., description="City or destination name.")
    forecast_days: int = Field(3, ge=1, le=7, description="Number of forecast days, 1 to 7.")


def geocode_location(location: str) -> dict | None:
    """Resolve a place with Open-Meteo's public geocoding endpoint."""
    try:
        response = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": location, "count": 1, "language": "en", "format": "json"},
            timeout=15,
        )
        response.raise_for_status()
        results = response.json().get("results") or []
        if not results:
            return None
        item = results[0]
        label = ", ".join(x for x in [item.get("name"), item.get("admin1"), item.get("country")] if x)
        return {
            "name": label,
            "latitude": item["latitude"],
            "longitude": item["longitude"],
            "timezone": item.get("timezone", "auto"),
        }
    except (requests.RequestException, ValueError, KeyError):
        return None


def _weather_description(code: int) -> str:
    codes = {
        0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
        45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Moderate drizzle",
        55: "Dense drizzle", 61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
        71: "Slight snow", 73: "Moderate snow", 75: "Heavy snow", 80: "Rain showers",
        81: "Moderate rain showers", 82: "Violent rain showers", 95: "Thunderstorm",
        96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail",
    }
    return codes.get(int(code), "Conditions not classified")


class WeatherCheckerTool(BaseTool):
    name: str = "WeatherCheckerTool"
    description: str = (
        "Retrieve current weather and a short daily forecast for a city using Open-Meteo. "
        "Returns temperatures, conditions, precipitation probability, wind, and travel advice."
    )
    args_schema: Type[BaseModel] = WeatherCheckerInput

    def _run(self, location: str, forecast_days: int = 3) -> str:
        place = geocode_location(location)
        if not place:
            return f"Could not resolve location '{location}'. Try a more specific city and country."
        try:
            response = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": place["latitude"],
                    "longitude": place["longitude"],
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                               "is_day,precipitation,weather_code,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                             "precipitation_probability_max,wind_speed_10m_max",
                    "forecast_days": max(1, min(int(forecast_days), 7)),
                    "timezone": place["timezone"],
                },
                timeout=20,
            )
            response.raise_for_status()
            data = response.json()
            current = data.get("current", {})
            daily = data.get("daily", {})
            forecast = []
            for i, day in enumerate(daily.get("time", [])):
                forecast.append({
                    "date": day,
                    "condition": _weather_description(daily["weather_code"][i]),
                    "max_c": daily["temperature_2m_max"][i],
                    "min_c": daily["temperature_2m_min"][i],
                    "precipitation_probability_percent": daily["precipitation_probability_max"][i],
                    "max_wind_kmh": daily["wind_speed_10m_max"][i],
                })
            advice = []
            code = int(current.get("weather_code", -1))
            if code in [51, 53, 55, 61, 63, 65, 80, 81, 82, 95, 96, 99]:
                advice.append("Carry rain protection and check local advisories before outdoor activities.")
            if current.get("temperature_2m", 0) >= 32:
                advice.append("Plan strenuous outdoor activities for cooler morning or evening hours.")
            if current.get("wind_speed_10m", 0) >= 30:
                advice.append("Consider wind conditions for exposed viewpoints and outdoor activities.")
            if not advice:
                advice.append("Conditions appear generally suitable for routine outdoor sightseeing; recheck close to departure.")
            return json.dumps({
                "location": place["name"],
                "timezone": data.get("timezone"),
                "current": {
                    "time": current.get("time"),
                    "temperature_c": current.get("temperature_2m"),
                    "feels_like_c": current.get("apparent_temperature"),
                    "humidity_percent": current.get("relative_humidity_2m"),
                    "condition": _weather_description(code),
                    "wind_kmh": current.get("wind_speed_10m"),
                    "precipitation_mm": current.get("precipitation"),
                },
                "forecast": forecast,
                "travel_advice": advice,
                "source": "Open-Meteo",
                "note": "Forecasts can change; recheck before travel.",
            }, ensure_ascii=False)
        except (requests.RequestException, ValueError, KeyError) as exc:
            return f"Weather service error ({type(exc).__name__}): {exc}"


# ------------------------------ Itinerary generator ------------------------------

class ItineraryGeneratorInput(BaseModel):
    destination: str = Field(..., description="Destination city or region.")
    days: int = Field(..., ge=1, le=14, description="Number of travel days.")
    budget: float = Field(0, ge=0, description="Total trip budget. Use 0 if not supplied.")
    currency: str = Field("PKR", description="Budget currency, such as PKR, USD, EUR.")
    interests: str = Field("general sightseeing", description="Interests and preferences.")
    travel_style: str = Field("Balanced", description="Budget, Balanced, Comfort, Adventure, Family.")
    available_hours_per_day: int = Field(8, ge=3, le=14)
    start_date: str = Field("", description="Optional start date in YYYY-MM-DD.")
    existing_itinerary: str = Field("", description="Existing schedule to modify, if any.")
    change_request: str = Field("", description="Requested changes to the existing schedule.")


CITY_STOPS = {
    "islamabad": [
        ("Faisal Mosque", "Culture / architecture", "09:00–10:30"),
        ("Pakistan Monument & Museum", "History", "11:00–12:30"),
        ("Lok Virsa Museum", "Culture / heritage", "13:00–14:30"),
        ("Daman-e-Koh", "Nature / viewpoint", "15:30–17:00"),
        ("Rawal Lake", "Nature / leisure", "17:00–18:30"),
        ("Shah Allah Ditta Caves", "History / nature", "09:00–11:00"),
        ("Trail 3 / Margalla Hills", "Nature / hiking", "07:00–10:00"),
        ("Saidpur Village", "Heritage / food", "16:00–18:00"),
        ("Rose & Jasmine Garden", "Nature / garden", "10:00–11:30"),
    ],
    "lahore": [
        ("Lahore Fort", "History", "09:00–11:00"),
        ("Badshahi Mosque", "History / architecture", "11:00–12:00"),
        ("Wazir Khan Mosque", "History / architecture", "12:30–13:30"),
        ("Shalimar Gardens", "Heritage / garden", "15:00–16:30"),
        ("Lahore Museum", "History / culture", "10:00–12:00"),
        ("Minar-e-Pakistan", "History / landmark", "16:30–17:30"),
        ("Walled City food streets", "Food / culture", "18:00–20:00"),
        ("Jilani Park", "Nature / leisure", "16:00–17:30"),
    ],
    "karachi": [
        ("Quaid-e-Azam Mausoleum", "History", "09:00–10:30"),
        ("Mohatta Palace", "History / art", "11:00–12:30"),
        ("Pakistan Maritime Museum", "Museum / history", "13:00–14:30"),
        ("Frere Hall", "Heritage / architecture", "15:00–16:00"),
        ("Clifton Beach", "Coast / leisure", "17:00–18:30"),
        ("Empress Market", "Heritage / shopping", "10:00–11:30"),
        ("Manora Island", "Coast / nature", "09:00–14:00"),
        ("Do Darya", "Food / waterfront", "18:00–20:00"),
    ],
    "murree": [
        ("Mall Road", "Town / shopping", "10:00–11:30"),
        ("Kashmir Point", "Nature / viewpoint", "11:30–13:00"),
        ("Pindi Point", "Nature / viewpoint", "15:00–16:30"),
        ("Patriata (New Murree)", "Nature / cable car area", "09:00–13:00"),
        ("Bhurban", "Nature / leisure", "14:00–17:00"),
        ("Ayubia National Park", "Nature / hiking", "08:00–12:00"),
    ],
    "hunza": [
        ("Baltit Fort", "History", "09:00–10:30"),
        ("Altit Fort", "History", "11:00–12:30"),
        ("Karimabad Bazaar", "Culture / shopping", "15:00–16:30"),
        ("Attabad Lake", "Nature / lake", "09:00–12:00"),
        ("Passu Cones viewpoint", "Nature / landscape", "13:00–14:00"),
        ("Eagle's Nest", "Nature / viewpoint", "16:00–18:00"),
    ],
    "skardu": [
        ("Shangrila Resort area", "Nature / lake", "09:00–11:00"),
        ("Upper Kachura Lake", "Nature / lake", "11:30–13:00"),
        ("Skardu Fort", "History / viewpoint", "15:00–16:30"),
        ("Katpana Cold Desert", "Nature / landscape", "16:30–18:00"),
        ("Manthokha Waterfall", "Nature / waterfall", "09:00–13:00"),
        ("Sarfaranga Cold Desert", "Nature / landscape", "14:00–16:00"),
    ],
}


class ItineraryGeneratorTool(BaseTool):
    name: str = "ItineraryGeneratorTool"
    description: str = (
        "Generate or modify a practical multi-day travel itinerary using Python. "
        "Organizes attractions into daily schedules, considers interests, available hours, "
        "travel style, and total budget. Costs are planning estimates, never verified prices."
    )
    args_schema: Type[BaseModel] = ItineraryGeneratorInput

    def _run(
        self, destination: str, days: int, budget: float = 0, currency: str = "PKR",
        interests: str = "general sightseeing", travel_style: str = "Balanced",
        available_hours_per_day: int = 8, start_date: str = "",
        existing_itinerary: str = "", change_request: str = "",
    ) -> str:
        city_key = destination.strip().lower()
        stops = next((v for k, v in CITY_STOPS.items() if k in city_key), None)
        if not stops:
            # Safe generic structure; the agent can complement it with destination research.
            stops = [
                (f"Historic centre of {destination}", "History / culture", "09:00–11:00"),
                (f"Main museum or landmark in {destination}", "Culture", "11:30–13:00"),
                (f"Local market in {destination}", "Food / shopping", "15:00–16:30"),
                (f"Popular park or viewpoint in {destination}", "Nature", "17:00–18:30"),
                (f"Nearby nature attraction around {destination}", "Nature", "09:00–12:00"),
                (f"Local heritage district in {destination}", "History", "14:00–16:00"),
            ]

        interest_words = [word.strip().lower() for word in interests.replace("/", ",").split(",") if word.strip()]
        def score(stop):
            category = stop[1].lower()
            return sum(2 for word in interest_words if word and (word in category or category in word))
        stops = sorted(stops, key=score, reverse=True)

        # Use sequential blocks, keeping the daily load practical.
        per_day = max(2, min(4, available_hours_per_day // 2))
        total = min(len(stops), days * per_day)
        chosen = stops[:total]
        schedule = []
        cursor = 0
        for day_no in range(1, days + 1):
            day_stops = chosen[cursor:cursor + per_day]
            cursor += per_day
            if not day_stops:
                break
            date_label = ""
            if start_date:
                try:
                    date_label = (date.fromisoformat(start_date) + timedelta(days=day_no - 1)).isoformat()
                except ValueError:
                    date_label = ""
            schedule.append({
                "day": day_no,
                "date": date_label or None,
                "stops": [
                    {"time": stop[2], "place": stop[0], "theme": stop[1],
                     "planning_note": "Confirm route, opening hours, and ticket requirements before departure."}
                    for stop in day_stops
                ],
            })

        # Indicative local on-ground spend only; excludes intercity transport and accommodation.
        daily_ranges = {
            "PKR": {"Budget": (1800, 3500), "Balanced": (3000, 6000), "Comfort": (6500, 12000),
                    "Adventure": (3500, 7500), "Family": (5000, 10000)},
            "USD": {"Budget": (8, 15), "Balanced": (14, 28), "Comfort": (30, 55),
                    "Adventure": (16, 35), "Family": (23, 46)},
            "EUR": {"Budget": (7, 14), "Balanced": (13, 26), "Comfort": (28, 52),
                    "Adventure": (15, 33), "Family": (21, 43)},
            "GBP": {"Budget": (6, 12), "Balanced": (11, 22), "Comfort": (24, 45),
                    "Adventure": (13, 28), "Family": (18, 38)},
            "AED": {"Budget": (30, 55), "Balanced": (50, 100), "Comfort": (110, 200),
                    "Adventure": (60, 125), "Family": (85, 170)},
        }
        style = travel_style if travel_style in daily_ranges.get(currency, {}) else "Balanced"
        low, high = daily_ranges.get(currency, daily_ranges["PKR"])[style]
        estimate = {"daily_ground_cost_low": low, "daily_ground_cost_high": high,
                    "trip_ground_cost_low": low * days, "trip_ground_cost_high": high * days,
                    "currency": currency,
                    "excludes": ["accommodation", "intercity transport", "shopping", "airfare"]}
        budget_note = (
            f"User budget supplied: {budget} {currency}. Compare against the estimate and "
            "adjust pace/paid activities; budget adequacy is not guaranteed."
            if budget > 0 else "No total budget supplied; estimates are indicative."
        )
        output = {
            "destination": destination,
            "duration_days": days,
            "interests": interests,
            "travel_style": travel_style,
            "available_hours_per_day": available_hours_per_day,
            "daily_schedule": schedule,
            "estimated_costs": estimate,
            "budget_note": budget_note,
            "modification_context": {
                "existing_itinerary_provided": bool(existing_itinerary),
                "requested_change": change_request or None,
                "instruction": "If modifying, explain what changed and retain unaffected preferences."
            },
            "assumptions": [
                "Attractions are grouped into a practical draft order, not a turn-by-turn route.",
                "Travel time between stops may vary with traffic and location.",
                "Opening hours, closures, ticket prices, and availability are not verified.",
                "Cost ranges are illustrative planning estimates, not quotes."
            ],
        }
        return json.dumps(output, ensure_ascii=False)
