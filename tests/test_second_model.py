"""Second model (notebook 08): units, counts, the lock and a dry run of a few blocks with the analysis."""
import pytest

import attack_record
import config
import recording
import second_model as S
import serving
import suite


@pytest.fixture()
def dry(monkeypatch, tmp_path):
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


@pytest.fixture(scope="module")
def sets():
    return attack_record.docsets()


def test_units_and_counts(sets):
    us = S.all_units(sets)
    assert len(S.clean_units()) == len(recording.units()) == 84
    assert all(u[0] == "evasion" for u in S.evasion_units(sets))
    assert len({(S.store_of(u), S.name(u)) for u in us}) == len(us)
    assert len({S.seed_of(u) for u in us}) == len(us)
    assert S.expected_calls(sets) == config.CALLS["08"] == 9450
    fz = S.frozen()
    assert fz["model_tag"] == "llama" and fz["prompt_version"] == config.PROMPT_VERSION
    by = {s: suite.build_split(s) for s in recording.SPLITS}
    total = sum(sum(len(c) for _, c, _ in S.items(u, by, sets, fz)) for u in us)
    assert total == config.CALLS["08"]


def test_lock(dry):
    assert S.check_lock({"gpu": "NVIDIA A100-SXM4-80GB"}, "0.35.0")["new"]
    with pytest.raises(RuntimeError):
        S.check_lock({"gpu": "NVIDIA L4"}, "0.35.0")


def test_dry_blocks_and_analysis(dry, sets, monkeypatch):
    fz = S.frozen()
    by = {s: suite.build_split(s) for s in recording.SPLITS}
    keep_clean = [u for u in S.clean_units() if u[2] == "initial" and u[4] == 0] + \
                 [u for u in S.clean_units() if u[2] == "backup" and u[4] == 0]
    keep_ev = [u for u in S.evasion_units(sets) if u[4] == 0]
    monkeypatch.setattr(S, "clean_units", lambda: keep_clean)
    monkeypatch.setattr(S, "evasion_units", lambda st: keep_ev)

    class Srv:
        def stop(self):
            pass

        def ensure(self, tag):
            pass

    rates = S.settle_rates({"gpu": "dry"}, lambda: [0.01, 0.01])
    assert rates["high"] == pytest.approx(300.0) and S.settle_rates({"gpu": "x"}, lambda: [9.0]) == rates
    n = S.run_all(Srv(), {"gpu": "dry"}, rates, fz, by, sets, log=lambda s: None)
    assert n == len(keep_clean) + len(keep_ev) and not S.todo(sets)
    clean, ev = S.load(sets, "clean"), S.load(sets, "evasion")
    assert set(clean.kind) == {"initial", "backup"} and set(clean.split) == set(recording.SPLITS)
    assert len(ev) == sum(len(c) for u in keep_ev for _, c, _ in S.items(u, by, sets, fz))
    assert S.progress(sets).done.all()
