"""Tests for feature-provenance-aware warnings (protocol amendment 1)."""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "study"))
import pipeline, integrity  # noqa: E402
import faults, provenance as P  # noqa: E402
import run_benchmark as RB  # noqa: E402

FEATS = json.load(open(ROOT / "models" / "config.json"))["features"]


@pytest.fixture(scope="module")
def raw():
    from synthetic import fixture
    return fixture()


def test_v2_only_extends_v1(raw):
    sc, _ = pipeline.score(raw)
    v = P.v2(raw, sc)
    v1f, v1w = (sc["trust"] != "HIGH").to_numpy(), (sc["trust"] == "LOW").to_numpy()
    for k in ("sepsisshield_v2a", "sepsisshield_v2b"):
        assert (v[k]["flag"] >= v1f).all() and (v[k]["withhold"] >= v1w).all()
    assert (v["sepsisshield_v2a"]["withhold"] == v1w).all()         # v2a never adds withholds


def test_v2_is_causal(raw):
    full, _ = pipeline.score(raw)
    cut = raw[raw["hour"] <= 25].reset_index(drop=True)
    part, _ = pipeline.score(cut)
    a, b = P.v2(raw, full), P.v2(cut, part)
    keep = (raw["hour"] <= 25).to_numpy()
    for k in ("sepsisshield_v2a", "sepsisshield_v2b"):
        assert (a[k]["flag"][keep] == b[k]["flag"]).all()
        assert (a[k]["withhold"][keep] == b[k]["withhold"]).all()


@pytest.mark.parametrize("kind", ["vital_decimal", "lab_decimal"])
def test_horizon_covers_all_feature_contamination_from_flagged_values(raw, kind):
    """Single-variable faults: once the modified value is flagged, every later hour whose model features
    differ from the unmodified record must be inside the v2 warning horizon (soundness of provenance)."""
    _, fc = pipeline.score(raw)
    for seed in range(3):
        fr, mask, _, _ = faults.inject(raw, kind, np.random.default_rng(seed))
        fs, ff = pipeline.score(fr)
        cont = P.feature_contamination(fc, ff, FEATS)
        hard = (fs["trust"] == "LOW").to_numpy() | fs["flag_jump"].to_numpy()
        flagged_mod = mask & hard
        first = pd.Series(np.where(flagged_mod, raw.index, np.nan)).groupby(raw["patient_id"]).transform("min")
        after = raw.index.to_numpy() >= first.fillna(np.inf).to_numpy()
        infl = P.v2(fr, fs)["_influence"]
        assert not (cont & after & ~infl).any(), (kind, seed)


def test_running_max_component_is_exact():
    """A flagged lab running-maximum contaminates later DRAW hours only (cummax is NaN between draws)."""
    df = pd.DataFrame({"patient_id": "p", "hour": np.arange(8),
                       "Lactate": [1.0, np.nan, 40.0, np.nan, 2.0, np.nan, np.nan, 3.0]})
    flags = {"Lactate": np.array([False, False, True, False, False, False, False, False])}
    m = P.horizon_mask(df, flags, current_only=False)
    # hour 2: current; hour 3: still last-observed; hour 4: delta(prev=40) and cummax; 5-6: delta prev still 40;
    # hour 7: delta prev is now 2.0, but cummax at the draw is still 40 -> contaminated
    assert m.tolist() == [False, False, True, True, True, True, True, True]
    cur = P.horizon_mask(df, flags, current_only=True)
    assert cur.tolist() == [False, False, True, True, False, False, False, False]


def test_timeout_variant_K6_equals_v1(raw):
    sc, _ = pipeline.score(raw)
    t = RB.timeout_variant(sc, 6, integrity.load_cfg())
    assert (t["flag"] == (sc["trust"] != "HIGH").to_numpy()).all()
    assert (t["withhold"] == (sc["trust"] == "LOW").to_numpy()).all()
