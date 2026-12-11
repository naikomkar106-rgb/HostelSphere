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

    function populate(row) {
        selected = row;
        byId("selected-account").textContent = "Account " + row.id;
        const elements = edit.elements;
        for (const key of ["full_name", "email", "role", "hostel_code", "department_code"]) {
            elements[key].value = row[key] ?? "";
        }
        elements.identifier.value = row.usn || row.staff_id;
        elements.is_active.checked = row.is_active;
        scopes(edit, row.role);
        editor.hidden = false;
        byId("edit-feedback").textContent = "";
        elements.full_name.focus();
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
                const item = document.createElement("li");
                const button = document.createElement("button");
                button.type = "button";
                button.textContent = [row.full_name || "Name unavailable", row.usn || row.staff_id,
                    row.email, row.role, row.hostel_code, row.department_code, row.is_active ? "Active" : "Inactive"]
                    .filter(Boolean).join(" · ");
                button.addEventListener("click", () => populate(row));
                item.append(button);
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
    filters.addEventListener("submit", event => { event.preventDefault(); listAccounts(); });
    more.addEventListener("click", () => listAccounts(true));
    edit.elements.role.addEventListener("change", () => scopes(edit, edit.elements.role.value));
    bind(edit, "edit-feedback", async body => {
        for (const key of ["email", "full_name", "hostel_code", "department_code"]) body[key] ||= null;
        body.is_active = edit.elements.is_active.checked;
        const changes = Object.fromEntries(Object.entries(body).filter(([key, value]) =>
            value !== (key === "identifier" ? selected.usn || selected.staff_id : selected[key])));
        if (!Object.keys(changes).length) return "No changes to save.";
        const result = await request(accountUrl + "/" + selected.id, "PATCH", changes);
        await listAccounts();
        populate(result.data);
        return "Account updated.";
    });
    bind(byId("reset-account"), "edit-feedback", async body => {
        await request(accountUrl + "/" + selected.id + "/password", "PUT", body);
        return "Password reset. Previous sessions have been revoked.";
    });
    listAccounts();
})();
