
// Notification settings
const settings = {
    sound_alerts: "sound-alerts",
    visual_alerts: "visual-alerts",
    focus_end: "focus-end",
    break_start: "break-start",
    break_end: "break-end"
};

document.addEventListener("DOMContentLoaded", loadSettings);

// Enable or disable switches
function disableSwitches(disabled) {
    for (const field in settings) {
        document.getElementById(settings[field]).disabled = disabled;
    }
}

// Load saved preferences
async function loadSettings() {
    const message = document.getElementById("settings-message");

    disableSwitches(true);

    try {
        const data = await api("/settings");

        for (const field in settings) {
            document.getElementById(settings[field]).checked =
                data[field];
        }

        disableSwitches(false);

    } catch (error) {
        if (error.status === 401) {
            window.location.href = "login.html";
        } else {
            message.textContent = "Unable to load settings.";
        }
    }
}

// Save notification preferences
async function saveSettings() {
    const message = document.getElementById("settings-message");
    const preferences = {};

    for (const field in settings) {
        preferences[field] =
            document.getElementById(settings[field]).checked;
    }

    disableSwitches(true);
    message.textContent = "Saving settings...";

    try {
        await api("/settings", "PUT", preferences);

        message.textContent = "Settings saved successfully.";
        disableSwitches(false);

    } catch (error) {
        if (error.status === 401) {
            window.location.href = "login.html";
        } else {
            await loadSettings();
            message.textContent = "Unable to save settings. Please try again.";
        }
    }
}

// Save whenever a switch is changed
for (const field in settings) {
    document.getElementById(settings[field]).addEventListener(
        "change", saveSettings
    );
}

// Logout functionality
async function logout() {
    try {
        await api("/logout", "POST");
        window.location.href = "login.html";
    } catch (error) {
        document.getElementById("settings-message").textContent =
            "Unable to log out. Please try again.";
    }
}

document.getElementById("sidebar-logout").addEventListener(
    "click",
    function (event) {
        event.preventDefault();
        logout();
    }
);
