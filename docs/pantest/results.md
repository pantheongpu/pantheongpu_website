---
title: Reading Pantest results
description: What PASS, FAIL, ERROR and ABORTED mean in Pantest, coverage warnings, exit codes and what to do after a FAIL.
---

# Reading results

## The result

| Result | Meaning |
| :--- | :--- |
| **PASS** | No mismatch was seen in the tested part of the memory during the run |
| **FAIL** | At least one mismatch or uncorrectable memory error was found. After a self-test, a FAIL means the tool or the driver is suspect |
| **ERROR** | The test could not run or could not finish |
| **ABORTED** | The run was stopped before one full pass was completed, or the temperature limit (`--max-temp`) was reached |

If you press **Stop test** (or Ctrl-C) after at least one full pass and nothing was found, the result is PASS for the shorter run.

A PASS is not proof that a card is healthy:

- Not all memory is tested. The driver, the operating system and other programs keep some of it.
- Some faults appear only when the card is hot, after hours, or when clock speeds change.
- Cards with ECC memory correct single-bit errors before a test can see them. Pantest also reads the ECC counters where the driver provides them.
- If a card crashes or shows artefacts, a PASS does not rule it out.

## Warnings

Read warnings even when the result is PASS. The report also says how much memory was actually tested.

| Warning | What it tells you |
| :--- | :--- |
| Coverage: low coverage | Less than half of the intended region was tested |
| Coverage: allocation refused | The driver stopped giving memory before the planned amount |
| Coverage: small region | The tested region is so small that some reads may come from the GPU's cache and not from its memory |
| Bandwidth drop | Some steps ran much slower than the median. This is indicative only, and is not a data error |

For a coverage warning, close other programs that use the card and run the test again.

## What to do on a FAIL

1. Close other programs, check cooling and remove any overclock.
2. Run the test again. An error that returns, especially at the same address, deserves attention.
3. Keep both reports.
4. Confirm with another test or another computer.

Pantest cannot tell a faulty memory chip from a faulty GPU, and it does not name the faulty part. Do not make a repair or return decision on this result alone.

## Exit codes

For `run` and `selftest` (`pantest.exe` on Windows, `pantest` on Linux):

| Code | Meaning |
| :--- | :--- |
| 0 | PASS |
| 1 | Errors were found, or the self-test failed |
| 2 | Wrong usage |
| 3 | The test could not run or did not finish (ERROR or ABORTED) |
| 5 | PASS, but a report could not be written |

`compare A.json B.json` compares two reports. It exits 1 on a regression and 4 when the two reports cannot be compared.
