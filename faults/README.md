# Fault incidents

Hand-written records of GPU faults that an error counter did not catch on its own. The "GPU errors" page publishes them
next to the counters that `website_utils/fault_ledger.py` reads out of `database/`.

One JSON file per incident in `incidents/`, named `<date>-<what>.json`. The build validates every file and stops on a bad
one, so a mistake never reaches the site.

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Lower-case words joined by hyphens; the same as the file name without `.json`. |
| `date` | yes | `YYYY-MM-DD`, the day it happened. |
| `gpu` | yes | The model, as the driver names it. |
| `class` | yes | `observed` (seen in normal use), `independent` (the fault was established before the test, by a vendor, a seller or another tool) or `induced` (caused on purpose or by our own probe). |
| `kind` | yes | A few words: `hang`, `firmware-halt`, `ecc`, `artifacts`. |
| `summary` | yes | What happened, in a sentence or two. |
| `signals` | yes | The messages or counters that showed it, as a list of strings. |
| `what_we_know` | yes | What was established, and how. |
| `what_we_do_not_know` | yes | What was not. A fault claim without this is not finished. |
| `card` | no | The card's UUID, when it is already public in a report. |
| `driver` | no | The driver version. |
| `recovery` | no | What cleared it. |

Never put a host name, an IP address, a PCI bus address, a file path or an e-mail address in a file here. This repository is
public. The build rejects IP addresses, bus addresses, file paths, e-mail addresses and names of the form `server1`; a host
name it cannot recognise is on whoever writes the file. Describe the machine by what it is ("a lab workstation"), not by
what it is called.

`slow_cards.json`, next to this file, is not an incident list. It holds the cards that run slower than others of their
model, and `python3 -m website_utils.slow_cards --as-of YYYY-MM-DD` writes it. Read every row before committing a new one:
it names a real card. The build rejects it if a field is missing or if it names a host.

Do not write "defective" on the strength of one counter. Say what was seen, on what, and what else could explain it.
