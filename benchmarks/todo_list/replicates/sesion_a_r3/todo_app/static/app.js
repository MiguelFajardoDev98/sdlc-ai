(() => {
  "use strict";

  const ESTADO_LABELS = {
    pendiente: "Pendiente",
    en_progreso: "En progreso",
    completada: "Completada",
  };

  const PRIORIDAD_LABELS = {
    baja: "Baja",
    media: "Media",
    alta: "Alta",
  };

  const state = {
    allTasks: [],
    filteredTasks: [],
    editingId: null,
    activeTag: "",
  };

  const el = {
    form: document.getElementById("task-form"),
    formTitle: document.getElementById("form-title"),
    taskId: document.getElementById("task-id"),
    titulo: document.getElementById("titulo"),
    descripcion: document.getElementById("descripcion"),
    prioridad: document.getElementById("prioridad"),
    estado: document.getElementById("estado"),
    fechaLimite: document.getElementById("fecha_limite"),
    etiquetas: document.getElementById("etiquetas"),
    depsList: document.getElementById("dependencies-list"),
    btnSubmit: document.getElementById("btn-submit"),
    btnCancelEdit: document.getElementById("btn-cancel-edit"),
    filtroBusqueda: document.getElementById("filtro-busqueda"),
    filtroEstado: document.getElementById("filtro-estado"),
    filtroPrioridad: document.getElementById("filtro-prioridad"),
    filtroVencidas: document.getElementById("filtro-vencidas"),
    btnClearFilters: document.getElementById("btn-clear-filters"),
    activeTagBanner: document.getElementById("active-tag-banner"),
    activeTagLabel: document.getElementById("active-tag-label"),
    btnClearTag: document.getElementById("btn-clear-tag"),
    tasksContainer: document.getElementById("tasks-container"),
    toastContainer: document.getElementById("toast-container"),
    statTotal: document.getElementById("stat-total"),
    statPendientes: document.getElementById("stat-pendientes"),
    statEnProgreso: document.getElementById("stat-en-progreso"),
    statCompletadas: document.getElementById("stat-completadas"),
    statVencidas: document.getElementById("stat-vencidas"),
    statBloqueadas: document.getElementById("stat-bloqueadas"),
    statPorcentaje: document.getElementById("stat-porcentaje"),
    progressFill: document.getElementById("progress-fill"),
    statPrioAlta: document.getElementById("stat-prio-alta"),
    statPrioMedia: document.getElementById("stat-prio-media"),
    statPrioBaja: document.getElementById("stat-prio-baja"),
  };

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text == null ? "" : String(text);
    return div.innerHTML;
  }

  function showToast(message, type = "info") {
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.textContent = message;
    el.toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 4200);
  }

  async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      ...options,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.error || "Ocurrió un error al procesar la solicitud.");
    }
    return data;
  }

  function buildFilterQuery() {
    const params = new URLSearchParams();
    if (el.filtroEstado.value) {
      params.set("estado", el.filtroEstado.value);
    }
    if (el.filtroPrioridad.value) {
      params.set("prioridad", el.filtroPrioridad.value);
    }
    if (el.filtroBusqueda.value.trim()) {
      params.set("busqueda", el.filtroBusqueda.value.trim());
    }
    if (state.activeTag) {
      params.set("etiqueta", state.activeTag);
    }
    if (el.filtroVencidas.checked) {
      params.set("solo_vencidas", "true");
    }
    const query = params.toString();
    return query ? `?${query}` : "";
  }

  async function refreshAll() {
    try {
      const query = buildFilterQuery();
      const [allData, filteredData, summary] = await Promise.all([
        apiRequest("/api/tasks"),
        query ? apiRequest(`/api/tasks${query}`) : Promise.resolve(null),
        apiRequest("/api/summary"),
      ]);

      state.allTasks = allData.tasks || [];
      state.filteredTasks = filteredData ? (filteredData.tasks || []) : state.allTasks;

      renderSummary(summary);
      renderDependenciesPicker();
      renderTasks();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderSummary(summary) {
    el.statTotal.textContent = summary.total ?? 0;
    el.statPendientes.textContent = summary.por_estado?.pendiente ?? 0;
    el.statEnProgreso.textContent = summary.por_estado?.en_progreso ?? 0;
    el.statCompletadas.textContent = summary.por_estado?.completada ?? 0;
    el.statVencidas.textContent = summary.tareas_vencidas ?? 0;
    el.statBloqueadas.textContent = summary.tareas_bloqueadas ?? 0;

    const pct = summary.porcentaje_completado ?? 0;
    el.statPorcentaje.textContent = `${pct}%`;
    el.progressFill.style.width = `${pct}%`;

    el.statPrioAlta.textContent = summary.por_prioridad?.alta ?? 0;
    el.statPrioMedia.textContent = summary.por_prioridad?.media ?? 0;
    el.statPrioBaja.textContent = summary.por_prioridad?.baja ?? 0;
  }

  function getCheckedDependencies() {
    const inputs = el.depsList.querySelectorAll('input[type="checkbox"]:checked');
    return Array.from(inputs).map((input) => input.value);
  }

  function renderDependenciesPicker(selectedIds = null) {
    const currentSelected = new Set(
      selectedIds !== null ? selectedIds : getCheckedDependencies()
    );
    const available = state.allTasks.filter((t) => t.id !== state.editingId);

    if (available.length === 0) {
      el.depsList.innerHTML = '<p class="muted-empty">No hay otras tareas disponibles todavía.</p>';
      return;
    }

    el.depsList.innerHTML = available
      .map((task) => {
        const checked = currentSelected.has(task.id) ? "checked" : "";
        const statusTag = ESTADO_LABELS[task.estado] || task.estado;
        return `
          <label class="dep-option">
            <input type="checkbox" value="${escapeHtml(task.id)}" ${checked}>
            <span>${escapeHtml(task.titulo)} <small>(${escapeHtml(statusTag)})</small></span>
          </label>
        `;
      })
      .join("");
  }

  function renderTasks() {
    if (state.activeTag) {
      el.activeTagBanner.classList.remove("hidden");
      el.activeTagLabel.textContent = `#${state.activeTag}`;
    } else {
      el.activeTagBanner.classList.add("hidden");
    }

    if (state.filteredTasks.length === 0) {
      el.tasksContainer.innerHTML = `
        <div class="empty-state">
          <p>No se encontraron tareas con los criterios actuales.</p>
        </div>
      `;
      return;
    }

    el.tasksContainer.innerHTML = state.filteredTasks
      .map((task) => {
        const cardClasses = [
          "task-card",
          task.estado === "completada" ? "is-completed" : "",
          task.vencida ? "is-overdue" : "",
        ]
          .filter(Boolean)
          .join(" ");

        const tagsHtml = (task.etiquetas || [])
          .map(
            (tag) =>
              `<button type="button" class="tag-chip" data-tag="${escapeHtml(tag)}">#${escapeHtml(tag)}</button>`
          )
          .join("");

        const depsHtml =
          task.dependencias_info && task.dependencias_info.length > 0
            ? `
              <div class="task-deps">
                <strong>Depende de:</strong>
                <div class="dep-items">
                  ${task.dependencias_info
                    .map((dep) => {
                      const done = dep.estado === "completada";
                      return `<span class="dep-badge ${done ? "done" : "pending"}">${done ? "✓" : "⏳"} ${escapeHtml(dep.titulo)}</span>`;
                    })
                    .join("")}
                </div>
              </div>
            `
            : "";

        const nextStatusBtn =
          task.estado === "pendiente"
            ? `<button type="button" class="btn btn-outline btn-sm" data-action="in-progress" data-id="${escapeHtml(task.id)}">Iniciar</button>`
            : task.estado === "completada"
              ? `<button type="button" class="btn btn-outline btn-sm" data-action="reopen" data-id="${escapeHtml(task.id)}">Reabrir</button>`
              : "";

        const completeBtn =
          task.estado !== "completada"
            ? `<button type="button" class="btn btn-success btn-sm" data-action="complete" data-id="${escapeHtml(task.id)}">Completar</button>`
            : "";

        return `
          <article class="${cardClasses}">
            <div class="task-top">
              <h3 class="task-title">${escapeHtml(task.titulo)}</h3>
              <div class="badges">
                <span class="pill pill-${escapeHtml(task.prioridad)}">${escapeHtml(PRIORIDAD_LABELS[task.prioridad] || task.prioridad)}</span>
                <span class="pill pill-${escapeHtml(task.estado)}">${escapeHtml(ESTADO_LABELS[task.estado] || task.estado)}</span>
                ${task.vencida ? '<span class="pill pill-vencida">Vencida</span>' : ""}
                ${task.bloqueada ? '<span class="pill pill-bloqueada">Bloqueada</span>' : ""}
              </div>
            </div>

            ${task.descripcion ? `<p class="task-desc">${escapeHtml(task.descripcion)}</p>` : ""}

            <div class="task-meta">
              <span>${task.fecha_limite ? `📅 Límite: <strong>${escapeHtml(task.fecha_limite)}</strong>` : "Sin fecha límite"}</span>
              ${tagsHtml}
            </div>

            ${depsHtml}

            <div class="task-actions">
              ${completeBtn}
              ${nextStatusBtn}
              <button type="button" class="btn btn-outline btn-sm" data-action="edit" data-id="${escapeHtml(task.id)}">Editar</button>
              <button type="button" class="btn btn-danger btn-sm" data-action="delete" data-id="${escapeHtml(task.id)}">Eliminar</button>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function resetForm() {
    state.editingId = null;
    el.taskId.value = "";
    el.form.reset();
    el.prioridad.value = "media";
    el.estado.value = "pendiente";
    el.formTitle.textContent = "Nueva tarea";
    el.btnSubmit.textContent = "Crear tarea";
    el.btnCancelEdit.classList.add("hidden");
    renderDependenciesPicker([]);
  }

  function startEdit(taskId) {
    const task = state.allTasks.find((t) => t.id === taskId);
    if (!task) return;
    state.editingId = task.id;
    el.taskId.value = task.id;
    el.titulo.value = task.titulo;
    el.descripcion.value = task.descripcion || "";
    el.prioridad.value = task.prioridad;
    el.estado.value = task.estado;
    el.fechaLimite.value = task.fecha_limite || "";
    el.etiquetas.value = (task.etiquetas || []).join(", ");
    el.formTitle.textContent = "Editar tarea";
    el.btnSubmit.textContent = "Guardar cambios";
    el.btnCancelEdit.classList.remove("hidden");
    renderDependenciesPicker(task.dependencias || []);
    el.titulo.focus();
  }

  async function handleFormSubmit(event) {
    event.preventDefault();
    const etiquetas = el.etiquetas.value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const payload = {
      titulo: el.titulo.value,
      descripcion: el.descripcion.value,
      prioridad: el.prioridad.value,
      estado: el.estado.value,
      fecha_limite: el.fechaLimite.value || null,
      etiquetas,
      dependencias: getCheckedDependencies(),
    };

    try {
      if (state.editingId) {
        await apiRequest(`/api/tasks/${encodeURIComponent(state.editingId)}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showToast("Tarea actualizada correctamente.", "success");
      } else {
        await apiRequest("/api/tasks", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        showToast("Tarea creada correctamente.", "success");
      }
      resetForm();
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function handleTaskAction(event) {
    const tagBtn = event.target.closest("[data-tag]");
    if (tagBtn) {
      state.activeTag = tagBtn.dataset.tag || "";
      await refreshAll();
      return;
    }

    const actionBtn = event.target.closest("[data-action]");
    if (!actionBtn) return;

    const action = actionBtn.dataset.action;
    const taskId = actionBtn.dataset.id;
    if (!taskId) return;

    try {
      if (action === "complete") {
        await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}/complete`, {
          method: "POST",
        });
        showToast("Tarea marcada como completada.", "success");
      } else if (action === "in-progress") {
        await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}`, {
          method: "PATCH",
          body: JSON.stringify({ estado: "en_progreso" }),
        });
        showToast("Tarea movida a 'En progreso'.", "info");
      } else if (action === "reopen") {
        await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}`, {
          method: "PATCH",
          body: JSON.stringify({ estado: "pendiente" }),
        });
        showToast("Tarea reabierta como 'Pendiente'.", "info");
      } else if (action === "edit") {
        startEdit(taskId);
        return;
      } else if (action === "delete") {
        if (!window.confirm("¿Seguro que deseas eliminar esta tarea?")) {
          return;
        }
        await apiRequest(`/api/tasks/${encodeURIComponent(taskId)}`, {
          method: "DELETE",
        });
        if (state.editingId === taskId) {
          resetForm();
        }
        showToast("Tarea eliminada.", "info");
      }
      await refreshAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  let searchTimer = null;
  el.filtroBusqueda.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(refreshAll, 180);
  });

  el.filtroEstado.addEventListener("change", refreshAll);
  el.filtroPrioridad.addEventListener("change", refreshAll);
  el.filtroVencidas.addEventListener("change", refreshAll);

  el.btnClearFilters.addEventListener("click", () => {
    el.filtroBusqueda.value = "";
    el.filtroEstado.value = "";
    el.filtroPrioridad.value = "";
    el.filtroVencidas.checked = false;
    state.activeTag = "";
    refreshAll();
  });

  el.btnClearTag.addEventListener("click", () => {
    state.activeTag = "";
    refreshAll();
  });

  el.form.addEventListener("submit", handleFormSubmit);
  el.btnCancelEdit.addEventListener("click", resetForm);
  el.tasksContainer.addEventListener("click", handleTaskAction);

  refreshAll();
})();
