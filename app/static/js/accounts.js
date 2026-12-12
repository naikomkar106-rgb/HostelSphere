(() => {
    "use strict";
    const workspace = document.getElementById("account-workspace");
    const byId = id => document.getElementById(id);
    const fields = form => Object.fromEntries(new FormData(form));
    const accountUrl = "/api/v1/accounts";
    const registration = byId("registration-form");
    const filters = byId("account-filter");
    const editor = byId("account-editor");
    const edit = byId("edit-account");
    const more = byId("more-accounts");
    let selected, next, criteria, term, requestNumber = 0;

    async function request(url, method = "GET", body, search = "") {
        const response = await fetch(url, {
            method, credentials: "same-origin",
            headers: body ? {"Content-Type": "application/json", "X-CSRF-Token": workspace.dataset.csrf}
                : (search ? {"X-Account-Search": encodeURIComponent(search)} : {}),
            body: body ? JSON.stringify(body) : undefined,
        });
        if (response.status === 204) return null;
        const payload = await response.json();
        if (!response.ok) throw new Error(payload.error?.message || "The account request failed.");
        return payload;
    }

    function bind(form, feedback, handler) {
        if (!form) return;
        const button = form.querySelector("button[type=submit]");
        form.addEventListener("submit", async event => {
            event.preventDefault();
            button.disabled = true;
            byId(feedback).textContent = "Saving…";
            try {
                byId(feedback).textContent = await handler(fields(form));
            } catch (error) {
                byId(feedback).textContent = error.message;
            } finally {
                for (const input of form.querySelectorAll("input[type=password]")) input.value = "";
                button.disabled = false;
            }
        });
        button.disabled = false;
    }

    function scopes(form, role) {
        for (const [name, roles] of Object.entries({hostel_code: ["student", "warden"], department_code: ["student", "hod"]})) {
            const field = form.elements.namedItem(name);
            if (!field) continue;
            field.disabled = !roles.includes(role);
            field.required = !field.disabled;
            if (field.disabled) field.value = "";
        }
    }

    bind(byId("password-form"), "password-feedback", async body => {
        await request("/api/v1/auth/password", "PUT", body);
        window.location.assign("/login");
        return "Password changed.";
    });

    if (registration) {
        const updateScopes = () => scopes(registration, registration.elements.role.value);
        registration.elements.role.addEventListener("change", updateScopes);
        updateScopes();
        bind(registration, "registration-feedback", async body => {
            await request(accountUrl, "POST", body);
            registration.reset();
            updateScopes();
            if (filters) await listAccounts();
            return "Account registered.";
        });
    }

    function fillEdit(row) {
        const elements = edit.elements;
        for (const key of ["full_name", "email", "role", "hostel_code", "department_code"]) {
            elements[key].value = row[key] ?? "";
        }
        elements.identifier.value = row.usn || row.staff_id;
        scopes(edit, row.role);
        byId("edit-dialog-feedback").textContent = "";
    }

    function populate(row) {
        selected = row;
        const description = [row.full_name || "Name unavailable", row.usn || row.staff_id, row.role].join(" · ");
        byId("selected-account").textContent = description + (row.is_active ? " · Active" : " · Inactive");
        byId("edit-target").textContent = byId("reset-target").textContent = description;
        byId("toggle-status").textContent = row.is_active ? "Deactivate Account" : "Activate Account";
        fillEdit(row);
        editor.hidden = false;
        byId("edit-feedback").textContent = "";
        byId("show-edit").focus();
    }

    async function listAccounts(append = false) {
        const feedback = byId("listing-feedback");
        const call = ++requestNumber;
        if (!append) {
            const {search, ...filterValues} = fields(filters);
            term = search.trim();
            criteria = Object.entries(filterValues).filter(([, value]) => value.trim());
            next = null;
            byId("account-list").replaceChildren();
            editor.hidden = true;
        }
        more.hidden = true;
        feedback.textContent = "Loading…";
        try {
            const parameters = new URLSearchParams(criteria);
            if (next !== null) parameters.set("after", next);
            const result = await request(accountUrl + "?" + parameters, "GET", undefined, term);
            if (call !== requestNumber) return;
            for (const row of result.data) {
                const item = document.createElement("tr");
                const identity = document.createElement("td");
                const button = document.createElement("button");
                button.type = "button";
                button.className = "secondary";
                button.textContent = [row.full_name || "Name unavailable", row.usn || row.staff_id].filter(Boolean).join(" · ");
                button.addEventListener("click", () => populate(row));
                identity.append(button);
                const role = document.createElement("td");
                role.textContent = row.role === "hod" ? "HOD" : HostelUI.label(row.role);
                const scope = document.createElement("td");
                scope.textContent = [HostelUI.scope(row.hostel_code), HostelUI.scope(row.department_code)].filter(Boolean).join(" · ") || "Campus";
                const state = document.createElement("td");
                state.append(HostelUI.status(row.is_active ? "Active" : "Inactive", row.is_active ? "active" : "inactive"));
                item.append(identity, role, scope, state);
                byId("account-list").append(item);
            }
            next = result.page.next_after;
            more.hidden = next === null;
            feedback.textContent = result.data.length ? "" : "No accounts match.";
        } catch (error) {
            if (call === requestNumber) feedback.textContent = error.message;
        }
    }

    if (!filters) return;
    let searchTimer;
    filters.addEventListener("submit", event => { event.preventDefault(); clearTimeout(searchTimer); listAccounts(); });
    byId("account-search").addEventListener("input", () => { clearTimeout(searchTimer); requestNumber++; searchTimer = setTimeout(listAccounts, 280); });
    filters.addEventListener("change", event => { if (event.target.tagName === "SELECT") listAccounts(); });
    const editDialog = byId("edit-dialog");
    byId("show-edit").addEventListener("click", async event => {
        const id = selected.id;
        const button = event.currentTarget;
        const feedback = byId("edit-feedback");
        button.disabled = true;
        feedback.textContent = "Loading account…";
        try {
            // Unfiltered account pages are ordered by ID. Verify the exact row.
            const result = await request(accountUrl + "?after=" + (id - 1) + "&limit=1");
            if (selected.id !== id || editor.hidden) return;
            const row = result.data[0];
            if (row?.id !== id) throw new Error("Account is no longer available.");
            populate(row);
            editDialog.showModal();
        } catch (error) {
            if (selected.id === id) feedback.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });
    editDialog.addEventListener("close", () => {
        if (selected) fillEdit(selected);
    });
    byId("show-reset").addEventListener("click", () => byId("reset-dialog").showModal());
    document.querySelectorAll("[data-close]").forEach(button => button.addEventListener("click", () => byId(button.dataset.close).close()));
    byId("reset-dialog").addEventListener("close", () => byId("reset-account").reset());
    byId("toggle-status").addEventListener("click", async event => {
        const control = event.currentTarget;
        if (!selected || !window.confirm(control.textContent + " for " + (selected.usn || selected.staff_id) + "?")) return;
        control.disabled = true;
        try {
            const updated = await request(accountUrl + "/" + selected.id, "PATCH", {is_active: !selected.is_active});
            await listAccounts(); populate(updated.data); byId("edit-feedback").textContent = "Account updated.";
        } catch (error) { byId("edit-feedback").textContent = error.message; }
        finally { control.disabled = false; }
    });
    more.addEventListener("click", () => listAccounts(true));
    edit.elements.role.addEventListener("change", () => scopes(edit, edit.elements.role.value));
    bind(edit, "edit-dialog-feedback", async body => {
        for (const key of ["email", "full_name", "hostel_code", "department_code"]) body[key] ||= null;
        const changes = Object.fromEntries(Object.entries(body).filter(([key, value]) =>
            value !== (key === "identifier" ? selected.usn || selected.staff_id : selected[key])));
        if (!Object.keys(changes).length) return "No changes to save.";
        const result = await request(accountUrl + "/" + selected.id, "PATCH", changes);
        selected = result.data;
        editDialog.close();
        await listAccounts();
        populate(result.data);
        byId("edit-feedback").textContent = "Account updated.";
        return "";
    });
    bind(byId("reset-account"), "reset-dialog-feedback", async body => {
        await request(accountUrl + "/" + selected.id + "/password", "PUT", body);
        byId("reset-dialog").close();
        byId("edit-feedback").textContent = "Password reset. Previous sessions have been revoked.";
        return "";
    });
    listAccounts();
})();
