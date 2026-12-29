"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const controller = fs.readFileSync(path.join(__dirname, "../financial_system/static/app.js"), "utf8");
const defaults = ["BTC", "ETH", "SPY"];

// Execute the real, complete controller in a fresh classic-script context.
// DOMContentLoaded is registered but not fired: this tests evaluation before
// the browser starts its asynchronous login/dashboard event handlers.
function evaluate(saved, { storageError = false } = {}) {
    const listeners = [];
    const context = vm.createContext({
        sessionStorage: { getItem: () => null },
        localStorage: {
            getItem(key) {
                assert.equal(key, "fs_watchlist");
                if (storageError) throw new Error("storage unavailable");
                return saved;
            },
        },
        window: { addEventListener(name, handler) {
            listeners.push({name, handler});
        }},
        document: { addEventListener(name, handler) {
            listeners.push({name, handler});
        }},
    });
    vm.runInContext(controller, context, { filename: "app.js", timeout: 1000 });
    assert.equal(listeners.filter(({name}) => name === "DOMContentLoaded").length, 1,
        "controller should register its startup handler");
    return context;
}

function watchlist(context) {
    return JSON.parse(vm.runInContext("JSON.stringify(S.watchlist)", context));
}

for (const [label, value] of [
    ["fresh storage", null],
    ["empty string", ""],
    ["malformed JSON", "[broken"],
    ["JSON null", "null"],
    ["empty array", "[]"],
    ["non-array value", '{"BTC":true}'],
]) {
    test(label + " evaluates full controller with fallback", () => {
        assert.deepEqual(watchlist(evaluate(value)), defaults);
    });
}

test("valid saved watchlist survives evaluation", () => {
    assert.deepEqual(watchlist(evaluate('["VWRL","ETH"]')), ["VWRL", "ETH"]);
});

test("unavailable watch storage falls back during controller evaluation", () => {
    assert.deepEqual(watchlist(evaluate(null, { storageError: true })), defaults);
});

test("fallback watchlist is a copy, not the default constant", () => {
    const context = evaluate(null);
    vm.runInContext('S.watchlist.push("VWRL")', context);
    assert.deepEqual(JSON.parse(vm.runInContext("JSON.stringify(loadWatch())", context)), defaults);
});
