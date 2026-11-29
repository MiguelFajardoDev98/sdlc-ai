# Especificación de Requisitos de Software (SRS v1.0 Inmutable) — Sprint 01

**Proyecto:** Aplicación Web de Lista de Tareas (To-Do List) con Dependencias y Persistencia JSON  
**ID de Sprint:** `sprint_01`  
**Estado:** `SPEC_APPROVED` (Inmutable — Avalado por `specs/sprint_01/audit_report.md`)  
**Idioma de Interfaz y Mensajes:** Español (`es`)  

---

## 1. Propósito y Alcance

Desarrollar en **Python 3.10+** (utilizando **exclusivamente la librería estándar de Python** en tiempo de ejecución, sin dependencias externas de terceros) una aplicación modular de **Lista de Tareas (To-Do List)** compuesta por:

1. Capa de dominio, repositorio JSON y servicio con API pública en Python (`src/todo_list/`).
2. Servidor HTTP local (`localhost`) con API REST JSON.
3. Interfaz gráfica web moderna en español (`HTML5`, `CSS3`, `JavaScript`) servida desde el mismo proceso Python para gestionar tareas, dependencias, filtros, búsqueda textual, completado validado y estadísticas en tiempo real incluyendo conteo de tareas vencidas.

### 1.1 Restricciones Tecnológicas
- **Cero dependencias externas en tiempo de ejecución:** `src/todo_list/` solo puede importar módulos de la biblioteca estándar de Python.
- **Persistencia en archivo JSON:** Almacenamiento UTF-8 legible (`indent=2`, `ensure_ascii=False`) con escritura atómica (`tempfile` + `os.replace`) y creación automática del directorio padre si no existe.
- **Interfaz en español:** Textos de UI, errores de negocio y mensajes de validación redactados en español.

---

## 2. Modelo de Datos y Reglas de Frontera

### 2.1 Entidad `Task`

| Campo | Tipo Python | Obligatorio | Valor por defecto | Reglas de Validación y Frontera |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `str` | Sí (autogenerado si no se provee) | `uuid4().hex[:12]` | Cadena no vacía tras `strip()`, única en el repositorio, longitud `1..64`. |
| `title` | `str` | Sí | — | Cadena no vacía tras `strip()`, longitud `1..200`. |
| `description` | `str` | No | `""` | `None` se normaliza a `""`, se aplica `strip()`, longitud `0..2000`. |
| `priority` | `Priority` (`str, Enum`) | No | `"media"` | Valores permitidos: `"baja"`, `"media"`, `"alta"`. |
| `status` | `TaskStatus` (`str, Enum`) | No | `"pendiente"` | Valores permitidos: `"pendiente"`, `"en_progreso"`, `"completada"`. |
| `due_date` | `str \| None` | No | `None` | `None` (o `""` -> `None`) o fecha ISO estricta `YYYY-MM-DD` validada con regex `^\d{4}-\d{2}-\d{2}$` y `datetime.date.fromisoformat()`. |
| `tags` | `list[str]` | No | `[]` | Recortadas (`strip()`), sin vacías, sin duplicados case-insensitive (conserva orden), máx. 20 etiquetas, máx. 40 chars por etiqueta. |
| `depends_on` | `list[str]` | No | `[]` | Lista sin duplicados de IDs existentes; prohíbe autodependencia y ciclos de cualquier longitud. |
| `created_at` | `str` | Sí (autogenerado) | UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`) | Inmutable tras creación. |
| `updated_at` | `str` | Sí (autogenerado) | UTC ISO-8601 | Actualizado en cada modificación. |
| `completed_at` | `str \| None` | No | `None` | UTC ISO-8601 cuando `status == "completada"`; `None` en otro estado. |

### 2.2 Entidad `SummaryStats`

| Campo | Tipo | Definición |
| :--- | :--- | :--- |
| `total` | `int` | Total de tareas almacenadas (`>= 0`). |
| `by_status` | `dict[str, int]` | Conteo exacto de `"pendiente"`, `"en_progreso"`, `"completada"`. |
| `by_priority` | `dict[str, int]` | Conteo exacto de `"baja"`, `"media"`, `"alta"`. |
| `overdue` | `int` | Tareas con `due_date is not None`, `due_date < reference_date` y `status != "completada"`. |
| `blocked` | `int` | Tareas con `status != "completada"` que tienen al menos una dependencia cuyo estado es distinto de `"completada"`. |
| `completion_rate` | `float` | `0.0` si `total == 0`, en otro caso `round((by_status["completada"] / total) * 100, 2)`. |

### 2.3 Reglas de Negocio y Frontera

1. **Bloqueo de completado:** Una tarea no puede crearse ni transicionar a `"completada"` (ni vía `complete_task` ni vía `update_task`) si alguna tarea en `depends_on` tiene estado distinto de `"completada"`.
2. **Consistencia en reapertura y edición:** No se puede añadir una dependencia incompleta a una tarea ya `"completada"`, ni reabrir una tarea `"completada"` a `"pendiente"`/`"en_progreso"` mientras existan tareas `"completada"` que dependan de ella.
3. **Detección de ciclos:** Se prohíben autodependencias ($A \rightarrow A$) y ciclos directos o transitivos ($A \rightarrow \dots \rightarrow A$).
4. **Integridad referencial:** Todos los IDs en `depends_on` deben existir en el repositorio.
5. **Eliminación segura:** Al eliminar una tarea $A$, se elimina $A$ de `depends_on` en cualquier tarea restante que dependiera de ella y se persiste el cambio.
6. **Conteo de vencidas:** Una tarea vencida cumple `due_date is not None and due_date < reference_date and status != "completada"`.

---

## 3. Requisitos Funcionales y Contrato API

### 3.1 Requisitos Funcionales
- **RF-01 (Crear):** Validar datos, dependencias y ciclos; asignar ID y timestamps UTC; persistir en JSON.
- **RF-02 (Listar/Filtrar/Buscar):** Filtrar con conjunción lógica AND por `status`, `priority`, `tag` y `query` (subcadena case-insensitive en `title`, `description` y `tags`), retornando resultados ordenados por `(created_at, id)`.
- **RF-03 (Actualizar):** Actualización parcial de campos con validación completa de fronteras, consistencia de estado y ciclos.
- **RF-04 (Completar):** Marcar como `"completada"` solo si todas las dependencias están en `"completada"`.
- **RF-05 (Prevención de Ciclos):** Validación de grafo acíclico dirigido (DAG) en creación y actualización.
- **RF-06 (Eliminar):** Remover tarea y limpiar referencias en `depends_on` de dependientes.
- **RF-07 (Resumen Estadístico):** Calcular `SummaryStats` respecto a `reference_date` (por defecto `date.today()`).
- **RF-08 (Web UI y API REST):** Servir panel web moderno en español y endpoints JSON REST.

### 3.2 Contrato HTTP REST y CLI
- `GET /` -> `200 OK` HTML5 en español.
- `GET /static/{styles.css|app.js}` -> `200 OK` (protegido contra *path traversal*).
- `GET /api/health` -> `200 OK` `{"status": "ok"}`.
- `GET /api/tasks?status=&priority=&tag=&query=` (`q` alias de `query`) -> `200 OK` `{"tasks": [...], "count": int}`.
- `POST /api/tasks` -> `201 Created` `{"task": {...}}`.
- `GET /api/tasks/{id}` -> `200 OK` `{"task": {...}}`.
- `PUT` / `PATCH /api/tasks/{id}` -> `200 OK` `{"task": {...}}`.
- `POST /api/tasks/{id}/complete` -> `200 OK` `{"task": {...}}`.
- `DELETE /api/tasks/{id}` -> `200 OK` `{"deleted_id": str}`.
- `GET /api/summary?reference_date=YYYY-MM-DD` -> `200 OK` `{"summary": {...}}`.
- Errores JSON: `{"error": {"code": str, "message": str, "details": dict}}` con códigos `400`, `404`, `409`, `422`, `500`.
- CLI `python -m todo_list`: `--host` (`127.0.0.1`), `--port` (`8000`), `--data-file` (`data/tasks.json`).

---

## 4. Requisitos No Funcionales

- **RNF-01:** Cero dependencias externas en tiempo de ejecución (`src/todo_list/`).
- **RNF-02:** `pylint == 10.00/10.00` (mínimo constitucional `>= 7.0`) y `pytest-cov >= 85%` (mínimo constitucional `>= 80%`).
- **RNF-03:** Escape XSS en DOM, límite de cuerpo HTTP `1_048_576` bytes y protección contra *path traversal*.
- **RNF-04:** Sincronización thread-safe (`threading.RLock`) en repositorio y servidor HTTP multihilo.
- **RNF-05:** Interfaz web responsiva en español con resumen estadístico, alerta de vencidas, filtros, búsqueda en vivo, gestión de dependencias y acciones CRUD completas.
- **RNF-06:** Respuesta local `< 100 ms` por operación con hasta 500 tareas.
