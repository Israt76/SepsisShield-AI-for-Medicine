"""Feature-provenance-aware integrity warnings (SepsisShield v2 candidates; protocol amendment 1).

Problem (found by code reading, before any study data was processed): the shipped SepsisShield keeps a
warning for a fixed 6 h after an input flag (`input_alert`), but the model keeps using a flagged value
for longer:
    last-observed value        until the variable is measured again
    6/12-h rolling statistics  until 11 h after the value stops being the last-observed value (vitals)
    lab delta                  until the variable has been measured twice more (6 key labs)
    lab running maximum        at every later hour the lab is drawn while the flagged value is still the
                               patient's running maximum (6 key labs; pandas cummax is NaN between draws,
                               so this component is a set of draw hours, not an interval)
So the risk score can rest on a value the system itself flagged while trust has returned to HIGH.

Fix: derive the warning duration from the model's own feature definitions (src/features.py) instead of a
fixed timeout. For every flagged value (variable c, hour t) we compute its *influence horizon*: the last
hour at which any model feature can still depend on it. The rule is causal: whether hour s is inside
the horizon depends only on observations at hours <= s.

    v2a  = v1, plus REDUCED (warn) at every hour inside the influence horizon of a hard-flagged value.
    v2b  = v2a, plus LOW (withhold) while a value flagged as physically impossible, an impossible
           blood-pressure combination or a coordinated normalising shift is still the variable's
           last-observed value (i.e. still the model's *current* input).
Neither variant changes any prediction, value, threshold or model; they only extend warn/withhold.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

ROLL_VARS = ["HR", "O2Sat", "Temp", "SBP", "MAP", "Resp", "DBP"]     # src/features.py ROLL_VARS
KEY_LABS = ["Lactate", "WBC", "Creatinine", "Platelets", "Bilirubin_total", "BUN"]
ROLL_TAIL = 11                                                       # 12-h window and diff12
SHIFT_VARS = ["HR", "Resp", "Temp", "SBP", "MAP"]                    # integrity.REASSURE
FLAT_VARS = ["HR", "SBP", "Resp"]
BP_VARS = ["SBP", "DBP", "MAP"]


def _var_flags(raw: pd.DataFrame, chk: pd.DataFrame) -> tuple[dict, dict]:
    """Per variable: hours where its OBSERVED value carries a hard flag (warn set) and an impossible /
    coordinated-shift flag (withhold set)."""
    n = len(raw)
    warn, low = {}, {}

    def add(d, c, m):
        m = np.asarray(m, bool) & raw[c].notna().to_numpy()
        d[c] = d.get(c, np.zeros(n, bool)) | m

    imp = chk["implausible_vars"].fillna("").str.split()
    jmp = chk["jump_vars"].fillna("").str.split()
    for c in {v for s in imp for v in s}:
        m = imp.apply(lambda s: c in s).to_numpy()
        add(warn, c, m); add(low, c, m)
    for c in {v for s in jmp for v in s}:
        add(warn, c, jmp.apply(lambda s: c in s).to_numpy())
    for c in BP_VARS:
        add(warn, c, chk["flag_inconsistent"]); add(low, c, chk["flag_inconsistent"])
    for c in SHIFT_VARS:
        add(warn, c, chk["flag_coordinated_shift"]); add(low, c, chk["flag_coordinated_shift"])
    for c in FLAT_VARS:
        add(warn, c, chk["flag_flatline"])
    return warn, low


def _intervals(pid_codes, hour, obs, flagged, values, c, current_only):
    """For each flagged row return the last hour (inclusive) of its influence; +inf = open."""
    n = len(hour)
    rows = np.flatnonzero(flagged)
    ends = np.full(len(rows), -1.0)
    points = []
    # next observed row strictly after each row, within patient
    nxt = np.full(n, -1, dtype=np.int64)
    last = -1
    for i in range(n - 1, -1, -1):
        if i + 1 < n and pid_codes[i + 1] != pid_codes[i]:
            last = -1
        nxt[i] = last
        if obs[i]:
            last = i
    for k, r in enumerate(rows):
        n1 = nxt[r]
        end_cur = hour[n1] - 1 if n1 >= 0 else np.inf        # still the last-observed value
        if current_only:
            ends[k] = end_cur; continue
        e = end_cur
        if c in ROLL_VARS:
            e = max(e, end_cur + ROLL_TAIL)
        if c in KEY_LABS:
            n2 = nxt[n1] if n1 >= 0 else -1
            e = max(e, hour[n2] - 1 if n2 >= 0 else np.inf)    # delta uses it as the previous value
            # running maximum: until a strictly larger value is observed (if it is the max at all)
            v, ismax = values[r], True
            # is it the running max at hour t? (any earlier larger value -> never the max)
            p = r - 1
            while p >= 0 and pid_codes[p] == pid_codes[r]:
                if obs[p] and values[p] >= v and p != r:
                    ismax = values[p] < v; break
                p -= 1
            if ismax:
                q = r + 1
                while q < n and pid_codes[q] == pid_codes[r]:
                    if obs[q]:
                        if values[q] > v:
                            break
                        points.append(q)
                    q += 1
        ends[k] = e
    return rows, ends, np.asarray(points, dtype=np.int64)


def horizon_mask(raw: pd.DataFrame, flags: dict, current_only: bool) -> np.ndarray:
    pid_codes = pd.factorize(raw["patient_id"])[0]
    hour = raw["hour"].to_numpy(float)
    out = np.zeros(len(raw), bool)
    for c, f in flags.items():
        if not f.any():
            continue
        vals = raw[c].to_numpy(float)
        rows, ends, pts = _intervals(pid_codes, hour, ~np.isnan(vals), f, vals, c, current_only)
        out[pts] = True
        end_at = np.full(len(raw), -np.inf)
        end_at[rows] = ends
        run = pd.Series(end_at).groupby(pid_codes).cummax().to_numpy()   # running max of open horizons
        out |= run >= hour
    return out


def v2(raw: pd.DataFrame, scored: pd.DataFrame) -> dict:
    """Decisions of the v2 candidates for rows already scored by the frozen v1 pipeline."""
    warn_f, low_f = _var_flags(raw, scored)
    infl = horizon_mask(raw, warn_f, current_only=False)
    cur_bad = horizon_mask(raw, low_f, current_only=True)
    v1_low = (scored["trust"] == "LOW").to_numpy()
    v1_flag = (scored["trust"] != "HIGH").to_numpy()
    return {"sepsisshield_v2a": {"withhold": v1_low, "flag": v1_flag | infl},
            "sepsisshield_v2b": {"withhold": v1_low | cur_bad, "flag": v1_flag | infl | cur_bad},
            "_influence": infl, "_current_bad": cur_bad}


def feature_contamination(feats_clean: pd.DataFrame, feats_fault: pd.DataFrame, cols: list[str]) -> np.ndarray:
    """Hours where any model feature differs between the unmodified and faulted record (oracle-side
    endpoint only: never available to a detector)."""
    a = feats_clean[cols].to_numpy(float); b = feats_fault[cols].to_numpy(float)
    same = np.isclose(a, b, rtol=1e-6, atol=1e-6, equal_nan=True)
    return ~same.all(axis=1)
