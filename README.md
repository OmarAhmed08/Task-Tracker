# Task Tracker

#### Video Demo: [Insert Your YouTube/Video Demo URL Here]

#### Description:
**Task Tracker** is a web-based task management application built as my final project for Harvard's **CS50x: Introduction to Computer Science**. The application helps users organize their daily workflows, track deadlines, prioritize tasks, and monitor completion progress through a clean and intuitive interface.

---

## Key Features
- **Create & Manage Tasks:** Easily add new tasks with titles, descriptions, and due dates.
- **Task Status Tracking:** Mark tasks as pending or completed, and filter views based on progress.
- **Edit & Delete (Full CRUD):** Update task details anytime or remove completed/unneeded tasks.
- **Persistent Storage:** Saves task data reliably so your to-do list stays intact across sessions.
- **Responsive Design:** Clean layout optimized for both desktop and mobile screens.

---

## Tech Stack
*(عدل القائمة دي حسب الأدوات اللي استخدمتها فعلياً في المشروع)*
- **Frontend:** HTML5, CSS3, JavaScript
- **Backend:** Python, Flask *(أو احذف السطر ده لو المشروع Frontend فقط)*
- **Database / Storage:** SQLite / `localStorage`

---

## Project Structure
```text
task-tracker/
├── app.py              # Main application logic & routes (if using Flask)
├── templates/          # HTML templates
├── static/             # CSS stylesheets and JavaScript files
├── database.db         # SQLite database file (if applicable)
└── README.md           # Project documentation
