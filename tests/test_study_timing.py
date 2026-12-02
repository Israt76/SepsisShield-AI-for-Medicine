import numpy as np
import pandas as pd

from study import endpoints, faults


def test_shifted_labels_define_the_same_onset_for_faults_and_endpoints():
    raw = pd.DataFrame({"patient_id": ["p"] * 36, "hour": range(36),
                        "SepsisLabel": np.arange(36) >= 18})
    assert faults._onsets(raw) == {"p": 24}
    assert np.flatnonzero(endpoints.useful_window(raw)).tolist() == list(range(12, 28))


def test_latency_never_crosses_a_stay_boundary():
    windows = pd.DataFrame({"row0": [0], "row1": [1]})
    flags = np.array([False, False, True])
    result = endpoints.latency(windows, {"flag": flags}, ~flags, np.array([0, 1, 0]))
    assert result["detected_within_24h"] == 0
