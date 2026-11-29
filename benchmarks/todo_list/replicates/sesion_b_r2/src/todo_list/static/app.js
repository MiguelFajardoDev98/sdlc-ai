(() => {
  "use strict";

  const state = {
    allTasks: [],
    filteredTasks: [],
    editingId: null,
  };

  const PRIORITY_LABELS = {
    alta: "Alta",
    media: "Media",
    baja: "Baja",
  };

  const STATUS_LABELS = {
    pendiente: "Pendiente",
    en_progreso: "En progreso",
    completada: "Completada",
  };

  const els = {
    form: document.getElementById("task-form"),
    formTitle: document.getElementById("form-title"),
    taskId: document.getElementById("task-id"),
    title: document.getElementById("title"),
    description: document.getElementById("description"),
    priority: document.getElementById("priority"),
    status: document.getElementById("status"),
    dueDate: document.getElementById("due_date"),
    tags: document.getElementById("tags"),
    depsPicker: document.getElementById("dependencies-picker"),
    submitBtn: document.getElementById("submit-btn"),
    cancelEditBtn: document.getElementById("cancel-edit-btn"),
    filterQuery: document.getElementById("filter-query"),
    filterStatus: document.getElementById("filter-status"),
    filterPriority: document.getElementById("filter-priority"),
    filterTag: document.getElementById("filter-tag"),
    clearFiltersBtn: document.getElementById("clear-filters-btn"),
    tasksContainer: document.getElementById("tasks-container"),
    tasksCountLabel: document.getElementById("tasks-count-label"),
    alertBanner: document.getElementById("alert-banner"),
    statTotal: document.getElementById("stat-total"),
    statPendiente: document.getElementById("stat-pendiente"),
    statEnProgreso: document.getElementById("stat-en-progreso"),
    statCompletada: document.getElementById("stat-completada"),
    statOverdue: document.getElementById("stat-overdue"),
    statBlocked: document.getElementById("stat-blocked"),
    statRate: document.getElementById("stat-rate"),
    progressFill: document.getElementById("progress-fill"),
    cardOverdue: document.getElementById("card-overdue"),
  };

  function getLocalTodayIso() {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  }

  function showAlert(message, type = "error") {
    els.alertBanner.textContent = message;
    els.alertBanner.className = `alert-banner ${type}`;
  }

  function hideAlert() {
    els.alertBanner.className = "alert-banner hidden";
    els.alertBanner.textContent = "";
  }

  async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await response.json();
    if (!response.ok) {
      const msg = data && data.error && data.error.message
        ? data.error.message
        : "Ocurrió un error al procesar la solicitud.";
      throw new Error(msg);
    }
    return data;
  }

  async function refreshAll() {
    const params = new URLSearchParams();
    if (els.filterStatus.value) params.set("status", els.filterStatus.value);
    if (els.filterPriority.value) params.set("priority", els.filterPriority.value);
    if (els.filterQuery.value.trim()) params.set("query", els.filterQuery.value.trim());
    if (els.filterTag.value.trim()) params.set("tag", els.filterTag.value.trim());

    const querySuffix = params.toString() ? `?${params.toString()}` : "";
    const todayIso = getLocalTodayIso();

    const [allData, filteredData, summaryData] = await Promise.all([
      apiRequest("/api/tasks"),
      apiRequest(`/api/tasks${querySuffix}`),
      apiRequest(`/api/summary?reference_date=${encodeURIComponent(todayIso)}`),
    ]);

    state.allTasks = allData.tasks || [];
    state.filteredTasks = filteredData.tasks || [];
    renderSummary(summaryData.summary);
    renderDependenciesPicker(getSelectedDependencies());
    renderTasksList();
  }

  function renderSummary(summary) {
    els.statTotal.textContent = String(summary.total);
    els.statPendiente.textContent = String(summary.by_status.pendiente || 0);
    els.statEnProgreso.textContent = String(summary.by_status.en_progreso || 0);
    els.statCompletada.textContent = String(summary.by_status.completada || 0);
    els.statOverdue.textContent = String(summary.overdue);
    els.statBlocked.textContent = String(summary.blocked);
    els.statRate.textContent = `${summary.completion_rate}%`;
    els.progressFill.style.width = `${summary.completion_rate}%`;

    if (summary.overdue > 0) {
      els.cardOverdue.classList.add("has-overdue");
    } else {
      els.cardOverdue.classList.remove("has-overdue");
    }
  }

  function getSelectedDependencies() {
    const boxes = els.depsPicker.querySelectorAll("input[type='checkbox']:checked");
    return Array.from(boxes).map((box) => box.value);
  }

  function renderDependenciesPicker(selectedIds) {
    els.depsPicker.textContent = "";
    const selectedSet = new Set(selectedIds);
    const available = state.allTasks.filter((task) => task.id !== state.editingId);

    if (available.length === 0) {
      const empty = document.createElement("p");
      empty.className = "muted-text";
      empty.textContent = "No hay otras tareas disponibles.";
      els.depsPicker.appendChild(empty);
      return;
    }

    available.forEach((task) => {
      const label = document.createElement("label");
      label.className = "dep-option";

      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = task.id;
      checkbox.checked = selectedSet.has(task.id);

      const text = document.createElement("span");
      text.textContent = `${task.title} [${STATUS_LABELS[task.status] || task.status}]`;

      label.appendChild(checkbox);
      label.appendChild(text);
      els.depsPicker.appendChild(label);
    });
  }

  function renderTasksList() {
    els.tasksContainer.textContent = "";
    const count = state.filteredTasks.length;
    els.tasksCountLabel.textContent = count === 1
      ? "1 tarea mostrada"
      : `${count} tareas mostradas`;

    if (count === 0) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = "No hay tareas que coincidan con los filtros actuales.";
      els.tasksContainer.appendChild(empty);
      return;
    }

    const taskById = new Map(state.allTasks.map((item) => [item.id, item]));
    const todayIso = getLocalTodayIso();

    state.filteredTasks.forEach((task) => {
      const isCompleted = task.status === "completada";
      const isOverdue = !isCompleted && Boolean(task.due_date) && task.due_date < todayIso;
      const pendingDeps = (task.depends_on || [])
        .map((depId) => taskById.get(depId))
        .filter((dep) => dep && dep.status !== "completada");
      const isBlocked = !isCompleted && pendingDeps.length > 0;

      const card = document.createElement("article");
      card.className = "task-card";
      if (isCompleted) card.classList.add("is-completed");
      if (isOverdue) card.classList.add("is-overdue");

      const header = document.createElement("div");
      header.className = "task-card-header";

      const title = document.createElement("h3");
      title.className = "task-title";
      title.textContent = task.title;

      const badges = document.createElement("div");
      badges.className = "badges";
      badges.appendChild(makeBadge(`Prioridad: ${PRIORITY_LABELS[task.priority] || task.priority}`, `badge-prio-${task.priority}`));
      badges.appendChild(makeBadge(STATUS_LABELS[task.status] || task.status, `badge-status-${task.status}`));
      if (isOverdue) badges.appendChild(makeBadge("Vencida", "badge-overdue"));
      if (isBlocked) badges.appendChild(makeBadge("Bloqueada", "badge-blocked"));

      header.appendChild(title);
      header.appendChild(badges);
      card.appendChild(header);

      if (task.description) {
        const desc = document.createElement("p");
        desc.className = "task-description";
        desc.textContent = task.description;
        card.appendChild(desc);
      }

      const details = document.createElement("div");
      details.className = "task-details";

      const dueSpan = document.createElement("span");
      dueSpan.textContent = task.due_date ? `Fecha límite: ${task.due_date}` : "Sin fecha límite";
      details.appendChild(dueSpan);

      if (task.depends_on && task.depends_on.length > 0) {
        const depNames = task.depends_on
          .map((depId) => {
            const dep = taskById.get(depId);
            return dep ? `${dep.title} (${STATUS_LABELS[dep.status] || dep.status})` : depId;
          })
          .join(", ");
        const depSpan = document.createElement("span");
        depSpan.textContent = `Depende de: ${depNames}`;
        details.appendChild(depSpan);
      }
      card.appendChild(details);

      if (task.tags && task.tags.length > 0) {
        const tagsRow = document.createElement("div");
        tagsRow.className = "tags-row";
        task.tags.forEach((tag) => {
          const chip = document.createElement("span");
          chip.className = "tag-chip";
          chip.textContent = `#${tag}`;
          tagsRow.appendChild(chip);
        });
        card.appendChild(tagsRow);
      }

      const actions = document.createElement("div");
      actions.className = "task-actions";

      if (!isCompleted) {
        const completeBtn = document.createElement("button");
        completeBtn.type = "button";
        completeBtn.className = "btn btn-success btn-sm";
        completeBtn.textContent = "Completar";
        completeBtn.addEventListener("click", () => handleComplete(task.id));
        actions.appendChild(completeBtn);
      }

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn btn-secondary btn-sm";
      editBtn.textContent = "Editar";
      editBtn.addEventListener("click", () => startEditing(task));
      actions.appendChild(editBtn);

      const deleteBtn = document.createElement("button");
      deleteBtn.type = "button";
      deleteBtn.className = "btn btn-danger btn-sm";
      deleteBtn.textContent = "Eliminar";
      deleteBtn.addEventListener("click", () => handleDelete(task.id));
      actions.appendChild(deleteBtn);

      card.appendChild(actions);
      els.tasksContainer.appendChild(card);
    });
  }

  function makeBadge(label, extraClass) {
    const span = document.createElement("span");
    span.className = `badge ${extraClass}`;
    span.textContent = label;
    return span;
  }

  function startEditing(task) {
    hideAlert();
    state.editingId = task.id;
    els.formTitle.textContent = "Editar tarea";
    els.submitBtn.textContent = "Guardar cambios";
    els.cancelEditBtn.classList.remove("hidden");

    els.taskId.value = task.id;
    els.title.value = task.title;
    els.description.value = task.description || "";
    els.priority.value = task.priority;
    els.status.value = task.status;
    els.dueDate.value = task.due_date || "";
    els.tags.value = (task.tags || []).join(", ");
    renderDependenciesPicker(task.depends_on || []);
    els.title.focus();
  }

  function resetForm() {
    state.editingId = null;
    els.form.reset();
    els.taskId.value = "";
    els.priority.value = "media";
    els.status.value = "pendiente";
    els.formTitle.textContent = "Nueva tarea";
    els.submitBtn.textContent = "Crear tarea";
    els.cancelEditBtn.classList.add("hidden");
    renderDependenciesPicker([]);
  }

  async function handleFormSubmit(event) {
    event.preventDefault();
    hideAlert();

    const tags = els.tags.value
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

    const payload = {
      title: els.title.value,
      description: els.description.value,
      priority: els.priority.value,
      status: els.status.value,
      due_date: els.dueDate.value ? els.dueDate.value : null,
      tags,
      depends_on: getSelectedDependencies(),
    };

    try {
      if (state.editingId) {
        await apiRequest(`/api/tasks/${encodeURIComponent(state.editingId)}`, {
          method: "PATCH",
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
      await refreshAll();
    } catch (error) {
      showAlert(error.message, "error");
    }
  }

  async function handleComplete(taskId) {
    hideAlert();
    try {
      await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}/complete`, {
        method: "POST",
        body: "{}",
      });
      showAlert("Tarea marcada como completada.", "success");
      await refreshAll();
    } catch (error) {
      showAlert(error.message, "error");
    }
  }

  async function handleDelete(taskId) {
    hideAlert();
    try {
      await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}`, {
        method: "DELETE",
      });
      if (state.editingId === taskId) {
        resetForm();
      }
      showAlert("Tarea eliminada correctamente.", "success");
      await refreshAll();
    } catch (error) {
      showAlert(error.message, "error");
    }
  }

  function bindEvents() {
    els.form.addEventListener("submit", handleFormSubmit);
    els.cancelEditBtn.addEventListener("click", () => {
      hideAlert();
      resetForm();
    });
    [els.filterStatus, els.filterPriority].forEach((select) => {
      select.addEventListener("change", () => refreshAll().catch((err) => showAlert(err.message)));
    });
    [els.filterQuery, els.filterTag].forEach((input) => {
      input.addEventListener("input", () => refreshAll().catch((err) => showAlert(err.message)));
    });
    els.clearFiltersBtn.addEventListener("click", () => {
      els.filterQuery.value = "";
      els.filterStatus.value = "";
      els.filterPriority.value = "";
      els.filterTag.value = "";
      refreshAll().catch((err) => showAlert(err.message));
    });
  }

  bindEvents();
  refreshAll().catch((error) => showAlert(error.message, "error"));
})();
