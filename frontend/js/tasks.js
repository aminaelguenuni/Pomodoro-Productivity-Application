
// ---------- Task Management ----------

let tasks = [];
let currentFilter = "all";
let editingTaskId = null;
const selectedTasks = new Set();

const taskForm = document.getElementById("task-form");
const taskTitle = document.getElementById("task-title");
const taskPriority = document.getElementById("task-priority");
const taskDueDate = document.getElementById("task-due-date");
const taskList = document.getElementById("task-list");
const taskMessage = document.getElementById("task-message");
const taskSort = document.getElementById("task-sort");
const addButton = document.getElementById("add-task");
const startFocus = document.getElementById("start-focus");

// Display success and error messages
function showTaskMessage(message, success = false) {
    showMsg(taskMessage, message, success);
}

// Handle API errors
function handleError(error) {
    if (error.status === 401) {
        window.location.href = "login.html";
        return;
    }

    showTaskMessage(error.message);
}

// ---------- Load Tasks ----------

async function loadTasks() {
    try {
        const data = await api(
            "/tasks?sort=" + encodeURIComponent(taskSort.value)
        );

        tasks = data.tasks;

        // Remove selections for deleted or completed tasks.
        for (const id of selectedTasks) {
            if (!tasks.some(task => task.id === id && !task.completed)) {
                selectedTasks.delete(id);
            }
        }

        renderTasks();
        updateSelection();

    } catch (error) {
        handleError(error);

        if (tasks.length === 0) {
            taskList.textContent = "Unable to load tasks.";

            const retry = document.createElement("button");
            retry.textContent = "Retry";
            retry.addEventListener("click", loadTasks);
            taskList.appendChild(retry);
        }
    }
}

// ---------- Create and Edit Tasks ----------

taskForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const title = taskTitle.value.trim();

    if (!title) {
        showTaskMessage("Please enter a task name.");
        return;
    }

    const taskData = {
        title: title,
        priority: taskPriority.value,
        due_date: taskDueDate.value || null
    };

    addButton.disabled = true;

    try {
        if (editingTaskId !== null) {
            await api(
                "/tasks/" + editingTaskId,
                "PUT",
                taskData
            );

            showTaskMessage("Task updated successfully.", true);

        } else {
            await api("/tasks", "POST", taskData);

            showTaskMessage("Task added successfully.", true);
        }

        resetForm();
        await loadTasks();

    } catch (error) {
        handleError(error);

    } finally {
        addButton.disabled = false;
    }
});

function editTask(task) {
    editingTaskId = task.id;

    taskTitle.value = task.title;
    taskPriority.value = task.priority;
    taskDueDate.value = task.due_date || "";

    addButton.textContent = "Save Changes";

    showTaskMessage(
        "Editing task. Press Escape to cancel.",
        true
    );

    taskTitle.focus();
}

function resetForm() {
    editingTaskId = null;

    taskForm.reset();
    addButton.textContent = "+ Add Task";
}

taskForm.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && editingTaskId !== null) {
        resetForm();
        showTaskMessage("Editing cancelled.", true);
    }
});

// ---------- Delete Tasks ----------

async function deleteTask(task) {
    const confirmed = window.confirm(
        'Delete "' + task.title + '"?'
    );

    if (!confirmed) {
        return;
    }

    try {
        await api("/tasks/" + task.id, "DELETE");

        selectedTasks.delete(task.id);

        if (editingTaskId === task.id) {
            resetForm();
        }

        showTaskMessage("Task deleted successfully.", true);

        await loadTasks();

    } catch (error) {
        handleError(error);
    }
}

// ---------- Complete and Reopen Tasks ----------

async function toggleCompletion(task) {
    try {
        await api(
            "/tasks/" + task.id + "/complete",
            "PATCH",
            {
                completed: !task.completed
            }
        );

        showTaskMessage(
            task.completed ? "Task reopened." : "Task completed.",
            true
        );

        await loadTasks();

    } catch (error) {
        handleError(error);
    }
}

// ---------- Focus Selection ----------


function selectTask(task) {
    if (task.completed) {
        return;
    }

    if (selectedTasks.has(task.id)) {
        selectedTasks.delete(task.id);
    } else {
        selectedTasks.clear();
        selectedTasks.add(task.id);
    }

    renderTasks();
    updateSelection();
}


function updateSelection() {
    const count = selectedTasks.size;

    document.getElementById("selected-count").textContent =
        count + (count === 1
            ? " task selected for focus"
            : " tasks selected for focus");

    startFocus.disabled = count === 0;
}

document.getElementById("clear-selection")
    .addEventListener("click", () => {
        selectedTasks.clear();

        renderTasks();
        updateSelection();
    });


// Open the timer with the selected task.
startFocus.addEventListener("click", () => {
    if (selectedTasks.size === 0) {
        return;
    }

    const taskId = Array.from(selectedTasks)[0];

    window.location.href =
        "timer.html?task_id=" + encodeURIComponent(taskId);
});


// ---------- Task Filters ----------

document.querySelectorAll(".filter-btn").forEach(button => {
    button.addEventListener("click", () => {
        currentFilter = button.dataset.filter;

        document.querySelectorAll(".filter-btn").forEach(btn => {
            btn.classList.remove("active");
            btn.setAttribute("aria-pressed", "false");
        });

        button.classList.add("active");
        button.setAttribute("aria-pressed", "true");

        renderTasks();
    });
});

// ---------- Sorting ----------

taskSort.addEventListener("change", loadTasks);

// ---------- Date Formatting ----------

function formatDueDate(date) {
    if (!date) {
        return "No due date";
    }

    const localDate = new Date(date + "T00:00:00");

    return "Due " + localDate.toLocaleDateString("en-US", {
        weekday: "short",
        month: "short",
        day: "numeric"
    });
}

// ---------- Task Action Icons ----------

const icons = {
    focus: `<svg viewBox="0 0 24 24" fill="none"
        stroke="currentColor" stroke-width="1.7">
        <circle cx="12" cy="12" r="9"/>
        <circle cx="12" cy="12" r="5"/>
        <circle cx="12" cy="12" r="1.5"/>
    </svg>`,

    edit: `<svg viewBox="0 0 24 24" fill="none"
        stroke="currentColor" stroke-width="1.7"
        stroke-linecap="round" stroke-linejoin="round">
        <path d="M12 20h9"/>
        <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4z"/>
    </svg>`,

    delete: `<svg viewBox="0 0 24 24" fill="none"
        stroke="currentColor" stroke-width="1.7"
        stroke-linecap="round" stroke-linejoin="round">
        <path d="M3 6h18"/>
        <path d="M8 6V3h8v3"/>
        <path d="M5 6l1 15h12l1-15"/>
        <path d="M10 10v7M14 10v7"/>
    </svg>`
};

function createActionButton(className, label, icon, action) {
    const button = document.createElement("button");

    button.type = "button";
    button.className = "task-action " + className;
    button.setAttribute("aria-label", label);
    button.title = label;

    // Icons are fixed SVG strings, not user-provided content.
    button.innerHTML = icon;

    button.addEventListener("click", action);

    return button;
}

// ---------- Display Tasks ----------

function renderTasks() {
    taskList.replaceChildren();

    const filteredTasks = tasks.filter(task => {
        if (currentFilter === "todo") {
            return !task.completed;
        }

        if (currentFilter === "done") {
            return task.completed;
        }

        return true;
    });

    if (filteredTasks.length === 0) {
        const message = document.createElement("p");

        message.className = "empty-message";
        message.textContent = "No tasks to display.";

        taskList.appendChild(message);
        return;
    }

    filteredTasks.forEach(task => {
        const row = document.createElement("div");
        row.className = "task-row";

        if (task.completed) {
            row.classList.add("completed");
        }

        // Clicking the task name completes or reopens it.
        const name = document.createElement("button");

        name.type = "button";
        name.className = "task-name";
        name.textContent = task.title;
        name.title = task.completed
            ? "Reopen task"
            : "Mark as completed";

        name.setAttribute(
            "aria-pressed",
            String(Boolean(task.completed))
        );

        name.addEventListener("click", () => {
            toggleCompletion(task);
        });

        // Priority and due date
        const details = document.createElement("span");

        details.className = "task-details";
        details.textContent =
            task.priority + " · " + formatDueDate(task.due_date);

        const actions = document.createElement("div");
        actions.className = "task-actions";

        // Focus selection button
        const focusButton = createActionButton(
            "select-task",
            "Select task for focus",
            icons.focus,
            () => selectTask(task)
        );

        const isSelected = selectedTasks.has(task.id);

        focusButton.classList.toggle("selected", isSelected);
        focusButton.setAttribute("aria-pressed", String(isSelected));
        focusButton.disabled = Boolean(task.completed);

        // Edit button
        const editButton = createActionButton(
            "edit-task",
            "Edit task",
            icons.edit,
            () => editTask(task)
        );

        // Delete button
        const deleteButton = createActionButton(
            "delete-task",
            "Delete task",
            icons.delete,
            () => deleteTask(task)
        );

        actions.append(focusButton, editButton, deleteButton);

        row.append(name, details, actions);

        taskList.appendChild(row);
    });
}

// ---------- Logout ----------

document.getElementById("sidebar-logout")
    .addEventListener("click", async (event) => {
        event.preventDefault();

        try {
            await api("/logout", "POST");

            window.location.href = "login.html";

        } catch (error) {
            handleError(error);
        }
    });

// ---------- Initialize Page ----------

loadTasks();
