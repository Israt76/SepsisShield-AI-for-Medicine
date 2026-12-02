"""Reconstruct the two private runner dependencies locally from official data."""
import hashlib
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
import pipeline
from train import split_patients

raw = pd.read_parquet(ROOT / "data/processed/hourly.parquet")
test = sorted(split_patients(raw)[2])
digest = hashlib.sha256("\n".join(test).encode()).hexdigest()
if digest != "a2beb1b4e0712d3e1b080aee0bd4fbc1330643032c8ddd427e2699c7aa7e0f54":
    raise ValueError("The patient split differs from the reference")
pd.DataFrame({"patient_id":test}).to_parquet(ROOT / "results/test_patients.parquet")
scored, _ = pipeline.score(raw[raw.patient_id.isin(test)])
scored[["risk"]].rename(columns={"risk":"prob"}).to_parquet(ROOT / "results/test_predictions.parquet")
