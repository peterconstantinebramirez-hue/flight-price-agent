from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "settings.json"
DATA_PATH = ROOT / "data" / "flight_results.csv"
STATUS_PATH = ROOT / "data" / "scheduler_status.json"


def load_settings() -> Dict[str, Any]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_settings(settings: Dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


def save_results_csv(rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    new_df = pd.DataFrame(rows)
    if DATA_PATH.exists():
        old_df = pd.read_csv(DATA_PATH)
        df = pd.concat([old_df, new_df], ignore_index=True)
    else:
        df = new_df
    df.to_csv(DATA_PATH, index=False)


def load_results_df() -> pd.DataFrame:
    if DATA_PATH.exists():
        return pd.read_csv(DATA_PATH)
    return pd.DataFrame()


def set_running(is_running: bool) -> None:
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(STATUS_PATH, "w", encoding="utf-8") as f:
        json.dump({"running": is_running}, f)


def is_running() -> bool:
    if not STATUS_PATH.exists():
        return False
    try:
        return bool(json.loads(STATUS_PATH.read_text()).get("running", False))
    except Exception:
        return False
