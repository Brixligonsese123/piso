import requests
import re
import random
import os
import hashlib
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import TimedOut, RetryAfter, NetworkError
from telegram.request import HTTPXRequest
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters, CallbackQueryHandler
from dotenv import load_dotenv
import base64
import string
import uuid
import time
import json
from datetime import datetime
from fake_useragent import UserAgent
import aiohttp
import asyncio
from yarl import URL

# Load environment variables
load_dotenv()
# Telegram bot token (used also for internal notifications)
BOT_TOKEN = os.getenv("BOT_TOKEN", "8240627270:AAHINDxqhWf-lHFFFACnA9Uzg__BwfvGcAU")

# Persistent sessions storage so accounts stay logged in
SESSIONS_FILE = "sessions.json"

def _load_sessions_store():
    try:
        if os.path.exists(SESSIONS_FILE):
            with open(SESSIONS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return {}

def _save_sessions_store(store):
    try:
        with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
            json.dump(store, f, indent=2)
    except Exception:
        pass

def save_account_session(entry: str, cookies_dict: dict):
    store = _load_sessions_store()
    store[entry] = {
        'cookies': cookies_dict,
        'updated_at': time.time()
    }
    _save_sessions_store(store)

def load_account_session(entry: str) -> dict | None:
    store = _load_sessions_store()
    data = store.get(entry)
    if not data:
        return None
    return data.get('cookies') or None

# Browser fingerprinting data - Different browser profiles for each request
BROWSER_PROFILES = [
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "accept_language": "en-US,en;q=0.9",
        "accept_encoding": "gzip, deflate, br",
        "sec_ch_ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        "sec_ch_ua_mobile": "?0",
        "sec_ch_ua_platform": '"Windows"',
        "sec_fetch_dest": "document",
        "sec_fetch_mode": "navigate",
        "sec_fetch_site": "same-origin",
        "sec_fetch_user": "?1",
        "upgrade_insecure_requests": "1"
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "accept_language": "en-US,en;q=0.9,es;q=0.8",
        "accept_encoding": "gzip, deflate, br",
        "sec_ch_ua": '"Google Chrome";v="119", "Chromium";v="119", "Not?A_Brand";v="24"',
        "sec_ch_ua_mobile": "?0",
        "sec_ch_ua_platform": '"Windows"',
        "sec_fetch_dest": "document",
        "sec_fetch_mode": "navigate",
        "sec_fetch_site": "same-origin",
        "sec_fetch_user": "?1",
        "upgrade_insecure_requests": "1"
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
        "accept_language": "en-US,en;q=0.5",
        "accept_encoding": "gzip, deflate, br",
        "sec_fetch_dest": "document",
        "sec_fetch_mode": "navigate",
        "sec_fetch_site": "same-origin",
        "sec_fetch_user": "?1",
        "upgrade_insecure_requests": "1"
    },
    {
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "accept_language": "en-US,en;q=0.9",
        "accept_encoding": "gzip, deflate, br",
        "sec_ch_ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        "sec_ch_ua_mobile": "?0",
        "sec_ch_ua_platform": '"macOS"',
        "sec_fetch_dest": "document",
        "sec_fetch_mode": "navigate",
        "sec_fetch_site": "same-origin",
        "sec_fetch_user": "?1",
        "upgrade_insecure_requests": "1"
    },
    {
        "user_agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "accept_language": "en-US,en;q=0.9",
        "accept_encoding": "gzip, deflate, br",
        "sec_ch_ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        "sec_ch_ua_mobile": "?0",
        "sec_ch_ua_platform": '"Linux"',
        "sec_fetch_dest": "document",
        "sec_fetch_mode": "navigate",
        "sec_fetch_site": "same-origin",
        "sec_fetch_user": "?1",
        "upgrade_insecure_requests": "1"
    },
    {
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/120.0.0.0",
        "accept_language": "en-US,en;q=0.9",
        "accept_encoding": "gzip, deflate, br",
        "sec_ch_ua": '"Microsoft Edge";v="120", "Chromium";v="120", "Not?A_Brand";v="99"',
        "sec_ch_ua_mobile": "?0",
        "sec_ch_ua_platform": '"Windows"',
        "sec_fetch_dest": "document",
        "sec_fetch_mode": "navigate",
        "sec_fetch_site": "same-origin",
        "sec_fetch_user": "?1",
        "upgrade_insecure_requests": "1"
    }
]

# List of authorized chat IDs
AUTHORIZED_CHAT_IDS = [
    1750726840,
    7049526877,
    6980612966
   

]

# Rotating proxy list (100 proxies in format host:port:username:password)
PROXY_LIST = [
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_hGFAyw6ZS0:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_7ZRloa6x51:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_5BUhe9cErz:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_zBTXiLxmGA:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_75IQn2NPzh:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_16oIOmEng6:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Nu4l200yis:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_hpGhI2Xdtc:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_AbrJefsfX6:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_boZOCYNQ1P:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_IR8AGzkJLA:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_OyGlUgIvdO:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_6xtCyfeFi3:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_6aVyKChJW8:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_lJlym4coN3:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_URiC2U5SX7:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_z7TAoauObo:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_GTykehwFKq:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_RMlRSXBe1V:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_rsUXHJ7po2:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_ZqsROpTOe7:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_CWlDx1x241:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_nmLN8WJzG8:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_2ztJX7MSCZ:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_EuDhYu900l:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_A6tEzFJToH:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_k1J2AbyY7N:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_hXtSxpP0lx:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_NyJLNeDzNb:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_LHIOstW7bg:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_DkxVwEv9BS:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_bX1JnBNbMD:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_vUGrRzFG61:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_gCtxzYLQ7Q:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_apFef3Yibm:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_o2Ov8FXUkQ:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_w2ou8U48AV:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_1mIBUqx3OU:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Eh2dEdWJUI:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_yOZgwgHRkl:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_He4BlqAZSK:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_IUDsAgdU1z:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_EisPhHNOSD:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_FWkPsslWD9:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_w81KiVSTNt:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_9w6NeJfAfw:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Hqs1fdLeLd:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_ykoKSGWnP4:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_B4v8fZOOs:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_ZScBdabk89:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_UQS79VanTd:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_UzJO63pzQQ:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_bLT3Gt1xiE:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_zs9NOKhNec:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_eefvQw0xDQ:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_U0s5JNdMsG:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_GmhZ3MyhQx:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_dwLncERWix:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_DrTzBzVGHE:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_aQxigIWuTn:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_YDztVMz7JV:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_DcmFT0krH9:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_rNxyFvoL7h:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_rCuHeY4yl6:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_flI1xuzMAv:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Cs5xbGf6zz:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_h28hizbs83:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Vi3cWdoZeG:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Retc9Mbmd6:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_ODrhytM3Ca:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_AYBtWEISGr:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_g2wFeoqgRh:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_k1dS1lPH3F:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_gOd6GpGnvi:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_O2VYs0V3zK:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_xwvIRiGafx:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_ZbKrWw20Jq:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_UqA94JHDzD:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_B1zemiUsl3:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Lv2VUJpSGv:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_7oDHA6g2Fc:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_QdPuPMMo7J:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_9PtL1uallo:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_X2sBPB6iUa:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_5SuzCvzVin:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_FkWQwlJy99:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_iWEMSP0Yn0:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Wc1kNHVK3I:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_I20nGwhiCP:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Ng0HEfrocl:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_z3zfYSNrMQ:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_fpCqO4VZHM:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_oMx8KkUFrS:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_gBGJSKgtwA:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_uWgqy3rmcE:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_izX968OZVK:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_F2g4UGzPg2:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_Q4fmOO7v0W:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_ICoP1qISca:HuSAskjT",
    "gate.nstproxy.io:24125:DA534E8E2DC6FDBD-residential-country_PH-r_0m-s_WnOBe2zeRL:HuSAskjT"
]

# Global variable to track proxy usage frequency for prioritization
PROXY_USAGE_COUNT = {}

# Statistics tracking
STATS_FILE = "bot_stats.json"

# File to store used proxies (for tracking usage frequency)
# Global tuning knobs (can be overridden via environment variables)
REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "15"))
MAX_CONCURRENT_TASKS = int(os.getenv("MAX_CONCURRENT_TASKS", "8"))
# Throttle outgoing Telegram messages per chat to avoid TimedOut on bursts
MIN_TELEGRAM_MSG_INTERVAL = float(os.getenv("MIN_TELEGRAM_MSG_INTERVAL", "0.9"))

# Concurrency guard for heavy flows
TASK_SEMAPHORE = asyncio.Semaphore(MAX_CONCURRENT_TASKS)
USED_PROXIES_FILE = "used_proxies.json"
USED_IPS_FILE = "used_ips.json"
PROXY_HEALTH_FILE = "proxy_health.json"

# Keepalive settings to keep accounts appearing active/online
KEEPALIVE_ENABLED: bool = os.getenv("KEEPALIVE_ENABLED", "true").lower() in ("1", "true", "yes", "on")
KEEPALIVE_USE_PROXY: bool = os.getenv("KEEPALIVE_USE_PROXY", "false").lower() in ("1", "true", "yes", "on")
KEEPALIVE_INTERVAL_SEC: int = int(os.getenv("KEEPALIVE_INTERVAL_SEC", "480"))  # default 8 minutes
STAYLOGIN_TASKS: dict[str, asyncio.Task] = {}
STAYLOGIN_INTERVAL_SEC: int = int(os.getenv("STAYLOGIN_INTERVAL_SEC", "60"))  # 1 minute
STAYLOGIN_URLS: list[str] = [
    "https://pisoperya.online/platform/account",
    "https://pisoperya.online/platform/play",
    "https://pisoperya.online/platform/withdraw",
    "https://pisoperya.online/platform/deposit",
    "https://pisoperya.online/platform/transactions",
    "https://pisoperya.online/platform/raffle/tickets",
]
STAYLOGIN_TARGETS: dict[str, int] = {}
STAYLOGIN_STATUS: dict[str, list[str]] = {}
STAYLOGIN_UPDATE_EVERY_SEC: int = int(os.getenv("STAYLOGIN_UPDATE_EVERY_SEC", "120"))  # 2 minutes
STAYLOGIN_PROXY: dict[str, str | None] = {}
STAYLOGIN_LAST_BALANCE: dict[str, float] = {}
STAYLOGIN_ALERTED: dict[str, bool] = {}

# In-memory caches
USED_IPS: set[str] = set()
PROXY_HEALTH: dict[str, dict] = {}

# Per-chat send locks and timestamps
CHAT_SEND_LOCKS: dict[int, asyncio.Lock] = {}
LAST_CHAT_SEND_TS: dict[int, float] = {}

def load_used_ips():
    global USED_IPS
    try:
        if os.path.exists(USED_IPS_FILE):
            with open(USED_IPS_FILE, 'r') as f:
                data = json.load(f)
                USED_IPS = set(data if isinstance(data, list) else [])
    except Exception:
        USED_IPS = set()

def save_used_ips():
    try:
        with open(USED_IPS_FILE, 'w') as f:
            json.dump(sorted(list(USED_IPS)), f)
    except Exception:
        pass

def load_proxy_health():
    global PROXY_HEALTH
    try:
        if os.path.exists(PROXY_HEALTH_FILE):
            with open(PROXY_HEALTH_FILE, 'r') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    PROXY_HEALTH = data
    except Exception:
        PROXY_HEALTH = {}

def save_proxy_health():
    try:
        with open(PROXY_HEALTH_FILE, 'w') as f:
            json.dump(PROXY_HEALTH, f)
    except Exception:
        pass

def record_proxy_result(proxy: str, success: bool):
    # Keep rolling stats: successes, failures, last_fail_ts
    stats = PROXY_HEALTH.get(proxy, {"success": 0, "fail": 0, "last_fail": 0})
    if success:
        stats["success"] += 1
    else:
        stats["fail"] += 1
        stats["last_fail"] = int(time.time())
    PROXY_HEALTH[proxy] = stats
    save_proxy_health()

def compute_proxy_score(proxy: str) -> float:
    stats = PROXY_HEALTH.get(proxy, {"success": 0, "fail": 0, "last_fail": 0})
    success = stats.get("success", 0)
    fail = stats.get("fail", 0)
    last_fail = stats.get("last_fail", 0)
    # Simple score: successes - failures - recent fail penalty
    recent_penalty = 3.0 if time.time() - last_fail < 900 else 0.0  # 15 minutes
    return float(success) - float(fail) - recent_penalty

def load_used_proxies():
    """Load the proxy usage count from file."""
    global PROXY_USAGE_COUNT
    if os.path.exists(USED_PROXIES_FILE):
        try:
            with open(USED_PROXIES_FILE, 'r') as f:
                loaded_data = json.load(f)
                # Ensure we have a dictionary
                if isinstance(loaded_data, dict):
                    PROXY_USAGE_COUNT = loaded_data
                else:
                    print("Warning: Invalid proxy usage data found, resetting to empty dictionary")
                    PROXY_USAGE_COUNT = {}
        except Exception as e:
            print(f"Error loading proxy usage count: {e}")
            PROXY_USAGE_COUNT = {}
    else:
        PROXY_USAGE_COUNT = {}

def save_used_proxies():
    """Save the proxy usage count to file."""
    global PROXY_USAGE_COUNT
    try:
        with open(USED_PROXIES_FILE, 'w') as f:
            json.dump(PROXY_USAGE_COUNT, f)
    except Exception as e:
        print(f"Error saving proxy usage count: {e}")

def load_stats():
    """Load bot statistics."""
    if os.path.exists(STATS_FILE):
        with open(STATS_FILE, 'r') as f:
            return json.load(f)
    return {
        "total_registrations": 0,
        "successful_registrations": 0,
        "failed_registrations": 0,
        "last_reset": datetime.now().strftime("%Y-%m-%d"),
        "daily_stats": {}
    }

def save_stats(stats):
    """Save bot statistics."""
    with open(STATS_FILE, 'w') as f:
        json.dump(stats, f, indent=4)

def get_available_proxy():
    """Get a rotating proxy prioritized by (1) least used count and (2) health score."""
    global PROXY_USAGE_COUNT
    
    # Ensure PROXY_USAGE_COUNT is a dictionary
    if not isinstance(PROXY_USAGE_COUNT, dict):
        PROXY_USAGE_COUNT = {}
    
    # Initialize usage count for proxies that haven't been used yet
    for proxy in PROXY_LIST:
        if proxy not in PROXY_USAGE_COUNT:
            PROXY_USAGE_COUNT[proxy] = 0
    
    # Get the minimum usage count
    min_usage = min(PROXY_USAGE_COUNT.values()) if PROXY_USAGE_COUNT else 0
    
    # Get proxies with minimum usage (prioritize less used proxies)
    least_used_proxies = [proxy for proxy in PROXY_LIST if PROXY_USAGE_COUNT.get(proxy, 0) == min_usage]
    
    # Rank least-used proxies by health score (desc), pick from top tier
    ranked = sorted(least_used_proxies, key=lambda p: compute_proxy_score(p), reverse=True)
    top_k = max(1, min(5, len(ranked)))
    selected_proxy = random.choice(ranked[:top_k])
    
    # Increment usage count
    PROXY_USAGE_COUNT[selected_proxy] = PROXY_USAGE_COUNT.get(selected_proxy, 0) + 1
    
    # Save updated usage count
    save_used_proxies()
    
    return selected_proxy

def mark_proxy_as_used(proxy):
    """Mark a proxy as used (for rotating proxies, this just increments usage count)."""
    global PROXY_USAGE_COUNT
    # Reload from file first to get latest state from other users
    load_used_proxies()
    
    # Ensure PROXY_USAGE_COUNT is a dictionary
    if not isinstance(PROXY_USAGE_COUNT, dict):
        PROXY_USAGE_COUNT = {}
    
    PROXY_USAGE_COUNT[proxy] = PROXY_USAGE_COUNT.get(proxy, 0) + 1
    save_used_proxies()

def get_remaining_proxy_count():
    """Get the total number of rotating proxies available."""
    return len(PROXY_LIST)

def parse_proxy(proxy_string):
    """Parse proxy string in format host:port:username:password."""
    try:
        host, port, username, password = proxy_string.split(':')
        return {
            'host': host,
            'port': int(port),
            'username': username,
            'password': password
        }
    except:
        return None

def get_proxy_url(proxy_string):
    """Convert proxy string to aiohttp proxy URL format."""
    proxy_info = parse_proxy(proxy_string)
    if not proxy_info:
        return None
    return f"http://{proxy_info['username']}:{proxy_info['password']}@{proxy_info['host']}:{proxy_info['port']}"

def get_random_browser_headers():
    """Get random browser fingerprint headers for each request."""
    profile = random.choice(BROWSER_PROFILES)
    headers = {
        "User-Agent": profile["user_agent"],
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": profile["accept_language"],
        "Accept-Encoding": profile["accept_encoding"],
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": profile["upgrade_insecure_requests"]
    }
    
    # Add Sec-* headers if they exist in the profile
    if "sec_ch_ua" in profile:
        headers["sec-ch-ua"] = profile["sec_ch_ua"]
    if "sec_ch_ua_mobile" in profile:
        headers["sec-ch-ua-mobile"] = profile["sec_ch_ua_mobile"]
    if "sec_ch_ua_platform" in profile:
        headers["sec-ch_ua-platform"] = profile["sec_ch_ua_platform"]
    if "sec_fetch_dest" in profile:
        headers["sec-fetch-dest"] = profile["sec_fetch_dest"]
    if "sec_fetch_mode" in profile:
        headers["sec-fetch-mode"] = profile["sec_fetch_mode"]
    if "sec_fetch_site" in profile:
        headers["sec-fetch-site"] = profile["sec_fetch_site"]
    if "sec_fetch_user" in profile:
        headers["sec-fetch-user"] = profile["sec_fetch_user"]
    
    return headers

def generate_unique_fingerprint_headers():
    """Generate a realistic, unique browser fingerprint header set for a single session.

    Each call returns a new combination so that every registration/login run
    appears as a different browser/visitor. The same set should be reused for
    all HTTP requests within that single run to keep the fingerprint consistent
    across steps.
    """
    try:
        ua_generator = UserAgent()
        user_agent = ua_generator.random
    except Exception:
        # Fallback to a reasonable Chrome UA if fake_useragent fails
        user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

    # Determine platform for sec-ch-ua-platform
    if "Windows" in user_agent:
        platform = '"Windows"'
    elif "Mac OS X" in user_agent or "Macintosh" in user_agent:
        platform = '"macOS"'
    elif "Android" in user_agent:
        platform = '"Android"'
    elif "Linux" in user_agent:
        platform = '"Linux"'
    else:
        platform = '"Windows"'

    is_mobile = any(k in user_agent for k in ["Android", "iPhone", "Mobile"]) 

    # Extract a Chromium family version if present
    chrome_major = None
    m = re.search(r"(?:Chrome|Edg|Chromium)/(\d+)", user_agent)
    if m:
        chrome_major = m.group(1)

    accept_languages = [
        "en-US,en;q=0.9",
        "en-GB,en;q=0.9",
        "en-PH,en;q=0.9,fil;q=0.8",
        "fil-PH,fil;q=0.9,en-US;q=0.8,en;q=0.7",
    ]
    headers: dict[str, str] = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": random.choice(accept_languages),
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }

    # Only Chromium-family sends these headers
    if chrome_major is not None:
        headers.update({
            "sec-ch-ua": f'"Chromium";v="{chrome_major}", "Google Chrome";v="{chrome_major}", "Not.A/Brand";v="99"',
            "sec-ch-ua-mobile": "?1" if is_mobile else "?0",
            "sec-ch-ua-platform": platform,
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-user": "?1",
        })

    # Light randomization of optional headers for uniqueness
    if random.random() < 0.5:
        headers["DNT"] = random.choice(["0", "1"])
    if random.random() < 0.4:
        headers["Viewport-Width"] = str(random.choice([360, 375, 390, 412, 768, 800, 1280, 1366, 1440, 1536, 1920]))

    return headers

def compute_visitor_id_from_headers(headers: dict) -> str:
    """Derive a stable-looking visitor ID string from the header set.

    This is not the site's real JS visitorId, but a deterministic hash of the
    chosen fingerprint so we can display a consistent ID for that session.
    """
    try:
        payload = json.dumps(headers, sort_keys=True).encode()
        digest = hashlib.sha256(payload).digest()
        # Use URL-safe base64, trimmed to a readable length
        return base64.urlsafe_b64encode(digest)[:26].decode().rstrip('=')
    except Exception:
        return uuid.uuid4().hex[:26]

def update_stats(success_count, failed_count):
    """Update bot statistics."""
    stats = load_stats()
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Reset daily stats if it's a new day
    if stats["last_reset"] != today:
        stats["daily_stats"] = {}
        stats["last_reset"] = today
    
    # Update daily stats
    if today not in stats["daily_stats"]:
        stats["daily_stats"][today] = {
            "successful": 0,
            "failed": 0
        }
    
    stats["total_registrations"] += success_count + failed_count
    stats["successful_registrations"] += success_count
    stats["failed_registrations"] += failed_count
    stats["daily_stats"][today]["successful"] += success_count
    stats["daily_stats"][today]["failed"] += failed_count
    
    save_stats(stats)

# Filipino names and surnames
FILIPINO_FIRST_NAMES = [
    # Common Filipino Male Names
    "Jose", "Juan", "Antonio", "Pedro", "Francisco", "Manuel", "Carlos", "Ramon", "Miguel", "Luis",
    "Felipe", "Rafael", "Gabriel", "Daniel", "Christian", "Mark", "John", "Michael", "David", "James",
    "Carlo", "Rico", "Marco", "Paolo", "Rafael", "Gabriel", "Christian", "Daniel", "Mark", "John",
    "Eduardo", "Roberto", "Fernando", "Ricardo", "Alberto", "Mario", "Victor", "Alfredo", "Ernesto", "Rodrigo",
    "Emilio", "Julio", "Santiago", "Gregorio", "Leonardo", "Dominic", "Vincent", "Albert", "Ronald", "Raymond",
    
    # Common Filipino Female Names
    "Maria", "Ana", "Rosa", "Carmen", "Isabel", "Teresa", "Josefa", "Gabriela", "Patricia", "Angelica",
    "Maricel", "Maricar", "Marilou", "Marivic", "Marites", "Marissa", "Marjorie", "Marjune", "Marjorie", "Marjune",
    "Lourdes", "Luz", "Lydia", "Magdalena", "Manuela", "Marcela", "Margarita", "Marina", "Marta", "Mercedes",
    "Milagros", "Minerva", "Mira", "Miriam", "Monica", "Natalia", "Natividad", "Nena", "Nenita", "Nina",
    "Nora", "Norberta", "Noreen", "Norma", "Nova", "Novela", "Nympha", "Ofelia", "Olga", "Olivia",
    
    # Modern Filipino Names
    "Kyle", "Ken", "Kim", "Kaye", "Karla", "Krizia", "Krystal", "Kyla", "Kylie", "Kym",
    "Lance", "Lara", "Larissa", "Laurice", "Lavina", "Lea", "Leah", "Leila", "Lena", "Lenora",
    "Leslie", "Lian", "Liana", "Lianne", "Lilibeth", "Lina", "Linda", "Lindsay", "Lisa", "Liza",
    "Lizette", "Loida", "Lolita", "Lorena", "Loretta", "Lorna", "Lorraine", "Lota", "Louella", "Louise",
    "Lourdes", "Lovely", "Lovella", "Lovely", "Lovella", "Lovely", "Lovella", "Lovely", "Lovella", "Lovely"
]

FILIPINO_SURNAMES = [
    # Common Filipino Surnames
    "Santos", "Reyes", "Cruz", "Bautista", "Garcia", "Aquino", "Mendoza", "Torres", "Flores", "Rivera",
    "Dela Cruz", "Ramos", "Mercado", "Villanueva", "Fernandez", "Romero", "Dela Rosa", "Gonzales", "Pascual", "Castro",
    "Dizon", "Manalo", "Molina", "Salazar", "Valdez", "Domingo", "Navarro", "Ocampo", "Velasco", "Estrada",
    
    # More Filipino Surnames
    "Abad", "Abalos", "Abaya", "Abella", "Abellana", "Abellera", "Abellon", "Abenojar", "Abesamis", "Abesamis",
    "Abiera", "Abina", "Abinales", "Abing", "Abino", "Abinsay", "Abique", "Abis", "Abisado", "Abisamis",
    "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay",
    "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay", "Abisay",
    
    # Compound Surnames
    "Dela Peña", "Dela Vega", "Dela Torre", "Dela Paz", "Dela Fuente", "Dela Cerna", "Dela Concepcion", "Dela Cruz", "Dela Rosa", "Dela Serna",
    "Dela Merced", "Dela Merced", "Dela Merced", "Dela Merced", "Dela Merced", "Dela Merced", "Dela Merced", "Dela Merced", "Dela Merced", "Dela Merced",
    
    # Regional Surnames
    "Bautista", "Bautista", "Bautista", "Bautista", "Bautista", "Bautista", "Bautista", "Bautista", "Bautista", "Bautista",
    "Cruz", "Cruz", "Cruz", "Cruz", "Cruz", "Cruz", "Cruz", "Cruz", "Cruz", "Cruz",
    "Dela Cruz", "Dela Cruz", "Dela Cruz", "Dela Cruz", "Dela Cruz", "Dela Cruz", "Dela Cruz", "Dela Cruz", "Dela Cruz", "Dela Cruz",
    "Garcia", "Garcia", "Garcia", "Garcia", "Garcia", "Garcia", "Garcia", "Garcia", "Garcia", "Garcia",
    "Reyes", "Reyes", "Reyes", "Reyes", "Reyes", "Reyes", "Reyes", "Reyes", "Reyes", "Reyes"
]

# File to store used names
USED_NAMES_FILE = "used_names.json"

def load_used_names():
    """Load the set of used names from file."""
    if os.path.exists(USED_NAMES_FILE):
        with open(USED_NAMES_FILE, 'r') as f:
            return set(json.load(f))
    return set()

def save_used_names(used_names):
    """Save the set of used names to file."""
    with open(USED_NAMES_FILE, 'w') as f:
        json.dump(list(used_names), f)

def generate_random_name():
    """Generate a unique Filipino name."""
    used_names = load_used_names()
    
    # Try to generate a unique name
    max_attempts = 100  # Increased max attempts for more combinations
    for _ in range(max_attempts):
        first_name = random.choice(FILIPINO_FIRST_NAMES)
        surname = random.choice(FILIPINO_SURNAMES)
        full_name = f"{first_name} {surname}"
        
        if full_name not in used_names:
            used_names.add(full_name)
            save_used_names(used_names)
            return full_name
    
    # If we couldn't find a unique name after max attempts
    raise Exception("Could not generate a unique name. All possible combinations may have been used.")

# File to store authorized chat IDs
authorized_chat_ids_file = "authorized_chat_ids.json"
admin_chat_id = 1750726840  # Palitan kung iba ang admin

# Load authorized chat IDs from file
def load_authorized_chat_ids():
    if os.path.exists(authorized_chat_ids_file):
        with open(authorized_chat_ids_file, 'r') as f:
            return set(json.load(f))
    return set(AUTHORIZED_CHAT_IDS)

# Save authorized chat IDs to file
def save_authorized_chat_ids(chat_ids):
    with open(authorized_chat_ids_file, 'w') as f:
        json.dump(list(chat_ids), f)

# Update is_authorized to use dynamic list
def is_authorized(chat_id: int) -> bool:
    return chat_id in load_authorized_chat_ids() or chat_id == admin_chat_id

# Admin-only decorator
def admin_only(func):
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_chat.id != admin_chat_id:
            # Use resilient sender to avoid TimedOut
            await safe_reply(update, "❌ Only the admin can use this command.")
            return
        return await func(update, context)
    return wrapper

# /adduser command
@admin_only
async def adduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    parts = update.message.text.strip().split()
    if len(parts) != 2 or not parts[1].isdigit():
        await safe_reply(update, "❌ Usage: /adduser <chat_id>")
        return
    chat_id = int(parts[1])
    chat_ids = load_authorized_chat_ids()
    if chat_id in chat_ids:
        await safe_reply(update, f"ℹ️ Chat ID {chat_id} is already authorized.")
        return
    chat_ids.add(chat_id)
    save_authorized_chat_ids(chat_ids)
    await safe_reply(update, f"✅ Chat ID {chat_id} has been authorized.")
    # Notify the user
    try:
        await context.bot.send_message(chat_id=chat_id, text="✅ You have been granted access to the bot by the admin.")
    except Exception as e:
        await safe_reply(update, f"ℹ️ Added, but could not notify user: {e}")

# /removeuser command
@admin_only
async def removeuser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    parts = update.message.text.strip().split()
    if len(parts) != 2 or not parts[1].isdigit():
        await safe_reply(update, "❌ Usage: /removeuser <chat_id>")
        return
    chat_id = int(parts[1])
    chat_ids = load_authorized_chat_ids()
    if chat_id not in chat_ids:
        await safe_reply(update, f"ℹ️ Chat ID {chat_id} is not in the authorized list.")
        return
    chat_ids.remove(chat_id)
    save_authorized_chat_ids(chat_ids)
    await safe_reply(update, f"✅ Chat ID {chat_id} has been removed from authorized list.")
    # Notify the user
    try:
        await context.bot.send_message(chat_id=chat_id, text="⚠️ Your access to the bot has been removed by the admin.")
    except Exception as e:
        await safe_reply(update, f"ℹ️ Removed, but could not notify user: {e}")

# /listusers command
@admin_only
async def listusers_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_ids = load_authorized_chat_ids()
    if not chat_ids:
        await safe_reply(update, "No authorized chat IDs yet.")
        return
    ids = '\n'.join(str(cid) for cid in sorted(chat_ids))
    await safe_reply(update, f"<b>Authorized Chat IDs:</b>\n<code>{ids}</code>", parse_mode='HTML')

# /message command (admin broadcast)
@admin_only
async def message_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send a message to all authorized users."""
    if not context.args:
        await safe_reply(update, "❌ Usage: /message <text>")
        return
    message = ' '.join(context.args)
    chat_ids = load_authorized_chat_ids()
    failed = []
    sent = 0
    for chat_id in chat_ids:
        try:
            await context.bot.send_message(chat_id=chat_id, text=message)
            sent += 1
        except Exception as e:
            failed.append(str(chat_id))
    await safe_reply(update, f"✅ Message sent to {sent} user(s)." + (f"\n❗ Failed to send to: {', '.join(failed)}" if failed else ""))

async def check_authorization(update: Update) -> bool:
    """Check if the user is authorized and send message if not."""
    if not is_authorized(update.effective_chat.id):
        # Use resilient sender to avoid TimedOut
        await safe_reply(update, "❌ Unauthorized access. You are not allowed to use this bot.")
        return False
    return True

# Safe Telegram send with retries to avoid TimedOut during bursts
async def safe_reply(update: Update, text: str, parse_mode: str | None = None):
    # Enforce per-chat rate limiting to avoid Telegram flood/timeouts
    try:
        chat_id = update.effective_chat.id
    except Exception:
        chat_id = None

    if chat_id is not None:
        lock = CHAT_SEND_LOCKS.setdefault(chat_id, asyncio.Lock())
        async with lock:
            now = time.time()
            last = LAST_CHAT_SEND_TS.get(chat_id, 0)
            wait = MIN_TELEGRAM_MSG_INTERVAL - (now - last)
            if wait > 0:
                await asyncio.sleep(wait)
            for attempt in range(3):
                try:
                    result = await update.message.reply_text(
                        text,
                        parse_mode=parse_mode,
                        disable_web_page_preview=True,
                    )
                    LAST_CHAT_SEND_TS[chat_id] = time.time()
                    return result
                except RetryAfter as e:
                    wait_s = int(getattr(e, "retry_after", 2)) + 1
                    await asyncio.sleep(wait_s)
                except (TimedOut, NetworkError):
                    await asyncio.sleep(2 * (attempt + 1))
                except Exception as e:
                    print(f"Warning: Telegram send failed (attempt {attempt+1}): {e}")
                    await asyncio.sleep(1)
            try:
                result = await update.message.reply_text(
                    text[:3900],
                    parse_mode=parse_mode,
                    disable_web_page_preview=True,
                )
                LAST_CHAT_SEND_TS[chat_id] = time.time()
                return result
            except Exception as e:
                print(f"Error: Telegram send failed after retries: {e}")
                return None
    # Fallback path if chat_id not available
    for attempt in range(3):
        try:
            return await update.message.reply_text(
                text,
                parse_mode=parse_mode,
                disable_web_page_preview=True,
            )
        except RetryAfter as e:
            # Respect server's backoff
            wait_s = int(getattr(e, "retry_after", 2)) + 1
            await asyncio.sleep(wait_s)
        except (TimedOut, NetworkError):
            # Exponential backoff
            await asyncio.sleep(2 * (attempt + 1))
        except Exception as e:
            # Unknown error: brief wait then retry
            print(f"Warning: Telegram send failed (attempt {attempt+1}): {e}")
            await asyncio.sleep(1)
    # Final attempt with truncated text to minimize payload size
    try:
        return await update.message.reply_text(
            text[:3900],
            parse_mode=parse_mode,
            disable_web_page_preview=True,
        )
    except Exception as e:
        print(f"Error: Telegram send failed after retries: {e}")
        return None

def get_registration_tokens(session):
    url = "https://pisoperya.online/r/C-458C26EB"
    resp = session.get(url)
    html = resp.text
    # Extract _token from meta tag
    token = re.search(r'<meta name="csrf-token" content="([^"]+)"', html)
    if not token:
        raise Exception("Could not find _token in registration page")
    return token.group(1)

def makeid(length):
    chars = "CDEFHIJKLMPQRTUVWXYZabcdefghjklmopqrsuvwxyz0123456789"
    return ''.join(random.choice(chars) for _ in range(length))

def generate_guid():
    # Closely match the website's JavaScript logic for guid generation:
    # 1. Generate a UUID (remove all dashes)
    uuid_str = str(uuid.uuid4()).replace('-', '')
    # 2. Base64 encode the UUID, take the first 10 characters
    b64 = base64.b64encode(uuid_str.encode()).decode()[:10]
    # 3. Add a dot and 4 random chars from the custom charset
    part1 = f"{b64}.{makeid(4)}"
    # 4. Add a dot and the first 4 chars of base64(part1)
    b64_2 = base64.b64encode(part1.encode()).decode()[:4]
    guid = f"{part1}.{b64_2}"
    return guid

async def make_request(session, url, method="GET", data=None, max_retries=3, headers=None, proxy_string=None):
    # Use per-session fingerprint headers if present; else randomize
    default_headers = getattr(session, "fingerprint_headers", None)
    if not default_headers:
        default_headers = get_random_browser_headers()
    if headers:
        default_headers.update(headers)
    headers = default_headers
    
    # Set up proxy if provided
    proxy_url = None
    if proxy_string:
        proxy_url = get_proxy_url(proxy_string)
    
    for attempt in range(max_retries):
        try:
            timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            if method.upper() == "GET":
                async with session.get(url, headers=headers, timeout=timeout, proxy=proxy_url) as response:
                    try:
                        return await response.text()
                    except UnicodeDecodeError:
                        return (await response.read()).decode('latin-1', errors='replace')
            else:
                async with session.post(url, data=data, headers=headers, timeout=timeout, proxy=proxy_url) as response:
                    try:
                        return await response.text()
                    except UnicodeDecodeError:
                        return (await response.read()).decode('latin-1', errors='replace')
        except Exception as e:
            if attempt == max_retries - 1:
                raise e
            await asyncio.sleep(1)

async def test_proxy_with_target_site(session, proxy_string):
    """Test if proxy can actually access the target website."""
    try:
        proxy_url = get_proxy_url(proxy_string)
        timeout = aiohttp.ClientTimeout(total=15)
        
        # Try to access the target website through the proxy
        target_url = "https://pisoperya.online"
        
        async with session.get(target_url, proxy=proxy_url, timeout=timeout) as response:
            if response.status == 200:
                print(f"✅ Proxy can access target site: {proxy_string.split(':')[0]}:{proxy_string.split(':')[1]}")
                return True
            else:
                print(f"❌ Proxy failed to access target site (status: {response.status})")
                return False
    except Exception as e:
        print(f"❌ Proxy test failed: {e}")
        return False

async def get_public_ip(session, proxy_string=None):
    """Get public IP address with better error handling and verification."""
    try:
        # Try multiple IP check services with shorter timeout
        ip_services = [
            "https://api.ipify.org",
            "https://httpbin.org/ip",
            "https://ipinfo.io/ip",
            "https://icanhazip.com"
        ]
        
        for service in ip_services:
            try:
                proxy_url = None
                if proxy_string:
                    proxy_url = get_proxy_url(proxy_string)
                    print(f"Testing proxy: {proxy_string.split(':')[0]}:{proxy_string.split(':')[1]}")
                
                timeout = aiohttp.ClientTimeout(total=10)
                async with session.get(service, proxy=proxy_url, timeout=timeout) as response:
                    if response.status == 200:
                        text = await response.text()
                        text = text.strip()
                        
                        # Extract IP from response
                        if service == "https://httpbin.org/ip":
                            try:
                                import json
                                data = json.loads(text)
                                ip = data.get('origin', 'Unknown')
                                if ip and ip != 'Unknown':
                                    print(f"✅ IP detected via {service}: {ip}")
                                    return ip
                            except:
                                continue
                        else:
                            # For other services, just return the text (should be IP)
                            if text and text != 'Unknown' and len(text) > 5:
                                print(f"✅ IP detected via {service}: {text}")
                                return text
            except Exception as e:
                print(f"❌ Failed to get IP from {service}: {e}")
                continue
        
        print("❌ All IP services failed")
        return "Unknown"
    except Exception as e:
        print(f"❌ IP detection error: {e}")
        return "Unknown"

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        await safe_reply(update,
            "❌ <b>Unauthorized Access</b>\n\n"
            "Sorry, you are <b>not authorized</b> to use this bot.\n\n"
            "<b>How to get access:</b>\n"
            "Send your Chat ID to <b>@yasuweei</b> to request access\n\n"
            f"<b>Your Chat ID:</b> <code>{update.effective_chat.id}</code>\n\n"
            "<i>Note: Only the owner (@yasuweei) can grant access to this bot.</i>",
            parse_mode='HTML'
        )
        return
    await safe_reply(update,
        "✅ <b>Authorized!</b>\n\n"
        "Welcome to the <b>OnlinePerya Registration Bot</b>!\n\n"
        "You are <b>authorized</b> to use this bot.\n\n"
        "Available commands:\n"
        "/reg email_or_mobile password — Register a new account (with OTP verification)\n"
        "/multireg — Register multiple accounts at once (up to 20, using proxies)\n"
        "/multiregnp — Register multiple accounts without proxy (up to 30)\n"
        "/login email_or_mobile password — Log in to your account and view your name and balance\n"
        "/multilogin — Log in to multiple accounts at once (up to 20, using proxies)\n"
        "/multiloginnp — Log in to multiple accounts without proxy (up to 30)\n"
        "/staylogin — Keep accounts online by pinging every 1 min. Send accounts + password (last line).\n"
        "/about — Bot info and support\n"
        "/cancel — Cancel any pending operation\n\n"
        "Example:\n/reg ewkeak2@gmail.com mypassword\n/login 09068971211 mypassword\n\n"
        "After /reg, you will be prompted for OTP if required.",
        parse_mode='HTML'
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await safe_reply(update,
        "❓ HELP\n\n"
        "📱 <b>Single Registration:</b>\n"
        "/reg email_or_mobile password\n\n"
        "📱 <b>Multiple Registration:</b>\n"
        "/multireg (up to 20, uses proxies)\n"
        "/multiregnp (up to 30, no proxy)\n\n"
        "🔐 <b>Single Login:</b>\n"
        "/login email_or_mobile password\n\n"
        "🔐 <b>Multiple Login:</b>\n"
        "/multilogin (up to 20, uses proxies)\n"
        "/multiloginnp (up to 30, no proxy)\n\n"
        "ℹ️ <b>Other Commands:</b>\n"
        "/about — Bot info and support\n"
        "/cancel — Cancel any pending operation\n\n"
        "🟢 <b>Stay Online:</b>\n"
        "/staylogin — Keep accounts online by pinging every 1 min. Send accounts + password (last line).\n\n"
        "📝 <b>Examples:</b>\n"
        "/reg myemail@gmail.com mypassword\n"
        "/login 09123456789 mypassword\n"
        "/multilogin (then send list of accounts + password)\n\n"
        "After registration, check your email or SMS for OTP if required.\n"
        "After login, you will see your name and available balance.",
        parse_mode='HTML'
    )

async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await safe_reply(update,
        "ℹ️ ABOUT THE BOT\n\n"
        "🔰 OnlinePerya Registration Bot\n"
        "Version: 2.0\n"
        "Developer: @yasuweei\n"
        "For support: Contact the developer on Telegram\n\n"
        "Features:\n"
        "• Register and verify new accounts (with OTP)\n"
        "• Login and view your balance\n"
        "• Simple, fast, and secure\n"
    )

async def reg_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    parts = update.message.text.strip().split()
    if len(parts) != 3:
        await safe_reply(update, "❌ Usage: /reg email_or_mobile password\nExample: /reg myemail@gmail.com mypassword")
        return
    _, entry, password = parts
    is_email = '@' in entry and '.' in entry
    is_mobile = entry.isdigit() and entry.startswith('09') and len(entry) == 11
    if not (is_email or is_mobile):
        await safe_reply(update, "❌ Invalid entry. Must be a valid email or 09XXXXXXXXX mobile number.")
        return
    
    # Get working proxy (one that returns a valid IP address)
    await safe_reply(update, "🔍 Searching for working proxy...")
    proxy_string = await get_working_proxy_async(max_attempts=5)
    if not proxy_string:
        await safe_reply(update, "❌ No working proxies found. All proxies are either used or not responding.")
        return
    
    # Get IP and show concise line (no proxy hostname)
    async with aiohttp.ClientSession() as temp_session:
        # Prepare a fingerprint to compute a visitor ID preview
        temp_session.fingerprint_headers = generate_unique_fingerprint_headers()
        ip_address = await get_public_ip(temp_session, proxy_string)
        visitor_id = compute_visitor_id_from_headers(temp_session.fingerprint_headers)
        await safe_reply(update, f"Visitor ID: {visitor_id} | 🌍 IP: {ip_address}")
        # Record used IP for sticky avoidance
        if ip_address and ip_address != "Unknown":
            USED_IPS.add(ip_address)
            save_used_ips()
    
    # Registration logic (with OTP prompt if needed)
    async with TASK_SEMAPHORE:
        async with aiohttp.ClientSession() as session:
            # Ensure this run uses a unique, consistent fingerprint
            session.fingerprint_headers = generate_unique_fingerprint_headers()
            # Get registration page
            register_page = await make_request(session, "https://pisoperya.online/r/C-458C26EB", proxy_string=proxy_string)
            token_match = re.search(r'<meta name=\"csrf-token\" content=\"([^\"]+)\"', register_page)
            
            if not token_match:
                await safe_reply(update, "❌ Could not get CSRF token from registration page.")
                return
                
            _token = token_match.group(1)
            guid = generate_guid()
            name = generate_random_name()
            data = {
                "_token": _token,
                "guid": guid,
                "name": name,
                "password": password,
                "password_confirmation": password,
                "terms": "true",
                "is_mobile": "0"
            }
            if is_email:
                data["email"] = entry
            else:
                data["mobile"] = entry
                
            # Submit registration
            register_url = "https://pisoperya.online/r/C-458C26EB"
            response_text = await make_request(session, register_url, method="POST", data=data, proxy_string=proxy_string)
            
            # Debug: Log response for troubleshooting
            print(f"Registration response for {entry}: {response_text[:500]}...")
            print(f"Response length: {len(response_text)}")
            print(f"Contains 'validation': {'validation' in response_text.lower()}")
            print(f"Contains 'error': {'error' in response_text.lower()}")
            print(f"Contains 'already': {'already' in response_text.lower()}")
            print(f"Contains 'taken': {'taken' in response_text.lower()}")
            print(f"Contains 'has already been taken': {'has already been taken' in response_text.lower()}")
            print(f"Contains 'is already taken': {'is already taken' in response_text.lower()}")
            print("---")
            
            # Check for already used email or mobile - be more specific
            if any(x in response_text.lower() for x in ["already taken", "already registered", "in use", "exists", "has already been taken", "is already taken"]):
                await safe_reply(update, "❌ That email or mobile is already registered. Please use a different one.")
                return
            elif "success" in response_text.lower() or "user" in response_text.lower() or "verify" in response_text.lower() or "otp" in response_text.lower() or "csrf-token" in response_text.lower() or "register" not in response_text.lower():
                # OTP flow
                verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
                token_match = re.search(r'name=\"_token\" value=\"([^\"]+)\"', verify_page)
                if not token_match:
                    await safe_reply(update, "❌ Could not find verification token. Please try again.")
                    return
                verify_token = token_match.group(1)
                cookie_header = "; ".join([f"{c.key}={c.value}" for c in session.cookie_jar])
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                    "Referer": "https://pisoperya.online/platform/verify",
                    "Origin": "https://pisoperya.online",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                    "Cookie": cookie_header,
                    "X-CSRF-TOKEN": verify_token,
                    "X-Requested-With": "XMLHttpRequest"
                }
                await make_request(session, "https://pisoperya.online/platform/verify", headers=headers, proxy_string=proxy_string)
                data_otp = {
                    '_token': verify_token,
                    'type': 'email' if is_email else 'mobile'
                }
                async with session.post("https://pisoperya.online/platform/verify/resend", data=data_otp, headers=headers) as resp_otp:
                    resp_otp_text = await resp_otp.text()
                    if "success" in resp_otp_text.lower() or resp_otp.status in [200, 302]:
                        await safe_reply(update,
                            f"✅ Registration successful! Please check your {'email' if is_email else 'mobile number'} for the OTP.\nSend the OTP here to complete verification."
                        )
                    else:
                        await safe_reply(update,
                            f"⚠️ OTP request may have failed. Please check your {'email' if is_email else 'mobile number'} anyway."
                        )
                # Store for OTP handler and persist initial session
                cookies_dict = {c.key: c.value for c in session.cookie_jar}
                save_account_session(entry, cookies_dict)
                context.user_data['pending_otp'] = {
                    'entry': entry,
                    'name': name,
                    'password': password,
                    'account_type': 'Email' if is_email else 'Mobile',
                    'verify_token': verify_token,
                    'cookie_header': cookie_header,
                    'cookies': cookies_dict,
                    'proxy_string': proxy_string
                }
            else:
                await safe_reply(update, "❌ Registration failed. Please try again.")

# OTP handler (same as before, but only for pending_otp)
async def handle_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    print("handle_otp called")  # Debug print
    if not await check_authorization(update):
        print("Not authorized")  # Debug print
        return
    otp = update.message.text.strip()
    print(f"Received OTP: {otp}")  # Debug print
    pending = context.user_data.get('pending_otp')
    if not pending:
        print("No pending OTP in user_data")  # Debug print
        await safe_reply(update, "❌ No registration pending OTP verification. Please register first.")
        return
    entry = pending['entry']
    name = pending['name']
    password = pending['password']
    account_type = pending['account_type']
    print(f"Verifying OTP for {entry}, name: {name}, account_type: {account_type}")  # Debug print
    cookies = pending.get('cookies', {})
    proxy_string = pending.get('proxy_string')
    async with aiohttp.ClientSession() as session:
        # Use a fresh fingerprint during verification to reduce linkage
        session.fingerprint_headers = generate_unique_fingerprint_headers()
        # Restore cookies from registration session
        for key, value in cookies.items():
            session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
        # Get verify page to get _token
        verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
        token_match = re.search(r'name="_token" value="([^"]+)"', verify_page)
        if not token_match:
            print("Could not find verification token on verify page")  # Debug print
            await safe_reply(update, "❌ Could not find verification token. Please try again.")
            return
        _token = token_match.group(1)
        # Submit OTP
        data = {
            '_token': _token,
            'pin': otp
        }
        try:
            resp = await make_request(session, "https://pisoperya.online/platform/verify", method="POST", data=data, proxy_string=proxy_string)
            print(f"OTP verification response: {resp}")  # Debug print
            # Confirm success by checking account page to avoid false positives
            account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
            if ("success" in resp.lower() or "verified" in resp.lower() or
                'var user' in account_page or 'logout' in account_page.lower() or 'balance' in account_page.lower()):
                await safe_reply(update,
                    "✅ <b>OTP verified! Registration complete.</b>\n\n"
                    "<b>Account Details:</b>\n"
                    f"<b>{account_type}:</b> <code>{entry}</code>\n"
                    f"<b>Name:</b> <code>{name}</code>\n"
                    f"<b>Password:</b> <code>{password}</code>\n",
                    parse_mode='HTML'
                )
                # Persist cookies to keep the new account logged in
                cookies_dict = {c.key: c.value for c in session.cookie_jar}
                save_account_session(entry, cookies_dict)
                context.user_data['pending_otp'] = None
                context.user_data['last_otp_request'] = None
            else:
                # Wrong OTP: try auto-resend if cooldown passed
                cooldown = 210
                now = time.time()
                last = context.user_data.get('last_otp_request') or 0
                if now - last >= cooldown:
                    # refresh token and resend
                    verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
                    token_match = re.search(r'name="_token" value="([^"]+)"', verify_page)
                    if token_match:
                        resend_token = token_match.group(1)
                        headers = {
                            "Referer": "https://pisoperya.online/platform/verify",
                            "Origin": "https://pisoperya.online",
                            "Content-Type": "application/x-www-form-urlencoded",
                            "X-CSRF-TOKEN": resend_token,
                            "X-Requested-With": "XMLHttpRequest"
                        }
                        data_otp = {'_token': resend_token, 'type': 'email' if account_type == 'Email' else 'mobile'}
                        async with session.post("https://pisoperya.online/platform/verify/resend", data=data_otp, headers=headers) as _:
                            context.user_data['last_otp_request'] = now
                        await safe_reply(update, "❌ Invalid OTP. A new code was sent automatically. Please try again with the latest code.")
                    else:
                        await safe_reply(update, "❌ Invalid OTP. Please request a new code with /resend.")
                else:
                    remaining = int(cooldown - (now - last))
                    mins, secs = divmod(remaining, 60)
                    await safe_reply(update, f"❌ Invalid OTP. Please wait {mins}m {secs}s before a new code can be sent, or try again if you already received a fresh code.")
        except Exception as e:
            print(f"Exception during OTP verification: {e}")  # Debug print
            await safe_reply(update, f"❌ Error during OTP verification: {e}")

# /resend command handler
async def resend_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    pending = context.user_data.get('pending_otp')
    if not pending:
        await safe_reply(update, "❌ No registration pending OTP verification. Please register first.")
        return
    now = time.time()
    last_otp_request = context.user_data.get('last_otp_request')
    cooldown = 210  # 3 minutes and 30 seconds
    if last_otp_request and now - last_otp_request < cooldown:
        wait_time = int(cooldown - (now - last_otp_request))
        mins, secs = divmod(wait_time, 60)
        await safe_reply(update, f"⏳ Please wait {mins}m {secs}s before resending OTP.")
        return

    proxy_string = pending.get('proxy_string')
    async with TASK_SEMAPHORE:
        async with aiohttp.ClientSession() as session:
            session.fingerprint_headers = generate_unique_fingerprint_headers()
            # 1. GET /platform/verify to get fresh CSRF token and cookies
        verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
        token_match = re.search(r'name="_token" value="([^"]+)"', verify_page)
        if not token_match:
            await safe_reply(update, "❌ Could not find verification token. Please try again.")
            return
        _token = token_match.group(1)

        # Prepare headers with all necessary fields
        cookie_header = "; ".join([f"{c.key}={c.value}" for c in session.cookie_jar])
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
            "Referer": "https://pisoperya.online/platform/verify",
            "Origin": "https://pisoperya.online",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Cookie": cookie_header,
            "X-CSRF-TOKEN": _token,
            "X-Requested-With": "XMLHttpRequest"
        }

        # First, get the verify page again to ensure fresh cookies
        await make_request(session, "https://pisoperya.online/platform/verify", headers=headers, proxy_string=proxy_string)

        # Then send the OTP request
        data = {
            '_token': _token,
            'type': 'email' if '@' in pending['entry'] else 'mobile'
        }

        async with session.post("https://pisoperya.online/platform/verify/resend", 
                              data=data, 
                              headers=headers) as resp:
            text = await resp.text()
            print(f"Resend OTP Response: {text}")  # Debug print
            context.user_data['last_otp_request'] = now

            if "success" in text.lower() or resp.status in [200, 302]:
                await safe_reply(update,
                    "✅ OTP has been resent! Please check your email or mobile for the new code.\n"
                    "If you don't receive it within 1 minute, please try again later."
                )
            else:
                await safe_reply(update,
                    "⚠️ Tried to resend OTP, but could not confirm if it was sent.\n"
                    "Please check your email or mobile anyway. If you don't receive it, try again later."
                )

# /multireg command handler
async def multireg_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    
    # Check if there's already a pending multireg
    if context.user_data.get('pending_multireg'):
        await safe_reply(update, "❌ You already have a pending multiple registration. Please complete it first or use /cancel to cancel.")
        return
    
    await safe_reply(update,
        "📱 <b>Multiple Registration Mode</b>\n\n"
        "Send me the email addresses or phone numbers and password in this format:\n\n"
        "<code>user1@gmail.com\nuser2@gmail.com\n09975581077\n09975581078\nmypassword</code>\n\n"
        "• One email or phone number per line\n"
        "• Password should be on the last line\n"
        "• All accounts will use the same password\n"
        "• Maximum 20 accounts at once\n"
        "• Mix of email and mobile is supported\n\n"
        "Send the list now or /cancel to exit.",
        parse_mode='HTML'
    )
    
    context.user_data['waiting_for_multireg'] = True

async def multilogin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    
    # Check if there's already a pending multilogin
    if context.user_data.get('pending_multilogin'):
        await safe_reply(update, "❌ You already have a pending multiple login. Please complete it first or use /cancel to cancel.")
        return
    
    await safe_reply(update,
        "🔐 <b>Multiple Login Mode</b>\n\n"
        "Send me the email addresses or phone numbers and password in this format:\n\n"
        "<code>09066772098\n09066772092\n09066772093\n09066772094\nmypassword</code>\n\n"
        "• One email or phone number per line\n"
        "• Password should be on the last line\n"
        "• All accounts will use the same password\n"
        "• Maximum 20 accounts at once\n"
        "• Mix of email and mobile is supported\n\n"
        "Send the list now or /cancel to exit.",
        parse_mode='HTML'
    )
    
    context.user_data['waiting_for_multilogin'] = True

async def multiloginverify_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    if context.user_data.get('pending_multiloginverify'):
        await safe_reply(update, "❌ You already have a pending multi login-verify. Finish it first or use /cancel.")
        return
    await safe_reply(update,
        "🔐 <b>Multiple Login + OTP Verification Mode</b>\n\n"
        "Send accounts and password in this format:\n\n"
        "<code>email1@gmail.com\n09123456789\nemail2@gmail.com\n09123456788\nmypassword</code>\n\n"
        "• One email or mobile per line\n"
        "• Password on the last line\n"
        "• Max 20 accounts\n\n"
        "Send the list now or /cancel to exit.",
        parse_mode='HTML'
    )
    context.user_data['waiting_for_multiloginverify'] = True

async def multireg_np_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    if context.user_data.get('pending_multireg') or context.user_data.get('waiting_for_multireg_np'):
        await safe_reply(update, "❌ You already have a pending multiple registration. Please complete it first or use /cancel to cancel.")
        return
    await safe_reply(update,
        "📱 <b>Multiple Registration (No Proxy)</b>\n\n"
        "Send the email addresses or phone numbers and password in this format:\n\n"
        "<code>user1@gmail.com\nuser2@gmail.com\n09975581077\n09975581078\nmypassword</code>\n\n"
        "• One email or phone number per line\n"
        "• Password on the last line\n"
        "• All accounts use the same password\n"
        "• Maximum 30 accounts at once\n"
        "• No proxy will be used (direct connection)\n\n"
        "Send the list now or /cancel to exit.",
        parse_mode='HTML'
    )
    context.user_data['waiting_for_multireg_np'] = True

async def multilogin_np_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    if context.user_data.get('pending_multilogin') or context.user_data.get('waiting_for_multilogin_np'):
        await safe_reply(update, "❌ You already have a pending multiple login. Please complete it first or use /cancel to cancel.")
        return
    await safe_reply(update,
        "🔐 <b>Multiple Login (No Proxy)</b>\n\n"
        "Send the email addresses or phone numbers and password in this format:\n\n"
        "<code>09066772098\n09066772092\n09066772093\n09066772094\nmypassword</code>\n\n"
        "• One email or phone number per line\n"
        "• Password on the last line\n"
        "• All accounts will use the same password\n"
        "• Maximum 30 accounts at once\n"
        "• No proxy will be used (direct connection)\n\n"
        "Send the list now or /cancel to exit.",
        parse_mode='HTML'
    )
    context.user_data['waiting_for_multilogin_np'] = True

# /cancel command handler
async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    
    # Clear any pending operations
    context.user_data.pop('pending_multireg', None)
    context.user_data.pop('waiting_for_multireg', None)
    context.user_data.pop('pending_multilogin', None)
    context.user_data.pop('waiting_for_multilogin', None)
    context.user_data.pop('waiting_for_multireg_np', None)
    context.user_data.pop('waiting_for_multilogin_np', None)
    context.user_data.pop('pending_loginverify', None)
    context.user_data.pop('pending_multiloginverify', None)
    context.user_data.pop('waiting_for_multiloginverify', None)
    context.user_data.pop('waiting_for_staylogin', None)
    context.user_data.pop('pending_otp', None)
    context.user_data.pop('login_entry', None)
    context.user_data.pop('login_password', None)
    
    await safe_reply(update, "✅ All pending operations cancelled.")

# Handle multiple registration input
async def handle_multireg_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    
    text = update.message.text.strip()
    lines = text.split('\n')
    
    if len(lines) < 2:
        await safe_reply(update, "❌ Invalid format. Please send at least one email/mobile and a password.")
        return
    
    # Last line should be the password
    password = lines[-1].strip()
    entries = [line.strip() for line in lines[:-1] if line.strip()]
    
    # Validate entries (email or mobile)
    invalid_entries = []
    valid_entries = []
    entry_types = []  # 'email' or 'mobile'
    
    for entry in entries:
        is_email = '@' in entry and '.' in entry
        is_mobile = entry.isdigit() and entry.startswith('09') and len(entry) == 11
        
        if is_email or is_mobile:
            valid_entries.append(entry)
            entry_types.append('email' if is_email else 'mobile')
        else:
            invalid_entries.append(entry)
    
    if invalid_entries:
        await safe_reply(update,
            f"❌ Invalid entries:\n{', '.join(invalid_entries)}\n\n"
            "All entries must be either:\n"
            "• Email format: example@gmail.com\n"
            "• Mobile format: 09XXXXXXXXX"
        )
        return
    
    # If user initiated the "no-proxy" variant, allow up to 30
    is_no_proxy_flow = context.user_data.get('waiting_for_multireg_np')
    max_allowed = 30 if is_no_proxy_flow else 20
    if len(valid_entries) > max_allowed:
        await safe_reply(update, f"❌ Maximum {max_allowed} accounts allowed at once.")
        return
    
    if not password or len(password) < 6:
        await safe_reply(update, "❌ Password must be at least 6 characters long.")
        return
    
    # Count email vs mobile
    email_count = entry_types.count('email')
    mobile_count = entry_types.count('mobile')
    
    # Start multiple registration
    await safe_reply(update,
        f"📱 <b>Starting Multiple Registration</b>\n\n"
        f"📊 <b>Accounts to register:</b> {len(valid_entries)}\n"
        f"📧 <b>Email accounts:</b> {email_count}\n"
        f"📱 <b>Mobile accounts:</b> {mobile_count}\n"
        f"🔑 <b>Password:</b> <code>{password}</code>\n\n"
        f"⏳ Processing registrations...",
        parse_mode='HTML'
    )
    
    # Store the data for processing; mark as no-proxy if applicable
    context.user_data['pending_multireg'] = {
        'entries': valid_entries,
        'entry_types': entry_types,
        'password': password,
        'results': [],
        'no_proxy': bool(is_no_proxy_flow)
    }
    
    # Clear waiting state
    context.user_data.pop('waiting_for_multireg', None)
    context.user_data.pop('waiting_for_multireg_np', None)
    
    # Start processing
    await process_multireg(update, context)

async def handle_multilogin_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    
    text = update.message.text.strip()
    lines = text.split('\n')
    
    if len(lines) < 2:
        await safe_reply(update, "❌ Invalid format. Please send at least one email/mobile and a password.")
        return
    
    # Last line should be the password
    password = lines[-1].strip()
    entries = [line.strip() for line in lines[:-1] if line.strip()]
    
    # Validate entries (email or mobile)
    invalid_entries = []
    valid_entries = []
    entry_types = []  # 'email' or 'mobile'
    
    for entry in entries:
        is_email = '@' in entry and '.' in entry
        is_mobile = entry.isdigit() and entry.startswith('09') and len(entry) == 11
        
        if is_email or is_mobile:
            valid_entries.append(entry)
            entry_types.append('email' if is_email else 'mobile')
        else:
            invalid_entries.append(entry)
    
    if invalid_entries:
        await safe_reply(update,
            f"❌ Invalid entries:\n{', '.join(invalid_entries)}\n\n"
            "All entries must be either:\n"
            "• Email format: example@gmail.com\n"
            "• Mobile format: 09XXXXXXXXX"
        )
        return
    
    # If user initiated the "no-proxy" variant, allow up to 30
    is_no_proxy_flow = context.user_data.get('waiting_for_multilogin_np')
    max_allowed = 30 if is_no_proxy_flow else 20
    if len(valid_entries) > max_allowed:
        await safe_reply(update, f"❌ Maximum {max_allowed} accounts allowed at once.")
        return
    
    if not password or len(password) < 6:
        await safe_reply(update, "❌ Password must be at least 6 characters long.")
        return
    
    # Count email vs mobile
    email_count = entry_types.count('email')
    mobile_count = entry_types.count('mobile')
    
    # Start multiple login
    await safe_reply(update,
        f"🔐 <b>Starting Multiple Login</b>\n\n"
        f"📊 <b>Accounts to login:</b> {len(valid_entries)}\n"
        f"📧 <b>Email accounts:</b> {email_count}\n"
        f"�� <b>Mobile accounts:</b> {mobile_count}\n"
        f"🔑 <b>Password:</b> <code>{password}</code>\n\n"
        f"⏳ Processing logins...",
        parse_mode='HTML'
    )
    
    # Store the data for processing; mark as no-proxy if applicable
    context.user_data['pending_multilogin'] = {
        'entries': valid_entries,
        'entry_types': entry_types,
        'password': password,
        'results': [],
        'no_proxy': bool(is_no_proxy_flow)
    }
    
    # Clear waiting state
    context.user_data.pop('waiting_for_multilogin', None)
    context.user_data.pop('waiting_for_multilogin_np', None)
    
    # Start processing
    await process_multilogin(update, context)

async def handle_multiloginverify_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    text = update.message.text.strip()
    lines = text.split('\n')
    if len(lines) < 2:
        await safe_reply(update, "❌ Invalid format. Send at least one email/mobile and a password (last line).")
        return
    password = lines[-1].strip()
    entries = [line.strip() for line in lines[:-1] if line.strip()]
    invalid_entries = []
    valid_entries = []
    entry_types = []
    for entry in entries:
        is_email = '@' in entry and '.' in entry
        is_mobile = entry.isdigit() and entry.startswith('09') and len(entry) == 11
        if is_email or is_mobile:
            valid_entries.append(entry)
            entry_types.append('email' if is_email else 'mobile')
        else:
            invalid_entries.append(entry)
    if invalid_entries:
        await safe_reply(update,
            f"❌ Invalid entries:\n{', '.join(invalid_entries)}\n\n"
            "All entries must be either:\n"
            "• Email format: example@gmail.com\n"
            "• Mobile format: 09XXXXXXXXX"
        )
        return
    if len(valid_entries) > 20:
        await safe_reply(update, "❌ Maximum 20 accounts allowed at once.")
        return
    if not password or len(password) < 6:
        await safe_reply(update, "❌ Password must be at least 6 characters long.")
        return
    email_count = entry_types.count('email')
    mobile_count = entry_types.count('mobile')
    await safe_reply(update,
        f"🔐 <b>Starting Multiple Login + OTP Verification</b>\n\n"
        f"📊 <b>Accounts to process:</b> {len(valid_entries)}\n"
        f"📧 <b>Email accounts:</b> {email_count}\n"
        f"📱 <b>Mobile accounts:</b> {mobile_count}\n"
        f"🔑 <b>Password:</b> <code>{password}</code>\n\n"
        f"⏳ Sending OTPs...",
        parse_mode='HTML'
    )
    context.user_data['pending_multiloginverify'] = {
        'entries': valid_entries,
        'entry_types': entry_types,
        'password': password,
        'accounts': []
    }
    context.user_data.pop('waiting_for_multiloginverify', None)
    await process_multiloginverify(update, context)

def _parse_staylogin_duration(cmd_text: str) -> int | None:
    try:
        import re
        m = re.match(r"^/staylogin(\d+)([smhSMH])$", cmd_text.strip())
        if not m:
            return None
        value = int(m.group(1))
        unit = m.group(2).lower()
        if unit == 's':
            return value
        if unit == 'm':
            return value * 60
        if unit == 'h':
            return value * 3600
        return None
    except Exception:
        return None

async def staylogin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    if context.user_data.get('waiting_for_staylogin'):
        await safe_reply(update, "❌ You already opened /staylogin. Send the accounts + password, or use /cancel to exit.")
        return
    # Detect inline duration like /staylogin2m, /staylogin200s, /staylogin2h
    duration_sec = _parse_staylogin_duration(update.message.text.strip())
    if duration_sec is None:
        duration_sec = 0  # 0 = no fixed end (legacy behavior)
    context.user_data['staylogin_duration_sec'] = duration_sec
    msg = (
        "🟢 <b>Stay Login Mode</b>\n\n"
        "Send accounts and password in this format (single or multiple):\n\n"
        "<code>email1@gmail.com\n09123456789\nemail2@gmail.com\n09123456788\nmypassword</code>\n\n"
        "• One email or mobile per line\n"
        "• Password on the last line\n"
        f"• Pings every {STAYLOGIN_INTERVAL_SEC}s to a random page to appear active (pages may repeat)\n"
    )
    if duration_sec > 0:
        msg += f"• Duration: {duration_sec}s (auto-stop and notify on finish)\n\n"
    else:
        msg += "\n"
    msg += "Send the list now or /cancel to exit."
    await safe_reply(update, msg, parse_mode='HTML')
    context.user_data['waiting_for_staylogin'] = True

async def handle_staylogin_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    text = update.message.text.strip()
    lines = text.split('\n')
    if len(lines) < 2:
        await safe_reply(update, "❌ Invalid format. Send at least one email/mobile and a password (last line).")
        return
    password = lines[-1].strip()
    entries = [line.strip() for line in lines[:-1] if line.strip()]
    invalid = []
    valid = []
    for entry in entries:
        is_email = '@' in entry and '.' in entry
        is_mobile = entry.isdigit() and entry.startswith('09') and len(entry) == 11
        if is_email or is_mobile:
            valid.append(entry)
        else:
            invalid.append(entry)
    if invalid:
        await safe_reply(update, f"❌ Invalid entries: {', '.join(invalid)}")
        return
    if not password or len(password) < 6:
        await safe_reply(update, "❌ Password must be at least 6 characters long.")
        return
    # Start staylogin workers per entry
    started = []
    already = []
    duration_sec = int(context.user_data.get('staylogin_duration_sec') or 0)
    for entry in valid:
        if entry in STAYLOGIN_TASKS and not STAYLOGIN_TASKS[entry].done():
            already.append(entry)
            continue
        # Initialize status buffers
        STAYLOGIN_STATUS[entry] = []
        STAYLOGIN_TARGETS[entry] = STAYLOGIN_UPDATE_EVERY_SEC
        # Allocate a dedicated proxy per account for the whole StayLogin run
        try:
            STAYLOGIN_PROXY[entry] = await get_working_proxy_async(max_attempts=5)
        except Exception:
            STAYLOGIN_PROXY[entry] = None
        task = asyncio.create_task(staylogin_worker(entry, password, update.effective_chat.id, total_duration_sec=duration_sec, ping_interval_sec=120))
        STAYLOGIN_TASKS[entry] = task
        started.append(entry)
        await asyncio.sleep(0.05)
    context.user_data.pop('waiting_for_staylogin', None)
    msg = "🟢 StayLogin started.\n"
    if started:
        msg += "✅ Started: " + ", ".join(f"<code>{e}</code>" for e in started) + "\n"
    if already:
        msg += "ℹ️ Already running: " + ", ".join(f"<code>{e}</code>" for e in already) + "\n"
    await safe_reply(update, msg, parse_mode='HTML')

async def staylogin_worker(entry: str, password: str, chat_id: int, total_duration_sec: int = 0, ping_interval_sec: int = 120):
    """Continuously keep one account online: ensure logged in, then ping every minute."""
    try:
        elapsed = 0
        while True:
            try:
                # Reuse cookies if available
                cookies = load_account_session(entry)
                # Use dedicated per-account proxy for the whole run; fallback if missing
                proxy_string = STAYLOGIN_PROXY.get(entry)
                if not proxy_string:
                    proxy_string = await get_working_proxy_async(max_attempts=3)
                    STAYLOGIN_PROXY[entry] = proxy_string
                async with aiohttp.ClientSession() as session:
                    session.fingerprint_headers = generate_unique_fingerprint_headers()
                    if cookies:
                        for key, value in cookies.items():
                            session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
                        # Check if session still valid
                        try:
                            account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                            if ('var user' in account_page) or ('logout' in account_page.lower()) or ('balance' in account_page.lower()):
                                # Session valid; do pings
                                # Visit multiple pages to simulate real activity
                                # Randomly ping one page every ping_interval_sec until cycle ends
                                for _ in range(max(1, ping_interval_sec // 2)):
                                    try:
                                        import random
                                        url = random.choice(STAYLOGIN_URLS)
                                        await make_request(session, url, proxy_string=proxy_string)
                                        try:
                                            STAYLOGIN_STATUS[entry].append(url)
                                        except Exception:
                                            pass
                                        # If we hit account/play, try to parse balance and notify
                                        try:
                                            if "platform/account" in url or "platform/play" in url:
                                                account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                                                user_json_match = re.search(r'var user\s*=\s*({.*?});', account_page, re.DOTALL)
                                                if user_json_match:
                                                    try:
                                                        user_data = json.loads(user_json_match.group(1))
                                                        balance_raw = user_data.get("credits_converted") or user_data.get("credits") or "0.00"
                                                        bal = 0.0
                                                        if isinstance(balance_raw, str):
                                                            try:
                                                                bal = float(str(balance_raw).replace('₱','').replace(',','').strip())
                                                            except Exception:
                                                                bal = 0.0
                                                        else:
                                                            try:
                                                                bal = float(balance_raw)
                                                            except Exception:
                                                                bal = 0.0
                                                        if bal > 0 and not STAYLOGIN_ALERTED.get(entry):
                                                            STAYLOGIN_LAST_BALANCE[entry] = bal
                                                            STAYLOGIN_ALERTED[entry] = True
                                                            try:
                                                                note = f"💸 Balance update\nAccount: <code>{entry}</code>\nBalance: ₱{bal:.2f}"
                                                                await context.bot.send_message(chat_id=chat_id, text=note, parse_mode='HTML')
                                                            except Exception:
                                                                pass
                                                    except Exception:
                                                        pass
                                        except Exception:
                                            pass
                                    except Exception:
                                        pass
                                    await asyncio.sleep(ping_interval_sec)
                                    elapsed += ping_interval_sec
                                    if total_duration_sec and elapsed >= total_duration_sec:
                                        raise asyncio.CancelledError
                                continue
                        except Exception:
                            pass
                    # Not logged in or session invalid -> login
                    login_page = await make_request(session, "https://pisoperya.online/login", proxy_string=proxy_string)
                    token_match = re.search(r'<meta name=\"csrf-token\" content=\"([^\"]+)\"', login_page)
                    if not token_match:
                        await asyncio.sleep(15)
                        continue
                    _token = token_match.group(1)
                    entry_type = 'email' if '@' in entry else 'mobile'
                    data = {
                        '_token': _token,
                        'guid': generate_guid(),
                        'mode': 'email' if entry_type == 'email' else 'mobile',
                        'email': entry if entry_type == 'email' else '',
                        'mobile': entry if entry_type == 'mobile' else '',
                        'password': password,
                    }
                    data = {k: v for k, v in data.items() if v}
                    login_headers = {
                        "content-type": "application/x-www-form-urlencoded",
                        "origin": "https://pisoperya.online",
                        "referer": "https://pisoperya.online/",
                        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                    }
                    login_resp = await make_request(session, "https://pisoperya.online/platform/login", method="POST", data=data, headers=login_headers, proxy_string=proxy_string)
                    if any(s in login_resp.lower() for s in ['logout', 'dashboard', 'balance']):
                        # Save cookies for future reuse
                        cookies_dict = {c.key: c.value for c in session.cookie_jar}
                        save_account_session(entry, cookies_dict)
                    # After login, start random pings at interval
                    try:
                        import random
                        url = random.choice(STAYLOGIN_URLS)
                        await make_request(session, url, proxy_string=proxy_string)
                        STAYLOGIN_STATUS[entry].append(url)
                    except Exception:
                        pass
                    await asyncio.sleep(ping_interval_sec)
                    elapsed += ping_interval_sec
                    # Balance check after first post-login ping
                    try:
                        account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                        user_json_match = re.search(r'var user\s*=\s*({.*?});', account_page, re.DOTALL)
                        if user_json_match:
                            user_data = json.loads(user_json_match.group(1))
                            balance_raw = user_data.get("credits_converted") or user_data.get("credits") or "0.00"
                            bal = 0.0
                            if isinstance(balance_raw, str):
                                try:
                                    bal = float(str(balance_raw).replace('₱','').replace(',','').strip())
                                except Exception:
                                    bal = 0.0
                            else:
                                try:
                                    bal = float(balance_raw)
                                except Exception:
                                    bal = 0.0
                            if bal > 0 and not STAYLOGIN_ALERTED.get(entry):
                                STAYLOGIN_LAST_BALANCE[entry] = bal
                                STAYLOGIN_ALERTED[entry] = True
                                try:
                                    note = f"💸 Balance update\nAccount: <code>{entry}</code>\nBalance: ₱{bal:.2f}"
                                    await context.bot.send_message(chat_id=chat_id, text=note, parse_mode='HTML')
                                except Exception:
                                    pass
                    except Exception:
                        pass
                    if total_duration_sec and elapsed >= total_duration_sec:
                        raise asyncio.CancelledError
                    # Periodic status update
                    try:
                        STAYLOGIN_TARGETS[entry] -= STAYLOGIN_INTERVAL_SEC
                        if STAYLOGIN_TARGETS[entry] <= 0:
                            visited = STAYLOGIN_STATUS.get(entry, [])
                            if visited:
                                unique = []
                                for u in visited:
                                    if u not in unique:
                                        unique.append(u)
                                msg = (
                                    "🟢 StayLogin update\n"
                                    f"Account: <code>{entry}</code>\n"
                                    f"Visited ({len(visited)} hits):\n" +
                                    "\n".join(f"• {u}" for u in unique)
                                )
                                try:
                                    await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode='HTML')
                                except Exception:
                                    pass
                                STAYLOGIN_STATUS[entry] = []
                            STAYLOGIN_TARGETS[entry] = STAYLOGIN_UPDATE_EVERY_SEC
                    except Exception:
                        pass
                    await asyncio.sleep(0)  # loop continues immediately to next step
            except Exception:
                await asyncio.sleep(20)
                continue
    except asyncio.CancelledError:
        # On finish, notify and cleanup
        try:
            msg = f"✅ StayLogin finished for <code>{entry}</code>"
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode='HTML')
        except Exception:
            pass
        stop_staylogin_entry(entry)
        return

def stop_staylogin_entry(entry: str) -> bool:
    """Stop a single StayLogin worker and clean its state. Returns True if stopped."""
    try:
        task = STAYLOGIN_TASKS.get(entry)
        if task and not task.done():
            task.cancel()
        STAYLOGIN_TASKS.pop(entry, None)
        STAYLOGIN_STATUS.pop(entry, None)
        STAYLOGIN_TARGETS.pop(entry, None)
        STAYLOGIN_PROXY.pop(entry, None)
        STAYLOGIN_ALERTED.pop(entry, None)
        return True
    except Exception:
        return False

def stop_staylogin_all() -> int:
    """Stop all StayLogin workers. Returns number of tasks cancelled."""
    count = 0
    for entry, task in list(STAYLOGIN_TASKS.items()):
        try:
            if task and not task.done():
                task.cancel()
            count += 1
        except Exception:
            pass
        STAYLOGIN_TASKS.pop(entry, None)
        STAYLOGIN_STATUS.pop(entry, None)
        STAYLOGIN_TARGETS.pop(entry, None)
        STAYLOGIN_PROXY.pop(entry, None)
        STAYLOGIN_ALERTED.pop(entry, None)
    return count

async def staylogin_stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    parts = update.message.text.strip().split(maxsplit=1)
    if len(parts) != 2:
        await safe_reply(update, "❌ Usage: /stayloginstop <email_or_mobile>")
        return
    entry = parts[1].strip()
    if stop_staylogin_entry(entry):
        await safe_reply(update, f"🛑 StayLogin stopped for <code>{entry}</code>", parse_mode='HTML')
    else:
        await safe_reply(update, f"ℹ️ No active StayLogin found for <code>{entry}</code>", parse_mode='HTML')

async def staylogin_stopall_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    stopped = stop_staylogin_all()
    await safe_reply(update, f"🛑 StayLogin stopped for {stopped} account(s).")

async def process_multiloginverify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = context.user_data.get('pending_multiloginverify')
    if not data:
        return
    entries = data['entries']
    entry_types = data['entry_types']
    password = data['password']
    accounts = data['accounts']
    start_index = len(accounts)
    if start_index >= len(entries):
        # all OTPs sent, ask for codes input
        summary = "📤 <b>Send OTP codes in this format:</b>\n<code>123123\n123123\n...</code>\n\n"
        summary += "• One OTP code per line\n• Same order as the accounts above\n• Use /cancel to cancel"
        await safe_reply(update, summary, parse_mode='HTML')
        return
    entry = entries[start_index]
    entry_type = entry_types[start_index]
    await safe_reply(update, f"🔍 Searching for working proxy for login-verify {start_index+1}/{len(entries)}...")
    proxy_string = await get_working_proxy_async(max_attempts=5)
    if not proxy_string:
        await safe_reply(update, "❌ No working proxies found. Stopping.")
        return
    # show IP
    async with aiohttp.ClientSession() as temp_session:
        temp_session.fingerprint_headers = generate_unique_fingerprint_headers()
        ip_address = await get_public_ip(temp_session, proxy_string)
        visitor_id = compute_visitor_id_from_headers(temp_session.fingerprint_headers)
        await safe_reply(update, f"Visitor ID: {visitor_id} | 🌍 IP: {ip_address}")
    async with TASK_SEMAPHORE:
        async with aiohttp.ClientSession() as session:
            session.fingerprint_headers = generate_unique_fingerprint_headers()
            try:
                # CSRF for login
                login_page = await make_request(session, "https://pisoperya.online/login", proxy_string=proxy_string)
                token_match = re.search(r'<meta name=\"csrf-token\" content=\"([^\"]+)\"', login_page)
                if not token_match:
                    await safe_reply(update, "❌ Could not get CSRF token from login page.")
                    return
                _token = token_match.group(1)
                data_form = {
                    '_token': _token,
                    'guid': generate_guid(),
                    'mode': 'email' if entry_type == 'email' else 'mobile',
                    'email': entry if entry_type == 'email' else '',
                    'mobile': entry if entry_type == 'mobile' else '',
                    'password': password,
                }
                data_form = {k: v for k, v in data_form.items() if v}
                login_headers = {
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                    "content-type": "application/x-www-form-urlencoded",
                    "origin": "https://pisoperya.online",
                    "referer": "https://pisoperya.online/",
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "same-origin",
                    "sec-fetch-user": "?1",
                    "upgrade-insecure-requests": "1",
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
                }
                await make_request(session, "https://pisoperya.online/platform/login", method="POST", data=data_form, headers=login_headers, proxy_string=proxy_string)
                # Verify page
                verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
                token_match = re.search(r'name=\"_token\" value=\"([^\"]+)\"', verify_page)
                if not token_match:
                    await safe_reply(update, "❌ Could not open verify page for OTP. Skipping account.")
                    # push a failed entry marker
                    accounts.append({'entry': entry, 'entry_type': entry_type, 'status': 'failed'})
                else:
                    verify_token = token_match.group(1)
                    cookie_header = "; ".join([f"{c.key}={c.value}" for c in session.cookie_jar])
                    headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                        "Referer": "https://pisoperya.online/platform/verify",
                        "Origin": "https://pisoperya.online",
                        "Content-Type": "application/x-www-form-urlencoded",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                        "Cookie": cookie_header,
                        "X-CSRF-TOKEN": verify_token,
                        "X-Requested-With": "XMLHttpRequest"
                    }
                    data_otp = {'_token': verify_token, 'type': entry_type}
                    async with session.post("https://pisoperya.online/platform/verify/resend", data=data_otp, headers=headers) as resp_otp:
                        _ = await resp_otp.text()
                    accounts.append({
                        'entry': entry,
                        'entry_type': entry_type,
                        'verify_token': verify_token,
                        'cookies': {c.key: c.value for c in session.cookie_jar},
                        'proxy_string': proxy_string
                    })
            except Exception as e:
                await safe_reply(update, f"⚠️ Error during login-verify for {entry}: {e}")
    # proceed to next account
    await asyncio.sleep(0.6)
    await process_multiloginverify(update, context)

async def handle_multiloginverify_otp_codes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    data = context.user_data.get('pending_multiloginverify')
    if not data:
        return False
    text = update.message.text.strip()
    otp_codes = [x.strip() for x in text.split('\n') if x.strip()]
    accounts = data.get('accounts', [])
    if len(otp_codes) != len(accounts) or len(accounts) == 0:
        return False
    await safe_reply(update, f"🔐 Verifying {len(accounts)} OTP codes...")
    verified = 0
    failed = 0
    for i, (account, otp) in enumerate(zip(accounts, otp_codes), 1):
        entry = account.get('entry')
        entry_type_icon = "📧" if account.get('entry_type') == 'email' else "📞"
        await safe_reply(update, f"Verifying OTP {i}/{len(accounts)}\n{entry_type_icon} <code>{entry}</code>", parse_mode='HTML')
        async with TASK_SEMAPHORE:
            async with aiohttp.ClientSession() as session:
                session.fingerprint_headers = generate_unique_fingerprint_headers()
                # restore cookies
                for k, v in account.get('cookies', {}).items():
                    session.cookie_jar.update_cookies({k: v}, response_url=URL("https://pisoperya.online"))
                proxy_string = account.get('proxy_string')
                # fresh token
                verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
                token_match = re.search(r'name=\"_token\" value=\"([^\"]+)\"', verify_page)
                if not token_match:
                    failed += 1
                    await safe_reply(update, "❌ Could not get verification token. Skipping.")
                    continue
                _token = token_match.group(1)
                resp = await make_request(session, "https://pisoperya.online/platform/verify", method="POST", data={'_token': _token, 'pin': otp}, proxy_string=proxy_string)
                if "success" in resp.lower() or "verified" in resp.lower():
                    verified += 1
                    # Persist cookies for the verified account
                    cookies_dict = {c.key: c.value for c in session.cookie_jar}
                    save_account_session(entry, cookies_dict)
                else:
                    failed += 1
        await asyncio.sleep(0.5)
    await safe_reply(update, f"🎉 Done. Verified: {verified}, Failed: {failed}")
    context.user_data['pending_multiloginverify'] = None
    return True

# Process multiple registrations
async def process_multireg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    multireg_data = context.user_data.get('pending_multireg')
    if not multireg_data:
        return
    
    current_index = multireg_data.get('current_index', 0)
    entries = multireg_data['entries']
    entry_types = multireg_data['entry_types']
    password = multireg_data['password']
    
    if current_index >= len(entries):
        # All registrations completed, show summary
        await show_multireg_summary(update, context)
        return
    
    entry = entries[current_index]
    entry_type = entry_types[current_index]
    
    # Determine proxy behavior based on flow flag
    use_proxy = not multireg_data.get('no_proxy', False)
    proxy_string = None
    if use_proxy:
        await safe_reply(update, f"🔍 Searching for working proxy for account {current_index + 1}/{len(entries)}...")
        proxy_string = await get_working_proxy_async(max_attempts=5)
        if not proxy_string:
            await safe_reply(update, "❌ No working proxies found. All proxies are either used or not responding.")
            return
    
    # Get IP and show concise line
    async with aiohttp.ClientSession() as temp_session:
        temp_session.fingerprint_headers = generate_unique_fingerprint_headers()
        ip_address = await get_public_ip(temp_session, proxy_string)
        visitor_id = compute_visitor_id_from_headers(temp_session.fingerprint_headers)
        ip_label = "Proxy IP" if use_proxy else "Direct IP"
        await safe_reply(update, f"Visitor ID: {visitor_id} | 🌍 {ip_label}: {ip_address}")
        if ip_address and ip_address != "Unknown":
            USED_IPS.add(ip_address)
            save_used_ips()
    
    # Register this account
    async with TASK_SEMAPHORE:
        async with aiohttp.ClientSession() as session:
            session.fingerprint_headers = generate_unique_fingerprint_headers()
            try:
                # Get registration page
                register_page = await make_request(session, "https://pisoperya.online/r/C-458C26EB", proxy_string=proxy_string)
                token_match = re.search(r'<meta name="csrf-token" content="([^"]+)"', register_page)
                if not token_match:
                    multireg_data['results'].append({
                        'entry': entry,
                        'entry_type': entry_type,
                        'status': 'failed',
                        'error': 'Could not get CSRF token'
                    })
                    multireg_data['current_index'] = current_index + 1
                    await process_multireg(update, context)
                    return

                _token = token_match.group(1)
                guid = generate_guid()
                name = generate_random_name()

                data = {
                    "_token": _token,
                    "guid": guid,
                    "name": name,
                    "password": password,
                    "password_confirmation": password,
                    "terms": "true",
                    "is_mobile": "1" if entry_type == 'mobile' else "0"
                }
                if entry_type == 'email':
                    data["email"] = entry
                else:
                    data["mobile"] = entry

                # Submit registration
                register_url = "https://pisoperya.online/r/C-458C26EB"
                response_text = await make_request(session, register_url, method="POST", data=data, proxy_string=proxy_string)

                # Debug: Log response for troubleshooting
                print(f"Registration response for {entry}: {response_text[:200]}...")

                # Check for already used email or mobile - be more specific
                if any(x in response_text.lower() for x in ["already taken", "already registered", "in use", "exists", "has already been taken", "is already taken"]):
                    multireg_data['results'].append({
                        'entry': entry,
                        'entry_type': entry_type,
                        'status': 'failed',
                        'error': f"{'Email' if entry_type == 'email' else 'Phone number'} already registered"
                    })
                elif "success" in response_text.lower() or "user" in response_text.lower() or "verify" in response_text.lower() or "otp" in response_text.lower() or "csrf-token" in response_text.lower() or "register" not in response_text.lower():
                    # Get verification page (use correct verify URL, not the referral page)
                    verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
                    token_match = re.search(r'name=\"_token\" value=\"([^\"]+)\"', verify_page)
                    if token_match:
                        verify_token = token_match.group(1)
                        cookie_header = "; ".join([f"{c.key}={c.value}" for c in session.cookie_jar])
                        headers = {
                            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                            "Referer": "https://pisoperya.online/platform/verify",
                            "Origin": "https://pisoperya.online",
                            "Content-Type": "application/x-www-form-urlencoded",
                            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                            "Cookie": cookie_header,
                            "X-CSRF-TOKEN": verify_token,
                            "X-Requested-With": "XMLHttpRequest"
                        }
                        await make_request(session, "https://pisoperya.online/platform/verify", headers=headers, proxy_string=proxy_string)
                        data_otp = {
                            '_token': verify_token,
                            'type': entry_type
                        }
                        async with session.post("https://pisoperya.online/platform/verify/resend", data=data_otp, headers=headers) as resp_otp:
                            if "success" in (await resp_otp.text()).lower() or resp_otp.status in [200, 302]:
                                multireg_data['results'].append({
                                    'entry': entry,
                                    'entry_type': entry_type,
                                    'name': name,
                                    'password': password,
                                    'status': 'pending_otp',
                                    'verify_token': verify_token,
                                    'cookie_header': cookie_header,
                                    'cookies': {c.key: c.value for c in session.cookie_jar},
                                    'proxy_string': proxy_string
                                })
                            else:
                                multireg_data['results'].append({
                                    'entry': entry,
                                    'entry_type': entry_type,
                                    'status': 'failed',
                                    'error': 'OTP request failed'
                                })
                    else:
                        multireg_data['results'].append({
                            'entry': entry,
                            'entry_type': entry_type,
                            'status': 'failed',
                            'error': 'Could not get verification token'
                        })
                else:
                    multireg_data['results'].append({
                        'entry': entry,
                        'entry_type': entry_type,
                        'status': 'failed',
                        'error': 'Registration failed'
                    })
            except Exception as e:
                multireg_data['results'].append({
                    'entry': entry,
                    'entry_type': entry_type,
                    'status': 'failed',
                    'error': str(e)
                })
    
    # Move to next account
    multireg_data['current_index'] = current_index + 1
    await process_multireg(update, context)

# Show multiple registration summary
async def show_multireg_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    multireg_data = context.user_data.get('pending_multireg')
    if not multireg_data:
        return
    
    results = multireg_data['results']
    pending_otp = [r for r in results if r['status'] == 'pending_otp']
    failed = [r for r in results if r['status'] == 'failed']
    
    summary = f"📊 <b>Multiple Registration Summary</b>\n\n"
    summary += f"✅ <b>Successfully registered:</b> {len(pending_otp)}\n"
    summary += f"❌ <b>Failed:</b> {len(failed)}\n\n"
    
    if failed:
        summary += "❌ <b>Failed registrations:</b>\n"
        for result in failed:
            entry_type_icon = "📧" if result['entry_type'] == 'email' else "📞"
            summary += f"• {entry_type_icon} <code>{result['entry']}</code> - {result['error']}\n"
        summary += "\n"
    
    if pending_otp:
        summary += "📱 <b>Accounts pending OTP:</b>\n"
        for i, result in enumerate(pending_otp, 1):
            entry_type_icon = "📧" if result['entry_type'] == 'email' else "📞"
            summary += f"{i}. {entry_type_icon} <code>{result['entry']}</code> - {result['name']}\n"
        summary += f"\n🔑 <b>Password:</b> <code>{multireg_data['password']}</code>\n\n"
        summary += "📤 <b>Send OTP codes in this format:</b>\n"
        summary += "<code>123123\n123123\n123123\n123123\n123123</code>\n\n"
        summary += "• One OTP code per line\n"
        summary += "• Same order as the accounts above\n"
        summary += "• Use /cancel to cancel"
        
        # Store pending OTP data
        context.user_data['pending_multireg_otp'] = {
            'accounts': pending_otp,
            'password': multireg_data['password']
        }
    else:
        summary += "❌ No accounts were successfully registered."
    
    await safe_reply(update, summary, parse_mode='HTML')
    
    # Clear multireg data
    context.user_data.pop('pending_multireg', None)

# Handle multiple OTP verification
async def handle_multireg_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    
    otp_data = context.user_data.get('pending_multireg_otp')
    if not otp_data:
        await safe_reply(update, "❌ No pending multiple OTP verification.")
        return
    
    text = update.message.text.strip()
    otp_codes = [code.strip() for code in text.split('\n') if code.strip()]
    accounts = otp_data['accounts']
    
    if len(otp_codes) != len(accounts):
        await safe_reply(update,
            f"❌ Number of OTP codes ({len(otp_codes)}) doesn't match number of accounts ({len(accounts)}).\n"
            f"Please send exactly {len(accounts)} OTP codes, one per line."
        )
        return
    
    await safe_reply(update,
        f"🔐 <b>Verifying {len(accounts)} OTP codes...</b>",
        parse_mode='HTML'
    )
    
    verified_accounts = []
    failed_accounts = []
    
    for i, (account, otp_code) in enumerate(zip(accounts, otp_codes)):
        entry_type_icon = "📧" if account['entry_type'] == 'email' else "📞"
        entry_type_text = "Email" if account['entry_type'] == 'email' else "Phone"
        await safe_reply(update,
            f"🔐 <b>Verifying OTP {i+1}/{len(accounts)}</b>\n"
            f"{entry_type_icon} <b>{entry_type_text}:</b> <code>{account['entry']}</code>",
            parse_mode='HTML'
        )
        await asyncio.sleep(0.6)
        
        async with TASK_SEMAPHORE:
            async with aiohttp.ClientSession() as session:
                session.fingerprint_headers = generate_unique_fingerprint_headers()
                try:
                    # Restore cookies
                    for key, value in account['cookies'].items():
                        session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
                
                    # Get proxy from account data
                    proxy_string = account.get('proxy_string')
                
                    # Get verify page
                    verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
                    token_match = re.search(r'name="_token" value="([^"]+)"', verify_page)
                    if not token_match:
                        failed_accounts.append({
                            'entry': account['entry'],
                            'entry_type': account['entry_type'],
                            'error': 'Could not get verification token'
                        })
                        continue
                
                    _token = token_match.group(1)
                    data = {
                        '_token': _token,
                        'pin': otp_code
                    }
                    resp = await make_request(session, "https://pisoperya.online/platform/verify", method="POST", data=data, proxy_string=proxy_string)
                    # After submitting OTP, confirm by visiting account page (more reliable)
                    account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                    is_verified = (
                        ("success" in resp.lower() or "verified" in resp.lower()) or
                        ("var user" in account_page) or
                        ("logout" in account_page.lower()) or
                        ("balance" in account_page.lower())
                    )
                    if is_verified:
                        verified_accounts.append({
                            'entry': account['entry'],
                            'entry_type': account['entry_type'],
                            'name': account['name'],
                            'password': account['password']
                        })
                        # Persist cookies so this newly registered account stays logged in
                        cookies_dict = {c.key: c.value for c in session.cookie_jar}
                        save_account_session(account['entry'], cookies_dict)
                    else:
                        failed_accounts.append({
                            'entry': account['entry'],
                            'entry_type': account['entry_type'],
                            'error': 'Invalid OTP or verification not completed'
                        })
                except Exception as e:
                    failed_accounts.append({
                        'entry': account['entry'],
                        'entry_type': account['entry_type'],
                        'error': str(e)
                    })
    
    # Show final results
    final_summary = f"🎉 <b>Multiple Registration Complete!</b>\n\n"
    final_summary += f"✅ <b>Successfully verified:</b> {len(verified_accounts)}\n"
    final_summary += f"❌ <b>Failed:</b> {len(failed_accounts)}\n\n"
    
    if verified_accounts:
        final_summary += "📱 <b>Successfully registered accounts:</b>\n"
        for i, account in enumerate(verified_accounts, 1):
            entry_type_icon = "📧" if account['entry_type'] == 'email' else "📞"
            final_summary += f"{i}. {entry_type_icon} <code>{account['entry']}</code> - {account['name']}\n"
        final_summary += f"\n🔑 <b>Password:</b> <code>{otp_data['password']}</code>\n\n"
        final_summary += "✅ <b>All accounts are ready to use!</b>"
    
    if failed_accounts:
        final_summary += "\n\n❌ <b>Failed accounts:</b>\n"
        for account in failed_accounts:
            entry_type_icon = "📧" if account['entry_type'] == 'email' else "📞"
            final_summary += f"• {entry_type_icon} <code>{account['entry']}</code> - {account['error']}\n"
    
    await safe_reply(update, final_summary, parse_mode='HTML')
    
    # Clear OTP data
    context.user_data.pop('pending_multireg_otp', None)

# Main message handler: handle OTP or ignore
async def main_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    
    # Handle pending OTP for single registration
    if context.user_data.get('pending_otp'):
        await handle_otp(update, context)
        return
    
    # Handle pending OTP for login verification
    handled = await handle_loginverify_otp(update, context)
    if handled:
        return

    # Handle pending OTP for multiple registration
    if context.user_data.get('pending_multireg_otp'):
        await handle_multireg_otp(update, context)
        return
    
    # If we have a prepared multiloginverify accounts list, interpret a multi-line message as OTP codes
    handled_multi_loginverify = await handle_multiloginverify_otp_codes(update, context)
    if handled_multi_loginverify:
        return

    # Handle waiting for multiple registration input
    if context.user_data.get('waiting_for_multireg'):
        await handle_multireg_input(update, context)
        return
    if context.user_data.get('waiting_for_multireg_np'):
        await handle_multireg_input(update, context)
        return
    
    # Handle waiting for multiple login input
    if context.user_data.get('waiting_for_multilogin'):
        await handle_multilogin_input(update, context)
        return
    if context.user_data.get('waiting_for_multilogin_np'):
        await handle_multilogin_input(update, context)
        return
    if context.user_data.get('waiting_for_multiloginverify'):
        await handle_multiloginverify_input(update, context)
        return
    if context.user_data.get('waiting_for_staylogin'):
        await handle_staylogin_input(update, context)
        return
    
    # Handle commands
    if text.startswith('/login'):
        parts = text.split()
        if len(parts) == 3:
            context.user_data['login_entry'] = parts[1]
            context.user_data['login_password'] = parts[2]
            await login_command(update, context)
        else:
            await safe_reply(update, "❌ Usage: /login email_or_mobile password\nExample: /login myemail@gmail.com mypassword")
        return
    if text.startswith('/loginverify'):
        parts = text.split()
        if len(parts) == 3:
            context.user_data['loginverify_entry'] = parts[1]
            context.user_data['loginverify_password'] = parts[2]
            await loginverify_command(update, context)
        else:
            await safe_reply(update, "❌ Usage: /loginverify email_or_mobile password\nExample: /loginverify myemail@gmail.com mypassword")
        return
    if text.startswith('/reg'):
        parts = text.split()
        if len(parts) == 3:
            await reg_command(update, context)
        else:
            await safe_reply(update, "❌ Usage: /reg email_or_mobile password\nExample: /reg myemail@gmail.com mypassword")
        return
    if text.startswith('/start'):
        await start_command(update, context)
        return
    if text.startswith('/help'):
        await help_command(update, context)
        return
    if text.startswith('/about'):
        await about_command(update, context)
        return
    if text.startswith('/adduser'):
        await adduser_command(update, context)
        return
    if text.startswith('/removeuser'):
        await removeuser_command(update, context)
        return
    if text.startswith('/listusers'):
        await listusers_command(update, context)
        return
    if text.startswith('/message'):
        await message_command(update, context)
        return
    if text.startswith('/staylogininterval'):
        parts = text.split()
        if len(parts) == 2 and parts[1].isdigit():
            new_val = max(20, int(parts[1]))
            global STAYLOGIN_INTERVAL_SEC
            STAYLOGIN_INTERVAL_SEC = new_val
            await safe_reply(update, f"✅ StayLogin interval set to {STAYLOGIN_INTERVAL_SEC} seconds. New cycles will use this value.")
        else:
            await safe_reply(update, "❌ Usage: /staylogininterval <seconds> (min 20)")
        return
    if text.startswith('/staylogin'):
        await staylogin_command(update, context)
        return
    # Prefer no-proxy variants before generic ones to avoid prefix collisions
    if text.startswith('/multiregnp') or text.startswith('/multireg_np'):
        await multireg_np_command(update, context)
        return
    if text.startswith('/multiloginnp') or text.startswith('/multilogin_np'):
        await multilogin_np_command(update, context)
        return
    if text.startswith('/multireg'):
        await multireg_command(update, context)
        return
    if text.startswith('/multilogin'):
        await multilogin_command(update, context)
        return
    if text.startswith('/stayloginstopall'):
        await staylogin_stopall_command(update, context)
        return
    if text.startswith('/stayloginstop'):
        await staylogin_stop_command(update, context)
        return
    if text.startswith('/multiloginverify'):
        await multiloginverify_command(update, context)
        return
    if text.startswith('/cancel'):
        await cancel_command(update, context)
        return
        await safe_reply(update, "❗ Unknown command. Use /help for instructions.")

async def login_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    entry = context.user_data.pop('login_entry', None)
    password = context.user_data.pop('login_password', None)
    if entry is None or password is None:
        await safe_reply(update,
            "❌ Usage: /login email_or_mobile password\nExample: /login myemail@gmail.com mypassword"
        )
        return
    
    # Get working proxy (one that returns a valid IP address)
    await safe_reply(update, "🔍 Searching for working proxy...")
    proxy_string = await get_working_proxy_async(max_attempts=5)
    if not proxy_string:
        await safe_reply(update, "❌ No working proxies found. All proxies are either used or not responding.")
        return
    
    # Get IP and show concise line
    async with aiohttp.ClientSession() as temp_session:
        temp_session.fingerprint_headers = generate_unique_fingerprint_headers()
        ip_address = await get_public_ip(temp_session, proxy_string)
        visitor_id = compute_visitor_id_from_headers(temp_session.fingerprint_headers)
        await safe_reply(update, f"Visitor ID: {visitor_id} | 🌍 IP: {ip_address}")
    
    await safe_reply(update, "💬 Attempting to log in...")
    async with TASK_SEMAPHORE:
        async with aiohttp.ClientSession() as session:
            session.fingerprint_headers = generate_unique_fingerprint_headers()
            try:
                # Try to reuse a stored session to avoid re-login and prevent expiration
                restored_cookies = load_account_session(entry)
                if restored_cookies:
                    for key, value in restored_cookies.items():
                        session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
                    # Validate by visiting account page
                    account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                    if 'var user' in account_page or 'logout' in account_page.lower() or 'dashboard' in account_page.lower():
                        user_json_match = re.search(r'var user\s*=\s*({.*?});', account_page, re.DOTALL)
                        if user_json_match:
                            try:
                                user_data = json.loads(user_json_match.group(1))
                                name = user_data.get("name", "Unknown")
                                balance = user_data.get("credits_converted") or user_data.get("credits") or "0.00"
                            except Exception:
                                name = 'Unknown'
                                balance = '0.00'
                        else:
                            name = 'Unknown'
                            balance = '0.00'
                        await safe_reply(update,
                            f"✅ <b>LOGGED IN (session)</b>\n\n"
                            f"👤 <b>Name:</b> <code>{name}</code>\n"
                            f"{'📧 <b>Email:</b>' if '@' in entry else '📱 <b>Mobile:</b>'} <code>{entry}</code>\n"
                            f"🧾 <b>BALANCE:</b> <code>₱{balance}</code>",
                            parse_mode='HTML'
                        )
                        return

                # 1. Get login page to get CSRF token
                login_page = await make_request(session, "https://pisoperya.online/login", proxy_string=proxy_string)
                token_match = re.search(r'<meta name=\"csrf-token\" content=\"([^\"]+)\"', login_page)
                if not token_match:
                    await safe_reply(update, "❌ Could not get CSRF token from login page.")
                    return
                _token = token_match.group(1)
                print(f"CSRF token: {_token}")

                # Prepare login data to match browser
                data = {
                    '_token': _token,
                    'guid': generate_guid(),
                    'mode': 'email' if '@' in entry else 'mobile',
                    'email': entry if '@' in entry else '',
                    'mobile': entry if entry.isdigit() else '',
                    'password': password,
                }
                data = {k: v for k, v in data.items() if v}

                login_headers = {
                "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "accept-language": "en-US,en;q=0.9",
                "cache-control": "max-age=0",
                "content-type": "application/x-www-form-urlencoded",
                "origin": "https://pisoperya.online",
                "referer": "https://pisoperya.online/",
                "sec-ch-ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "same-origin",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
                }
                login_resp = await make_request(session, "https://pisoperya.online/platform/login", method="POST", data=data, headers=login_headers, proxy_string=proxy_string)

                # Debug: Log response for troubleshooting
                print(f"Login response for {entry}: {login_resp[:500]}...")
                print(f"Response length: {len(login_resp)}")
                print(f"Contains 'logout': {'logout' in login_resp.lower()}")
                print(f"Contains 'dashboard': {'dashboard' in login_resp.lower()}")
                print(f"Contains 'balance': {'balance' in login_resp.lower()}")
                print("---")

                # Check for successful login - try multiple indicators
                login_success = False
                success_keywords = ['logout', 'dashboard', 'balance', 'account', 'welcome', 'profile', 'user', 'home', 'main']
                failure_keywords = ['login', 'signin', 'invalid', 'wrong', 'incorrect', 'failed']

                if any(keyword in login_resp.lower() for keyword in success_keywords):
                    login_success = True
                    print(f"Login success detected by keyword: {[k for k in success_keywords if k in login_resp.lower()]}")
                elif not any(keyword in login_resp.lower() for keyword in failure_keywords):
                    # If login page keywords are not present, it might be successful
                    login_success = True
                    print("Login success detected by absence of failure keywords")

                print(f"Login success: {login_success}")

                if login_success:
                    # Get name and balance from account page
                    account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                    print(f"Account page response: {account_page[:500]}...")
                    user_json_match = re.search(r'var user\s*=\s*({.*?});', account_page, re.DOTALL)
                    if user_json_match:
                        user_json_str = user_json_match.group(1)
                        print(f"User JSON found: {user_json_str}")
                        try:
                            user_data = json.loads(user_json_str)
                            name = user_data.get("name", "Unknown")
                            balance = user_data.get("credits_converted") or user_data.get("credits") or "0.00"
                            print(f"Parsed name: {name}, balance: {balance}")
                        except Exception as e:
                            print(f"Error parsing user JSON: {e}")
                            name = 'Unknown'
                            balance = '0.00'
                    else:
                        print("No user JSON found in account page")
                        name = 'Unknown'
                        balance = '0.00'
                    await update.message.reply_text(
                        f"✅ <b>SUCCESSFULLY LOGGED IN</b>\n\n"
                        f"👤 <b>Name:</b> <code>{name}</code>\n"
                        f"{'📧 <b>Email:</b>' if '@' in entry else '📱 <b>Mobile:</b>'} <code>{entry}</code>\n"
                        f"🧾 <b>BALANCE:</b> <code>₱{balance}</code>\n"
                        f"🌍 <b>IP Address:</b> <code>{ip_address}</code>",
                        parse_mode='HTML'
                    )
                    # Save cookies persistently after successful login
                    cookies_dict = {c.key: c.value for c in session.cookie_jar}
                    save_account_session(entry, cookies_dict)
                else:
                    if any(err in login_resp.lower() for err in ["invalid", "wrong password", "incorrect", "credentials"]):
                        await safe_reply(update, "❌ Wrong password or credentials.")
                    else:
                        await safe_reply(update, f"❌ Login failed. Please check your credentials.\n\nDebug info: Response contains '{login_resp[:200]}'...")
            except Exception as e:
                await safe_reply(update, f"❌ Error during login: {e}")

async def loginverify_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    parts = update.message.text.strip().split()
    if len(parts) != 3:
        await safe_reply(update, "❌ Usage: /loginverify email_or_mobile password\nExample: /loginverify myemail@gmail.com mypassword")
        return
    _, entry, password = parts
    await safe_reply(update, "🔍 Searching for working proxy...")
    proxy_string = await get_working_proxy_async(max_attempts=5)
    if not proxy_string:
        await safe_reply(update, "❌ No working proxies found. All proxies are either used or not responding.")
        return
    async with aiohttp.ClientSession() as temp_session:
        temp_session.fingerprint_headers = generate_unique_fingerprint_headers()
        ip_address = await get_public_ip(temp_session, proxy_string)
        visitor_id = compute_visitor_id_from_headers(temp_session.fingerprint_headers)
        await safe_reply(update, f"Visitor ID: {visitor_id} | 🌍 IP: {ip_address}")
    await safe_reply(update, "💬 Attempting login + OTP verification mode...")
    async with TASK_SEMAPHORE:
        async with aiohttp.ClientSession() as session:
            session.fingerprint_headers = generate_unique_fingerprint_headers()
            try:
                # Reuse existing session if still valid, to avoid relogin and OTP
                restored_cookies = load_account_session(entry)
                if restored_cookies:
                    for key, value in restored_cookies.items():
                        session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
                    account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                    if 'var user' in account_page or 'logout' in account_page.lower() or 'dashboard' in account_page.lower():
                        await safe_reply(update, "✅ Already logged in (existing session). No OTP needed.")
                        return
                # Get login page and CSRF
                login_page = await make_request(session, "https://pisoperya.online/login", proxy_string=proxy_string)
                token_match = re.search(r'<meta name=\"csrf-token\" content=\"([^\"]+)\"', login_page)
                if not token_match:
                    await safe_reply(update, "❌ Could not get CSRF token from login page.")
                    return
                _token = token_match.group(1)
                data = {
                    '_token': _token,
                    'guid': generate_guid(),
                    'mode': 'email' if '@' in entry else 'mobile',
                    'email': entry if '@' in entry else '',
                    'mobile': entry if entry.isdigit() else '',
                    'password': password,
                }
                data = {k: v for k, v in data.items() if v}
                login_headers = {
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                    "content-type": "application/x-www-form-urlencoded",
                    "origin": "https://pisoperya.online",
                    "referer": "https://pisoperya.online/",
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "same-origin",
                    "sec-fetch-user": "?1",
                    "upgrade-insecure-requests": "1",
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
                }
                login_resp = await make_request(session, "https://pisoperya.online/platform/login", method="POST", data=data, headers=login_headers, proxy_string=proxy_string)
                # After login attempt, go to verify page to check if OTP required
                verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
                token_match = re.search(r'name=\"_token\" value=\"([^\"]+)\"', verify_page)
                if not token_match:
                    await safe_reply(update, "❌ Could not open verify page for OTP. Credentials might be wrong or account doesn’t need OTP.")
                    return
                verify_token = token_match.group(1)
                cookie_header = "; ".join([f"{c.key}={c.value}" for c in session.cookie_jar])
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                    "Referer": "https://pisoperya.online/platform/verify",
                    "Origin": "https://pisoperya.online",
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                    "Cookie": cookie_header,
                    "X-CSRF-TOKEN": verify_token,
                    "X-Requested-With": "XMLHttpRequest"
                }
                # Trigger resend to ensure OTP sent
                data_otp = {
                    '_token': verify_token,
                    'type': 'email' if '@' in entry else 'mobile'
                }
                async with session.post("https://pisoperya.online/platform/verify/resend", data=data_otp, headers=headers) as resp_otp:
                    resp_text = await resp_otp.text()
                    if "success" in resp_text.lower() or resp_otp.status in [200, 302]:
                        await safe_reply(update, "✅ OTP sent. Please reply with the OTP code here to verify your login.")
                    else:
                        await safe_reply(update, "⚠️ Could not confirm OTP was sent. Please check your email or SMS for a code anyway.")
                # Save pending login-OTP context
                cookies_dict = {c.key: c.value for c in session.cookie_jar}
                context.user_data['pending_loginverify'] = {
                    'entry': entry,
                    'password': password,
                    'verify_token': verify_token,
                    'cookie_header': cookie_header,
                    'cookies': cookies_dict,
                    'proxy_string': proxy_string
                }
            except Exception as e:
                await safe_reply(update, f"❌ Error starting login verification: {e}")

async def handle_loginverify_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pending = context.user_data.get('pending_loginverify')
    if not pending:
        return False
    otp = update.message.text.strip()
    async with aiohttp.ClientSession() as session:
        session.fingerprint_headers = generate_unique_fingerprint_headers()
        # Restore cookies
        for key, value in pending.get('cookies', {}).items():
            session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
        proxy_string = pending.get('proxy_string')
        # Fetch fresh token
        verify_page = await make_request(session, "https://pisoperya.online/platform/verify", proxy_string=proxy_string)
        token_match = re.search(r'name=\"_token\" value=\"([^\"]+)\"', verify_page)
        if not token_match:
            await safe_reply(update, "❌ Could not get verification token. Please try again.")
            return True
        _token = token_match.group(1)
        data = {'_token': _token, 'pin': otp}
        resp = await make_request(session, "https://pisoperya.online/platform/verify", method="POST", data=data, proxy_string=proxy_string)
        # Confirm via account page to avoid false positives
        account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
        if ("success" in resp.lower() or "verified" in resp.lower() or
            'var user' in account_page or 'logout' in account_page.lower() or 'balance' in account_page.lower()):
            # Persist cookies so the session remains logged in
            cookies_dict = {c.key: c.value for c in session.cookie_jar}
            save_account_session(pending.get('entry'), cookies_dict)
            await safe_reply(update, "✅ Login verified! You are now logged in.")
            context.user_data['pending_loginverify'] = None
        else:
            await safe_reply(update, "❌ Invalid OTP. Please try again.")
    return True

async def process_multilogin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await check_authorization(update):
        return
    
    multilogin_data = context.user_data.get('pending_multilogin')
    if not multilogin_data:
        await safe_reply(update, "❌ No pending multilogin found.")
        return
    
    entries = multilogin_data.get('entries', [])
    entry_types = multilogin_data.get('entry_types', [])
    password = multilogin_data.get('password', '')
    results = multilogin_data.get('results', [])
    
    if not entries:
        await safe_reply(update, "❌ No entries found for multilogin.")
        return
    
    # Process each entry with concurrency guard
    for i, entry in enumerate(entries):
        try:
            # Determine proxy behavior based on flow flag
            use_proxy = not multilogin_data.get('no_proxy', False)
            proxy_string = None
            if use_proxy:
                await safe_reply(update, f"🔍 Searching for working proxy for login {i+1}/{len(entries)}...")
                proxy_string = await get_working_proxy_async(max_attempts=5)
                if not proxy_string:
                    await safe_reply(update, "❌ No working proxies found. All proxies are either used or not responding.")
                    return
            
            # Get IP and show concise line
            async with aiohttp.ClientSession() as temp_session:
                temp_session.fingerprint_headers = generate_unique_fingerprint_headers()
                ip_address = await get_public_ip(temp_session, proxy_string)
                visitor_id = compute_visitor_id_from_headers(temp_session.fingerprint_headers)
                ip_label = "Proxy IP" if use_proxy else "Direct IP"
                await safe_reply(update, f"Visitor ID: {visitor_id} | 🌍 {ip_label}: {ip_address}")
                if ip_address and ip_address != "Unknown":
                    USED_IPS.add(ip_address)
                    save_used_ips()
            
            async with TASK_SEMAPHORE:
                async with aiohttp.ClientSession() as session:
                    session.fingerprint_headers = generate_unique_fingerprint_headers()
                    # Try reuse existing session cookies first to avoid re-login
                    restored_cookies = load_account_session(entry)
                    if restored_cookies:
                        for key, value in restored_cookies.items():
                            session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
                        # Validate account session directly
                        try:
                            account_page_pre = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                            if 'var user' in account_page_pre or 'logout' in account_page_pre.lower() or 'dashboard' in account_page_pre.lower():
                                user_json_match = re.search(r'var user\s*=\s*({.*?});', account_page_pre, re.DOTALL)
                                if user_json_match:
                                    try:
                                        user_data = json.loads(user_json_match.group(1))
                                        name = user_data.get("name", "Unknown")
                                        balance = user_data.get("credits_converted") or user_data.get("credits") or "0.00"
                                    except Exception:
                                        name = 'Unknown'
                                        balance = '0.00'
                                else:
                                    name = 'Unknown'
                                    balance = '0.00'
                                results.append({
                                    'entry': entry,
                                    'status': 'success',
                                    'name': name,
                                    'balance': balance,
                                    'ip_address': ip_address
                                })
                                # Skip active login since session is valid
                                continue
                        except Exception:
                            pass
                    # 1. Get login page to get CSRF token
                    login_page = await make_request(session, "https://pisoperya.online/login", proxy_string=proxy_string)
                    token_match = re.search(r'<meta name=\"csrf-token\" content=\"([^\"]+)\"', login_page)
                    if not token_match:
                        results.append({
                            'entry': entry,
                            'status': 'failed',
                            'error': 'Could not get CSRF token'
                        })
                        continue
                    _token = token_match.group(1)

                    # Get entry type safely
                    entry_type = 'mobile'  # default
                    try:
                        if i < len(entry_types) and entry_types[i]:
                            entry_type = entry_types[i]
                        else:
                            entry_type = 'email' if '@' in entry else 'mobile'
                    except (IndexError, TypeError):
                        entry_type = 'email' if '@' in entry else 'mobile'

                    # Prepare login data
                    data = {
                        '_token': _token,
                        'guid': generate_guid(),
                        'mode': 'email' if entry_type == 'email' else 'mobile',
                        'email': entry if entry_type == 'email' else '',
                        'mobile': entry if entry_type == 'mobile' else '',
                        'password': password,
                    }
                    data = {k: v for k, v in data.items() if v}

                    login_headers = {
                        "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                        "accept-language": "en-US,en;q=0.9",
                        "cache-control": "max-age=0",
                        "content-type": "application/x-www-form-urlencoded",
                        "origin": "https://pisoperya.online",
                        "referer": "https://pisoperya.online/",
                        "sec-ch-ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
                        "sec-ch-ua-mobile": "?0",
                        "sec-ch-ua-platform": '"Windows"',
                        "sec-fetch-dest": "document",
                        "sec-fetch-mode": "navigate",
                        "sec-fetch-site": "same-origin",
                        "sec-fetch-user": "?1",
                        "upgrade-insecure-requests": "1",
                        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36"
                    }

                    login_resp = await make_request(session, "https://pisoperya.online/platform/login", method="POST", data=data, headers=login_headers, proxy_string=proxy_string)

                    if 'logout' in login_resp.lower() or 'dashboard' in login_resp.lower() or 'balance' in login_resp.lower():
                        # Get name and balance from account page
                        account_page = await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                        user_json_match = re.search(r'var user\s*=\s*({.*?});', account_page, re.DOTALL)
                        if user_json_match:
                            user_json_str = user_json_match.group(1)
                            try:
                                user_data = json.loads(user_json_str)
                                name = user_data.get("name", "Unknown")
                                balance = user_data.get("credits_converted") or user_data.get("credits") or "0.00"
                            except Exception:
                                name = 'Unknown'
                                balance = '0.00'
                        else:
                            name = 'Unknown'
                            balance = '0.00'
                        results.append({
                            'entry': entry,
                            'status': 'success',
                            'name': name,
                            'balance': balance,
                            'ip_address': ip_address
                        })
                        # Save cookies for this account to keep session alive
                        cookies_dict = {c.key: c.value for c in session.cookie_jar}
                        save_account_session(entry, cookies_dict)
                    else:
                        if any(err in login_resp.lower() for err in ["wrong password", "incorrect password", "invalid password"]):
                            results.append({
                                'entry': entry,
                                'status': 'failed',
                                'error': 'Wrong password'
                            })
                        elif any(err in login_resp.lower() for err in ["invalid", "incorrect", "credentials", "not found", "does not exist"]):
                            results.append({
                                'entry': entry,
                                'status': 'failed',
                                'error': 'Account not found or invalid credentials'
                            })
                        else:
                            results.append({
                                'entry': entry,
                                'status': 'failed',
                                'error': 'Login failed - unknown error'
                            })
            
            # Small delay between requests
            await asyncio.sleep(1)
            
        except Exception as e:
            results.append({
                'entry': entry,
                'status': 'failed',
                'error': str(e)
            })
    
    # Show summary
    await show_multilogin_summary(update, context)

# Show multiple login summary
async def show_multilogin_summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    multilogin_data = context.user_data.get('pending_multilogin')
    if not multilogin_data:
        return
    
    results = multilogin_data.get('results', [])
    entries = multilogin_data.get('entries', [])
    entry_types = multilogin_data.get('entry_types', [])  # Use get() with default empty list
    
    success = [r for r in results if r.get('status') == 'success']
    failed = [r for r in results if r.get('status') == 'failed']
    # Count balances strictly greater than 1
    def _to_float_safe(v):
        try:
            if isinstance(v, str):
                v = v.replace('₱', '').replace(',', '').strip()
            return float(v)
        except Exception:
            return 0.0
    success_with_balance_gt_one = sum(1 for r in success if _to_float_safe(r.get('balance', 0)) > 1.0)
    
    summary = f"🔐 <b>Multiple Login Summary</b>\n\n"
    summary += f"📊 <b>Total Accounts:</b> {len(entries)}\n"
    summary += f"✅ <b>Successfully logged in:</b> {len(success)}\n"
    summary += f"💰 <b>With balance:</b> {success_with_balance_gt_one}\n"
    summary += f"❌ <b>Failed:</b> {len(failed)}\n\n"
    
    # Show successful logins first
    if success:
        summary += "✅ <b>Successfully logged in accounts:</b>\n"
        for i, result in enumerate(success, 1):
            # Safely get entry type
            entry_type = 'mobile'  # default
            try:
                entry = result.get('entry', '')
                if entry in entries:
                    entry_index = entries.index(entry)
                    if entry_index < len(entry_types) and entry_types[entry_index]:
                        entry_type = entry_types[entry_index]
                    else:
                        # Try to determine type from the entry itself
                        entry_type = 'email' if '@' in entry else 'mobile'
                else:
                    # Try to determine type from the entry itself
                    entry_type = 'email' if '@' in entry else 'mobile'
            except (ValueError, IndexError, TypeError):
                # Fallback: determine type from the entry itself
                entry = result.get('entry', '')
                entry_type = 'email' if '@' in entry else 'mobile'
            
            entry_type_icon = "📧" if entry_type == 'email' else "📱"
            summary += f"{i}. {entry_type_icon} <code>{result.get('entry', 'Unknown')}</code>\n"
            summary += f"   👤 <b>Name:</b> {result.get('name', 'Unknown')}\n"
            summary += f"   🧾 <b>Balance:</b> ₱{result.get('balance', '0.00')}\n"
            summary += f"   🌍 <b>IP Address:</b> {result.get('ip_address', 'Unknown')}\n\n"
    
    # Show failed logins
    if failed:
        summary += "❌ <b>Failed logins:</b>\n"
        for i, result in enumerate(failed, 1):
            # Safely get entry type
            entry_type = 'mobile'  # default
            try:
                entry = result.get('entry', '')
                if entry in entries:
                    entry_index = entries.index(entry)
                    if entry_index < len(entry_types) and entry_types[entry_index]:
                        entry_type = entry_types[entry_index]
                    else:
                        # Try to determine type from the entry itself
                        entry_type = 'email' if '@' in entry else 'mobile'
                else:
                    # Try to determine type from the entry itself
                    entry_type = 'email' if '@' in entry else 'mobile'
            except (ValueError, IndexError, TypeError):
                # Fallback: determine type from the entry itself
                entry = result.get('entry', '')
                entry_type = 'email' if '@' in entry else 'mobile'
            
            entry_type_icon = "📧" if entry_type == 'email' else "📱"
            summary += f"{i}. {entry_type_icon} <code>{result.get('entry', 'Unknown')}</code>\n"
            summary += f"   ❌ <b>Error:</b> {result.get('error', 'Unknown error')}\n\n"
    
    # Final message
    if success and failed:
        summary += "📝 <b>Note:</b> Some accounts logged in successfully while others failed. Check the failed accounts above."
    elif success:
        summary += "✅ <b>All accounts logged in successfully!</b>"
    else:
        summary += "❌ <b>No accounts were logged in successfully.</b>"
    
    await safe_reply(update, summary, parse_mode='HTML')
    
    # Clear multilogin data
    context.user_data.pop('pending_multilogin', None)

async def keepalive_ping_once(use_proxy: bool = False):
    """Ping the account page for all stored sessions once to keep them active."""
    try:
        # Load all sessions
        store = _load_sessions_store()
        if not isinstance(store, dict) or not store:
            return
        entries = list(store.keys())
        for entry in entries:
            cookies = load_account_session(entry)
            if not cookies:
                continue
            proxy_string = None
            if use_proxy:
                proxy_string = await get_working_proxy_async(max_attempts=3)
            async with aiohttp.ClientSession() as session:
                session.fingerprint_headers = generate_unique_fingerprint_headers()
                for key, value in cookies.items():
                    session.cookie_jar.update_cookies({key: value}, response_url=URL("https://pisoperya.online"))
                try:
                    # Light touch endpoints that imply user presence
                    await make_request(session, "https://pisoperya.online/platform/account", proxy_string=proxy_string)
                    await asyncio.sleep(0.2)
                    await make_request(session, "https://pisoperya.online/", proxy_string=proxy_string)
                except Exception:
                    continue
    except Exception:
        pass

async def keepalive_scheduler(app):
    """Background scheduler loop."""
    while True:
        await keepalive_ping_once(use_proxy=KEEPALIVE_USE_PROXY)
        await asyncio.sleep(KEEPALIVE_INTERVAL_SEC)

async def keepalive_job(context: ContextTypes.DEFAULT_TYPE):
    """JobQueue callback to ping sessions periodically."""
    await keepalive_ping_once(use_proxy=KEEPALIVE_USE_PROXY)

async def keepalive_post_init(app):
    """Hook called by Application during startup when event loop is active."""
    if not KEEPALIVE_ENABLED:
        return
    try:
        # Avoid touching app.job_queue to prevent PTBUserWarning when job-queue extra isn't installed
        asyncio.create_task(keepalive_scheduler(app))
    except Exception:
        pass

def get_working_proxy(max_attempts=5):
    """Get a working proxy that returns a valid IP address."""
    attempts = 0
    
    while attempts < max_attempts:
        # Get a rotating proxy
        proxy_string = get_available_proxy()
        if not proxy_string:
            return None
        
        # Test the proxy by getting IP address
        try:
            # Create a temporary session to test the proxy
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            async def test_proxy():
                async with aiohttp.ClientSession() as session:
                    ip_address = await get_public_ip(session, proxy_string)
                    return ip_address
            
            ip_address = loop.run_until_complete(test_proxy())
            loop.close()
            
            # If IP address is not "Unknown", this proxy is working
            if ip_address != "Unknown":
                return proxy_string
            else:
                attempts += 1
                
        except Exception as e:
            attempts += 1
            continue
    
    return None

async def get_working_proxy_async(max_attempts=5):
    """Get a working proxy that returns a valid IP address and can access target site (async version)."""
    attempts = 0
    
    while attempts < max_attempts:
        # Get a rotating proxy
        proxy_string = get_available_proxy()
        if not proxy_string:
            return None
        
        # Test the proxy by getting IP address and accessing target site
        try:
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                # First test: Get IP address
                ip_address = await get_public_ip(session, proxy_string)
                
                # Skip proxy if its IP was already used (sticky avoidance)
                if ip_address and ip_address != "Unknown":
                    if not isinstance(USED_IPS, set):
                        load_used_ips()
                    if ip_address in USED_IPS:
                        record_proxy_result(proxy_string, False)
                        attempts += 1
                        continue

                # Second test: Check if proxy can access target site
                can_access_target = await test_proxy_with_target_site(session, proxy_string)
                
                # If both tests pass, this proxy is working
                if ip_address != "Unknown" and ip_address.strip() and can_access_target:
                    print(f"✅ Proxy verified working: {proxy_string.split(':')[0]}:{proxy_string.split(':')[1]} (IP: {ip_address})")
                    record_proxy_result(proxy_string, True)
                    # Reserve IP immediately to reduce collision
                    USED_IPS.add(ip_address)
                    save_used_ips()
                    return proxy_string
                else:
                    print(f"❌ Proxy failed tests: {proxy_string.split(':')[0]}:{proxy_string.split(':')[1]}")
                    record_proxy_result(proxy_string, False)
                    attempts += 1
                    
        except Exception as e:
            print(f"❌ Proxy test exception: {e}")
            record_proxy_result(proxy_string, False)
            attempts += 1
            continue
    
    return None

async def test_proxy_data_consumption(session, proxy_string):
    """Test if proxy is actually consuming data by making larger requests."""
    try:
        proxy_url = get_proxy_url(proxy_string)
        timeout = aiohttp.ClientTimeout(total=30)
        
        # Make a larger request to test data consumption
        test_urls = [
            "https://httpbin.org/bytes/1024",  # 1KB request
            "https://httpbin.org/bytes/5120",  # 5KB request
            "https://httpbin.org/bytes/10240"  # 10KB request
        ]
        
        total_data = 0
        for url in test_urls:
            try:
                async with session.get(url, proxy=proxy_url, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.read()
                        total_data += len(data)
                        print(f"✅ Downloaded {len(data)} bytes from {url}")
                    else:
                        print(f"❌ Failed to download from {url} (status: {response.status})")
            except Exception as e:
                print(f"❌ Error downloading from {url}: {e}")
        
        print(f"📊 Total data consumed: {total_data} bytes ({total_data/1024:.2f} KB)")
        return total_data > 0
        
    except Exception as e:
        print(f"❌ Proxy data consumption test failed: {e}")
        return False

async def test_proxy_with_target_site(session, proxy_string):
    """Test if proxy can actually access the target website."""
    try:
        proxy_url = get_proxy_url(proxy_string)
        timeout = aiohttp.ClientTimeout(total=15)
        
        # Try to access the target website through the proxy
        target_url = "https://pisoperya.online"
        
        async with session.get(target_url, proxy=proxy_url, timeout=timeout) as response:
            if response.status == 200:
                print(f"✅ Proxy can access target site: {proxy_string.split(':')[0]}:{proxy_string.split(':')[1]}")
                return True
            else:
                print(f"❌ Proxy failed to access target site (status: {response.status})")
                return False
    except Exception as e:
        print(f"❌ Proxy test failed: {e}")
        return False

if __name__ == '__main__':
    print("🤖 Starting OnlinePerya Registration Bot...")
    
    # Load proxy usage count from file
    load_used_proxies()
    load_used_ips()
    load_proxy_health()
    
    # Ensure PROXY_USAGE_COUNT is a dictionary
    if not isinstance(PROXY_USAGE_COUNT, dict):
        print("Warning: PROXY_USAGE_COUNT was not a dictionary, resetting...")
        PROXY_USAGE_COUNT = {}
    
    total_proxies = len(PROXY_LIST)
    print(f"📊 Loaded {len(PROXY_USAGE_COUNT)} proxy usage records from file")
    print(f"📊 Total rotating proxies available: {total_proxies}")
    
    # Reset proxy usage for new proxies (if any new ones were added)
    for proxy in PROXY_LIST:
        if proxy not in PROXY_USAGE_COUNT:
            PROXY_USAGE_COUNT[proxy] = 0
    save_used_proxies()
    
    print("📱 Admin Commands Available:")
    print("   /adduser <chat_id> - Add user to authorized list")
    print("   /removeuser <chat_id> - Remove user from authorized list") 
    print("   /listusers - List all authorized users")
    print("   /message <text> - Broadcast message to all users")
    print("📋 User Commands Available:")
    print("   /reg <email/mobile> <password> - Register new account")
    print("   /multireg - Register multiple accounts at once (up to 20)")
    print("   /login <email/mobile> <password> - Login and check balance")
    print("   /multilogin - Login to multiple accounts at once (up to 20)")
    print("   /loginverify <email/mobile> <password> - Login and send OTP, then verify when you reply with the code")
    print("   /multiloginverify - Multiple login + OTP verification. Send accounts list with password on last line")
    print("   /resend - Resend OTP if needed")
    print("   /cancel - Cancel any pending operation")
    print("🔐 Admin Chat ID:", admin_chat_id)
    print("🌐 Rotating Proxy System: Enabled")
    print("📊 Proxy Count:", total_proxies)
    print("🔄 Proxy Rotation: Random with prioritization")
    
    # Start the bot
    # Configure Telegram HTTP client with more generous timeouts to reduce ConnectTimeouts
    request = HTTPXRequest(connect_timeout=20.0, read_timeout=20.0, write_timeout=20.0, pool_timeout=20.0)
    app = ApplicationBuilder().token(BOT_TOKEN).request(request).build()

    # Global error handler to suppress unhandled exceptions and log them cleanly
    async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            err_text = str(context.error)
            print(f"Handler error: {err_text}")
            # Attempt to notify the user only for message updates
            if isinstance(update, Update) and getattr(update, "message", None):
                await safe_reply(update, "⚠️ An error occurred while processing your request. Please try again.")
        except Exception:
            pass
    app.add_handler(CommandHandler('start', start_command))
    app.add_handler(CommandHandler('help', help_command))
    app.add_handler(CommandHandler('about', about_command))
    app.add_handler(CommandHandler('resend', resend_otp))
    app.add_handler(CommandHandler('adduser', adduser_command))
    app.add_handler(CommandHandler('removeuser', removeuser_command))
    app.add_handler(CommandHandler('listusers', listusers_command))
    app.add_handler(CommandHandler('message', message_command))
    app.add_handler(CommandHandler('multireg', multireg_command))
    app.add_handler(CommandHandler('multilogin', multilogin_command))
    app.add_handler(CommandHandler('multiloginnp', multilogin_np_command))
    app.add_handler(CommandHandler('multiloginverify', multiloginverify_command))
    app.add_handler(CommandHandler('multiregnp', multireg_np_command))
    app.add_handler(CommandHandler('staylogin', staylogin_command))
    # Background keepalive task via JobQueue if available; else fallback to create_task after startup
    if KEEPALIVE_ENABLED:
        try:
            app.post_init(keepalive_post_init)
        except Exception:
            try:
                asyncio.get_event_loop().create_task(keepalive_scheduler(app))
            except Exception:
                pass
    app.add_handler(CommandHandler('loginverify', loginverify_command))
    app.add_handler(CommandHandler('cancel', cancel_command))
    app.add_handler(MessageHandler(filters.TEXT, main_message_handler))
    app.add_error_handler(on_error)
    app.run_polling(allowed_updates=Update.ALL_TYPES) 