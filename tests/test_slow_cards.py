"""Slow cards: what it takes for a card to be listed, what is compared with what, and that the published list is sound."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from website_utils import fault_ledger, generate_web_data, slow_cards

ROOT = Path(__file__).resolve().parents[1]


def run(card, test, score, machine="AWS small", mode="normal", driver="1.0.0"):
    return dict(card=card, gpu="Example GPU", test=test, unit="GB/s", memory="99", version="1.2.4", mode=mode, score=score,
                driver=driver, clock=1000.0, temperature=60.0, machine=machine, date="2026-10-01")


def fleet(slow, cards=6, slow_score=90.0, **changes):
    """Four workloads on several cards of one model; card GPU-0 is slow on the workloads named in ``slow``."""
    return [run(f"GPU-{index}", test, slow_score if index == 0 and test in slow else 100.0 + index / 100,
                **(changes if index == 0 else {}))
            for index in range(cards) for test in ("a", "b", "c", "d")]


def test_a_card_slow_on_three_workloads_is_listed_with_its_numbers():
    cards = slow_cards.build(fleet({"a", "b", "c"}), "2026-10-02")["cards"]
    assert [card["card"] for card in cards] == ["GPU-0"]
    card = cards[0]
    assert (card["workloads_slow"], card["workloads_compared"]) == (3, 4)
    assert card["typical_shortfall_percent"] == pytest.approx(10.0, abs=0.2)
    assert card["same_machine_cards"] == 5 and card["same_driver_cards"] == 5 and card["also_at_strict_limit"]
    assert [item["test"] for item in card["slow_workloads"]] == ["a", "b", "c"]


def test_two_slow_workloads_are_not_enough():
    assert slow_cards.build(fleet({"a", "b"}), "2026-10-02")["cards"] == []


def test_a_gap_under_the_floor_is_never_slow():
    assert slow_cards.build(fleet({"a", "b", "c"}, slow_score=98.0), "2026-10-02")["cards"] == []


def test_a_profile_run_is_not_compared_with_normal_runs():
    assert slow_cards.build(fleet({"a", "b", "c"}, mode="profile"), "2026-10-02")["cards"] == []


def test_a_driver_no_other_card_ran_is_reported():
    card = slow_cards.build(fleet({"a", "b", "c"}, driver="2.0.0"), "2026-10-02")["cards"][0]
    assert card["same_driver_cards"] == 0 and card["drivers"] == ["2.0.0"]


def test_a_slow_machine_type_is_not_a_slow_card():
    runs = [run(f"GPU-small{index}", test, 90.0) for index in range(4) for test in ("a", "b", "c")]
    runs += [run(f"GPU-big{index}", test, 100.0, machine="AWS big") for index in range(6) for test in ("a", "b", "c")]
    assert slow_cards.build(runs, "2026-10-02")["cards"] == []


def test_a_repeated_record_counts_once_and_a_simulator_report_not_at_all(tmp_path):
    report = {
        "pantheon_version": "1.2.4", "timestamp": "2026-10-01 10:00:00",
        "gpu_static_info": [{"id": 0, "uuid": "GPU-aaaaaaaa", "name": "Example GPU", "driver_version": "1.0.0"}],
        "test_results": [{"Test Name": "a", "GPU ID": 0, "Score": 100, "Unit": "GB/s", "Duration (s)": 300}],
    }
    database = tmp_path / "database"
    database.mkdir()
    (database / "one.json").write_text(json.dumps(report), encoding="utf-8")
    (database / "summary.json").write_text(json.dumps(report), encoding="utf-8")
    (database / "sim.json").write_text(json.dumps(dict(report, backend="simulator")), encoding="utf-8")
    empty = tmp_path / "groups.json"
    empty.write_text('{"groups": []}', encoding="utf-8")
    assert len(slow_cards.load(database, empty, empty, generate_web_data)) == 1


def test_the_ledger_carries_the_list_that_sits_next_to_the_incidents(tmp_path):
    (tmp_path / "database").mkdir()
    (tmp_path / "slow_cards.json").write_text(json.dumps(slow_cards.build(fleet({"a", "b", "c"}), "2026-10-02")), encoding="utf-8")
    ledger = fault_ledger.build_ledger(tmp_path / "database", tmp_path / "incidents", generate_web_data)
    assert ledger["slow_cards"]["cards"][0]["card"] == "GPU-0"


def test_a_list_that_names_a_host_or_lacks_a_field_is_rejected(tmp_path):
    good = slow_cards.build(fleet({"a", "b", "c"}), "2026-10-02")
    path = tmp_path / "slow_cards.json"
    good["cards"][0]["machines"] = ["server1"]
    path.write_text(json.dumps(good), encoding="utf-8")
    with pytest.raises(ValueError, match="public file must not name a host"):
        fault_ledger.load_slow_cards(path)
    del good["cards"][0]["machines"]
    path.write_text(json.dumps(good), encoding="utf-8")
    with pytest.raises(ValueError, match="machines"):
        fault_ledger.load_slow_cards(path)


def test_the_published_list_is_valid_and_names_cards_that_are_in_the_database():
    data = fault_ledger.load_slow_cards(ROOT / "faults" / "slow_cards.json")
    assert data and data["cards"]
    wanted = {card["card"] for card in data["cards"]}
    found = set()
    for path in (ROOT / "database").rglob("*.json"):
        text = path.read_text(encoding="utf-8")
        found.update(uuid for uuid in wanted if uuid in text)
        if found == wanted:
            break
    assert found == wanted


def test_the_errors_page_says_a_slow_result_is_not_a_fault():
    page = (ROOT / "docs" / "gpu-errors.md").read_text(encoding="utf-8")
    assert "A slow result is not a fault" in page and "has not been cleared" in page
    assert 'id="faultSlowTable"' in page and 'id="faultSlowNote"' in page


@pytest.mark.skipif(shutil.which("node") is None and not os.environ.get("CI"), reason="needs Node to run the script")
def test_the_errors_page_draws_the_list_and_still_draws_what_follows_it(tmp_path):
    (tmp_path / "database").mkdir()
    (tmp_path / "database" / "one.json").write_text(json.dumps({
        "pantheon_version": "1.2.4", "timestamp": "2026-10-01 10:00:00",
        "gpu_static_info": [{"id": 0, "uuid": "GPU-aaaaaaaa", "name": "Example GPU", "driver_version": "1.0.0"}],
        "test_results": [{"Test Name": "a", "GPU ID": 0, "Score": 100, "RAS Status": "CLEAN", "RAS Error Delta": "None"}],
    }), encoding="utf-8")
    listing = slow_cards.build(fleet({"a", "b", "c"}, driver="2.0.0"), "2026-10-02")
    for name, content in (("with", listing), ("without", None)):
        if content is None:
            (tmp_path / "slow_cards.json").unlink()
        else:
            (tmp_path / "slow_cards.json").write_text(json.dumps(content), encoding="utf-8")
        ledger = tmp_path / f"{name}.json"
        fault_ledger.write_ledger(ledger, tmp_path / "database", tmp_path / "incidents", generate_web_data)
        result = subprocess.run(
            ["node", str(ROOT / "tests" / "gpu_errors_harness.js"), str(ROOT / "docs" / "js" / "gpu-errors.js"), str(ledger)],
            capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stderr
        drawn = json.loads(result.stdout)
        assert "Could not load" not in drawn["status"] and drawn["models"] == 1
        if content is None:
            assert drawn["note"] == "No list yet." and drawn["rows"] == ["No card listed."]
        else:
            assert "1 of 6 cards" in drawn["note"] and len(drawn["rows"]) == 1
            for text in ("Example GPU", "3 of 4", "a -10.0%", "ran another driver"):
                assert text in drawn["rows"][0], text
