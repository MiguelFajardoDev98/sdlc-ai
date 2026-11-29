(() => {
  "use strict";

  const ETIQUETAS_ESTADO = {
    pendiente: "Pendiente",
    en_progreso: "En progreso",
    completada: "Completada",
  };

  const ETIQUETAS_PRIORIDAD = {
    baja: "Baja",
    media: "Media",
    alta: "Alta",
  };

  let todasLasTareas = [];
  let tareaEditandoId = null;

  const form = document.getElementById("tarea-form");
  const formTitulo = document.getElementById("form-titulo");
  const campoId = document.getElementById("campo-id");
  const campoTitulo = document.getElementById("campo-titulo");
  const campoDescripcion = document.getElementById("campo-descripcion");
  const campoPrioridad = document.getElementById("campo-prioridad");
  const campoEstado = document.getElementById("campo-estado");
  const campoFecha = document.getElementById("campo-fecha");
  const campoEtiquetas = document.getElementById("campo-etiquetas");
  const selectorDeps = document.getElementById("selector-dependencias");
  const btnGuardar = document.getElementById("btn-guardar");
  const btnCancelarEdicion = document.getElementById("btn-cancelar-edicion");

  const filtroBusqueda = document.getElementById("filtro-busqueda");
  const filtroEstado = document.getElementById("filtro-estado");
  const filtroPrioridad = document.getElementById("filtro-prioridad");
  const filtroVencidas = document.getElementById("filtro-vencidas");
  const btnLimpiarFiltros = document.getElementById("btn-limpiar-filtros");

  const listaTareasEl = document.getElementById("lista-tareas");
  const contadorResultadosEl = document.getElementById("contador-resultados");
  const toastContainer = document.getElementById("toast-container");

  function escaparHtml(texto) {
    const div = document.createElement("div");
    div.textContent = texto ?? "";
    return div.innerHTML;
  }

  function mostrarToast(mensaje, tipo = "info") {
    const toast = document.createElement("div");
    toast.className = `toast toast-${tipo}`;
    toast.textContent = mensaje;
    toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 4500);
  }

  async function apiFetch(url, opciones = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opciones.headers || {}) },
      ...opciones,
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      throw new Error(data.error || `Error HTTP ${resp.status}`);
    }
    return data;
  }

  async function cargarResumen() {
    const resumen = await apiFetch("/api/resumen");
    document.getElementById("stat-total").textContent = resumen.total;
    document.getElementById("stat-pendiente").textContent = resumen.por_estado.pendiente ?? 0;
    document.getElementById("stat-progreso").textContent = resumen.por_estado.en_progreso ?? 0;
    document.getElementById("stat-completada").textContent = resumen.por_estado.completada ?? 0;
    document.getElementById("stat-vencidas").textContent = resumen.vencidas ?? 0;
    document.getElementById("stat-bloqueadas").textContent = resumen.bloqueadas ?? 0;

    document.getElementById("prio-alta").textContent = resumen.por_prioridad.alta ?? 0;
    document.getElementById("prio-media").textContent = resumen.por_prioridad.media ?? 0;
    document.getElementById("prio-baja").textContent = resumen.por_prioridad.baja ?? 0;

    const pct = resumen.porcentaje_completado ?? 0;
    document.getElementById("resumen-porcentaje").textContent = `${pct}%`;
    document.getElementById("progress-bar-fill").style.width = `${pct}%`;
    document.getElementById("progress-bar-wrap").setAttribute("aria-valuenow", String(pct));

    const tarjetaVencida = document.querySelector(".stat-vencida");
    tarjetaVencida.classList.toggle("has-overdue", (resumen.vencidas ?? 0) > 0);
  }

  function renderizarSelectorDependencias(seleccionadas = []) {
    const disponibles = todasLasTareas.filter((t) => t.id !== tareaEditandoId);
    if (disponibles.length === 0) {
      selectorDeps.innerHTML = '<p class="empty-hint">No hay otras tareas disponibles todavía.</p>';
      return;
    }
    const setSel = new Set(seleccionadas);
    selectorDeps.innerHTML = disponibles
      .map((t) => {
        const checked = setSel.has(t.id) ? "checked" : "";
        const estadoTexto = ETIQUETAS_ESTADO[t.estado] || t.estado;
        return `
          <label class="dep-option">
            <input type="checkbox" name="dependencia_item" value="${escaparHtml(t.id)}" ${checked} />
            <span><strong>${escaparHtml(t.titulo)}</strong> <small class="task-id">${escaparHtml(t.id)}</small> · <em>${escaparHtml(estadoTexto)}</em></span>
          </label>
        `;
      })
      .join("");
  }

  function obtenerDependenciasMarcadas() {
    return Array.from(selectorDeps.querySelectorAll('input[name="dependencia_item"]:checked')).map(
      (el) => el.value
    );
  }

  async function cargarTareasFiltradas() {
    const params = new URLSearchParams();
    if (filtroEstado.value) params.set("estado", filtroEstado.value);
    if (filtroPrioridad.value) params.set("prioridad", filtroPrioridad.value);
    if (filtroBusqueda.value.trim()) params.set("busqueda", filtroBusqueda.value.trim());
    if (filtroVencidas.checked) params.set("solo_vencidas", "true");

    const query = params.toString();
    const url = query ? `/api/tareas?${query}` : "/api/tareas";
    const data = await apiFetch(url);
    renderizarLista(data.tareas || []);
  }

  async function refrescarTodo() {
    const marcadasActuales = obtenerDependenciasMarcadas();
    const [todasResp] = await Promise.all([
      apiFetch("/api/tareas"),
      cargarResumen(),
      cargarTareasFiltradas(),
    ]);
    todasLasTareas = todasResp.tareas || [];
    renderizarSelectorDependencias(marcadasActuales);
  }

  function renderizarLista(tareas) {
    contadorResultadosEl.textContent =
      tareas.length === 1 ? "Mostrando 1 tarea" : `Mostrando ${tareas.length} tareas`;

    if (tareas.length === 0) {
      listaTareasEl.innerHTML = `
        <div class="empty-state">
          <p>No hay tareas que coincidan con los criterios actuales.</p>
          <small>Crea una nueva tarea en el panel izquierdo o ajusta los filtros.</small>
        </div>
      `;
      return;
    }

    listaTareasEl.innerHTML = tareas
      .map((t) => {
        const clasesCard = ["task-card"];
        if (t.estado === "completada") clasesCard.push("task-completed");
        if (t.vencida) clasesCard.push("task-overdue");

        const badgeVencida = t.vencida ? '<span class="pill pill-vencida">Vencida</span>' : "";
        const badgeBloqueada = t.bloqueada
          ? '<span class="pill pill-bloqueada">Bloqueada por dependencias</span>'
          : "";

        const etiquetasHtml = (t.etiquetas || [])
          .map((et) => `<span class="pill pill-tag">#${escaparHtml(et)}</span>`)
          .join("");

        const depsDetalle = t.dependencias_detalle || [];
        const depsHtml =
          depsDetalle.length > 0
            ? `
            <div class="task-deps">
              <strong>Depende de:</strong>
              ${depsDetalle
                .map((d) => {
                  const ok = d.estado === "completada";
                  return `<span class="dep-chip ${ok ? "done" : "pending"}">${ok ? "✓" : "⏳"} ${escaparHtml(d.titulo)} (${escaparHtml(d.id)})</span>`;
                })
                .join("")}
            </div>
          `
            : "";

        const fechaTexto = t.fecha_limite ? `📅 Límite: ${escaparHtml(t.fecha_limite)}` : "📅 Sin fecha límite";

        const botonCompletar =
          t.estado !== "completada"
            ? `<button type="button" class="btn btn-success btn-sm ${t.bloqueada ? "is-locked" : ""}" data-accion="completar" data-id="${escaparHtml(t.id)}">
                ${t.bloqueada ? "🔒 Completar (bloqueada)" : "✓ Completar"}
              </button>`
            : `<button type="button" class="btn btn-ghost btn-sm" data-accion="reabrir" data-id="${escaparHtml(t.id)}">
                ↺ Reabrir
              </button>`;

        return `
          <article class="${clasesCard.join(" ")}">
            <div class="task-header">
              <div class="task-title-wrap">
                <h3 class="task-title">${escaparHtml(t.titulo)}</h3>
                <span class="task-id">${escaparHtml(t.id)}</span>
              </div>
              <div class="task-badges">
                <span class="pill pill-${escaparHtml(t.prioridad)}">${escaparHtml(ETIQUETAS_PRIORIDAD[t.prioridad] || t.prioridad)}</span>
                <span class="pill pill-${escaparHtml(t.estado)}">${escaparHtml(ETIQUETAS_ESTADO[t.estado] || t.estado)}</span>
                ${badgeVencida}
                ${badgeBloqueada}
              </div>
            </div>

            ${t.descripcion ? `<p class="task-desc">${escaparHtml(t.descripcion)}</p>` : ""}

            <div class="task-meta">
              <span>${fechaTexto}</span>
              ${etiquetasHtml}
            </div>

            ${depsHtml}

            <div class="task-actions">
              ${botonCompletar}
              <button type="button" class="btn btn-ghost btn-sm" data-accion="editar" data-id="${escaparHtml(t.id)}">
                ✎ Editar
              </button>
              <button type="button" class="btn btn-danger btn-sm" data-accion="eliminar" data-id="${escaparHtml(t.id)}">
                🗑 Eliminar
              </button>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function limpiarFormulario() {
    tareaEditandoId = null;
    campoId.value = "";
    form.reset();
    campoPrioridad.value = "media";
    campoEstado.value = "pendiente";
    formTitulo.textContent = "Nueva tarea";
    btnGuardar.textContent = "Crear tarea";
    btnCancelarEdicion.classList.add("hidden");
    renderizarSelectorDependencias([]);
  }

  function cargarEnFormulario(tareaId) {
    const tarea = todasLasTareas.find((t) => t.id === tareaId);
    if (!tarea) return;

    tareaEditandoId = tarea.id;
    campoId.value = tarea.id;
    campoTitulo.value = tarea.titulo;
    campoDescripcion.value = tarea.descripcion || "";
    campoPrioridad.value = tarea.prioridad;
    campoEstado.value = tarea.estado;
    campoFecha.value = tarea.fecha_limite || "";
    campoEtiquetas.value = (tarea.etiquetas || []).join(", ");

    formTitulo.textContent = `Editar tarea (${tarea.id})`;
    btnGuardar.textContent = "Guardar cambios";
    btnCancelarEdicion.classList.remove("hidden");
    renderizarSelectorDependencias(tarea.dependencias || []);
    campoTitulo.focus();
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const etiquetas = campoEtiquetas.value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const payload = {
      titulo: campoTitulo.value.trim(),
      descripcion: campoDescripcion.value.trim(),
      prioridad: campoPrioridad.value,
      estado: campoEstado.value,
      fecha_limite: campoFecha.value || null,
      etiquetas,
      dependencias: obtenerDependenciasMarcadas(),
    };

    try {
      if (tareaEditandoId) {
        await apiFetch(`/api/tareas/${encodeURIComponent(tareaEditandoId)}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        mostrarToast("Tarea actualizada correctamente.", "success");
      } else {
        await apiFetch("/api/tareas", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        mostrarToast("Tarea creada correctamente.", "success");
      }
      limpiarFormulario();
      await refrescarTodo();
    } catch (err) {
      mostrarToast(err.message, "error");
    }
  });

  btnCancelarEdicion.addEventListener("click", () => {
    limpiarFormulario();
  });

  listaTareasEl.addEventListener("click", async (e) => {
    const btn = e.target.closest("button[data-accion]");
    if (!btn) return;
    const accion = btn.dataset.accion;
    const id = btn.dataset.id;

    try {
      if (accion === "completar") {
        await apiFetch(`/api/tareas/${encodeURIComponent(id)}/completar`, { method: "POST" });
        mostrarToast("¡Tarea marcada como completada!", "success");
        await refrescarTodo();
      } else if (accion === "reabrir") {
        await apiFetch(`/api/tareas/${encodeURIComponent(id)}`, {
          method: "PATCH",
          body: JSON.stringify({ estado: "pendiente" }),
        });
        mostrarToast("Tarea reabierta a estado pendiente.", "success");
        await refrescarTodo();
      } else if (accion === "editar") {
        cargarEnFormulario(id);
      } else if (accion === "eliminar") {
        const tarea = todasLasTareas.find((t) => t.id === id);
        const nombre = tarea ? `"${tarea.titulo}"` : id;
        if (!window.confirm(`¿Eliminar la tarea ${nombre}?`)) return;
        await apiFetch(`/api/tareas/${encodeURIComponent(id)}`, { method: "DELETE" });
        if (tareaEditandoId === id) {
          limpiarFormulario();
        }
        mostrarToast("Tarea eliminada.", "success");
        await refrescarTodo();
      }
    } catch (err) {
      mostrarToast(err.message, "error");
    }
  });

  let timerBusqueda = null;
  filtroBusqueda.addEventListener("input", () => {
    clearTimeout(timerBusqueda);
    timerBusqueda = setTimeout(() => {
      cargarTareasFiltradas().catch((err) => mostrarToast(err.message, "error"));
    }, 180);
  });

  [filtroEstado, filtroPrioridad, filtroVencidas].forEach((el) => {
    el.addEventListener("change", () => {
      cargarTareasFiltradas().catch((err) => mostrarToast(err.message, "error"));
    });
  });

  btnLimpiarFiltros.addEventListener("click", () => {
    filtroBusqueda.value = "";
    filtroEstado.value = "";
    filtroPrioridad.value = "";
    filtroVencidas.checked = false;
    cargarTareasFiltradas().catch((err) => mostrarToast(err.message, "error"));
  });

  refrescarTodo().catch((err) => {
    mostrarToast(`Error inicializando la aplicación: ${err.message}`, "error");
  });
})();
