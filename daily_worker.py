from __future__ import annotations

import time

import schedule
from dotenv import load_dotenv

from flight_agent.runner import run_once
from flight_agent.storage import is_running, load_settings


def job():
    if is_running():
        run_once(send_notification=True, export_sheets=True)


if __name__ == "__main__":
    load_dotenv(dotenv_path=".env.example")
    settings = load_settings()
    run_time = settings.get("daily_run_time", "07:00")
    schedule.every().day.at(run_time).do(job)
    print(f"Daily worker started. It will search daily at {run_time} when status is running.")
    print("Use the Streamlit Start/Stop buttons, or edit data/scheduler_status.json.")
    while True:
        schedule.run_pending()
        time.sleep(30)
