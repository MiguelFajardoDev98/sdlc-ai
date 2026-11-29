# Especificación de Requisitos de Software (SRS Draft) — Sprint 01

**Proyecto:** Aplicación de Lista de Tareas (To-Do List) con Dependencias y Panel Web  
**Versión del Borrador:** 0.2 (Subsanación de Auditoría 01)  
**Rol Responsable:** `Analyst_Agent`  
**Restricción Tecnológica Global:** Ejecución exclusiva con librería estándar de Python 3.10+ (cero dependencias externas en tiempo de ejecución).

---

## 1. Propósito y Alcance
Desarrollar una aplicación modular en Python para gestionar tareas (To-Do List) con persistencia local en formato JSON, lógica de negocio expuesta mediante capa de servicio/repositorio y servidor HTTP REST local con una interfaz gráfica web en español (HTML5, CSS3 y JavaScript vanilla servidos en `localhost`, sin dependencias ni CDNs externos).

---

## 2. Modelo de Datos de Negocio

### 2.1 Entidad `Task` (Tarea)
| Campo | Tipo | Obligatorio | Valor por defecto | Restricciones y Formato |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `str` | Sí (autogenerado) | UUID v4 (`str`) | Identificador único no vacío (36 caracteres UUID v4 estándar). |
| `title` | `str` | Sí | — | Cadena no vacía tras `.strip()`, longitud `[1, 200]` caracteres. |
| `description` | `str` | No | `""` | Cadena de texto tras `.strip()`, longitud `[0, 2000]` caracteres. |
| `priority` | `str` | No | `"media"` | Dominio cerrado: `{"baja", "media", "alta"}`. |
| `status` | `str` | No | `"pendiente"` | Dominio cerrado: `{"pendiente", "en_progreso", "completada"}`. |
| `due_date` | `str \| None` | No | `None` | Cadena vacía `""` se normaliza a `None`. Si no es `None`, fecha calendario válida `YYYY-MM-DD` (`^\d{4}-\d{2}-\d{2}$`). |
| `tags` | `list[str]` | No | `[]` | Etiquetas normalizadas con `.strip()`, longitud individual `[1, 50]`, máximo `20` etiquetas, deduplicadas *case-insensitive* preservando orden de aparición. |
| `depends_on` | `list[str]` | No | `[]` | Lista deduplicada de IDs válidos de tareas existentes de las que depende esta tarea (preservando orden). |
| `created_at` | `str` | Sí (autogenerado) | Timestamp UTC ISO 8601 | Formato exacto `YYYY-MM-DDTHH:MM:SSZ`. |
| `updated_at` | `str` | Sí (autogenerado) | Timestamp UTC ISO 8601 | Formato exacto `YYYY-MM-DDTHH:MM:SSZ`. |
| `completed_at` | `str \| None` | No | `None` | Timestamp UTC `YYYY-MM-DDTHH:MM:SSZ` si `status == "completada"`; `None` en cualquier otro estado. |

### 2.2 Entidad `TaskSummary` (Resumen Estadístico)
| Campo | Tipo | Descripción |
| :--- | :--- | :--- |
| `total` | `int` | Cantidad total de tareas registradas (`>= 0`). |
| `by_status` | `dict[str, int]` | Conteo exacto para todas las claves `{"pendiente", "en_progreso", "completada"}`. |
| `by_priority` | `dict[str, int]` | Conteo exacto para todas las claves `{"baja", "media", "alta"}`. |
| `overdue` | `int` | Conteo de tareas con `due_date is not None`, `status != "completada"` y `date.fromisoformat(due_date) < reference_date`. |
| `blocked` | `int` | Conteo de tareas con `status != "completada"` que tienen al menos una dependencia en `depends_on` con `status != "completada"`. |
| `completion_rate` | `float` | `round((completadas / total) * 100, 2)` si `total > 0`, en caso contrario `0.0`. |

---

## 3. Reglas de Frontera Explícitas (Boundary Rules)
- **BR-01 (Título):** Se aplica `.strip()`. Si `len(title) == 0` o `len(title) > 200` o el tipo no es `str`, lanzar `ValidationError` (`HTTP 400`).
- **BR-02 (Descripción):** Si `description is None` se normaliza a `""`. Si no es `str` o `len(description) > 2000`, lanzar `ValidationError` (`HTTP 400`).
- **BR-03 (Dominios cerrados):** `priority not in {"baja", "media", "alta"}` o `status not in {"pendiente", "en_progreso", "completada"}` -> `ValidationError` (`HTTP 400`).
- **BR-04 (Fecha límite):** `""` o `None` -> `None`. Si es `str`, debe coincidir con `^\d{4}-\d{2}-\d{2}$` y ser válida en `datetime.date.fromisoformat(...)`; de lo contrario `ValidationError` (`HTTP 400`).
- **BR-05 (Etiquetas):** Cada elemento debe ser `str`; tras `.strip()` debe tener `1 <= len <= 50`. Máximo `20` etiquetas únicas (comparación `tag.lower()` para deduplicar). Si excede límites o contiene etiqueta vacía -> `ValidationError` (`HTTP 400`).
- **BR-06 (Existencia de dependencias):** Cada ID en `depends_on` debe ser `str` no vacío y existir en el repositorio. Si algún ID no existe -> `ValidationError` (`HTTP 400`).
- **BR-07 (No autodependencia y DAG acíclico):**
  - Si `task.id in depends_on` -> `CircularDependencyError` (`HTTP 409`).
  - Al crear o actualizar `depends_on`, se recorre el grafo (DFS/BFS) verificando que no exista camino desde ninguna dependencia hacia `task.id` (ni ciclos directos `A <-> B` ni transitivos `A -> B -> C -> A`). Si existe ciclo -> `CircularDependencyError` (`HTTP 409`).
- **BR-08 (Bloqueo de completado y transición inversa):**
  - Al crear una tarea con `status="completada"`, actualizar a `status="completada"`, o invocar `complete_task(task_id)`: si alguna tarea `D` en `depends_on` tiene `D.status != "completada"`, se rechaza con `DependencyBlockedError` (`HTTP 409`) listando las dependencias bloqueantes. Si todas están completadas, se establece `status="completada"` y se registra `completed_at`.
  - Si una tarea `D` cambia desde `"completada"` a `"pendiente"` o `"en_progreso"` y existe al menos una tarea `C` con `status == "completada"` que depende de `D`, se rechaza con `DependencyBlockedError` (`HTTP 409`).
  - Cuando una tarea cambia de `"completada"` a `"pendiente"` o `"en_progreso"` válidamente, `completed_at` se restablece a `None`.
- **BR-09 (Eliminación e integridad referencial):**
  - Si se invoca `delete_task(task_id, force=False)` y existen tareas que incluyen `task_id` en su `depends_on`, se rechaza con `DependencyBlockedError` (`HTTP 409`).
  - Si `force=True`, se elimina `task_id` del `depends_on` de las tareas dependientes (actualizando su `updated_at`) y luego se elimina `task_id`.
- **BR-10 (Filtros, búsqueda y ordenamiento):**
  - `list_tasks(status=None, priority=None, tag=None, search=None, overdue_only=False, reference_date=None)` aplica filtros en conjunción (`AND`).
  - `tag` filtra coincidencia exacta *case-insensitive* dentro de `task.tags`.
  - `search` aplica `.strip().lower()` y busca subcadena en `title.lower()`, `description.lower()` o cualquiera de `tags`.
  - `overdue_only=True` retorna únicamente tareas vencidas respecto a `reference_date` (por defecto `date.today()`).
  - Orden determinista por defecto: `(created_at, id)` ascendente.
- **BR-11 (Persistencia JSON segura):**
  - Esquema en disco: `{"version": 1, "tasks": [...]}` codificado en UTF-8.
  - Sincronización mediante `threading.RLock` y escritura atómica con archivo temporal en el mismo directorio + `os.replace`.
  - Archivo inexistente al inicio -> almacén vacío válido.
  - Archivo JSON malformado o esquema incompatible -> `StorageError` (`HTTP 500`) sin sobrescribir el archivo existente.

---

## 4. Contrato Formal de API HTTP REST (`localhost`)

Todas las respuestas de API usan `Content-Type: application/json; charset=utf-8`.  
Formato uniforme de error:
```json
{
  "error": {
    "code": "STRING_CODE",
    "message": "Mensaje descriptivo en español",
    "details": {}
  }
}
```

| Método | Ruta | Parámetros / Body | Respuesta Exitosa | Errores Posibles |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | — | `200 OK` `{"status": "ok"}` | — |
| `GET` | `/api/summary` | Query opcional: `reference_date=YYYY-MM-DD` | `200 OK` `TaskSummary` JSON | `400` (`VALIDATION_ERROR`) |
| `GET` | `/api/tasks` | Query opcionales: `status`, `priority`, `tag`, `search`, `overdue=true\|false` | `200 OK` `{"tasks": [...], "summary": {...}}` | `400` (`VALIDATION_ERROR`) |
| `GET` | `/api/tasks/{id}` | — | `200 OK` objeto `Task` enriquecido (`is_overdue`, `is_blocked`, `blocking_dependencies`) | `404` (`TASK_NOT_FOUND`) |
| `POST` | `/api/tasks` | JSON con `title` y opcionales (`description`, `priority`, `status`, `due_date`, `tags`, `depends_on`) | `201 Created` objeto `Task` | `400` (`VALIDATION_ERROR`), `409` (`CIRCULAR_DEPENDENCY` / `DEPENDENCY_BLOCKED`), `413` (`PAYLOAD_TOO_LARGE`), `415` (`UNSUPPORTED_MEDIA_TYPE`) |
| `PUT` / `PATCH` | `/api/tasks/{id}` | JSON con campos a actualizar | `200 OK` objeto `Task` | `400`, `404`, `409`, `413`, `415` |
| `POST` | `/api/tasks/{id}/complete` | Body opcional `{}` | `200 OK` objeto `Task` | `404`, `409` (`DEPENDENCY_BLOCKED`) |
| `DELETE` | `/api/tasks/{id}` | Query opcional `force=true\|false` | `200 OK` `{"deleted": true, "id": "{id}"}` | `404`, `409` (`DEPENDENCY_BLOCKED`) |
| `GET` | `/` | — | `200 OK` `text/html; charset=utf-8` | — |
| `GET` | `/static/{asset}` | `styles.css` o `app.js` | `200 OK` CSS/JS UTF-8 | `404` |

Límite de tamaño de payload JSON en servidor: `1_048_576` bytes (`1 MiB`); si se supera -> `HTTP 413`.

---

## 5. Historias de Usuario y Criterios de Aceptación (EARS / Gherkin)

### HU-01: Crear tarea con validaciones de frontera
- **Requisito EARS:** Cuando se invoque la creación de una tarea, el sistema deberá validar BR-01 a BR-08, generar `id` UUID v4, establecer `created_at` y `updated_at` UTC, asignar `completed_at` si `status == "completada"` (previa verificación de dependencias completadas) y persistir atómicamente en JSON.
- **Gherkin:**
  - *Dado* un payload con `title="Diseñar esquema"`, `priority="alta"`, `due_date="2026-12-01"`, `tags=["backend", "Backend", "api"]`, *cuando* se crea la tarea, *entonces* se guarda con `tags=["backend", "api"]`, `status="pendiente"` y se retorna HTTP `201`.
  - *Dado* un payload con `status="completada"` y `depends_on=[id_pendiente]`, *cuando* se intenta crear, *entonces* se rechaza con `DependencyBlockedError` (`HTTP 409`).

### HU-02: Gestión de dependencias y prevención de ciclos (DAG)
- **Requisito EARS:** Si `depends_on` contiene algún ID inexistente, autodependencia o introduce un ciclo directo o transitivo en el grafo de tareas, el sistema deberá rechazar la operación sin modificar el estado persistido.
- **Gherkin:**
  - *Dado* `A -> B -> C`, *cuando* se actualiza `C` para depender de `A`, *entonces* se lanza `CircularDependencyError` (`HTTP 409`) y `C.depends_on` permanece intacto.

### HU-03: Bloqueo de completado y reapertura controlada
- **Requisito EARS:** Cuando se solicite completar una tarea `T`, si alguna dependencia en `T.depends_on` no está en `"completada"`, el sistema deberá bloquear el completado (`HTTP 409`) exponiendo los IDs y títulos bloqueantes. Si una tarea completada tiene dependientes ya completadas, el sistema deberá impedir reabrirla (`HTTP 409`).

### HU-04: Listar, filtrar y buscar por texto
- **Requisito EARS:** Cuando se consulten tareas con `status`, `priority`, `tag`, `search` y/o `overdue_only`, el sistema deberá aplicar todos los filtros en conjunción (`AND`) con búsqueda *case-insensitive* en título, descripción y etiquetas, ordenando por `(created_at, id)`.

### HU-05: Actualizar y eliminar tareas con integridad referencial
- **Requisito EARS:** Al eliminar una tarea `D` referenciada por otras tareas, el sistema deberá rechazar con `HTTP 409` salvo que `force=True`, caso en el cual desvinculará `D` de los `depends_on` dependientes antes de borrar `D`.

### HU-06: Resumen estadístico y conteo de vencidas
- **Requisito EARS:** El sistema deberá retornar `TaskSummary` con totales exactos por estado, prioridad, tareas bloqueadas, tasa de completitud y conteo de tareas vencidas (`due_date < reference_date` y `status != "completada"`).

### HU-07: Persistencia atómica en archivo JSON
- **Requisito EARS:** El repositorio JSON deberá proteger lecturas/escrituras con `RLock`, escribir atómicamente vía archivo temporal + `os.replace`, y lanzar `StorageError` ante archivos JSON corruptos sin destruir datos previos.

### HU-08: Interfaz Web en español servida en `localhost`
- **Requisito EARS:** El servidor servirá un panel web (`lang="es"`) completamente funcional offline (sin CDNs externos) con:
  1. Layout responsivo CSS Grid/Flexbox con 6 indicadores KPI (Total, Pendientes, En Progreso, Completadas, Vencidas, Bloqueadas).
  2. Formulario para crear y editar tareas (título, descripción, prioridad, estado, fecha límite, etiquetas separadas por coma, selector múltiple de dependencias).
  3. Controles de filtrado por estado, prioridad, vencidas y búsqueda por texto en tiempo real.
  4. Tarjetas de tarea con badges de prioridad, estado, indicador visual de vencida/bloqueada, lista de dependencias y botones de acción (`Completar`, `Editar`, `Eliminar` con confirmación de desvinculación si aplica).
  5. Banner de alertas en español que muestre errores de validación o bloqueo de dependencias devueltos por la API, y escape seguro contra XSS al renderizar texto del usuario.

---

## 6. Requisitos No Funcionales
1. **RNF-01 (Librería Estándar Pura):** Cero importaciones de paquetes de terceros en `src/todo_list/`.
2. **RNF-02 (Quality Gates):** `pytest --cov >= 85%` y `pylint == 10.00/10.00` en `src/todo_list/` y `tests/`.
3. **RNF-03 (Concurrencia):** `ThreadingHTTPServer` + `threading.RLock` en el repositorio.
4. **RNF-04 (Seguridad):** Validación de rutas estáticas contra *path traversal*, límite de `1 MiB` en payloads y escape HTML/DOM en el frontend.
