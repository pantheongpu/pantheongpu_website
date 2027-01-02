---
title: Pantest
description: Pantest is a GPU memory test for Windows and Linux from PantheonGPU. It fills graphics memory with test patterns, reads it back over and over and reports every word that does not match.
---

<div class="page-intro" markdown>
<p class="page-intro__eyebrow">GPU memory test for Windows and Linux, version 0.1.7</p>

# Pantest

Pantest, powered by [PantheonGPU](../index.md)

Pantest fills your graphics memory with test patterns, reads it back over and over, and reports every word that does not match. On Windows it has a window for everyday use and a command line for scripts. On Linux it is a command-line program.
</div>

[Download Pantest 0.1.7](releases.md#download){ .md-button .md-button--primary }
[How to run it](how-to-run.md){ .md-button }

## Before you rely on it

- **A PASS is not proof that a card is healthy.** It means that no mismatch was seen in the part of the memory that was tested, during the time the test ran.
- **It has never been run on a card with known-bad memory.** The error detection has been checked only by deliberately flipping bits in test data. We do not know how often it finds real faults.
- **The downloads are not signed.** Windows SmartScreen may warn you.
- **It runs offline.** It sends nothing anywhere, and reports stay on your computer.
- **It is an early release.** Expect bugs, and expect things to change.

## What it does

- Writes patterns (all zeros, all ones, checkerboards, walking bits, addresses and pseudo-random data), reads them back in different orders and rewrites them with their inverse.
- Tests up to 85% of a card's memory by default, and less if other programs are using it. Integrated graphics share the computer's RAM, and at most 2 GiB of it is tested by default.
- Records temperature, clocks, power and ECC error counters where the driver provides them. On Windows that means NVIDIA drivers. On Linux it means the NVIDIA driver and AMD's `amdgpu` driver. Intel graphics give no readings.
- Writes an HTML and a JSON report.

## What it has been run on

| Hardware (Windows) | What was run |
| :--- | :--- |
| NVIDIA Tesla T4, cloud server with the GRID (WDDM) driver | Command line and window |
| NVIDIA GeForce RTX 3060 (a desktop PC with two of them) | Window and command line, passing runs |
| Intel UHD Graphics 770 (integrated) | Short passing runs, 1 GiB of shared memory |

| Hardware (Linux) | Driver |
| :--- | :--- |
| NVIDIA Tesla T4, A10G, L4, L40S, RTX PRO 6000 Blackwell, GeForce RTX 3080 Ti | NVIDIA |
| AMD Radeon RX 6800 | Mesa |
| AMD integrated graphics (Ryzen desktop processor, Radeon 780M) | Mesa |

Apart from the Radeon 780M, these runs were made with earlier builds of the same test engine. The Linux download was tested on a Radeon 780M, and with a software renderer on Ubuntu 20.04, 22.04 and 24.04 and Debian 11 and 12. AMD cards on Windows, Intel graphics on Linux, Intel Arc, laptop graphics cards and cards with HBM memory have not been tried. Pantest may work on them, but we have not seen it.

Pantest is a separate program from the open source [Pantheon toolkit](../getting-started.md).
