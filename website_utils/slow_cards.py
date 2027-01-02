"""Cards that ran slower than other cards of the same model, with no error counter to explain it.

    python3 -m website_utils.slow_cards --as-of 2027-01-01

writes ``faults/slow_cards.json``, which the "GPU errors" page shows. It is run by hand and the result is reviewed before
it is committed: a published row names a real card, so nothing here is rebuilt on every publish.

A card is judged only against runs that match: same model, release, workload, unit, memory share and run mode (with or
without ``--profile``), at shipped settings, on an otherwise idle card, for at least 250 s. A workload is slow when the
card is below the others by more than ``LIMIT`` times the usual card-to-card spread of that workload, and by at least
``FLOOR``. A card is listed when at least ``MIN_SLOW`` different workloads are slow and they are still slow against at
least ``MIN_MACHINE_PEERS`` other cards on the same machine type.

The driver is not part of the match, so each listed card says how many of the cards it is compared with ran its driver.

A listed card is not a faulty card. Cooling, the host or a provider's clock setting give the same numbers. A card that is
not listed has not been cleared: without enough comparable runs it is not judged at all.
"""

import argparse
import collections
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "faults" / "slow_cards.json"

SCHEMA_VERSION = 1
LIMIT = 5.0               # times the usual card-to-card spread of the workload
STRICT_LIMIT = 8.0        # each listed card also says whether it is still listed at this
FLOOR = 0.03              # a smaller gap than this is never called slow
MIN_PEERS = 4             # cards that ran the same thing, this one included, before a comparison is made
MIN_SLOW = 3              # different workloads that must be slow
MIN_MACHINE_PEERS = 3     # other cards on the same machine type needed to rule the machine type out
MIN_SECONDS = 250
MIN_RELEASE = (1, 0, 19)

# Their scores depend on the host at least as much as on the card.
HOST_BOUND = {"pcie_bandwidth", "allocation_fragmentation", "scheduler"}
MULTI_GPU = {"all_reduce", "nccl_all_reduce", "p2p_matrix", "p2p_thrasher"}


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def release(version):
    try:
        return tuple(int(part) for part in str(version).split(".")[:3])
    except ValueError:
        return (0,)


def median(values):
    values = [value for value in values if value is not None]
    return statistics.median(values) if values else None


def load(db_dir, sources_file, tuned_file, tools):
    """Every result that can be compared, as a list of dicts. ``tools`` is generate_web_data."""
    tuned = {name for group in json.loads(Path(tuned_file).read_text(encoding="utf-8"))["groups"] for name in group["reports"]}
    machines = {name: f'{group["provider"]} {group["instance_type"]}'
                for group in json.loads(Path(sources_file).read_text(encoding="utf-8"))["groups"] for name in group["reports"]}
    runs, seen = [], set()
    for path in sorted(Path(db_dir).rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            gpus = {str(gpu.get("id")): gpu for gpu in data["gpu_static_info"]}
            results = data["test_results"]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
        if tools.not_a_gpu_measurement(data) or path.name in tuned or data.get("run_setting"):
            continue
        if str(data.get("run_status", "complete")).lower() in {"partial", "failed", "incomplete"}:
            continue
        for test in results:
            gpu = gpus.get(str(test.get("GPU ID"))) or (next(iter(gpus.values())) if len(gpus) == 1 else None)
            if not gpu or not str(gpu.get("uuid") or "").startswith(("GPU-", "0x")):
                continue
            name, score = test.get("Test Name"), number(test.get("Score"))
            enforced, default = number(gpu.get("power_limit_enforced")), number(gpu.get("power_limit_default"))
            if name in MULTI_GPU or name in HOST_BOUND or not score or score <= 0 or test.get("Unit") in ("ERR", "SKIP"):
                continue
            if (enforced and default and enforced < default - 0.5) or str(gpu.get("ecc_mode")) == "Disabled":
                continue
            if (number(test.get("Duration (s)")) or 0) < MIN_SECONDS or (number(test.get("Other GPU Processes")) or 0) > 0:
                continue
            version = str(test.get("Version") or data.get("pantheon_version"))
            if release(version) < MIN_RELEASE:
                continue
            mode = "profile" if any(key.startswith("Profile") for key in test) else "normal"
            run = dict(
                card=str(gpu["uuid"]), gpu=tools.normalize_gpu_name(gpu.get("name")), test=name, unit=str(test.get("Unit")),
                memory=str(test.get("Mem Usage (%)")), version=version, mode=mode, score=score, driver=str(gpu.get("driver_version")),
                clock=number(test.get("Avg Clock (MHz)") or test.get("Avg Clock(MHz)")), temperature=number(test.get("Max Temp (C)")),
                machine=machines.get(path.name), date=str(data.get("timestamp", ""))[:10])
            # A run writes a record per test and a summary that repeats it; the same numbers twice are one measurement.
            key = (run["card"], name, run["memory"], version, mode, score, run["clock"], number(test.get("Avg Power (W)")))
            if key not in seen:
                seen.add(key)
                runs.append(run)
    return runs


def comparisons(runs):
    """(what was run) -> card -> its results. Everything that changes a score is part of the key."""
    table = collections.defaultdict(lambda: collections.defaultdict(list))
    for run in runs:
        table[(run["gpu"], run["test"], run["unit"], run["memory"], run["version"], run["mode"])][run["card"]].append(run)
    return table


def spreads(table):
    """The usual card-to-card spread (log scale) of each workload, and of each model's workload where 8 or more cards ran it."""
    pooled, own = collections.defaultdict(list), collections.defaultdict(list)
    for key, cards in table.items():
        if len(cards) < 6:
            continue
        scores = [statistics.median([run["score"] for run in mine]) for mine in cards.values()]
        middle = statistics.median(scores)
        for score in scores:
            pooled[key[1]].append(abs(math.log(score / middle)))
            if len(scores) >= 8:
                own[(key[0], key[1])].append(abs(math.log(score / middle)))
    return tuple({key: 1.4826 * statistics.median(values) for key, values in group.items()} for group in (pooled, own))


def judge(runs, limit):
    """card -> one entry per comparison it took part in."""
    table = comparisons(runs)
    pooled, own = spreads(table)
    judged = collections.defaultdict(list)
    for key, cards in table.items():
        if len(cards) < MIN_PEERS:
            continue
        medians = {field: {card: median(run[field] for run in mine) for card, mine in cards.items()}
                   for field in ("score", "clock", "temperature")}
        middle = {field: median(values.values()) for field, values in medians.items()}
        allowed = max(limit * max(pooled.get(key[1], 0.02), own.get((key[0], key[1]), 0.0)), FLOOR)
        machine_scores, drivers = collections.defaultdict(dict), collections.defaultdict(set)
        for card, mine in cards.items():
            for run in mine:
                drivers[(run["machine"], run["driver"])].add(card)
            for machine in {run["machine"] for run in mine if run["machine"]}:
                machine_scores[machine][card] = statistics.median([run["score"] for run in mine if run["machine"] == machine])
        for card, mine in cards.items():
            gap = math.log(medians["score"][card] / middle["score"])
            same_machine = []
            peers, same_driver = set(), set()
            for run in mine:
                others = {other: score for other, score in machine_scores.get(run["machine"], {}).items() if other != card}
                if len(others) >= MIN_MACHINE_PEERS:
                    same_machine.append(run["score"] / statistics.median(others.values()) - 1)
                    peers.update(others)
                    same_driver.update(drivers[(run["machine"], run["driver"])] - {card})
            ratio = {field: medians[field][card] / middle[field] if medians[field][card] and middle[field] else None
                     for field in ("clock", "temperature")}
            judged[card].append(dict(test=key[1], mode=key[5], gap=gap, slow=gap < -allowed, runs=mine,
                                     same_machine=same_machine, peers=peers, same_driver=same_driver, **ratio))
    return judged


def listed(judged):
    """The cards that meet the rule, worst first."""
    out = []
    for card, rows in judged.items():
        slow = [row for row in rows if row["slow"]]
        tests = {row["test"] for row in slow}
        if len(tests) < MIN_SLOW:
            continue
        checked = {row["test"] for row in slow if row["same_machine"]}
        gaps = [gap for row in slow for gap in row["same_machine"]]
        if len(checked) < MIN_SLOW or statistics.median(gaps) > -FLOOR:
            continue
        runs = [run for row in slow for run in row["runs"]]
        worst = {}
        for row in slow:
            worst[row["test"]] = min(worst.get(row["test"], 0.0), 100 * (math.exp(row["gap"]) - 1))
        clock, temperature = median(row["clock"] for row in slow), median(row["temperature"] for row in slow)
        out.append({
            "card": card,
            "gpu": runs[0]["gpu"],
            "machines": sorted({run["machine"] for run in runs if run["machine"]}),
            "releases": sorted({run["version"] for run in runs}, key=release),
            "dates": sorted({run["date"] for run in runs}),
            "workloads_compared": len({row["test"] for row in rows}),
            "workloads_slow": len(tests),
            "typical_shortfall_percent": round(100 * (1 - math.exp(statistics.median(row["gap"] for row in slow))), 1),
            "same_machine_shortfall_percent": round(-100 * statistics.median(gaps), 1),
            "same_machine_cards": len(set().union(*(row["peers"] for row in slow))),
            "same_driver_cards": len(set().union(*(row["same_driver"] for row in slow))),
            "drivers": sorted({run["driver"] for run in runs}),
            "clock_ratio": round(clock, 2) if clock else None,
            "temperature_ratio": round(temperature, 2) if temperature else None,
            "slow_workloads": [{"test": test, "percent": round(value, 1)} for test, value in sorted(worst.items(), key=lambda item: (item[1], item[0]))],
        })
    return sorted(out, key=lambda card: (-card["workloads_slow"] / card["workloads_compared"], -card["typical_shortfall_percent"], card["card"]))


def build(runs, as_of):
    judged = judge(runs, LIMIT)
    strict = {card["card"] for card in listed(judge(runs, STRICT_LIMIT))}
    cards = listed(judged)
    for card in cards:
        card["also_at_strict_limit"] = card["card"] in strict
    return {
        "schema_version": SCHEMA_VERSION,
        "as_of": as_of,
        "cards_judged": sum(1 for rows in judged.values() if len({row["test"] for row in rows}) >= MIN_SLOW),
        "rule": {"limit_times_spread": LIMIT, "strict_limit_times_spread": STRICT_LIMIT, "floor_percent": round(100 * FLOOR),
                 "min_slow_workloads": MIN_SLOW, "min_cards_compared": MIN_PEERS, "min_same_machine_cards": MIN_MACHINE_PEERS,
                 "min_seconds": MIN_SECONDS},
        "cards": cards,
    }


def main(argv=None):
    from website_utils import generate_web_data

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--as-of", required=True, help="date of the database snapshot, YYYY-MM-DD")
    parser.add_argument("--output", default=str(OUTPUT))
    args = parser.parse_args(argv)
    runs = load(ROOT / "database", generate_web_data.REPORT_SOURCES_FILE, ROOT / "website_utils" / "tuned_reports.json", generate_web_data)
    result = build(runs, args.as_of)
    Path(args.output).write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(f'{result["cards_judged"]} cards judged, {len(result["cards"])} listed -> {args.output}')


if __name__ == "__main__":
    main()
