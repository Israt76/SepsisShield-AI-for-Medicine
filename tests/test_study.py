"""Tests for the pre-registered validation study (study/). Run without raw data (uses simulated ICU sequences and small synthetic eICU tables)."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "study"))
import pipeline, integrity  # noqa: E402
import faults, detectors as D, endpoints as E  # noqa: E402
import run_benchmark as RB  # noqa: E402


@pytest.fixture(scope="module")
def raw():
    from synthetic import fixture
    return fixture()


@pytest.fixture(scope="module")
def setup(raw):
    learned = RB.fit_baselines(raw)
    sc, _ = pipeline.score(raw)
    m = RB.match_thresholds(raw, sc, learned)
    return learned, sc, m


@pytest.mark.parametrize("kind", ["none"] + faults.KINDS)
def test_faults_never_create_or_delete_observations(raw, kind):
    fr, mask, modv, win = faults.inject(raw, kind, np.random.default_rng(0))
    num = [c for c in raw.columns if c not in ("patient_id", "hospital", "hour", "SepsisLabel")]
    assert (fr[num].notna() == raw[num].notna()).all().all()
    changed = ~np.isclose(fr[num].to_numpy(float), raw[num].to_numpy(float), equal_nan=True).all(axis=1)
    if kind == "none":
        assert not changed.any()
    else:
        assert (changed == mask).all()                    # mask marks exactly the modified rows
        assert changed.any()
    assert list(fr.columns) == list(raw.columns)          # no clean copy / fault location leaks into the frame
    assert (fr["SepsisLabel"] == raw["SepsisLabel"]).all()


def test_fault_rules_deterministic(raw):
    a = faults.inject(raw, "simultaneous", np.random.default_rng(5))[0]
    b = faults.inject(raw, "simultaneous", np.random.default_rng(5))[0]
    pd.testing.assert_frame_equal(a, b)


def test_detectors_do_not_read_labels(raw, setup):
    learned, sc, m = setup
    icfg = integrity.load_cfg()
    flipped = raw.assign(SepsisLabel=1 - raw["SepsisLabel"])
    a, _ = RB.all_methods(raw, sc, icfg, learned, m["thresholds"])
    b, _ = RB.all_methods(flipped, sc, icfg, learned, m["thresholds"])
    for k in a:
        assert (a[k]["flag"] == b[k]["flag"]).all() and (a[k]["withhold"] == b[k]["withhold"]).all(), k


def test_detectors_are_causal(raw, setup):
    learned, _, m = setup
    icfg = integrity.load_cfg()
    cut = raw[raw["hour"] <= 20].reset_index(drop=True)
    full_sc, _ = pipeline.score(raw)
    cut_sc, _ = pipeline.score(cut)
    a, _ = RB.all_methods(raw, full_sc, icfg, learned, m["thresholds"])
    b, _ = RB.all_methods(cut, cut_sc, icfg, learned, m["thresholds"])
    keep = (raw["hour"] <= 20).to_numpy()
    for k in a:
        assert (a[k]["flag"][keep] == b[k]["flag"]).all(), k


def test_matched_burden(raw, setup):
    learned, sc, m = setup
    det, _ = RB.all_methods(raw, sc, integrity.load_cfg(), learned, m["thresholds"])
    for k in ("robust_z", "isolation_forest", "personal_temporal", "ensemble_disagreement"):
        assert abs(det[k]["withhold"].mean() - m["target_withhold"]) < 0.004, k
        assert abs(det[k]["flag"].mean() - m["target_flag"]) < 0.01, k


def test_exposure_causality(raw):
    sc, _ = pipeline.score(raw)
    for kind in faults.KINDS:
        fr, mask, _, _ = faults.inject(raw, kind, np.random.default_rng(3))
        fs, _ = pipeline.score(fr)
        first = pd.Series(np.where(mask, raw.index, np.nan)).groupby(raw["patient_id"]).transform("min")
        pre = raw.index.to_numpy() < first.fillna(np.inf).to_numpy()
        assert not ((sc["alert"].to_numpy() != fs["alert"].to_numpy()) & pre).any(), kind
        expo = E.exposure_mask(raw["patient_id"], mask)
        assert (expo >= mask).all()


def test_paired_bootstrap_and_holm():
    t = pd.DataFrame({"patient_id": np.repeat(np.arange(50), 4), "danger": True})
    a = t.assign(attr_flag=True); b = t.assign(attr_flag=np.tile([True, False], 100))
    r = E.paired_bootstrap({"a": a, "b": b}, "attr_flag", "danger", B=200)
    assert r["methods"]["a"]["rate"] == 1.0 and r["methods"]["b"]["rate"] == 0.5
    assert r["denominator_patients"] == 50 and r["denominator_hours"] == 200
    assert r["diffs"]["a - b"]["ci"][0] > 0
    h = E.holm({"x": 0.01, "y": 0.04, "z": 0.03})
    assert h == pytest.approx({"x": 0.03, "z": 0.06, "y": 0.06})


def test_danger_definition_matches_ai4s():
    useful = np.array([True, True, False, False])
    clean = np.array([True, False, False, True])
    fault = np.array([False, True, True, False])
    assert E.danger_mask(clean, fault, useful).tolist() == [True, False, True, False]


def test_eicu_harmonization_rules(tmp_path, monkeypatch):
    import eicu
    sid = "patientunitstayid"
    pd.DataFrame({sid: [1, 2, 3], "uniquepid": ["u1", "u1", "u3"], "hospitalid": [7, 7, 8], "age": ["> 89", "40", "16"],
                  "gender": ["Male", "Female", "Male"], "unittype": ["MICU", "SICU", "CCU"],
                  "hospitaladmitoffset": [-120, 0, 0], "unitdischargeoffset": [600, 300, 900]}).to_csv(tmp_path / "patient.csv.gz", index=False)
    nc = pd.DataFrame({sid: [1, 1, 1, 1, 1, 1, 1, 1], "nursingchartoffset": [10, 20, 70, 75, 75, 200, -5, 260],
                       "nursingchartcelltypevalname": ["Heart Rate", "Heart Rate", "Temperature (F)", "Non-Invasive BP Systolic",
                                                       "Invasive BP Systolic", "Heart Rate", "Heart Rate", "Respiratory Rate"],
                       "nursingchartvalue": ["80", "90", "98.6", "120", "110", "abc", "70", "18"]})
    nc.to_csv(tmp_path / "nurseCharting.csv.gz", index=False)
    pd.DataFrame({sid: [1], "observationoffset": [5], "etco2": [35.0]}).to_csv(tmp_path / "vitalPeriodic.csv.gz", index=False)
    pd.DataFrame({sid: [1, 1], "labresultoffset": [130, 130], "labname": ["creatinine", "glucose"],
                  "labresult": [1.1, 5.5], "labmeasurenamesystem": ["mg/dL", "mmol/L"]}).to_csv(tmp_path / "lab.csv.gz", index=False)
    monkeypatch.setattr(eicu, "SRC", tmp_path)
    df, rep = eicu.build(write=False)
    assert rep["exclusions"]["excluded_age_lt18_or_missing"] == 1          # the 16-year-old
    assert rep["exclusions"]["excluded_stay_lt_8h"] == 1                    # 300-min stay
    assert set(df["patient_id"]) == {"e1"} and df["Age"].iloc[0] == 90
    h = df.set_index("hour")
    assert h.loc[0, "HR"] == 85                                             # hourly median of 80, 90; offset -5 ignored
    assert np.isnan(h.loc[3, "HR"]) and np.isnan(h.loc[2, "HR"])            # non-numeric dropped, NOT forward-filled
    assert rep["charted_non_numeric_dropped"] == 1 and h.loc[4, "Resp"] == 18
    assert h.loc[1, "Temp"] == pytest.approx(37.0)                          # °F converted
    assert h.loc[1, "SBP"] == 110 and h.loc[1, "bp_source"] == "invasive"   # invasive preferred
    assert h.loc[2, "Creatinine"] == pytest.approx(1.1)
    assert h["Glucose"].isna().all() and rep["lab_values_dropped_unit_unknown"] == 1   # mmol/L glucose not guessed
    assert "SepsisLabel" not in df
    assert df["hour"].tolist() == list(range(len(df)))                      # contiguous grid, no gaps
