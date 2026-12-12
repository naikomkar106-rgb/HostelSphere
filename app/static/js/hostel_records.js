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
            showError(error);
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
            showError(error);
        } finally {
            button.disabled = false;
        }
    });
    return form;
}

async function mutate(url, method, payload, message) {
    await request(url, method, payload);
    document.querySelector("#record-dialog").close();
    await refresh(false, message);
}

function showError(error) {
    const target = document.querySelector("#record-dialog").open ? document.querySelector("#record-error") : feedback;
    target.textContent = error.message;
}

function details(title, children) {
    document.querySelector("#record-heading").textContent = title;
    document.querySelector("#record-details").replaceChildren(...children);
    document.querySelector("#record-error").textContent = "";
    document.querySelector("#record-dialog").showModal();
}

function tableRow(values, status, state, open) {
    const row = element("tr", "");
    const statusCell = element("td", "");
    statusCell.append(HostelUI.status(status, state));
    const actions = element("td", "");
    const view = action("View details", open);
    view.className = "secondary";
    actions.append(view);
    row.append(...values.map(value => element("td", value || "—")), statusCell, actions);
    return row;
}

function complaintRow(item) {
    const label = HostelUI.label(item.status);
    const person = item.student_name || "Name unavailable";
    const usn = item.student_usn || "—";
    const values = [item.title];
    if (role === "warden") values.push(person, usn);
    values.push(HostelUI.label(item.category), HostelUI.label(item.priority), timestamp(item.created_at));
    return tableRow(values, label, item.status, () => {
        const children = [element("p", label), element("p", item.description)];
        children[1].className = "notice-text";
        if (role === "warden") {
            children.unshift(element("p", [person, usn, item.student_room && "Room " + item.student_room].filter(Boolean).join(" · ")));
            const step = {submitted: ["Acknowledge", "acknowledged"], acknowledged: ["Start work", "in_progress"],
                          in_progress: ["Resolve", "resolved"], reopened: ["Resume work", "in_progress"]}[item.status];
            if (step) children.push(action(step[0], () => mutate(endpoint + "/" + item.id + "/status", "PATCH",
                {expected_status: item.status, status: step[1]}, "Complaint updated.")));
        }
        details(item.title, children);
    });
}

function visitorRow(item) {
    const checkout = endpoint + "/" + item.id + "/checkout";
    const host = [item.host_full_name, item.host_usn, item.host_room && "Room " + item.host_room].filter(Boolean).join(" · ");
    const active = !item.exit_at;
    return tableRow([item.visitor_name, host, item.purpose, timestamp(item.entry_at), timestamp(item.exit_at)],
        active ? "Active" : "Completed", active ? "active" : "completed", () => {
            const children = [element("p", item.visitor_contact), element("p", host || "Host details unavailable"),
                element("p", item.purpose), element("p", "Entry: " + timestamp(item.entry_at) + " · Exit: " + timestamp(item.exit_at))];
            if (item.corrected_at) children.push(element("p", "Checkout correction: " + item.correction_reason
                + " · " + timestamp(item.corrected_at)));
            if (active) {
                children.push(action("Check out now", () => {
                    if (window.confirm("Record checkout for this visit?")) return mutate(checkout, "PUT", {}, "Visitor checked out.");
                }));
                const correction = document.createElement("details");
                correction.append(element("summary", "Correct a missed checkout"), reasonForm("Save audited correction",
                    (reason, exit) => mutate(checkout, "PUT", {correction_reason: reason, exit_at: exit}, "Correction saved."), true));
                children.push(correction);
            }
            details(item.visitor_name, children);
        });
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
        const render = mode === "complaints" ? complaintRow : visitorRow;
        output.append(...result.data.map(render));
        if (!append && !result.data.length) {
            const row = element("tr", "");
            const cell = element("td", "No matching records.");
            cell.colSpan = mode === "complaints" && role === "warden" ? 8 : mode === "complaints" ? 6 : 7;
            row.append(cell);
            output.append(row);
        }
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

entryForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = entryForm.querySelector('[type="submit"]');
    if (button.disabled) return;
    const payload = Object.fromEntries(new FormData(entryForm));
    if (mode === "visitors") {
        if (!payload.student_id) return;
        payload.host_student_id = Number(payload.student_id);
        delete payload.student_id;
    }
    button.disabled = true;
    try {
        await request(endpoint, "POST", payload);
        entryForm.reset();
        entryForm.querySelector("[data-student-lookup]")?.remove();
        if (mode === "visitors") document.querySelector("#host-usn").value = "";
        await refresh(false, mode === "visitors" ? "Visitor entry recorded." : "Complaint filed.");
    } catch (error) {
        showError(error);
    } finally {
        button.disabled = mode === "visitors" && !entryForm.querySelector('input[name="student_id"]:checked');
    }
});

workspace.querySelectorAll("[data-enable]").forEach((button) => { button.disabled = false; });
applyFilters();
refresh();
