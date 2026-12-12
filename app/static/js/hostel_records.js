"use strict";

const workspace = document.querySelector(".records-workspace");
const mode = workspace.dataset.module;
const role = workspace.dataset.role;
const endpoint = "/api/v1/" + (mode === "complaints" ? "complaints" : "visits");
const output = document.querySelector("#records-list");
const feedback = document.querySelector("#records-feedback");
const filterForm = document.querySelector("#filter-form");
const entryForm = document.querySelector("#entry-form");
const next = document.querySelector("#next-page");
let filters = {};
let search = "";
let cursor = null;
let generation = 0;
const complaintAi = document.querySelector("#complaint-ai");
const aiUrl = "/api/v1/ai/complaint-assistance";
let complaintDraft = null;
let aiVersion = 0;

async function request(url, method = "GET", payload, headers = {}) {
    const options = {method, credentials: "same-origin", headers};
    if (payload !== undefined) {
        options.headers = {...headers, "Content-Type": "application/json", "X-CSRF-Token": workspace.dataset.csrf};
        options.body = JSON.stringify(payload);
    }
    if (workspace.dataset.hostel) options.headers["X-Hostel-Code"] = workspace.dataset.hostel;
    const response = await fetch(url, options);
    const result = await response.json();
    if (!response.ok) throw new Error(result.error?.message || "Unable to complete the request.");
    return result;
}

function element(tag, value) {
    const node = document.createElement(tag);
    node.textContent = value;
    return node;
}

function timestamp(value) {
    return value ? HostelUI.dateTime(value) : "—";
}

function action(label, change) {
    const button = element("button", label);
    button.type = "button";
    button.addEventListener("click", async () => {
        button.disabled = true;
        try {
            await change();
        } catch (error) {
            feedback.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });
    return button;
}

function reasonForm(label, callback, correctTime = false) {
    const form = document.createElement("form");
    const labelText = element("label", "Reason");
    const reason = document.createElement("textarea");
    reason.required = true;
    reason.maxLength = 4000;
    reason.rows = 2;
    labelText.append(reason);
    form.append(labelText);
    let time;
    if (correctTime) {
        time = document.createElement("input");
        time.type = "datetime-local";
        time.required = true;
        const timeLabel = element("label", "Actual exit time (local time)");
        timeLabel.append(time);
        form.prepend(timeLabel);
    }
    const button = element("button", label);
    button.type = "submit";
    form.append(button);
    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        button.disabled = true;
        try {
            await callback(reason.value.trim(), time ? new Date(time.value + "+05:30").toISOString() : undefined);
        } catch (error) {
            feedback.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });
    return form;
}

async function mutate(url, method, payload, message) {
    await request(url, method, payload);
    await refresh(false, message);
}

function complaintCard(item) {
    const card = document.createElement("article");
    card.className = "record";
    const base = endpoint + "/" + item.id;
    card.append(element("h3", item.title), element("p", item.description), element("p",
        item.category + " · " + item.priority + " · " + item.status.replaceAll("_", " ") + " · " + timestamp(item.created_at)));
    if (item.reopen_requested) card.append(element("p", "Reopening requested: " + item.reopen_reason));
    else if (item.reopen_decision) card.append(element("p", "Latest reopening decision: " + item.reopen_decision));
    if (role === "warden") {
        card.append(element("p", "Student account " + item.student_id));
        const buttons = document.createElement("div");
        buttons.className = "records-controls";
        const steps = {submitted: ["Acknowledge", "acknowledged"], acknowledged: ["Start work", "in_progress"],
                       in_progress: ["Resolve", "resolved"], reopened: ["Resume work", "in_progress"]};
        const step = steps[item.status];
        if (step) buttons.append(action(step[0], () => mutate(base + "/status", "PATCH",
            {expected_status: item.status, status: step[1]}, "Complaint updated.")));
        if (item.reopen_requested) {
            for (const [label, decision] of [["Approve reopening", "approved"], ["Reject reopening", "rejected"]]) {
                buttons.append(action(label, () => mutate(base + "/status", "PATCH",
                    {expected_status: item.status, reopen_decision: decision}, "Reopening decision saved.")));
            }
        }
        card.append(buttons);
        if (item.suggested_solution) {
            card.append(element("p", "Reviewed AI suggestion · " + timestamp(item.solution_reviewed_at)),
                element("p", item.suggested_solution));
        }
        const suggestion = document.createElement("div");
        const status = element("p", "");
        status.setAttribute("role", "status");
        const generate = action("AI Suggest Solution", async () => {
            status.textContent = "Generating an AI suggestion…";
            suggestion.replaceChildren();
            try {
                const {data} = await request(aiUrl, "POST", {mode: "solution", complaint_id: item.id});
                suggestion.append(element("p", data.suggested_solution), action("Approve and save suggestion", () =>
                    mutate(base + "/solution-review", "PUT", {draft_token: data.draft_token,
                        suggested_solution: data.suggested_solution, approve: true}, "AI suggestion reviewed."
                    )), action("Dismiss suggestion", () => {
                    suggestion.replaceChildren();
                    status.textContent = "";
                    generate.textContent = "AI Suggest Solution";
                }));
                status.textContent = "AI-generated proposal. Review it before saving.";
                generate.textContent = "Regenerate AI solution";
            } catch (error) {
                status.textContent = error.message;
            }
        });
        card.append(generate, status, suggestion);
    } else if (item.status === "resolved" && !item.reopen_requested) {
        card.append(reasonForm("Request reopening", reason =>
            mutate(base + "/reopen-requests", "POST", {reason}, "Reopening requested.")));
    }
    return card;
}

function visitorCard(item) {
    const card = document.createElement("article");
    card.className = "record";
    const checkout = endpoint + "/" + item.id + "/checkout";
    const host = [item.host_full_name, item.host_usn, item.host_room].filter(Boolean).join(" · ");
    card.append(element("h3", item.visitor_name), element("p", item.visitor_contact + " · " + item.purpose),
        element("p", "Host: " + (host || "Host details unavailable")),
        element("p", "Entry: " + timestamp(item.entry_at) + " · Exit: " + timestamp(item.exit_at)));
    if (item.corrected_at) card.append(element("p", "Checkout correction: " + item.correction_reason
        + " · Recorded " + timestamp(item.corrected_at)));
    if (!item.exit_at) {
        card.append(action("Check out now", () => mutate(checkout, "PUT", {}, "Visitor checked out.")));
        const correction = document.createElement("details");
        correction.append(element("summary", "Correct a missed checkout"), reasonForm("Save audited correction",
            (reason, exit) => mutate(checkout, "PUT", {correction_reason: reason, exit_at: exit}, "Correction saved."), true));
        card.append(correction);
    }
    return card;
}

async function refresh(append = false, message = "") {
    const version = ++generation;
    const params = new URLSearchParams(filters);
    if (append && cursor) params.set("cursor", cursor);
    next.disabled = true;
    try {
        const headers = search ? {"X-Visit-Search": encodeURIComponent(search)} : {};
        const result = await request(endpoint + "?" + params, "GET", undefined, headers);
        if (version !== generation) return;
        if (!append) output.replaceChildren();
        const render = mode === "complaints" ? complaintCard : visitorCard;
        output.append(...result.data.map(render));
        if (!append && !result.data.length) output.append(element("p", "No matching records."));
        cursor = result.page.next_cursor;
        next.hidden = !cursor;
        feedback.textContent = message;
    } catch (error) {
        if (version === generation) feedback.textContent = message ? message + " Refresh failed: " + error.message : error.message;
    } finally {
        if (version === generation) next.disabled = false;
    }
}

function applyFilters() {
    filters = Object.fromEntries([...new FormData(filterForm)].filter(([, value]) => value));
    search = document.querySelector("#visit-search")?.value.trim() || "";
    cursor = null;
    next.hidden = true;
}

filterForm.addEventListener("submit", (event) => {
    event.preventDefault();
    applyFilters();
    refresh();
});
next.addEventListener("click", () => refresh(true));

if (mode === "visitors") {
    const hostForm = document.querySelector("#host-search-form");
    const usn = document.querySelector("#host-usn");
    const host = document.querySelector("#host-results");
    const register = document.querySelector("#register-visitor");
    let lookup = 0;
    function resetHost() {
        lookup++;
        host.querySelector("[data-student-lookup]")?.remove();
        register.disabled = true;
    }
    usn.addEventListener("input", resetHost);
    host.addEventListener("change", () => { register.disabled = !host.querySelector("input:checked"); });
    hostForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        resetHost();
        const version = lookup;
        const value = usn.value.trim();
        if (!/^[A-Za-z0-9-]{1,32}$/.test(value) || !/[A-Za-z0-9]/.test(value)) {
            feedback.textContent = "Enter a valid student USN.";
            return;
        }
        try {
            const response = await fetch("/warden/rooms", {
                credentials: "same-origin", headers: {"X-Student-USN": value,
                    ...(workspace.dataset.hostel ? {"X-Hostel-Code": workspace.dataset.hostel} : {})},
            });
            const doc = new DOMParser().parseFromString(await response.text(), "text/html");
            const result = doc.querySelector("[data-student-lookup]");
            if (!result || response.redirected) throw new Error("Student lookup is unavailable. Check your session.");
            if (version === lookup) {
                host.append(result);
                feedback.textContent = response.ok ? "Select the matching host." : "";
            }
        } catch (error) {
            if (version === lookup) feedback.textContent = error.message;
        }
    });
}

function resetComplaintAi(restore = false) {
    if (!complaintAi) return;
    aiVersion++;
    if (restore && complaintDraft) {
        for (const [field, value] of Object.entries(complaintDraft.original)) entryForm.elements[field].value = value;
    }
    complaintDraft = null;
    complaintAi.textContent = "AI Assist";
    complaintAi.disabled = false;
    document.querySelector("#complaint-ai-review").hidden = true;
    document.querySelector("#complaint-ai-approval").checked = false;
    document.querySelector("#complaint-manual").hidden = true;
    document.querySelector("#complaint-original").hidden = true;
    document.querySelector("#complaint-original-text").textContent = "";
    document.querySelector("#complaint-ai-feedback").textContent = "";
}

if (complaintAi) {
    const status = document.querySelector("#complaint-ai-feedback");
    const review = document.querySelector("#complaint-ai-approval");
    entryForm.addEventListener("input", event => { if (event.target !== review) review.checked = false; });
    document.querySelector("#complaint-manual").addEventListener("click", () => resetComplaintAi(true));
    complaintAi.addEventListener("click", async () => {
        const current = Object.fromEntries(new FormData(entryForm));
        const original = complaintDraft?.original || current;
        if (!original.description.trim()) {
            status.textContent = "Enter a general description first, or complete the form manually.";
            return;
        }
        const version = ++aiVersion;
        complaintAi.disabled = true;
        status.textContent = "Generating AI suggestions…";
        try {
            const {data} = await request(aiUrl, "POST", {mode: "draft", description: original.description.trim()});
            if (version !== aiVersion) return;
            if (Object.keys(current).some(field => entryForm.elements[field].value !== current[field])) {
                status.textContent = "Your form changed while AI was working. Regenerate to use the current text.";
                return;
            }
            complaintDraft = {original, token: data.draft_token};
            for (const field of ["title", "description", "category", "priority"]) entryForm.elements[field].value = data[field];
            review.checked = false;
            document.querySelector("#complaint-ai-review").hidden = false;
            document.querySelector("#complaint-manual").hidden = false;
            document.querySelector("#complaint-original").hidden = false;
            document.querySelector("#complaint-original-text").textContent = original.description;
            complaintAi.textContent = "Regenerate AI suggestions";
            status.textContent = "AI-generated suggestions. Review the fields and restore any important details before submitting.";
        } catch (error) {
            if (version === aiVersion) status.textContent = error.message;
        } finally {
            if (version === aiVersion) complaintAi.disabled = false;
        }
    });
}

entryForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = entryForm.querySelector('[type="submit"]');
    if (button.disabled) return;
    const payload = Object.fromEntries(new FormData(entryForm));
    if (mode === "visitors") {
        if (!payload.student_id) return;
        payload.host_student_id = Number(payload.student_id);
        delete payload.student_id;
    } else if (complaintDraft) {
        if (!document.querySelector("#complaint-ai-approval").checked) {
            document.querySelector("#complaint-ai-feedback").textContent = "Review and approve the final complaint before submitting.";
            return;
        }
        payload.draft_token = complaintDraft.token;
        payload.approve_ai = true;
    }
    button.disabled = true;
    try {
        await request(endpoint, "POST", payload);
        resetComplaintAi();
        entryForm.reset();
        entryForm.querySelector("[data-student-lookup]")?.remove();
        if (mode === "visitors") document.querySelector("#host-usn").value = "";
        await refresh(false, mode === "visitors" ? "Visitor entry recorded." : "Complaint filed.");
    } catch (error) {
        feedback.textContent = error.message;
    } finally {
        button.disabled = mode === "visitors" && !entryForm.querySelector('input[name="student_id"]:checked');
    }
});

workspace.querySelectorAll("[data-enable]").forEach((button) => { button.disabled = false; });
applyFilters();
refresh();
