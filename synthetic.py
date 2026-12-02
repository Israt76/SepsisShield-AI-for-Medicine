"""Invented inputs for the public demo and tests. No data files are read."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from data import VITALS, LABS


def fixture():
    rng = np.random.default_rng(81)
    frames = []
    for i in range(52):
        h = np.arange(48)
        x = pd.DataFrame(np.nan, index=h, columns=VITALS+LABS)
        x["patient_id"] = f"synthetic-{i:02}"
        x["hour"] = h
        x["hospital"] = "synthetic"
        x["Age"], x["Gender"] = 55+i%18, i%2
        x["Unit1"], x["Unit2"], x["HospAdmTime"] = 1., 0., -4.
        x["ICULOS"] = h + 1
        x["SepsisLabel"] = ((i%7==1) & (h>=30)).astype(int)
        for c,center,sd in [("HR",84,7),("O2Sat",97,.8),("Resp",17,2),("Temp",37,.22),
                            ("SBP",118,7),("DBP",69,5),("MAP",85,4)]:
            x[c] = rng.normal(center,sd,len(h))
        for c,center in [("WBC",8),("Creatinine",1),("BUN",14),("Glucose",105),
                         ("Lactate",1.3),("Platelets",220),("Potassium",4.2),("Bilirubin_total",.7)]:
            x.loc[h%6==0,c] = rng.uniform(.8,1.2,8)*center
        if i%5==2:
            x.loc[15,"Temp"] = 98.6
        frames.append(x)
    return pd.concat(frames,ignore_index=True)
