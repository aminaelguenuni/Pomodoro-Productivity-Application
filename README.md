

#  FocusFlow

**A Pomodoro productivity web app with task management and secure user accounts**


## Project Summary

FocusFlow helps people stay focused and get things done using the Pomodoro technique: timed work sessions separated by breaks. Users create an account, build a task list with priorities and due dates, select tasks to work on, and run focus sessions with a built-in timer. A dashboard shows the tasks they have completed.

**Features**

- **User accounts:** registration, login, logout, profile editing, and forgot/reset password through an emailed single-use link that expires after one hour.
- **Task management:** create, edit, and delete tasks; set priority (Low, Medium, High) and due date; mark tasks complete or reopen them; sort tasks and select them for focus sessions.
- **Pomodoro timer:** Focus mode (25 minutes), Short Break (5 minutes), Long Break (15 minutes), with Start, Pause, Resume, Stop, and Reset controls, showing the remaining time and current mode.
- **Productivity dashboard:** shows completed tasks.

## Screenshots

| Login | Register |
|-------|----------|
| ![Login screen](docs/screenshots/login.png) | ![Register screen](docs/screenshots/register.png) |

| Forgot Password | Profile |
|-----------------|---------|
| ![Forgot password screen](docs/screenshots/forgot-password.png) | ![Profile screen](docs/screenshots/profile.png) |

## Technology Stack

| Layer | Technology |
|-------|------------|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, Flask |
| Database | SQLite |
| Email | Resend |
| Testing | pytest |

## Live URL

Vercel Link: 

Running locally: http://localhost:5000

## Setup and Run

Prerequisites: Python 3.9+ and a free [Resend](https://resend.com) API key (used for password-reset emails).

1. Create a `.env` file inside the `backend` folder:

   ```env
   SECRET_KEY=any-long-random-string
   RESEND_API_KEY=your_resend_api_key
   ```

2. Run it:

   ```bash
   cd backend
   pip install -r requirements.txt
   python app.py
   ```

3. Open http://localhost:5000 in your browser. The SQLite database (`focusflow.db`) is created automatically on first run.

## Running the Tests

The project has three kinds of automated tests:

- **Backend tests (pytest):** the user account API (registration, login, logout, profile updates, and the password-reset flow) and the task API. They use a temporary database and a fake email sender, so no real data or emails are affected.
- **Timer tests (Node.js):** the Pomodoro timer rules (unit tests) and saving and restoring a timer session (integration tests). They run in Node.js, so no browser is needed.

From the project root, run each part with these commands:

```bash
# Backend tests
cd backend
pip install pytest==8.4.2
pytest
cd ..

# Timer tests (needs Node.js 18 or newer)
node --test frontend/tests/
```

Note: `pytest==9.2.0` in `requirements.txt` needs Python 3.10 or newer. On Python 3.9, install `pytest==8.4.2` as shown above.

## Team Members and Roles

| Name | Role |
|------|------|
| Amina | User Accounts: registration, login, forgot/reset password, profile, and logout |
| Michelle | Task Management: create/edit/delete tasks, priorities, due dates, complete/reopen, sorting and selecting tasks for focus sessions |
| Said | Pomodoro Timer: focus, short break, and long break modes with Start, Pause, Resume, Stop, and Reset controls |
| Brodey | Productivity Dashboard: completed tasks view |

## AI Use Statement

We used AI (Claude by Anthropic) as a development aid. All AI-generated content was reviewed, run, and edited by the team, who are responsible for the final submission.
