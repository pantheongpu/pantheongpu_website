// Runs docs/js/gpu-errors.js against a ledger with a minimal stand-in for the page, and prints what it drew.
// usage: node gpu_errors_harness.js <gpu-errors.js> <fault_ledger.json>
const fs = require("fs");
const vm = require("vm");

function node(tag) {
    const parts = {};
    return {
        tag, value: "", children: [], own: "", classList: { add() {} },
        set textContent(text) { this.own = text; this.children = []; },
        get textContent() { return [this.own, ...this.children.map(child => child.textContent)].filter(Boolean).join(" | "); },
        setAttribute(name, value) { this[`attribute:${name}`] = value; },
        appendChild(child) { this.children.push(child); return child; },
        addEventListener() {},
        querySelector(selector) { return parts[selector] || (parts[selector] = node(selector)); },
    };
}

const byId = {};
let ready = null;
const document = {
    currentScript: null, scripts: [], baseURI: "https://example.test/",
    createElement: node,
    getElementById: id => byId[id] || (byId[id] = node(id)),
    addEventListener: (event, handler) => { ready = handler; },
};
const ledger = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve(ledger) });

vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), { document, fetch, URL, console });
ready();
setTimeout(() => console.log(JSON.stringify({
    status: byId.faultStatus.textContent,
    note: byId.faultSlowNote.textContent,
    rows: byId.faultSlowTable.querySelector("tbody").children.map(row => row.textContent),
    models: byId.faultModelsTable.querySelector("tbody").children.length,
})), 50);
