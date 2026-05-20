from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from flight_agent.runner import run_once
from flight_agent.storage import is_running, load_results_df, load_settings, save_settings, set_running

load_dotenv(dotenv_path=".env.example")
st.set_page_config(page_title="Flight Price Agent", page_icon="✈️", layout="wide")
st.title("✈️ Flight Price Agent — SerpApi Google Flights")
st.caption("Tracks IAD ↔ Philippines fares, exports to Google Sheets, and sends Gmail alerts.")

settings = load_settings()

STOPS_OPTIONS = {
    "Any stops": "",
    "Nonstop only": "0",
    "1 stop max": "1",
    "2 stops max": "2",
}


def _format_flight_df(df: pd.DataFrame) -> pd.DataFrame:
    display = df.copy()
    display["price"] = display["price"].apply(lambda x: f"${x:,.0f}" if pd.notna(x) else "N/A")
    display["duration"] = display["duration_minutes"].apply(
        lambda x: f"{int(x)//60}h {int(x)%60}m" if pd.notna(x) else "N/A"
    )
    display["stops"] = display["stops"].apply(
        lambda x: "Nonstop" if x == 0 else f"{int(x)} stop{'s' if x > 1 else ''}" if pd.notna(x) else "N/A"
    )
    cols = {}
    if "category" in display.columns:
        cols["category"] = "Type"
    cols.update({"airline_route": "Route", "time_summary": "Times", "stops": "Stops",
                 "duration": "Duration", "price": "Total Price"})
    return display[list(cols.keys())].rename(columns=cols)


def _buy_recommendation(departure: date, history_df: pd.DataFrame, route: str) -> tuple[str, str]:
    days_out = (departure - date.today()).days

    if days_out > 180:
        urgency = "🟢 Early — Monitor weekly"
        advice = (
            f"**{days_out} days until departure.** You're well ahead of the curve. "
            "International fares typically stabilise 3–6 months out. No rush — check weekly."
        )
    elif days_out > 90:
        urgency = "🟡 Prime booking window"
        advice = (
            f"**{days_out} days until departure.** This is the sweet spot for long-haul international tickets. "
            "If today's price is at or below the average below, it's a good time to buy."
        )
    elif days_out > 60:
        urgency = "🟠 Buy soon"
        advice = (
            f"**{days_out} days until departure.** Prices are starting to firm up. "
            "Book within the next 2–3 weeks to secure a reasonable fare."
        )
    elif days_out > 21:
        urgency = "🔴 Buy now"
        advice = (
            f"**{days_out} days until departure.** Fares are rising toward last-minute levels. "
            "Book as soon as possible."
        )
    else:
        urgency = "🚨 Last minute — book immediately"
        advice = (
            f"**{days_out} days until departure.** Prices are at or near their peak. "
            "Book right now if you haven't already."
        )

    if not history_df.empty and "price" in history_df.columns and "searched_at" in history_df.columns:
        hist = (
            history_df[
                history_df.get("origin", pd.Series(dtype=str)).str.upper() == route.split("→")[0].strip()
                if "origin" in history_df.columns else pd.Series([True] * len(history_df))
            ]
            .sort_values("searched_at")["price"]
            .dropna()
        )
        if len(hist) >= 2:
            delta = hist.iloc[-1] - hist.iloc[0]
            pct = (delta / hist.iloc[0]) * 100
            if delta < -10:
                advice += f"\n\n**Price trend: Falling** ({pct:+.1f}% since first tracked). Prices are dropping — you may benefit from waiting a little longer."
            elif delta > 10:
                advice += f"\n\n**Price trend: Rising** ({pct:+.1f}% since first tracked). Prices are climbing — buy sooner rather than later."
            else:
                advice += f"\n\n**Price trend: Stable** ({pct:+.1f}% since first tracked). Prices are holding steady."

    return urgency, advice


with st.sidebar:
    st.header("Search Settings")
    origin = st.text_input("Origin airport", settings.get("origin", "IAD"))
    destination = st.text_input("Destination airport", settings.get("destination", "MNL"))
    departure_date = st.date_input(
        "Departure date",
        value=date.fromisoformat(settings.get("departure_date", "2026-12-19")),
        min_value=date.today(),
        max_value=date(2028, 12, 31),
    )
    return_date = st.date_input(
        "Return date",
        value=date.fromisoformat(settings.get("return_date", "2027-01-03")),
        min_value=date.today(),
        max_value=date(2028, 12, 31),
    )
    travel_class = st.selectbox(
        "Cabin",
        ["Economy", "Premium Economy", "Business", "First"],
        index=["Economy", "Premium Economy", "Business", "First"].index(settings.get("travel_class", "Economy")),
    )
    stops_labels = list(STOPS_OPTIONS.keys())
    saved_stops = settings.get("max_stops", "")
    stops_default = next((k for k, v in STOPS_OPTIONS.items() if v == saved_stops), "Any stops")
    stops_label = st.selectbox("Max layovers / stops", stops_labels, index=stops_labels.index(stops_default))
    max_stops = STOPS_OPTIONS[stops_label]

    adults = st.number_input("Adults", min_value=1, max_value=9, value=int(settings.get("adults", 2)))
    children = st.number_input("Children / toddlers in seat", min_value=0, max_value=9, value=int(settings.get("children", 1)))
    threshold = st.number_input("Email price-alert threshold ($)", min_value=0, value=int(settings.get("price_alert_threshold", 5000)))
    run_time = st.text_input("Daily run time, 24-hour HH:MM", settings.get("daily_run_time", "07:00"))
    max_results = st.slider("Max results to save", 1, 25, int(settings.get("max_results", 10)))
    deep_search = st.checkbox("Deep search (slower, closer to Google Flights UI)", bool(settings.get("deep_search", False)))
    sheet_name = st.text_input("Google Sheet name", settings.get("google_sheet_name", "Flight Price Tracker"))

    new_settings = {
        **settings,
        "origin": origin.upper().strip(),
        "destination": destination.upper().strip(),
        "departure_date": departure_date.isoformat(),
        "return_date": return_date.isoformat(),
        "travel_class": travel_class,
        "max_stops": max_stops,
        "adults": int(adults),
        "children": int(children),
        "price_alert_threshold": int(threshold),
        "daily_run_time": run_time,
        "max_results": int(max_results),
        "deep_search": bool(deep_search),
        "google_sheet_name": sheet_name,
    }
    if st.button("Save settings"):
        save_settings(new_settings)
        st.success("Settings saved.")

col1, col2, col3 = st.columns(3)
with col1:
    if st.button("▶ Start daily search", use_container_width=True):
        set_running(True)
        st.success("Daily search enabled. Keep daily_worker.py running for scheduled searches.")
with col2:
    if st.button("⏹ Stop daily search", use_container_width=True):
        set_running(False)
        st.warning("Daily search disabled.")
with col3:
    st.metric("Scheduler status", "Running" if is_running() else "Stopped")

st.divider()
manual_col1, manual_col2 = st.columns([1, 2])
with manual_col1:
    run_now = st.button("Search now", type="primary", use_container_width=True)
with manual_col2:
    st.info("For true daily automation in PyCharm or Windows, run `python daily_worker.py` in a second terminal after clicking Start.")

if run_now:
    save_settings(new_settings)
    with st.spinner("Searching current fares..."):
        try:
            rows, sheet_status, email_status = run_once(send_notification=True, export_sheets=True)
            st.success(f"Search complete. {sheet_status} {email_status}")

            if rows:
                df_all = pd.DataFrame(rows)
                prices = df_all["price"].dropna()
                pax = int(new_settings["adults"]) + int(new_settings["children"])
                history_df = load_results_df()
                route_label = f"{new_settings['origin']} → {new_settings['destination']}"

                tab_cheap, tab_best, tab_analysis = st.tabs(
                    ["✈️ Cheapest First", "⭐ Best Overall", "💰 Price Analysis"]
                )

                with tab_cheap:
                    st.caption(f"{len(df_all)} flights found — sorted cheapest to most expensive.")
                    df_sorted = df_all.sort_values("price").reset_index(drop=True)
                    df_sorted.index += 1
                    st.dataframe(_format_flight_df(df_sorted), use_container_width=True)

                with tab_best:
                    if "category" in df_all.columns:
                        df_best = df_all[df_all["category"] == "Best"].sort_values("price")
                        df_other = df_all[df_all["category"] == "Other"].sort_values("price")
                    else:
                        df_best = pd.DataFrame()
                        df_other = df_all.sort_values("price")

                    if not df_best.empty:
                        st.subheader("⭐ Google's Best Picks")
                        st.dataframe(_format_flight_df(df_best), use_container_width=True)
                    if not df_other.empty:
                        st.subheader("Other Flights")
                        st.dataframe(_format_flight_df(df_other), use_container_width=True)

                with tab_analysis:
                    if not prices.empty:
                        # --- Price metrics ---
                        c1, c2, c3, c4 = st.columns(4)
                        c1.metric("Cheapest", f"${prices.min():,.0f}")
                        c2.metric("Average", f"${prices.mean():,.0f}")
                        c3.metric("Most Expensive", f"${prices.max():,.0f}")
                        c4.metric("Potential Savings", f"${prices.max() - prices.min():,.0f}")

                        # --- Best time to buy ---
                        st.subheader("Best Time to Buy")
                        urgency, advice = _buy_recommendation(departure_date, history_df, route_label)
                        st.markdown(f"### {urgency}")
                        st.markdown(advice)

                        # --- Price distribution ---
                        st.subheader("Price Distribution")
                        chart_df = (
                            df_all[["airline_route", "price"]]
                            .dropna()
                            .sort_values("price")
                            .set_index("airline_route")
                        )
                        st.bar_chart(chart_df, y_label="Total Price (USD)")

                        # --- Per person ---
                        st.subheader(f"Price Per Person ({pax} travelers)")
                        per_df = chart_df.copy()
                        per_df["price"] = (per_df["price"] / pax).round(0)
                        st.bar_chart(per_df, y_label="Price Per Person (USD)")

                        # --- Summary table ---
                        st.subheader("Summary")
                        summary = pd.DataFrame({
                            "Metric": [
                                "Cheapest total", "Average total", "Most expensive total",
                                f"Cheapest per person ({pax} pax)", f"Average per person ({pax} pax)",
                            ],
                            "Price (USD)": [
                                f"${prices.min():,.0f}", f"${prices.mean():,.0f}", f"${prices.max():,.0f}",
                                f"${prices.min()/pax:,.0f}", f"${prices.mean()/pax:,.0f}",
                            ],
                        })
                        st.table(summary)

        except Exception as exc:
            st.error(f"Search failed: {exc}")

st.divider()
st.subheader("Saved Search History")
df = load_results_df()
if df.empty:
    st.write("No saved results yet. Click Search now to create the first run.")
else:
    # Price trend chart if enough data
    if "searched_at" in df.columns and "price" in df.columns:
        trend = (
            df.dropna(subset=["price"])
            .groupby("searched_at")["price"]
            .min()
            .reset_index()
            .rename(columns={"searched_at": "Date searched", "price": "Cheapest price"})
            .set_index("Date searched")
        )
        if len(trend) >= 2:
            st.subheader("Price Trend Over Time (cheapest per search)")
            st.line_chart(trend)

    st.dataframe(df.sort_values(by=["searched_at", "price"], ascending=[False, True]), use_container_width=True)
    st.download_button("Download CSV", df.to_csv(index=False), "flight_results.csv", "text/csv")

st.subheader("Accessibility Travel Checklist")
st.markdown("""
- Call the airline before booking or immediately after booking to confirm wheelchair handling and assistance.
- Request **WCHC** assistance for a passenger who cannot walk and needs full assistance to/from seat.
- Ask about onboard aisle chair availability, lavatory access, battery/device rules, seat transfer process, and bulkhead/aisle seating.
- Avoid risky self-transfer itineraries, short international layovers, and separate-ticket combinations.
""")
