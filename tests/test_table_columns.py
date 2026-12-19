"""The benchmark table's worked-out columns: what is read, what is derived, and what is left out when it cannot be known."""

import json
import re
from pathlib import Path

from website_utils import generate_web_data, table_columns as tc

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


# --- reading numbers and text ------------------------------------------------------------------------------------------

def test_number_reads_the_leading_number_and_nothing_else():
    assert tc.number("94.02 %") == 94.02 and tc.number(7) == 7.0 and tc.number("216.26GB") == 216.26
    for nothing in (None, "", "N/A", "n/a", True, float("nan"), float("inf"), "GB 5", [], {}):
        assert tc.number(nothing) is None, nothing


def test_clean_text_keeps_words_and_drops_markup_and_the_unknown_markers():
    assert tc.clean_text("Intel(R) Xeon(R) Platinum 8175M CPU @ 2.50GHz") == "Intel(R) Xeon(R) Platinum 8175M CPU @ 2.50GHz"
    assert tc.clean_text("<b>AMD</b> EPYC\n7R13") == "bAMD/b EPYC 7R13"          # no markup characters survive
    assert tc.clean_text("x" * 300) == "x" * tc.TEXT_MAX_CHARS
    for nothing in (None, 5, "", "  ", "N/A", "Unknown", "none"):
        assert tc.clean_text(nothing) is None, nothing


# --- the host ----------------------------------------------------------------------------------------------------------

def test_host_columns_carry_the_machine_without_naming_it():
    data = {
        "cpu_info": {"model": "AMD EPYC 7R13 Processor", "physical_cores": 30, "logical_cores": 60, "freq": "2450.00Mhz"},
        "ram_info": {"total": "216.26GB", "available": "212.66GB"},
        "os_info": {"system": "Linux", "release": "6.8.0-60-generic", "version": "#63 SMP", "arch": "x86_64"},
        "environment": {"virtualization": "kvm", "container": "none", "mps_running": False},
    }
    assert tc.host_columns(data) == {
        "cpu_model": "AMD EPYC 7R13 Processor", "cpu_cores": 30, "host_ram_gb": 216,
        "kernel": "6.8.0-60-generic", "virtualization": "kvm"}


def test_a_report_without_host_sections_adds_nothing_and_ram_in_megabytes_is_converted():
    assert tc.host_columns({}) == {}
    assert tc.host_columns({"cpu_info": "oops", "ram_info": None, "os_info": 3}) == {}
    assert tc.host_columns({"ram_info": {"total": "16384MB"}}) == {"host_ram_gb": 16}
    # An older report has a core count but no model; the model is left out rather than guessed.
    assert tc.host_columns({"cpu_info": {"physical_cores": 8}}) == {"cpu_cores": 8}


def test_virtualization_label_says_bare_metal_and_names_a_container():
    assert tc.virtualization_label("none", "none") == "Bare metal"
    assert tc.virtualization_label("kvm", "none") == "kvm"
    assert tc.virtualization_label("amazon", "docker") == "amazon, docker container"
    assert tc.virtualization_label("none", "docker") == "docker container on bare metal"
    assert tc.virtualization_label("N/A", "docker") is None and tc.virtualization_label(None, None) is None


# --- the profiler ------------------------------------------------------------------------------------------------------

def counters(**shares):
    names = {"sm": "sm__throughput.avg.pct_of_peak_sustained_elapsed",
             "dram": "dram__throughput.avg.pct_of_peak_sustained_elapsed",
             "l1": "l1tex__throughput.avg.pct_of_peak_sustained_elapsed",
             "l2": "lts__throughput.avg.pct_of_peak_sustained_elapsed",
             "hit": "lts__t_sector_hit_rate.pct",
             "occ": "sm__warps_active.avg.pct_of_peak_sustained_active"}
    return {f"Counter {names[key]}": f"{value} %" for key, value in shares.items()}


def test_profile_columns_name_which_side_bound_the_kernel():
    memory = tc.profile_columns(counters(sm=17.46, dram=94.02, l1=21.69, l2=19.76, hit=40.5, occ=61.2))
    assert memory == {"sm_throughput_pct": 17.5, "memory_throughput_pct": 94.0, "dram_throughput_pct": 94.0,
                      "l2_hit_pct": 40.5, "occupancy_pct": 61.2, "bound_by": "Memory"}
    assert tc.profile_columns(counters(sm=88, dram=30, l1=40, l2=20))["bound_by"] == "Compute"
    # Memory throughput is the largest of the three, as Nsight Compute reports it, not the DRAM figure alone.
    assert tc.profile_columns(counters(sm=30, dram=10, l1=75, l2=20))["bound_by"] == "Memory"
    # Neither side saturated: Nsight Compute's rule calls that latency.
    assert tc.profile_columns(counters(sm=35, dram=20, l1=30, l2=10))["bound_by"] == "Latency"
    assert tc.profile_columns(counters(sm=60, dram=60))["bound_by"] == "Compute"      # 60 % counts as saturated


def test_profile_columns_leave_out_what_was_not_read_and_shares_above_one_hundred_percent():
    assert tc.profile_columns({}) == {} and tc.profile_columns({"Score": 1}) == {}
    only_sm = tc.profile_columns(counters(sm=50))
    assert only_sm == {"sm_throughput_pct": 50.0}                    # no memory figure, so no verdict either
    impossible = tc.profile_columns(counters(sm=50, dram=40, hit=134.6, occ=106.1))
    assert "l2_hit_pct" not in impossible and "occupancy_pct" not in impossible
    assert tc.profile_columns(counters(sm=50, dram=40, occ=100.4))["occupancy_pct"] == 100.0   # rounding, not an error


# --- the error counters ------------------------------------------------------------------------------------------------

def test_error_status_follows_the_ledger_not_the_tools_raw_warning():
    recovery = {"RAS Status": "WARNING", "RAS Error Delta": "vendor_ras.pcie.l0_to_recovery +3"}
    columns, counts = tc.reliability(recovery)
    assert columns == {"ras_status": "Clean", "ras_findings": 0} and counts == {"error": 0, "warning": 0}

    replay = {"RAS Status": "WARNING", "RAS Error Delta": "vendor_ras.pcie.lcrc +2 || vendor_ras.pcie.l0_to_recovery +3"}
    columns, counts = tc.reliability(replay)
    assert columns == {"ras_status": "Warning", "ras_findings": 1} and counts == {"error": 0, "warning": 1}

    fatal = {"RAS Status": "ERROR", "RAS Error Delta": "vendor_ras.ecc.errors.uncorrected.aggregate.total +1"}
    columns, counts = tc.reliability(fatal)
    assert columns == {"ras_status": "Error", "ras_findings": 1} and counts == {"error": 1, "warning": 0}

    clean = {"RAS Status": "CLEAN", "RAS Error Delta": "None"}
    assert tc.reliability(clean) == ({"ras_status": "Clean", "ras_findings": 0}, {"error": 0, "warning": 0})


def test_an_error_status_the_ledger_cannot_parse_still_stands_and_unreadable_counters_are_not_clean():
    columns, counts = tc.reliability({"RAS Status": "ERROR", "RAS Error Delta": "something new and fatal"})
    assert columns["ras_status"] == "Error" and counts["error"] == 1
    # A run whose counters could not be read is "Unavailable": not clean, and no counts to build a Clean label on.
    assert tc.reliability({"RAS Status": "UNAVAILABLE", "RAS Error Delta": "RAS/AER telemetry unavailable"}) == (
        {"ras_status": "Unavailable"}, None)
    for status in ("NOT RUN", "", None):
        assert tc.reliability({"RAS Status": status}) == ({}, None)
    assert tc.reliability({}) == ({}, None)


# --- run quality -------------------------------------------------------------------------------------------------------

NONE_MOVED = {"error": 0, "warning": 0}


def checked_run(**changes):
    """A run with every input read and nothing wrong, then changed."""
    record = {"duration": 300, "throttle_thermal_s": 0.0, "throttle_brake_s": 0.0, "other_gpu_procs": 0, "start_util": 0.0}
    record.update(changes)
    return record


def test_a_run_is_clean_only_when_every_input_was_read_and_nothing_is_wrong():
    assert tc.run_quality(checked_run(), NONE_MOVED) == "Clean"
    # Power capping is how a heavy load runs a card at its limit; it is not a flag.
    assert tc.run_quality(checked_run(throttle_power_s=290.0, throttle_time=290.0), NONE_MOVED) == "Clean"


def test_a_missing_input_leaves_the_label_out_instead_of_calling_the_run_clean():
    for missing in ("other_gpu_procs", "start_util", "throttle_thermal_s"):
        record = checked_run()
        del record[missing]
        assert tc.run_quality(record, NONE_MOVED) is None, missing
    assert tc.run_quality(checked_run(), None) is None                # no error counters: not clean


def test_each_flag_fires_at_its_threshold_and_they_list_most_serious_first():
    assert tc.run_quality(checked_run(), {"error": 1, "warning": 0}) == "Errors"
    assert tc.run_quality(checked_run(), {"error": 0, "warning": 2}) == "Warnings"
    assert tc.run_quality(checked_run(throttle_thermal_s=15.0), NONE_MOVED) == "Thermal throttled"    # 5 % of 300 s
    assert tc.run_quality(checked_run(throttle_thermal_s=14.9), NONE_MOVED) == "Clean"
    assert tc.run_quality(checked_run(throttle_thermal_s=10.0, throttle_brake_s=5.0), NONE_MOVED) == "Thermal throttled"
    assert tc.run_quality(checked_run(other_gpu_procs=2), NONE_MOVED) == "Shared GPU"
    assert tc.run_quality(checked_run(start_util=10.0), NONE_MOVED) == "Busy start"
    assert tc.run_quality(checked_run(start_util=9.9), NONE_MOVED) == "Clean"
    everything = checked_run(throttle_thermal_s=60.0, other_gpu_procs=1, start_util=50.0)
    assert tc.run_quality(everything, {"error": 1, "warning": 1}) == \
        "Errors, Warnings, Thermal throttled, Shared GPU, Busy start"


def test_a_flag_is_raised_even_when_other_inputs_are_missing():
    # An old report: no start state, no per-cause seconds. The error counters still say something, so it shows.
    assert tc.run_quality({"duration": 300}, {"error": 0, "warning": 1}) == "Warnings"
    legacy = {"duration": 300, "throttle": "Thermal", "throttle_time": 40.0}
    assert tc.run_quality(legacy, None) == "Thermal throttled"
    assert tc.run_quality(dict(legacy, throttle="Power", throttle_time=290.0), None) is None   # a power cap alone is not a flag
    assert tc.run_quality(dict(legacy, throttle_time=2.0), None) is None


def test_derived_columns_need_both_of_their_inputs():
    record = checked_run(power_avg=262.5, power_limit=350, clock_avg=1710, max_clock_mhz=2100, throttle_time=30.0)
    out = tc.derived_columns(record, NONE_MOVED)
    assert out == {"power_pct_tdp": 75.0, "clock_pct_rated": 81.4, "throttle_share": 10.0, "run_quality": "Clean"}
    # A TDP that is text ("N/A"), a missing rating, or a power read of N/A each leave their own column out and no other.
    assert "power_pct_tdp" not in tc.derived_columns(dict(record, power_limit="N/A"), NONE_MOVED)
    assert "power_pct_tdp" not in tc.derived_columns(dict(record, power_avg="N/A"), NONE_MOVED)
    assert "clock_pct_rated" not in tc.derived_columns({k: v for k, v in record.items() if k != "max_clock_mhz"}, NONE_MOVED)
    # The share under a limit counts every cause, so it is shown only where the run says which cause held the clock.
    assert "throttle_share" not in tc.derived_columns({k: v for k, v in record.items() if k != "throttle_thermal_s"}, None)
    assert tc.derived_columns(dict(record, throttle_time=999.0), NONE_MOVED)["throttle_share"] == 100.0


def test_repeatability_counts_runs_and_spreads_from_two():
    assert tc.repeatability([]) == {} and tc.repeatability([None, "N/A", 0, -3]) == {}
    assert tc.repeatability([100.0]) == {"runs_count": 1}
    assert tc.repeatability([90.0, 100.0, 110.0]) == {"runs_count": 3, "run_spread_pct": 20.0}
    assert tc.repeatability([100, 100]) == {"runs_count": 2, "run_spread_pct": 0.0}


# --- the generator wires them in ---------------------------------------------------------------------------------------

def write_report(db_dir, name, test_rows, gpu=None, **top):
    report = {"pantheon_version": "1.2.5", "timestamp": "2026-12-01 10:00:00", "toolkit_version": "12.8",
              "gpu_static_info": [dict({"id": 0, "name": "NVIDIA Test GPU", "uuid": "GPU-AAAA1111", "type": "NVIDIA",
                                        "manufacturer": "NVIDIA", "memory_total": "24576 MiB", "power_limit": 350,
                                        "max_graphics_clock_mhz": 2100, "persistence_mode": "Enabled",
                                        "compute_mode": "Default", "mig_mode": "N/A", "power_limit_default": 350.0,
                                        "ecc_mode": "Disabled"}, **(gpu or {}))],
              "test_results": test_rows}
    report.update(top)
    (db_dir / name).write_text(json.dumps(report), encoding="utf-8")


def row(score, **changes):
    base = {"Test Name": "memory_read", "GPU ID": 0, "Score": score, "Unit": "GB/s", "Duration (s)": 300,
            "Mem Usage (%)": 99, "Avg Power (W)": 262.5, "Max Power (W)": 340.0, "Avg Temp (C)": 61.0,
            "Max Temp (C)": 70.0, "Avg Clock (MHz)": 1710, "Efficiency": 4.0,
            "Throttle Time (s)": 30.0, "Throttle Thermal (s)": 0.0, "Throttle Power Brake (s)": 0.0,
            "Other GPU Processes": 0, "Start GPU Util (%)": 0.0,
            "RAS Status": "WARNING", "RAS Error Delta": "vendor_ras.pcie.l0_to_recovery +1"}
    base.update(changes)
    return base


def generate(tmp_path, reports):
    db_dir = tmp_path / "database"
    db_dir.mkdir()
    for name, rows in reports.items():
        write_report(db_dir, name, rows,
                     cpu_info={"model": "AMD EPYC 7R13 Processor", "physical_cores": 30},
                     ram_info={"total": "216.26GB"}, os_info={"release": "6.8.0-60-generic"},
                     environment={"virtualization": "none", "container": "none"})
    return generate_web_data.main(db_dir=db_dir, output_file=tmp_path / "docs" / "assets" / "web_data.json",
                                  incidents_dir=tmp_path / "no-incidents")


def test_the_generator_publishes_the_new_columns_for_a_fully_recorded_run(tmp_path):
    [published] = generate(tmp_path, {"r1.json": [row(300.0)]})
    assert published["power_avg"] == 262.5 and published["temp_avg"] == 61.0 and published["mem_share"] == 99
    assert published["power_pct_tdp"] == 75.0 and published["clock_pct_rated"] == 81.4
    assert published["ras_status"] == "Clean" and published["run_quality"] == "Clean"
    assert published["cpu_model"] == "AMD EPYC 7R13 Processor" and published["host_ram_gb"] == 216
    assert published["virtualization"] == "Bare metal" and published["kernel"] == "6.8.0-60-generic"
    assert published["persistence_mode"] == "Enabled" and published["ecc_mode"] == "Disabled"
    assert published["power_limit_default"] == 350.0 and published["runs_count"] == 1
    assert "run_spread_pct" not in published                         # one run has no spread


def test_a_zero_average_is_an_absent_sensor_not_a_reading(tmp_path):
    [published] = generate(tmp_path, {"r1.json": [row(300.0, **{"Avg Power (W)": 0, "Avg Temp (C)": 0, "Efficiency": 0})]})
    assert published["power_avg"] == "N/A" and published["temp_avg"] == "N/A" and published["efficiency"] == "N/A"
    assert "power_pct_tdp" not in published


def test_runs_count_and_spread_leave_out_runs_at_another_memory_share(tmp_path):
    reports = {
        "a.json": [row(100.0)],
        "b.json": [row(110.0)],
        "c.json": [row(40.0, **{"Mem Usage (%)": 50})],           # a different test: half the memory
    }
    # The reports share a timestamp, so give each its own or the history folds them into one point.
    db_dir = tmp_path / "database"
    db_dir.mkdir()
    for number, (name, rows) in enumerate(sorted(reports.items()), start=1):
        write_report(db_dir, name, rows, timestamp=f"2026-12-0{number} 10:00:00")
    # The leaderboard keeps one row for the card, workload, release and length, whatever the memory share was.
    [published] = generate_web_data.main(db_dir=db_dir, output_file=tmp_path / "docs" / "assets" / "web_data.json",
                                         incidents_dir=tmp_path / "no-incidents")
    assert published["mem_share"] == 99 and published["score"] == 110.0
    assert published["runs_count"] == 2                               # the 50 % run is not one of this row's runs
    assert published["run_spread_pct"] == round(100 * 10 / 105, 1)


def test_an_old_report_gets_no_label_it_cannot_support(tmp_path):
    old = {"Test Name": "memory_read", "GPU ID": 0, "Score": 250.0, "Unit": "GB/s", "Duration (s)": 300,
           "Max Power (W)": 300.0, "Max Temp (C)": 65.0, "Avg Clock(MHz)": 1700}
    [published] = generate(tmp_path, {"old.json": [old]})
    assert published["run_quality"] == "N/A" and published["ras_status"] == "N/A"
    assert published["power_avg"] == "N/A" and "mem_share" not in published


def test_every_key_the_module_can_add_has_an_explorer_column():
    tables = read("docs/js/tables.js")
    defined = set(re.findall(r'\{ key: "([a-z0-9_]+)"', tables))
    added = set(tc.SPARSE_COLUMNS) | set(tc.ALWAYS_COLUMNS)
    assert added <= defined, sorted(added - defined)
    assert set(tc.TEXT_COLUMNS) <= added


# --- where a rented run ran ---------------------------------------------------------------------------------------------

def test_a_listed_report_gets_its_provider_and_instance_type_and_an_unlisted_one_gets_neither(tmp_path):
    manifest = tmp_path / "sources.json"
    manifest.write_text(json.dumps({"groups": [
        {"provider": "AWS", "instance_type": "g5.2xlarge", "reports": ["listed.json"]}]}), encoding="utf-8")
    db_dir = tmp_path / "database"
    db_dir.mkdir()
    write_report(db_dir, "listed.json", [row(300.0)], timestamp="2026-12-01 10:00:00")
    write_report(db_dir, "unlisted.json", [row(310.0, **{"Test Name": "memory_write"})], timestamp="2026-12-02 10:00:00")
    rows = generate_web_data.main(db_dir=db_dir, output_file=tmp_path / "docs" / "assets" / "web_data.json",
                                  incidents_dir=tmp_path / "no-incidents", sources_file=manifest)
    by_test = {r["test"]: r for r in rows}
    assert (by_test["memory_read"]["provider"], by_test["memory_read"]["instance_type"]) == ("AWS", "g5.2xlarge")
    assert "provider" not in by_test["memory_write"] and "instance_type" not in by_test["memory_write"]


def test_a_report_listed_twice_in_the_sources_manifest_is_refused(tmp_path):
    import pytest

    manifest = tmp_path / "sources.json"
    manifest.write_text(json.dumps({"groups": [
        {"provider": "AWS", "instance_type": "g5.2xlarge", "reports": ["r.json"]},
        {"provider": "Lambda", "instance_type": "gpu_1x_a10", "reports": ["r.json"]}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="listed twice"):
        generate_web_data.load_report_sources(manifest)
    assert generate_web_data.load_report_sources(tmp_path / "missing.json") == {}


def test_every_report_in_the_sources_manifest_is_published_and_the_file_names_no_machine():
    manifest_text = read("website_utils/report_sources.json")
    listed = generate_web_data.load_report_sources(generate_web_data.REPORT_SOURCES_FILE)
    assert listed, "the manifest lists no report"
    present = {p.name for p in generate_web_data.DB_DIR.rglob("*.json")}
    assert sorted(set(listed) - present) == []
    # Provider and instance type only: no instance id, address or host name.
    assert not re.search(r"\bi-[0-9a-f]{8,}\b|\b\d{1,3}(?:\.\d{1,3}){3}\b|server\d", manifest_text)
    assert {(v["provider"]) for v in listed.values()} <= {"AWS", "Google Cloud", "Lambda"}
