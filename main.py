"""
crypto_meme_predictor — entry point.

Starts the WebSocket token monitor, collects on-chain features at scheduled
intervals, runs an ensemble of ML models and sends Telegram alerts.

Usage:
    python main.py

Logs are written to logs/log_<timestamp>.txt
To restore console output during debugging — uncomment the two lines below.
"""

import asyncio
import sys
import os
from datetime import datetime

# ── File logging ──────────────────────────────────────────────────────────────
os.makedirs("logs", exist_ok=True)
_log_path = os.path.join("logs", f"log_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.txt")
_log_file = open(_log_path, "a", encoding="utf-8", buffering=1)
sys.stdout = _log_file
sys.stderr = _log_file
print("=" * 80)
print("LOGGING STARTED")
print("=" * 80)
# Uncomment to restore console output:
# sys.stdout = sys.__stdout__
# sys.stderr = sys.__stderr__

from src.monitor import token_monitor

if __name__ == "__main__":
    asyncio.run(token_monitor())