"""
src/monitor.py — main async event loop.

Orchestrates:
    - Axiom WebSocket subscription (new Pump V1 tokens)
    - Scheduled on-chain data collection at 1 / 6 / 16 / 36 / 600 seconds
    - ML ensemble inference at the 16-second mark
    - Telegram notifications via bot.notify_all
"""

import asyncio
import traceback
import os
from collections import Counter
from datetime import datetime

import numpy as np
import pandas as pd
from axiomtradeapi import AxiomTradeClient
from axiomtradeapi.client import AxiomTradeClient as AxiomTradeClientTest
from twikit import Client as TwikitClient

import config
from bot import notify_all, run_bot
from src.api import get_token_metrics, jup_price, get_dev_token_stats
from src.dataframe import AsyncStructuredDataFrame
from src.models import load_all_models
from src.schemas import COLUMNS_DTYPE, COLUMNS_DTYPE_6_TO_16
from src.twitter import get_twitter_metrics
from src.utils import flatten_dict, read_wallets

# ── Global mutable state ──────────────────────────────────────────────────────
df = pd.DataFrame()
twitters: list = []
twitter_round_robin: int = 0   # incremented before each twitter call
update_count: int = 0
meta_list: list[str] = []
last_meta: str | None = None
models: dict = {}
devs_wallets: list[str] = []
client = None
client_test = None

# Per-delay ML input buffers
_buf_16 = None   # AsyncStructuredDataFrame for 16-second models
_buf_6  = None   # AsyncStructuredDataFrame for 6-second models


# ── Startup ───────────────────────────────────────────────────────────────────

async def token_monitor() -> None:
    global df, twitters, models, devs_wallets, client, client_test, _buf_16, _buf_6

    # Load static resources
    devs_wallets = read_wallets(config.DEVS_WALLETS_PATH)
    models       = load_all_models()
    _buf_16      = AsyncStructuredDataFrame(COLUMNS_DTYPE)
    _buf_6       = AsyncStructuredDataFrame(COLUMNS_DTYPE_6_TO_16)
    os.makedirs(config.CSV_OUTPUT_DIR, exist_ok=True)

    # Axiom clients
    client = AxiomTradeClient(auth_token=config.AUTH_KEY, refresh_token=config.REF_KEY)
    new_token = client.refresh_access_token_direct(refresh_token=config.REF_KEY)
    client.ws.auth_manager._set_tokens(auth_token=new_token, refresh_token=config.REF_KEY)
    client_test = AxiomTradeClientTest(
        auth_token=config.AUTH_KEY_TEST, refresh_token=config.REF_KEY_TEST
    )

    # Twitter clients
    twitter_clients = []
    for acc in config.TWITTER_ACCOUNTS:
        tc = TwikitClient(language="en-US", proxy=acc["proxy"])
        await tc.login(
            auth_info_1=acc["username"],
            auth_info_2=acc["email"],
            password=acc["password"],
            cookies_file=acc["cookie"],
        )
        twitter_clients.append(tc)
    twitters = twitter_clients

    async def _start() -> None:
        asyncio.create_task(run_bot())
        asyncio.create_task(_websocket_lifecycle())

    async def _websocket_lifecycle() -> None:
        """Periodically restart the WebSocket to avoid stale connections."""
        while True:
            global client
            try:
                await client.ws.close()
                print("[ws] connection closed — reconnecting…")
                await asyncio.sleep(config.WS_RECONNECT_SLEEP)

                client = AxiomTradeClient(
                    auth_token=config.AUTH_KEY, refresh_token=config.REF_KEY
                )
                new_tok = client.refresh_access_token_direct(refresh_token=config.REF_KEY)
                client.ws.auth_manager._set_tokens(
                    auth_token=new_tok, refresh_token=config.REF_KEY
                )
                await client.subscribe_new_tokens(_handle_new_token)
                asyncio.create_task(client.ws.start())
                print("[ws] reconnected")
            except Exception as e:
                print(f"[ws] lifecycle error: {e}")

            await asyncio.sleep(config.WS_RESTART_INTERVAL)

    async def _handle_new_token(token_payload: dict) -> None:
        asyncio.create_task(_process_token(token_payload))

    await _start()
    await asyncio.Future()  # run forever


# ── Token processing ──────────────────────────────────────────────────────────

async def _process_token(tokens: dict) -> None:
    global df, twitter_round_robin, update_count

    if tokens.get("content", {}).get("protocol") != "Pump V1":
        return

    token_info = flatten_dict(tokens)
    token_info["content_protocol"] = config.PROTOCOL_ENCODING.get(
        token_info.get("content_protocol", ""), config.PROTOCOL_UNKNOWN
    )

    token_address = tokens["content"]["token_address"]
    token_pair    = tokens["content"]["pair_address"]
    dev_address   = tokens["content"]["deployer_address"]
    token_name    = tokens["content"]["token_name"]

    print(f"[new token] {datetime.now().strftime('%H:%M:%S.%f')[:-3]} | "
          f"{token_name} | pair: {token_pair}")

    # Notify if known developer
    if dev_address in devs_wallets:
        await notify_all(
            f"⚠️ KNOWN DEV LAUNCHED TOKEN\n"
            f"Dev: {dev_address}\n"
            f"https://axiom.trade/meme/{token_pair}\n"
            f"Time: {datetime.now().strftime('%H:%M:%S')}"
        )

    # Fetch developer stats
    loop = asyncio.get_running_loop()
    dev_stats = await loop.run_in_executor(
        None, get_dev_token_stats, client_test, dev_address
    )
    token_info.update(dev_stats)

    # Migration ratio early alert
    total = dev_stats["totalCount"] or 1
    ratio = (dev_stats["migratedCount"] / total) * 100
    if ratio >= config.MIGRATION_NOTIFY_THRESHOLD:
        await notify_all(
            f"🔄 HIGH MIGRATION RATIO\n"
            f"https://axiom.trade/meme/{token_pair}\n"
            f"Ratio: {ratio:.1f}%  ({dev_stats['migratedCount']}/{total})\n"
            f"Time: {datetime.now().strftime('%H:%M:%S')}"
        )

    # Append to accumulation DataFrame
    global df, update_count
    df = pd.concat([df, pd.DataFrame([token_info])], ignore_index=True)

    # Periodic CSV snapshot
    if len(df) % config.CSV_SAVE_INTERVAL == 0:
        path = os.path.join(config.CSV_OUTPUT_DIR, f"df_{len(df)}.csv")
        df.to_csv(path, index=False)
        print(f"[csv] saved {path}")

    asyncio.create_task(
        _schedule_checks(token_content=tokens["content"])
    )


# ── Scheduled checks ──────────────────────────────────────────────────────────

async def _schedule_checks(
    token_content: dict,
    delays: list[int] | None = None,
) -> None:
    if delays is None:
        delays = config.CHECK_DELAYS

    token_address = token_content.get("token_address")
    has_twitter   = bool(token_content.get("twitter"))

    for d in delays:
        asyncio.create_task(
            _check_at_delay(
                delay=d,
                token_address=token_address,
                has_twitter=has_twitter,
                token_content=token_content,
            )
        )


async def _check_at_delay(
    delay: int,
    token_address: str,
    has_twitter: bool,
    token_content: dict,
) -> None:
    global df, update_count, twitter_round_robin, meta_list, last_meta

    await asyncio.sleep(delay)
    token_name   = token_content.get("token_name", "?")
    pair_address = token_content["pair_address"]

    print(f"[check] {datetime.now().strftime('%H:%M:%S.%f')[:-3]} | "
          f"{token_name} | +{delay}s")

    try:
        # ── Gather on-chain data concurrently ─────────────────────────────────
        loop = asyncio.get_running_loop()
        info_task = loop.run_in_executor(
            None, client_test.get_token_info_by_pair, pair_address
        )
        price_task = asyncio.create_task(jup_price(token_address))
        rug_task   = asyncio.create_task(get_token_metrics(token_address))

        timeout = 15 if delay == 600 else 2
        try:
            info_about_pair, price_data, rug_info = await asyncio.wait_for(
                asyncio.gather(info_task, price_task, rug_task), timeout=timeout
            )
        except asyncio.TimeoutError:
            print(f"[check] timeout at +{delay}s for {token_address}")
            info_about_pair, price_data, rug_info = {}, {}, {}
        except Exception as e:
            print(f"[check] gather error at +{delay}s: {e}")
            info_about_pair, price_data, rug_info = {}, {}, {}

        # ── Build result dict ─────────────────────────────────────────────────
        result: dict = {
            f"numHolders_after_{delay}_delay":          info_about_pair.get("numHolders"),
            f"numBotUsers_after_{delay}_delay":         info_about_pair.get("numBotUsers"),
            f"top10HoldersPercent_after_{delay}_delay": info_about_pair.get("top10HoldersPercent"),
            f"devHoldsPercent_after_{delay}_delay":     info_about_pair.get("devHoldsPercent"),
            f"insidersHoldPercent_after_{delay}_delay": info_about_pair.get("insidersHoldPercent"),
            f"bundlersHoldPercent_after_{delay}_delay": info_about_pair.get("bundlersHoldPercent"),
            f"snipersHoldPercent_after_{delay}_delay":  info_about_pair.get("snipersHoldPercent"),
            f"dexPaid_after_{delay}_delay":             info_about_pair.get("dexPaid"),
            f"totalPairFeesPaid_after_{delay}_delay":   info_about_pair.get("totalPairFeesPaid"),
            f"price_after_{delay}_delay":               price_data.get("usdPrice"),
            f"price_change_after_{delay}_delay":        price_data.get("priceChange24h"),
        }

        if rug_info:
            result.update({
                f"creatorBalance_after_{delay}_delay":         rug_info.get("creatorBalance"),
                f"mutable_after_{delay}_delay":                rug_info.get("mutable"),
                f"freezeAuthority_after_{delay}_delay":        rug_info.get("freezeAuthority"),
                f"score_normalised_after_{delay}_delay":       rug_info.get("score_normalised"),
                f"lockerOwners_after_{delay}_delay":           rug_info.get("lockerOwners"),
                f"lockers_after_{delay}_delay":                rug_info.get("lockers"),
                f"totalStableLiquidity_after_{delay}_delay":   rug_info.get("totalStableLiquidity"),
                f"rugged_after_{delay}_delay":                 rug_info.get("rugged"),
                f"verification_after_{delay}_delay":           rug_info.get("verification"),
                f"graphInsidersDetected_after_{delay}_delay":  rug_info.get("graphInsidersDetected"),
                f"totalHolders_after_{delay}_delay":           rug_info.get("totalHolders"),
                f"insiderNetworksTokens_after_{delay}_delay":  rug_info.get("insiderNetworksTokens"),
            })

        # ── Meta detection (at 6s and 16s) ───────────────────────────────────
        if delay in (6, 16):
            await _detect_meta(token_content)

        # ── Update accumulation DataFrame ─────────────────────────────────────
        update_count += 1
        mask = df["content_pair_address"] == pair_address
        for col, val in result.items():
            if col in df.columns:
                df.loc[mask, col] = None
                df.loc[mask, col] = val

        if update_count % config.DF_DEFRAG_INTERVAL == 0:
            df = df.copy()
            print("[df] defragmented")

        # ── ML inference at 16-second mark ───────────────────────────────────
        if delay == 16:
            await _run_inference_16s(pair_address=pair_address, token_name=token_name)

    except Exception as e:
        print(f"[check] unhandled error at +{delay}s for {token_name}: {e}\n"
              f"{traceback.format_exc()}")


# ── Meta detection ────────────────────────────────────────────────────────────

async def _detect_meta(token_content: dict) -> None:
    global meta_list, last_meta

    token_uri = token_content.get("token_uri")
    if not token_uri:
        return

    try:
        import aiohttp
        async with aiohttp.ClientSession() as session:
            async with session.get(token_uri, timeout=5) as resp:
                if resp.status != 200:
                    return
                data = await resp.json()
    except Exception:
        return

    twitter_link = data.get("twitter")
    if not twitter_link:
        return

    meta_list.append(twitter_link)
    if len(meta_list) > config.META_WINDOW:
        del meta_list[: config.META_WINDOW // 2]

    counts = Counter(meta_list)
    top_link, top_count = counts.most_common(1)[0]

    if top_link != last_meta and top_count >= config.META_MIN_COUNT:
        last_meta = top_link
        await notify_all(
            f"🚀 NEW META DETECTED\n"
            f"Link: {top_link}\n"
            f"Mentions: {top_count}\n"
            f"Time: {datetime.now().strftime('%H:%M:%S')}"
        )


# ── ML inference ──────────────────────────────────────────────────────────────

async def _run_inference_16s(pair_address: str, token_name: str) -> None:
    global df, _buf_16, models

    try:
        await _buf_16.clear()
        row_df = df.loc[df["content_pair_address"] == pair_address]
        if row_df.empty:
            return

        record = row_df.to_dict(orient="records")[0]
        await _buf_16.load_from_dict(record)
        X = _buf_16.df

        price_val = X["price_after_16_delay"].iloc[0]
        if not pd.notna(price_val):
            print(f"[ml] skipping {token_name} — no price at 16s")
            return

        probas: dict[str, float] = {}

        # Standard sklearn-compatible models
        for key in [
            "large_overdepth", "rfc_middle", "rfc_small",
            "xgb_middle", "xgb_small",
            "cat_middle_bayesian", "cat_middle_mvs", "cat_large_recall",
            "rfc_small_overhyper", "rfc_middle_overhyper",
            "rfc_large_overhyper", "large_overhyper",
            "ensemble_best",
        ]:
            probas[key] = float(models[key].predict_proba(X)[:, 1][0])

        # TabNet needs float array, no NaN / inf
        import numpy as np
        X_tab = X.copy().replace([np.inf, -np.inf], np.nan).fillna(0).astype(float)
        tab_proba = models["tabnet"].predict_proba(X_tab.values)
        probas["tabnet"] = float(tab_proba[0][1])

        print(
            f"[ml] {token_name} | "
            + " | ".join(f"{k}: {v:.3f}" for k, v in probas.items())
        )

        # Send Telegram alert when best model exceeds threshold
        best = probas["ensemble_best"]
        if best >= config.NOTIFY_THRESHOLD:
            lines = "\n".join(f"  {k}: {v:.2f}" for k, v in probas.items())
            await notify_all(
                f"🎯 SIGNAL DETECTED\n"
                f"https://axiom.trade/meme/{pair_address}\n"
                f"Time: {datetime.now().strftime('%H:%M:%S')}\n"
                f"Best (ensemble): {best:.2f}\n\n"
                f"All models:\n{lines}"
            )

    except Exception as e:
        print(f"[ml] inference error for {pair_address}: {e}\n{traceback.format_exc()}")
