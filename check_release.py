"""Run release checks against all reachable Git objects and the deployed replay."""
from pathlib import Path
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/"study"))
from run_benchmark import assert_frozen
from build_demo import traces

assert_frozen()
for tag, snapshot in json.loads((ROOT/"source_map.json").read_text()).items():
    commit = subprocess.check_output(["git","rev-parse",tag+"^{commit}"],text=True).strip()
    assert commit == snapshot["public_reconstruction"]
    for path, expected in snapshot["git_blob_ids"].items():
        observed = subprocess.check_output(["git","rev-parse",tag+":"+path],text=True).strip()
        assert observed==expected, (tag,path)
objects = subprocess.check_output(["git","rev-list","--objects","--all"], text=True).splitlines()
for line in objects:
    oid, _, name = line.partition(" ")
    if not name:
        continue
    suffix = Path(name).suffix.lower()
    if name.startswith("data/") or suffix in {".parquet",".csv",".tsv",".gz",".psv",".zip",".bundle",".sqlite",".db"}:
        raise ValueError(f"Patient-level or archive file in Git history: {name}")
    if suffix in {".json",".py",".md",".js",".html",".yml"}:
        blob = subprocess.check_output(["git","cat-file","blob",oid])
        if re.search(rb"\bp[01]\d{5}\b",blob):
            raise ValueError(f"Possible Challenge identifier in {name}")
        if suffix==".json" and re.search(rb'"(patient_id|patientunitstayid|uniquepid)"\s*:',blob):
            raise ValueError(f"Patient key in {name}")

saved = (ROOT/"docs/trace.js").read_text(encoding="utf-8")
assert json.loads(saved.removeprefix("const replay = ").strip().removesuffix(";")) == traces()
internal = json.loads((ROOT/"results/study/final/benchmark.json").read_text())
external = json.loads((ROOT/"results/study/eicu/external_charted_median.json").read_text())
primary = internal["pooled"]["attr_flag|danger"]
reference = "sepsisshield_v1"
baseline = internal["meta"]["primary_comparator"]
gain = primary["diffs"][f"{reference} - {baseline}"]["diff"]
provenance = internal["pooled"]["amend1:flag|contaminated"]["diffs"]["sepsisshield_v2a - v1_timeout_matched"]["diff"]
withheld = external["E1_clean_burden"][reference]["withhold"]["rate"]
claims = [f"{primary['methods'][k]['count']:,}/{primary['denominator_hours']:,}" for k in (reference,baseline)]
claims += [f"{gain*100:+.2f}",f"{provenance*100:.2f}",f"{withheld*100:.2f}%"]
for path in ("README.md","DEVPOST.md","docs/validation_study.md"):
    text = (ROOT/path).read_text(encoding="utf-8")
    for value in claims:
        assert value in text, (path,value)
print("Release history, frozen inputs and synthetic replay verified.")
