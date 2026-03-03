# crypto_meme_predictor

Real-time Solana meme-token signal bot.

Listens to new **Pump V1** token launches via the Axiom WebSocket, collects
on-chain features at 1 / 6 / 16 / 36 / 600 second intervals, runs an ensemble
of 14 ML models (Random Forest, XGBoost, CatBoost, TabNet) and sends
Telegram alerts when a token crosses the probability threshold.

---

## Architecture
```
Axiom WebSocket
      │
      ▼
 _process_token()          ← runs for every new Pump V1 token
      │
      ├─ dev stats (Axiom REST)
      ├─ migration ratio alert (Telegram)
      └─ _schedule_checks()   ← spawns async tasks for each delay
              │
              ├─ +1s  snapshot  (RugCheck + Jupiter + Axiom pair info)
              ├─ +6s  snapshot  + meta detection
              ├─ +16s snapshot  + meta detection + ML inference ← main signal
              ├─ +36s snapshot
              └─ +600s snapshot
```

## Setup
```bash
git clone https://github.com/YOU/crypto_meme_predictor
cd crypto_meme_predictor
pip install -r requirements.txt

# Configure credentials
cp config.py config_local.py
# Edit config_local.py — fill in API keys, proxies, Twitter accounts

# Place model files in models/
# Place Twitter cookie JSON files in cookies/

python main.py
```

## Configuration

All settings live in `config.py`. Copy it to `config_local.py` (gitignored)
and override only what you need.

| Key | Description |
|-----|-------------|
| `AUTH_KEY` / `REF_KEY` | Axiom API JWT tokens |
| `TWITTER_ACCOUNTS` | List of Twitter scraper accounts |
| `PROXIES` | Rotating HTTP proxies for RugCheck / Jupiter |
| `MODEL_PATHS` | Paths to `.pkl` / `.pth` model files |
| `CHECK_DELAYS` | Seconds after birth for each snapshot |
| `NOTIFY_THRESHOLD` | Min probability to send Telegram alert |
| `MIGRATION_NOTIFY_THRESHOLD` | Dev migration % to alert on token birth |

## Models

| Name | Type | Feature set |
|------|------|-------------|
| `large_overdepth` | Random Forest | Full (16s) |
| `rfc_middle/small` | Random Forest | Full (16s) |
| `xgb_middle/small` | XGBoost | Full (16s) |
| `cat_middle_bayesian/mvs` | CatBoost | Full (16s) |
| `cat_large_recall` | CatBoost | Full (16s) |
| `tabnet` | TabNet (PyTorch) | Full (16s) |
| `ensemble_best` | Stacking ensemble | Full (16s) — **primary signal** |
| `rfc_middle_6_to_16` | Random Forest | Reduced (6s) |
| `overdepth_6_to_16` | Random Forest | Reduced (6s) |

