"""
src/utils.py — small helper functions.
"""


def flatten_dict(d: dict) -> dict:
    """Flatten one level of nested dicts: {'a': {'b': 1}} → {'a_b': 1}."""
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                out[f"{k}_{k2}"] = v2
        else:
            out[k] = v
    return out


def read_wallets(filepath: str) -> list[str]:
    """Read wallet addresses from a text file (one per line)."""
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]