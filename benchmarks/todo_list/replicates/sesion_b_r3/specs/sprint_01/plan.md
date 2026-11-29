# Technical Design Document (TDD) — Sprint 01

**Proyecto:** Aplicación de Lista de Tareas (To-Do List) con Dependencias y Panel Web  
**Basado en:** `specs/sprint_01/spec.md` (SRS v1.0 Inmutable)  
**Rol Responsable:** `Architect_Agent` (Fase B)  
**Restricción:** Librería estándar de Python 3.10+ exclusivamente en tiempo de ejecución.

---

## 1. Arquitectura Modular y Diagramas (Mermaid)

### 1.1 Arquitectura en Capas (SOLID + Inyección de Dependencias)
```mermaid
flowchart TB
    UI["Panel Web SPA Español<br/>web/index.html, styles.css, app.js"]
    HTTP["Capa HTTP REST<br/>server.py (ThreadingHTTPServer)"]
    SVC["Capa de Lógica de Negocio<br/>service.py (TaskService)"]
    DOM["Modelos, DTOs y Validadores<br/>models.py &amp; exceptions.py"]
    REPO["Puerto / Repositorio<br/>repository.py (TaskRepository / JsonTaskRepository)"]
    JSON[("Persistencia JSON Atómica<br/>tasks.json")]

    UI -->|fetch /api/*| HTTP
    HTTP -->|DTOs / Excepciones| SVC
    SVC -->|Validación / Reglas DAG| DOM
    SVC -->|Protocol TaskRepository| REPO
    REPO -->|RLock + os.replace| JSON
```

### 1.2 Flujo de Validación de Dependencias y Completado
```mermaid
flowchart TD
    REQ["Solicitud create_task / update_task / complete_task"] --> VAL["Validar campos de frontera BR-01..BR-05"]
    VAL --> EX{"¿Existen IDs en depends_on?"}
    EX -->|No| ERR_VAL["ValidationError (HTTP 400)"]
    EX -->|Sí| SELF{"¿task_id in depends_on?"}
    SELF -->|Sí| ERR_CYC["CircularDependencyError (HTTP 409)"]
    SELF -->|No| DFS["Recorrido DFS desde depends_on"]
    DFS --> CYC{"¿Alcanza task_id?"}
    CYC -->|Sí| ERR_CYC
    CYC -->|No| ST{"¿Nuevo estado == 'completada'?"}
    ST -->|Sí| DEP_DONE{"¿Todas las dependencias están 'completada'?"}
    DEP_DONE -->|No| ERR_BLK["DependencyBlockedError (HTTP 409)"]
    DEP_DONE -->|Sí| SAVE["Registrar completed_at y persistir en JSON"]
    ST -->|No| REOPEN{"¿Pasa de 'completada' a otro estado con dependientes completadas?"}
    REOPEN -->|Sí| ERR_BLK
    REOPEN -->|No| SAVE
```

---

## 2. Estructura de Paquetes y Archivos

```text
sesion_b_r3/
├── pyproject.toml
├── requirements.txt
├── README.md
├── run.sh
├── specs/sprint_01/
│   ├── spec_draft.md
│   ├── audit_report.md
│   ├── spec.md
│   └── plan.md
├── src/todo_list/
│   ├── __init__.py
│   ├── __main__.py
│   ├── exceptions.py
│   ├── models.py
│   ├── repository.py
│   ├── service.py
│   ├── server.py
│   └── web/
│       ├── index.html
│       ├── styles.css
│       └── app.js
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_repository.py
│   ├── test_service.py
│   └── test_server.py
└── logs/
    ├── qa_report.json
    └── execution_metrics.json
```

---

## 3. Esquemas de Datos y Excepciones

### 3.1 Jerarquía de Excepciones (`src/todo_list/exceptions.py`)
| Excepción | Código API | HTTP Status | Uso |
| :--- | :--- | :--- | :--- |
| `TodoAppError` | `INTERNAL_ERROR` | `500` | Clase base con `message`, `code`, `details`. |
| `ValidationError` | `VALIDATION_ERROR` | `400` | Violación de reglas BR-01..BR-06 o parámetros inválidos. |
| `TaskNotFoundError` | `TASK_NOT_FOUND` | `404` | Tarea no localizada por `id`. |
| `CircularDependencyError` | `CIRCULAR_DEPENDENCY` | `409` | Autodependencia o ciclo directo/transitivo (BR-07). |
| `DependencyBlockedError` | `DEPENDENCY_BLOCKED` | `409` | Completado, reapertura o borrado bloqueado por dependencias (BR-08, BR-09). |
| `StorageError` | `STORAGE_ERROR` | `500` | Error de lectura/escritura o JSON corrupto (BR-11). |

### 3.2 Modelos y DTOs (`src/todo_list/models.py`)
```python
class UnsetType:
    """Tipo centinela para distinguir parámetros omitidos de None explícito."""

UNSET = UnsetType()

VALID_PRIORITIES: tuple[str, ...] = ("baja", "media", "alta")
VALID_STATUSES: tuple[str, ...] = ("pendiente", "en_progreso", "completada")

@dataclass(slots=True)
class Task:
    id: str
    title: str
    description: str
    priority: str
    status: str
    due_date: str | None
    tags: list[str]
    depends_on: list[str]
    created_at: str
    updated_at: str
    completed_at: str | None = None

    def to_dict(self) -> dict[str, Any]: ...

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Task": ...

@dataclass(frozen=True, slots=True)
class TaskCreate:
    title: str
    description: str = ""
    priority: str = "media"
    status: str = "pendiente"
    due_date: str | None = None
    tags: list[str] | None = None
    depends_on: list[str] | None = None

@dataclass(frozen=True, slots=True)
class TaskUpdate:
    title: str | None = None
    description: str | None = None
    priority: str | None = None
    status: str | None = None
    due_date: str | None | UnsetType = UNSET
    tags: list[str] | None = None
    depends_on: list[str] | None = None

@dataclass(frozen=True, slots=True)
class TaskFilter:
    status: str | None = None
    priority: str | None = None
    tag: str | None = None
    search: str | None = None
    overdue_only: bool = False
    reference_date: date | None = None

@dataclass(frozen=True, slots=True)
class TaskSummary:
    total: int
    by_status: dict[str, int]
    by_priority: dict[str, int]
    overdue: int
    blocked: int
    completion_rate: float

    def to_dict(self) -> dict[str, Any]: ...
```

---

## 4. Firmas Completas de Servicio y Repositorio

### 4.1 Capa de Repositorio (`src/todo_list/repository.py`)
```python
class TaskRepository(Protocol):
    def list_tasks(self) -> list[Task]: ...
    def get_task(self, task_id: str) -> Task | None: ...
    def create_task(self, task: Task) -> Task: ...
    def update_task(self, task: Task) -> Task: ...
    def delete_task(self, task_id: str) -> bool: ...
    def replace_all(self, tasks: list[Task]) -> None: ...

class JsonTaskRepository:
    def __init__(self, file_path: Path | str) -> None: ...
    def list_tasks(self) -> list[Task]: ...
    def get_task(self, task_id: str) -> Task | None: ...
    def create_task(self, task: Task) -> Task: ...
    def update_task(self, task: Task) -> Task: ...
    def delete_task(self, task_id: str) -> bool: ...
    def replace_all(self, tasks: list[Task]) -> None: ...
```

### 4.2 Capa de Servicio (`src/todo_list/service.py`)
```python
class TaskService:
    def __init__(self, repository: TaskRepository) -> None: ...
    def create_task(self, data: TaskCreate) -> Task: ...
    def get_task(self, task_id: str) -> Task: ...
    def list_tasks(self, filters: TaskFilter | None = None) -> list[Task]: ...
    def update_task(self, task_id: str, data: TaskUpdate) -> Task: ...
    def complete_task(self, task_id: str) -> Task: ...
    def delete_task(self, task_id: str, force: bool = False) -> None: ...
    def get_summary(self, reference_date: date | None = None) -> TaskSummary: ...
    def serialize_task(
        self,
        task: Task,
        tasks_by_id: dict[str, Task] | None = None,
        reference_date: date | None = None,
    ) -> dict[str, Any]: ...
```

### 4.3 Capa HTTP y Punto de Entrada (`src/todo_list/server.py`, `src/todo_list/__main__.py`)
```python
def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    data_file: Path | str = "tasks.json",
) -> TodoHTTPServer: ...

def run_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    data_file: Path | str = "tasks.json",
) -> None: ...
```

---

## 5. Detalle de Validaciones de Frontera y Algoritmos Críticos
1. **Detección de Ciclos (DFS iterativo/recursivo):** Dado `target_id` y `new_depends_on`, se verifica `target_id in new_depends_on` (autodependencia). Luego se inicia una búsqueda en profundidad desde cada `dep_id in new_depends_on` siguiendo las aristas `node -> node.depends_on`. Si durante el recorrido se visita `target_id`, se lanza `CircularDependencyError`. Complejidad $O(V + E)$.
2. **Bloqueo de Completado:** Para `target_status == "completada"`, se inspeccionan todas las dependencias directas `dep_id in depends_on`. Toda dependencia con `dep.status != "completada"` se recopila en `blocking_dependencies` (`[{"id": dep.id, "title": dep.title, "status": dep.status}]`). Si la lista no está vacía, se lanza `DependencyBlockedError`.
3. **Integridad en Reapertura y Borrado:**
   - Si una tarea pasa de `"completada"` a otro estado y existe una tarea `C` con `C.status == "completada"` y `task_id in C.depends_on`, se lanza `DependencyBlockedError`.
   - En `delete_task(task_id, force=False)`: si existen dependientes y `not force`, se lanza `DependencyBlockedError`. Si `force=True`, se actualiza `depends_on` y `updated_at` de las tareas dependientes y se elimina `task_id` en una operación atómica (`replace_all`).
4. **Persistencia Atómica:** `JsonTaskRepository` usa `threading.RLock`, lee/escribe `{"version": 1, "tasks": [...]}` en UTF-8, escribe en un archivo temporal en el directorio padre (`tempfile.NamedTemporaryFile(..., dir=parent, delete=False)`) y ejecuta `os.replace(tmp_path, self._file_path)`. Ante `json.JSONDecodeError` o estructura inválida, lanza `StorageError`.
5. **Seguridad HTTP:**
   - Validación de `Content-Length` <= `1_048_576` bytes (`413`) y `Content-Type` JSON en `POST`/`PUT`/`PATCH` (`415`).
   - Servicio de estáticos restringido a una lista blanca (`styles.css`, `app.js`) dentro de `Path(__file__).parent / "web"` evitando cualquier *path traversal*.
   - Escape HTML en JavaScript (`escapeHtml`) para todos los campos renderizados en el DOM.
