"""The GPU error ledger: how counters become findings, how reports become cards, and what may reach the public site."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from website_utils import fault_ledger, generate_web_data
from website_utils.ensure_generated_data import GENERATED_FILES

ROOT = Path(__file__).resolve().parents[1]
BDF = re.compile(r"\b[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\b", re.IGNORECASE)


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def finding(delta):
    return [(item["family"], item["metric"], item["severity"], item["delta"]) for item in fault_ledger.parse_delta(delta)]


# --- from a counter string to findings -----------------------------------------------------------------------------

def test_pcie_transport_counters_are_warnings_and_link_recovery_is_information():
    assert finding("vendor_ras.pcie.lcrc +2 || vendor_ras.pcie.l0_to_recovery +3") == [
        ("pcie_transport", "pcie.lcrc", "warning", 2),
        ("link_recovery", "pcie.l0_to_recovery", "info", 3),
    ]


def test_uncorrectable_and_fatal_counters_are_errors_by_the_same_words_the_tool_uses():
    assert finding("vendor_ras.ecc.errors.uncorrected.aggregate.total +1")[0][2] == "error"
    assert finding("vendor_ras.ecc.errors.corrected.aggregate.total +4")[0][2] == "warning"
    # PCIe "uncorrectable non-fatal" is a real uncorrectable error the link survived; Pantheon calls it an error too.
    assert finding("vendor_ras.pcie.non_fatal +1")[0][2] == "error"
    assert finding("vendor_ras.retired_pages.dbe +1")[0][:2] == ("memory_retirement", "retired_pages.dbe")


def test_lines_that_report_nothing_produce_no_findings():
    for text in (None, "None", "", "RAS/AER telemetry is not exposed by this system", "Workload did not start"):
        assert fault_ledger.parse_delta(text) == []


def test_a_bus_address_in_a_counter_name_never_reaches_the_ledger():
    (item,) = fault_ledger.parse_delta("linux_pcie_aer.0000:3b:00.0/aer_dev_correctable +4")
    assert item["family"] == "pcie_aer"
    assert not BDF.search(item["metric"])
    assert "<pci-device>" in item["metric"]


def test_kernel_lines_are_reduced_to_a_kind_and_the_text_is_dropped():
    xid = "PCIe AER: 2026-09-12T18:48:41,341077+00:00 NVRM: Xid (PCI:0000:3b:00): 79, pid=1234, GPU has fallen off the bus"
    (item,) = fault_ledger.parse_delta(xid)
    assert (item["family"], item["metric"], item["severity"]) == ("xid", "xid.79", "error")
    assert "fallen" not in json.dumps(item) and "3b:00" not in json.dumps(item)

    (application,) = fault_ledger.parse_delta("PCIe AER: NVRM: Xid (PCI:0000:3b:00): 13, Graphics Exception")
    assert application["severity"] == "warning"  # a faulting application says little about the silicon

    (corrected,) = fault_ledger.parse_delta("PCIe AER: pcieport 0000:00:01.1: AER: Corrected error received: 0000:01:00.0")
    assert corrected["metric"] == "aer_event.corrected" and corrected["severity"] == "warning"
    (fatal,) = fault_ledger.parse_delta("PCIe AER: pcieport 0000:00:01.1: AER: Uncorrected (Fatal) error received")
    assert fatal["metric"] == "aer_event.uncorrected_fatal" and fatal["severity"] == "error"


def test_the_boot_line_that_merely_mentions_aer_is_not_an_event():
    noise = "PCIe AER: 2026-09-12T18:48:41,341077+00:00 acpi PNP0A08:00: _OSC: platform does not support [SHPCHotplug AER LTR DPC]"
    assert fault_ledger.parse_delta(noise) == []


# --- from reports to cards -----------------------------------------------------------------------------------------

def report(uuid="GPU-aaaa", status="CLEAN", delta="None", kind="completed_workload", run_status="complete",
           when="2026-10-01 10:00:00", test="omni_virus", gpu_id=0, extra=None):
    data = {
        "pantheon_version": "1.2.4", "timestamp": when, "record_kind": kind, "run_status": run_status,
        "gpu_static_info": [{"id": gpu_id, "name": "NVIDIA H100 80GB HBM3", "manufacturer": "NVIDIA", "uuid": uuid,
                             "serial": "123", "memory_total": "81559 MB", "driver_version": "570.1"}],
        "test_results": [{"Test Name": test, "GPU ID": gpu_id, "Version": "1.2.4", "Duration": 300,
                          "RAS Status": status, "RAS Error Delta": delta}],
    }
    data.update(extra or {})
    return data


def write_database(tmp_path, reports):
    database = tmp_path / "database"
    database.mkdir()
    for index, data in enumerate(reports):
        (database / f"pantheon_report_{index:03d}.json").write_text(json.dumps(data), encoding="utf-8")
    return database


def build(tmp_path, reports, incidents=None):
    database = write_database(tmp_path, reports)
    return fault_ledger.build_ledger(database, incidents or tmp_path / "no-incidents", generate_web_data)


def test_a_card_is_listed_with_what_moved_and_clean_runs_are_counted_but_not_listed(tmp_path):
    ledger = build(tmp_path, [
        report("GPU-aaaa", "CLEAN", "None", when="2026-10-01 10:00:00"),
        report("GPU-aaaa", "WARNING", "vendor_ras.pcie.lcrc +2", when="2026-10-02 10:00:00", test="memory_read"),
        report("GPU-bbbb", "CLEAN", "None", when="2026-10-03 10:00:00"),
    ])
    assert ledger["summary"]["cards"] == 2
    assert ledger["summary"]["cards_with_counters"] == 2
    assert ledger["summary"]["cards_with_findings"] == 1
    assert [card["id"] for card in ledger["cards"]] == ["GPU-aaaa"]
    card = ledger["cards"][0]
    assert (card["runs"], card["runs_with_counters"], card["runs_with_findings"]) == (2, 2, 1)
    assert card["metrics"]["pcie.lcrc"] == {"family": "pcie_transport", "severity": "warning", "runs": 1, "total": 2}
    assert card["first_seen"] == "2026-10-01 10:00:00" and card["last_seen"] == "2026-10-02 10:00:00"
    (event,) = ledger["events"]
    assert (event["metric"], event["delta"], event["test"]) == ("pcie.lcrc", 2, "memory_read")


def test_a_run_without_counters_is_unknown_not_clean(tmp_path):
    ledger = build(tmp_path, [
        report("GPU-aaaa", "UNAVAILABLE", "RAS/AER telemetry is not exposed by this system"),
        report("GPU-aaaa", "", None, when="2026-10-02 10:00:00"),
    ])
    summary = ledger["summary"]
    assert (summary["runs"], summary["runs_with_counters"], summary["runs_without_counters"]) == (2, 0, 2)
    assert summary["cards_with_counters"] == 0 and summary["cards_with_findings"] == 0


def test_the_per_test_record_and_the_summary_repeating_it_are_counted_once(tmp_path):
    findings = "vendor_ras.pcie.bad_tlp +1"
    ledger = build(tmp_path, [
        report("GPU-aaaa", "WARNING", findings, kind="completed_workload", when="2026-10-01 10:00:00"),
        report("GPU-aaaa", "WARNING", findings, kind=None, when="2026-10-01 10:04:00"),
    ])
    assert ledger["summary"]["runs"] == 1
    assert ledger["cards"][0]["metrics"]["pcie.bad_tlp"]["total"] == 1


def test_simulator_reports_never_enter_the_ledger(tmp_path):
    ledger = build(tmp_path, [report("GPU-aaaa", "WARNING", "vendor_ras.pcie.lcrc +9", extra={"backend": "simulator"})])
    assert ledger["summary"]["runs"] == 0 and ledger["cards"] == [] and ledger["events"] == []


def test_a_partial_run_with_an_error_is_kept_and_marked_incomplete(tmp_path):
    ledger = build(tmp_path, [report("GPU-aaaa", "ERROR", "vendor_ras.ecc.errors.uncorrected.volatile.total +1",
                                     run_status="partial")])
    card = ledger["cards"][0]
    assert card["incomplete_runs"] == 1 and card["runs_with_errors"] == 1 and card["severity"] == "error"
    assert ledger["summary"]["cards_with_errors"] == 1


def test_link_recovery_alone_lists_the_card_without_calling_it_a_finding(tmp_path):
    ledger = build(tmp_path, [report("GPU-aaaa", "WARNING", "vendor_ras.pcie.l0_to_recovery +5")])
    card = ledger["cards"][0]
    assert card["runs_with_findings"] == 0 and card["runs_with_link_recovery"] == 1 and card["severity"] == "info"
    assert ledger["summary"]["cards_with_findings"] == 0
    assert ledger["summary"]["cards_with_link_recovery_only"] == 1
    assert ledger["events"] == []


def test_the_ledger_is_byte_stable_and_carries_no_bus_address(tmp_path):
    reports = [
        report("GPU-aaaa", "WARNING", "linux_pcie_aer.0000:3b:00.0/aer_dev_correctable +1 || "
                "PCIe AER: NVRM: Xid (PCI:0000:3b:00): 79, GPU has fallen off the bus"),
        report("GPU-bbbb", "WARNING", "vendor_ras.pcie.replay +3", when="2026-10-02 10:00:00"),
    ]
    database = write_database(tmp_path, reports)
    first, second = tmp_path / "one.json", tmp_path / "two.json"
    fault_ledger.write_ledger(first, database, tmp_path / "none", generate_web_data)
    fault_ledger.write_ledger(second, database, tmp_path / "none", generate_web_data)
    assert first.read_bytes() == second.read_bytes()
    text = first.read_text(encoding="utf-8")
    assert not BDF.search(text) and "fallen" not in text


# --- incidents -------------------------------------------------------------------------------------------------------

def incident(**changes):
    value = {
        "id": "2026-01-01-example", "date": "2026-01-01", "gpu": "Example GPU", "class": "observed", "kind": "hang",
        "summary": "It hung.", "signals": ["Xid 79"], "what_we_know": "It hung once.", "what_we_do_not_know": "Why.",
    }
    value.update(changes)
    return value


def test_a_valid_incident_passes_and_every_field_problem_is_named():
    fault_ledger.validate_incident(incident())
    fault_ledger.validate_incident(incident(card="GPU-aaaa", driver="570.1", recovery="Reboot."))
    with pytest.raises(ValueError, match="what_we_do_not_know"):
        fault_ledger.validate_incident({key: value for key, value in incident().items() if key != "what_we_do_not_know"})
    with pytest.raises(ValueError, match="class must be"):
        fault_ledger.validate_incident(incident(**{"class": "defective"}))
    with pytest.raises(ValueError, match="date"):
        fault_ledger.validate_incident(incident(date="Sept 2026"))
    with pytest.raises(ValueError, match="unknown field"):
        fault_ledger.validate_incident(incident(owner="someone"))


@pytest.mark.parametrize("text", [
    "seen on 192.168.1.20", "bus 0000:3b:00.0", "on server1", "in /home/saqib/run", "mail someone@example.com",
])
def test_an_incident_that_names_a_host_is_rejected(text):
    with pytest.raises(ValueError, match="public file must not name a host"):
        fault_ledger.validate_incident(incident(what_we_know=text))


def test_an_incident_file_must_be_named_after_its_id(tmp_path):
    directory = tmp_path / "incidents"
    directory.mkdir()
    (directory / "other-name.json").write_text(json.dumps(incident()), encoding="utf-8")
    with pytest.raises(ValueError, match="must match the file name"):
        fault_ledger.load_incidents(directory)


def test_the_published_incidents_are_valid_and_newest_first():
    incidents = fault_ledger.load_incidents(ROOT / "faults" / "incidents")
    assert incidents, "faults/incidents holds at least one incident"
    dates = [item["date"] for item in incidents]
    assert dates == sorted(dates, reverse=True)
    assert {item["class"] for item in incidents} <= set(fault_ledger.INCIDENT_CLASSES)


# --- the site --------------------------------------------------------------------------------------------------------

def test_the_ledger_is_build_output_next_to_the_other_assets():
    assert ROOT / "docs" / "assets" / "fault_ledger.json" in GENERATED_FILES
    assert "/docs/assets/fault_ledger.json" in read(".gitignore").splitlines()
    ledger = json.loads(read("docs/assets/fault_ledger.json"))
    assert ledger["schema_version"] == fault_ledger.SCHEMA_VERSION
    assert {"summary", "models", "cards", "events", "incidents"} <= set(ledger)
    assert not BDF.search(json.dumps(ledger)), "a bus address reached the public ledger"


def test_the_published_ledger_agrees_with_the_reports_it_was_built_from():
    ledger = json.loads(read("docs/assets/fault_ledger.json"))
    summary = ledger["summary"]
    assert summary["runs_with_counters"] + summary["runs_without_counters"] == summary["runs"]
    assert summary["cards_with_findings"] <= summary["cards_with_counters"] <= summary["cards"]
    assert all(item["severity"] in ("error", "warning") for item in ledger["events"])
    assert sum(1 for card in ledger["cards"] if card["runs_with_findings"]) == summary["cards_with_findings"]


def test_the_errors_page_is_in_the_nav_loads_its_script_and_has_every_element_the_script_fills():
    mkdocs = read("mkdocs.yml")
    assert "    - GPU Errors: gpu-errors.md" in mkdocs
    assert "  - js/gpu-errors.js" in mkdocs
    page, script = read("docs/gpu-errors.md"), read("docs/js/gpu-errors.js")
    assert "hide:" not in page.split("# ")[0], "the page must keep the navigation sidebar"
    for element in re.findall(r'getElementById\("([A-Za-z]+)"\)', script):
        assert f'id="{element}"' in page, element
    for element in ("faultSummary", "faultCardsTable", "faultEventsTable", "faultModelsTable", "faultIncidents"):
        assert f'id="{element}"' in page, element


def test_the_errors_script_never_writes_report_text_as_markup():
    script = read("docs/js/gpu-errors.js")
    for forbidden in ("innerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert forbidden not in script, forbidden
    assert "cdn." not in script and "https://cdn" not in read("docs/gpu-errors.md")


def test_the_errors_page_says_what_a_counter_does_not_prove():
    page = read("docs/gpu-errors.md")
    for sentence in ("We do not call a card defective from a counter", "Missing is not clean",
                     "Link recovery is routine", "A count is a change during one run"):
        assert sentence in page, sentence


@pytest.mark.skipif(shutil.which("node") is None and not os.environ.get("CI"), reason="needs Node to check the script")
def test_the_errors_script_parses():
    result = subprocess.run(["node", "--check", str(ROOT / "docs" / "js" / "gpu-errors.js")],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
