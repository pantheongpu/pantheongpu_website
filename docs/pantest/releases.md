---
title: Pantest releases
description: Download Pantest, the GPU memory test for Windows, and read the release notes. Version 0.1.7 is the first public release.
---

# Pantest releases

## 0.1.7 { #v017 }

The first public release, for 64-bit Windows.

### Download { #download }

[Download installer (.exe)](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/pantest-0.1.7-setup.exe){ .md-button .md-button--primary }
[Download zip](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/pantest-0.1.7-windows-x86_64.zip){ .md-button }

| File | What it is | SHA-256 |
| :--- | :--- | :--- |
| `pantest-0.1.7-setup.exe` | Installer for the current user, no administrator rights | `b1f65740fc3336e5e949cb538cc86e95f512fd8a06d014734b110564170ad0bb` |
| `pantest-0.1.7-windows-x86_64.zip` | The same programs with nothing to install | `ae65804cae69481c2429799261b8a9f76d726d3befcecd5993b7b58f79bc7264` |

The same values are in [SHA256SUMS](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/SHA256SUMS). Use of Pantest is subject to the [licence](privacy.md#licence).

Then [check the download and run it](how-to-run.md).

### In this release

- A GPU memory test with a simple window (`pantest-gui.exe`) and a command line (`pantest.exe`), using Vulkan.
- Quick, Standard, Long and "Until stopped" runs, and a self-test that checks the tool's own error detection.
- HTML and JSON reports. Temperature, clocks, power and ECC counters where the NVIDIA driver provides them.
- A per-user installer (no administrator rights) and a zip.
- A [licence](privacy.md#licence), shown by the installer.

### Known limits

- A PASS is not proof that a card is healthy.
- It has never been run on a card with known-bad memory.
- The programs and installer are unsigned, so Windows SmartScreen may warn you.
- AMD on Windows, Intel Arc, HBM cards and Windows 10 have not been tried.
- No temperature or power readings on AMD or Intel graphics.

---

Pantest, powered by PantheonGPU
