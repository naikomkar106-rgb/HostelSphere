"use strict";

const loginForm = document.querySelector("#login-form");
const logoutForm = document.querySelector("#logout-form");
const feedback = document.querySelector("#auth-feedback");

if (loginForm) {
    const button = loginForm.querySelector("button");
    button.disabled = false;
    loginForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        button.disabled = true;
        feedback.textContent = "";
        const fields = Object.fromEntries(new FormData(loginForm));
        try {
            const response = await fetch(loginForm.action, {
                method: "POST",
                credentials: "same-origin",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(fields),
            });
            if (response.ok) {
                window.location.replace("/home");
                return;
            }
            feedback.textContent = response.status === 429
                ? "Too many attempts. Wait a minute and try again."
                : response.status >= 500
                    ? "Sign-in is temporarily unavailable."
                    : "Invalid login credentials.";
        } catch {
            feedback.textContent = "Sign-in is temporarily unavailable.";
        } finally {
            loginForm.elements.password.value = "";
            button.disabled = false;
        }
    });
}

if (logoutForm) {
    const button = logoutForm.querySelector("button");
    button.disabled = false;
    logoutForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        button.disabled = true;
        feedback.textContent = "";
        try {
            const response = await fetch(logoutForm.action, {
                method: "POST",
                credentials: "same-origin",
                headers: { "X-CSRF-Token": logoutForm.dataset.csrf },
            });
            if (response.ok || response.status === 401) {
                window.location.replace("/login");
                return;
            }
            feedback.textContent = "Could not sign out. Reload and try again.";
        } catch {
            feedback.textContent = "Could not sign out. Try again.";
        } finally {
            button.disabled = false;
        }
    });
}
