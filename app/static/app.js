const weekGrid = document.querySelector("#week-grid");
const feedback = document.querySelector("#feedback");
const dialog = document.querySelector("#task-dialog");
const taskForm = document.querySelector("#task-form");
const toast = document.querySelector("#toast");

const state = {
  tasks: [],
  balance: { points: 0, completed_tasks: 0, high_value_pivots: 0 },
  weekStart: startOfWeek(new Date()),
  editingTaskId: null,
};

let toastTimer;

function startOfWeek(date) {
  const monday = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const daysSinceMonday = (monday.getDay() + 6) % 7;
  monday.setDate(monday.getDate() - daysSinceMonday);
  return monday;
}

function dateKey(date) {
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, "0"),
    String(date.getDate()).padStart(2, "0"),
  ].join("-");
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function isInWeek(dateValue, weekStart) {
  const date = new Date(dateValue);
  const end = new Date(weekStart);
  end.setDate(end.getDate() + 7);
  return date >= weekStart && date < end;
}

function formatTime(date) {
  return new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" })
    .format(date)
    .replace(":00", "");
}

function categoryColor(category) {
  const colors = ["green", "peach", "lilac", "blue"];
  const hash = [...category].reduce((total, character) => total + character.charCodeAt(0), 0);
  return colors[hash % colors.length];
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      // Keep the HTTP status message when the response is not JSON.
    }
    throw new Error(detail);
  }
  return response.status === 204 ? null : response.json();
}

function showFeedback(message) {
  feedback.textContent = message;
  feedback.hidden = false;
}

function clearFeedback() {
  feedback.textContent = "";
  feedback.hidden = true;
}

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("visible"), 2800);
}

function setWeekLabel() {
  const lastDay = new Date(state.weekStart);
  lastDay.setDate(lastDay.getDate() + 6);
  const firstText = new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
  }).format(state.weekStart);
  const lastText = new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(lastDay);
  document.querySelector("#week-label").textContent = `${firstText} - ${lastText}`;
}

function renderCalendar() {
  const todayKey = dateKey(new Date());
  const formatter = new Intl.DateTimeFormat(undefined, { weekday: "short" });
  const days = Array.from({ length: 7 }, (_, index) => {
    const date = new Date(state.weekStart);
    date.setDate(date.getDate() + index);
    return date;
  });

  weekGrid.innerHTML = days.map((date) => {
    const key = dateKey(date);
    const dayTasks = state.tasks
      .filter((task) => task.scheduled_at && dateKey(new Date(task.scheduled_at)) === key)
      .sort((left, right) => new Date(left.scheduled_at) - new Date(right.scheduled_at));

    const events = dayTasks.length
      ? dayTasks.map((task) => {
        const start = new Date(task.scheduled_at);
        const end = new Date(start.getTime() + task.duration * 60000);
        const completed = task.status === "COMPLETED";
        const color = categoryColor(task.category);
        return `
          <article class="event-card ${completed ? "is-completed" : ""}" data-category-color="${color}">
            <div class="event-time">${escapeHtml(formatTime(start))} - ${escapeHtml(formatTime(end))}</div>
            <div class="event-title">${escapeHtml(task.title)}</div>
            <div class="event-category">${escapeHtml(task.category)} &middot; ${task.duration} min</div>
            ${completed
              ? '<span class="completed-label">Done</span>'
              : `<button class="complete-task" type="button" data-complete-task="${task.id}">Mark complete</button>`}
          </article>`;
      }).join("")
      : '<div class="empty-day">Nothing planned</div>';

    return `
      <section class="day-column ${key === todayKey ? "today" : ""}" aria-label="${formatter.format(date)} ${key}">
        <header class="day-header">
          <div class="day-name">${formatter.format(date)}</div>
          <div class="day-number">${date.getDate()}</div>
        </header>
        <div class="day-events">${events}</div>
      </section>`;
  }).join("");

  document.querySelector("#scheduled-count").textContent = String(
    state.tasks.filter((task) => task.scheduled_at && isInWeek(task.scheduled_at, state.weekStart)).length,
  );
  document.querySelector("#completed-count").textContent = String(
    state.tasks.filter((task) =>
      task.status === "COMPLETED"
      && task.scheduled_at
      && isInWeek(task.scheduled_at, state.weekStart),
    ).length,
  );
  setWeekLabel();
}

function renderInbox() {
  const inboxTasks = state.tasks.filter((task) => !task.scheduled_at && task.status !== "CANCELLED");
  document.querySelector("#inbox-count").textContent = String(inboxTasks.length);
  document.querySelector("#inbox-list").innerHTML = inboxTasks.length
    ? inboxTasks.map((task) => `
      <article class="inbox-task">
        <div>
          <div class="inbox-title">${escapeHtml(task.title)}</div>
          <div class="inbox-meta">${escapeHtml(task.category)} &middot; ${task.duration} min</div>
        </div>
        <button class="schedule-task" type="button" data-schedule-task="${task.id}">Schedule</button>
      </article>`).join("")
    : '<div class="empty-inbox">Your inbox is clear. Add an unscheduled task whenever one comes to mind.</div>';
}

function render() {
  renderCalendar();
  renderInbox();
  document.querySelector("#balance-points").textContent = String(state.balance.points);
}

async function refresh() {
  clearFeedback();
  const [tasks, balance] = await Promise.all([api("/tasks"), api("/balance")]);
  state.tasks = tasks;
  state.balance = balance;
  render();
}

function localDateTimeValue(date) {
  const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return localDate.toISOString().slice(0, 16);
}

function openDialog(task = null) {
  state.editingTaskId = task ? task.id : null;
  taskForm.reset();
  taskForm.elements.duration.value = task ? task.duration : 60;
  taskForm.elements.title.value = task ? task.title : "";
  taskForm.elements.category.value = task ? task.category : "";
  taskForm.elements.scheduled_at.value = task && task.scheduled_at
    ? localDateTimeValue(new Date(task.scheduled_at))
    : "";
  document.querySelector("#dialog-title").textContent = task ? "Schedule a task" : "Plan a task";
  document.querySelector("#save-task-button").textContent = task ? "Save schedule" : "Save task";
  dialog.showModal();
  taskForm.elements.title.focus();
}

async function saveTask(event) {
  event.preventDefault();
  const formData = new FormData(taskForm);
  const dateValue = formData.get("scheduled_at");
  const payload = {
    title: formData.get("title").trim(),
    category: formData.get("category").trim(),
    duration: Number(formData.get("duration")),
    scheduled_at: dateValue ? new Date(dateValue).toISOString() : null,
  };
  const saveButton = document.querySelector("#save-task-button");
  saveButton.disabled = true;
  try {
    if (state.editingTaskId) {
      await api(`/tasks/${state.editingTaskId}`, {
        method: "PATCH",
        body: JSON.stringify({ scheduled_at: payload.scheduled_at }),
      });
      showToast(payload.scheduled_at ? "Task added to your calendar." : "Task moved to your inbox.");
    } else {
      await api("/tasks", { method: "POST", body: JSON.stringify(payload) });
      showToast("Task saved to your planner.");
    }
    dialog.close();
    await refresh();
  } catch (error) {
    showFeedback(`Couldn't save the task: ${error.message}`);
  } finally {
    saveButton.disabled = false;
  }
}

async function markComplete(taskId) {
  try {
    await api(`/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "COMPLETED" }),
    });
    await refresh();
    showToast("Nice work. One more thing done.");
  } catch (error) {
    showFeedback(`Couldn't update the task: ${error.message}`);
  }
}

async function addSampleWeek() {
  const button = document.querySelector("#sample-button");
  button.disabled = true;
  try {
    const titles = [
      { title: "Focus block", category: "Study", duration: 90, day: 0, hour: 9 },
      { title: "Move your body", category: "Personal", duration: 45, day: 2, hour: 13 },
      { title: "Weekly reset", category: "Planning", duration: 30, day: 4, hour: 16 },
    ];
    for (const sample of titles) {
      const date = new Date(state.weekStart);
      date.setDate(date.getDate() + sample.day);
      const dayStamp = dateKey(date);
      const title = `Sample: ${sample.title} (${dayStamp})`;
      if (state.tasks.some((task) => task.title === title)) {
        continue;
      }
      date.setHours(sample.hour, 0, 0, 0);
      await api("/tasks", {
        method: "POST",
        body: JSON.stringify({
          title,
          category: sample.category,
          duration: sample.duration,
          scheduled_at: date.toISOString(),
          status: sample.day === 0 ? "COMPLETED" : "PENDING",
        }),
      });
    }
    await refresh();
    showToast("Sample tasks added to this week.");
  } catch (error) {
    showFeedback(`Couldn't add sample tasks: ${error.message}`);
  } finally {
    button.disabled = false;
  }
}

document.querySelector("#today-label").textContent = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  month: "short",
  day: "numeric",
}).format(new Date());

document.querySelector("#open-task-dialog").addEventListener("click", () => openDialog());
document.querySelector("#close-task-dialog").addEventListener("click", () => dialog.close());
document.querySelector("#cancel-task-dialog").addEventListener("click", () => dialog.close());
document.querySelector("#previous-week").addEventListener("click", () => {
  state.weekStart.setDate(state.weekStart.getDate() - 7);
  render();
});
document.querySelector("#next-week").addEventListener("click", () => {
  state.weekStart.setDate(state.weekStart.getDate() + 7);
  render();
});
document.querySelector("#today-button").addEventListener("click", () => {
  state.weekStart = startOfWeek(new Date());
  render();
});
document.querySelector("#sample-button").addEventListener("click", addSampleWeek);
taskForm.addEventListener("submit", saveTask);
weekGrid.addEventListener("click", (event) => {
  const button = event.target.closest("[data-complete-task]");
  if (button) {
    markComplete(Number(button.dataset.completeTask));
  }
});
document.querySelector("#inbox-list").addEventListener("click", (event) => {
  const button = event.target.closest("[data-schedule-task]");
  if (button) {
    const task = state.tasks.find((item) => item.id === Number(button.dataset.scheduleTask));
    if (task) {
      openDialog(task);
    }
  }
});

refresh().catch((error) => {
  showFeedback(`Couldn't load your planner: ${error.message}. Check that the API and database are running.`);
});
