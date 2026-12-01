# VoltageGPU, 8x H100 SXM bare metal (28 October 2026)

Source: VoltageGPU, https://github.com/VoltageGPU/hwcheck/tree/main/examples/pantheon-8xh100-2026-10-28
(commit 9a470ba1). Contributed by VoltageGPU; "VoltageGPU, 8x H100 SXM bare metal" is the attribution they
agreed to.

Three Pantheon 1.2.4 workloads, run back to back on all eight GPUs of one bare-metal node, 150 s each,
`--mem 99`, stock settings:

```
pantheon --test omni_virus --gpu all --duration 150
pantheon --test transformer_train_step --gpu all --duration 150
pantheon --test memory_hammer --gpu all --duration 150
```

Node: Supermicro SYS-821GE-TNHR, 2x Xeon Platinum 8558, Ubuntu 24.04, NVIDIA driver 595.112.07, CUDA 13.4.
The reports are the 24 per-GPU files (3 workloads x 8 GPUs). VoltageGPU also published three run-level
summaries that repeat the same 24 results plus the verdicts (HEALTHY on every GPU); they are not copied here.

## What differs from the files as published

VoltageGPU replaced every GPU UUID with `GPU-redacted` and every serial with `redacted`. With one shared id
the leaderboard would treat the eight GPUs as one card and keep one row per workload, so each `uuid` is
replaced by a per-slot label, `GPU-voltagegpu-20261028-slot0` to `slot7` (slot = the GPU index in the report).
These are placeholders, not NVIDIA UUIDs, and they only say "the same slot on that night". Serials stay
`redacted`. Nothing else was changed: `SOURCE_SHA256.txt` lists the hash of each file as downloaded.
