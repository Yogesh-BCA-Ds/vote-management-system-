(function () {
    "use strict";

    const STORAGE_KEY = "votesphere-theme";

    function getTheme() {
        try {
            return localStorage.getItem(STORAGE_KEY) === "dark"
                ? "dark"
                : "light";
        } catch {
            return "light";
        }
    }

    function applyTheme(theme) {
        const selected = theme === "dark" ? "dark" : "light";

        document.documentElement.dataset.theme = selected;

        const toggle = document.getElementById("themeToggle");

        if (toggle) {
            const dark = selected === "dark";

            toggle.textContent = dark ? "☀️" : "🌙";
            toggle.title = dark
                ? "Switch to light theme"
                : "Switch to dark theme";

            toggle.setAttribute("aria-label", toggle.title);
        }
    }

    function saveTheme(theme) {
        try {
            localStorage.setItem(STORAGE_KEY, theme);
        } catch (error) {
            console.warn("Theme preference could not be saved.");
        }

        applyTheme(theme);
    }

    applyTheme(getTheme());

    document.addEventListener("DOMContentLoaded", function () {
        const toggle = document.getElementById("themeToggle");

        if (toggle) {
            toggle.addEventListener("click", function () {
                const current =
                    document.documentElement.dataset.theme;

                saveTheme(current === "dark" ? "light" : "dark");
            });
        }
    });

    window.addEventListener("storage", function (event) {
        if (event.key === STORAGE_KEY) {
            applyTheme(event.newValue);
        }
    });
})();
