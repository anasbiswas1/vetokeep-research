"""Calibrate and freeze on stand-in records written to CSV and read back (the notebook 02 file format)."""
import json

import numpy as np

import config
import freeze
import replay
import standin
import suite


def _records(tmp_path):
    docs = [d for s in ("fit", "cal", "test_in", "test_out") for d in suite.build_split(s)]
    ini = standin.record(docs, pass_name="initial").assign(kind="initial")
    bak = standin.record(docs, pass_name="backup").assign(kind="backup")
    path = tmp_path / "02_records.csv"
    import pandas as pd
    pd.concat([ini, bak]).to_csv(path, index=False)
    return path


def test_round_trip_and_freeze(tmp_path):
    path = _records(tmp_path)
    ini, bak = freeze.load_records(path)
    assert np.isinf(ini.t).any() or (ini.verdict != config.MALFORMED).all()
    comp = freeze.completeness(ini, bak)
    assert comp["ok"] and comp["splits"]["cal"]["initial"]["documents"] == 450
    tables, knobs, fit_cases = freeze.freeze(ini, bak)
    assert set(knobs) >= {"tau_open", "tau_closed", "hedge", "target_p95"} and len(fit_cases) == 150
    d = freeze.tables_dict(tables)
    json.dumps(d)
    back = freeze.tables_from_dict(json.loads(json.dumps(d)))
    assert back.D == tables.D and back.admitted == tables.admitted and back.Db == tables.Db
    case = replay.cases(ini, bak, tables.split_value, "test_in")[0]
    assert back.params(case) == tables.params(case)
    view = freeze.calibration_view(ini, bak, tables)
    assert view["documents"] == 450 and view["released"] + view["blocked"] + view["deferred"] == 450
    cf = freeze.claim_file(tables, knobs, freeze.file_sha(path), comp)
    assert cf["records"]["complete"] and set(cf["claims"]) == {"C1", "C2", "C3", "C4", "C5"}
    assert len(freeze.cell_counts(ini, tables.split_value))


def test_incomplete_records_are_flagged(tmp_path):
    ini, bak = freeze.load_records(_records(tmp_path))
    assert not freeze.completeness(ini.iloc[5:], bak)["ok"]
