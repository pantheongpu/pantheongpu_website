---
title: Pantest troubleshooting
description: SmartScreen warnings, no graphics card found on Windows or Linux, device lost, ERROR results and missing temperature readings in Pantest.
---

# Troubleshooting

Start with **Run doctor** at the top of the window, or `.\pantest.exe doctor` in a terminal. It only reads information and changes nothing. Its output can include your Windows user name, so check it before sharing.

## Windows says "Windows protected your PC"

The programs are unsigned. First check that the download's [SHA-256 value](how-to-run.md#1-check-the-download) matches the published one. If it matches, choose **More info**, then **Run anyway**. If it does not match, delete the file.

## "pantest.exe was not found"

`pantest-gui.exe` and `pantest.exe` must be in the same folder. Unzip the whole zip, or use the installer.

## No graphics card is found

| What you see | What to do |
| :--- | :--- |
| Device Manager shows "Microsoft Basic Display Adapter" | Install the driver from NVIDIA, AMD or Intel and restart |
| You are connected by Remote Desktop | Run the test at the computer itself, or with a remote tool that uses the real display |
| `vulkan-1.dll` is missing, or a driver is installed but no device is listed | Reinstall the latest full driver from the card's vendor |
| An NVIDIA data-center card in TCC mode | Pantest needs the card in WDDM mode. Install a driver that provides it (GRID or RTX driver) |

## "Device lost", or the screen goes black for a moment

The graphics driver reset the card. This is not by itself proof that the card is faulty. Close games, video players and other programs that use the card, test one GPU at a time, check cooling and power, and update the driver. A shorter test or less memory (**Advanced**, or `--mem-mb`) can help. If it keeps happening on the same card with nothing else running, treat it as a warning sign and try the card in another computer.

## "Not enough free GPU memory to test"

Another program, or another test of the same card, is using the memory. Close it and run the test again, or lower the memory percentage under **Advanced**.

## ERROR result

The test could not run or finish. The result screen shows the exit code and the full log. Restart the computer, update the graphics driver and run again.

## The test does not stop

**Stop test** finishes the current step first. If it has not stopped after 20 seconds, the window offers **Force stop**, which ends the test at once without writing a report.

## No temperature or power shown

Pantest reads these from the NVIDIA driver. They are not available for AMD or Intel graphics on Windows, so `--max-temp` cannot act there. Watch temperatures with your vendor's tool.

## On Linux { #linux }

Start with `pantest doctor`. It only reads information and changes nothing. It suggests a fix for each problem it finds; `sudo pantest doctor` also reads the kernel log. Its output can include your user name, so check it before sharing.

| What you see | What to do |
| :--- | :--- |
| The card is in the computer but `list` shows nothing | Your user may not open it: `sudo usermod -aG render,video $USER`, then log out and in |
| The Vulkan loader is not found | Install `libvulkan1` (Debian, Ubuntu) or `vulkan-loader` (Fedora, RHEL and relatives) |
| The loader is there but there is no driver | Install `mesa-vulkan-drivers` for AMD and Intel, or the NVIDIA driver (including its Vulkan part) for NVIDIA |
| Only `llvmpipe` appears with `--include-cpu` | Only the software renderer is present. It says nothing about graphics memory |
| You are in a container | Give the container the graphics device, for example `--device /dev/dri` for Mesa drivers |

If the card is lost during a run, close other programs that use it, check cooling and power, update the driver and look at `sudo dmesg` for driver messages. The open-source NVIDIA driver and Intel graphics provide no temperature or power readings.
