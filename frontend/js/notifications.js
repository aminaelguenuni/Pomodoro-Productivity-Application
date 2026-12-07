
// Notification messages
const notificationMessages = {
    focus_end: "Focus session completed! Time to take a break.",
    break_start: "Your break has started. Take some time to relax.",
    break_end: "Break completed! Time to get back to work."
};

let audioContext;

// Prepare notification audio
async function prepareNotificationAudio() {
    if (!audioContext) {
        audioContext = new AudioContext();
    }

    if (audioContext.state === "suspended") {
        await audioContext.resume();
    }
}

// Play notification sound
async function playNotificationSound() {
    await prepareNotificationAudio();

    const oscillator = audioContext.createOscillator();
    const volume = audioContext.createGain();

    oscillator.type = "sine";
    oscillator.frequency.value = 880;

    volume.gain.value = 0.15;

    oscillator.connect(volume);
    volume.connect(audioContext.destination);

    oscillator.start();
    oscillator.stop(audioContext.currentTime + 0.5);
}

// Display visual notification
function showNotification(message) {
    const popup = document.createElement("div");

    popup.className = "notification-popup";
    popup.setAttribute("role", "status");

    const title = document.createElement("h3");
    title.textContent = "FocusFlow Notification";

    const text = document.createElement("p");
    text.textContent = message;

    const closeButton = document.createElement("button");
    closeButton.textContent = "Dismiss";

    closeButton.addEventListener("click", function () {
        popup.remove();
    });

    popup.appendChild(title);
    popup.appendChild(text);
    popup.appendChild(closeButton);

    document.body.appendChild(popup);
}

// Send notification based on saved preferences
async function sendNotification(eventType) {
    if (!Object.hasOwn(notificationMessages, eventType)) {
        return;
    }

    try {
        const preferences = await api("/settings");

        // Check if this notification is enabled
        if (!preferences[eventType]) {
            return;
        }

        if (preferences.visual_alerts) {
            showNotification(notificationMessages[eventType]);
        }

        if (preferences.sound_alerts) {
            await playNotificationSound();
        }

    } catch (error) {
        console.error("Unable to send notification:", error);
    }
}
