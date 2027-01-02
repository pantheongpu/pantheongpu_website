"""The GPU error ledger: what the error counters in the published reports say, card by card.

Every Pantheon report row carries two strings about the card's error counters, taken as a snapshot before the workload
and again after it: ``RAS Status`` (CLEAN, WARNING, ERROR or UNAVAILABLE) and ``RAS Error Delta`` (what changed during
the run, joined with " || "). This module reads those, groups them by card, and merges in the hand-written incident
files under ``faults/incidents/`` for faults that no counter caught (a hang, a card that reset itself, a fault we caused
on purpose). The result is ``docs/assets/fault_ledger.json``, which the "GPU errors" page draws.

What it does NOT do, and the page says so:

* It never calls a card defective. A counter measures the link or the memory during one run; PCIe errors in particular
  can come from the slot, riser, cable or host as easily as from the card.
* It never reads a missing counter as zero. A run whose telemetry was unavailable is counted as "no counters", not clean.
* It publishes no dmesg text. Kernel lines carry bus addresses and timestamps, so an event is reduced to its kind
  (an Xid number, or the AER severity) before it is written.

The leaderboard code owns the definition of "one card" and of "the same measurement counted twice". Both are passed in
(``tools`` is generate_web_data itself) so there is exactly one copy of each.
"""

import json
import re
from pathlib import Path

SCHEMA_VERSION = 1

# What the counters can say, most serious first. "info" is bookkeeping, not a finding.
SEVERITIES = ("error", "warning", "info")

# A counter name containing one of these is an uncorrectable or fatal condition. This is Pantheon's own rule (its RAS
# Status column uses the same words), kept so the ledger and the reports never disagree about what an error is. It
# includes PCIe "uncorrectable non-fatal", which is a real uncorrectable error that the link survived.
ERROR_TOKENS = ("uncorrect", "fatal", "poison", "unrecoverable")

# Xid codes that name a hardware fault, from NVIDIA's Xid catalogue. Every other Xid (a faulting application, a driver
# reset) is recorded as a warning: it is real, but it says little about the silicon.
HARDWARE_XIDS = {48, 62, 63, 64, 74, 79, 94, 95, 119, 120}

# A PCI bus address (0000:3b:00.0). Counter names from sysfs carry one; it names a host slot, so it is removed.
BDF = re.compile(r"\b[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]\b", re.IGNORECASE)
# "NVRM: Xid (PCI:0000:3b:00): 79, ..." -- the bus address sits inside the parentheses, so the code is the number after them.
XID = re.compile(r"\bXid\b\s*(?:\([^)]*\))?\s*:?\s*(\d+)", re.IGNORECASE)
COUNTER = re.compile(r"^(?P<label>.+?) \+(?P<value>[0-9][0-9.eE+-]*)$")
# Boot-time kernel lines that mention AER without reporting an error ("platform does not support [... AER ...]").
AER_NOISE = re.compile(r"_OSC|does not support|hotplug|capability|enabled", re.IGNORECASE)

EVENT_PREFIX = "PCIe AER: "
COUNTER_STATUSES = {"CLEAN", "WARNING", "ERROR"}

INCIDENT_CLASSES = {
    "observed": "seen on a card in normal use",
    "independent": "the card's fault was established before the test, by a vendor, a seller or another tool",
    "induced": "caused on purpose or by our own probe",
}
INCIDENT_REQUIRED = ("id", "date", "gpu", "class", "kind", "summary", "signals", "what_we_know", "what_we_do_not_know")
INCIDENT_OPTIONAL = ("card", "driver", "recovery", "references")
# Anything that names a host or a place in a host's file system must not reach a public file.
INCIDENT_FORBIDDEN = (
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "an IP address"),
    (BDF, "a PCI bus address"),
    (re.compile(r"\bserver\d+\b", re.IGNORECASE), "a host name"),
    (re.compile(r"/(?:home|root|Users)/"), "a file system path"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "an e-mail address"),
)


# faults/slow_cards.json: cards that run slower than their peers, written by website_utils/slow_cards.py and reviewed.
SLOW_CARD_FIELDS = ("card", "gpu", "machines", "releases", "drivers", "dates", "workloads_compared", "workloads_slow",
                    "typical_shortfall_percent", "same_machine_shortfall_percent", "same_machine_cards", "same_driver_cards",
                    "clock_ratio", "temperature_ratio", "also_at_strict_limit", "slow_workloads")


def severity_of(name):
    """error / warning for a counter or event name, by the same words Pantheon's RAS Status uses."""
    return "error" if any(token in name.lower() for token in ERROR_TOKENS) else "warning"


def classify_counter(label):
    """(family, metric, severity) for one ``source.metric`` label from a RAS Error Delta string."""
    source, _, metric = label.partition(".")
    metric = BDF.sub("<pci-device>", metric)
    low = metric.lower()
    if low == "pcie.l0_to_recovery":
        # The link dropped into recovery and came back. Idle links do this routinely, so it is counted but is not a finding.
        return "link_recovery", metric, "info"
    if low.startswith("pcie."):
        family = "pcie_transport"
    elif source == "linux_pcie_aer" or "aer_" in low:
        family = "pcie_aer"
    elif low.startswith("retired_pages"):
        family = "memory_retirement"
    elif "remap" in low:
        family = "row_remap"
    elif "ecc" in low:
        family = "ecc"
    elif source == "amd_cper" or "cper" in low:
        family = "amd_cper"
    else:
        family = "other"
    return family, metric, severity_of(low)


def classify_event(line):
    """(family, metric, severity) for one kernel line the tool captured, or None for a line that reports nothing.

    The line itself is never kept: it holds a bus address and a timestamp. Only its kind survives.
    """
    text = line[len(EVENT_PREFIX):] if line.startswith(EVENT_PREFIX) else line
    match = XID.search(text)
    if match:
        code = int(match.group(1))
        return "xid", f"xid.{code}", "error" if code in HARDWARE_XIDS else "warning"
    if AER_NOISE.search(text):
        return None
    low = text.lower()
    if "non-fatal" in low or "nonfatal" in low:
        return "pcie_aer_event", "aer_event.uncorrected_nonfatal", "error"
    if "uncorrect" in low or "fatal" in low:
        return "pcie_aer_event", "aer_event.uncorrected_fatal" if "fatal" in low else "aer_event.uncorrected", "error"
    if "corrected" in low:
        return "pcie_aer_event", "aer_event.corrected", "warning"
    return "pcie_aer_event", "aer_event.other", "warning"


def parse_delta(text):
    """Split a RAS Error Delta string into findings: [{family, metric, severity, delta}]."""
    findings = []
    if not isinstance(text, str):
        return findings
    for part in text.split(" || "):
        part = part.strip()
        if not part or part == "None" or part.startswith(("RAS/AER telemetry", "Workload did not start")):
            continue
        if part.startswith(EVENT_PREFIX):
            event = classify_event(part)
            if event:
                family, metric, severity = event
                findings.append({"family": family, "metric": metric, "severity": severity, "delta": 1})
            continue
        match = COUNTER.match(part)
        if not match:
            continue
        try:
            value = float(match.group("value"))
        except ValueError:
            continue
        family, metric, severity = classify_counter(match.group("label"))
        findings.append({"family": family, "metric": metric, "severity": severity,
                         "delta": int(value) if value == int(value) else value})
    return findings


def lookup_gpu(info_map, gid):
    """The GPU's static info for a result row, exactly as the leaderboard looks it up."""
    return info_map.get(gid, {})


def runs_from_report(data, name, tools):
    """One entry per result row of a report: who ran it, when, with what counters. Excluded reports yield nothing."""
    if not isinstance(data, dict) or "test_results" not in data:
        return []
    if tools.not_a_gpu_measurement(data):
        return []
    status = str(data.get("run_status", "complete")).lower()
    info_map = {g.get("id", 0): g for g in data.get("gpu_static_info") or []}
    report_version = tools.first_present(data, ["Version", "pantheon_version"], "1.0.0")
    runs = []
    for test in data.get("test_results") or []:
        g_info = lookup_gpu(info_map, test.get("GPU ID", 0))
        gpu = tools.normalize_gpu_name(g_info.get("name", f"Unknown GPU {test.get('GPU ID', 0)}"))
        identity = tools.card_identity({
            "uuid": g_info.get("uuid", "Unknown"), "serial": g_info.get("serial", "Unknown"),
            "gpu": gpu, "vram": g_info.get("memory_total", "N/A"),
            "driver": tools.clean_driver(g_info.get("driver_version")),
        })
        version = test.get("Version", report_version)
        if tools.is_unknown_version(version) and not tools.is_unknown_version(report_version):
            version = report_version
        ras_status = str(test.get("RAS Status") or "").upper()
        delta = test.get("RAS Error Delta")
        runs.append({
            "card": identity,
            "gpu": gpu,
            "manufacturer": tools.infer_manufacturer(g_info.get("manufacturer", "Unknown"), gpu),
            "driver": tools.clean_driver(g_info.get("driver_version")),
            "test": test.get("Test Name", "unknown"),
            "version": version,
            "duration": test.get("Duration"),
            "date": data.get("timestamp", "Unknown"),
            "report": name,
            "run_status": status,
            "ras_status": ras_status,
            "has_counters": ras_status in COUNTER_STATUSES,
            "findings": parse_delta(delta) if ras_status in COUNTER_STATUSES else [],
            # Fields the leaderboard's duplicate rule keys on. The counters stand in for the score: two rows that
            # differ in what they counted are two measurements, however alike the rest of them is.
            "score": f"{ras_status}|{delta}",
            "unit": "",
            "_kind": data.get("record_kind"),
        })
    return runs


def load_incidents(incidents_dir):
    """Every hand-written incident, validated, newest first. A bad file stops the build rather than reaching the site."""
    incidents = []
    directory = Path(incidents_dir)
    if not directory.is_dir():
        return incidents
    for path in sorted(directory.glob("*.json")):
        incident = json.loads(path.read_text(encoding="utf-8"))
        validate_incident(incident, path.name)
        if incident["id"] != path.stem:
            raise ValueError(f"{path.name}: id {incident['id']!r} must match the file name")
        incidents.append(incident)
    ids = [incident["id"] for incident in incidents]
    if len(ids) != len(set(ids)):
        raise ValueError("faults/incidents: two incidents share an id")
    incidents.sort(key=lambda item: (item["date"], item["id"]), reverse=True)
    return incidents


def validate_incident(incident, name="incident"):
    if not isinstance(incident, dict):
        raise ValueError(f"{name}: an incident is a JSON object")
    missing = [key for key in INCIDENT_REQUIRED if key not in incident]
    if missing:
        raise ValueError(f"{name}: missing {', '.join(missing)}")
    unknown = sorted(set(incident) - set(INCIDENT_REQUIRED) - set(INCIDENT_OPTIONAL))
    if unknown:
        raise ValueError(f"{name}: unknown field(s) {', '.join(unknown)}")
    if incident["class"] not in INCIDENT_CLASSES:
        raise ValueError(f"{name}: class must be one of {', '.join(sorted(INCIDENT_CLASSES))}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(incident["date"])):
        raise ValueError(f"{name}: date must be YYYY-MM-DD")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(incident["id"])):
        raise ValueError(f"{name}: id must be lower-case words joined by hyphens")
    if not isinstance(incident["signals"], list) or not all(isinstance(item, str) for item in incident["signals"]):
        raise ValueError(f"{name}: signals is a list of strings")
    text = json.dumps(incident)
    for pattern, what in INCIDENT_FORBIDDEN:
        if pattern.search(text):
            raise ValueError(f"{name}: contains {what}; a public file must not name a host")


def load_slow_cards(path):
    """The reviewed list of slow cards, validated, or None if there is none. A bad file stops the build."""
    path = Path(path)
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("cards"), list):
        raise ValueError(f"{path.name}: expected an object with a list of cards")
    missing = [key for key in ("as_of", "cards_judged", "rule") if key not in data]
    for card in data["cards"]:
        missing += [key for key in SLOW_CARD_FIELDS if key not in card]
    if missing:
        raise ValueError(f"{path.name}: missing {', '.join(sorted(set(missing)))}")
    text = json.dumps(data)
    for pattern, what in INCIDENT_FORBIDDEN:
        if pattern.search(text):
            raise ValueError(f"{path.name}: contains {what}; a public file must not name a host")
    return data


def build_ledger(db_dir, incidents_dir, tools):
    """Read every report and incident file and return the ledger as a JSON-ready dict."""
    runs = []
    skipped = 0
    for path in sorted(Path(db_dir).rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            # generate_web_data.py already fails the build on an unreadable report; do not hide that by also failing here.
            skipped += 1
            continue
        runs.extend(runs_from_report(data, path.name, tools))

    # The same rule the history chart uses: a run writes a per-test record and a summary repeating it.
    runs = tools.dedupe_history(runs)

    cards = {}
    models = {}
    events = []
    for run in runs:
        card = cards.setdefault(run["card"], {
            "id": run["card"], "gpu": run["gpu"], "manufacturer": run["manufacturer"],
            "runs": 0, "runs_with_counters": 0, "runs_with_findings": 0, "runs_with_errors": 0,
            "runs_with_link_recovery": 0, "incomplete_runs": 0,
            "first_seen": run["date"], "last_seen": run["date"], "drivers": set(), "versions": set(),
            "metrics": {},
        })
        model = models.setdefault(run["gpu"], {
            "gpu": run["gpu"], "manufacturer": run["manufacturer"], "cards": set(), "cards_with_counters": set(),
            "cards_with_findings": set(), "cards_with_errors": set(), "runs": 0, "runs_with_counters": 0,
            "runs_with_findings": 0,
        })
        card["runs"] += 1
        model["runs"] += 1
        model["cards"].add(run["card"])
        card["first_seen"] = min(card["first_seen"], run["date"])
        card["last_seen"] = max(card["last_seen"], run["date"])
        if run["driver"] != "N/A":
            card["drivers"].add(run["driver"])
        card["versions"].add(str(run["version"]))
        if run["run_status"] in {"partial", "failed", "incomplete"}:
            card["incomplete_runs"] += 1
        if not run["has_counters"]:
            continue
        card["runs_with_counters"] += 1
        model["runs_with_counters"] += 1
        model["cards_with_counters"].add(run["card"])
        real = [item for item in run["findings"] if item["severity"] != "info"]
        if any(item["family"] == "link_recovery" for item in run["findings"]):
            card["runs_with_link_recovery"] += 1
        if real:
            card["runs_with_findings"] += 1
            model["runs_with_findings"] += 1
            model["cards_with_findings"].add(run["card"])
        if any(item["severity"] == "error" for item in real):
            card["runs_with_errors"] += 1
            model["cards_with_errors"].add(run["card"])
        for item in run["findings"]:
            bucket = card["metrics"].setdefault(item["metric"], {
                "family": item["family"], "severity": item["severity"], "runs": 0, "total": 0})
            bucket["runs"] += 1
            bucket["total"] += item["delta"]
        for item in real:
            events.append({
                "card": run["card"], "gpu": run["gpu"], "date": run["date"], "test": run["test"],
                "version": str(run["version"]), "driver": run["driver"], "family": item["family"],
                "metric": item["metric"], "severity": item["severity"], "delta": item["delta"],
                "report": run["report"],
            })

    incidents = load_incidents(incidents_dir)

    def rank(card):
        worst = "error" if card["runs_with_errors"] else "warning" if card["runs_with_findings"] else "info"
        return SEVERITIES.index(worst)

    # Only cards with something to say are listed; the rest are in the totals. A list of every clean card would be
    # thousands of rows saying nothing.
    listed = []
    for card in cards.values():
        if not (card["runs_with_findings"] or card["runs_with_link_recovery"]):
            continue
        card["drivers"] = sorted(card["drivers"])
        card["versions"] = sorted(card["versions"])
        card["metrics"] = {key: card["metrics"][key] for key in sorted(card["metrics"])}
        card["severity"] = SEVERITIES[rank(card)]
        listed.append(card)
    listed.sort(key=lambda card: (rank(card), -card["runs_with_findings"], -card["runs_with_link_recovery"], card["id"]))

    model_rows = []
    for model in models.values():
        model_rows.append({
            "gpu": model["gpu"], "manufacturer": model["manufacturer"], "cards": len(model["cards"]),
            "cards_with_counters": len(model["cards_with_counters"]),
            "cards_with_findings": len(model["cards_with_findings"]),
            "cards_with_errors": len(model["cards_with_errors"]),
            "runs": model["runs"], "runs_with_counters": model["runs_with_counters"],
            "runs_with_findings": model["runs_with_findings"],
        })
    model_rows.sort(key=lambda row: (-row["cards_with_findings"], -row["cards_with_counters"], row["gpu"]))

    events.sort(key=lambda item: (item["date"], item["card"], item["metric"], item["test"], item["report"]),
                reverse=True)
    families = {}
    for item in events:
        bucket = families.setdefault(item["family"], {"events": 0, "runs": 0})
        bucket["events"] += item["delta"]
        bucket["runs"] += 1

    with_counters = [card for card in cards.values() if card["runs_with_counters"]]
    return {
        "schema_version": SCHEMA_VERSION,
        "summary": {
            "runs": len(runs),
            "runs_with_counters": sum(card["runs_with_counters"] for card in cards.values()),
            "runs_without_counters": len(runs) - sum(card["runs_with_counters"] for card in cards.values()),
            "cards": len(cards),
            "cards_with_counters": len(with_counters),
            "cards_with_findings": sum(1 for card in cards.values() if card["runs_with_findings"]),
            "cards_with_errors": sum(1 for card in cards.values() if card["runs_with_errors"]),
            "cards_with_link_recovery_only": sum(
                1 for card in cards.values() if card["runs_with_link_recovery"] and not card["runs_with_findings"]),
            "findings_by_family": {key: families[key] for key in sorted(families)},
            "unreadable_files": skipped,
        },
        "models": model_rows,
        "cards": listed,
        "events": events,
        "incidents": incidents,
        "slow_cards": load_slow_cards(Path(incidents_dir).parent / "slow_cards.json"),
    }


def write_ledger(output_file, db_dir, incidents_dir, tools):
    ledger = build_ledger(db_dir, incidents_dir, tools)
    output_file = Path(output_file)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    # Sorted keys and a fixed indent keep the file byte-stable, so two builds of the same reports compare equal.
    output_file.write_text(json.dumps(ledger, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return ledger
