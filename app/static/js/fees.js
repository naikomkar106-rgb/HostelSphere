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
let intent = null;
let intentVersion = 0;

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
    const label = warden ? [result.full_name, result.usn].filter(Boolean).join(" · ") : "Academic year starting " + row.academic_year_start;
    card.append(node("h3", label));
    if (warden) card.append(node("p", "Current confirmation · " + roomType(result.confirmed_room_type)));
    if (row) {
        card.append(node("p", roomType(row.room_type) + " at assessment · " + format(row.amount_paise) + " assessed · " +
            format(row.paid_paise) + " paid · " + format(row.balance_paise) + " outstanding"));
        card.append(button(warden ? "Payment history" : "Payment details", () => openAssessment(row, label)));
    } else if (result.confirmed_room_type) {
        card.append(button("Post annual assessment", async () => {
            await request("", {method: "POST", data: {student_id: result.id, academic_year_start: Number(year)}});
            byId("fee-feedback").textContent = "Annual fee assessed for " + result.usn + ".";
            await load();
        }));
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
        byId("fee-receipt").textContent = "";
        clearIntent();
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
    for (const row of result.data) history.append(node("p", "Simulated receipt · " + format(row.amount_paise) + " · " +
        new Date(row.created_at).toLocaleString() + " · " + row.simulation_ref));
    if (!append && !result.data.length) history.append(node("p", "No payments recorded."));
    paymentCursor = result.page.next_cursor;
    byId("fee-history-more").hidden = !paymentCursor;
}

function clearIntent() {
    intentVersion++;
    intent = null;
    byId("fee-simulation").hidden = true;
    byId("fee-qr").removeAttribute("src");
}

if (warden) {
    byId("fee-year").value = String(new Date().getFullYear());
    const search = event => {
        if (event) event.preventDefault();
        filters = {year: byId("fee-year").value, term: byId("fee-term").value.trim(), status: byId("fee-state").value};
        load().catch(showError);
    };
    byId("fee-search").addEventListener("submit", search);
    workspace.querySelectorAll("[data-enable]").forEach(control => { control.disabled = false; });
    search();
} else {
    byId("fee-full").addEventListener("click", () => {
        const paise = selected.balance_paise;
        byId("fee-amount").value = String(Math.floor(paise / 100)) + "." + String(paise % 100).padStart(2, "0");
        clearIntent();
    });
    byId("fee-amount").addEventListener("input", clearIntent);
    byId("fee-pay").addEventListener("submit", async event => {
        event.preventDefault();
        const match = /^(\d{1,6})(?:\.(\d{1,2}))?$/.exec(byId("fee-amount").value.trim());
        if (!match) return showError(new Error("Enter a rupee amount with up to two decimal places."));
        const amount = Number(match[1]) * 100 + Number((match[2] || "").padEnd(2, "0"));
        clearIntent();
        const version = intentVersion;
        try {
            const result = await request("/" + selected.id + "/payment-intents", {method: "POST", data: {amount_paise: amount}});
            if (version !== intentVersion) return;
            intent = result.data;
            byId("fee-intent-description").textContent = format(intent.amount_paise) + " · Expires " + new Date(intent.expires_at).toLocaleTimeString();
            byId("fee-qr").src = intent.qr_image;
            byId("fee-simulation").hidden = false;
            byId("fee-feedback").textContent = "";
        } catch (error) {
            if (version === intentVersion) showError(error);
        }
    });
    byId("fee-confirm").addEventListener("click", async event => {
        if (!intent || !selected) return;
        const control = event.currentTarget;
        const assessment = selected;
        const version = intentVersion;
        control.disabled = true;
        try {
            const result = await request("/" + assessment.id + "/payments", {method: "POST",
                data: {simulation_token: intent.simulation_token, confirm: true}});
            if (version !== intentVersion) return;
            clearIntent();
            byId("fee-receipt").textContent = "Simulated payment recorded · " + format(result.data.amount_paise) + " · " + result.data.simulation_ref;
            byId("fee-amount").value = "";
            const refresh = request("?academic_year_start=" + assessment.academic_year_start).then(page => {
                if (selected !== assessment) return;
                const current = page.data.find(row => row.id === assessment.id);
                if (current) {
                    selected = current;
                    byId("fee-pay").hidden = current.balance_paise <= 0;
                }
            });
            await Promise.all([refresh, load(), loadPayments()]);
        } catch (error) {
            showError(error);
        } finally {
            control.disabled = false;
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
