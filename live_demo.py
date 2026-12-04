"""Run the frozen SepsisShield pipeline live on the invented demo chart and print its decisions.

    python live_demo.py

Nothing is precomputed or read from data files: the synthetic chart is built in memory,
scored by the five frozen LightGBM models and the frozen integrity layer, and the
provenance variants are applied. The printed numbers are the ones the web replay shows.
"""
import time
from build_demo import traces

t0 = time.time()
tr = traces()                                  # scores both charts with the frozen pipeline
fmt = lambda v: "No reading" if v is None else f"{v:.1f} °C"
risk = lambda r: "withheld" if r is None else f"{r:.2f}%"
print("SepsisShield · frozen five-model pipeline · invented ICU chart\n")
print(f"{'hour':>4}  {'input':<9} {'temperature':<12} {'risk':<9} {'reference':<10} {'v2a':<9} v2b")
for h, label in [(12, "original"), (12, "fault"), (20, "fault"), (20, "original"), (23, "fault"), (36, "fault")]:
    row = tr[label][h]
    s = row["states"]
    print(f"{h:>4}  {label:<9} {fmt(row['temperature']):<12} {risk(row['risk']):<9} {s[0]:<10} {s[1]:<9} {s[2]}")
print(f"\nscored 96 patient-hours in {time.time() - t0:.1f} s")
