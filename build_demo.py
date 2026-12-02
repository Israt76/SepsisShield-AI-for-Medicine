"""Precompute a browser replay from two synthetic sequences using the frozen model."""
import json
from pathlib import Path
from synthetic import fixture
import pipeline
from study.provenance import v2

ROOT = Path(__file__).resolve().parent


def traces():
    baseline = fixture().iloc[:48].copy()
    baseline.loc[12, "Temp"] = 37.
    baseline.loc[13:22, "Temp"] = float("nan")
    data = {}
    for name in ("original", "fault"):
        raw = baseline.copy()
        if name == "fault":
            raw.loc[12, "Temp"] = 98.6
        scored, _ = pipeline.score(raw)
        variants = v2(raw, scored)
        trace = []
        for i, row in enumerate(scored.itertuples()):
            def state(flag, low):
                return "Withhold" if low else "Warn" if flag else "Show"
            states = [state(row.trust!="HIGH", row.trust=="LOW")]
            for version in ("sepsisshield_v2a","sepsisshield_v2b"):
                d = variants[version]
                states.append(state(d["flag"][i],d["withhold"][i]))
            trace.append({"temperature": None if 13<=i<=22 else round(float(raw.Temp.iloc[i]),1),
                          "states":states, "risk":round(100*row.risk,2) if states[0]!="Withhold" else None})
        data[name] = trace
    return data


if __name__ == "__main__":
    target = ROOT / "docs/trace.js"
    target.write_text("const replay = "+json.dumps(traces(),allow_nan=False)+";\n",encoding="utf-8")
