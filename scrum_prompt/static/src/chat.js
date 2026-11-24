/* Standalone frontend: no external CDN, API key, or unsafe HTML rendering. */
(() => {
    "use strict";
    const form = document.getElementById("chat-form");
    const input = document.getElementById("prompt");
    const messages = document.getElementById("messages");
    const send = document.getElementById("send");
    const reset = document.getElementById("new-chat");
    const mobileReset = document.getElementById("new-chat-mobile");
    const status = document.getElementById("status");
    const welcome = document.getElementById("welcome");
    const csrfToken = document.getElementById("csrf-token").value;
    const taskCount = document.getElementById("task-count");
    const suggestions = document.querySelectorAll(".suggestion");
    const modeButtons = document.querySelectorAll("[data-mode]");
    const modeNote = document.getElementById("mode-note");
    let activeMode = "scrum";
    function setMode(mode) {
        activeMode = mode;
        modeButtons.forEach(button => button.setAttribute("aria-pressed", String(button.dataset.mode === mode)));
        input.placeholder = mode === "analyst" ? "/analyst Ask about a field, menu, condition, or business flow..." : "/scrum Describe the requirement, business flow, and assignee...";
        status.textContent = "";
        modeNote.textContent = mode === "analyst" ? "Business flow analysis · Read-only" : "Default project: Odoo · Assignee required";
    }
    // Keep conversation identifiers only in this page's memory; no shared-browser leakage.
    let sessionId = "";
    let pending = null;
    let createdCount = 0;
    function requestId() {
        if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
        const bytes = crypto.getRandomValues(new Uint8Array(16));
        bytes[6] = (bytes[6] & 15) | 64;
        bytes[8] = (bytes[8] & 63) | 128;
        const hex = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
        return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
    }
    function element(tag, text, className) {
        const node = document.createElement(tag);
        if (text) node.textContent = text;
        if (className) node.className = className;
        return node;
    }
    function append(role, text, tasks = []) {
        welcome.hidden = true;
        messages.hidden = false;
        const node = element("article", "", `message ${role}`);
        node.append(element("strong", role === "user" ? "You" : (activeMode === "analyst" ? "Odoo analyst" : "Scrum assistant")), element("p", text));
        for (const task of tasks) {
            const card = element("section", "", "task-card");
            const heading = element("h3");
            const link = element("a", `#${task.id} · ${task.name}`);
            link.href = task.url;
            link.target = "_blank";
            link.rel = "noopener";
            heading.append(link);
            card.append(heading, element("p", `Project: ${task.project} · Assignee: ${task.assignees.join(", ")}`, "task-meta"));
            if (task.deadline) card.append(element("p", `Deadline: ${task.deadline}`, "task-meta"));
            if (task.tags.length) card.append(element("p", `Tags: ${task.tags.join(", ")}`, "task-meta"));
            const details = element("details");
            details.append(element("summary", "View technical description"), element("pre", task.description));
            card.append(details);
            node.append(card);
        }
        messages.append(node);
        createdCount += tasks.length;
        taskCount.textContent = String(createdCount);
        node.scrollIntoView({behavior: "smooth", block: "nearest"});
    }
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const prompt = input.value;
        if (!prompt.trim() || send.disabled) return;
        const command = prompt.match(/^\/(scrumpt|scrum|analyst)(?:\s|$)/);
        if (!command) {
            append("assistant", "Not Available");
            return;
        }
        setMode(command[1] === "scrumpt" ? "scrum" : command[1]);
        if (!pending || pending.prompt !== prompt) {
            pending = {prompt, requestId: requestId()};
            append("user", prompt);
        }
        send.disabled = true;
        reset.disabled = true;
        mobileReset.disabled = true;
        suggestions.forEach(button => { button.disabled = true; });
        modeButtons.forEach(button => { button.disabled = true; });
        form.setAttribute("aria-busy", "true");
        input.disabled = true;
        status.textContent = activeMode === "analyst" ? "Analyzing business flows…" : "Preparing developer tasks…";
        try {
            // Establish an ID before any AI/task mutation so retries cannot duplicate tasks.
            if (!sessionId) {
                const start = await fetch("/scrum_prompt/start", {
                    method: "POST", credentials: "same-origin",
                    body: new URLSearchParams({csrf_token: csrfToken}),
                });
                if (!start.ok) throw new Error("Unable to start a conversation. Check your login session.");
                sessionId = String((await start.json()).session_id);
            }
            const body = new URLSearchParams({
                prompt, session_id: sessionId, request_id: pending.requestId,
                csrf_token: csrfToken,
            });
            const response = await fetch("/scrum_prompt/message", {
                method: "POST", body, credentials: "same-origin",
            });
            const data = await response.json();
            if (!response.ok || data.error) throw new Error(data.error || "Request failed. Refresh the page if your login session has expired.");
            sessionId = String(data.session_id || sessionId);
            append("assistant", data.message, data.tasks);
            pending = null;
            input.value = "";
        } catch (error) {
            append("error", error instanceof SyntaxError ? "Invalid server response. Check your login and connection, then try again." : error.message);
        } finally {
            send.disabled = false;
            reset.disabled = false;
            mobileReset.disabled = false;
            suggestions.forEach(button => { button.disabled = false; });
            modeButtons.forEach(button => { button.disabled = false; });
            form.setAttribute("aria-busy", "false");
            input.disabled = false;
            setMode(activeMode);
            input.focus();
        }
    });
    function newChat() {
        sessionId = "";
        pending = null;
        messages.replaceChildren();
        messages.hidden = true;
        welcome.hidden = false;
        createdCount = 0;
        taskCount.textContent = "0";
        input.value = "";
        setMode(activeMode);
        input.focus();
    }
    reset.addEventListener("click", newChat);
    mobileReset.addEventListener("click", newChat);
    suggestions.forEach(button => button.addEventListener("click", () => {
        input.value = button.dataset.prompt;
        setMode(input.value.startsWith("/analyst") ? "analyst" : "scrum");
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
    }));
    modeButtons.forEach(button => button.addEventListener("click", () => {
        const content = input.value.replace(/^\/(scrumpt|scrum|analyst)(?:\s|$)/, "");
        input.value = `/${button.dataset.mode} ${content}`;
        setMode(button.dataset.mode);
        input.focus();
    }));
    input.addEventListener("input", () => {
        const command = input.value.match(/^\/(scrumpt|scrum|analyst)(?:\s|$)/);
        if (command) setMode(command[1] === "scrumpt" ? "scrum" : command[1]);
    });
    input.addEventListener("keydown", event => {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !event.isComposing) {
            event.preventDefault();
            if (!send.disabled) form.requestSubmit();
        }
    });
})();
