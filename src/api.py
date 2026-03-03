"""
src/api.py — async wrappers around external HTTP APIs:
    - RugCheck  (token safety report)
    - Jupiter   (token USD price)
    - Axiom     (developer token history)
"""
import asyncio
import aiohttp
import config

_proxy_idx = 0
_jup_proxy_idx = 0


def _next_proxy() -> str:
    global _proxy_idx
    _proxy_idx += 1
    return config.PROXIES[_proxy_idx % len(config.PROXIES)]


def _next_jup_proxy() -> str:
    global _jup_proxy_idx
    _jup_proxy_idx += 1
    return config.PROXIES_JUP[_jup_proxy_idx % len(config.PROXIES_JUP)]


async def get_token_metrics(token_address: str) -> dict:
    """Return a flat dict of safety metrics from RugCheck."""
    url = f"https://api.rugcheck.xyz/v1/tokens/{token_address}/report"
    proxy = _next_proxy()
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers={"accept": "application/json"}, proxy=proxy) as resp:
            if resp.status != 200:
                print(f"[rugcheck] error {resp.status} for {token_address}")
                return {}
            data = await resp.json()

    insider_networks = data.get("insiderNetworks") or []
    insider_tokens = insider_networks[0].get("tokenAmount") if insider_networks else None

    return {
        "creatorBalance":        data.get("creatorBalance"),
        "mutable":               (data.get("tokenMeta") or {}).get("mutable"),
        "freezeAuthority":       data.get("freezeAuthority"),
        "mintAuthority":         data.get("mintAuthority"),
        "score_normalised":      data.get("score_normalised"),
        "lockerOwners":          data.get("lockerOwners"),
        "lockers":               data.get("lockers"),
        "totalStableLiquidity":  data.get("totalStableLiquidity"),
        "price":                 data.get("price"),
        "rugged":                data.get("rugged"),
        "verification":          data.get("verification"),
        "graphInsidersDetected": data.get("graphInsidersDetected"),
        "totalHolders":          data.get("totalHolders"),
        "insiderNetworksTokens": insider_tokens,
    }


async def jup_price(token_address: str) -> dict:
    """Return USD price and 24h change from Jupiter Lite API."""
    url = f"https://lite-api.jup.ag/price/v3?ids={token_address}"
    proxy = _next_jup_proxy()
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers={"accept": "application/json"}, proxy=proxy) as resp:
            if resp.status != 200:
                print(f"[jupiter] error {resp.status} for {token_address}")
                return {}
            data = await resp.json()

    token_data = data.get(token_address) or {}
    return {
        "usdPrice":     token_data.get("usdPrice"),
        "priceChange24h": token_data.get("priceChange24h"),
    }


def get_dev_token_stats(client_test, dev_address: str) -> dict:
    """Return developer migration stats via Axiom REST client."""
    counts = client_test.get_dev_tokens(dev_address=dev_address)["counts"]
    total = counts["totalCount"] or 1
    return {
        "totalCount":     counts["totalCount"],
        "migratedCount":  counts["migratedCount"],
        "ratioTotalToMig": counts["migratedCount"] / total,
    }