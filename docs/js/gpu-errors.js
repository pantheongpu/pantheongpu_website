// GPU errors page.
//
// Draws docs/assets/fault_ledger.json, which website_utils/fault_ledger.py builds from the error counters in every
// published report plus the hand-written incident files in faults/incidents/. Nothing here decides what counts as a
// finding: the generator does, and the page only shows it. Every value is put in the page with textContent, never as
// markup, so a report cannot inject HTML into the site.

(function () {
    let ledger = null;

    function assetUrl(fileName) {
        const script = document.currentScript
            || Array.from(document.scripts).find(s => s.src && s.src.includes("/js/gpu-errors.js"));
        if (script && script.src) return new URL(`../assets/${fileName}`, script.src).href;
        return new URL(`assets/${fileName}`, document.baseURI).href;
    }

    function el(tag, attributes, children) {
        const node = document.createElement(tag);
        Object.keys(attributes || {}).forEach(key => {
            if (key === "text") node.textContent = attributes[key];
            else node.setAttribute(key, attributes[key]);
        });
        (children || []).forEach(child => node.appendChild(child));
        return node;
    }

    function number(value) {
        return Number(value).toLocaleString("en-US");
    }

    function runs(count) {
        return `${number(count)} run${Number(count) === 1 ? "" : "s"}`;
    }

    function shortId(id) {
        return /^GPU-|^0x/i.test(id) ? `…${id.slice(-8)}` : "no GPU ID";
    }

    function setHead(table, labels) {
        const head = table.querySelector("thead");
        head.textContent = "";
        head.appendChild(el("tr", {}, labels.map(label => el("th", { scope: "col", text: label }))));
    }

    function fillBody(table, rows, emptyText, columns) {
        const body = table.querySelector("tbody");
        body.textContent = "";
        if (!rows.length) {
            body.appendChild(el("tr", {}, [el("td", { colspan: String(columns), text: emptyText })]));
            return;
        }
        rows.forEach(cells => body.appendChild(el("tr", {}, cells)));
    }

    function cell(text, title) {
        const attributes = { text: String(text) };
        if (title) attributes.title = title;
        return el("td", attributes);
    }

    function idCell(card) {
        const code = el("code", { text: shortId(card.id), title: card.id });
        return el("td", {}, [code]);
    }

    function metricsText(card) {
        const parts = Object.keys(card.metrics)
            .filter(name => card.metrics[name].family !== "link_recovery")
            .map(name => `${name.replace(/^pcie\./, "")} ${number(card.metrics[name].total)} (${runs(card.metrics[name].runs)})`);
        return parts.length ? parts.join(", ") : "none";
    }

    function recoveryText(card) {
        const entry = card.metrics["pcie.l0_to_recovery"];
        return entry ? `${number(entry.total)} in ${runs(entry.runs)}` : "none";
    }

    function tile(value, label, note) {
        return el("div", { class: "fault-tile" }, [
            el("strong", { text: value }),
            el("span", { text: label }),
            el("small", { text: note }),
        ]);
    }

    function renderSummary() {
        const s = ledger.summary;
        const families = s.findings_by_family || {};
        const memory = ["ecc", "memory_retirement", "row_remap", "xid"]
            .reduce((sum, family) => sum + ((families[family] || {}).runs || 0), 0);
        const target = document.getElementById("faultSummary");
        target.textContent = "";
        target.appendChild(tile(number(s.cards_with_counters), "cards with counters",
            `of ${number(s.cards)} cards in the reports`));
        target.appendChild(tile(number(s.cards_with_findings), "cards with a finding",
            "a counter moved during at least one run"));
        target.appendChild(tile(number(s.cards_with_errors), "cards with an uncorrectable error",
            "uncorrectable, fatal or poisoned"));
        target.appendChild(tile(number(memory), "memory or Xid findings",
            "ECC, retired pages, row remaps, Xid"));
        target.appendChild(tile(number(s.runs_without_counters), "runs without counters",
            `of ${number(s.runs)} runs; not counted as clean`));
        document.getElementById("faultStatus").textContent =
            `${number(s.runs_with_counters)} runs with counters, ${number(ledger.events.length)} findings, ` +
            `${number(ledger.incidents.length)} incident${ledger.incidents.length === 1 ? "" : "s"}.`;
    }

    function visibleCards() {
        const model = document.getElementById("faultModel").value;
        const show = document.getElementById("faultShow").value;
        const query = document.getElementById("faultSearch").value.trim().toLowerCase();
        return ledger.cards.filter(card => {
            if (model && card.gpu !== model) return false;
            if (show === "findings" && !card.runs_with_findings) return false;
            if (show === "recovery" && (card.runs_with_findings || !card.runs_with_link_recovery)) return false;
            return !query || card.id.toLowerCase().includes(query);
        });
    }

    function renderCards() {
        const table = document.getElementById("faultCardsTable");
        setHead(table, ["Model", "Card", "Runs with counters", "Runs with a finding", "What moved", "Link recoveries",
            "First seen", "Last seen"]);
        const rows = visibleCards().map(card => [
            cell(card.gpu), idCell(card), cell(number(card.runs_with_counters)),
            cell(number(card.runs_with_findings)), cell(metricsText(card)), cell(recoveryText(card)),
            cell(card.first_seen.slice(0, 10)), cell(card.last_seen.slice(0, 10)),
        ]);
        fillBody(table, rows, "No card matches.", 8);
    }

    function share(ratio) {
        return ratio ? `${Math.round(ratio * 100)}%` : "not recorded";
    }

    function slowNotes(card) {
        const notes = [];
        if (!card.same_driver_cards) notes.push("Every card it is compared with ran another driver.");
        if (!card.also_at_strict_limit) notes.push("Not listed at a stricter limit.");
        return notes.join(" ");
    }

    function renderSlowCards() {
        const table = document.getElementById("faultSlowTable");
        const note = document.getElementById("faultSlowNote");
        const list = ledger.slow_cards;
        setHead(table, ["Model", "Card", "Machine type", "Slow workloads", "Typical shortfall", "Clock against others",
            "Temperature against others", "Dates", "Note"]);
        note.textContent = list
            ? `As of ${list.as_of}: ${number(list.cards.length)} of ${number(list.cards_judged)} cards with enough comparable runs.`
            : "No list yet.";
        fillBody(table, (list ? list.cards : []).map(card => {
            const detail = card.slow_workloads.map(item => `${item.test} ${item.percent.toFixed(1)}%`).join(", ");
            const workloads = el("details", {}, [
                el("summary", { text: `${card.workloads_slow} of ${card.workloads_compared}` }),
                el("span", { text: detail }),
            ]);
            return [
                cell(card.gpu), idCell({ id: card.card }), cell(card.machines.join(", ")), el("td", {}, [workloads]),
                cell(`${card.typical_shortfall_percent.toFixed(1)}%`), cell(share(card.clock_ratio)),
                cell(share(card.temperature_ratio)), cell(card.dates.join(", ")), cell(slowNotes(card)),
            ];
        }), "No card listed.", 9);
    }

    function renderEvents() {
        const table = document.getElementById("faultEventsTable");
        setHead(table, ["Date", "Model", "Card", "Workload", "Release", "Counter", "Change", "Report"]);
        const rows = ledger.events.map(item => {
            const link = el("a", {
                href: `https://github.com/pantheongpu/pantheongpu_website/blob/main/database/${encodeURIComponent(item.report)}`,
                text: "report",
                title: item.report,
            });
            return [
                cell(item.date.slice(0, 10)), cell(item.gpu), idCell({ id: item.card }), cell(item.test),
                cell(item.version), cell(item.metric.replace(/^pcie\./, "")), cell(`+${number(item.delta)}`),
                el("td", {}, [link]),
            ];
        });
        fillBody(table, rows, "Nothing recorded.", 8);
    }

    function renderModels() {
        const table = document.getElementById("faultModelsTable");
        setHead(table, ["Model", "Cards", "Cards with counters", "Cards with a finding", "Runs with counters",
            "Runs with a finding"]);
        fillBody(table, ledger.models.map(model => [
            cell(model.gpu), cell(number(model.cards)), cell(number(model.cards_with_counters)),
            cell(number(model.cards_with_findings)), cell(number(model.runs_with_counters)),
            cell(number(model.runs_with_findings)),
        ]), "No models.", 6);
    }

    const CLASS_LABELS = {
        observed: "Observed in use",
        independent: "Established independently",
        induced: "Induced by us",
    };

    function renderIncidents() {
        const target = document.getElementById("faultIncidents");
        target.textContent = "";
        if (!ledger.incidents.length) {
            target.appendChild(el("p", { text: "No incidents recorded yet." }));
            return;
        }
        ledger.incidents.forEach(item => {
            const heading = el("h3", { text: `${item.date} · ${item.gpu}` });
            const meta = el("p", {}, [
                el("strong", { text: CLASS_LABELS[item.class] || item.class }),
                el("span", { text: ` · ${item.kind}${item.driver ? ` · driver ${item.driver}` : ""}` }),
            ]);
            const signals = el("p", {}, [el("strong", { text: "Signals: " }), el("span", { text: item.signals.join(", ") })]);
            const sections = [
                heading, meta, el("p", { text: item.summary }), signals,
                el("p", {}, [el("strong", { text: "What we know. " }), el("span", { text: item.what_we_know })]),
                el("p", {}, [el("strong", { text: "What we do not know. " }), el("span", { text: item.what_we_do_not_know })]),
            ];
            if (item.recovery) {
                sections.push(el("p", {}, [el("strong", { text: "Recovery. " }), el("span", { text: item.recovery })]));
            }
            target.appendChild(el("section", { class: "fault-incident" }, sections));
        });
    }

    function fillModels() {
        const select = document.getElementById("faultModel");
        select.textContent = "";
        select.appendChild(el("option", { value: "", text: "All models" }));
        Array.from(new Set(ledger.cards.map(card => card.gpu))).sort().forEach(name => {
            select.appendChild(el("option", { value: name, text: name }));
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        const summary = document.getElementById("faultSummary");
        if (!summary) return;
        const status = document.getElementById("faultStatus");

        fetch(assetUrl("fault_ledger.json"))
            .then(response => {
                if (!response.ok) throw new Error(`HTTP ${response.status}`);
                return response.json();
            })
            .then(data => {
                ledger = data;
                renderSummary();
                fillModels();
                renderCards();
                renderIncidents();
                renderSlowCards();
                renderEvents();
                renderModels();
                ["faultModel", "faultShow"].forEach(id => document.getElementById(id).addEventListener("change", renderCards));
                document.getElementById("faultSearch").addEventListener("input", renderCards);
            })
            .catch(error => {
                status.textContent = `Could not load the error ledger (${error.message}).`;
                status.classList.add("benchmark-status--error");
            });
    });
})();
