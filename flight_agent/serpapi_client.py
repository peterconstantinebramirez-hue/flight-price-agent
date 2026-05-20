from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, List

import requests

TRAVEL_CLASS_MAP = {
    "Economy": "1",
    "Premium Economy": "2",
    "Business": "3",
    "First": "4",
}


def _money(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(str(value).replace("$", "").replace(",", ""))
    except ValueError:
        return None


def _flight_summary(flights: List[Dict[str, Any]]) -> str:
    parts = []
    for f in flights or []:
        dep = (f.get("departure_airport") or {}).get("id", "")
        arr = (f.get("arrival_airport") or {}).get("id", "")
        airline = f.get("airline", "")
        flight_number = f.get("flight_number", "")
        parts.append(f"{airline} {flight_number} {dep}->{arr}".strip())
    return " | ".join(parts)


def _time_summary(flights: List[Dict[str, Any]]) -> str:
    if not flights:
        return ""
    first = flights[0]
    last = flights[-1]
    dep_time = (first.get("departure_airport") or {}).get("time", "")
    arr_time = (last.get("arrival_airport") or {}).get("time", "")
    return f"{dep_time} -> {arr_time}"


def search_roundtrip(settings: Dict[str, Any]) -> List[Dict[str, Any]]:
    api_key = os.getenv("SERPAPI_KEY")
    if not api_key:
        raise RuntimeError("Missing SERPAPI_KEY in .env")

    params = {
        "engine": "google_flights",
        "api_key": api_key,
        "type": "1",
        "departure_id": settings["origin"].upper().strip(),
        "arrival_id": settings["destination"].upper().strip(),
        "outbound_date": settings["departure_date"],
        "return_date": settings["return_date"],
        "currency": settings.get("currency", "USD"),
        "hl": "en",
        "gl": "us",
        "adults": int(settings.get("adults", 2)),
        "travel_class": TRAVEL_CLASS_MAP.get(settings.get("travel_class", "Economy"), "1"),
    }

    children = int(settings.get("children", 0))
    if children > 0:
        params["children"] = children

    infants = int(settings.get("infants_in_seat", 0))
    if infants > 0:
        params["infants_in_seat"] = infants

    max_stops = settings.get("max_stops", "")
    if max_stops != "":
        params["stops"] = max_stops

    if settings.get("deep_search"):
        params["deep_search"] = "true"

    response = requests.get("https://serpapi.com/search", params=params, timeout=90)
    response.raise_for_status()
    payload = response.json()

    if payload.get("error"):
        sent_params = payload.get("search_parameters", {})
        hints = []
        if sent_params.get("travel_class", 1) != 1:
            hints.append("travel class is not Economy — try switching to Economy")
        if "stops" in sent_params:
            hints.append(f"stops filter is set to {sent_params['stops']} — try 'Any stops'")
        hint_str = " | ".join(hints) if hints else "try relaxing the filters"
        raise RuntimeError(f"{payload['error']} — {hint_str}")

    google_url = (payload.get("search_metadata") or {}).get("google_flights_url", "")
    raw_results: List[tuple] = []
    for section in ("best_flights", "other_flights"):
        category = "Best" if section == "best_flights" else "Other"
        for item in payload.get(section, []) or []:
            raw_results.append((item, category))

    results: List[Dict[str, Any]] = []
    now = datetime.now().isoformat(timespec="seconds")
    for item, category in raw_results:
        price = _money(item.get("price"))
        flights = item.get("flights", [])
        results.append({
            "searched_at": now,
            "category": category,
            "origin": settings["origin"].upper().strip(),
            "destination": settings["destination"].upper().strip(),
            "departure_date": settings["departure_date"],
            "return_date": settings["return_date"],
            "travel_class": settings.get("travel_class", "Economy"),
            "adults": int(settings.get("adults", 2)),
            "children": int(settings.get("children", 1)),
            "price": price,
            "currency": settings.get("currency", "USD"),
            "duration_minutes": item.get("total_duration"),
            "airline_route": _flight_summary(flights),
            "time_summary": _time_summary(flights),
            "stops": len(flights) - 1 if flights else None,
            "booking_token": item.get("booking_token", ""),
            "source_url": google_url,
            "wheelchair_note": settings.get("wheelchair_note", ""),
        })

    results.sort(key=lambda x: (x["price"] is None, x["price"] or 10**9))
    return results
