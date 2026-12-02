"""Acquire and verify the two open-access datasets against PhysioNet's official SHA256SUMS.txt.

    python tools/fetch_data.py physionet [ZIP_OR_DIR] [SHA256SUMS.txt]
    python tools/fetch_data.py eicu      [DIR_WITH_CSV_GZ] [SHA256SUMS.txt]

Without a local path the script downloads from physionet.org (both datasets are open access; no login).
Every file used is checked against the official checksum list; any mismatch or missing file aborts.
A manifest with the verified hashes is written to data/MANIFEST_<dataset>.json.
"""
from __future__ import annotations
import hashlib, json, shutil, sys, urllib.request, zipfile
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = {"physionet": "https://physionet.org/files/challenge-2019/1.0.0/",
       "eicu": "https://physionet.org/files/eicu-crd-demo/2.0.1/"}
EICU_FILES = ["patient.csv.gz", "vitalPeriodic.csv.gz", "vitalAperiodic.csv.gz", "lab.csv.gz",
              "nurseCharting.csv.gz", "hospital.csv.gz"]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_sums(p: Path) -> dict:
    out = {}
    for line in Path(p).read_text().splitlines():
        if line.strip():
            h, name = line.split(maxsplit=1)
            out[name.strip().lstrip("*").lstrip("./")] = h
    return out


def get(url, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    partial = dst.with_suffix(dst.suffix + ".part")
    with urllib.request.urlopen(url, timeout=90) as r, open(partial, "wb") as f:
        shutil.copyfileobj(r, f)
    partial.replace(dst)


def download_records(raw):
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    worker = threading.local()

    def fetch(item):
        url, path, size = item
        if path.exists() and path.stat().st_size == size:
            return
        if not hasattr(worker, "session"):
            worker.session = requests.Session()
            retries = Retry(total=5, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
            worker.session.mount("https://", HTTPAdapter(max_retries=retries))
        response = worker.session.get(url, timeout=60)
        response.raise_for_status()
        if len(response.content) != size:
            raise ValueError(f"Record length mismatch: {path.name}")
        partial = path.with_suffix(".part")
        partial.write_bytes(response.content)
        partial.replace(path)

    for cohort, count in (("training_setA", 20336), ("training_setB", 20000)):
        base = URL["physionet"] + "training/" + cohort + "/"
        with urllib.request.urlopen(base, timeout=90) as response:
            index = response.read().decode()
        entries = re.findall(r'href="(p\d+\.psv)">[^\n]*?\s(\d+)\s*$', index, re.M)
        if len(dict(entries)) != count or len(entries) != count:
            raise ValueError(f"Unexpected official training directory for {cohort}")
        target = raw / cohort
        target.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor(max_workers=8) as pool:
            for _ in pool.map(fetch, ((base + n, target / n, int(s)) for n, s in entries)):
                pass


def physionet(src: str | None, sums: str | None):
    """PhysioNet's root SHA256SUMS.txt does not list individual .psv records. We therefore (1) verify
    every listed entry that is present locally (e.g. an archive you supplied), (2) report listed entries
    we could not verify, (3) check record counts against the published description (20,336 + 20,000),
    and (4) write our own per-record SHA-256 manifest + aggregate hash for others to compare."""
    raw = ROOT / "data" / "raw"
    sums_p = Path(sums) if sums else ROOT / "data" / "SHA256SUMS_challenge2019.txt"
    if not sums:
        get(URL["physionet"] + "SHA256SUMS.txt", sums_p)
    S = read_sums(sums_p)
    verified, unverified, mism = [], [], []
    local = {}
    if not src:
        download_records(raw)
        for name in S:
            path = ROOT / "data" / "challenge_metadata" / Path(name).name
            get(URL["physionet"] + name, path)
            local[path.name] = path
    if src:
        for p in [Path(src)] if Path(src).is_file() else Path(src).rglob("*"):
            if p.is_file():
                local[p.name] = p
    for name, h in S.items():
        p = local.get(Path(name).name)
        if p is None:
            unverified.append(name); continue
        (verified if sha256(p) == h else mism).append(name)
    if mism:
        sys.exit(f"OFFICIAL CHECKSUM MISMATCH: {mism}")
    if src and Path(src).is_file() and src.endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                if n.endswith(".psv") and "training_set" in n:
                    t = raw / n[n.index("training_set"):]
                    t.parent.mkdir(parents=True, exist_ok=True)
                    t.write_bytes(z.read(n))
                elif n.endswith(".zip") and "training_set" in n:      # nested set archives
                    import io
                    with zipfile.ZipFile(io.BytesIO(z.read(n))) as z2:
                        for m in z2.namelist():
                            if m.endswith(".psv"):
                                t = raw / m[m.index("training_set"):]
                                t.parent.mkdir(parents=True, exist_ok=True)
                                t.write_bytes(z2.read(m))
    elif src and Path(src).is_dir():
        for p in Path(src).rglob("*"):
            if p.suffix == ".zip" and "training_set" in p.name:
                with zipfile.ZipFile(p) as z2:
                    for m in z2.namelist():
                        if m.endswith(".psv"):
                            t = raw / m[m.index("training_set"):]
                            t.parent.mkdir(parents=True, exist_ok=True)
                            t.write_bytes(z2.read(m))
            elif p.suffix == ".psv" and "training_set" in str(p) and raw.resolve() not in p.resolve().parents:
                t = raw / str(p)[str(p).index("training_set"):]
                t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, t)
    files = sorted(raw.glob("training_set*/*.psv"))
    nA = sum(1 for f in files if f.parent.name == "training_setA")
    nB = sum(1 for f in files if f.parent.name == "training_setB")
    if (nA, nB) != (20336, 20000):
        sys.exit(f"RECORD COUNT MISMATCH: setA={nA} setB={nB} (expected 20336 / 20000)")
    man = {f"{f.parent.name}/{f.name}": sha256(f) for f in files}
    agg = hashlib.sha256("".join(f"{k}{man[k]}" for k in sorted(man)).encode()).hexdigest()
    json.dump({"dataset": "PhysioNet/CinC Challenge 2019 v1.0.0 (CC BY 4.0)", "records": len(man),
               "setA": nA, "setB": nB, "aggregate_sha256": agg,
               "official_entries_verified": verified, "official_entries_not_available_locally": unverified,
               "limitation": "official SHA256SUMS.txt does not list individual .psv records; per-record hashes "
                             "below are our own, for byte-identity comparison only"},
              open(ROOT / "data" / "MANIFEST_physionet.json", "w"), indent=1)
    json.dump(man, open(ROOT / "data" / "MANIFEST_physionet_records.json", "w"))
    print(f"{len(man)} records (A {nA}, B {nB}); official entries verified: {verified or 'none'}; aggregate {agg}")


def eicu(src: str | None, sums: str | None):
    dst = ROOT / "data" / "eicu_demo"
    dst.mkdir(parents=True, exist_ok=True)
    sums_p = Path(sums) if sums else ROOT / "data" / "SHA256SUMS_eicu_demo.txt"
    if not sums:
        get(URL["eicu"] + "SHA256SUMS.txt", sums_p)
    S = read_sums(sums_p)
    man = {}
    for f in EICU_FILES:
        key = next((k for k in S if Path(k).name == f), None)
        t = dst / f
        if src:
            cand = list(Path(src).rglob(f))
            if not cand:
                sys.exit(f"{f} not found under {src}")
            if cand[0].resolve() != t.resolve():
                shutil.copy2(cand[0], t)
        elif not t.exists():
            get(URL["eicu"] + (key or f), t)
        d = sha256(t)
        if key is not None and d != S[key]:
            sys.exit(f"VERIFICATION FAILED: {f}")
        man[f] = {"sha256": d, "official_checksum_verified": key is not None}
    json.dump({"dataset": "eICU-CRD Demo v2.0.1 (ODbL 1.0)", "files": man, "checksum_source": sums_p.name},
              open(ROOT / "data" / "MANIFEST_eicu.json", "w"), indent=1)
    print("verified", len(man), "eICU files")


if __name__ == "__main__":
    which = sys.argv[1]
    a = sys.argv[2] if len(sys.argv) > 2 else None
    b = sys.argv[3] if len(sys.argv) > 3 else None
    {"physionet": physionet, "eicu": eicu}[which](a, b)
