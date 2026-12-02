# Timing correction approved December 2, 2026

Before running the full-cohort development, final, or external benchmarks, the author approved using corrected timing for the primary analysis. At the decision point the eICU input files had been checksum verified and the PhysioNet training records were downloading. No new outcome estimates informed this amendment. Prior test-cohort exposure is disclosed in PROTOCOL_AMENDMENTS.md.

PhysioNet shifts its labels six hours earlier than operational sepsis onset. The original study placed onset six hours before the first positive label, shifting the evaluation window twelve hours earlier than the Challenge convention. Both fault placement and useful alert classification now use the existing src/metrics.py onset function. A first-row positive label uses Challenge scoring convention and does not establish a patient's true clinical onset.

The frozen study targets onset minus 12 through onset plus 3 inclusive. Sample all feasible integer start times inclusively. When a full window cannot fit, keep the first feasible start and truncate at discharge. Measure latency from the first modification through 24 hours within the same stay. These changes affect the study benchmark only. The reference algorithm, models, split, matching targets, statistical family, and historical results are preserved.

Tag protocol-v1 preserves the original fault and endpoint implementations. Tag amendment-1 preserves the provenance algorithm and disclosures. Tag amendment-2 fixes the corrected endpoint and fault definitions before development results. A later freeze-final must also match these definitions.

Source: [PhysioNet Challenge data description](https://physionet.org/content/challenge-2019/1.0.0/).
