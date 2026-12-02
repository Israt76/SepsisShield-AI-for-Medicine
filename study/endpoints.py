"""Endpoints and statistics for the validation study (protocol v1, PROTOCOL.md §6-7).

Unit of analysis for coverage endpoints: the patient-hour; uncertainty: patient-level bootstrap
(patients resampled with all their hours), paired across methods (the same resampled patients are
used for every method). Multiplicity: Holm correction across the pre-specified baseline comparisons.

Definitions (identical to AI4S `exp_robustness.accidental_benchmark` for "danger"):
  useful window      septic patient, onset-12 <= hour <= onset+3   (onset = first label hour + 6)
  danger hour        modified hour where the fault flipped the alert decision AND the new decision is
                     wrong: suppressed an alert inside the useful window, or created an alert outside it
  flip hour          modified hour where the alert decision flipped (label-free; used on eICU)
  attributable       flagged in the faulted run AND not flagged at the same hour in the clean run
  silent persistence hour after the window (end+1 .. end+24) where the faulted decision differs from
                     the clean decision in the dangerous direction while the faulted trust is HIGH
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from metrics import onset_hour

B_DEFAULT = 1000


def useful_window(df: pd.DataFrame) -> np.ndarray:
    if "SepsisLabel" not in df:
        return np.zeros(len(df), bool)
    first = onset_hour(df)
    t_s = df["patient_id"].map(first).to_numpy(float)
    h = df["hour"].to_numpy()
    return ~np.isnan(t_s) & (h >= t_s - 12) & (h <= t_s + 3)


def exposure_mask(pid, mask, after: int = 24) -> np.ndarray:
    """Rows from a patient's first modified row through `after` rows past the last modified row.
    The clean and faulted records are identical before the first modified hour and the pipeline is
    causal, so every decision change inside this span is caused by the fault."""
    pid = np.asarray(pid); mask = np.asarray(mask, bool)
    out = np.zeros(len(mask), bool)
    rows = np.flatnonzero(mask)
    if len(rows) == 0:
        return out
    starts = np.r_[0, np.flatnonzero(pid[1:] != pid[:-1]) + 1]
    ends = np.r_[starts[1:], len(pid)]
    for a, b in zip(starts, ends):
        m = np.flatnonzero(mask[a:b])
        if len(m):
            out[a + m[0]: min(b, a + m[-1] + after + 1)] = True
    return out


def danger_mask(clean_alert, fault_alert, useful):
    ca, xa = np.asarray(clean_alert, bool), np.asarray(fault_alert, bool)
    return (useful & ca & ~xa) | (~useful & ~ca & xa)


def hour_table(pid, mask, danger, flip, det_fault: dict, det_clean: dict) -> pd.DataFrame:
    """Per modified hour: which endpoints apply and whether the method caught them."""
    m = np.asarray(mask, bool)
    return pd.DataFrame({
        "patient_id": np.asarray(pid)[m],
        "danger": np.asarray(danger, bool)[m],
        "flip": np.asarray(flip, bool)[m],
        "flag": det_fault["flag"][m], "withhold": det_fault["withhold"][m],
        "attr_flag": (det_fault["flag"] & ~det_clean["flag"])[m],
        "attr_withhold": (det_fault["withhold"] & ~det_clean["withhold"])[m],
    })


def summarize_hours(t: pd.DataFrame) -> dict:
    out = {"n_modified_hours": int(len(t)), "n_patients": int(t["patient_id"].nunique()),
           "flag_rate_all": _r(t["flag"]), "withhold_rate_all": _r(t["withhold"]),
           "attr_flag_rate_all": _r(t["attr_flag"])}
    for sub in ("danger", "flip"):
        s = t[t[sub]]
        out[f"n_{sub}"] = int(len(s))
        for c in ("flag", "withhold", "attr_flag", "attr_withhold"):
            out[f"{sub}_{c}_n"] = int(s[c].sum())
            out[f"{sub}_{c}_rate"] = _r(s[c])
    return out


def _r(x):
    x = np.asarray(x)
    return float(x.mean()) if len(x) else float("nan")


def boot_ids(patients: np.ndarray, B: int, seed: int):
    rng = np.random.default_rng(seed)
    n = len(patients)
    for _ in range(B):
        yield patients[rng.integers(0, n, n)]


def paired_bootstrap(tables: dict[str, pd.DataFrame], col: str, subset: str | None, B=B_DEFAULT, seed=20261204):
    """Per-method rate of `col` among rows where `subset` is True, with patient-level bootstrap 95% CIs,
    and paired differences vs every other method. tables share the same patients and rows."""
    names = list(tables)
    base = tables[names[0]]
    sel = base[subset].to_numpy() if subset else np.ones(len(base), bool)
    pids = base["patient_id"].to_numpy()[sel]
    up, inv = np.unique(pids, return_inverse=True)
    num = {k: np.bincount(inv, weights=tables[k][col].to_numpy()[sel].astype(float), minlength=len(up)) for k in names}
    den = np.bincount(inv, minlength=len(up)).astype(float)
    point = {k: (num[k].sum() / den.sum()) if den.sum() else float("nan") for k in names}
    rng = np.random.default_rng(seed)
    bs = {k: np.empty(B) for k in names}
    for b in range(B):
        idx = rng.integers(0, len(up), len(up))
        d = den[idx].sum()
        for k in names:
            bs[k][b] = num[k][idx].sum() / d if d else np.nan
    res = {"denominator_hours": int(den.sum()), "denominator_patients": int(len(up)), "methods": {}, "diffs": {}}
    for k in names:
        res["methods"][k] = {"rate": point[k], "count": int(num[k].sum()),
                             "ci": [float(np.nanpercentile(bs[k], 2.5)), float(np.nanpercentile(bs[k], 97.5))]}
    for i, a in enumerate(names):
        for b_ in names[i + 1:]:
            d = bs[a] - bs[b_]
            p = 2 * min((d <= 0).mean(), (d >= 0).mean())
            res["diffs"][f"{a} - {b_}"] = {"diff": point[a] - point[b_],
                                          "ci": [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))],
                                          "p_boot": float(min(1.0, p))}
    return res


def holm(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def clean_burden(det_clean: dict, alert_clean, useful, hours_total) -> dict:
    f, w = det_clean["flag"], det_clean["withhold"]
    a = np.asarray(alert_clean, bool)
    return {"hours": int(hours_total), "flag_rate": float(f.mean()), "withhold_rate": float(w.mean()),
            "warn_only_rate": float((f & ~w).mean()),
            "flags_per_100h": float(100 * f.mean()), "withholds_per_100h": float(100 * w.mean()),
            "useful_alert_hours": int((a & useful).sum()),
            "useful_alerts_withheld": int((a & useful & w).sum()),
            "useful_alerts_withheld_rate": float((a & useful & w).sum() / max(1, (a & useful).sum()))}


def latency(win: pd.DataFrame, det_fault: dict, mask: np.ndarray, hour: np.ndarray) -> dict:
    """Hours from first modified hour to first attributable flag at or after it, within window + 24 h."""
    out = []
    for r in win.itertuples():
        rows = np.arange(r.row0, r.row1 + 1)
        mod = rows[mask[rows]]
        if len(mod) == 0:
            continue
        first = mod[0]
        stop = min(first + 24, len(hour) - 1)
        span = np.arange(first, stop + 1)
        # On the contiguous hourly grid a stay boundary resets the hour counter.
        span = span[hour[span] == hour[first] + span - first]
        hit = span[det_fault["flag"][span]]
        out.append(hour[hit[0]] - hour[first] if len(hit) else np.nan)
    a = np.asarray(out, float)
    return {"n_windows": int(len(a)), "detected_within_24h": int(np.isfinite(a).sum()),
            "median_latency_h": float(np.nanmedian(a)) if np.isfinite(a).any() else float("nan")}


def persistence(win, clean_alert, fault_alert, useful, trust_fault, n_rows, pid) -> dict:
    """Silent post-window contamination over end+1 .. end+24 h (same patient)."""
    ca, xa = np.asarray(clean_alert, bool), np.asarray(fault_alert, bool)
    pid = np.asarray(pid)
    tot = silent = 0
    for r in win.itertuples():
        a, b = r.row1 + 1, min(r.row1 + 24, n_rows - 1)
        if a > b:
            continue
        rows = np.arange(a, b + 1)
        rows = rows[pid[rows] == r.patient_id]
        d = danger_mask(ca[rows], xa[rows], useful[rows])
        tot += int(d.sum())
        silent += int((d & (np.asarray(trust_fault)[rows] == "HIGH")).sum())
    return {"post_window_danger_hours": tot, "post_window_silent_danger_hours": silent}
