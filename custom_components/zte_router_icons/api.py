"""Talk to the ZTE router's unauthenticated status endpoint (used by its login page).

Pure aiohttp + stdlib so it can be tested outside Home Assistant.
The icon logic below mirrors ParseDynamicParam() and the hover-tooltip
functions in the router's /pub/login.htm.
"""
from __future__ import annotations

import re
import ssl
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any

import aiohttp
from yarl import URL

DEFAULT_ENDPOINT = "8JYTqxTPBDglOLLAccmILR.htm"

# Node ids from the router's js/define.js
NODES = {
    "led_mode3": "N_5_113",
    "rssi": "N_8_27",
    "dl_rate": "N_5_58",
    "ul_rate": "N_5_61",
    "main_status": "N_8_46",
    "signal": "N_8_49",
    "wifi_present": "N_6_25",
    "wifi_enable": "N_6_0",
    "wifi5_present": "N_9_0",
    "wifi5_enable": "N_9_1",
    "roam": "N_8_83",
    "voice_type": "N_5_77",
    "volte_status": "N_10_1",
    "sms_support": "N_8_94",
    "sms_max": "N_8_90",
    "sms_cur": "N_8_91",
    "sms_unread": "N_8_92",
    "voip_reg_status": "N_4_2",
    "voip_line_status": "N_4_3",
    "eth_status": "N_12_8",
    "secondary_cells": "N_8_51",
}

# Left-to-right order as displayed in the router's header bar.
ICON_ORDER = ["sms", "voice", "wifi", "ethernet", "sim", "wan", "network_type", "signal"]


def _make_ssl_context() -> ssl.SSLContext:
    """The router uses a self-signed cert and only old RSA-key-exchange ciphers
    (e.g. AES256-GCM-SHA384), which Python's default cipher list refuses."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
    return ctx


# Built at import time (outside HA's event loop).
SSL_CONTEXT = _make_ssl_context()


class ZteRouterError(Exception):
    """Router unreachable or returned garbage."""


@dataclass
class Icon:
    key: str
    state: Any
    visible: bool
    image: str | None = None  # file name in the icons/ folder
    text: str | None = None  # text shown instead of an image (the LTE label)
    tooltip: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)


class ZteRouterApi:
    def __init__(self, session: aiohttp.ClientSession, host: str) -> None:
        host = host.strip().rstrip("/")
        if "://" not in host:
            host = f"https://{host}"
        self._base = host
        self._session = session
        self._endpoint: str | None = None

    async def _get_text(self, url: str) -> str:
        try:
            async with self._session.get(
                URL(url, encoded=True), ssl=SSL_CONTEXT, timeout=aiohttp.ClientTimeout(total=15)
            ) as resp:
                resp.raise_for_status()
                return await resp.text(encoding="utf-8", errors="replace")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ZteRouterError(f"Error fetching {url}: {err}") from err

    async def _discover_endpoint(self) -> str:
        """The XML endpoint name is baked into js/subpage.js; read it from there."""
        try:
            js = await self._get_text(f"{self._base}/pub/js/subpage.js")
            match = re.search(r'url:\s*"([^"/]+\.htm)"', js)
            if match:
                return match.group(1)
        except ZteRouterError:
            pass
        return DEFAULT_ENDPOINT

    async def fetch_raw(self) -> dict[str, str]:
        if self._endpoint is None:
            self._endpoint = await self._discover_endpoint()
        node = "".join(f"{n};" for n in NODES.values())
        text = await self._get_text(
            f"{self._base}/pub/{self._endpoint}?cmd=SOD_NODE_GET&node={node}"
        )
        try:
            root = ET.fromstring(text.strip())
        except ET.ParseError as err:
            self._endpoint = None  # rediscover next time (firmware update?)
            raise ZteRouterError(f"Unexpected response: {text[:200]!r}") from err
        by_node = {child.tag: (child.text or "").strip() for child in root}
        return {name: by_node.get(node_id, "") for name, node_id in NODES.items()}

    async def fetch_icons(self) -> dict[str, Icon]:
        return build_icons(await self.fetch_raw())


def _num(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int(value: str) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _is_int_val(value: str) -> bool:
    """Port of isIntVal() from subpage.js (no leading zeros except '0')."""
    if not re.fullmatch(r"[+-]?\d+", value or ""):
        return False
    return len(value) == 1 or not value.startswith("0")


SIM_STATUS = {
    "sim_not_ready": "No USIM Card",
    "module_not_exist": "No USIM Card",
    "module_communication_abnormal": "No USIM Card",
    "connected": "Ready",
    "no_service": "Ready",
    "connecting": "Ready",
    "disconnected": "Ready",
    "need_pin": "PIN locked",
    "need_puk": "PUK locked",
    "sim_locked": "CPE to SIM Locking",
}

CONNECTION_STATUS = {
    "module_not_exist": "Module Not Exist",
    "module_communication_abnormal": "Module communication abnormal",
    "sim_not_ready": "USIM Not Ready",
    "need_pin": "PIN locked",
    "need_puk": "PUK locked",
    "sim_locked": "CPE to SIM Locking",
    "no_service": "No Service",
    "connecting": "Connecting",
    "connected": "Connected",
    "disconnected": "Disconnected",
}

VOICE_STATUS = {
    "Unregistered": "Unregistered",
    "Registered": "Registered",
    "Idle": "Idle",
    "Dialing": "Dialing",
    "Connect": "Connected",
    "Ringing": "Ringing",
    "Registering": "Registering",
    "Ringback": "Ringback",
    "Disconnect": "Disconnected",
    "De-registering": "De-registering",
}


def build_icons(raw: dict[str, str]) -> dict[str, Icon]:
    icons: dict[str, Icon] = {}
    eth_connected = raw["eth_status"] == "1"
    main = raw["main_status"]

    # --- signal -------------------------------------------------------------
    prefix = "signal3" if raw["led_mode3"] == "1" else "signal"
    sig, roaming = raw["signal"], raw["roam"] == "5"
    if sig in ("", "-1"):
        image, level = f"{prefix}_no.png", None
    else:
        image = f"{prefix}_r_{sig}.png" if roaming else f"{prefix}_{sig}.png"
        level = _int(sig)
    icons["signal"] = Icon(
        "signal", level, not eth_connected, image=image,
        tooltip="Roaming" if roaming and level is not None else None,
        attributes={"roaming": roaming, "rssi": _int(raw["rssi"])},
    )

    # --- LTE / LTE+ label ---------------------------------------------------
    cells = _int(raw["secondary_cells"]) or 0
    lte = ("LTE+" if cells > 0 else "LTE") if main == "connected" else None
    icons["network_type"] = Icon(
        "network_type", lte, lte is not None, text=lte,
        attributes={"secondary_cells": cells},
    )

    # --- WAN traffic arrows -------------------------------------------------
    dl, ul = _num(raw["dl_rate"]) or 0, _num(raw["ul_rate"]) or 0
    traffic = ("up_down" if dl >= 5 and ul >= 5 else
               "down" if dl >= 5 else "up" if ul >= 5 else "disable")
    conn = CONNECTION_STATUS.get(main, "--")
    icons["wan"] = Icon(
        "wan", conn, True, image=f"wan_{traffic}.png", tooltip=conn,
        attributes={"traffic": traffic, "download_rate": _int(raw["dl_rate"]),
                    "upload_rate": _int(raw["ul_rate"]), "raw_status": main},
    )

    # --- SIM ----------------------------------------------------------------
    if main in ("", "module_not_exist", "module_communication_abnormal", "sim_not_ready"):
        image = "sim_invalid.png"
    elif main in ("need_pin", "need_puk", "sim_locked"):
        image = "sim_pinpuk.png"
    else:
        image = "sim_ready.png"
    sim = SIM_STATUS.get(main, "--")
    icons["sim"] = Icon("sim", sim, not eth_connected, image=image, tooltip=sim)

    # --- Ethernet WAN -------------------------------------------------------
    icons["ethernet"] = Icon(
        "ethernet", "Connected" if eth_connected else "Not connected",
        eth_connected, image="eth.png",
    )

    # --- Wi-Fi --------------------------------------------------------------
    w24, w5 = raw["wifi_enable"] == "1", raw["wifi5_enable"] == "1"
    has5 = raw["wifi5_present"] == "1"
    if has5:
        image = {(True, True): "wifi_1.png", (True, False): "wifi_3.png",
                 (False, True): "wifi_4.png", (False, False): "wifi_2.png"}[(w24, w5)]
        tip = f"2.4GHz: {'ON' if w24 else 'OFF'}, 5GHz: {'ON' if w5 else 'OFF'}"
    else:
        image = "wifi_1.png" if w24 else "wifi_2.png"
        tip = f"2.4GHz: {'ON' if w24 else 'OFF'}"
    icons["wifi"] = Icon(
        "wifi", tip, raw["wifi_present"] == "1", image=image, tooltip=tip,
        attributes={"wifi_2_4ghz": w24, "wifi_5ghz": w5 if has5 else None},
    )

    # --- VoLTE / VoIP -------------------------------------------------------
    vtype = raw["voice_type"]
    if vtype == "volte":
        status = raw["volte_status"]
        ok = status in ("Registered", "Idle", "Dialing", "Connect", "Ringing")
        text = VOICE_STATUS.get(status, "Unregistered")
        icons["voice"] = Icon("voice", text, True,
                              image="volte1.png" if ok else "volte2.png", tooltip=text,
                              attributes={"service": "volte"})
    elif vtype == "voip":
        reg, line = raw["voip_reg_status"], raw["voip_line_status"]
        if reg in ("Unregistered", "Registering", "De-registering"):
            st = reg
        elif reg == "Registered":
            st = reg if line == "Idle" else line
        else:
            st = "Unregistered"
        text = "Registered" if st == "Idle" else VOICE_STATUS.get(st, "Registered")
        icons["voice"] = Icon("voice", text, True,
                              image="voip_re.png" if reg == "Registered" else "voip_unre.png",
                              tooltip=text, attributes={"service": "voip"})
    else:
        icons["voice"] = Icon("voice", "Not used", False, image="volte2.png",
                              attributes={"service": vtype or None})

    # --- SMS ----------------------------------------------------------------
    cur, mx, unread = raw["sms_cur"], raw["sms_max"], raw["sms_unread"]
    full = almost_full = has_unread = False
    if _is_int_val(cur) and _is_int_val(mx):
        full = int(mx) <= int(cur)
        almost_full = int(mx) - int(cur) <= 5
    if _is_int_val(unread):
        has_unread = int(unread) > 0
    supported = raw["sms_support"] == "1"
    if full:
        text = "SMS capacity is full"
    elif almost_full:
        text = "SMS capacity almost full"
    elif has_unread:
        text = "New Message"
    else:
        text = "No new messages"
    icons["sms"] = Icon(
        "sms", text, supported and (almost_full or has_unread),
        image="message.gif" if almost_full else "unread_message.gif",
        tooltip=text,
        attributes={"unread": _int(unread), "stored": _int(cur), "capacity": _int(mx)},
    )
    return icons
