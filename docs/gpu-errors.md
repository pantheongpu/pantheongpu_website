# GPU errors

<div class="page-intro">
  <p class="page-intro__eyebrow">Error counters, card by card</p>
  <p>Before and after every workload, Pantheon reads the card's error counters: ECC, retired memory pages, PCIe link errors, and the kernel's PCIe and Xid messages. This page collects what those counters said across every published report, one row per card, with the raw events underneath. It is the data behind our reliability research, published so anyone can check it, reuse it, or send us a card that should be on it.</p>
</div>

!!! note "Reading these numbers"
    **A count is a change during one run.** Each counter is read before and after a workload, and only the difference is
    recorded. A card that arrives with retired pages and then runs clean shows no change here.

    **We do not call a card defective from a counter.** PCIe errors measure the link, and a link includes the slot,
    riser, cable and host as well as the card. The same card in another machine may show none. A row here is a place to
    look, not a verdict. The separate incident list below holds the faults that something other than a counter
    established.

    **Missing is not clean.** A run counts as "with counters" only when the driver exposed them. Rented machines and
    containers often do not, and those runs are left out of every "clean" figure and counted on their own.

    **Link recovery is routine.** The link dropping into recovery and coming back is counted, but kept apart from the
    findings, because an idle link does it all the time.

    **Kernel messages are reduced to their kind.** Reading them usually needs root, so a run where Pantheon could not
    read the kernel log shows no Xid even if one happened. The log text itself is not published, because it carries bus
    addresses; only the Xid number or the PCIe error severity is kept.

    Cards are identified by the GPU UUID the driver reports, published as-is, the same as on the
    [per-card history](gpu-history.md) page. Cards whose report carried no usable UUID are grouped by model, memory size
    and driver instead, and two identical ones cannot be told apart.

<div id="faultSummary" class="fault-tiles" role="group" aria-label="Summary of the error counters"></div>

<p id="faultStatus" class="benchmark-status" role="status" aria-live="polite">Loading the error ledger…</p>

## Cards with something recorded

Only cards with a finding, or with link recoveries, are listed. Every other card is in the totals above and in the
per-model table further down.

<div class="benchmark-controls">
  <label for="faultModel">Model</label>
  <select id="faultModel" aria-label="Filter by GPU model"></select>

  <label for="faultShow">Show</label>
  <select id="faultShow" aria-label="Choose which cards to list">
    <option value="findings">Cards with findings</option>
    <option value="recovery">Link recoveries only</option>
    <option value="all">Both</option>
  </select>

  <label for="faultSearch">Card ID</label>
  <input type="search" id="faultSearch" placeholder="GPU-…" aria-label="Search by card ID" autocomplete="off">
</div>

<div class="benchmark-table-wrap">
  <table id="faultCardsTable">
    <thead></thead>
    <tbody></tbody>
  </table>
</div>

## Incidents

Faults that were established some other way than by a counter: a hang, a card that reset itself, a fault we caused on
purpose, or a card whose fault a vendor, seller or another tool had found before we ran anything. Each one says how we
know, what we do not know, and which of three kinds it is.

<div id="faultIncidents"></div>

## Every recorded finding

<details id="faultEventsDetails">
  <summary>Show the individual runs (one line per card, workload and counter)</summary>
  <div class="benchmark-table-wrap">
    <table id="faultEventsTable">
      <thead></thead>
      <tbody></tbody>
    </table>
  </div>
</details>

## Per model

How many cards of each model have counters at all, and how many of those had a finding. A model with few cards with
counters says little either way.

<div class="benchmark-table-wrap">
  <table id="faultModelsTable">
    <thead></thead>
    <tbody></tbody>
  </table>
</div>

## Use the data

The whole ledger is one file, built from the same reports as the leaderboard and rebuilt whenever they change:
[fault_ledger.json](assets/fault_ledger.json). Every event names the report it came from, and the reports are in the
[database folder](https://github.com/pantheongpu/pantheongpu_website/tree/main/database) of this site's repository.

If you have a card with a known fault, whether from a vendor return, a failed memory test, or retired pages, we would
like to run Pantheon on it. See [Community](community.md) for how to reach us.

[Back to the benchmark explorer](benchmarks.md){ .md-button }
