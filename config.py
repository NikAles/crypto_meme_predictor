"""
config.py — runtime settings for crypto_meme_predictor.

HOW TO USE:
    1. cp config.py config_local.py
    2. Fill in your real credentials in config_local.py
    3. config_local.py is listed in .gitignore — it will never be committed.
"""

# ── Axiom API credentials ─────────────────────────────────────────────────────
AUTH_KEY:      str = "YOUR_AUTH_KEY"
REF_KEY:       str = "YOUR_REFRESH_KEY"
AUTH_KEY_TEST: str = "YOUR_AUTH_KEY_TEST"
REF_KEY_TEST:  str = "YOUR_REFRESH_KEY_TEST"

# ── Twitter / X accounts ──────────────────────────────────────────────────────
TWITTER_ACCOUNTS: list[dict] = [
    {"username": "@account1", "password": "pass1",
     "email": "email1@example.com",
     "proxy": "http://user:pass@host1:port",
     "cookie": "cookies/cookies_1.json"},
    {"username": "@account2", "password": "pass2",
     "email": "email2@example.com",
     "proxy": "http://user:pass@host2:port",
     "cookie": "cookies/cookies_2.json"},
    {"username": "@account3", "password": "pass3",
     "email": "email3@example.com",
     "proxy": "http://user:pass@host3:port",
     "cookie": "cookies/cookies_3.json"},
]

# ── Rotating HTTP proxies ─────────────────────────────────────────────────────
PROXIES: list[str] = [
    "http://user:pass@host1:port",
    "http://user:pass@host2:port",
]
PROXIES_JUP: list[str] = PROXIES * 2

# ── Model paths ───────────────────────────────────────────────────────────────
MODEL_DIR = "models"
MODEL_PATHS: dict[str, str] = {
    "large_overdepth":      f"{MODEL_DIR}/large_overdepth_15_44K.pkl",
    "rfc_middle":           f"{MODEL_DIR}/RFC_middle_44K.pkl",
    "rfc_small":            f"{MODEL_DIR}/RFC_small_44K.pkl",
    "xgb_middle":           f"{MODEL_DIR}/XGB_middle_44K.pkl",
    "xgb_small":            f"{MODEL_DIR}/XGB_small_44K.pkl",
    "cat_middle_bayesian":  f"{MODEL_DIR}/cat_middle_bayesian_2210.pkl",
    "cat_middle_mvs":       f"{MODEL_DIR}/cat_middle_mvs_2210.pkl",
    "cat_large_recall":     f"{MODEL_DIR}/cat_large_recall.pkl",
    "tabnet":               f"{MODEL_DIR}/tabnet.pth",
    "rfc_small_overhyper":  f"{MODEL_DIR}/rfc_small_overhyper_44k.pkl",
    "rfc_middle_overhyper": f"{MODEL_DIR}/rfc_middlel_overhyper_44k.pkl",
    "rfc_large_overhyper":  f"{MODEL_DIR}/rfc_large_overhyper_44k.pkl",
    "large_overhyper":      f"{MODEL_DIR}/large_overdepth_15_44k_overhyper_44k.pkl",
    "ensemble_best":        f"{MODEL_DIR}/ensemble_4_thebest_06trashhold.pkl",
    "rfc_middle_6_to_16":   f"{MODEL_DIR}/RFC_middle_balanced_50k_6_to_16.pkl",
    "overdepth_6_to_16":    f"{MODEL_DIR}/large_overdepth_15_50k_6_to_16.pkl",
}

# ── Paths ─────────────────────────────────────────────────────────────────────
DEVS_WALLETS_PATH: str = "data/devs_wallets.txt"
CSV_OUTPUT_DIR:    str = "data/csv_files"

# ── Behaviour ─────────────────────────────────────────────────────────────────
CHECK_DELAYS: list[int]          = [1, 6, 16, 36, 600]
NOTIFY_THRESHOLD: float          = 0.6
CSV_SAVE_INTERVAL: int           = 100
DF_DEFRAG_INTERVAL: int          = 100
META_WINDOW: int                 = 40
META_MIN_COUNT: int              = 10
MIGRATION_NOTIFY_THRESHOLD: float = 20.0
WS_RESTART_INTERVAL: int         = 1800
WS_RECONNECT_SLEEP: int          = 60

PROTOCOL_ENCODING: dict[str, int] = {
    "Meteora AMM":    0,
    "Meteora AMM V2": 1,
    "Meteora DLMM":   2,
    "Orca":           3,
    "Pump AMM":       4,
    "Raydium CLMM":   5,
    "Raydium CPMM":   6,
    "Raydium V4":     7,
    "Pump V1":        8,
}
PROTOCOL_UNKNOWN: int = 111