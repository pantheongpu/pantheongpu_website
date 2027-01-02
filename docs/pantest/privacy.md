---
title: Pantest privacy and licence
description: Pantest runs offline and sends nothing. What a Pantest report contains, including GPU serial number and UUID, and the licence agreement.
---

# Privacy and licence

## Privacy

Pantest runs offline. It sends nothing anywhere. Reports are written to your computer, and you decide whether to share them.

### What a report contains

- The Pantest version and the time of the run.
- The Windows or Linux version and the processor model.
- The computer name as a hash. A hash of a short name can be guessed. `--hostname none` leaves it out on the command line.
- For each card: its name, identifiers, driver and memory size, and, where the driver reports them, its **serial number, UUID and firmware version**.
- The settings used, the results, error addresses and sensor readings.

Because a report can identify your hardware, check it before you share it. The summary that the window copies to the clipboard includes the report file paths, which can contain your Windows user name.

## Licence { #licence }

Pantest is free to use and is not open source. This is the agreement that comes with every download as `LICENSE.txt`; the Windows installer also shows it. Third-party components are listed in `THIRD-PARTY-NOTICES.txt` in the download.

Pantest is a separate program from the open source [Pantheon toolkit](../getting-started.md). The Apache-2.0 notice in the footer of this site refers to Pantheon, not to Pantest.

Licensor: K Digital Systems LLC, a limited liability company registered in Texas. PantheonGPU is its project and the name under which the Software is published. In this agreement "PantheonGPU" means K Digital Systems LLC.

Effective date: the date you download or install the Software.

By installing or using Pantest (the "Software") you agree to these terms. If you do not agree, do not install or use it. If you use it for an organisation, you confirm that you may accept these terms for that organisation.

### 1. Licence

PantheonGPU gives you a free, non-exclusive, non-transferable, revocable licence to install and use the Software, for personal or internal business purposes, including testing hardware that you own or are allowed to test. All other rights are reserved. The Software is licensed, not sold.

### 2. Restrictions

You may not copy the Software except as needed to use it; may not redistribute, publish, sell, rent, lend or sublicense it; and may not reverse engineer, decompile, disassemble or modify it. These restrictions apply only to the extent the law allows, and do not limit any right you have that cannot be excluded.

### 3. Changes and termination

The Software may be incomplete, may contain errors, may change, and may be withdrawn at any time. PantheonGPU has no duty to provide support, updates or a later version. This licence ends automatically if you break it, and PantheonGPU may end it at any time. When it ends, stop using the Software and delete your copies. Sections 4 to 9 continue to apply.

### 4. Results

The Software reports what it observed during a test. A PASS result is not proof that a graphics card or its memory is healthy, and a FAIL result does not identify the cause. The Software has not been validated on known-faulty hardware. Do not rely on it as the only basis for any purchase, sale, warranty, repair, safety or operational decision.

### 5. No warranty

THE SOFTWARE IS PROVIDED "AS IS" AND "AS AVAILABLE", WITHOUT WARRANTY OF ANY KIND, EXPRESS, IMPLIED OR STATUTORY, INCLUDING WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, ACCURACY AND NON-INFRINGEMENT. You run it at your own risk. It places a heavy load on graphics hardware; you are responsible for cooling, power, and backing up your data.

### 6. Limitation of liability

TO THE EXTENT THE LAW ALLOWS, PANTHEONGPU IS NOT LIABLE FOR ANY DAMAGES ARISING FROM THE SOFTWARE. WHERE THAT EXCLUSION DOES NOT APPLY, PANTHEONGPU'S TOTAL LIABILITY IS LIMITED TO THE GREATER OF THE AMOUNT YOU PAID FOR THE SOFTWARE OR US$5. Nothing in this agreement excludes or limits liability that cannot be excluded or limited by law, or rights you have as a consumer that cannot be waived.

### 7. Your data

The Software does not send data over the network. It writes reports to your computer; you decide whether to share them.

### 8. Third-party components

Parts of the Software are covered by other licences, listed in THIRD-PARTY-NOTICES.txt. Those licences apply to those parts and are not limited by this agreement.

### 9. General

This agreement is governed by the laws of the State of Texas, United States, without regard to its conflict-of-law rules. Disputes go to the state and federal courts located in Texas, and you and PantheonGPU accept their jurisdiction. This does not override mandatory consumer protections, or any right to bring a claim in your local courts, that the law of the place where you live gives you. If a part of this agreement is unenforceable, the rest stays in force. This is the whole agreement about the Software.

Contact: [support@pantheongpu.com](mailto:support@pantheongpu.com)
