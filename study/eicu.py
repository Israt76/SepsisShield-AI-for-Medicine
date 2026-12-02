"""Harmonise the open-access eICU-CRD Demo v2.0.1 into the PhysioNet-2019 hourly format.

Input:  data/eicu_demo/*.csv.gz (official PhysioNet files, SHA-256 verified by tools/fetch_data.py)
Output: data/processed/eicu_hourly.parquet + results/study/eicu/harmonization_report.json

Pre-specified choices (PROTOCOL.md §4):
  * Time axis: ICU hour h = floor(offset_minutes / 60) from unit admission (offset 0); h >= 0 only;
    capped at 336 h; rows from h = 0 to the last hour with any observation, never beyond unit discharge.
  * One row per (stay, hour). A cell is NaN when nothing was recorded in that hour. NOTHING is
    forward-filled or imputed here; therefore identical consecutive values are real recorded values.
  * Aggregation of several values in one hour: median (sensitivity: last value).
  * Vital-sign source (primary): nurse-charted values (nurseCharting), the closest analogue of the
    charted hourly vitals in PhysioNet 2019. Sensitivity: automated monitor stream (vitalPeriodic
    5-min medians + vitalAperiodic NIBP). The source used is recorded per run.
  * Blood pressure: the PhysioNet columns do not record the device. Primary rule: invasive (arterial)
    value if charted in that hour, else non-invasive. The chosen device is kept in bp_source.
  * Units: every lab is mapped by name AND its recorded unit (labmeasurenamesystem); values whose unit
    is not the PhysioNet unit are converted only where the conversion is exact, otherwise dropped and
    counted. Temperature charted as °F is converted to °C; the count is reported.
  * Inclusion: adult (age >= 18; "> 89" -> 90), unit stay >= 8 h, >= 1 heart-rate observation.
  * No sepsis label is created. SepsisLabel is absent from the output by design.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "eicu_demo"
OUT = ROOT / "data" / "processed" / "eicu_hourly.parquet"
REP = ROOT / "results" / "study" / "eicu"
MAXH = 336

VITALS = ["HR", "O2Sat", "Temp", "SBP", "MAP", "DBP", "Resp", "EtCO2"]
LABS = ["BaseExcess", "HCO3", "FiO2", "pH", "PaCO2", "SaO2", "AST", "BUN", "Alkalinephos", "Calcium", "Chloride",
        "Creatinine", "Bilirubin_direct", "Glucose", "Lactate", "Magnesium", "Phosphate", "Potassium",
        "Bilirubin_total", "TroponinI", "Hct", "Hgb", "PTT", "WBC", "Fibrinogen", "Platelets"]

# eICU labname -> (PhysioNet column, accepted units {unit: factor to PhysioNet unit})
LAB_MAP = {
    "Base Excess": ("BaseExcess", {"mEq/L": 1, "mmol/L": 1}),
    "HCO3": ("HCO3", {"mEq/L": 1, "mmol/L": 1}),
    "FiO2": ("FiO2", {"%": 0.01}),
    "pH": ("pH", {"": 1, "Units": 1, "units": 1}),
    "paCO2": ("PaCO2", {"mm Hg": 1, "mmHg": 1}),
    "O2 Sat (%)": ("SaO2", {"%": 1}),
    "AST (SGOT)": ("AST", {"Units/L": 1, "IU/L": 1, "U/L": 1}),
    "BUN": ("BUN", {"mg/dL": 1}),
    "alkaline phos.": ("Alkalinephos", {"Units/L": 1, "IU/L": 1, "U/L": 1}),
    "calcium": ("Calcium", {"mg/dL": 1}),
    "chloride": ("Chloride", {"mEq/L": 1, "mmol/L": 1}),
    "creatinine": ("Creatinine", {"mg/dL": 1}),
    "direct bilirubin": ("Bilirubin_direct", {"mg/dL": 1}),
    "glucose": ("Glucose", {"mg/dL": 1}),
    "lactate": ("Lactate", {"mmol/L": 1}),
    "magnesium": ("Magnesium", {"mg/dL": 1}),
    "phosphate": ("Phosphate", {"mg/dL": 1}),
    "potassium": ("Potassium", {"mEq/L": 1, "mmol/L": 1}),
    "total bilirubin": ("Bilirubin_total", {"mg/dL": 1}),
    "troponin - I": ("TroponinI", {"ng/mL": 1}),
    "Hct": ("Hct", {"%": 1}),
    "Hgb": ("Hgb", {"g/dL": 1}),
    "PTT": ("PTT", {"sec": 1}),
    "WBC x 1000": ("WBC", {"K/mcL": 1, "K/uL": 1, "x10(3)/mcL": 1}),
    "fibrinogen": ("Fibrinogen", {"mg/dL": 1}),
    "platelets x 1000": ("Platelets", {"K/mcL": 1, "K/uL": 1, "x10(3)/mcL": 1}),
}

# nurseCharting (nursingchartcelltypevalname) -> PhysioNet column
NC_MAP = {"Heart Rate": "HR", "Respiratory Rate": "Resp", "O2 Saturation": "O2Sat",
          "Temperature (C)": "Temp", "Temperature (F)": "TempF",
          "Non-Invasive BP Systolic": "nSBP", "Non-Invasive BP Diastolic": "nDBP", "Non-Invasive BP Mean": "nMAP",
          "Invasive BP Systolic": "iSBP", "Invasive BP Diastolic": "iDBP", "Invasive BP Mean": "iMAP"}
VP_MAP = {"heartrate": "HR", "respiration": "Resp", "sao2": "O2Sat", "temperature": "Temp", "etco2": "EtCO2",
          "systemicsystolic": "iSBP", "systemicdiastolic": "iDBP", "systemicmean": "iMAP"}
VA_MAP = {"noninvasivesystolic": "nSBP", "noninvasivediastolic": "nDBP", "noninvasivemean": "nMAP"}


def _read(name, usecols=None):
    p = SRC / f"{name}.csv.gz"
    if not p.exists():
        p = SRC / f"{name}.csv"
    return pd.read_csv(p, usecols=usecols, low_memory=False)


def _hourly(df, id_col, off_col, value_cols, agg):
    df = df[df[off_col] >= 0].copy()
    df["hour"] = (df[off_col] // 60).astype(int)
    df = df[df["hour"] < MAXH]
    g = df.groupby([id_col, "hour"], sort=True)[value_cols]
    if agg == "median":
        return g.median()
    return df.sort_values(off_col).groupby([id_col, "hour"])[value_cols].last()


def cohort(report):
    p = _read("patient")
    report["stays_in_demo"] = int(len(p))
    report["unique_patients_in_demo"] = int(p["uniquepid"].nunique())
    report["hospitals_in_demo"] = int(p["hospitalid"].nunique())
    age = pd.to_numeric(p["age"].replace({"> 89": "90"}), errors="coerce")
    p = p.assign(Age=age)
    steps = {}
    m = p["Age"] >= 18
    steps["excluded_age_lt18_or_missing"] = int((~m).sum()); p = p[m]
    m = p["unitdischargeoffset"] >= 8 * 60
    steps["excluded_stay_lt_8h"] = int((~m).sum()); p = p[m]
    report["exclusions"] = steps
    return p


def build(source: str = "charted", agg: str = "median", write: bool = True):
    rep = {"source": source, "aggregation": agg}
    pat = cohort(rep)
    ids = set(pat["patientunitstayid"])
    sid = "patientunitstayid"
    if source == "charted":
        nc = _read("nurseCharting", [sid, "nursingchartoffset", "nursingchartcelltypevalname", "nursingchartvalue"])
        nc = nc[nc[sid].isin(ids) & nc["nursingchartcelltypevalname"].isin(NC_MAP)]
        nc["v"] = pd.to_numeric(nc["nursingchartvalue"], errors="coerce")
        rep["charted_non_numeric_dropped"] = int(nc["v"].isna().sum())
        nc = nc.dropna(subset=["v"])
        nc["var"] = nc["nursingchartcelltypevalname"].map(NC_MAP)
        wide = nc.pivot_table(index=[sid, "nursingchartoffset"], columns="var", values="v", aggfunc="median").reset_index()
        cols = [c for c in wide.columns if c not in (sid, "nursingchartoffset")]
        vit = _hourly(wide, sid, "nursingchartoffset", cols, agg)
        vp = _read("vitalPeriodic", [sid, "observationoffset", "etco2"])
        vp = vp[vp[sid].isin(ids)]
        et = _hourly(vp, sid, "observationoffset", ["etco2"], agg).rename(columns={"etco2": "EtCO2"})
        vit = vit.join(et, how="outer")
    else:
        vp = _read("vitalPeriodic", [sid, "observationoffset", *VP_MAP])
        vp = vp[vp[sid].isin(ids)].rename(columns=VP_MAP)
        va = _read("vitalAperiodic", [sid, "observationoffset", *VA_MAP])
        va = va[va[sid].isin(ids)].rename(columns=VA_MAP)
        vit = _hourly(vp, sid, "observationoffset", list(VP_MAP.values()), agg).join(
            _hourly(va, sid, "observationoffset", list(VA_MAP.values()), agg), how="outer")
    # temperature unit
    if "TempF" in vit:
        rep["temp_charted_as_F_hours"] = int(vit["TempF"].notna().sum())
        f2c = (vit["TempF"] - 32) / 1.8
        vit["Temp"] = vit["Temp"].fillna(f2c) if "Temp" in vit else f2c
        vit = vit.drop(columns="TempF")
    # blood pressure: invasive if present that hour, else non-invasive; record the device
    for c in ("SBP", "DBP", "MAP"):
        i, n = vit.get("i" + c), vit.get("n" + c)
        i = i if i is not None else pd.Series(np.nan, index=vit.index)
        n = n if n is not None else pd.Series(np.nan, index=vit.index)
        vit[c] = i.fillna(n)
    vit["bp_source"] = np.where(vit.get("iSBP", pd.Series(np.nan, index=vit.index)).notna(), "invasive",
                                np.where(vit["SBP"].notna(), "noninvasive", ""))
    vit = vit.drop(columns=[c for c in vit.columns if c[:1] in "in" and c[1:] in ("SBP", "DBP", "MAP")])
    # labs
    lab = _read("lab", [sid, "labresultoffset", "labname", "labresult", "labmeasurenamesystem"])
    lab = lab[lab[sid].isin(ids) & lab["labname"].isin(LAB_MAP)].copy()
    lab["unit"] = lab["labmeasurenamesystem"].fillna("").astype(str).str.strip()
    rep["lab_units_seen"] = {k: g["unit"].value_counts().to_dict() for k, g in lab.groupby("labname")}
    lab["var"] = lab["labname"].map(lambda n: LAB_MAP[n][0])
    lab["factor"] = [LAB_MAP[n][1].get(u, np.nan) for n, u in zip(lab["labname"], lab["unit"])]
    rep["lab_values_dropped_unit_unknown"] = int(lab["factor"].isna().sum())
    lab = lab.dropna(subset=["factor", "labresult"])
    lab["v"] = lab["labresult"] * lab["factor"]
    lw = lab.pivot_table(index=[sid, "labresultoffset"], columns="var", values="v", aggfunc="median").reset_index()
    lcols = [c for c in lw.columns if c not in (sid, "labresultoffset")]
    labs = _hourly(lw, sid, "labresultoffset", lcols, agg)
    obs = vit.join(labs, how="outer")
    # grid: hour 0 .. last observed hour (within the unit stay)
    pat = pat.set_index(sid)
    last = obs.reset_index().groupby(sid)["hour"].max()
    disc = (pat["unitdischargeoffset"] // 60).astype(int).clip(upper=MAXH - 1)
    last = np.minimum(last, disc.reindex(last.index))
    grid = pd.MultiIndex.from_tuples([(s, h) for s, L in last.items() for h in range(int(L) + 1)], names=[sid, "hour"])
    df = obs.reindex(grid).reset_index()
    for c in VITALS + LABS:
        if c not in df:
            df[c] = np.nan
    df["bp_source"] = df["bp_source"].fillna("")
    hr_ok = df.groupby(sid)["HR"].apply(lambda s: s.notna().any())
    rep["excluded_no_hr"] = int((~hr_ok).sum())
    df = df[df[sid].isin(hr_ok[hr_ok].index)]
    p = pat.loc[df[sid].unique()]
    demo = pd.DataFrame({sid: p.index, "Age": p["Age"].to_numpy(),
                         "Gender": p["gender"].map({"Male": 1.0, "Female": 0.0}).to_numpy(),
                         "Unit1": np.where(p["unittype"].eq("MICU"), 1.0, np.where(p["unittype"].eq("SICU"), 0.0, np.nan)),
                         "Unit2": np.where(p["unittype"].eq("SICU"), 1.0, np.where(p["unittype"].eq("MICU"), 0.0, np.nan)),
                         "HospAdmTime": (p["hospitaladmitoffset"] / 60).to_numpy(),
                         "hospital": p["hospitalid"].astype(str).to_numpy(),
                         "uniquepid": p["uniquepid"].to_numpy(), "unittype": p["unittype"].to_numpy()})
    df = df.merge(demo, on=sid, how="left")
    df["ICULOS"] = df["hour"] + 1
    df["patient_id"] = "e" + df[sid].astype(str)
    df = df.sort_values(["patient_id", "hour"]).reset_index(drop=True)
    num = VITALS + LABS + ["Age", "Gender", "Unit1", "Unit2", "HospAdmTime"]
    df[num] = df[num].astype("float32")
    rep.update({"eligible_stays": int(df[sid].nunique()), "eligible_unique_patients": int(df["uniquepid"].nunique()),
                "eligible_hospitals": int(df["hospital"].nunique()), "patient_hours": int(len(df)),
                "coverage_hours_observed": {c: float(df[c].notna().mean()) for c in VITALS + LABS},
                "bp_source_hours": df["bp_source"].value_counts().to_dict(),
                "unit_types": df.drop_duplicates(sid)["unittype"].value_counts().to_dict(),
                "variables_never_observed": [c for c in VITALS + LABS if df[c].isna().all()]})
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        REP.mkdir(parents=True, exist_ok=True)
        df.to_parquet(OUT if source == "charted" and agg == "median" else OUT.with_name(f"eicu_hourly_{source}_{agg}.parquet"), index=False)
        json.dump(rep, open(REP / f"harmonization_{source}_{agg}.json", "w"), indent=1, default=str)
    return df, rep


if __name__ == "__main__":
    import sys
    build(*(sys.argv[1:3] if len(sys.argv) > 2 else ("charted", "median")))
