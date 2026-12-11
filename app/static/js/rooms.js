"use strict";

const workspace = document.querySelector(".room-workspace");
const cards = [...workspace.querySelectorAll("[data-position]")];
const tabs = [...workspace.querySelectorAll('[role="tab"]')];
const feedback = document.querySelector("#room-feedback");
const refreshButton = document.querySelector("#refresh-rooms");
const dialog = document.querySelector("#room-dialog");
const roomForm = document.querySelector("#room-form");
const configFeedback = document.querySelector("#configuration-feedback");
const studentSearch = document.querySelector("#student-search-form");
const studentUSN = document.querySelector("#student-usn");
const searchButton = document.querySelector("#find-student");
const searchFeedback = document.querySelector("#student-search-feedback");
const studentResults = document.querySelector("#student-results");
const suggestionForm = document.querySelector("#suggestion-form");
const suggestionButton = document.querySelector("#find-rooms");
const suggestionList = document.querySelector("#suggestion-list");
const allocationFeedback = document.querySelector("#allocation-feedback");
const sharing = {1: "Single sharing", 2: "Double sharing", 3: "Triple sharing"};
const apiRoot = "/api/v1";
let records = new Map();
let editing = null;
let suggestionVersion = 0;
let saving = false;
let searchVersion = 0;
let roomsLoaded = false;
let findingRooms = false;

function selectedStudent() {
    return studentResults.querySelector('input[name="student_id"]:checked');
}

function updateSuggestionButton() {
    suggestionButton.disabled = !roomsLoaded || !selectedStudent() || findingRooms;
}

function bathroom(roomType) {
    return roomType === "attached" ? "Attached bathroom" : "Non-attached bathroom";
}

async function api(path, method = "GET", payload) {
    const options = {method, credentials: "same-origin"};
    if (payload !== undefined) {
        options.headers = {"Content-Type": "application/json", "X-CSRF-Token": workspace.dataset.csrf};
        options.body = JSON.stringify(payload);
    }
    if (workspace.dataset.hostel) (options.headers ||= {})["X-Hostel-Code"] = workspace.dataset.hostel;
    const response = await fetch(apiRoot + path, options);
    const result = await response.json();
    if (!response.ok) {
        throw new Error(result.error?.message || "Unable to complete the request.");
    }
    return result.data;
}

function selectTab(index, moveFocus = false) {
    tabs.forEach((tab, tabIndex) => {
        const active = tabIndex === index;
        tab.setAttribute("aria-selected", String(active));
        tab.tabIndex = active ? 0 : -1;
        document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
    });
    if (moveFocus) tabs[index].focus();
}

tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => selectTab(index));
    tab.addEventListener("keydown", (event) => {
        let destination;
        if (event.key === "ArrowLeft") destination = (index + tabs.length - 1) % tabs.length;
        else if (event.key === "ArrowRight") destination = (index + 1) % tabs.length;
        else if (event.key === "Home") destination = 0;
        else if (event.key === "End") destination = tabs.length - 1;
        else return;
        event.preventDefault();
        selectTab(destination, true);
    });
});

function renderRooms() {
    const totals = {configured: 0, unconfigured: 0, capacity: 0, occupied: 0, available: 0};
    for (const card of cards) {
        const number = card.dataset.position;
        const room = records.get(number);
        const button = card.querySelector("[data-configure]");
        const status = card.querySelector("[data-status]");
        const details = card.querySelector("[data-details]");
        const configured = room && Object.hasOwn(sharing, room.capacity);
        totals.occupied += room?.occupied ?? 0;
        if (configured) {
            totals.configured++;
            totals.capacity += room.capacity;
            totals.available += room.available_beds;
            card.dataset.state = room.available_beds <= 0 ? "full" : room.occupied > 0 ? "partial" : "available";
            status.textContent = {full: "Fully occupied", partial: "Partially occupied", available: "Available"}[card.dataset.state];
            details.textContent = `${sharing[room.capacity]} · ${bathroom(room.room_type)} · ${room.occupied}/${room.capacity} occupied · ${room.available_beds} free`;
        } else {
            totals.unconfigured++;
            card.dataset.state = "unconfigured";
            status.textContent = room ? "Review configuration" : "Unconfigured";
            details.textContent = room ? `${room.occupied} occupied · Select capacity 1–3` : "No beds available for allocation.";
        }
        button.textContent = room ? "Edit" : "Configure";
        button.setAttribute("aria-label", `${button.textContent} room ${number}`);
        button.disabled = false;
    }
    for (const [key, value] of Object.entries(totals)) {
        workspace.querySelector(`[data-stat="${key}"]`).textContent = value;
    }
}

async function loadRooms(message = "") {
    refreshButton.disabled = true;
    try {
        const rooms = await api("/rooms?limit=100");
        records = new Map(rooms.map((room) => [room.room_number, room]));
        renderRooms();
        roomsLoaded = true;
        updateSuggestionButton();
        feedback.textContent = message;
    } catch (error) {
        feedback.textContent = message ? `${message} Refresh failed: ${error.message}` : error.message;
    } finally {
        refreshButton.disabled = false;
    }
}

function clearSuggestions() {
    suggestionVersion++;
    suggestionList.replaceChildren();
    allocationFeedback.textContent = "";
}

refreshButton.addEventListener("click", () => {
    clearSuggestions();
    loadRooms();
});

for (const card of cards) {
    card.querySelector("[data-configure]").addEventListener("click", () => {
        editing = card.dataset.position;
        const current = records.get(editing);
        document.querySelector("#room-dialog-title").textContent = `Configure room ${editing}`;
        roomForm.elements.capacity.value = current && Object.hasOwn(sharing, current.capacity) ? current.capacity : "";
        roomForm.elements.room_type.value = current?.room_type ?? "";
        roomForm.elements.room_type.disabled = !!current?.occupied;
        configFeedback.textContent = current?.occupied ? "Bathroom type is fixed while the room is occupied." : "";
        dialog.showModal();
    });
}

document.querySelector("#cancel-config").addEventListener("click", () => {
    if (!saving) dialog.close();
});
dialog.addEventListener("cancel", (event) => {
    if (saving) event.preventDefault();
});

roomForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (saving || !editing) return;
    const number = editing;
    const current = records.get(number);
    const payload = {capacity: Number(roomForm.elements.capacity.value)};
    if (!roomForm.elements.room_type.disabled) payload.room_type = roomForm.elements.room_type.value;
    if (!current) payload.room_number = number;
    const submit = roomForm.querySelector('[type="submit"]');
    saving = submit.disabled = true;
    try {
        const saved = await api(current ? `/rooms/${current.id}` : "/rooms", current ? "PATCH" : "POST", payload);
        records.set(saved.room_number, saved);
        renderRooms();
        dialog.close();
        clearSuggestions();
        await loadRooms(`Room ${number} saved.`);
    } catch (error) {
        configFeedback.textContent = error.message;
    } finally {
        saving = submit.disabled = false;
    }
});

function resetStudentSelection() {
    searchVersion++;
    const result = studentResults.querySelector("[data-student-lookup]");
    if (result) result.remove();
    studentResults.querySelector(":scope > p").hidden = false;
    searchFeedback.textContent = "";
    clearSuggestions();
    updateSuggestionButton();
}

searchButton.disabled = false;
studentUSN.addEventListener("input", resetStudentSelection);
studentSearch.addEventListener("submit", async (event) => {
    event.preventDefault();
    resetStudentSelection();
    const version = searchVersion;
    const term = studentUSN.value.trim();
    if (!term) {
        searchFeedback.textContent = "Enter a student USN or name.";
        return;
    }
    searchButton.disabled = true;
    searchFeedback.textContent = "Searching…";
    try {
        const response = await fetch(window.location.pathname + window.location.search, {
            credentials: "same-origin", headers: {"X-Student-Search": encodeURIComponent(term)},
        });
        if (response.redirected) throw new Error("Sign in again to search for a student.");
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        const result = page.querySelector("[data-student-lookup]");
        if (!result) throw new Error("Student search is temporarily unavailable.");
        if (version !== searchVersion) return;
        studentResults.append(result);
        studentResults.querySelector(":scope > p").hidden = true;
        searchFeedback.textContent = result.querySelector("input") ? "Select a matching student." : "";
    } catch (error) {
        if (version === searchVersion) searchFeedback.textContent = error.message;
    } finally {
        searchButton.disabled = false;
        updateSuggestionButton();
    }
});

suggestionForm.addEventListener("input", () => {
    clearSuggestions();
    updateSuggestionButton();
});
suggestionForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const student = selectedStudent();
    if (!student || findingRooms) return;
    clearSuggestions();
    const version = suggestionVersion;
    const studentId = student.value;
    const usn = student.dataset.usn;
    const preference = suggestionForm.elements.preferred_room_type.value;
    const params = new URLSearchParams({limit: "100"});
    if (preference) params.set("preferred_room_type", preference);
    findingRooms = true;
    updateSuggestionButton();
    try {
        const rooms = await api(`/students/${studentId}/room-suggestions?${params}`);
        if (version !== suggestionVersion) return;
        allocationFeedback.textContent = rooms.length
            ? `Suggestions for ${usn}. Choose a room to confirm the allocation.`
            : "No compatible configured room has a free bed.";
        for (const room of rooms) {
            const row = document.createElement("div");
            row.className = "suggestion";
            const description = document.createElement("span");
            description.textContent = `${room.room_number} · ${bathroom(room.room_type)} · ${room.available_beds} available`;
            const action = document.createElement("button");
            action.type = "button";
            action.textContent = `Confirm ${room.room_number}`;
            action.addEventListener("click", async () => {
                const actions = [...suggestionList.querySelectorAll("button")];
                actions.forEach((button) => { button.disabled = true; });
                try {
                    await api(`/students/${studentId}/room`, "PUT", {
                        room_id: room.id, confirmed_room_type: room.room_type,
                    });
                    clearSuggestions();
                    resetStudentSelection();
                    await loadRooms(`Room ${room.room_number} allocated to ${usn}. Search again for current room status.`);
                } catch (error) {
                    if (version === suggestionVersion) allocationFeedback.textContent = error.message;
                    actions.forEach((button) => { button.disabled = false; });
                }
            });
            row.append(description, action);
            suggestionList.append(row);
        }
    } catch (error) {
        if (version === suggestionVersion) allocationFeedback.textContent = error.message;
    } finally {
        findingRooms = false;
        updateSuggestionButton();
    }
});

loadRooms();
