---
title: How to run Pantest
description: Requirements, checksum check, install or unpack, and running a GPU memory test with Pantest on Windows (window or command line) and on Linux.
---

# How to run Pantest

This page starts with Windows. For Linux, go to [Pantest on Linux](#linux).

## What you need

- 64-bit Windows. It has been tried on Windows 11 and Windows Server 2022. Windows 10 has not been checked.
- A graphics card with an installed vendor driver that supports Vulkan.
- The card must be in WDDM mode. An NVIDIA data-center card in TCC mode has no Vulkan.

## 1. Check the download

Get the files from the [releases page](releases.md#download). Before you run one, compare its SHA-256 value with the published one. In PowerShell, in the folder that holds the file:

```powershell
Get-FileHash .\pantest-0.1.7-setup.exe -Algorithm SHA256
Get-FileHash .\pantest-0.1.7-windows-x86_64.zip -Algorithm SHA256
```

If the value differs from the published one, delete the file.

## 2. Install or unzip

=== "Installer"

    Run `pantest-0.1.7-setup.exe`. It installs for the current user only, needs no administrator rights and asks you to accept the licence. It goes to `%LOCALAPPDATA%\Programs\Pantest` unless you choose another folder, and adds a Start menu folder with an uninstaller.

    Uninstalling removes the program. Your reports in `Documents\Pantest` are kept.

    <figure markdown="span">
      ![Pantest 0.1.7 Setup window showing the licence agreement with I Agree and Cancel buttons](../assets/pantest/install-1-licence.png){ width="499" loading="lazy" }
      <figcaption>Read the licence and choose <strong>I Agree</strong>.</figcaption>
    </figure>

    <figure markdown="span">
      ![Pantest 0.1.7 Setup window showing the destination folder and an Install button](../assets/pantest/install-2-folder.png){ width="499" loading="lazy" }
      <figcaption>Keep or change the folder, then choose <strong>Install</strong>. In these pictures <code>you</code> stands for your Windows user name.</figcaption>
    </figure>

    <figure markdown="span">
      ![Pantest 0.1.7 Setup finished, with Start Pantest now ticked and a Finish button](../assets/pantest/install-3-finish.png){ width="499" loading="lazy" }
      <figcaption>Choose <strong>Finish</strong>. Leave the box ticked to start Pantest at once.</figcaption>
    </figure>

=== "Zip"

    Unzip the whole folder anywhere and run it from there. Keep `pantest-gui.exe` and `pantest.exe` together.

### Windows SmartScreen

The programs and the installer are not signed, so Windows may say "Windows protected your PC". Check the SHA-256 value first. If it matches, choose **More info**, then **Run anyway**.

## 3. Run a test in the window

Close games, video players and other programs that use the graphics card. The screen may stutter while the test runs.

1. Start **Pantest** from the Start menu, or double-click `pantest-gui.exe` in the unzipped folder.
2. The window lists your graphics cards. Pick one, or all of them.

    <figure markdown="span">
      ![Pantest window listing All GPUs, Intel UHD Graphics 770 and two RTX 3060 cards, with Quick selected and a Start test button](../assets/pantest/app-1-choose.png){ width="460" loading="lazy" }
      <figcaption>Pick a card and a duration, then press <strong>Start test</strong>.</figcaption>
    </figure>

3. Choose how long to test.

    | Choice | Length |
    | :--- | :--- |
    | Quick | About 2 minutes |
    | Standard | About 10 minutes |
    | Long | About 1 hour |
    | Until stopped | Runs until you press **Stop test** |

4. Press **Start test**. The window shows the current step, passes, errors, time, speed and, where the driver provides them, temperature and power.
5. Read the result: PASS, FAIL, ERROR or ABORTED. See [reading results](results.md).

Under **Advanced** you can change how much of the memory is tested (85% by default) and run **Check the tool itself (self-test)**, which flips bits on purpose and requires them to be found.

<figure markdown="span">
  ![Pantest window with Advanced open: Memory to test set to 85 percent and a self-test link](../assets/pantest/app-2-advanced.png){ width="460" loading="lazy" }
  <figcaption><strong>Advanced</strong>: the share of memory to test, and the self-test.</figcaption>
</figure>

<figure markdown="span">
  ![Pantest running on an RTX 3060: 1:04 left, 308 GB/s, 62 degrees C, 127 W, 0 errors](../assets/pantest/app-3-running.png){ width="460" loading="lazy" }
  <figcaption>While a Quick test runs on one RTX 3060.</figcaption>
</figure>

<figure markdown="span">
  ![Pantest PASS result: 0 errors, 69 passes, 10.0 GiB tested (99 percent), 2:01](../assets/pantest/app-4-pass.png){ width="460" loading="lazy" }
  <figcaption>The result of that run. The folder path on the last line was edited to remove a user name.</figcaption>
</figure>

<figure markdown="span">
  ![The same PASS result with Details open, explaining that a pass is not proof of a healthy card](../assets/pantest/app-5-details.png){ width="460" loading="lazy" }
  <figcaption><strong>Details</strong> says what the result does and does not show.</figcaption>
</figure>

<figure markdown="span">
  ![Pantest PASS result for all three GPUs, noting that one GPU tested only 15 percent of its intended memory](../assets/pantest/app-6-all-gpus.png){ width="460" loading="lazy" }
  <figcaption>A separate <strong>All GPUs</strong> run. The 15% note is about the integrated graphics, of which at most 2 GiB is tested by default.</figcaption>
</figure>

<figure markdown="span">
  ![The All GPUs result with Details open, giving the reason the integrated graphics tested 15 percent](../assets/pantest/app-7-all-details.png){ width="460" loading="lazy" }
  <figcaption><strong>Details</strong> after that run lists each card, and says why a card was not tested in full.</figcaption>
</figure>

## How long should I run it?

We have no measured answer, because no faulty card has been tested. Quick is a first look. For a card you suspect, run **Long** or **Until stopped** for several hours.

## On the command line

Open a terminal in the program folder. With the installer that is `%LOCALAPPDATA%\Programs\Pantest`.

```powershell
# list the GPUs and their numbers
.\pantest.exe list

# check that the detector works on this PC
.\pantest.exe selftest --device 0

# 10 minute test of GPU 0 with both reports
.\pantest.exe run --device 0 --seconds 600 --json report.json --html report.html

# all GPUs at once, with more test steps
.\pantest.exe run --device all --profile standard --seconds 600

# run until you press Ctrl-C
.\pantest.exe run --device 0 --seconds 0

# find out why a GPU is not listed
.\pantest.exe doctor
```

| Option | Meaning |
| :--- | :--- |
| `--device N` or `all` | Which GPU, by its number in `list` (0 by default) |
| `--seconds S` | Minimum run time, 60 by default. The current step always finishes. `0` means until you press Ctrl-C |
| `--profile quick`, `standard` or `soak` | Which test steps run. `quick` is the default. `standard` adds further patterns, data moves, other address orders and an idle "hold" step. `soak` repeats load and idle cycles, for 4 hours unless you give `--seconds` |
| `--mem-percent P`, `--mem-mb M` | How much memory to test |
| `--max-temp C` | Stop if the card reaches this temperature (only where temperature can be read) |
| `--json FILE`, `--html FILE` | Write reports |
| `--hostname none` | Leave the computer name out of the report |

`.\pantest.exe --help` lists all options. The exit codes are on the [reading results](results.md#exit-codes) page.

## Where reports are saved

- **From the window:** in `Documents\Pantest`, with names that start with `pantest-` followed by the card, date and time. If the Documents folder cannot be used, they go to the temporary folder and the window tells you. After a test you can open the report or its folder, or copy a summary.
- **From the command line:** only where you ask for them with `--json` and `--html`.

## Pantest on Linux { #linux }

On Linux Pantest is a command-line program.

### What you need on Linux { #linux-needs }

- A 64-bit x86 system with glibc 2.31 or newer, such as Ubuntu 20.04 or newer, or Debian 11 or newer.
- The Vulkan loader and a Vulkan driver for the card: NVIDIA's driver, or Mesa (`mesa-vulkan-drivers` on Debian and Ubuntu).
- Permission to open the card: on most systems your user must be in the `render` and `video` groups, or use `sudo`.

### Check the download on Linux { #linux-check }

Get the package or the archive, and `SHA256SUMS-linux`, from the [releases page](releases.md#download-linux). In the folder that holds them:

```bash
sha256sum -c --ignore-missing SHA256SUMS-linux
```

Each file you downloaded must be reported as `OK`. If not, delete it.

### Install or unpack { #linux-install }

=== "Debian package"

    ```bash
    sudo apt install ./pantest_0.1.7_amd64.deb
    pantest --version
    ```

    `man pantest` describes every option. Remove the package with `sudo apt remove pantest`.

=== "tar.gz"

    ```bash
    tar -xzf pantest-0.1.7-linux-x86_64.tar.gz
    cd pantest-0.1.7-linux-x86_64
    ./pantest --version
    ```

    Type `./pantest` where the commands below say `pantest`.

By installing or using Pantest you accept the [licence](privacy.md#licence).

### Run a test on Linux { #linux-run }

```bash
# list the GPUs and their numbers
pantest list

# check that the detector works on this computer
pantest selftest --device 0

# 10 minute test of GPU 0 with both reports
pantest run --device 0 --seconds 600 --json report.json --html report.html

# all GPUs at once, with more test steps
pantest run --device all --profile standard --seconds 600

# run until you press Ctrl-C
pantest run --device 0 --seconds 0

# find out why a GPU is not listed
pantest doctor
```

If your user may not open the card, `list` shows no GPU and says why. Add your user to the groups, then log out and in again:

```bash
sudo usermod -aG render,video $USER
```

The [options](#on-the-command-line) above are the same on Linux, and `pantest --help` lists all of them. Ctrl-C finishes the current step and then reports. Reports are written only where you ask for them with `--json` and `--html`.
