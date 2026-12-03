
document.addEventListener("DOMContentLoaded", loadProfile);

// Load logged-in user's information
async function loadProfile() {
    try {
        const response = await api("/me");

        const user = response.user;

        document.getElementById("full-name").value = user.full_name;
        document.getElementById("email").value = user.email;

        updateUserDisplay(user);

    } catch (error) {
        window.location.href = "login.html";
    }
}

// Update avatar and displayed information
function updateUserDisplay(user) {
    const initials = user.full_name
        .trim()
        .split(/\s+/)
        .map(name => name[0])
        .join("")
        .substring(0, 2)
        .toUpperCase();

    document.getElementById("user-avatar").textContent = initials;

    document.getElementById("display-name").textContent =
        user.full_name;

    const memberDate = new Date(user.created_at);

    document.getElementById("member-since").textContent =
        "Member since " +
        memberDate.toLocaleDateString("en-US", {
            month: "long",
            day: "numeric",
            year: "numeric"
        });
}

// Save profile changes
document.getElementById("profile-form").addEventListener(
    "submit",
    async function (event) {
        event.preventDefault();

        const message = document.getElementById("profile-message");

        const updatedUser = {
            full_name: document.getElementById("full-name").value.trim(),
            email: document.getElementById("email").value.trim()
        };

        try {
            const response = await api("/profile", "PUT", updatedUser);

            updateUserDisplay(response.user);

            message.textContent = "Profile updated successfully.";

        } catch (error) {
            message.textContent = error.message;
        }
    }
);

// Logout functionality
async function logout() {
    try {
        await api("/logout", "POST");
        window.location.href = "login.html";
    } catch (error) {
        document.getElementById("profile-message").textContent =
            "Unable to log out. Please try again.";
    }
}

document.getElementById("logout-button").addEventListener(
    "click", logout
);

document.getElementById("logout-icon").addEventListener(
    "click", logout
);

document.getElementById("sidebar-logout").addEventListener(
    "click",
    function (event) {
        event.preventDefault();
        logout();
    }
);
