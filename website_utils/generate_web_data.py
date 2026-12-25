import os
import json
import math
import re
import sys
from pathlib import Path

try:  # run as a script (python3 website_utils/generate_web_data.py)
    import fault_ledger
    import table_columns
    from gpu_identity import public_gpu_id as _public_gpu_id
    from memory_specs import SPEC_SOURCE, spec_memory_type
except ImportError:  # imported as a package (tests, other modules)
    from website_utils import fault_ledger
    from website_utils import table_columns
    from website_utils.gpu_identity import public_gpu_id as _public_gpu_id
    from website_utils.memory_specs import SPEC_SOURCE, spec_memory_type

try:
    import numpy as np
except ImportError:
    np = None

# Paths
ROOT_DIR = Path(__file__).resolve().parents[1]
DB_DIR = ROOT_DIR / "database"
OUTPUT_FILE = ROOT_DIR / "docs" / "assets" / "web_data.json"
UNSUPPORTED_OUTPUT_FILE = ROOT_DIR / "docs" / "assets" / "unsupported_workloads.json"
HISTORY_OUTPUT_FILE = ROOT_DIR / "docs" / "assets" / "gpu_history.json"
FAULT_LEDGER_OUTPUT_FILE = ROOT_DIR / "docs" / "assets" / "fault_ledger.json"
FAULT_INCIDENTS_DIR = ROOT_DIR / "faults" / "incidents"
METHODOLOGY_FILE = ROOT_DIR / "docs" / "methodology.md"
TUNED_REPORTS_FILE = ROOT_DIR / "website_utils" / "tuned_reports.json"
REPORT_SOURCES_FILE = ROOT_DIR / "website_utils" / "report_sources.json"

COVERAGE_START = "<!-- TOOLKIT_COVERAGE:START -->"
COVERAGE_END = "<!-- TOOLKIT_COVERAGE:END -->"

KNOWN_TEST_UNITS = {
    "atomic_virus": "MAPS",
    "fp64_virus": "TFLOPS",
    "int_virus": "TOPS",
    "memory_bank_thrash": "GB/s",
    "memory_cache_fracture": "GB/s",
    "memory_pc_pingpong": "GB/s",
    "memory_read": "GB/s",
    "memory_read_agg": "GB/s",
    "memory_retention_bake": "GB/s",
    "memory_tsv_thrasher": "GB/s",
    "memory_write": "GB/s",
    "memory_write_agg": "GB/s",
    "mma_virus": "TFLOPS",
    "pcie_bandwidth": "GB/s",
    "ras_validator": "GB/s",
    "rt_virus": "GRays/s",
    "scheduler": "KIPS",
    "tlb_avalanche": "GB/s",
    "transformer_virus": "TFLOPS",
}

# Workloads that move data between the GPUs of one machine. Their figure depends on how many GPUs took part, so the
# published name says how many the machine had and different counts are never ranked against each other.
MULTI_GPU_TESTS = {"all_reduce", "nccl_all_reduce", "p2p_matrix", "p2p_thrasher"}

# A run of a few seconds measures start-up, not the card. The only ones in the
# database are debug runs from early releases, and they never reached the
# leaderboard while it kept one row per card, workload and release: a real run
# on the same card always outscored them. Now that run length is part of that
# key they would get rows of their own, so they are kept out explicitly. They
# stay in the raw reports and in each card's history.
MIN_LEADERBOARD_DURATION_S = 10

# A run at a power limit, a locked clock or a chosen memory clock level is a
# measurement of the setting, not of the card as shipped. It is kept in the
# card's history, marked, and it does not compete for a leaderboard row: the
# leaderboard keeps the best score, and a setting that changes nothing for a
# workload (a clock lock on a memory-bound one) would otherwise win a row by
# run-to-run noise. Readings of the enforced limit differ by rounding.
POWER_CAP_TOLERANCE_W = 0.5

# Ten AI workloads shared a single kernel body before v1.0.19 -- six of them
# compiled to byte-identical SASS -- yet each published its own invented unit,
# as though it had measured something the others had not. The numbers are real
# throughput, but the metric names describe work that never happened, so those
# runs stay in the raw reports and out of the public leaderboard.
#
# The unit alone does not identify such a run. v1.0.19 gave the shared kernel
# one honest unit, but the workloads that were later rewritten as real,
# distinct kernels (llm_prefill, llm_decode, kv_cache_churn, graph_replay)
# report tokens/s and friends again, legitimately. Matching on the unit
# without the version silently discarded every v1.1.0 and v1.2.0 run of
# those four tests, so a retired metric is a retired unit AND a version
# before the fix. See is_retired_metric().
RETIRED_AI_UNITS = {
    # allocation_fragmentation ran the shared FMA loop too, under a name that
    # promised allocator behaviour; the rewrite reports alloc-events/s from a
    # kernel that really allocates. rope_stress still builds on the shared
    # template, which reports ai-ops/s since the fix.
    "allocation-events/s",
    "attention-tiles/s",
    "cache-updates/s",
    "embedding-vectors/s",
    "graph-steps/s",
    "image-tiles/s",
    "prompt-tokens/s",
    "quantized-ops/s",
    "requests/s",
    "rotary-tokens/s",
    "routed-tokens/s",
    "tokens/s",
    "train-steps/s",
    "verified-tokens/s",
}

# First release whose AI workloads report what they measure.
RETIRED_AI_UNITS_FIXED_IN = (1, 0, 19)

# A sensor that was never read is not a reading of zero. Pantheon recorded an
# absent sensor as 0 until v1.1.0, and this generator defaulted the same fields
# to 0 when the key was missing, so the published data asserted measurements
# nobody took: 0 mV core voltage on every row, 0 C memory temperature on most.
#
# Only fields where zero cannot occur while a workload runs belong here.
# throttle_time and thermal_rise are deliberately absent: "never throttled" and
# "no measurable rise" are results, and reporting them as unknown would discard
# a real measurement.
ABSENT_WHEN_ZERO = {
    "clock_max",
    "clock_min",
    # Average readings and the efficiency worked out from them: a run that read no power has none of the three, and the
    # report writes 0 for each.
    "efficiency",
    "energy_wh",
    # AMD reports carry a total of 0 MiB and a fan of 0 % when the driver
    # exposes neither; a card has memory, and a fan that is not there did not
    # run at 0 %.
    "fan_max",
    "gpu_util_avg",
    "gpu_util_max",
    "memory_peak",
    "memory_total",
    "power_avg",
    "power_max",
    "temp_avg",
    "temp_max",
    "temp_mem",
    "temp_mem_avg",
    "volts_core",
    "volts_soc",
}


# What a Pantheon release newer than 1.2.4 writes into each result row (the column on the right) and into gpu_static_info.
# A field is published only when the report carries a value, so the data file does not grow, and no column fills with N/A,
# until reports that have these are published. The tool writes "N/A" for what it could not read and a real 0 for a measured
# zero (no throttling, an idle card, no other process), so ABSENT_WHEN_ZERO deliberately does not apply here.
RUN_CONTEXT_FIELDS = (
    ("mem_clock_avg", "Avg Mem Clock (MHz)"),
    ("mem_clock_max", "Max Mem Clock (MHz)"),
    ("temp_edge", "Max Edge Temp (C)"),
    ("temp_hotspot", "Max Hotspot Temp (C)"),
    ("thermal_margin", "Thermal Margin (C)"),
    ("throttle_power_s", "Throttle Power (s)"),
    ("throttle_thermal_s", "Throttle Thermal (s)"),
    ("throttle_brake_s", "Throttle Power Brake (s)"),
    ("power_violation_s", "Power Violation (s)"),
    ("thermal_violation_s", "Thermal Violation (s)"),
    ("start_temp", "Start Temp (C)"),
    ("start_power", "Start Power (W)"),
    ("start_util", "Start GPU Util (%)"),
    ("start_mem_used", "Start Mem Used (MiB)"),
    ("start_clock", "Start Clock (MHz)"),
    ("start_mem_clock", "Start Mem Clock (MHz)"),
    ("other_gpu_procs", "Other GPU Processes"),
    ("host_load", "Host Load 1m (start)"),
    ("cpu_util_avg", "Avg CPU Util (%)"),
    ("cpu_busiest_avg", "Avg Busiest Core (%)"),
    ("cpu_clock_avg", "Avg CPU Clock (MHz)"),
    # Written by every release but never shown until now. "Mem Usage (%)" is the share of the card's memory the run was
    # told to use (--mem), not what it ended up using: a 50 % and a 99 % run of one workload are not the same test.
    ("mem_share", "Mem Usage (%)"),
    ("cpu_util_max", "Max CPU Util (%)"),
    # Written by Pantheon releases after 1.2.5: how steady the clock was, how much of the run it sat near its rating, and
    # the PCIe traffic the card moved during the run.
    ("clock_stability", "Clock Stability (MHz)"),
    ("time_near_rated_pct", "Time Near Rated Clock (%)"),
    ("pcie_tx_mbs", "PCIe Tx Avg (MB/s)"),
    ("pcie_rx_mbs", "PCIe Rx Avg (MB/s)"),
)
# What each card is rated for: the web column on the left, the gpu_static_info key on the right.
DEVICE_SPEC_FIELDS = (
    ("max_clock_mhz", "max_graphics_clock_mhz"),
    ("max_mem_clock_mhz", "max_memory_clock_mhz"),
    ("bus_width_bits", "memory_bus_width_bits"),
    ("pcie_max_gen", "pcie_max_gen"),
    ("pcie_max_width", "pcie_max_width"),
    ("cuda_cores", "cuda_cores"),
    ("compute_units", "compute_units"),
    ("vbios", "vbios_version"),
    ("temp_slowdown", "temp_slowdown_c"),
    # How the card was set up. Reports from 1.2.5 carry the first four; "ecc_mode" is written by later releases.
    ("persistence_mode", "persistence_mode"),
    ("compute_mode", "compute_mode"),
    ("mig_mode", "mig_mode"),
    ("power_limit_default", "power_limit_default"),
    ("ecc_mode", "ecc_mode"),
)
# The two workloads whose score is sequential device-memory bandwidth in GB/s. Every other GB/s workload measures
# something else (PCIe, a thrasher, a cache), where a share of DRAM peak would be wrong.
DEVICE_MEMORY_BANDWIDTH_TESTS = {"memory_read", "memory_write"}
# Data transfers per memory clock, by how each vendor's tool reports the clock. NVML's memory clock is the DDR clock
# for every memory type (T4 and A10G GDDR6, 3080 Ti GDDR6X, A100/H100 HBM: bus/8 x clock x 2 gives each card's
# published bandwidth). rocm-smi's is the GDDR6 command clock: 16 transfers per clock (RX 6700 XT 384 GB/s, RX 6800
# 512 GB/s). An AMD card with any other memory type has no rule here, so it has no peak.
NVIDIA_TRANSFERS_PER_CLOCK = 2
AMD_GDDR6_TRANSFERS_PER_CLOCK = 16


def reading_present(value):
    """True for a value the tool measured: a number, zero included, or text. False for None, "" and "N/A"."""
    if value is None or isinstance(value, bool):
        return False
    if isinstance(value, str):
        return value.strip().lower() not in {"", "n/a", "na", "unknown", "none"}
    return True


def workload_command(test):
    """The command Pantheon ran for this workload, with the directory it ran from removed, or None.

    A report records the workload binary's argv: the program, the GPU index, the run length in seconds, the memory
    share and any flags, e.g. ``./build/omni_virus 0 150 99 --verify``. The program's directory belongs to the machine
    that ran it (``/home/ubuntu/pantheon/build/``, ``~/.cache/pantheongpu/builds/1.0.18/cuda-80/``) and says nothing
    about the result, so only its file name is published. The arguments are kept exactly. This is the workload's own
    command, not the ``pantheon`` command the user typed: no report records that one.
    """
    raw = test.get("Command Lines")
    if not isinstance(raw, str):
        return None
    parts = raw.split()
    if not parts:
        return None
    parts[0] = parts[0].replace("\\", "/").rsplit("/", 1)[-1]
    return " ".join(parts)


def peak_bandwidth_gbs(g_info, memory_type):
    """The card's peak device-memory bandwidth in GB/s from its bus width and maximum memory clock, or None.

    None unless both numbers were reported and the vendor's clock convention is known (see above)."""
    bus, clock = g_info.get("memory_bus_width_bits"), g_info.get("max_memory_clock_mhz")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in (bus, clock)):
        return None
    vendor = str(g_info.get("type") or "").upper()
    if vendor == "NVIDIA":
        rate = NVIDIA_TRANSFERS_PER_CLOCK
    elif vendor == "AMD" and str(memory_type).upper() == "GDDR6":
        rate = AMD_GDDR6_TRANSFERS_PER_CLOCK
    else:
        return None
    return round(bus / 8 * clock * rate / 1000, 1)


def published_extras(test, g_info, test_name, unit, score, memory_type):
    """The fields a newer Pantheon adds to a result, as a dict holding only what the report carries."""
    extras = {}
    for web_key, column in RUN_CONTEXT_FIELDS:
        if reading_present(test.get(column)):
            extras[web_key] = test[column]
    for web_key, key in DEVICE_SPEC_FIELDS:
        if reading_present(g_info.get(key)):
            extras[web_key] = g_info[key]
    peak = peak_bandwidth_gbs(g_info, memory_type)
    if peak is not None:
        extras["peak_bandwidth_gbs"] = peak
        # A share of peak says something about the card only when the card was the run's alone: with another process on
        # it the score is the share it got, so it is left out (the process count itself stays published).
        shared = isinstance(extras.get("other_gpu_procs"), (int, float)) and extras["other_gpu_procs"] > 0
        if (test_name in DEVICE_MEMORY_BANDWIDTH_TESTS and unit == "GB/s" and isinstance(score, (int, float))
                and score > 0 and not shared):
            extras["bandwidth_pct"] = round(100.0 * score / peak, 1)
    return extras


# Every run of a card, rather than its best. Kept deliberately narrow: this
# file grows with every benchmark ever published, and the leaderboard already
# carries the full detail for the run it selected.
HISTORY_FIELDS = (
    "uuid",
    "gpu",
    "test",
    "version",
    "unit",
    "score",
    "duration",
    "date",
    "temp_max",
    "power_max",
    "clock_avg",
    "throttle_time",
    "mem_share",
    "tuned",
)


def dedupe_history(history):
    """Collapse the several files a single run writes into one point.

    Each run emits a per-test record and a summary that repeats it, stamped
    minutes apart, so a chart drawn from the raw list plots every measurement
    two or three times. Only the certain duplicates are removed:

    Run length is part of the identity: a 30 s and a 300 s run that happen to
    score the same are different measurements, not one measurement twice.

    * where a group mixes a per-test record with summaries repeating it, the
      per-test records win -- that is the file the run actually wrote;
    * otherwise entries identical down to the timestamp collapse to one.

    Two genuinely separate runs that happen to score the same are left alone
    unless they also share a timestamp, because at that point they are the
    same measurement counted twice.
    """
    groups = {}
    for run in history:
        key = (run["card"], run.get("test"), run.get("version"),
               str(run.get("score")), run.get("unit"), str(run.get("duration")))
        groups.setdefault(key, []).append(run)

    kept = []
    for group in groups.values():
        authoritative = [r for r in group if r.get("_kind") == "completed_workload"]
        if authoritative and len(authoritative) < len(group):
            group = authoritative

        seen_dates = set()
        for run in sorted(group, key=lambda r: str(r.get("date"))):
            if run.get("date") in seen_dates:
                continue
            seen_dates.add(run.get("date"))
            kept.append({k: v for k, v in run.items() if k != "_kind"})
    return kept


def dedupe_unsupported(entries):
    """One entry per card model, workload, release, status and reason.

    The same card model run many times reports the same gap each time (13
    copies of one H100 rt_virus entry); listing them separately only hides the
    distinct ones. The first source report in file order is kept as the example.
    """
    seen = set()
    kept = []
    for entry in entries:
        key = tuple(json.dumps(entry.get(field), sort_keys=True)
                    for field in ("gpu", "manufacturer", "test", "version",
                                  "status", "reason"))
        if key in seen:
            continue
        seen.add(key)
        kept.append(entry)
    return kept


def sensor_reading(value):
    """Return the reading, or "N/A" when the value encodes an absent sensor."""
    if value is None or value == "":
        return "N/A"
    try:
        return "N/A" if float(value) == 0.0 else value
    except (TypeError, ValueError):
        return value

GPU_NAME_ALIASES = {
    "nvidia h100 80gb memory3": "NVIDIA H100 80GB HBM3",
}


# "a100" must stand alone: a bare substring test also matched the RTX A1000.
A100_NAME = re.compile(r"(?<![a-z0-9])a100(?![a-z0-9])")


def unsupported_workload_reason(test_name, gpu_name):
    """Return a capability reason for a workload, or None when applicable."""
    test_key = normalize(test_name, "").lower()
    gpu_key = normalize(gpu_name, "").lower()
    if test_key == "media_enc_virus" and A100_NAME.search(gpu_key):
        return "NVIDIA A100 does not expose an NVENC encoder"
    return None


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if np is not None:
            if isinstance(obj, np.integer): return int(obj)
            if isinstance(obj, np.floating): return float(obj)
            if isinstance(obj, np.ndarray): return obj.tolist()
        return super(NumpyEncoder, self).default(obj)


def normalize(value, default="Unknown"):
    value = str(value if value is not None else default).strip()
    return value or default


def normalize_gpu_name(value, default="Unknown GPU"):
    """Use stable public names for equivalent GPU metadata variants."""
    name = normalize(value, default)
    lookup = " ".join(name.split()).casefold()
    return GPU_NAME_ALIASES.get(lookup, name)


def public_gpu_id(raw):
    """Stable pseudonym for a GPU UUID. See website_utils.gpu_identity."""
    return _public_gpu_id(raw)


# Spellings drivers and tools use for "no value". The AMD stack reports a UUID
# of 0x0, and a card with no serial shows up as 0, N/A or nothing at all.
_UNKNOWN_MARKERS = {"unknown", "n/a", "na", "none", "null", "[n/a]", "-"}
_ZERO_ID = re.compile(r"^(0x)?0+$")

# Drivers that name a stack rather than a version. AMD reports carry the text
# "ROCm Driver" in the driver_version field; it is not a version of anything.
PLACEHOLDER_DRIVERS = _UNKNOWN_MARKERS | {"rocm driver"}


def is_unknown_id(value):
    """True for a UUID or serial that identifies nothing.

    Besides the spelled-out markers this covers all-zero values (0, 0x0, 0x00)
    because no real card has a zero UUID or serial.
    """
    text = str(value if value is not None else "").strip().lower()
    return text == "" or text in _UNKNOWN_MARKERS or bool(_ZERO_ID.match(text))


def clean_driver(value):
    """The driver version, or "N/A" when the report only holds a placeholder."""
    text = normalize(value, "N/A")
    return "N/A" if text.lower() in PLACEHOLDER_DRIVERS else text


def card_identity(row):
    """Identify one physical card.

    Reports without a UUID still describe a specific card, so fall back to the
    attributes that distinguish one. Grouping those under the shared string
    "Unknown" would merge every anonymous card into a single series, and a
    history chart drawn from it would show other people's hardware as though
    it were one card swinging wildly.

    The fallback uses what a report says about the card: model, serial (when
    it is a real one), memory size and driver. The power limit is left out on
    purpose: older Pantheon releases did not record it, so it would split one
    card's history by release. Cards that share model, memory size and driver
    and have no serial cannot be told apart, which is the limit of the data.
    """
    uuid = normalize(row.get("uuid"))
    if not is_unknown_id(uuid):
        return uuid
    serial = row.get("serial")
    return "|".join([
        normalize(row.get("gpu")),
        "N/A" if is_unknown_id(serial) else normalize(serial),
        normalize(row.get("vram"), "N/A"),
        normalize(row.get("driver"), "N/A"),
    ])


def record_key(row):
    """One leaderboard row per card, workload, release, run length and unit.

    Duration is part of the key because a longer run is a different
    measurement, not a retry: an hour-long run heat-soaks the card and usually
    scores below a five-minute one on the same silicon. Without it the two
    collide and the best-score rule silently drops the long run.

    The unit is part of it because a Watts fallback (peak power, kept when no
    throughput was recorded) is a different quantity from a throughput; with
    the unit left out the two competed on raw magnitude.
    """
    return leaderboard_key(card_identity(row), row.get("test"), row.get("version"), row.get("duration"), row.get("unit"))


def leaderboard_key(card, test, version, duration, unit):
    """The key record_key builds, from its parts, so a history run and a leaderboard row of one measurement agree."""
    test = normalize(test, "unknown").lower()
    version = normalize(version, "1.0.0")
    unit = normalize(unit, "")
    try:
        duration = int(float(duration or 0))
    except (TypeError, ValueError):
        duration = 0
    return f"{card}|{test}|{version}|{duration}s|{unit}"


def to_float(value, default=0.0):
    if value in (None, "", "N/A"):
        return default
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default

    return parsed if math.isfinite(parsed) else default


def first_present(mapping, keys, default=0):
    for key in keys:
        if key in mapping:
            return mapping[key]
    return default


def is_unknown_version(value):
    return normalize(value, "").lower() in {"", "unknown", "vunknown", "n/a", "none"}


def version_tuple(value):
    """Numeric tuple for a Pantheon version string: "v1.2.0" -> (1, 2, 0)."""
    text = normalize(value, "").strip().lower().lstrip("v")
    parts = []
    for part in text.split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def is_retired_metric(unit, version):
    """True when a unit names work that the run's release never did.

    Only the shared pre-v1.0.19 kernel is retired; the same unit strings on a
    later release come from the rewritten workloads and are real.
    """
    return unit in RETIRED_AI_UNITS and version_tuple(version) < RETIRED_AI_UNITS_FIXED_IN


UNKNOWN_VENDORS = {"", "unknown", "n/a", "none"}
NVIDIA_NAME_HINTS = ("nvidia", "geforce", "tesla", "quadro")
AMD_NAME_HINTS = ("amd", "radeon", "instinct")


def infer_manufacturer(declared, gpu_name):
    """Vendor for a card whose report left the field blank.

    Reports from v1.0.0 to v1.0.7 recorded "Unknown" for every card, and the
    leaderboard showed a vendor column full of it. The product name says
    which vendor made the card; a declared vendor is always kept.
    """
    declared_text = normalize(declared)
    if declared_text.lower() not in UNKNOWN_VENDORS:
        return declared_text
    name = normalize(gpu_name, "").lower()
    if any(hint in name for hint in NVIDIA_NAME_HINTS):
        return "NVIDIA"
    if any(hint in name for hint in AMD_NAME_HINTS):
        return "AMD"
    return declared_text


def is_unmeasured(test_name, score_val, unit):
    """True when a run reported a throughput of exactly zero.

    A card cannot ray-trace at 0 GRays/s or encode at 0 FPS; zero means the
    measured path never ran (no OptiX SDK, no encoder, a failed kernel).
    Publishing it as a score puts a fake worst result under a real card.
    baseline_metrics is idle by design and Watts rows carry a real reading.
    """
    if normalize(test_name, "").lower() == "baseline_metrics":
        return False
    if unit == "Watts" or score_val is None:
        return False
    try:
        return float(score_val) == 0.0
    except (TypeError, ValueError):
        return False


FAILED_STATUSES = {"fail", "failed", "error"}
FAILED_UNIT = "ERR"


def is_failed_workload(test):
    """True when the report itself says the workload failed.

    Pantheon writes Status "FAIL", Score 0 and Unit "ERR" for a workload that
    errored. That is a failure to run, not a host that lacks a capability, and
    not a score; it must not reach the leaderboard, and it must not be
    described as a measured path that did not run.
    """
    status = normalize(test.get("Status"), "").lower()
    unit = normalize(test.get("Unit"), "")
    return status in FAILED_STATUSES or unit.upper() == FAILED_UNIT


def failed_reason(test):
    return ("the workload reported FAIL (score 0, unit ERR); the report does "
            "not say why, so there is no measurement to publish")


def unmeasured_reason(test_name, unit):
    key = normalize(test_name, "").lower()
    if key == "rt_virus":
        hint = "ray tracing needs the OptiX SDK (OPTIX_PATH) on NVIDIA or HIP-RT on AMD"
    elif key == "media_enc_virus":
        hint = "no video encoder was available to the workload"
    else:
        hint = "the measured path did not run on this host"
    return f"reported 0 {unit}: {hint}, so there is no measurement to publish"


def infer_unit(test_name, declared_unit, raw_score):
    declared_unit = normalize(declared_unit, "")
    if declared_unit:
        return declared_unit

    if to_float(raw_score, default=None) is not None:
        known_unit = KNOWN_TEST_UNITS.get(normalize(test_name, "").lower())
        if known_unit:
            return known_unit

    return "Watts"


def toolkit_platform(row):
    """Name the toolkit platform for a benchmark row without guessing."""
    manufacturer = normalize(row.get("manufacturer"), "").lower()
    gpu_name = normalize(row.get("gpu"), "").lower()
    if manufacturer == "nvidia" or gpu_name.startswith("nvidia"):
        return "CUDA"
    if manufacturer in {"amd", "advanced micro devices"} or gpu_name.startswith("amd"):
        return "ROCm"
    return "Unknown"


def toolkit_sort_key(value):
    parts = []
    for part in str(value).split("."):
        try:
            parts.append(int(part))
        except ValueError:
            parts.append(0)
    return parts


def render_toolkit_coverage(rows):
    """Render the hardware toolkit/driver coverage table from published rows.

    The output is deterministic for a given dataset, so the committed page
    stays byte-stable under the CI data-freshness check.
    """
    coverage = {}
    for row in rows:
        toolkit = normalize(row.get("toolkit"), "N/A")
        if toolkit in {"N/A", "Unknown"}:
            continue
        key = (toolkit_platform(row), toolkit)
        entry = coverage.setdefault(key, {"drivers": set(), "gpus": set()})
        driver = normalize(row.get("driver"), "N/A")
        if driver not in {"N/A", "Unknown"}:
            entry["drivers"].add(driver)
        entry["gpus"].add(normalize(row.get("gpu")))

    lines = [
        COVERAGE_START,
        "## Toolkit and driver coverage",
        "",
        "Every published benchmark records the toolkit and driver it ran under.",
        "This table is generated from the live dataset and lists the versions",
        "that have real hardware results behind them.",
        "",
        "| Platform | Toolkit | Driver versions | GPU models tested |",
        "| --- | --- | --- | --- |",
    ]
    for (platform, toolkit), entry in sorted(
        coverage.items(), key=lambda item: (item[0][0], toolkit_sort_key(item[0][1]))
    ):
        # toolkit_sort_key reads "7.0.0-42-generic" and "7.0.0-43-generic" both as [7, 0, 0]; the drivers are a set, so
        # without the string tie-break their order changed from run to run and the CI freshness check failed at random
        drivers = ", ".join(sorted(entry["drivers"], key=lambda d: (toolkit_sort_key(d), d))) or "not recorded"
        lines.append(f"| {platform} | {toolkit} | {drivers} | {len(entry['gpus'])} |")
    if not any(platform == "ROCm" for platform, _ in coverage):
        lines.extend([
            "",
            "No AMD ROCm hardware runs have been published yet; ROCm support is",
            "currently validated through the compile matrix in the Pantheon",
            "repository rather than through published benchmark results.",
        ])
    lines.append(COVERAGE_END)
    return "\n".join(lines)


def update_methodology_coverage(rows, methodology_file):
    contents = Path(methodology_file).read_text(encoding="utf-8")
    start = contents.find(COVERAGE_START)
    end = contents.find(COVERAGE_END)
    if start < 0 or end < start:
        raise RuntimeError(f"{methodology_file} is missing toolkit coverage markers.")
    end += len(COVERAGE_END)
    updated = contents[:start] + render_toolkit_coverage(rows) + contents[end:]
    Path(methodology_file).write_text(updated, encoding="utf-8")


# Other Pantheon suites write reports with the same test_results shape on
# purpose, so their rows can be joined with GPU rows on (Test Name, Unit). That
# shape is also what this generator uses to recognise a report, so without a
# guard it ingests them: a pantheontt mock report was published, in a trial run,
# as a real card called "Unknown GPU 0" from manufacturer "Unknown", credited to
# Pantheon 1.0.0, with a made-up score of 100. Two separate reasons to skip:
#
#   * the report says it is not a measurement (a mock or simulator run);
#   * it comes from a suite whose device identity this generator does not read
#     yet. Those cards have no gpu_static_info, so every one would appear as
#     "Unknown GPU 0". They are skipped, loudly, until the site decides how
#     non-GPU accelerators are presented; that is a presentation decision, not
#     something to default into.
OTHER_SUITES = {
    "pantheon_tt_version": "Tenstorrent (pantheontt)",
    "pantheon_neuron_version": "AWS Neuron (pantheonneuron)",
}


def not_a_gpu_measurement(data):
    """Why ``data`` must not reach the GPU leaderboard, or None if it may."""
    if data.get("publishable") is False or data.get("mock") is True:
        return f"not a measurement ({data.get('backend', 'mock')} backend)"
    if str(data.get("backend", "hardware")).lower() in {"mock", "ttsim", "simulator"}:
        return f"not a measurement ({data['backend']} backend)"
    for key, suite in OTHER_SUITES.items():
        if key in data and not data.get("gpu_static_info"):
            return f"{suite} report: not presented on the GPU leaderboard yet"
    return None


def load_tuned_reports(path):
    """Report file name -> the setting the card was run at, from the manifest.

    A run at a locked clock or a chosen memory clock level records nothing in
    its report that says so; only the observed clocks differ. The manifest
    names those reports. A missing file means no report is listed.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    with open(path, "r", encoding="utf-8") as fp:
        manifest = json.load(fp)
    listed = {}
    for group in manifest.get("groups", []):
        setting = str(group["setting"])
        for name in group["reports"]:
            if listed.get(name, setting) != setting:
                raise ValueError(f"{name} is listed under two settings in {path.name}")
            listed[name] = setting
    return listed


def load_report_sources(path):
    """Report file name -> {"provider", "instance_type"}, from the manifest of runs made on rented cloud instances.

    A report does not say where it ran; the bench driver does, and bench/report_sources.py writes this file from its
    rig records. A missing file means no report is listed. A report named twice is refused.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    with open(path, "r", encoding="utf-8") as fp:
        manifest = json.load(fp)
    listed = {}
    for group in manifest.get("groups", []):
        where = {"provider": str(group["provider"]), "instance_type": str(group["instance_type"])}
        for name in group["reports"]:
            if name in listed:
                raise ValueError(f"{name} is listed twice in {path.name}")
            listed[name] = where
    return listed


def power_cap_setting(g_info):
    """"power limit 298 W (default 350 W)" when the run enforced less than the card's default.

    Pantheon records both limits (the power_limit_default and power_limit_enforced
    columns), so a run under a lowered cap marks itself and needs no manifest.
    """
    enforced, default = g_info.get("power_limit_enforced"), g_info.get("power_limit_default")
    if (isinstance(enforced, (int, float)) and isinstance(default, (int, float))
            and not isinstance(enforced, bool) and not isinstance(default, bool)
            and enforced < default - POWER_CAP_TOLERANCE_W):
        return f"power limit {enforced:g} W (default {default:g} W)"
    return None


# What a declared setting may contain. The text comes from the report and is shown on the site, so it is cut down to words and plain
# punctuation: no markup characters, no quotes, no control characters.
DECLARED_SETTING_MAX_CHARS = 200
_DECLARED_SETTING_UNSAFE = re.compile(r"[^\w .,;:%()/+=@#-]")


def declared_setting(data):
    """The setting the operator declared for the run, or None.

    Pantheon writes PANTHEON_RUN_SETTING into every report of a run as run_setting. A locked clock or a memory clock level cannot be read
    back from the card, so this is what makes such a run recognisable without listing its file name in tuned_reports.json.
    """
    value = data.get("run_setting")
    if not isinstance(value, str):
        return None
    text = " ".join(_DECLARED_SETTING_UNSAFE.sub("", value).split())
    return text[:DECLARED_SETTING_MAX_CHARS].rstrip() or None


def tuned_setting(report_name, g_info, listed, declared=None):
    """What the card was set to for this run, or None for a stock run.

    The operator's own words come first, then the manifest, then the enforced power limit.
    """
    return declared or listed.get(report_name) or power_cap_setting(g_info)


def main(db_dir=DB_DIR, output_file=OUTPUT_FILE, methodology_file=None, tuned_file=TUNED_REPORTS_FILE,
         incidents_dir=FAULT_INCIDENTS_DIR, sources_file=REPORT_SOURCES_FILE):
    db_dir = Path(db_dir)
    output_file = Path(output_file)
    listed_tuned = load_tuned_reports(tuned_file)
    report_sources = load_report_sources(sources_file)
    best_runs = {}
    history = []
    errors = []
    unsupported = []

    # 1. PROCESS SOURCE REPORTS
    # Every JSON under database/, wherever it sits and whatever its name:
    # report filenames have drifted (model prefixes like a100_..., host-scrub
    # renames, per-card subdirectories), and a naming-convention glob left 538
    # valid reports silently invisible to the leaderboard. A report is
    # recognised by its shape, not its name; JSON files that are not reports
    # (profiler artifacts and the like) are skipped and counted out loud.
    files = sorted(str(p) for p in db_dir.rglob("*.json"))
    not_reports = 0

    for f in files:
        try:
            with open(f, 'r', encoding="utf-8") as fp:
                data = json.load(fp)

                if not isinstance(data, dict) or "test_results" not in data:
                    not_reports += 1
                    continue

                run_status = str(data.get("run_status", "complete")).lower()
                if run_status in {"partial", "failed", "incomplete"}:
                    print(f"[SKIPPED] {run_status} benchmark report: {f}")
                    continue

                skip_reason = not_a_gpu_measurement(data)
                if skip_reason:
                    print(f"[SKIPPED] {skip_reason}: {f}")
                    continue

                # Store the entire GPU info dictionary by ID
                gpu_info_map = {}
                if data.get("gpu_static_info"):
                    for g in data["gpu_static_info"]:
                        gpu_info_map[g.get("id", 0)] = g

                for test in data.get("test_results", []):
                    test_name = test.get("Test Name", "unknown")
                    multi_gpu = normalize(test_name, "").lower() in MULTI_GPU_TESTS
                    # A multi-GPU workload that did not run (one GPU, or no direct GPU-to-GPU access) says nothing about
                    # the card, so it is in neither the results nor the runs without one. A failed one is listed as usual.
                    if multi_gpu and not is_failed_workload(test) and not to_float(
                            test.get("Score", test.get("Throughput (GB/s)"))) > 0:
                        continue
                    gid = test.get("GPU ID", 0)
                    
                    # Fetch the specific GPU's info safely
                    g_info = gpu_info_map.get(gid, {})

                    gpu_name = normalize_gpu_name(g_info.get("name", f"Unknown GPU {gid}"))
                    capability_reason = unsupported_workload_reason(test_name, gpu_name)
                    if capability_reason:
                        report_version = first_present(data, ["Version", "pantheon_version"], "1.0.0")
                        unsupported.append({
                            "gpu": gpu_name,
                            "manufacturer": g_info.get("manufacturer", "Unknown"),
                            "test": test_name,
                            "version": test.get("Version", report_version),
                            "status": "UNSUPPORTED",
                            "reason": capability_reason,
                            "source_report": Path(f).name,
                        })
                        continue
                    manufacturer = infer_manufacturer(g_info.get("manufacturer", "Unknown"), gpu_name)
                    uuid = g_info.get("uuid", "Unknown") 
                    serial = g_info.get("serial", "Unknown")
                    power_limit = g_info.get("power_limit", "N/A")
                    vram = g_info.get("memory_total", "N/A")
                    driver = clean_driver(g_info.get("driver_version"))
                    # Declared by the board's VBIOS memory table (one value per
                    # card), reported by pantheon >= 1.2.1; older reports have
                    # neither key. See the source repo README, "Memory type and
                    # vendor", for why "declared" is the honest word.
                    memory_type = normalize(g_info.get("memory_type"), "N/A")
                    memory_vendor = normalize(g_info.get("memory_vendor"), "N/A")
                    # The type is a property of the product, so when the driver
                    # gave none (older releases, older drivers, WSL) it is filled
                    # from the model's specification and marked as such. The
                    # vendor is a property of the board and is never filled in.
                    memory_type_source = None
                    if is_unknown_id(memory_type):
                        spec_type = spec_memory_type(gpu_name)
                        if spec_type:
                            memory_type, memory_type_source = spec_type, SPEC_SOURCE
                    toolkit = data.get("toolkit_version", "N/A")

                    # Score Normalization
                    raw_score = test.get("Score", test.get("Throughput (GB/s)", "N/A"))
                    score_val = to_float(raw_score, default=None)
                    if score_val is None:
                        score_val = to_float(test.get("Max Power (W)", 0))
                        unit = "Watts"
                    else:
                        unit = infer_unit(test_name, test.get("Unit"), raw_score)

                    report_version = first_present(data, ["Version", "pantheon_version"], "1.0.0")
                    version_str = test.get("Version", report_version)
                    if is_unknown_version(version_str) and not is_unknown_version(report_version):
                        version_str = report_version
                    if is_unknown_version(version_str):
                        print(f"[SKIPPED] Unknown Pantheon version in {f}: {test_name}")
                        continue

                    if is_failed_workload(test):
                        print(f"[SKIPPED] failed workload in {f}: {test_name}")
                        unsupported.append({
                            "gpu": gpu_name,
                            "manufacturer": manufacturer,
                            "test": test_name,
                            "version": version_str,
                            "status": "FAILED",
                            "reason": failed_reason(test),
                            "source_report": Path(f).name,
                        })
                        continue

                    if is_retired_metric(unit, version_str):
                        print(f"[SKIPPED] retired metric {unit!r} on {version_str} in {f}: {test_name}")
                        continue

                    if is_unmeasured(test_name, score_val, unit):
                        print(f"[SKIPPED] no measurement (0 {unit}) in {f}: {test_name}")
                        unsupported.append({
                            "gpu": gpu_name,
                            "manufacturer": manufacturer,
                            "test": test_name,
                            "version": version_str,
                            "status": "NO_MEASUREMENT",
                            "reason": unmeasured_reason(test_name, unit),
                            "source_report": Path(f).name,
                        })
                        continue

                    # --- CAPTURE ALL FIELDS ---
                    record = {
                        "gpu": gpu_name,
                        "manufacturer": manufacturer,
                        "uuid": public_gpu_id(uuid),
                        "power_limit": power_limit,
                        "test": test_name,
                        "version": version_str,
                        "score": score_val,
                        "unit": unit,
                        "throughput": raw_score,
                        "throughput_variance": test.get("Throughput Variance (%)", "N/A"),
                        "duration": test.get("Duration (s)", 0),
                        "temp_max": test.get("Max Temp (C)", 0),
                        "power_max": test.get("Max Power (W)", 0),
                        "power_avg": test.get("Avg Power (W)", 0),
                        "temp_avg": test.get("Avg Temp (C)", 0),
                        "temp_mem_avg": test.get("Avg Mem Temp (C)", 0),
                        "clock_avg": first_present(test, ["Avg Clock (MHz)", "Avg Clock(MHz)"], 0),
                        "clock_min": test.get("Min Clock (MHz)", 0),
                        "clock_max": test.get("Max Clock (MHz)", 0),
                        "gpu_util_avg": test.get("Avg GPU Util (%)", 0),
                        "gpu_util_max": test.get("Max GPU Util (%)", 0),
                        "memory_peak": test.get("Peak Memory (MiB)", 0),
                        "memory_total": test.get("Memory Total (MiB)", vram),
                        "energy_wh": test.get("Energy (Wh)", 0),
                        "thermal_rise": test.get("Thermal Rise (C)", 0),
                        "throttle_time": test.get("Throttle Time (s)", 0),
                        "date": data.get("timestamp", "Unknown"),
                        "efficiency": first_present(test, ["Efficiency (MB/J)", "Efficiency"], 0),
                        "pcie_gen": test.get("PCIe Gen", 0),
                        "pcie_width": test.get("PCIe Width", 0),
                        "throttle": test.get("Limit Reason", "N/A"),
                        "temp_mem": test.get("Max Mem Temp (C)", 0),
                        "fan_max": test.get("Max Fan (%)", 0),
                        "volts_core": test.get("Volts Core (mV)", 0),
                        "volts_soc": test.get("Volts SoC (mV)", 0),
                        "vram": vram,
                        "memory_type": memory_type,
                        "memory_vendor": memory_vendor,
                        "driver": driver,
                        "toolkit": toolkit
                    }
                    if memory_type_source:
                        record["memory_type_source"] = memory_type_source

                    command = workload_command(test)
                    if command:
                        record["command"] = command

                    # Run at a changed power limit, clock lock or memory clock level.
                    setting = tuned_setting(Path(f).name, g_info, listed_tuned, declared_setting(data))
                    if setting:
                        record["tuned"] = setting

                    # A card with no usable UUID is told apart by its serial, so
                    # carry it. Cards that do have a UUID are identified by it
                    # and their serial is not repeated on every row.
                    if is_unknown_id(uuid) and not is_unknown_id(serial):
                        record["serial"] = normalize(serial)

                    # Clocks, limits and start state, and what the card is rated for (Pantheon releases after 1.2.4).
                    record.update(published_extras(test, g_info, test_name, unit, score_val, memory_type))

                    # An absent sensor must not reach the site as a reading.
                    for field in ABSENT_WHEN_ZERO:
                        record[field] = sensor_reading(record[field])

                    # The host, the profiler's counters, the error status, and what can be worked out from the fields
                    # above. These read the finished record, so they come after absent sensors have become N/A.
                    ras_columns, ras_counts = table_columns.reliability(test)
                    record.update(table_columns.host_columns(data))
                    record.update(report_sources.get(Path(f).name, {}))
                    record.update(table_columns.profile_columns(test))
                    record.update(ras_columns)
                    record.update(table_columns.derived_columns(record, ras_counts))
                    # The two columns the table opens with are always in the row: N/A where they cannot be told.
                    for field in table_columns.ALWAYS_COLUMNS:
                        record.setdefault(field, "N/A")

                    # The leaderboard keeps one row per card, workload and
                    # release, so a card that slows down over time is invisible
                    # there: the good early run wins and every later, worse run
                    # is dropped. Keep every run here, with its timestamp, so a
                    # single card can be followed across releases and dates.
                    # Renamed only here: everything above looks the workload up by its own name.
                    if multi_gpu and len(gpu_info_map) > 1:
                        record["test"] = f"{test_name} ({len(gpu_info_map)} GPUs)"

                    run = {
                        field: record[field]
                        for field in HISTORY_FIELDS
                        if field in record
                    }
                    run["card"] = card_identity(record)
                    run["_kind"] = data.get("record_kind")
                    history.append(run)

                    if setting:
                        continue

                    if 0 < to_float(record["duration"]) < MIN_LEADERBOARD_DURATION_S:
                        continue

                    # TRACK BY UNIQUE SILICON, SOFTWARE VERSION AND RUN LENGTH
                    key = record_key(record)

                    if key not in best_runs:
                        print(f"[NEW ID] Added: {key} (Score: {score_val})")
                        best_runs[key] = record
                    else:
                        if score_val > best_runs[key]["score"]:
                            print(f"[UPDATE] High Score for {key}! ({best_runs[key]['score']} -> {score_val})")
                            best_runs[key] = record
                        else:
                            # Optional: Uncomment this if you want to see every skipped run too
                            # print(f"[SKIPPED] Lower score for {key} ({score_val} < {best_runs[key]['score']})")
                            pass

        except Exception as e:
            errors.append(f"{f}: {e}")

    if not_reports:
        print(f"[Generate] Skipped {not_reports} JSON file(s) that are not reports.")

    if errors:
        details = "\n".join(errors)
        raise RuntimeError(f"Failed to parse benchmark report(s):\n{details}")

    # 2. SAVE
    output_file.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(best_runs.values(), key=record_key)

    history = dedupe_history(history)

    # How many runs the card has of each workload, and how far they spread. The runs are the history's, which has
    # already folded the several files one run writes into one point; tuned runs are a different setting, so they are
    # not counted.
    # Runs at a different memory share (--mem 50 against 99) are a different test, so they are counted apart.
    scores = {}
    for run in history:
        if not run.get("tuned"):
            key = leaderboard_key(run["card"], run.get("test"), run.get("version"), run.get("duration"), run.get("unit"))
            scores.setdefault((key, run.get("mem_share")), []).append(run.get("score"))
    for row in rows:
        row.update(table_columns.repeatability(scores.get((record_key(row), row.get("mem_share")), [])))

    with open(output_file, 'w', encoding="utf-8") as f:
        json.dump(rows, f, indent=2, cls=NumpyEncoder, allow_nan=False)

    # Sorted so the committed file is byte-stable for the CI freshness check.
    history.sort(key=lambda run: (
        str(run.get("card")), str(run.get("test")),
        str(run.get("date")), str(run.get("version"))))
    history_output = output_file.with_name(HISTORY_OUTPUT_FILE.name)
    with open(history_output, 'w', encoding="utf-8") as f:
        json.dump(history, f, indent=2, cls=NumpyEncoder, allow_nan=False)

    unsupported = dedupe_unsupported(unsupported)
    unsupported_output = output_file.with_name(UNSUPPORTED_OUTPUT_FILE.name)
    with open(unsupported_output, 'w', encoding="utf-8") as f:
        json.dump(unsupported, f, indent=2, cls=NumpyEncoder, allow_nan=False)

    # The error ledger reads the same reports, so it is written beside the other assets and follows output_file the way
    # they do. Incidents are hand-written files kept outside database/, which holds reports only.
    ledger_output = output_file.with_name(FAULT_LEDGER_OUTPUT_FILE.name)
    ledger = fault_ledger.write_ledger(ledger_output, db_dir, incidents_dir, sys.modules[__name__])
    print(f"[Generate] Error ledger: {ledger['summary']['cards_with_findings']} card(s) with findings, "
          f"{len(ledger['incidents'])} incident(s).")

    if methodology_file is not None:
        update_methodology_coverage(rows, methodology_file)
        print(f"[Generate] Toolkit coverage updated in {methodology_file}.")

    print(f"[Generate] Database updated with {len(rows)} records.")
    return rows

if __name__ == "__main__":
    main(methodology_file=METHODOLOGY_FILE)
