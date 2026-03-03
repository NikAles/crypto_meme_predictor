"""
src/models.py — loads all ML models from disk once at startup.
"""
import joblib
import torch
import config


def load_all_models() -> dict:
    """Load every model listed in config.MODEL_PATHS."""
    paths = config.MODEL_PATHS
    models: dict = {}

    joblib_keys = [
        "large_overdepth", "rfc_middle", "rfc_small",
        "xgb_middle", "xgb_small",
        "cat_middle_bayesian", "cat_middle_mvs", "cat_large_recall",
        "rfc_small_overhyper", "rfc_middle_overhyper",
        "rfc_large_overhyper", "large_overhyper",
        "ensemble_best",
        "rfc_middle_6_to_16", "overdepth_6_to_16",
    ]
    for key in joblib_keys:
        models[key] = joblib.load(paths[key])
        print(f"[models] loaded {key}")

    tabnet = torch.load(paths["tabnet"], map_location="cpu", weights_only=False)
    tabnet.device = torch.device("cpu")
    models["tabnet"] = tabnet
    print("[models] loaded tabnet")

    return models