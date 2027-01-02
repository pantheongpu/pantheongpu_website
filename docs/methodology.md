# Benchmark Methodology

Pantheon results are workload-specific measurements. Use them to compare the same test under comparable conditions, not as one universal GPU score.

## What a result records

Each benchmark record identifies the Pantheon version, workload, GPU, platform, runtime, and measurement units. When the collector can provide them, records also include driver and toolkit versions, memory allocation, peak temperature and power, average clock, and PCIe state.

The available metrics depend on the workload. Bandwidth tests report transferred data per second, latency tests report operation or access rates, and compute tests report their own unit. A blank metric means that workload does not expose a meaningful value in that column.

The explorer carries **Mem Type** and **Mem Vendor** columns. Pantheon 1.2.1
and later report them for each GPU: the memory type (GDDR6, GDDR7, HBM3 and so
on) and the vendor (Samsung, SK hynix, Micron) are read from the driver's own
memory information table on NVIDIA and from `rocm-smi` on AMD. Results from
earlier releases, and cards whose driver does not expose the table, carry no
reported value. A value can be present for the vendor and absent for the type.

For those results **Mem Type** is filled in from the card's published
specification, because a product has one memory type; a row filled this way
carries `memory_type_source: "specification"` in `web_data.json`, and a type the
driver reported is never replaced. The driver names a generation (HBM2 for an
HBM2e stack), so a measured row can read HBM2 where the specification says
HBM2e. **Mem Vendor** is never filled in like this: the vendor belongs to the
individual board, not to the product, so it stays N/A when the driver did not
report it.

Read those values as the vendor the board's VBIOS was configured for -- one
value per card, not a survey of the chips. A repaired card fitted with another
vendor's memory would still report the original, so the declared vendor is
what the column means; the memory diagnostics are what measure the chips
themselves.

## Why a column reads N/A or "no GPU ID"

N/A means the run did not read the value. It does not mean zero, and a few
columns are blank for every card of some kinds on purpose:

| Column | When it reads N/A |
| --- | --- |
| Mem Vendor | The driver did not report it: releases before 1.2.1, NVIDIA drivers older than 580 in Pantheon through 1.2.4 (they refuse the request unless it names that driver's own size), and a card behind WSL, which has no driver device to ask. |
| Mem Temp | Only some boards have a readable memory temperature sensor. The HBM boards in the data (V100, A100, H100, GH200) report one; most GDDR boards do not. |
| Fan % | Passive data-centre boards have no fan. Pantheon through 1.2.4 also did not record the fan on AMD cards. |
| Core (mV), SoC (mV) | Pantheon reads NVIDIA through NVML, which has no voltage query. Pantheon through 1.2.4 did not record voltage on AMD cards. |
| PCIe Gen, PCIe Width, Limit Reason | Pantheon through 1.2.4 did not record them on AMD cards. |
| Throughput Variance | Filled only when a workload prints several throughput samples in one run; most print one. |
| Workload command | Some reports from Pantheon 1.0.10 and earlier did not record it. Every later release does. |
| GPU ID | Reads "no GPU ID" for reports before 1.0.8 and for cards whose driver has no unique id: an AMD driver reports `0x0` for the RX 6700 XT. |
| Avg and Max Mem Clock, Edge and Hotspot Temp, Thermal Margin, the throttle and violation seconds, the Start columns, Other GPU Procs, Host Load, the host CPU columns | Written by Pantheon releases after 1.2.4, so every earlier result reads N/A. The explorer lists these columns in its column chooser only once a published result has them. Hotspot Temp is AMD's; the throttle seconds, the violation seconds and Other GPU Procs are NVIDIA's (they need NVML) and read N/A on AMD. |
| Peak Memory BW, % of Peak Memory BW | Derived from the card's bus width and maximum memory clock, which only those releases record, and only where the vendor's clock convention is known: every NVIDIA card, and AMD cards with GDDR6. The share is shown for the two device-memory workloads, `memory_read` and `memory_write`. |
| Run Quality | Left out, not "Clean", when a run cannot be fully checked: Clean needs the error counters, the other-process count, the per-cause throttle seconds and the start utilisation, which Pantheon 1.2.5 records and earlier releases do not. A run that raises a flag shows the flag whatever else is missing. |
| Error Status, Error Findings | N/A for a run whose report carries no error status. "Unavailable" means the driver would not give the counters, which is not the same as none moving. |
| Efficiency | N/A when the run read no power. It is throughput per watt in the unit of the row's own throughput: MB/J for GB/s, GFLOPS/W for TFLOPS, and "<unit> per W" otherwise. |
| SM Throughput, Memory Throughput, DRAM Throughput, L2 Hit Rate, Occupancy, Bound By | Only a profiled (`--profile`) run on an NVIDIA card has them. A share above 100 % is not a measurement (the profiler summed it over units instead of averaging), so it is left out. |
| Provider, Instance Type | Only runs made on a rented cloud instance (AWS or Lambda) that we could tie to the instance it ran on. A report does not say where it ran, so this comes from our own rig records (`website_utils/report_sources.json`); a machine we own, a marketplace rental and a run whose origin was not recorded read N/A. The instance type is the provider's own name, which says how many GPUs the instance holds: a `gpu_4x_h100_sxm5` result is one of its four cards. |
| Host CPU, Host CPU Cores, Host RAM, Kernel, Virtualization | Taken from the report's own host section; the CPU model is recorded only by newer releases and Virtualization only by those after 1.2.5. None of them names the machine. |
| Rated Clock, Rated Mem Clock, Memory Bus Width, PCIe Max Gen and Width, CUDA Cores, Compute Units, VBIOS, Slowdown Temp | The card's own limits as its driver reports them. CUDA Cores is NVIDIA's and Compute Units is AMD's, so one of the two is always N/A; a driver or a VM that does not answer one leaves it N/A (CUDA Cores reads N/A under WSL). |

## The Workload command column

**Workload command** shows the command Pantheon ran for that workload, for example `omni_virus 0 150 99 --verify`:
the workload's program, the GPU index it was given, the run length in seconds, the memory share and any flags. On a
run over several GPUs each copy of the workload is given one GPU, so the index often reads 0 whatever slot the card
sits in. It is the
workload's own command line, not the `pantheon` command the user typed (`pantheon --test omni_virus --gpu all
--duration 150`), which reports do not record. The directory the program ran from is removed, because it belongs to
the machine that ran it and says nothing about the result. The column is hidden by default; add it from the column
chooser. It is part of the CSV and XLSX export when it is on.

## Column order

The table and the column chooser list columns by what they describe: workload, result, run, GPU memory, clocks,
power, temperature, throttling, GPU load, PCIe, errors, the profiler's counters, host, and the card itself. All of the GPU's memory columns (size, type,
vendor, bus width, clocks, bandwidth, temperature, and the state a run started in) are in one group, and the host's
CPU columns are in another. The group titles show in the chooser. Exports follow the same order.

## The newer columns

Pantheon releases after 1.2.4 record how a card was limited and what it started from. These columns are hidden by
default; add them from the column chooser once a published result has them.

- **Avg Mem Clock, Max Mem Clock.** Most workloads are memory-bound, so this is what explains a bandwidth score that
  is low while the graphics clock looks fine. Read it next to **Rated Mem Clock**.
- **Edge Temp, Hotspot Temp, Thermal Margin.** Peak Temp is the hotspot on AMD and the edge sensor on NVIDIA, so it
  does not compare across vendors; these two do. Thermal Margin is the card's own slowdown temperature minus Peak
  Temp, and is negative when the card went past it.
- **Power Cap Active, Thermal Limit Active, Power Brake Active, Power Violation, Thermal Violation.** The first three
  are the seconds a limit was *active*, from per-second samples. The violation columns are the driver's own cumulative
  counters read before and after the run: the seconds the card was actually held below the clock it wanted. A card
  can sit at its power limit for the whole run and lose almost nothing to it: an RTX 3080 Ti memory-bandwidth run of
  60 s read 61 s of power cap active and 0.56 s of power violation. Use the first to see that a limit is in play and
  the second to see what it cost. The counters are the driver's bookkeeping and differ between drivers; the Windows
  driver under WSL also advances them while the card is idle.
- **Start Temp, Start Power, Start GPU Util, Start Mem Used, Start Clock, Start Mem Clock, Other GPU Procs, Host Load.**
  The state just before the workload launched. A card still hot or clocked up from the previous run reads that way,
  which tells a cold start from a back-to-back one; Other GPU Procs counts processes already holding the card.
- **Host CPU Util, Busiest Host Core, Host CPU Clock.** A GPU that is less busy while one host core sits near 100% is
  waiting for the host to hand it work.
- **Peak Memory BW, % of Peak Memory BW.** Bus width / 8 x maximum memory clock x transfers per clock (2 for NVIDIA,
  whose tools report the DDR clock; 16 for AMD GDDR6). The share is shown for `memory_read` and `memory_write` only,
  the workloads whose score is sequential device-memory bandwidth, and not for a run that started with another process
  on the card (its score is the share it got). A share above 100% would mean the data stayed in a cache.

## Run quality, error status and the other worked-out columns

Some columns are not read from the report; we work them out from fields the report does carry. The thresholds are
fixed and written here so that a label can be checked by hand.

- **Run Quality.** One label for how fit the run is to compare, from the fields below. It lists every flag that
  applies, most serious first, or says **Clean** when none does. A run is Clean only when each input was read; a run
  with an input missing and no flag raised has no label at all.
    - *Errors* and *Warnings*: an error counter moved during the run (see Error Status).
    - *Thermal throttled*: a thermal limit or the power brake was active for at least 5 % of the run. A power cap is
      not counted: a card running at its power limit under a heavy load is working as designed. Releases before 1.2.5
      do not split the causes, so they are flagged only when the most common reason was thermal or the power brake and
      throttling covered at least 5 % of the run.
    - *Shared GPU*: another process was already using the card.
    - *Busy start*: the card was at least 10 % utilised when the run began.
- **Error Status.** The GPU errors page's reading of the counters, not the tool's own RAS Status. Pantheon calls any
  change in a PCIe counter a warning, and idle PCIe links drop into recovery and come back routinely, so about a
  third of all runs carry that warning. The page sets link recovery aside and so does the column: **Clean** means no
  counter moved apart from link recovery, **Warning** that a counter moved, **Error** that an uncorrectable or fatal one
  did, **Unavailable** that the counters could not be read. **Error Findings** counts the findings behind it. A counter
  measures the link or the memory during one run and can come from the slot, the riser or the host as easily as the
  card, so the status is never a verdict on the card; see [GPU errors](gpu-errors.md).
- **% of TDP, % of Rated Clock.** Average power over the card's power limit, and average graphics clock over its rated
  maximum. **Clock Limit Share** is the seconds any clock limit was active over the run's length, power cap included, and
  is shown only where the run also says which cause held the clock back.
- **Memory Share.** The share of the card's memory the run was told to use (`--mem`), not what it ended up using. A 50 %
  and a 99 % run of the same workload are not the same test, and the leaderboard does not tell them apart, so read this
  column before comparing two rows.
- **Runs on Card, Run Spread.** How many runs the card has of that workload under that release, run length and memory
  share, and the gap between the best and the worst as a share of the median. Runs at a changed setting are not counted.
  A spread is shown from two runs.
- **Memory Throughput, SM Throughput, Bound By.** Memory Throughput is the largest of the DRAM, L2 and L1 throughput
  shares, as Nsight Compute reports it, and SM Throughput is its compute share. Bound By follows Nsight Compute's own
  rule: **Latency** when both are under 60 %, otherwise **Compute** if the SM share is at least the memory share, else
  **Memory**. The counters are the profiled kernel's, so they describe that kernel and not the whole workload.
- **Efficiency.** Throughput per watt, using the run's average power, in the unit of the row's own throughput.
- **Settings.** ECC, Persistence Mode, Compute Mode and MIG Mode are how the card was set up for the run. ECC alone
  changes the memory a card offers and the bandwidth it reaches. Default TDP is the limit the card ships with; TDP is the
  limit in force.

<!-- TOOLKIT_COVERAGE:START -->
## Toolkit and driver coverage

Every published benchmark records the toolkit and driver it ran under.
This table is generated from the live dataset and lists the versions
that have real hardware results behind them.

| Platform | Toolkit | Driver versions | GPU models tested |
| --- | --- | --- | --- |
| CUDA | 12.0 | 595.84, 595.97, 595.99.02, 596.36 | 2 |
| CUDA | 12.1 | 550.163.01 | 1 |
| CUDA | 12.3 | 550.163.01 | 1 |
| CUDA | 12.4 | 550.127.08, 565.57.01, 570.195.03, 570.211.01, 580.105.08, 580.126.09 | 6 |
| CUDA | 12.6 | 560.94, 595.99.02 | 1 |
| CUDA | 12.8 | 570.124.06, 570.148.08, 570.158.01, 570.195.03, 575.57.08, 580.65.06, 580.95.05, 580.105.08, 580.126.09, 580.126.20, 580.159.03, 580.159.04, 580.173.02, 580.196.11, 595.71.05, 595.84, 595.112.13, 610.57.04 | 27 |
| CUDA | 12.9 | 580.196.07, 580.196.11, 595.91.07 | 5 |
| CUDA | 13.0 | 595.71, 595.91.07, 595.97, 595.112.07, 595.112.13 | 8 |
| CUDA | 13.2 | 595.91.07, 595.112.07, 595.112.13, 596.36, 610.88 | 9 |
| CUDA | 13.3 | 595.91.07 | 1 |
| CUDA | 13.4 | 595.112.07 | 1 |
| CUDA | 13.5 | 620.70.10 | 6 |
| ROCm | 7.2.0 | 7.0.0-42-generic, 7.0.0-44-generic | 2 |
<!-- TOOLKIT_COVERAGE:END -->

## Reproducing a result

For a useful comparison, keep the workload, Pantheon version, duration, memory setting, driver, toolkit, and GPU power settings the same. Leave the GPU otherwise idle and record ambient cooling conditions when thermal behavior matters.

Run a targeted workload with a fixed duration:

```bash
pantheon --test memory_write --duration 120 --mem 50 --verify
```

Use `--profile` when you also need the per-workload counter and trace reports. Normal runs still capture before-and-after reliability snapshots, including available RAS and PCIe error information.

A profiled run collects roughly 160 hardware counters per workload. Each value is the median across the launches of the kernel that owned the profiled runtime, not an average over the whole run, and every counter block records which kernel it describes along with that kernel's launch count and share of runtime. Read a counter as a property of that kernel.

Counters are kept in the published reports rather than in the explorer table: there are too many to show as columns, and carrying them in the table's data file would multiply its size several times over for a figure almost nobody filters on.

Profiling is expensive and does not change what a score means. Measured at `--duration 300`, a profiled workload takes about 3.6 times as long as an unprofiled one, and profiled scores agree with unprofiled scores to within a fraction of a percent on every workload tested except `tensor_virus`, which runs about 1% slower under the profiler.

## Verification and reliability

`--verify` checks workload-specific output where verification is implemented. A successful verification result means the test completed its defined correctness check. It does not certify the GPU for every possible workload or operating condition.

Pantheon compares the available reliability data before and after every workload. Driver support varies by vendor, GPU, operating system, and permissions. Treat unsupported counters as unavailable, not as evidence that an error count is zero.

## Scores that changed between releases

Some releases change what a workload measures. A result from the new release is then a different measurement from an older one, even on the same card, and the two should not be compared or joined into one trend. [Per-card history](gpu-history.md) draws them as separate series.

| Release | Workloads | What changed |
| --- | --- | --- |
| 1.2.3 | `voltage`, `incinerator`, `fp64_virus`, `pulse_virus`, `tensor_virus`, `sfu_stress`, `memory_thermal_asym`, `memory_retention_bake`, `mma_virus`, `omni_virus` | Reworked. The arithmetic in these tests could saturate, which left their verification vacuous and their power draw low; it is now bounded. `mma_virus` and `omni_virus` also run the vendor BF16 GEMM by default (`--gemm 0` selects the old path). Scores and power draw changed on purpose: on an A10G the change runs from -51% (`mma_virus`) to +227% (`voltage`). |
| 1.2.3 | `galpat` | Compares all four 32-bit lanes of every cell it reads, where it compared one. The same card scores about 6% lower. |

A build of the source tree between the 1.2.2 and 1.2.3 releases reports 1.2.2 although it scores the new way, so a 1.2.2 result from a source checkout can sit on the wrong side of the line.

## Runs at a changed setting

Some runs are made on purpose with the card set away from how it ships: a lowered power limit, a locked graphics clock, a chosen memory clock level, or ECC turned off. Those results describe the setting, not the card, so they are **kept off the leaderboard** and shown only in the per-card history, where each one is drawn as its own series and named after the setting. The leaderboard keeps the best score per card, workload and release; without this rule a setting that changes nothing for a workload (a clock lock on a memory-bound one) would win a row by run-to-run noise.

A lowered power limit marks itself: the report records the enforced and the default limit, and a run whose enforced limit is below the default is treated as changed. A locked clock or a memory clock level cannot be read back from the card, so the operator declares it: Pantheon writes `PANTHEON_RUN_SETTING` into every report of the run as `run_setting`, and that text (cut down to words and plain punctuation) is the name of the series in the history. Reports of older runs, made before Pantheon could record it, are named in `website_utils/tuned_reports.json`. A declared setting is what the operator said, not something Pantheon measured; the clocks the run saw are in the same report. If a card has only changed-setting runs of a workload, that workload has no leaderboard row for it.

Cards such as the T4, L4 and A10G ship with ECC on, and some runs switch it off to measure the difference. A report records `ecc_mode`, but a card can also ship with ECC off, so that value alone does not show a changed setting. These runs are named in `website_utils/tuned_reports.json` under "ECC turned off".

A second kind of run is kept out of the leaderboard the same way: profile-mode runs of Pantheon v1.2.5 on the cloud cards (T4, T4G, L4, A10G, L40S and RTX PRO 6000) held the graphics clock at one fixed value, far below the card's maximum, for most workloads of the pass (for example 1065 MHz on a card that reaches 2520 MHz). Compute-bound workloads score lower at that clock than the same card did in earlier runs. The cause has not been established. A report is named in `website_utils/tuned_reports.json` under a setting that states the clock it held when its own average and maximum graphics clock are equal and below 95 % of the card's maximum; the rule reads only the clock, so a memory-bound workload held at that clock is also left off the leaderboard although its score may be unaffected. A normal-mode run of these cards would replace these runs.

## Comparing results fairly

- Compare like with like: the same workload and equivalent command line settings.
- Prefer runs with the same Pantheon release and a similar duration.
- Do not compare a result with one from before the release that changed its workload (see above).
- Check the driver, toolkit, clock, temperature, power, and throttle fields before drawing conclusions.
- Do not compare a run at a changed setting (see above) with a stock run as if they were the same card.
- Do not rank unrelated workloads by their displayed number or unit.
- Keep raw JSON reports when submitting or discussing a result so others can inspect the context.

## Submitting a benchmark

Use the [benchmark submission form](https://github.com/pantheongpu/pantheongpu_website/issues/new?template=benchmark-submission.yml) to contribute a run. Include the command, raw result report, GPU and software information, and any verification or RAS warning. Remove serial numbers and other sensitive identifiers before sharing artifacts publicly.
