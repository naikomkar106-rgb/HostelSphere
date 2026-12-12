"use strict";

const workspace = document.querySelector(".records-workspace");
const byId = id => document.getElementById(id);
const warden = workspace.dataset.role === "warden";
const base = "/api/v1/fee-assessments";
const currency = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR"});
const format = paise => currency.format(paise / 100);
let filters = {year: "", term: "", status: ""};
let pageCursor = null;
let listVersion = 0;
let paymentCursor = null;
let paymentVersion = 0;
let selected = null;
let submitting = false;

async function request(path = "", {method = "GET", data, term} = {}) {
    const headers = {};
    if (workspace.dataset.hostel) headers["X-Hostel-Code"] = workspace.dataset.hostel;
    if (method !== "GET") headers["X-CSRF-Token"] = workspace.dataset.csrf;
    if (term) headers["X-Fee-Student-Search"] = encodeURIComponent(term);
    if (data) headers["Content-Type"] = "application/json";
    const result = await fetch(base + path, {method, headers, credentials: "same-origin", body: data && JSON.stringify(data)});
    const body = await result.json();
    if (!result.ok) throw new Error(body.error?.message || "The fee request failed.");
    return body;
}

function node(tag, content) {
    const element = document.createElement(tag);
    element.textContent = content;
    return element;
}

function showError(error) {
    byId("fee-feedback").textContent = error.message;
}

function button(label, action) {
    const control = node("button", label);
    control.type = "button";
    control.addEventListener("click", async () => {
        control.disabled = true;
        try {
            await action();
        } catch (error) {
            showError(error);
        } finally {
            control.disabled = false;
        }
    });
    return control;
}

function roomType(type) {
    if (!type) return "Bathroom type not confirmed";
    return type === "attached" ? "Attached bathroom" : "Non-attached bathroom";
}

function assessmentCard(result, year) {
    const row = warden ? result.assessment : result;
    const card = node("article", "");
    card.className = "record";
    const label = warden ? [result.full_name, result.usn].filter(Boolean).join(" · ") : "Academic year " + row.academic_year_start + "–" + (row.academic_year_start + 1);
    card.append(node("h3", label));
    if (warden) card.append(node("p", "Current confirmation · " + roomType(result.confirmed_room_type)));
    if (row) {
        card.append(node("p", roomType(row.room_type) + " at assessment · " + format(row.amount_paise) + " assessed · " +
            format(row.paid_paise) + " paid · " + format(row.balance_paise) + " outstanding"));
        if (!warden) {
            const progress = document.createElement("progress");
            progress.max = row.amount_paise;
            progress.value = row.paid_paise;
            progress.setAttribute("aria-label", "Annual fee payment progress");
            card.append(progress);
        }
        card.append(button(warden ? "Payment history" : row.balance_paise ? "Pay Hostel Fees" : "View history · Fully Paid", () => openAssessment(row, label)));
    } else if (result.confirmed_room_type) {
        card.append(button("Post annual assessment", async () => {
            if (!window.confirm("Post the annual assessment for this student?")) return;
            await request("", {method: "POST", data: {student_id: result.id, academic_year_start: Number(year)}});
            byId("fee-feedback").textContent = "Annual fee assessed for " + result.usn + ".";
            await load();
        }));
    } else {
        const help = node("a", "Confirm bathroom type in Rooms");
        help.href = "/warden/rooms" + (workspace.dataset.hostel ? "?hostel=" + encodeURIComponent(workspace.dataset.hostel) : "");
        card.append(node("p", "Select and confirm the student's bathroom type before posting their annual fee."), help);
    }
    return card;
}

async function load(append = false) {
    const version = ++listVersion;
    const params = new URLSearchParams();
    if (warden) {
        params.set("roster", "true");
        params.set("academic_year_start", filters.year);
        if (filters.status) params.set("status", filters.status);
    }
    if (append && pageCursor) params.set("cursor", pageCursor);
    const result = await request("?" + params, {term: filters.term});
    if (version !== listVersion) return;
    if (!append) byId("fee-list").replaceChildren();
    for (const row of result.data) byId("fee-list").append(assessmentCard(row, filters.year));
    if (!append && !result.data.length) byId("fee-list").append(node("p", warden ? "No students match." : "No assessments yet."));
    if (warden) {
        byId("fee-assessed").textContent = format(result.summary.amount_paise);
        byId("fee-paid").textContent = format(result.summary.paid_paise);
        byId("fee-balance").textContent = format(result.summary.balance_paise);
        byId("fee-collection").textContent = result.summary.amount_paise ? Math.round(100 * result.summary.paid_paise / result.summary.amount_paise) + "%" : "0%";
        const counts = result.summary.students;
        byId("fee-totals").textContent = counts.paid + " fully paid · " + counts.partial + " partial · " + counts.unpaid + " unpaid · " + counts.unassessed + " awaiting assessment";
    }
    pageCursor = result.page.next_cursor;
    byId("fee-more").hidden = !pageCursor;
}

async function openAssessment(row, label) {
    selected = row;
    byId("fee-detail").hidden = false;
    byId("fee-detail-title").textContent = "Payment history · " + label;
    if (!warden) {
        byId("fee-pay").hidden = row.balance_paise <= 0;
        byId("fee-amount").value = "";
        byId("fee-progress").value = 100 * row.paid_paise / row.amount_paise;
        byId("fee-balance-summary").textContent = row.balance_paise ? format(row.balance_paise) + " outstanding" : "Fully Paid";
        for (const control of document.querySelectorAll("[data-preset]")) control.disabled = Number(control.dataset.preset) > row.balance_paise;
    }
    await loadPayments();
}

async function loadPayments(append = false) {
    if (!selected) return;
    const version = ++paymentVersion;
    const suffix = append && paymentCursor ? "?cursor=" + encodeURIComponent(paymentCursor) : "";
    const result = await request("/" + selected.id + "/payments" + suffix);
    if (version !== paymentVersion) return;
    const history = byId("fee-history");
    if (!append) history.replaceChildren();
    for (const row of result.data) {
        const entry = node("p", format(row.amount_paise) + " · " + HostelUI.dateTime(row.created_at) + " · ");
        const receipt = node("a", "Download receipt");
        const scope = workspace.dataset.hostel;
        receipt.href = "/api/v1/payment-receipts/" + row.id + (scope ? "?hostel=" + encodeURIComponent(scope) : "");
        entry.append(receipt);
        history.append(entry);
    }
    if (!append && !result.data.length) history.append(node("p", "No payments recorded."));
    paymentCursor = result.page.next_cursor;
    byId("fee-history-more").hidden = !paymentCursor;
}

if (warden) {
    byId("fee-year").value = workspace.dataset.year;
    const search = event => {
        if (event) event.preventDefault();
        filters = {year: byId("fee-year").value, term: byId("fee-term").value.trim(), status: byId("fee-state").value};
        load().catch(showError);
    };
    byId("fee-search").addEventListener("submit", search);
    workspace.querySelectorAll("[data-enable]").forEach(control => { control.disabled = false; });
    search();
} else {
    for (const control of document.querySelectorAll("[data-preset]")) control.addEventListener("click", () => {
        byId("fee-amount").value = String(Number(control.dataset.preset) / 100);
    });
    byId("fee-full").addEventListener("click", () => {
        const paise = selected.balance_paise;
        byId("fee-amount").value = String(Math.floor(paise / 100)) + "." + String(paise % 100).padStart(2, "0");
    });
    byId("fee-pay").addEventListener("submit", async event => {
        event.preventDefault();
        if (submitting || !selected) return;
        const match = /^(\d{1,6})(?:\.(\d{1,2}))?$/.exec(byId("fee-amount").value.trim());
        if (!match) return showError(new Error("Enter a rupee amount with up to two decimal places."));
        const amount = Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0"));
        if (amount <= 0 || amount > selected.balance_paise) return showError(new Error("Choose a positive amount within your outstanding balance."));
        submitting = true;
        const controls = document.querySelectorAll("#fee-pay button[type=submit]");
        controls.forEach(control => { control.disabled = true; });
        byId("fee-feedback").textContent = "Opening HostelSphere Pay…";
        try {
            const method = event.submitter?.value || "demo_upi";
            const result = await request("/" + selected.id + "/orders", {method: "POST", data: {amount_paise: amount, method}});
            window.location.assign(method === "qr" ? result.data.qr_path : result.data.checkout_path);
        } catch (error) {
            showError(error);
        } finally {
            submitting = false;
            controls.forEach(control => { control.disabled = false; });
        }
    });
    load().catch(showError);
}

for (const [id, handler] of [["fee-more", load], ["fee-history-more", loadPayments]]) {
    byId(id).addEventListener("click", async event => {
        const control = event.currentTarget;
        control.disabled = true;
        try { await handler(true); } catch (error) { showError(error); }
        finally { control.disabled = false; }
    });
}
