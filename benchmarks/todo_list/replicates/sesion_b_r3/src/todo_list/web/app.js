"use strict";

const state = {
  allTasks: [],
  filteredTasks: [],
  editingId: null,
};

const STATUS_LABELS = {
  pendiente: "Pendiente",
  en_progreso: "En progreso",
  completada: "Completada",
};

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

function showAlert(message, type = "error") {
  const banner = document.getElementById("alert-banner");
  banner.textContent = message;
  banner.className = `alert ${type}`;
}

function clearAlert() {
  const banner = document.getElementById("alert-banner");
  banner.className = "alert hidden";
  banner.textContent = "";
}

async function apiRequest(url, options = {}) {
  const config = {
    headers: { "Content-Type": "application/json" },
    ...options,
  };
  const response = await fetch(url, config);
  const data = await response.json();
  if (!response.ok) {
    const err = new Error(data?.error?.message || "Error inesperado en la solicitud.");
    err.code = data?.error?.code || "UNKNOWN";
    err.status = response.status;
    err.details = data?.error?.details || {};
    throw err;
  }
  return data;
}

function renderSummary(summary) {
  document.getElementById("kpi-total").textContent = summary.total ?? 0;
  document.getElementById("kpi-pending").textContent = summary.by_status?.pendiente ?? 0;
  document.getElementById("kpi-in-progress").textContent = summary.by_status?.en_progreso ?? 0;
  document.getElementById("kpi-completed").textContent = summary.by_status?.completada ?? 0;
  document.getElementById("kpi-overdue").textContent = summary.overdue ?? 0;
  document.getElementById("kpi-blocked").textContent = summary.blocked ?? 0;
  document.getElementById("completion-rate").textContent = `${summary.completion_rate ?? 0}%`;
}

function populateDependencySelect(selectedIds = []) {
  const select = document.getElementById("depends_on");
  const selectedSet = new Set(selectedIds);
  select.innerHTML = "";
  for (const task of state.allTasks) {
    if (state.editingId && task.id === state.editingId) {
      continue;
    }
    const option = document.createElement("option");
    option.value = task.id;
    option.textContent = `[${STATUS_LABELS[task.status] || task.status}] ${task.title}`;
    option.selected = selectedSet.has(task.id);
    select.appendChild(option);
  }
}

function renderTasks() {
  const container = document.getElementById("tasks-container");
  const countBadge = document.getElementById("visible-count");
  countBadge.textContent = `${state.filteredTasks.length} visibles`;

  if (state.filteredTasks.length === 0) {
    container.innerHTML = `<div class="empty-state">No hay tareas que coincidan con los filtros actuales.</div>`;
    return;
  }

  const taskTitles = new Map(state.allTasks.map((t) => [t.id, t.title]));

  container.innerHTML = state.filteredTasks
    .map((task) => {
      const classes = ["task-card"];
      if (task.status === "completada") classes.push("is-completed");
      if (task.is_overdue) classes.push("is-overdue");

      const tagsHtml = (task.tags || [])
        .map((tag) => `<span class="tag-chip">#${escapeHtml(tag)}</span>`)
        .join("");

      const depNames = (task.depends_on || []).map(
        (id) => escapeHtml(taskTitles.get(id) || id)
      );
      const depsHtml = depNames.length
        ? `<span><strong>Depende de:</strong> ${depNames.join(", ")}</span>`
        : "";

      const blockingHtml = task.is_blocked
        ? `<span class="badge badge-blocked" title="Requiere completar dependencias previas">Bloqueada</span>`
        : "";

      const overdueHtml = task.is_overdue
        ? `<span class="badge badge-overdue">Vencida</span>`
        : "";

      const dueDateHtml = task.due_date
        ? `<span><strong>Límite:</strong> ${escapeHtml(task.due_date)}</span>`
        : "";

      const completeButton =
        task.status !== "completada"
          ? `<button type="button" class="btn btn-success btn-sm" data-action="complete" data-id="${escapeHtml(task.id)}">Completar</button>`
          : "";

      return `
        <article class="${classes.join(" ")}">
          <div class="task-top">
            <h3 class="task-title">${escapeHtml(task.title)}</h3>
            <div class="badges">
              <span class="badge badge-prio-${escapeHtml(task.priority)}">${escapeHtml(task.priority)}</span>
              <span class="badge badge-status-${escapeHtml(task.status)}">${escapeHtml(STATUS_LABELS[task.status] || task.status)}</span>
              ${overdueHtml}
              ${blockingHtml}
            </div>
          </div>
          ${task.description ? `<p class="task-desc">${escapeHtml(task.description)}</p>` : ""}
          <div class="task-meta">
            ${dueDateHtml}
            ${depsHtml}
          </div>
          ${tagsHtml ? `<div>${tagsHtml}</div>` : ""}
          <div class="task-actions">
            ${completeButton}
            <button type="button" class="btn btn-secondary btn-sm" data-action="edit" data-id="${escapeHtml(task.id)}">Editar</button>
            <button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="${escapeHtml(task.id)}">Eliminar</button>
          </div>
        </article>
      `;
    })
    .join("");
}

async function refreshData() {
  const params = new URLSearchParams();
  const status = document.getElementById("filter-status").value;
  const priority = document.getElementById("filter-priority").value;
  const search = document.getElementById("filter-search").value.trim();
  const overdue = document.getElementById("filter-overdue").checked;

  if (status) params.set("status", status);
  if (priority) params.set("priority", priority);
  if (search) params.set("search", search);
  if (overdue) params.set("overdue", "true");

  const [allData, filteredData] = await Promise.all([
    apiRequest("/api/tasks"),
    apiRequest(`/api/tasks?${params.toString()}`),
  ]);

  state.allTasks = allData.tasks || [];
  state.filteredTasks = filteredData.tasks || [];

  renderSummary(filteredData.summary || allData.summary || {});
  const currentSelected = Array.from(
    document.getElementById("depends_on").selectedOptions
  ).map((opt) => opt.value);
  populateDependencySelect(currentSelected);
  renderTasks();
}

function resetForm() {
  state.editingId = null;
  document.getElementById("task-form").reset();
  document.getElementById("task-id").value = "";
  document.getElementById("priority").value = "media";
  document.getElementById("status").value = "pendiente";
  document.getElementById("form-title").textContent = "Nueva tarea";
  document.getElementById("submit-btn").textContent = "Crear tarea";
  document.getElementById("cancel-edit-btn").classList.add("hidden");
  populateDependencySelect([]);
}

function startEdit(taskId) {
  const task = state.allTasks.find((item) => item.id === taskId);
  if (!task) return;
  clearAlert();
  state.editingId = task.id;
  document.getElementById("task-id").value = task.id;
  document.getElementById("title").value = task.title;
  document.getElementById("description").value = task.description || "";
  document.getElementById("priority").value = task.priority;
  document.getElementById("status").value = task.status;
  document.getElementById("due_date").value = task.due_date || "";
  document.getElementById("tags").value = (task.tags || []).join(", ");
  document.getElementById("form-title").textContent = "Editar tarea";
  document.getElementById("submit-btn").textContent = "Guardar cambios";
  document.getElementById("cancel-edit-btn").classList.remove("hidden");
  populateDependencySelect(task.depends_on || []);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function handleFormSubmit(event) {
  event.preventDefault();
  clearAlert();

  const rawTags = document.getElementById("tags").value;
  const tags = rawTags
    .split(",")
    .map((item) => item.trim())
    .filter((item) => item.length > 0);
  const dependsOn = Array.from(
    document.getElementById("depends_on").selectedOptions
  ).map((opt) => opt.value);

  const payload = {
    title: document.getElementById("title").value,
    description: document.getElementById("description").value,
    priority: document.getElementById("priority").value,
    status: document.getElementById("status").value,
    due_date: document.getElementById("due_date").value || null,
    tags,
    depends_on: dependsOn,
  };

  try {
    if (state.editingId) {
      await apiRequest(`/api/tasks/${encodeURIComponent(state.editingId)}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showAlert("Tarea actualizada correctamente.", "success");
    } else {
      await apiRequest("/api/tasks", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showAlert("Tarea creada correctamente.", "success");
    }
    resetForm();
    await refreshData();
  } catch (err) {
    showAlert(err.message, "error");
  }
}

async function handleTaskAction(event) {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const action = button.dataset.action;
  const taskId = button.dataset.id;
  clearAlert();

  try {
    if (action === "edit") {
      startEdit(taskId);
      return;
    }
    if (action === "complete") {
      await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}/complete`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      showAlert("Tarea marcada como completada.", "success");
      await refreshData();
      return;
    }
    if (action === "delete") {
      try {
        await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}`, {
          method: "DELETE",
        });
        showAlert("Tarea eliminada correctamente.", "success");
        await refreshData();
      } catch (err) {
        if (err.code === "DEPENDENCY_BLOCKED") {
          const confirmForce = window.confirm(
            `${err.message}\n\n¿Desea desvincular las dependencias y eliminarla de todas formas?`
          );
          if (confirmForce) {
            await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}?force=true`, {
              method: "DELETE",
            });
            showAlert("Tarea eliminada y dependencias desvinculadas.", "success");
            await refreshData();
          }
        } else {
          throw err;
        }
      }
    }
  } catch (err) {
    showAlert(err.message, "error");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("task-form").addEventListener("submit", handleFormSubmit);
  document.getElementById("cancel-edit-btn").addEventListener("click", resetForm);
  document.getElementById("tasks-container").addEventListener("click", handleTaskAction);

  for (const id of ["filter-status", "filter-priority", "filter-overdue"]) {
    document.getElementById(id).addEventListener("change", () => {
      refreshData().catch((err) => showAlert(err.message, "error"));
    });
  }
  document.getElementById("filter-search").addEventListener("input", () => {
    refreshData().catch((err) => showAlert(err.message, "error"));
  });

  refreshData().catch((err) => showAlert(err.message, "error"));
});
