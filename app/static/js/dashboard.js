(() => {
    "use strict";
    const dashboard = document.getElementById("dashboard");
    const content = document.getElementById("dashboard-content");
    const status = document.getElementById("dashboard-status");
    const form = document.getElementById("dashboard-filter");
    const refresh = form.querySelector("button");
    const year = document.getElementById("dashboard-year");
    const money = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR"});
    const currency = paise => money.format(paise / 100);
    const date = value => HostelUI.dateTime(value);
    const element = (tag, text = "") => {
        const node = document.createElement(tag);
        node.textContent = text;
        return node;
    };

    function panel(title) {
        const section = element("section");
        section.className = "dashboard-panel";
        section.append(element("h2", title));
        content.append(section);
        return section;
    }

    function cards(section, entries) {
        const list = element("dl");
        list.className = "dashboard-values";
        for (const [label, value] of entries) {
            const card = element("div");
            card.append(element("dt", label), element("dd", value));
            list.append(card);
        }
        section.append(list);
    }

    function table(section, columns, rows, empty) {
        if (!rows.length) {
            section.append(element("p", empty));
            return;
        }
        const wrap = element("div");
        wrap.className = "dashboard-table";
        wrap.tabIndex = 0;
        const grid = element("table");
        const header = grid.createTHead().insertRow();
        for (const label of columns) {
            const th = element("th", label);
            th.scope = "col";
            header.append(th);
        }
        const body = grid.createTBody();
        for (const values of rows) {
            const row = body.insertRow();
            for (const value of values) row.append(element("td", value));
        }
        wrap.append(grid);
        section.append(wrap);
    }

    function render(data) {
        content.replaceChildren();
        const metrics = data.metrics;
        const student = data.role === "student";
        const hod = data.role === "hod";
        if (data.accounts) {
            const counts = data.accounts;
            cards(panel("User accounts"), [["Total users", counts.total], ["Students", counts.student],
                ["Wardens", counts.warden], ["Principals", counts.principal], ["HODs", counts.hod],
                ["Administrators", counts.admin], ["Active", counts.active], ["Inactive", counts.inactive]]);
        }
        if (student) {
            const profile = panel("Room and allocation");
            const identity = element("p", (data.profile.full_name || "Student") + " · " + data.profile.usn);
            identity.dataset.dashboardPrivate = "";
            profile.append(identity);
            if (data.room) {
                const room = data.room;
                cards(profile, [["Room", room.room_number],
                    ["Bathroom", room.room_type === "attached" ? "Attached" : "Non-attached"],
                    ["Occupancy", room.occupied + " of " + room.capacity], ["Available beds", room.available_beds]]);
            } else {
                profile.append(element("p", "You have no allocated room."));
            }
            profile.append(element("p", "Room preference: " + (data.profile.preferred_room_type?.replace("_", " ") || "Not set") +
                " · " + (data.profile.confirmed_room_type ? "Bathroom type confirmed" : "Awaiting confirmation")));
            cards(panel("My attendance"), [["Effective present records", metrics.present_records]]);
        } else {
            cards(panel(["principal", "admin"].includes(data.role) ? "Campus overview" : "Student overview"),
                [["Active students", metrics.students], ["Allocated students", metrics.allocated], ["Unallocated students", metrics.unallocated]]);
            const allocation = panel(hod ? "Department room allocations" : "Hostel occupancy");
            if (!hod) {
                cards(allocation, [["Configured rooms", metrics.configured_rooms], ["Unconfigured rooms", metrics.unconfigured_rooms],
                    ["Total capacity", metrics.capacity], ["Occupied beds", metrics.occupied], ["Available beds", metrics.available_beds]]);
            }
            const columns = ["Hostel", "Active students", "Allocated", "Unallocated"];
            if (!hod) columns.push("Configured", "Capacity", "Occupied", "Available");
            table(allocation, columns, data.occupancy.map(row => {
                const values = [HostelUI.scope(row.hostel_code), row.students, row.allocated, row.unallocated];
                if (!hod) values.push(row.configured_rooms, row.capacity, row.occupied, row.available_beds);
                return values;
            }), "No hostel students are in scope.");
            if (!hod) table(panel("Attendance by session"), ["Hostel", "Session", "Opened", "Status", "Present", "Pending / absent"],
                data.attendance.map(row => [HostelUI.scope(row.hostel_code), "#" + row.session_id, date(row.opened_at),
                    row.active ? "Open" : "Closed", row.present, row.active ? row.pending + " pending" : row.absent + " absent"]), "No attendance session is available.");
            if (!hod) cards(panel("Visitors"), [["Active visitors", metrics.active_visitors], ["Recorded visits", metrics.recorded_visits]]);
        }
        if (data.departments) table(panel("Department overview"), ["Department", "Active hostel students"],
            Object.entries(data.departments).map(([code, total]) => [HostelUI.scope(code), total]), "No student departments yet.");
        cards(panel("Complaints"), [["Active", metrics.submitted + metrics.acknowledged + metrics.in_progress + metrics.reopened],
            ["Submitted", metrics.submitted], ["Acknowledged", metrics.acknowledged],
            ["In progress", metrics.in_progress], ["Resolved", metrics.resolved], ["Reopened", metrics.reopened]]);
        const fees = panel("Hostel fees · " + data.academic_year_start + "–" + (data.academic_year_start + 1));
        if (!data.fees.assessment_count) fees.append(element("p", "No fee assessments for this academic year."));
        cards(fees, [["Assessed", currency(data.fees.assessed_paise)], ["Paid", currency(data.fees.paid_paise)],
            ["Outstanding", currency(data.fees.outstanding_paise)]]);
        if (data.notices) {
            table(panel(student ? "Latest published notices" : "Recent notices"), ["Title", "Language", "Status", "Published"],
                data.notices.map(row => [row.title, {en: "English", hi: "Hindi", mr: "Marathi", kn: "Kannada"}[row.language],
                    row.withdrawn_at ? "Withdrawn" : row.published_at ? "Published" : "Draft",
                    row.published_at ? date(row.published_at) : "—"]), "No notices to show.");
        }
    }

    async function load() {
        content.setAttribute("aria-busy", "true");
        status.textContent = "Loading dashboard…";
        refresh.disabled = true;
        const query = year.value ? "?" + new URLSearchParams({academic_year_start: year.value}) : "";
        try {
            const response = await fetch("/api/v1/dashboard" + query, {credentials: "same-origin"});
            if (!response.ok) throw new Error();
            const {data} = await response.json();
            if (data.role !== dashboard.dataset.role) throw new Error();
            render(data);
            year.value = data.academic_year_start;
            status.textContent = "Updated " + date(data.as_of);
        } catch {
            status.textContent = "Dashboard data could not be loaded. Try refreshing.";
        } finally {
            refresh.disabled = false;
            content.setAttribute("aria-busy", "false");
        }
    }

    form.addEventListener("submit", event => {
        event.preventDefault();
        load();
    });
    const yearForm = document.querySelector("#year-change");
    const yearStatus = document.querySelector("#active-years");
    function showYears(data) {
        yearStatus.textContent = Object.entries(data).map(([hostel, start]) =>
            HostelUI.scope(hostel) + " · " + start + "–" + (start + 1)).join(" / ") || "No hostel in this scope.";
    }
    fetch("/api/v1/academic-year").then(response => {
        if (!response.ok) throw new Error();
        return response.json();
    }).then(body => showYears(body.data)).catch(() => { yearStatus.textContent = "Academic year unavailable."; });
    yearForm?.addEventListener("submit", async event => {
        event.preventDefault();
        if (!window.confirm("Change the active year? Historical hostel records will stay as they are.")) return;
        const control = yearForm.querySelector("button");
        control.disabled = true;
        try {
            const response = await fetch("/api/v1/academic-year", {method: "PUT",
                headers: {"Content-Type": "application/json", "X-CSRF-Token": dashboard.dataset.csrf},
                body: JSON.stringify({academic_year_start: Number(document.querySelector("#year-start").value)})});
            const body = await response.json();
            if (!response.ok) throw new Error(body.error?.message || "The year was not changed.");
            showYears(body.data); year.value = ""; load();
        } catch (error) { yearStatus.textContent = error.message; }
        finally { control.disabled = false; }
    });
    load();
})();
