"""Independent reference-count and paired-interval check from local hourly decisions."""
import json
import numpy as np
import pandas as pd
from pathlib import Path

directory = Path(__file__).resolve().parent / "results/study/final"
result=json.loads((directory/"benchmark.json").read_text())
x=pd.read_parquet(directory/"hour_tables.parquet", columns=["kind","method","patient_id","danger","attr_flag"])
x=x[(x.kind!="none") & x.danger]
g=x.groupby(["patient_id","method"]).attr_flag.agg(["size","sum"]).unstack()
methods=g["sum"].columns
assert (g["size"].max(axis=1)==g["size"].min(axis=1)).all()
num=g["sum"].to_numpy()
den=g["size"].iloc[:,0].to_numpy()
weights=np.random.default_rng(20261204).integers(0,len(g),size=(1000,len(g)))
rates=np.stack([num[idx].sum(axis=0)/den[idx].sum() for idx in weights])
primary=result["pooled"]["attr_flag|danger"]
assert den.sum()==primary["denominator_hours"]
for key in primary["holm"]:
    left,right=key.split(" - ")
    difference=rates[:,methods.get_loc(left)]-rates[:,methods.get_loc(right)]
    interval=np.quantile(difference,[.025,.975])
    np.testing.assert_allclose(interval,primary["diffs"][key]["ci"],rtol=0,atol=1e-14)
    assert (difference>0).all()
print("All 6 paired primary intervals matched; no opposite-tail or tied replicates.")
