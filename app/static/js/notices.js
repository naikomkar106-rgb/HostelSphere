"use strict";

const workspace = document.querySelector(".records-workspace");
const warden = workspace.dataset.role === "warden";
const byId = id => document.getElementById(id);
const base = "/api/v1/notices";
const languages = {en: "English", hi: "Hindi", mr: "Marathi", kn: "Kannada"};
let editId = null;
let cursor = null;
let listing = 0;
let noticeDraft = null;
let suggestion = null;
let currentInstruction = "";
let variant = 0;

async function request(url, method = "GET", data) {
    const headers = {};
    if (workspace.dataset.hostel) headers["X-Hostel-Code"] = workspace.dataset.hostel;
    if (method !== "GET") headers["X-CSRF-Token"] = workspace.dataset.csrf;
    if (data) headers["Content-Type"] = "application/json";
    const result = await fetch(url, {method, headers, credentials: "same-origin", body: data && JSON.stringify(data)});
    if (result.status === 204) return;
    const body = await result.json();
    if (!result.ok) throw new Error(body.error?.message || "The notice request failed.");
    return body;
}

function feedback(message) {
    byId("notice-feedback").textContent = message;
}

function element(tag, content) {
    const item = document.createElement(tag);
    item.textContent = content;
    return item;
}

function control(label, callback) {
    const button = element("button", label);
    button.className = "secondary";
    button.type = "button";
    button.addEventListener("click", async () => {
        button.disabled = true;
        try { await callback(); } catch (error) { feedback(error.message); }
        finally { button.disabled = false; }
    });
    return button;
}

function edit(row) {
    noticeDraft = null;
    editId = row?.id ?? null;
    byId("notice-editor-heading").textContent = row ? "Edit draft" : "Create notice";
    byId("notice-title").value = row?.title ?? "";
    byId("notice-audience").value = row?.department_code ?? "";
    byId("notice-language").value = row?.language ?? "en";
    byId("notice-body").value = row?.body ?? "";
    byId("cancel-edit").hidden = !row;
    if (row) byId("notice-title").focus();
}

function preview(title, body, audience) {
    byId("notice-preview-title").textContent = title || "Untitled notice";
    byId("notice-preview-body").textContent = body;
    byId("notice-preview-audience").textContent = audience;
    byId("notice-preview").showModal();
}

async function publish(row) {
    await request(base + "/" + row.id + "/publication", "POST", {approve: true, reviewed_digest: row.reviewed_digest});
}

function noticeRow(row) {
    const item = element("tr", "");
    const state = row.withdrawn_at ? "Withdrawn" : row.published_at ? "Published" : "Draft";
    const status = element("span", state);
    status.className = "status-label";
    status.dataset.state = state.toLowerCase();
    const actions = element("td", "");
    const group = element("div", "");
    group.className = "form-actions";
    group.append(control("View notice", () => preview(row.title, row.body,
        row.department_code ? HostelUI.scope(row.department_code) : HostelUI.scope(row.hostel_code))));
    if (warden && !row.published_at) {
        group.append(control("Edit draft", () => edit(row)), control("Approve and publish", async () => {
            if (!window.confirm("Publish this saved draft to its selected audience?")) return;
            await publish(row);
            if (editId === row.id) edit(null);
            feedback("Notice published.");
            await load();
        }));
    } else if (warden && !row.withdrawn_at) {
        group.append(control("Withdraw notice", async () => {
            if (!window.confirm("Withdraw this notice from student view?")) return;
            await request(base + "/" + row.id + "/publication", "DELETE");
            feedback("Notice withdrawn.");
            await load();
        }));
    }
    actions.append(group);
    const statusCell = element("td", "");
    statusCell.append(status);
    item.append(element("td", row.title), element("td", languages[row.language]), statusCell,
        element("td", HostelUI.dateTime(row.withdrawn_at || row.published_at || row.created_at)), actions);
    return item;
}

async function load(append = false) {
    const version = ++listing;
    const parameters = new URLSearchParams();
    if (warden && byId("notice-state").value) parameters.set("state", byId("notice-state").value);
    if (append && cursor) parameters.set("cursor", cursor);
    const result = await request(base + "?" + parameters);
    if (version !== listing) return;
    const list = byId("notice-list");
    if (!append) list.replaceChildren();
    list.append(...result.data.map(noticeRow));
    if (!append && !result.data.length) {
        const row = element("tr", "");
        const cell = element("td", "No notices to display.");
        cell.colSpan = 5;
        row.append(cell);
        list.append(row);
    }
    cursor = result.page.next_cursor;
    byId("notice-more").hidden = !cursor;
}

const reload = () => load().catch(error => feedback(error.message));
if (warden) {
    const form = byId("notice-ai-form");
    const input = byId("notice-instruction");
    const generateButton = byId("notice-ai-generate");
    const regenerate = byId("notice-ai-regenerate");
    const accept = byId("notice-ai-use");
    const status = byId("notice-ai-feedback");
    const save = byId("save-notice");
    const publishButton = byId("publish-notice");
    save.disabled = publishButton.disabled = false;

    input.addEventListener("input", () => {
        regenerate.hidden = true;
        byId("notice-ai-preview").hidden = true;
        suggestion = null;
        status.textContent = "";
    });
    async function generate(instruction, attempt) {
        if (!instruction || generateButton.disabled) return;
        generateButton.disabled = regenerate.disabled = accept.disabled = true;
        form.setAttribute("aria-busy", "true");
        status.textContent = "Generating notice…";
        try {
            const {data} = await request("/api/v1/ai/notice-assistance?variant=" + attempt, "POST", {instruction});
            if (input.value.trim() !== instruction) return;
            suggestion = data;
            currentInstruction = instruction;
            variant = attempt;
            byId("notice-ai-title").textContent = data.title;
            byId("notice-ai-body").textContent = data.body;
            byId("notice-ai-preview").hidden = false;
            regenerate.hidden = false;
            status.textContent = "Review the draft before using it.";
        } catch (error) {
            status.textContent = error.message;
        } finally {
            generateButton.disabled = regenerate.disabled = accept.disabled = false;
            form.removeAttribute("aria-busy");
        }
    }
    form.addEventListener("submit", event => {
        event.preventDefault();
        generate(input.value.trim(), 0);
    });
    regenerate.addEventListener("click", () => generate(currentInstruction, (variant + 1) % 100));
    accept.addEventListener("click", () => {
        if (!suggestion) return;
        const title = byId("notice-title");
        const body = byId("notice-body");
        if ((title.value.trim() || body.value.trim()) && !window.confirm("Replace the current title and content with this AI draft?")) return;
        title.value = suggestion.title;
        body.value = suggestion.body;
        byId("notice-language").value = suggestion.language;
        noticeDraft = {token: suggestion.draft_token, language: suggestion.language};
        title.focus();
        status.textContent = "Draft copied to the editor.";
    });
    byId("cancel-edit").addEventListener("click", () => edit(null));
    byId("preview-notice").addEventListener("click", () => preview(byId("notice-title").value, byId("notice-body").value,
        byId("notice-audience").selectedOptions[0].text));
    byId("notice-state").addEventListener("change", reload);
    byId("notice-editor").addEventListener("submit", async event => {
        event.preventDefault();
        if (save.disabled) return;
        const publishing = event.submitter === publishButton;
        if (publishing && !window.confirm("Approve and publish this notice to the selected audience?")) return;
        const data = {title: byId("notice-title").value.trim(), body: byId("notice-body").value.trim(),
            language: byId("notice-language").value, department_code: byId("notice-audience").value || null};
        if (noticeDraft) {
            if (data.language !== noticeDraft.language) {
                feedback("Match the language of the AI draft or generate another draft in the new language.");
                return;
            }
            data.draft_token = noticeDraft.token;
        }
        save.disabled = publishButton.disabled = true;
        let saved;
        try {
            const id = editId;
            const result = await request(id ? base + "/" + id : base, id ? "PATCH" : "POST", data);
            saved = result.data;
            if (publishing) await publish(saved);
            edit(null);
            feedback(publishing ? "Notice published." : "Draft saved.");
            await load();
        } catch (error) {
            if (saved) edit(saved);
            feedback((saved ? "Draft saved. " : "") + error.message);
        } finally {
            save.disabled = publishButton.disabled = false;
        }
    });
}

byId("notice-refresh").addEventListener("click", reload);
byId("notice-more").addEventListener("click", async event => {
    const button = event.currentTarget;
    button.disabled = true;
    try { await load(true); } catch (error) { feedback(error.message); }
    finally { button.disabled = false; }
});
reload();
