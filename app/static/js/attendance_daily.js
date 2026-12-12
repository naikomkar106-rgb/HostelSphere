(() => {
    "use strict";
    const root = document.querySelector("#daily-attendance");
    const field = root.querySelector("#daily-date");
    const summary = root.querySelector("#daily-summary");
    const groups = root.querySelector("#daily-groups");
    let version = 0;
    function render(data) {
        groups.replaceChildren();
        if (!field) {
            const state = data.students[0]?.status ?? "unrecorded";
            summary.textContent = {present: "Present", absent: "Absent", pending: "Attendance pending",
                unrecorded: "No attendance recorded today"}[state];
            return;
        }
        const dates = root.querySelector("#attendance-dates");
        dates.replaceChildren(...data.available_dates.map(value => {
            const option = document.createElement("option"); option.value = value; return option;
        }));
        summary.textContent = (data.department ? HostelUI.scope(data.department) + " · " : "") +
            data.total + " eligible · " + data.present + " present · " + data.absent + " absent · " +
            data.pending + " pending · " + data.unrecorded + " unrecorded · " + data.percentage + "% attendance";
        if (data.students.length) {
            const wrapper = document.createElement("div");
            wrapper.className = "table-scroll";
            wrapper.tabIndex = 0;
            wrapper.setAttribute("aria-label", "Daily student attendance");
            const table = document.createElement("table");
            const header = table.createTHead().insertRow();
            for (const label of ["Student", "USN", "Time", "Status"]) {
                const cell = document.createElement("th");
                cell.scope = "col";
                cell.textContent = label;
                header.append(cell);
            }
            const body = table.createTBody();
            for (const student of data.students) {
                const row = body.insertRow();
                for (const value of [student.full_name || "—", student.usn, student.recorded_at ? HostelUI.time(student.recorded_at) : "—"]) {
                    row.insertCell().textContent = value;
                }
                row.cells[1].className = "record-identifier";
                row.insertCell().append(HostelUI.status(HostelUI.label(student.status), student.status));
            }
            wrapper.append(table);
            groups.append(wrapper);
        }
        for (const [hostel, counts] of Object.entries(data.hostels || {})) {
            const item = document.createElement("p");
            item.textContent = HostelUI.scope(hostel) + ": " + counts.present + " present of " + counts.total +
                " eligible · " + counts.absent + " absent";
            groups.append(item);
        }
    }
    async function refresh() {
        const current = ++version;
        summary.textContent = "Loading attendance…";
        try {
            const query = field?.value ? "?day=" + encodeURIComponent(field.value) : "";
            const headers = root.dataset.hostel ? {"X-Hostel-Code": root.dataset.hostel} : {};
            const result = await fetch("/api/v1/attendance/daily" + query, {headers});
            if (!result.ok) throw new Error();
            const body = await result.json();
            if (current === version) render(body.data);
        } catch {
            if (current === version) { groups.replaceChildren(); summary.textContent = "Attendance could not be loaded. Select the date again."; }
        }
    }
    if (field) { field.value = HostelUI.today(); field.addEventListener("change", refresh); }
    window.addEventListener("attendance-update", refresh);
    refresh();
})();
