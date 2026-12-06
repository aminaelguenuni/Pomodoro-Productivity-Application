
// Load dashboard when the page opens
document.addEventListener("DOMContentLoaded", loadDashboard);

// Load dashboard information
async function loadDashboard() {
    const message = document.getElementById("dashboard-message");

    try {
        // Check if the user is logged in
        await api("/me");

        // Load dashboard data
        const data = await api("/dashboard");

        displayCompletedTasks(data.completed_tasks);

        // Update productivity statistics
        document.getElementById("completed-count").textContent =
            data.completed_tasks.length;

        document.getElementById("focus-sessions").textContent =
            data.focus_sessions ?? "--";

        document.getElementById("focus-time").textContent =
            data.focus_time == null ? "--" : data.focus_time + " min";

    } catch (error) {
        if (error.status === 401) {
            window.location.href = "login.html";
        } else {
            message.textContent = "Unable to load dashboard data.";
            document.getElementById("completed-count").textContent = "--";
            displayTableMessage("Completed tasks are currently unavailable.");
        }
    }
}

// Display completed tasks
function displayCompletedTasks(tasks) {
    const table = document.getElementById("completed-tasks");

    table.innerHTML = "";

    if (tasks.length === 0) {
        displayTableMessage("No completed tasks yet.");
        return;
    }

    tasks.forEach(function (task) {
        const row = document.createElement("tr");

        const name = document.createElement("td");
        name.textContent = task.title;

        const status = document.createElement("td");

        const badge = document.createElement("span");
        badge.className = "completed-status";
        badge.textContent = "Completed";

        status.appendChild(badge);

        row.appendChild(name);
        row.appendChild(status);

        table.appendChild(row);
    });
}

// Display a message inside the table
function displayTableMessage(message) {
    const table = document.getElementById("completed-tasks");

    table.innerHTML = "";

    const row = document.createElement("tr");
    const cell = document.createElement("td");

    cell.colSpan = 2;
    cell.textContent = message;

    row.appendChild(cell);
    table.appendChild(row);
}

// Logout functionality
async function logout() {
    try {
        await api("/logout", "POST");
        window.location.href = "login.html";
    } catch (error) {
        document.getElementById("dashboard-message").textContent =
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
