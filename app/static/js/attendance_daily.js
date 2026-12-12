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
        for (const [label, rows] of Object.entries({
            "Present students": data.students.filter(row => row.status === "present"),
            "Absent students": data.students.filter(row => row.status === "absent"),
            "Pending or unrecorded": data.students.filter(row => ["pending","unrecorded"].includes(row.status)),
        })) {
            if (!rows.length) continue;
            const heading = document.createElement("h3"); heading.textContent = label;
            const list = document.createElement("ul");
            for (const student of rows) {
                const item = document.createElement("li");
                item.textContent = [student.full_name || "Student", student.usn,
                    student.recorded_at && HostelUI.time(student.recorded_at)].filter(Boolean).join(" · ");
                list.append(item);
            }
            groups.append(heading, list);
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
