"use strict";

const workspace = document.querySelector(".records-workspace");
const warden = workspace.dataset.role === "warden";
const byId = id => document.getElementById(id);
const base = "/api/v1/notices";
const languages = {en: "English", hi: "Hindi", mr: "Marathi", kn: "Kannada"};
let editId = null;
let cursor = null;
let generation = 0;
let noticeDraft = null;
let aiVersion = 0;

async function request(path = "", method = "GET", data) {
    const headers = {};
    if (workspace.dataset.hostel) headers["X-Hostel-Code"] = workspace.dataset.hostel;
    if (method !== "GET") headers["X-CSRF-Token"] = workspace.dataset.csrf;
    if (data) headers["Content-Type"] = "application/json";
    const result = await fetch(base + path,
        {method, headers, credentials: "same-origin", body: data && JSON.stringify(data)});
    if (result.status === 204) return;
    const body = await result.json();
    if (!result.ok) throw new Error(body.error?.message || "The notice request failed.");
    return body;
}

function writeFeedback(message) {
    byId("notice-feedback").textContent = message;
}

function element(tag, content) {
    const item = document.createElement(tag);
    item.textContent = content;
    return item;
}

function control(label, callback) {
    const button = element("button", label);
    button.type = "button";
    button.addEventListener("click", async () => {
        button.disabled = true;
        try { await callback(); } catch (error) { writeFeedback(error.message); }
        finally { button.disabled = false; }
    });
    return button;
}

function date(value) {
    return HostelUI.dateTime(value);
}

function clearAi(restore = false) {
    aiVersion++;
    if (restore && noticeDraft) {
        for (const [field, value] of Object.entries(noticeDraft.original)) byId("notice-" + field).value = value;
    }
    noticeDraft = null;
    byId("notice-ai-generate").disabled = false;
    byId("notice-ai-generate").textContent = "Generate AI draft";
    byId("notice-ai-manual").hidden = true;
    byId("notice-ai-feedback").textContent = "";
}

function edit(row) {
    clearAi();
    editId = row?.id ?? null;
    byId("notice-editor-heading").textContent = row ? "Edit draft" : "Create draft";
    byId("notice-title").value = row?.title ?? "";
    byId("notice-audience").value = row?.department_code ?? "";
    byId("notice-language").value = row?.language ?? "en";
    byId("notice-body").value = row?.body ?? "";
    byId("cancel-edit").hidden = !row;
    if (row) byId("notice-title").focus();
}

function card(row) {
    const article = element("article", "");
    article.className = "record";
    const title = element("h3", row.title);
    title.lang = row.language;
    const body = element("p", row.body);
    body.lang = row.language;
    const state = row.withdrawn_at ? "Withdrawn " + date(row.withdrawn_at) :
        row.published_at ? "Published " + date(row.published_at) : "Draft saved " + date(row.created_at);
    const metadata = [languages[row.language], state, HostelUI.scope(row.hostel_code), HostelUI.scope(row.department_code), row.ai_assisted && "AI-assisted"].filter(Boolean).join(" · ");
    article.append(title, element("p", metadata), body);
    if (row.withdrawn_at) article.append(element("p", "Originally published " + date(row.published_at)));
    if (warden && !row.published_at) {
        article.append(control("Edit draft", () => edit(row)), control("Approve and publish", async () => {
            if (!window.confirm("Publish the displayed draft to your hostel?")) return;
            await request("/" + row.id + "/publication", "POST", {approve: true, reviewed_digest: row.reviewed_digest});
            if (editId === row.id) edit(null);
            writeFeedback("Notice published.");
            await load();
        }));
    } else if (warden && !row.withdrawn_at) {
        article.append(control("Withdraw notice", async () => {
            if (!window.confirm("Withdraw this notice from student view?")) return;
            await request("/" + row.id + "/publication", "DELETE");
            writeFeedback("Notice withdrawn.");
            await load();
        }));
    }
    return article;
}

async function load(append = false) {
    const version = ++generation;
    const parameters = new URLSearchParams();
    if (warden && byId("notice-state").value) parameters.set("state", byId("notice-state").value);
    if (append && cursor) parameters.set("cursor", cursor);
    const result = await request("?" + parameters);
    if (version !== generation) return;
    const list = byId("notice-list");
    if (!append) list.replaceChildren();
    for (const row of result.data) list.append(card(row));
    if (!append && !result.data.length) list.append(element("p", "No notices to display."));
    cursor = result.page.next_cursor;
    byId("notice-more").hidden = !cursor;
}

const reload = () => load().catch(error => writeFeedback(error.message));
if (warden) {
    byId("save-notice").disabled = false;
    const aiButton = byId("notice-ai-generate");
    const aiStatus = byId("notice-ai-feedback");
    aiButton.disabled = false;
    byId("notice-ai-manual").addEventListener("click", () => clearAi(true));
    aiButton.addEventListener("click", async () => {
        const topic = byId("notice-ai-topic").value.trim() || byId("notice-title").value.trim();
        const instructions = byId("notice-ai-detail").value.trim() || byId("notice-body").value.trim().slice(0, 4000);
        if (!topic && !instructions) {
            aiStatus.textContent = "Enter a general notice topic or important information, or write the notice manually.";
            return;
        }
        const fields = ["title", "body", "language"];
        const current = Object.fromEntries(fields.map(field => [field, byId("notice-" + field).value]));
        const version = ++aiVersion;
        aiButton.disabled = true;
        aiStatus.textContent = "Generating an AI notice draft…";
        try {
            const result = await fetch("/api/v1/ai/notice-assistance", {
                method: "POST", credentials: "same-origin", headers: {
                    "Content-Type": "application/json", "X-CSRF-Token": workspace.dataset.csrf,
                    ...(workspace.dataset.hostel ? {"X-Hostel-Code": workspace.dataset.hostel} : {}),
                }, body: JSON.stringify({topic: topic || undefined, instructions: instructions || undefined,
                    language: current.language, tone: byId("notice-ai-tone").value}),
            });
            const body = await result.json();
            if (version !== aiVersion) return;
            if (!result.ok) throw new Error(body.error?.message || "AI assistance is unavailable. Write the notice manually.");
            if (fields.some(field => byId("notice-" + field).value !== current[field])) {
                aiStatus.textContent = "The editor changed while AI was working. Regenerate or keep editing.";
                return;
            }
            noticeDraft = {original: noticeDraft?.original || current, token: body.data.draft_token, language: body.data.language};
            byId("notice-title").value = body.data.title;
            byId("notice-body").value = body.data.body;
            aiButton.textContent = "Regenerate AI draft";
            byId("notice-ai-manual").hidden = false;
            aiStatus.textContent = "AI-generated draft. Review the wording and add verified details before saving.";
        } catch (error) {
            if (version === aiVersion) aiStatus.textContent = error.message;
        } finally {
            if (version === aiVersion) aiButton.disabled = false;
        }
    });
    byId("cancel-edit").addEventListener("click", () => edit(null));
    byId("preview-notice").addEventListener("click", () => {
        byId("notice-preview-title").textContent = byId("notice-title").value || "Untitled notice";
        byId("notice-preview-body").textContent = byId("notice-body").value;
        byId("notice-preview-audience").textContent = byId("notice-audience").selectedOptions[0].text;
        byId("notice-preview").showModal();
    });
    byId("notice-state").addEventListener("change", reload);
    byId("notice-editor").addEventListener("submit", async event => {
        event.preventDefault();
        const id = editId;
        const data = {title: byId("notice-title").value.trim(), body: byId("notice-body").value.trim(),
            language: byId("notice-language").value, department_code: byId("notice-audience").value || null};
        if (noticeDraft) {
            if (data.language !== noticeDraft.language) {
                aiStatus.textContent = "Regenerate for the new language or restore your manual draft.";
                return;
            }
            data.draft_token = noticeDraft.token;
        }
        const save = byId("save-notice");
        save.disabled = true;
        try {
            await request(id ? "/" + id : "", id ? "PATCH" : "POST", data);
            if (editId === id) edit(null);
            writeFeedback("Draft saved.");
            await load();
        } catch (error) {
            writeFeedback(error.message);
        } finally {
            save.disabled = false;
        }
    });
}

byId("notice-refresh").addEventListener("click", reload);
byId("notice-more").addEventListener("click", async event => {
    const control = event.currentTarget;
    control.disabled = true;
    try { await load(true); } catch (error) { writeFeedback(error.message); }
    finally { control.disabled = false; }
});
reload();
