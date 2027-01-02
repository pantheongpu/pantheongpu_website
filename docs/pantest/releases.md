---
title: Pantest releases
description: Download Pantest, the GPU memory test for Windows and Linux, and read the release notes. Version 0.1.7 is the first public release.
---

# Pantest releases

## 0.1.7 { #v017 }

The first public release, for 64-bit Windows and x86-64 Linux.

### Download { #download }

#### Windows { #download-windows }

[Download installer (.exe)](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/pantest-0.1.7-setup.exe){ .md-button .md-button--primary }
[Download zip](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/pantest-0.1.7-windows-x86_64.zip){ .md-button }

| File | What it is | SHA-256 |
| :--- | :--- | :--- |
| `pantest-0.1.7-setup.exe` | Installer for the current user, no administrator rights | `b1f65740fc3336e5e949cb538cc86e95f512fd8a06d014734b110564170ad0bb` |
| `pantest-0.1.7-windows-x86_64.zip` | The same programs with nothing to install | `ae65804cae69481c2429799261b8a9f76d726d3befcecd5993b7b58f79bc7264` |

The same values are in [SHA256SUMS](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/SHA256SUMS).

Then [check the download and run it](how-to-run.md).

#### Linux { #download-linux }

[Download Debian package (.deb)](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/pantest_0.1.7_amd64.deb){ .md-button .md-button--primary }
[Download tar.gz](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/pantest-0.1.7-linux-x86_64.tar.gz){ .md-button }

| File | What it is | SHA-256 |
| :--- | :--- | :--- |
| `pantest_0.1.7_amd64.deb` | Package for Debian, Ubuntu and relatives | `145354ff2dff6c8a3dfe0bbe003d80d5ec03086f3e56c9a02293cee58683754f` |
| `pantest-0.1.7-linux-x86_64.tar.gz` | For any other distribution, or to run without installing | `73b4161a87369b7a5d080472f390185c42d7e2c9c69feef195f6f51e26874010` |

The same values are in [SHA256SUMS-linux](https://github.com/pantheongpu/pantheongpu_website/releases/download/pantest-v0.1.7/SHA256SUMS-linux). Then [check the download and run it](how-to-run.md#linux).

Use of Pantest is subject to the [licence](privacy.md#licence).

### In this release

Windows:

- A GPU memory test with a simple window (`pantest-gui.exe`) and a command line (`pantest.exe`), using Vulkan.
- Quick, Standard, Long and "Until stopped" runs, and a self-test that checks the tool's own error detection.
- HTML and JSON reports. Temperature, clocks, power and ECC counters where the NVIDIA driver provides them.
- A per-user installer (no administrator rights) and a zip.
- A [licence](privacy.md#licence), shown by the installer.

Linux:

- The same test as a command-line program, using Vulkan. There is no window.
- `quick`, `standard` and `soak` profiles, the self-test, HTML and JSON reports, and `doctor`, which explains why no card is found.
- Temperature, clocks, power and ECC counters where the NVIDIA or AMD driver provides them.
- A Debian package with a man page, and a tar archive.

### Known limits

- A PASS is not proof that a card is healthy.
- It has never been run on a card with known-bad memory.
- The downloads are unsigned, so Windows SmartScreen may warn you.
- AMD on Windows, Intel graphics on Linux, Intel Arc, HBM cards and Windows 10 have not been tried.
- No temperature or power readings on AMD graphics under Windows, or on Intel graphics.
- The Linux download uses Vulkan only (no CUDA or ROCm backend), and there is no ARM build.

---

Pantest, powered by PantheonGPU
