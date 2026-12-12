(() => {
    "use strict";
    const root = document.querySelector("#checkout");
    const main = document.querySelector("#pay-start");
    const confirmPanel = document.querySelector("#pay-confirmation");
    const resultPanel = document.querySelector("#pay-result");
    const feedback = document.querySelector("#pay-feedback");
    const now = document.querySelector("#pay-now");
    const currency = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR"});
    const money = value => currency.format(value / 100);
    const endpoint = "/api/v1/payment-orders/" + root.dataset.reference;
    let timer, busy = false, polling = false, finished = false;

    function element(tag, value, className) {
        const node = document.createElement(tag);
        node.textContent = value;
        if (className) node.className = className;
        return node;
    }

    function link(label, path) {
        const node = element("a", label, "action-link");
        node.href = path;
        return node;
    }

    function render(data) {
        if (data.status === "pending" || data.status === "processing") return;
        finished = true;
        clearTimeout(timer);
        main.hidden = true;
        confirmPanel.hidden = true;
        resultPanel.hidden = false;
        feedback.textContent = "";
        const success = data.status === "successful";
        const title = {successful: "Payment Successful", failed: "Payment Failed",
            expired: "Payment Expired", cancelled: "Payment Cancelled"}[data.status];
        resultPanel.replaceChildren(element("span", success ? "✓" : "!", success ? "result-check" : "result-error"),
            element("h1", title), element("p", money(data.amount_paise), "pay-amount"));
        if (success) {
            const entry = data.receipt;
            const details = document.createElement("dl");
            for (const [label, value] of Object.entries({
                Student: entry.student, USN: entry.usn, Hostel: entry.hostel, "Academic year": entry.year,
                Transaction: entry.transaction, "Date and time (IST)": entry.date + " · " + entry.time,
                Method: entry.method, "Remaining fee": money(data.balance_paise),
            })) details.append(element("dt", label), element("dd", value));
            resultPanel.append(link("Download Receipt", "/api/v1/payment-receipts/" + data.payment_id),
                link("Done", "/fees"), details);
        } else {
            const reason = data.failure_code === "BALANCE_CHANGED" ? "Your balance changed. Select a new amount."
                : data.failure_code === "DEMO_DECLINED" ? "The sandbox declined this transaction." : "";
            if (reason) resultPanel.append(element("p", reason));
            resultPanel.append(element("p", "This order did not change your fee balance."),
                link("Retry Payment", "/fees"), link("Back to Fees", "/fees"));
        }
    }

    async function request(action) {
        const options = action ? {method: "POST", headers: {"Content-Type": "application/json",
            "X-CSRF-Token": root.dataset.csrf}, body: JSON.stringify({action})} : {};
        const response = await fetch(endpoint + (action ? "/actions" : ""), {...options, cache: "no-store"});
        const body = await response.json();
        if (!response.ok) throw Object.assign(new Error(response.status === 401 ? "Sign in again to resume this order."
            : body.error?.message || "The checkout could not be verified."), {status: response.status});
        return body.data;
    }

    async function poll() {
        if (finished || document.hidden || busy || polling) return;
        polling = true;
        try {
            const seconds = Math.max(0, Math.ceil((Date.parse(root.dataset.expires) - Date.now()) / 1000));
            document.querySelector("#pay-expiry").textContent = "Checkout time remaining: " +
                Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
            render(await request(seconds ? undefined : "expire"));
            if (!finished) feedback.textContent = "";
        } catch (error) {
            if (error.status === 401) {
                finished = true;
                feedback.replaceChildren(link("Sign in to resume checkout", "/login?next=" +
                    encodeURIComponent("/pay/checkout/" + root.dataset.reference)));
            } else feedback.textContent = error.message + " Checking again shortly.";
        } finally {
            polling = false;
            if (!finished && !document.hidden && !busy) timer = setTimeout(poll, 2500);
        }
    }

    now?.addEventListener("click", () => { main.hidden = true; confirmPanel.hidden = false; });
    root.addEventListener("click", async event => {
        const action = event.target.dataset.action;
        if (!action || finished || busy) return;
        if (action === "back") { confirmPanel.hidden = true; main.hidden = false; return; }
        if (action === "cancel" && !window.confirm("Cancel this simulated checkout?")) return;
        busy = true;
        clearTimeout(timer);
        const controls = Array.from(root.querySelectorAll("button"));
        controls.forEach(button => { button.disabled = true; });
        feedback.textContent = "Processing simulated payment…";
        feedback.classList.add("processing");
        try { render(await request(action)); }
        catch (error) { feedback.textContent = error.message; }
        finally {
            busy = false;
            feedback.classList.remove("processing");
            controls.forEach(button => { button.disabled = false; });
            if (!finished) timer = setTimeout(poll, 2500);
        }
    });
    document.addEventListener("visibilitychange", () => { clearTimeout(timer); if (!document.hidden) poll(); });
    window.addEventListener("pagehide", () => clearTimeout(timer));
    root.querySelectorAll("button").forEach(button => { button.disabled = false; });
    poll();
})();
