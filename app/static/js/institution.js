(() => {
    "use strict";
    const base = {timeZone: "Asia/Kolkata", year: "numeric", month: "short", day: "2-digit"};
    const day = new Intl.DateTimeFormat("en-IN", base);
    const time = new Intl.DateTimeFormat("en-US", {
        timeZone: base.timeZone, hour: "2-digit", minute: "2-digit", hour12: true,
    });
    const isoDay = new Intl.DateTimeFormat("en-CA", {
        timeZone: base.timeZone, year: "numeric", month: "2-digit", day: "2-digit",
    });
    const dataset = document.querySelector("#scope-labels");
    const labels = dataset ? JSON.parse(dataset.textContent) : {};
    window.HostelUI = {
        date: value => day.format(new Date(value)),
        time: value => time.format(new Date(value)),
        dateTime: value => day.format(new Date(value)) + " · " + time.format(new Date(value)),
        today: () => isoDay.format(new Date()),
        scope: code => labels[code] || code,
        label: value => value.replaceAll("_", " ").replace(/^./, first => first.toUpperCase()),
        status: (value, state) => {
            const badge = document.createElement("span");
            badge.className = "status-label";
            badge.dataset.state = state;
            badge.textContent = value;
            return badge;
        },
    };
    const sidebar = document.querySelector(".dashboard-sidebar");
    const toggle = document.querySelector(".mobile-menu-toggle");
    if (sidebar && toggle) {
        sidebar.setAttribute("data-folded", "");
        toggle.addEventListener("click", () => {
            const folded = sidebar.toggleAttribute("data-folded");
            toggle.setAttribute("aria-expanded", String(!folded));
        });
    }
})();
