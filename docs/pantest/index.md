---
title: Pantest
description: Pantest is a GPU memory test for Windows from PantheonGPU. It fills graphics memory with test patterns, reads it back over and over and reports every word that does not match.
---

<div class="page-intro" markdown>
<p class="page-intro__eyebrow">GPU memory test for Windows, version 0.1.7</p>

# Pantest

Pantest, powered by [PantheonGPU](../index.md)

Pantest fills your graphics memory with test patterns, reads it back over and over, and reports every word that does not match. It has a window for everyday use and a command line for scripts.
</div>

[Download Pantest 0.1.7](releases.md#download){ .md-button .md-button--primary }
[How to run it](how-to-run.md){ .md-button }

## Before you rely on it

- **A PASS is not proof that a card is healthy.** It means that no mismatch was seen in the part of the memory that was tested, during the time the test ran.
- **It has never been run on a card with known-bad memory.** The error detection has been checked only by deliberately flipping bits in test data. We do not know how often it finds real faults.
- **The programs and the installer are not signed.** Windows SmartScreen may warn you.
- **It runs offline.** It sends nothing anywhere, and reports stay on your computer.
- **It is an early release.** Expect bugs, and expect things to change.

## What it does

- Writes patterns (all zeros, all ones, checkerboards, walking bits, addresses and pseudo-random data), reads them back in different orders and rewrites them with their inverse.
- Tests up to 85% of a card's memory by default, and less if other programs are using it. Integrated graphics share the computer's RAM, and at most 2 GiB of it is tested by default.
- Records temperature, clocks, power and ECC error counters where the driver provides them. On Windows that means NVIDIA drivers; these readings are not available for AMD or Intel graphics.
- Writes an HTML and a JSON report.

## What it has been run on

| Hardware (Windows) | What was run |
| :--- | :--- |
| NVIDIA Tesla T4, cloud server with the GRID (WDDM) driver | Command line and window |
| NVIDIA GeForce RTX 3060 (a desktop PC with two of them) | Window and command line, passing runs |
| Intel UHD Graphics 770 (integrated) | Short passing runs, 1 GiB of shared memory |

These runs were made with earlier builds of the same test engine. AMD cards on Windows, Intel Arc, laptop graphics and cards with HBM memory have not been tried. Pantest may work on them, but we have not seen it.

Pantest is a separate program from the open source [Pantheon toolkit](../getting-started.md).
