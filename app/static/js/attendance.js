"use strict";

const main = document.querySelector(".records-workspace");
const warden = main.dataset.role === "warden";
const base = "/api/v1/attendance";
const byId = (id) => document.getElementById(id);
const feedback = byId("attendance-feedback");
const sessionSelect = byId("session-select");
const historyList = byId("attendance-history");
const moreHistory = byId("more-history");
let sessions = [];
let historyCursor = null;
let historyVersion = 0;
let qrExpires = 0;
let nextQR = 0;
let qrRequest = false;
let rosterBusy = false;
let nextRoster = 0;
let camera = null;
let cameraVersion = 0;

async function request(path, method = "GET", payload) {
    const options = {method, credentials: "same-origin"};
    if (method !== "GET") options.headers = {"X-CSRF-Token": main.dataset.csrf};
    if (payload !== undefined) {
        options.headers["Content-Type"] = "application/json";
        options.body = JSON.stringify(payload);
    }
    if (main.dataset.hostel) (options.headers ||= {})["X-Hostel-Code"] = main.dataset.hostel;
    const result = await fetch(base + path, options);
    const body = await result.json();
    if (!result.ok) throw new Error(body.error?.message || "Attendance request failed.");
    return body;
}

function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
}

function stamp(value) {
    return new Date(value).toLocaleString();
}

function selected() {
    return sessions.find((item) => String(item.id) === sessionSelect?.value);
}

function isOpen(item) {
    return item && !item.closed_at && Date.now() < Date.parse(item.closes_at);
}

function showError(error) {
    feedback.textContent = error.message;
}

function clearQR() {
    if (!warden) return;
    const image = byId("attendance-qr");
    image.hidden = true;
    image.removeAttribute("src");
    byId("qr-manual").hidden = true;
    byId("qr-text").textContent = "";
}

function onSessionChanged() {
    stopCamera();
    qrExpires = 0;
    nextQR = 0;
    nextRoster = 0;
    if (warden) {
        clearQR();
        byId("password-output").hidden = true;
        byId("password-output").textContent = "";
        byId("fallback-password").value = "";
        byId("attendance-roster").replaceChildren();
        byId("fallback-student").replaceChildren();
        byId("present-count").textContent = "—";
        byId("absent-count").textContent = "—";
    }
    tick();
}

async function loadSessions(preferred = sessionSelect?.value) {
    const data = (await request("/sessions?limit=100")).data;
    sessions = data;
    sessionSelect.replaceChildren();
    if (!data.length) {
        const empty = element("option", "No attendance sessions");
        empty.value = "";
        sessionSelect.append(empty);
    }
    for (const item of data) {
        const option = element("option", "#" + item.id + " · " + stamp(item.opened_at) + (isOpen(item) ? " · Active" : " · Closed"));
        option.value = item.id;
        sessionSelect.append(option);
    }
    if (data.some(item => String(item.id) === String(preferred))) sessionSelect.value = preferred;
    else if (data.some(isOpen)) sessionSelect.value = data.find(isOpen).id;
    sessionSelect.disabled = !data.length;
    onSessionChanged();
}

async function refreshQR(item) {
    qrRequest = true;
    nextQR = Date.now() + 60_000;
    try {
        const data = (await request("/sessions/" + item.id + "/qr-token", "POST")).data;
        if (selected()?.id !== item.id || !isOpen(item)) return;
        byId("attendance-qr").src = data.qr_image;
        byId("attendance-qr").hidden = false;
        byId("qr-manual").hidden = false;
        byId("qr-text").textContent = data.qr_token;
        qrExpires = Date.parse(data.expires_at);
        nextQR = qrExpires;
    } catch (error) {
        if (selected()?.id === item.id) byId("qr-countdown").textContent = error.message;
    } finally {
        qrRequest = false;
    }
}

async function refreshRoster(item) {
    rosterBusy = true;
    nextRoster = Date.now() + 5000;
    try {
        const result = await request("/records?roster=true&limit=1&session_id=" + item.id);
        if (selected()?.id !== item.id) return;
        byId("present-count").textContent = result.summary.present;
        byId("absent-count").textContent = result.summary.absent;
        const students = result.roster;
        const roster = byId("attendance-roster");
        roster.replaceChildren(...students.map(student => {
            const row = document.createElement("tr");
            row.append(element("td", student.usn), element("td", student.full_name || "—"),
                element("td", student.present ? "Present" : "Absent"));
            return row;
        }));
        const picker = byId("fallback-student");
        const prior = picker.value;
        picker.replaceChildren(...students.filter(row => !row.present).map(row => {
            const option = element("option", (row.full_name ? row.full_name + " · " : "") + row.usn);
            option.value = row.student_id;
            return option;
        }));
        if ([...picker.options].some(option => option.value === prior)) picker.value = prior;
    } catch (error) {
        if (selected()?.id === item.id) showError(error);
    } finally {
        rosterBusy = false;
    }
}

function tick() {
    const item = selected();
    const active = isOpen(item);
    const now = Date.now();
    byId("session-countdown").textContent = active ? "Session closes in " +
        Math.ceil((Date.parse(item.closes_at) - now) / 1000) + " seconds." : "No active session selected.";
    if (warden) {
        byId("close-session").disabled = !active;
        byId("generate-password").disabled = !active;
        byId("fallback-student").disabled = !active || !byId("fallback-student").options.length;
        byId("mark-password").disabled = byId("fallback-student").disabled;
        if (!active) {
            clearQR();
            byId("qr-countdown").textContent = "";
            byId("password-output").hidden = true;
            byId("password-output").textContent = "";
        } else {
            if (qrExpires && qrExpires <= now) {
                qrExpires = 0;
                clearQR();
            }
            if (qrExpires) byId("qr-countdown").textContent = "QR refresh in " + Math.ceil((qrExpires - now) / 1000) + " seconds.";
            if (!qrRequest && now >= nextQR) refreshQR(item);
        }
        if (item && !rosterBusy && now >= nextRoster) refreshRoster(item);
    } else {
        byId("scan-qr").disabled = !active;
        byId("submit-location").disabled = !active;
        if (!active && !byId("stop-scan").hidden) stopCamera();
    }
}

function stopCamera() {
    cameraVersion++;
    if (camera) for (const track of camera.getTracks()) track.stop();
    camera = null;
    const video = byId("attendance-camera");
    if (video) {
        video.srcObject = null;
        video.hidden = true;
        byId("stop-scan").hidden = true;
    }
}

function historyRow(item) {
    const card = element("article", "");
    card.className = "record";
    card.append(element("p", "Session #" + item.session_id + " · " + stamp(item.recorded_at)
        + " · " + (item.method === "qr_gps" ? "QR and GPS" : "Supervised password")
        + " · " + (item.effective_state === "void" ? "Voided" : "Recorded")));
    if (warden) {
        card.append(element("p", [item.full_name, item.usn].filter(Boolean).join(" · ") || "Student #" + item.student_id));
        for (const audit of item.corrections) card.append(element("p", audit.effect + " · " + stamp(audit.created_at) + " · " + audit.reason));
        const form = document.createElement("form");
        form.method = "post";
        const label = element("label", "Correction reason");
        const reason = document.createElement("input");
        reason.required = true;
        reason.maxLength = 4000;
        label.append(reason);
        const voided = item.effective_state === "void";
        const action = element("button", voided ? "Reinstate attendance" : "Void attendance");
        action.type = "submit";
        form.append(label, action);
        form.addEventListener("submit", async (event) => {
            event.preventDefault();
            action.disabled = true;
            try {
                await request("/records/" + item.id + "/corrections", "POST",
                    {effect: voided ? "reinstate" : "void", reason: reason.value.trim()});
                feedback.textContent = "Attendance correction recorded.";
                nextRoster = 0;
                await loadHistory();
            } catch (error) {
                showError(error);
            } finally {
                action.disabled = false;
            }
        });
        card.append(form);
    }
    return card;
}

async function loadHistory(append = false) {
    const requestId = ++historyVersion;
    const params = new URLSearchParams();
    if (append && historyCursor) params.set("cursor", historyCursor);
    moreHistory.disabled = true;
    try {
        const result = await request("/records?" + params);
        if (requestId !== historyVersion) return;
        if (!append) historyList.replaceChildren();
        historyList.append(...result.data.map(historyRow));
        if (!append && !result.data.length) historyList.append(element("p", "No attendance records."));
        historyCursor = result.page.next_cursor;
        moreHistory.hidden = !historyCursor;
    } catch (error) {
        if (requestId === historyVersion) showError(error);
    } finally {
        if (requestId === historyVersion) moreHistory.disabled = false;
    }
}

if (sessionSelect) {
    sessionSelect.addEventListener("change", onSessionChanged);
    byId("refresh-sessions").addEventListener("click", () => loadSessions().catch(showError));
    loadSessions().catch(showError);
    window.setInterval(tick, 1000);
}

if (warden) {
    byId("session-form").addEventListener("submit", async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const fields = new FormData(form);
        const payload = {duration_minutes: Number(fields.get("duration_minutes")), geofence_radius_m: Number(fields.get("geofence_radius_m"))};
        for (const name of ["latitude", "longitude"]) {
            if (fields.get(name) !== "") payload[name] = Number(fields.get(name));
        }
        try {
            const result = await request("/sessions", "POST", payload);
            feedback.textContent = "Attendance session started.";
            await loadSessions(result.data.id);
        } catch (error) {
            showError(error);
        }
    });
    byId("close-session").addEventListener("click", async () => {
        const item = selected();
        if (!isOpen(item)) return;
        try {
            await request("/sessions", "POST", {action: "close", session_id: item.id});
            feedback.textContent = "Attendance session closed.";
            await loadSessions(item.id);
        } catch (error) {
            showError(error);
        }
    });
    byId("generate-password").addEventListener("click", async () => {
        const item = selected();
        if (!isOpen(item)) return;
        try {
            const result = await request("/sessions/" + item.id + "/qr-token?credential=password", "POST");
            if (selected()?.id !== item.id || !isOpen(item)) return;
            byId("password-output").textContent = result.data.attendance_password;
            byId("password-output").hidden = false;
        } catch (error) {
            showError(error);
        }
    });
    byId("password-form").addEventListener("submit", async (event) => {
        event.preventDefault();
        const item = selected();
        if (!isOpen(item) || !byId("fallback-student").value) return;
        try {
            await request("/sessions/" + item.id + "/check-ins/password", "POST", {
                student_id: Number(byId("fallback-student").value),
                attendance_password: byId("fallback-password").value,
            });
            feedback.textContent = "Supervised check-in recorded.";
            nextRoster = 0;
            await loadHistory();
        } catch (error) {
            showError(error);
        } finally {
            byId("fallback-password").value = "";
        }
    });
} else if (sessionSelect) {
    byId("scan-qr").addEventListener("click", async () => {
        if (!("BarcodeDetector" in window) || !navigator.mediaDevices?.getUserMedia) {
            feedback.textContent = "Camera scanning is unavailable in this browser. Enter the QR text or ask your warden.";
            return;
        }
        stopCamera();
        const version = cameraVersion;
        byId("stop-scan").hidden = false;
        try {
            const detector = new BarcodeDetector({formats: ["qr_code"]});
            const stream = await navigator.mediaDevices.getUserMedia({video: {facingMode: {ideal: "environment"}}, audio: false});
            if (version !== cameraVersion) {
                stream.getTracks().forEach(track => track.stop());
                return;
            }
            camera = stream;
            const video = byId("attendance-camera");
            video.srcObject = stream;
            video.hidden = false;
            await video.play();
            async function scan() {
                if (version !== cameraVersion) return;
                try {
                    const results = await detector.detect(video);
                    if (version !== cameraVersion) return;
                    if (results[0]?.rawValue) {
                        byId("scan-token").value = results[0].rawValue;
                        stopCamera();
                        feedback.textContent = "QR scanned. Submit to request your location.";
                    } else {
                        window.setTimeout(scan, 150);
                    }
                } catch {
                    if (version === cameraVersion) {
                        stopCamera();
                        feedback.textContent = "Camera scan failed. Enter the QR text or ask your warden.";
                    }
                }
            }
            scan();
        } catch {
            if (version === cameraVersion) {
                stopCamera();
                feedback.textContent = "Camera permission or access failed. Enter the QR text or ask your warden.";
            }
        }
    });
    byId("stop-scan").addEventListener("click", stopCamera);
    window.addEventListener("pagehide", stopCamera);
    let checking = false;
    byId("qr-checkin").addEventListener("submit", (event) => {
        event.preventDefault();
        const item = selected();
        if (checking || !isOpen(item)) return;
        const qr_token = byId("scan-token").value.trim();
        if (!qr_token) return;
        if (!navigator.geolocation) {
            feedback.textContent = "Location is unavailable. Ask for supervised fallback.";
            return;
        }
        checking = true;
        navigator.geolocation.getCurrentPosition(async ({coords}) => {
            try {
                await request("/sessions/" + item.id + "/check-ins/qr", "POST", {
                    qr_token, latitude: coords.latitude, longitude: coords.longitude,
                });
                byId("scan-token").value = "";
                feedback.textContent = "Attendance recorded.";
                await loadHistory();
            } catch (error) {
                showError(error);
            } finally {
                checking = false;
            }
        }, () => {
            checking = false;
            feedback.textContent = "Location permission or access failed. Ask your warden for supervised fallback.";
        }, {enableHighAccuracy: true, timeout: 10000, maximumAge: 0});
    });
}

byId("refresh-history").addEventListener("click", () => loadHistory());
moreHistory.addEventListener("click", () => loadHistory(true));
main.querySelectorAll("[data-enable]").forEach(button => { button.disabled = false; });
loadHistory();
