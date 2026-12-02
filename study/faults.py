"""Blind stress-test fault generators (protocol v1, frozen by git tag `protocol-v1`).

Design rules (see PROTOCOL.md §5):
  * A fault only CHANGES values that were actually observed in the raw record. It never creates an
    observation in an hour where the variable was missing (the AI4S `frozen_feed` corruption did fill
    missing hours; that is audited in study/dev_audit.py).
  * Every fault returns the corrupted frame, an hour-level mask of modified rows, a per-row string of
    modified variables, and a per-patient window table (start, end, injectable flag) so that latency
    and post-window persistence can be measured.
  * Window placement reuses the AI4S rule: for septic patients the window starts inside
    [onset-12, onset+3-W+1]; otherwise uniformly at random. On data without labels (eICU) all windows
    are random.
  * None of these mechanisms was used to design or tune any SepsisShield detector.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

VITALS7 = ["HR", "O2Sat", "Temp", "SBP", "MAP", "DBP", "Resp"]
DECIMAL_VITALS = ["HR", "Resp", "SBP", "MAP", "Temp"]
DECIMAL_LABS = ["Creatinine", "Lactate", "WBC", "Potassium", "Platelets", "Bilirubin_total", "BUN"]
DRIFT = {"HR": 35.0, "SBP": 35.0, "MAP": 25.0, "Temp": 1.8, "O2Sat": 8.0, "Resp": 12.0}
STUCK = ["HR", "O2Sat", "Resp", "SBP"]

# window length (hours) per fault
WIN = {"none": 6, "vital_decimal": 1, "lab_decimal": 12, "wrong_patient": 6, "gradual_drift": 12,
       "async_bp": 6, "stuck_channel": 10, "stale_feed": 6, "simultaneous": 10}
KINDS = ["vital_decimal", "lab_decimal", "wrong_patient", "gradual_drift", "async_bp",
         "stuck_channel", "stale_feed", "simultaneous"]


def _onsets(raw: pd.DataFrame) -> dict:
    if "SepsisLabel" not in raw:
        return {}
    first = raw.loc[raw["SepsisLabel"] == 1].groupby("patient_id")["hour"].min()
    return (first - 6).to_dict()          # challenge convention: labels start 6 h before t_sepsis


def windows(raw: pd.DataFrame, w: int, rng: np.random.Generator) -> pd.DataFrame:
    """One window of length w per patient (patients with < 4 rows are skipped)."""
    ts = _onsets(raw)
    rows = []
    for pid, idx in raw.groupby("patient_id", sort=False).indices.items():
        n = len(idx)
        if n < 4:
            continue
        t_s = ts.get(pid, np.nan)
        if not np.isnan(t_s):
            lo, hi = max(0, int(t_s) - 12), max(1, min(n - 1, int(t_s) + 3) - w + 1)
            start = int(rng.integers(lo, max(lo + 1, hi)))
        else:
            start = int(rng.integers(0, max(1, n - w)))
        start = min(start, n - 1)
        end = min(start + w, n) - 1
        rows.append((pid, idx[start], idx[end], start, end))
    return pd.DataFrame(rows, columns=["patient_id", "row0", "row1", "h0", "h1"])


def _set(raw, mod, rows, col, vals):
    """Write vals into observed cells only; record modified variable names."""
    rows = np.asarray(rows)
    obs = raw.loc[rows, col].notna().to_numpy()
    vals = np.asarray(vals, dtype=float)
    new = np.where(obs, vals, raw.loc[rows, col].to_numpy(dtype=float))
    changed = obs & ~np.isclose(new, raw.loc[rows, col].to_numpy(dtype=float), equal_nan=True)
    raw.loc[rows, col] = new
    r = rows[changed]
    mod.loc[r] = mod.loc[r] + col + " "
    return int(changed.sum())


def inject(raw: pd.DataFrame, kind: str, rng: np.random.Generator, donors: pd.DataFrame | None = None):
    """raw sorted by (patient_id, hour) with a RangeIndex. Returns (corrupted, mask, modvars, windows)."""
    assert raw.index.equals(pd.RangeIndex(len(raw))), "raw must have a RangeIndex"
    raw = raw.copy()
    num = [c for c in raw.columns if c not in ("patient_id", "hospital", "hour", "SepsisLabel")]
    raw[num] = raw[num].astype("float64")
    mod = pd.Series("", index=raw.index, dtype=object)
    win = windows(raw, WIN[kind], rng)
    win["injected"] = 0
    win["detail"] = ""
    ff_cache = {}

    def ff(col):
        if col not in ff_cache:
            ff_cache[col] = raw.groupby("patient_id", sort=False)[col].ffill()
        return ff_cache[col]

    for i, r in win.iterrows():
        rows = np.arange(r.row0, r.row1 + 1)
        k, det = 0, ""
        if kind == "none":
            pass
        elif kind == "vital_decimal":
            c = rng.choice(DECIMAL_VITALS)
            f = 10.0 if rng.random() < 0.5 else 0.1
            k = _set(raw, mod, rows, c, raw.loc[rows, c].to_numpy() * f)
            det = f"{c}x{f:g}"
        elif kind == "lab_decimal":
            labs = [c for c in DECIMAL_LABS if raw.loc[rows, c].notna().any()]
            if labs:
                c = rng.choice(labs)
                f = 10.0 if rng.random() < 0.5 else 0.1
                first = rows[raw.loc[rows, c].notna().to_numpy()][:1]
                k = _set(raw, mod, first, c, raw.loc[first, c].to_numpy() * f)
                det = f"{c}x{f:g}"
        elif kind == "wrong_patient":
            pool = donors if donors is not None else raw
            others = pool["patient_id"].unique()
            others = others[others != r.patient_id]
            d = pool[pool["patient_id"] == rng.choice(others)]
            dff = d[VITALS7].ffill().to_numpy()
            s = int(rng.integers(0, max(1, len(d) - len(rows))))
            block = dff[s:s + len(rows)]
            if len(block) < len(rows):
                block = np.vstack([block, np.repeat(block[-1:], len(rows) - len(block), 0)])
            for j, c in enumerate(VITALS7):
                v = np.where(np.isnan(block[:, j]), raw.loc[rows, c].to_numpy(), block[:, j])
                k += _set(raw, mod, rows, c, v)
            det = "donor"
        elif kind in ("gradual_drift", "simultaneous"):
            c = rng.choice(list(DRIFT))
            sgn = 1.0 if rng.random() < 0.5 else -1.0
            ramp = np.linspace(0, 1, len(rows) + 1)[1:] * DRIFT[c] * sgn
            v = raw.loc[rows, c].to_numpy() + ramp
            if c == "O2Sat":
                v = np.clip(v, 0, 100)
            k += _set(raw, mod, rows, c, v)
            det = f"drift {c}{'+' if sgn > 0 else '-'}"
            if kind == "simultaneous":
                c2 = rng.choice([x for x in STUCK if x != c])
                v0 = ff(c2).loc[rows[0]]
                if not np.isnan(v0):
                    k += _set(raw, mod, rows, c2, np.full(len(rows), v0))
                labs = [x for x in DECIMAL_LABS if raw.loc[rows, x].notna().any()]
                if labs:
                    c3 = rng.choice(labs)
                    f = 10.0 if rng.random() < 0.5 else 0.1
                    first = rows[raw.loc[rows, c3].notna().to_numpy()][:1]
                    k += _set(raw, mod, first, c3, raw.loc[first, c3].to_numpy() * f)
                det += f" + stuck {c2} + lab"
        elif kind == "async_bp":
            lag = 3
            src = ff("SBP").shift(lag)
            same = raw["patient_id"].shift(lag) == raw["patient_id"]
            v = np.where(same.loc[rows], src.loc[rows], np.nan)
            v = np.where(np.isnan(v), raw.loc[rows, "SBP"].to_numpy(), v)
            k = _set(raw, mod, rows, "SBP", v)
            det = "SBP lagged 3h"
        elif kind == "stuck_channel":
            c = rng.choice(STUCK)
            v0 = ff(c).loc[rows[0]]
            if not np.isnan(v0):
                k = _set(raw, mod, rows, c, np.full(len(rows), v0))
            det = f"stuck {c}"
        elif kind == "stale_feed":
            lag = 6
            same = (raw["patient_id"].shift(lag) == raw["patient_id"]).loc[rows].to_numpy()
            for c in VITALS7:
                src = ff(c).shift(lag).loc[rows].to_numpy()
                v = np.where(same & ~np.isnan(src), src, raw.loc[rows, c].to_numpy())
                k += _set(raw, mod, rows, c, v)
            det = "vitals 6h stale"
        else:
            raise ValueError(kind)
        win.loc[i, "injected"] = k
        win.loc[i, "detail"] = det
    mask = (mod != "").to_numpy()
    if kind == "none":   # negative control: the window rows themselves, nothing modified
        mask = np.zeros(len(raw), bool)
        for r in win.itertuples():
            mask[r.row0:r.row1 + 1] = True
    return raw, mask, mod.str.strip(), win
