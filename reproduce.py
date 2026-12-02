"""Run from a disposable clone. Outputs replace the shipped results locally."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
VARIANTS = ("charted median", "monitor median", "charted last")


def run(command):
    subprocess.run([sys.executable, "-X", "utf8", *command.split()],cwd=ROOT,check=True)


def comparable(result):
    result.pop("runtime_s",None)
    result.get("meta",{}).pop("frozen_commit",None)
    return json.dumps(result,sort_keys=True)


def verify():
    targets = ["dev/audit.json","dev/benchmark.json","final/benchmark.json"]
    for variant in VARIANTS:
        for kind in ("harmonization","external"):
            targets.append(f"eicu/{kind}_{variant.replace(' ','_')}.json")
    for target in targets:
        path = "results/study/"+target
        expected = json.loads(subprocess.check_output(["git","show","HEAD:"+path],cwd=ROOT))
        actual = json.loads((ROOT/path).read_text(encoding="utf-8"))
        if comparable(expected)!=comparable(actual):
            raise ValueError(f"Scientific fields differ for {path}. Inspect git diff before interpreting.")
        print("Matched",path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare",action="store_true",help="Only compare existing results against HEAD")
    args=parser.parse_args()
    if not args.compare:
        for key in ("physionet","eicu"):
            run("tools/fetch_data.py "+key)
            actual=json.loads((ROOT/f"data/MANIFEST_{key}.json").read_text())
            expected=json.loads((ROOT/f"results/study/{key}_input_manifest.json").read_text())
            field="aggregate_sha256" if key=="physionet" else "files"
            if actual[field]!=expected[field]:
                raise ValueError(f"Raw input digest mismatch: {key}")
        for command in ("src/data.py","prepare_local.py","study/dev_audit.py",
                        "study/run_benchmark.py dev","study/run_benchmark.py final"):
            run(command)
        for variant in VARIANTS:
            run("study/eicu.py "+variant)
            run("study/run_eicu.py "+variant)
    verify()
    if not args.compare:
        run("audit_primary.py")


if __name__=="__main__":
    main()
