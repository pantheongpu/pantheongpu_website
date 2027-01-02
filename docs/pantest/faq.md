---
title: Pantest questions and answers
description: Common questions about Pantest, including what a PASS means, whether the test is safe for a card and which cards it works on.
---

# Questions and answers

## What does PASS mean?

No mismatch was found in the part of the graphics memory that was tested, during the time the test ran. Nothing more. See [reading results](results.md).

## Is it safe for my card?

It is a heavy memory workload, like a demanding game. It does not change clock speeds, voltages or firmware. Make sure the card is cooled properly and watch the temperature. There is no warranty.

## Does it connect to the internet?

No. It runs offline and sends nothing: no account, no upload, no update check.

## Which cards does it work on?

It has been tried on NVIDIA and Intel graphics under Windows, and on NVIDIA and AMD graphics under Linux. The models are listed under [what it has been run on](index.md#what-it-has-been-run-on). AMD on Windows, Intel graphics on Linux, Intel Arc and HBM cards have not been tried.

## Is there a Linux version?

Yes, for x86-64 Linux with glibc 2.31 or newer. It is a command-line program that uses Vulkan. See [the download](releases.md#download-linux) and [how to run it](how-to-run.md#linux).

## Why does Windows warn me about it?

The programs and installer are not signed yet, so SmartScreen does not recognise them. See [troubleshooting](troubleshooting.md).

## Where do I report a problem?

Write to [support@pantheongpu.com](mailto:support@pantheongpu.com). Include the version, your card, your driver version and, if you are happy to share it, the report. A report can identify your hardware.
