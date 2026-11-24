/* Exercise the real frontend handlers without a browser or an AI request. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

class Node {
    constructor() { this.value = ""; this.children = []; this.handlers = {}; this.dataset = {}; this.attributes = {}; this.textContent = ""; }
    addEventListener(name, handler) { this.handlers[name] = handler; }
    emit(name) { return this.handlers[name]({ preventDefault() {} }); }
    setAttribute(name, value) { this.attributes[name] = value; }
    append(...nodes) { this.children.push(...nodes); }
    replaceChildren() { this.children = []; }
    focus() {}
    scrollIntoView() {}
    setSelectionRange() {}
}

(async () => {
    const ids = {};
    for (const id of ["chat-form", "prompt", "messages", "send", "new-chat", "new-chat-mobile", "status", "welcome", "csrf-token", "task-count", "mode-note"]) ids[id] = new Node();
    ids["csrf-token"].value = "test-csrf";
    const modes = [new Node(), new Node()];
    modes[0].dataset.mode = "scrum";
    modes[1].dataset.mode = "analyst";
    const suggestion = new Node();
    suggestion.dataset.prompt = "/analyst Field gaji employee ditentukan dari mana?";
    const requests = [];
    const document = {
        getElementById: id => { assert.ok(ids[id], `Unexpected DOM id ${id}`); return ids[id]; },
        querySelectorAll: selector => selector === ".suggestion" ? [suggestion] : modes,
        createElement: () => new Node(),
    };
    const fetch = async (url, options) => {
        requests.push({url, options});
        return {ok: true, json: async () => url.endsWith("/start") ? {session_id: 7} : {
            session_id: 7, message: "Wage adalah input pada versi employee.", mode: "analyst", tasks: [],
        }};
    };
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../static/src/chat.js"), "utf8"), {
        document, fetch, URLSearchParams, crypto: require("node:crypto").webcrypto,
    });
    await modes[1].emit("click");
    assert.equal(ids.prompt.value, "/analyst ");
    assert.equal(modes[1].attributes["aria-pressed"], "true");
    assert.match(ids["mode-note"].textContent, /Read-only/);
    assert.equal(ids.status.textContent, "");
    await suggestion.emit("click");
    assert.equal(ids.prompt.value, suggestion.dataset.prompt);
    await ids["chat-form"].emit("submit");
    assert.deepEqual(requests.map(r => r.url), ["/scrum_prompt/start", "/scrum_prompt/message"]);
    assert.equal(requests[1].options.body.get("prompt"), suggestion.dataset.prompt);
    assert.equal(requests[1].options.body.get("csrf_token"), "test-csrf");
    assert.equal(ids["task-count"].textContent, "0");
    assert.equal(ids.messages.children[1].children[0].textContent, "Odoo analyst");
    assert.equal(ids["send"].disabled, false);
    assert.equal(modes[0].disabled, false);
    ids.prompt.value = "gaji tanpa command";
    await ids["chat-form"].emit("submit");
    assert.equal(requests.length, 2);
    assert.equal(ids.messages.children.at(-1).children[1].textContent, "Not Available");
    await ids["new-chat"].emit("click");
    assert.equal(ids.messages.hidden, true);
    assert.equal(ids.welcome.hidden, false);
    assert.equal(ids.prompt.value, "");
    await modes[0].emit("click");
    assert.equal(ids.prompt.value, "/scrum ");
    ids.prompt.value = "/scrumpt Create an approval task";
    await ids["chat-form"].emit("submit");
    assert.equal(requests.at(-1).options.body.get("prompt"), "/scrumpt Create an approval task");
    assert.equal(modes[0].attributes["aria-pressed"], "true");
    console.log("Frontend: mode switch, analyst submit, CSRF, no task count, prefix restriction, reset: OK");
})().catch(error => { console.error(error); process.exitCode = 1; });
