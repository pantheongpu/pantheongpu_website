"""Columns the benchmark table shows that a report does not carry in that form.

Each function takes what a report holds and returns the keys to add to a published row. Three kinds:

* read from the report and cleaned: the host (CPU model, cores, RAM, kernel, virtualization), the error status;
* taken from the profiler counters a ``--profile`` run records: SM, memory and DRAM throughput, L2 hit rate, occupancy;
* worked out from other published fields: share of TDP, share of rated clock, the run-quality label, repeatability.

The rule for all of them is the one the rest of the generator follows: a key is added only when the report holds the
inputs, so a row never carries a value the run did not measure and the table shows N/A, never a zero standing in for one.
Where a label needs a threshold, the threshold is a constant here and is written out on the methodology page.
"""

import math
import re
import statistics

try:  # run as a script (python3 website_utils/generate_web_data.py)
    import fault_ledger
except ImportError:  # imported as a package (tests, other modules)
    from website_utils import fault_ledger

# A run is called thermally throttled when the card spent at least this share of it held back by a thermal limit or
# the power brake. A power cap is not counted: a card that runs at its power limit under a heavy load is working as
# designed, and most of the workloads here do exactly that.
THERMAL_THROTTLE_SHARE = 0.05
# The card was already busy when the run began when its utilisation at the start was at least this many percent.
BUSY_START_UTIL_PCT = 10.0
# Nsight Compute's guidance: a kernel that uses less than this share of both the compute and the memory system is
# limited by latency, not by either of them.
SATURATED_PCT = 60.0

# Every key this module can add. The explorer offers a column for each of them only once a published row has a value.
HOST_COLUMNS = ("cpu_model", "cpu_cores", "host_ram_gb", "kernel", "virtualization")
# Where a rented run ran, from website_utils/report_sources.json (the report itself does not say).
SOURCE_COLUMNS = ("provider", "instance_type")
PROFILE_COLUMNS = ("sm_throughput_pct", "memory_throughput_pct", "dram_throughput_pct", "l2_hit_pct", "occupancy_pct",
                   "bound_by")
DERIVED_COLUMNS = ("power_pct_tdp", "clock_pct_rated", "throttle_share")
REPEATABILITY_COLUMNS = ("runs_count", "run_spread_pct")
SPARSE_COLUMNS = (HOST_COLUMNS + SOURCE_COLUMNS + PROFILE_COLUMNS + DERIVED_COLUMNS + REPEATABILITY_COLUMNS + ("ras_findings",))
# Always offered, because some data exists for every release: the error status and the run-quality label.
ALWAYS_COLUMNS = ("ras_status", "run_quality")
# Of those, the ones that hold words rather than a number (so they have no unit).
TEXT_COLUMNS = ("cpu_model", "kernel", "virtualization", "provider", "instance_type", "bound_by", "ras_status",
                "run_quality")

_NUMBER = re.compile(r"^\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)")
_UNSAFE_TEXT = re.compile(r"[^\w .,()@+/:-]")
TEXT_MAX_CHARS = 80


def number(value):
    """The leading number of ``value`` ("94.02 %" -> 94.02), or None for anything that holds none."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str):
        match = _NUMBER.match(value)
        if match:
            parsed = float(match.group(1))
            return parsed if math.isfinite(parsed) else None
    return None


def clean_text(value):
    """Plain words from a report string, cut down the way the declared run setting is: no markup, no control characters."""
    if not isinstance(value, str):
        return None
    text = " ".join(_UNSAFE_TEXT.sub("", " ".join(value.split())).split())[:TEXT_MAX_CHARS].rstrip()
    return None if text.lower() in {"", "n/a", "na", "unknown", "none"} else text


# --- the host ----------------------------------------------------------------------------------------------------------

def host_columns(data):
    """What the report says about the machine the card was in. None of it names the machine."""
    out = {}
    cpu = data.get("cpu_info") if isinstance(data.get("cpu_info"), dict) else {}
    ram = data.get("ram_info") if isinstance(data.get("ram_info"), dict) else {}
    os_info = data.get("os_info") if isinstance(data.get("os_info"), dict) else {}
    env = data.get("environment") if isinstance(data.get("environment"), dict) else {}

    model = clean_text(cpu.get("model"))
    if model:
        out["cpu_model"] = model
    cores = number(cpu.get("physical_cores"))
    if cores is not None and cores >= 1:
        out["cpu_cores"] = int(cores)

    total = number(ram.get("total"))
    if total is not None and total > 0:
        # "216.26GB"; a report that spells it in megabytes is converted.
        unit = str(ram.get("total")).strip().lower()
        gigabytes = total / 1024.0 if unit.endswith(("mb", "mib")) else total
        out["host_ram_gb"] = int(round(gigabytes))

    kernel = clean_text(os_info.get("release"))
    if kernel:
        out["kernel"] = kernel

    virtualization = virtualization_label(env.get("virtualization"), env.get("container"))
    if virtualization:
        out["virtualization"] = virtualization
    return out


def virtualization_label(virtualization, container):
    """"Bare metal", "kvm" or "kvm, docker container" from what systemd-detect-virt said, or None when it said nothing."""
    # "none" is what systemd-detect-virt says on bare metal, and clean_text would read it as "no value".
    virt = virtualization.strip() if isinstance(virtualization, str) else ""
    if virt.lower() == "none":
        label = "Bare metal"
    else:
        label = clean_text(virt)
        if label is None:
            return None
    cont = container.strip() if isinstance(container, str) else ""
    cont = None if cont.lower() == "none" else clean_text(cont)
    if cont:
        label = f"{label}, {cont} container" if label != "Bare metal" else f"{cont} container on bare metal"
    return label


# --- the profiler ------------------------------------------------------------------------------------------------------

# Nsight Compute metric names a --profile run writes into the row as "Counter <name>", each holding text like "94.02 %".
PROFILE_METRICS = {
    "sm": "sm__throughput.avg.pct_of_peak_sustained_elapsed",
    "dram": "dram__throughput.avg.pct_of_peak_sustained_elapsed",
    "l1": "l1tex__throughput.avg.pct_of_peak_sustained_elapsed",
    "l2": "lts__throughput.avg.pct_of_peak_sustained_elapsed",
    "l2_hit": "lts__t_sector_hit_rate.pct",
    "occupancy": "sm__warps_active.avg.pct_of_peak_sustained_active",
}


def share_pct(value):
    """A share of a whole, to one decimal; None when the counter was not read or reads above 100 %.

    A hit rate or occupancy above 100 % is not a measurement (the counter was summed over units the profiler did not
    average), so it is left out rather than published. A hair over, from rounding, is read as 100.
    """
    if value is None or value < 0 or value > 100.5:
        return None
    return round(min(value, 100.0), 1)


def bound_by(compute_pct, memory_pct):
    """Which side limited the kernel, by Nsight Compute's own rule: neither saturated means latency."""
    if compute_pct < SATURATED_PCT and memory_pct < SATURATED_PCT:
        return "Latency"
    return "Compute" if compute_pct >= memory_pct else "Memory"


def profile_columns(test):
    """Throughput, hit rate and occupancy from a profiled run's counters, and which side the kernel was bound by.

    "Memory throughput" is the largest of the DRAM, L2 and L1 figures, the way Nsight Compute reports it. Only NVIDIA
    profile rows carry these counters; an AMD row or an unprofiled one adds nothing.
    """
    read = {key: number(test.get(f"Counter {name}")) for key, name in PROFILE_METRICS.items()}
    out = {}
    pct = {key: share_pct(value) for key, value in read.items()}
    if pct["sm"] is not None:
        out["sm_throughput_pct"] = pct["sm"]
    memory = [pct[key] for key in ("dram", "l1", "l2") if pct[key] is not None]
    if memory:
        out["memory_throughput_pct"] = max(memory)
    if pct["dram"] is not None:
        out["dram_throughput_pct"] = pct["dram"]
    if pct["l2_hit"] is not None:
        out["l2_hit_pct"] = pct["l2_hit"]
    if pct["occupancy"] is not None:
        out["occupancy_pct"] = pct["occupancy"]
    if "sm_throughput_pct" in out and "memory_throughput_pct" in out:
        out["bound_by"] = bound_by(out["sm_throughput_pct"], out["memory_throughput_pct"])
    return out


# --- the error counters ------------------------------------------------------------------------------------------------

def reliability(test):
    """(columns, counts) for one row: an error status, how many findings the ledger reads in the counters, and the
    findings split by severity (``counts`` is None when the run had no counters, which is not the same as none moving).

    The status is the GPU errors page's reading, not the tool's own RAS Status. The tool calls any change in a PCIe
    counter a warning, and idle links drop into recovery and come back all the time, so a third of all runs carry that
    warning. The ledger sets link recovery aside as routine and the status here follows it, so the table and the page
    cannot disagree: Clean means no counter moved apart from link recovery, Warning that a counter moved, Error that an
    uncorrectable or fatal one did, Unavailable that the counters could not be read.
    """
    status = str(test.get("RAS Status") or "").strip().upper()
    if status == "UNAVAILABLE":
        return {"ras_status": "Unavailable"}, None
    if status not in fault_ledger.COUNTER_STATUSES:
        return {}, None
    findings = [f for f in fault_ledger.parse_delta(test.get("RAS Error Delta")) if f["severity"] != "info"]
    counts = {"error": sum(f["severity"] == "error" for f in findings),
              "warning": sum(f["severity"] == "warning" for f in findings)}
    # The tool set ERROR from a word in a line the ledger could not classify: the status still stands.
    if status == "ERROR" and counts["error"] == 0:
        counts["error"] = 1
    label = "Error" if counts["error"] else "Warning" if counts["warning"] else "Clean"
    return {"ras_status": label, "ras_findings": len(findings)}, counts


# --- worked out from other fields --------------------------------------------------------------------------------------

def ratio_pct(part, whole):
    """100 * part / whole to one decimal, or None when either is missing or the whole is not positive."""
    part, whole = number(part), number(whole)
    if part is None or whole is None or whole <= 0 or part < 0:
        return None
    return round(100.0 * part / whole, 1)


def run_quality(record, counts):
    """One label for how fit the run was to compare, from fields the row already holds.

    Flags, most serious first: Errors, Warnings (error counters moved), Thermal throttled, Shared GPU (another process
    was on the card), Busy start (the card was not idle when the run began). A run is "Clean" only when every input
    was read and none of the flags applies; with an input missing and no flag raised, the label is left out, because
    a run that could not be checked is not a clean one.
    """
    flags = []
    if counts is not None:
        if counts["error"]:
            flags.append("Errors")
        if counts["warning"]:
            flags.append("Warnings")

    duration = number(record.get("duration"))
    thermal_s, brake_s = number(record.get("throttle_thermal_s")), number(record.get("throttle_brake_s"))
    thermal_known = thermal_s is not None
    if duration and duration > 0:
        if thermal_known:
            held = thermal_s + (brake_s or 0.0)
            if held / duration >= THERMAL_THROTTLE_SHARE:
                flags.append("Thermal throttled")
        else:
            # Releases before the per-cause seconds only name the most common reason, and count every cause in the time.
            reason = str(record.get("throttle") or "")
            time_s = number(record.get("throttle_time"))
            if (("Thermal" in reason or "Power Brake" in reason) and time_s is not None
                    and time_s / duration >= THERMAL_THROTTLE_SHARE):
                flags.append("Thermal throttled")

    others = number(record.get("other_gpu_procs"))
    if others is not None and others > 0:
        flags.append("Shared GPU")
    start_util = number(record.get("start_util"))
    if start_util is not None and start_util >= BUSY_START_UTIL_PCT:
        flags.append("Busy start")

    if flags:
        return ", ".join(flags)
    everything_read = counts is not None and others is not None and thermal_known and start_util is not None
    return "Clean" if everything_read else None


def derived_columns(record, counts):
    """Share of TDP and of rated clock, share of the run under a clock limit, and the run-quality label."""
    out = {}
    power_pct = ratio_pct(record.get("power_avg"), record.get("power_limit"))
    if power_pct is not None:
        out["power_pct_tdp"] = power_pct
    clock_pct = ratio_pct(record.get("clock_avg"), record.get("max_clock_mhz"))
    if clock_pct is not None:
        out["clock_pct_rated"] = clock_pct
    # Only where the run also says which cause held the clock back: older reports count every cause in "Throttle Time".
    if number(record.get("throttle_thermal_s")) is not None:
        share = ratio_pct(record.get("throttle_time"), record.get("duration"))
        if share is not None:
            out["throttle_share"] = min(share, 100.0)
    quality = run_quality(record, counts)
    if quality:
        out["run_quality"] = quality
    return out


def repeatability(scores):
    """How many runs one card has of one workload and how far they spread: (best - worst) / median, in percent.

    ``scores`` are the card's runs of one workload at one length under one release, tuned runs left out by the caller.
    """
    values = sorted(v for v in (number(s) for s in scores) if v is not None and v > 0)
    if not values:
        return {}
    out = {"runs_count": len(values)}
    if len(values) >= 2:
        out["run_spread_pct"] = round(100.0 * (values[-1] - values[0]) / statistics.median(values), 1)
    return out
