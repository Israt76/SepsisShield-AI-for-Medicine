"""Input-integrity detectors compared in the validation study (protocol v1).

Every detector maps raw hourly rows (sorted by patient_id, hour; RangeIndex) to two hour-level
booleans with identical meaning across methods:
    withhold  -> the prediction would be withheld this hour (SepsisShield trust == LOW)
    flag      -> warn OR withhold (SepsisShield trust != HIGH)

Information isolation: detectors receive ONLY the (possibly corrupted) raw rows of the hours up to
and including the current hour. They never see the clean record, the fault mask, outcome labels or
future rows. `tests/test_study.py` checks causality and that no detector reads SepsisLabel.

Score-based baselines are turned into decisions with two thresholds fitted on DEVELOPMENT clean
data (validation patients) so that their clean withhold and clean flag rates match the reference
SepsisShield's rates on the same development hours ("matched burden"). Flags of every baseline are
kept for 6 h after the triggering hour, exactly like the reference `input_alert` persistence, so the
comparison is between detection rules, not between persistence policies.
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import integrity  # noqa: E402
from data import VITALS, LABS  # noqa: E402

V7 = ["HR", "O2Sat", "Temp", "SBP", "MAP", "DBP", "Resp"]
STICKY = 6
FORBIDDEN = {"SepsisLabel"}


def _strip(raw: pd.DataFrame) -> pd.DataFrame:
    return raw.drop(columns=[c for c in FORBIDDEN if c in raw.columns])


def sticky(event: np.ndarray, pid: pd.Series, hour: pd.Series, k: int = STICKY) -> np.ndarray:
    last = pd.Series(np.where(event, hour, np.nan), index=pid.index).groupby(pid, sort=False).ffill()
    return ((hour - last) <= k).fillna(False).to_numpy()


# ----------------------------------------------------------------------------- rule baselines
def range_only(raw: pd.DataFrame, icfg: dict) -> dict:
    chk = integrity.check(_strip(raw), icfg)
    w = chk["flag_implausible"].to_numpy()
    return {"withhold": w, "flag": w | sticky(w, raw["patient_id"], raw["hour"])}


def range_consistency(raw: pd.DataFrame, icfg: dict) -> dict:
    chk = integrity.check(_strip(raw), icfg)
    w = (chk["flag_implausible"] | chk["flag_inconsistent"]).to_numpy()
    f = w | chk["flag_discordant"].to_numpy()
    return {"withhold": w, "flag": f | sticky(w, raw["patient_id"], raw["hour"])}


# ----------------------------------------------------------------------------- score baselines
class RobustZ:
    """Max over variables of |x - median| / (1.4826 MAD) (training reference) and the same for the
    hour-to-hour change of vitals (vs last observed value)."""
    name = "robust_z"

    def fit(self, train_raw):
        x = train_raw[VITALS + LABS]
        self.med = x.median()
        self.mad = ((x - self.med).abs().median() * 1.4826).replace(0, np.nan).fillna(x.std())
        d = self._delta(train_raw)
        self.dmed = d.median()
        self.dmad = ((d - self.dmed).abs().median() * 1.4826).replace(0, np.nan).fillna(d.std()).clip(lower=1e-3)
        return self

    @staticmethod
    def _delta(raw):
        g = raw.groupby("patient_id", sort=False)
        prev = g[V7].ffill().groupby(raw["patient_id"], sort=False).shift(1)
        return raw[V7] - prev

    def score(self, raw):
        z = ((raw[VITALS + LABS] - self.med) / self.mad).abs()
        dz = ((self._delta(raw) - self.dmed) / self.dmad).abs()
        return np.nanmax(np.column_stack([z.fillna(0).to_numpy(), dz.fillna(0).to_numpy()]), axis=1)


class IForest:
    """Isolation Forest on last-observed vitals, their 1-h changes and last-observed key labs."""
    name = "isolation_forest"
    LABS_K = ["Lactate", "WBC", "Creatinine", "Platelets", "Bilirubin_total", "BUN", "Glucose", "Potassium"]

    def _X(self, raw):
        g = raw.groupby("patient_id", sort=False)
        ffv = g[V7].ffill()
        d = ffv - ffv.groupby(raw["patient_id"], sort=False).shift(1)
        ffl = g[self.LABS_K].ffill()
        X = pd.concat([ffv, d.add_suffix("_d"), ffl], axis=1)
        return X

    def fit(self, train_raw, n=200_000, seed=0):
        from sklearn.ensemble import IsolationForest
        X = self._X(train_raw)
        self.fill = X.median()
        Xs = X.sample(min(n, len(X)), random_state=seed).fillna(self.fill)
        self.m = IsolationForest(n_estimators=200, random_state=seed, n_jobs=-1).fit(Xs.to_numpy())
        return self

    def score(self, raw):
        return -self.m.score_samples(self._X(raw).fillna(self.fill).to_numpy())


class PersonalTemporal:
    """Patient-specific temporal anomaly (median/MAD of the patient's own previous 12 observed hours),
    max over vitals. A floor on the scale stops perfectly stable patients from dividing by ~0."""
    name = "personal_temporal"
    FLOOR = {"HR": 3, "O2Sat": 1, "Temp": 0.2, "SBP": 5, "MAP": 4, "DBP": 4, "Resp": 2}

    def fit(self, train_raw):
        return self

    def score(self, raw):
        pid = raw["patient_id"]
        out = []
        for c in V7:
            obs = raw.loc[raw[c].notna(), c]
            # One column per preceding observation. Missing grid hours do not
            # consume one of the twelve observations in the protocol.
            grouped = obs.groupby(pid.loc[obs.index], sort=False)
            history = pd.concat([grouped.shift(i) for i in range(1, 13)], axis=1)
            median = history.median(axis=1)
            mad = history.sub(median, axis=0).abs().median(axis=1)
            scale = (mad * 1.4826).clip(lower=self.FLOOR[c])
            deviation = ((obs - median).abs() / scale).where(history.count(axis=1) >= 3)
            out.append(deviation.reindex(raw.index).fillna(0).to_numpy())
        return np.max(np.column_stack(out), axis=1)


# ----------------------------------------------------------------------------- matching
def sticky_rate(score, thr, pid, hour):
    e = score > thr
    return float(sticky(e, pid, hour).mean())


def fit_thresholds(score: np.ndarray, pid: pd.Series, hour: pd.Series, target_w: float, target_f: float):
    """Withhold threshold: clean withhold rate == target_w. Flag threshold: clean rate of the 6-h sticky
    flag == target_f (bisection on score quantiles). Fitted on development clean hours only."""
    t_w = float(np.quantile(score, 1 - target_w))
    lo, hi = 0.0, 1.0       # quantile space
    for _ in range(40):
        mid = (lo + hi) / 2
        r = sticky_rate(score, np.quantile(score, mid), pid, hour)
        if r > target_f:
            lo = mid
        else:
            hi = mid
    t_f = float(np.quantile(score, hi))
    return t_w, min(t_f, t_w)


def apply_thresholds(score, t_w, t_f, pid, hour) -> dict:
    w = score > t_w
    f = sticky(score > t_f, pid, hour) | w
    return {"withhold": w, "flag": f}


def from_trust(trust: np.ndarray) -> dict:
    trust = np.asarray(trust)
    return {"withhold": trust == "LOW", "flag": trust != "HIGH"}
