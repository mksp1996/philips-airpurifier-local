"""Translate observed Philips CoAP fields; no Home Assistant dependencies."""
from __future__ import annotations

from dataclasses import dataclass
from ipaddress import IPv4Address, ip_address, ip_network
from math import isfinite
from typing import Any

Status = dict[str, Any]


def local_host(value: str) -> str:
    """Only allow private IPv4 addresses for direct LAN communication."""
    addr = ip_address(value.strip())
    if not isinstance(addr, IPv4Address) or not any(
        addr in network for network in LOCAL_NETWORKS
    ):
        raise ValueError("A private IPv4 address is required")
    return str(addr)


LOCAL_NETWORKS = tuple(
    ip_network(value) for value in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


@dataclass(frozen=True)
class Power:
    key: str
    on: str | int | bool
    off: str | int | bool


def power_for(status: Status) -> Power:
    """Find a known power encoding; never guess unknown encodings."""
    for key, on, off in (("D03102", 1, 0), ("D03-02", "ON", "OFF"), ("pwr", "1", "0")):
        if key not in status:
            continue
        value = status[key]
        if type(value) is bool and key == "pwr":
            return Power(key, True, False)
        if type(value) is int and key == "pwr" and value in (0, 1):
            return Power(key, 1, 0)
        if type(value) is type(on) and value in (on, off):
            return Power(key, on, off)
        raise ValueError("Unsupported power encoding")
    raise ValueError("No compatible Philips power field")


def model_for(status: Status) -> str:
    for key in ("D01S05", "D01-05", "modelid", "type"):
        if isinstance(value := status.get(key), str) and value.strip():
            return value.strip()
    return "Unknown"


def name_for(status: Status) -> str:
    for key in ("D01S03", "D01-03", "name"):
        if isinstance(value := status.get(key), str) and value.strip():
            return value.strip()
    return "Philips " + model_for(status)


def identifier(status: Status, host: str) -> str:
    value = status.get("DeviceId")
    return "id:" + value.strip() if isinstance(value, str) and value.strip() else "host:" + host


def validate(status: Status) -> Status:
    if not isinstance(status, dict):
        raise ValueError("Invalid status")
    power_for(status)
    if not model_for(status).upper().startswith("AC"):
        raise ValueError("No identifiable AC-series air purifier")
    return status


@dataclass(frozen=True)
class Reading:
    entity: str
    keys: tuple[str, ...]
    unit: str | None = None

    def key(self, status: Status) -> str | None:
        return next((key for key in self.keys if key in status), None)

    def value(self, status: Status) -> float | int | None:
        raw = status.get(self.key(status))
        if raw is None or isinstance(raw, bool):
            return None
        try:
            number = float(raw)
        except (ValueError, TypeError, OverflowError):
            return None
        if not isfinite(number) or number < 0 and self.entity not in ("temperature", "signal"):
            return None
        if self.entity == "humidity" and number > 100:
            return None
        if self.entity == "temperature" and self.key(status) == "D03224":
            number /= 10
        return int(number) if number.is_integer() else number


READINGS = (
    Reading("pm25", ("D03221", "D03-33", "pm25"), "µg/m³"),
    Reading("allergen_index", ("D03-32", "iaql")),
    Reading("air_quality_index", ("D03120", "aqit")),
    Reading("humidity", ("D03125", "rh"), "%"),
    Reading("temperature", ("D03224", "temp"), "°C"),
    Reading("prefilter_remaining", ("D0520D", "D05-13", "fltsts0"), "h"),
    Reading("filter_remaining", ("D0540E", "D05-14", "fltsts1"), "h"),
    Reading("carbon_filter_remaining", ("fltsts2",), "h"),
    Reading("signal", ("rssi",), "dBm"),
)


def modes_for(status: Status) -> dict[str, Status]:
    """Known preset commands grouped by verified model family and field scheme."""
    model = model_for(status).upper().split("/")[0]
    power = power_for(status)
    modes: dict[str, Status] = {}
    if power.key == "D03-02" and "D03-12" in status and model in ("AC1715", "AC0850"):
        choices = {"auto": "Auto General", "sleep": "Sleep", "turbo": "Turbo"}
        if model == "AC1715":
            choices.update(speed_1="Gentle/Speed 1", speed_2="Speed 2")
        modes = {name: {"D03-12": value} for name, value in choices.items()}
    elif power.key == "D03102" and "D0310C" in status:
        if model in ("AC0850", "AC2210", "AC2220", "AC2221", "AC3210", "AC3220", "AC3221", "AC4220", "AC4221"):
            choices = {"auto": 0, "sleep": 17, "turbo": 18}
            if model != "AC0850":
                choices["medium"] = 19
            modes = {name: {"D0310C": value} for name, value in choices.items()}
        elif model in ("AC0950", "AC0951") and "D0310D" in status:
            modes = {
                name: {"D0310C": mode, "D0310D": speed}
                for name, (mode, speed) in {
                    "auto": (0, 1), "sleep": (17, 1), "medium": (19, 2), "turbo": (18, 18)
                }.items()
            }
    elif power.key == "pwr" and "mode" in status:
        if model in ("AC2936", "AC2939", "AC2958", "AC2959"):
            modes = {name: {"mode": value} for name, value in {
                "auto": "AG", "sleep": "S", "gentle": "GT", "turbo": "T"
            }.items()}
        elif "om" in status and model in ("AC3021", "AC3033", "AC3036", "AC3039", "AC3055", "AC3059", "AC4236", "AC4231"):
            modes = {"auto": {"mode": "AG"}, **{
                name: {"mode": mode, "om": speed}
                for name, (mode, speed) in {
                    "sleep": ("S", "s"), "speed_1": ("M", "1"),
                    "speed_2": ("M", "2"), "turbo": ("T", "t")
                }.items()
            }}
        elif "om" in status and model == "AC2889":
            modes = {"auto": {"mode": "P"}, "allergen": {"mode": "A"}, "bacteria": {"mode": "B"}, **{
                name: {"mode": "M", "om": speed}
                for name, speed in {"sleep": "s", "speed_1": "1", "speed_2": "2", "speed_3": "3", "turbo": "t"}.items()
            }}
    return {name: {power.key: power.on, **values} for name, values in modes.items()}


def current_mode(status: Status, modes: dict[str, Status]) -> str | None:
    return next((name for name, pattern in modes.items() if all(status.get(key) == value for key, value in pattern.items())), None)


def child_lock_for(status: Status) -> Power | None:
    for key in ("D03103", "cl"):
        value = status.get(key)
        if type(value) is bool:
            return Power(key, True, False)
        if type(value) is int and value in (0, 1):
            return Power(key, 1, 0)
    return None
