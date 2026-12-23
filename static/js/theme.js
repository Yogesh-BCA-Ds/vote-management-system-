
(function () {
    const STORAGE_KEY = "votesphere-theme";

    function applyTheme(theme) {
        const selectedTheme =
            theme === "dark" ? "dark" : "light";

        document.documentElement.dataset.theme =
            selectedTheme;

        const toggle =
            document.getElementById("themeToggle");

        if (toggle) {
            const isDark = selectedTheme === "dark";

            toggle.textContent = isDark ? "☀️" : "🌙";

            toggle.title = isDark
                ? "Switch to light theme"
                : "Switch to dark theme";

            toggle.setAttribute(
                "aria-label",
                toggle.title
            );
        }
    }

    const savedTheme =
        localStorage.getItem(STORAGE_KEY) || "light";

    applyTheme(savedTheme);

    document.addEventListener("DOMContentLoaded", function () {
        const toggle =
            document.getElementById("themeToggle");

        if (!toggle) return;

        toggle.addEventListener("click", function () {
            const current =
                document.documentElement.dataset.theme;

            const next =
                current === "dark" ? "light" : "dark";

            localStorage.setItem(STORAGE_KEY, next);
            applyTheme(next);
        });
    });
})();

