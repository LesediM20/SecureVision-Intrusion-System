
/* =========================================
   SECUREVISION DASHBOARD JAVASCRIPT
========================================= */

console.log("SECUREVISION DASHBOARD JS LOADED");


/* =========================================
   THEME MANAGEMENT
========================================= */

function initializeTheme() {
    const themeButton = document.getElementById("theme-toggle");

    if (!themeButton) {
        console.error("Theme button not found!");
        return;
    }

    let savedTheme = "dark";

    try {
        savedTheme = localStorage.getItem("securevision-theme") || "dark";
    } catch (error) {
        console.warn("Theme preference could not be loaded.");
    }

    document.body.classList.toggle("light-mode", savedTheme === "light");

    function updateThemeButton() {
        const isLight = document.body.classList.contains("light-mode");

        themeButton.textContent = isLight ? "☾ Dark Mode" : "☀ Light Mode";

        themeButton.setAttribute(
            "aria-label",
            isLight ? "Switch to dark mode" : "Switch to light mode"
        );

        themeButton.setAttribute("aria-pressed", String(isLight));
    }

    updateThemeButton();

    themeButton.addEventListener("click", function () {

        console.log("THEME BUTTON CLICKED");

        const isLight = document.body.classList.toggle("light-mode");

        console.log("Light mode active:", isLight);

        try {
            localStorage.setItem(
                "securevision-theme",
                isLight ? "light" : "dark"
            );
        } catch (error) {
            console.warn("Theme preference could not be saved.");
        }

        updateThemeButton();
    });
}


/* =========================================
   MOBILE AND DESKTOP SIDEBAR
========================================= */

function initializeSidebar() {
    const menuButton = document.getElementById("menu-toggle");
    const sidebar = document.getElementById("sidebar");
    const layout = document.querySelector(".dashboard-layout");

    if (!menuButton || !sidebar || !layout) return;

    menuButton.addEventListener("click", function () {
        if (window.innerWidth <= 760) {

            const isOpen = sidebar.classList.toggle("sidebar-open");

            menuButton.setAttribute("aria-expanded", String(isOpen));

        } else {

            const isCollapsed = layout.classList.toggle("sidebar-collapsed");

            menuButton.setAttribute("aria-expanded", String(!isCollapsed));
        }
    });

    sidebar.querySelectorAll(".nav-link, .logout-link").forEach(function (link) {

        link.addEventListener("click", function () {

            if (window.innerWidth <= 760) {
                sidebar.classList.remove("sidebar-open");
                menuButton.setAttribute("aria-expanded", "false");
            }

        });

    });

    document.addEventListener("click", function (event) {

        if (window.innerWidth <= 760) {

            const clickedInsideSidebar = sidebar.contains(event.target);
            const clickedMenuButton = menuButton.contains(event.target);

            if (
                sidebar.classList.contains("sidebar-open") &&
                !clickedInsideSidebar &&
                !clickedMenuButton
            ) {
                sidebar.classList.remove("sidebar-open");
                menuButton.setAttribute("aria-expanded", "false");
            }
        }

    });
}


/* =========================================
   DASHBOARD ACTIONS
========================================= */

async function sendAction(endpoint) {

    const message = document.getElementById("message");

    try {

        const response = await fetch(endpoint, {
            method: "POST",
            credentials: "same-origin"
        });

        const data = await response.json();

        if (message) {
            message.textContent = data.message || "Action completed.";
        }

        updateStatus();

    } catch (error) {

        if (message) {
            message.textContent = "Unable to communicate with SecureVision.";
        }

        console.error("Dashboard action error:", error);
    }
}


/* =========================================
   UPDATE DASHBOARD STATUS
========================================= */

async function updateStatus() {

    try {

        const response = await fetch("/api/dashboard", {
            credentials: "same-origin"
        });

        if (!response.ok) return;

        const data = await response.json();

        if (document.getElementById("monitor-status")) {
            document.getElementById("monitor-status").textContent =
                data.status.monitoring;
        }

        if (document.getElementById("camera-status")) {
            document.getElementById("camera-status").textContent =
                data.status.camera.status;
        }

        if (document.getElementById("alarm-status")) {
            document.getElementById("alarm-status").textContent =
                data.status.alarm.status;
        }

        if (document.getElementById("people-count")) {
            document.getElementById("people-count").textContent =
                data.stats.authorised_people;
        }

        if (document.getElementById("incident-count")) {
            document.getElementById("incident-count").textContent =
                data.stats.incidents;
        }

        if (document.getElementById("today-count")) {
            document.getElementById("today-count").textContent =
                data.stats.incidents_today;
        }

        if (document.getElementById("pending-count")) {
            document.getElementById("pending-count").textContent =
                data.stats.pending_notifications;
        }

    } catch (error) {

        console.error("Dashboard update error:", error);

    }
}


/* =========================================
   INITIALIZE DASHBOARD
========================================= */

document.addEventListener("DOMContentLoaded", function () {

    console.log("DASHBOARD INITIALIZED");

    console.log(
        "Theme button:",
        document.getElementById("theme-toggle")
    );

    initializeTheme();
    initializeSidebar();

    if (document.getElementById("recent-activity")) {
        updateStatus();
        setInterval(updateStatus, 3000);
    }

});
