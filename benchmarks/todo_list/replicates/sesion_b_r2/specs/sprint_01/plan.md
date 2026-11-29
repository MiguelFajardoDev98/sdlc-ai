# Documento de Diseño Técnico (TDD) — Sprint 01

**Proyecto:** Aplicación Web de Lista de Tareas (To-Do List) con Dependencias y Persistencia JSON  
**ID de Sprint:** `sprint_01`  
**Fase SDLC:** Fase B — Diseño Técnico y Arquitectura (`Architect_Agent`)  
**Especificación Base:** `specs/sprint_01/spec.md` (v1.0 Inmutable)  

---

## 1. Arquitectura Modular y Diagramas (Mermaid)

El sistema se organiza bajo `src/todo_list/` siguiendo arquitectura en capas desacopladas (Principio de Inversión de Dependencias y Responsabilidad Única), utilizando exclusivamente la biblioteca estándar de Python 3.10+.

```mermaid
flowchart TB
    UI["Interfaz Web Española<br/>(static/index.html, styles.css, app.js)"] <-->|HTTP / JSON| WEB["Capa Web / HTTP<br/>(web.py: TodoRequestHandler, TodoWebServer)"]
    CLI["Punto de Entrada CLI<br/>(cli.py / __main__.py)"] --> WEB
    WEB --> SVC["Capa de Servicio y Reglas de Negocio<br/>(service.py: TaskService)"]
    SVC --> DOM["Modelos, DTOs y Excepciones<br/>(models.py)"]
    SVC --> REPO_IF["Contrato TaskRepository<br/>(repository.py)"]
    REPO_IF <|.. JSON_REPO["JsonTaskRepository<br/>(Persistencia JSON atómica + RLock)"]
    JSON_REPO <--> DISK[("Archivo JSON<br/>data/tasks.json")]
```

### Flujo de Validación de Completado y Dependencias

```mermaid
sequenceDiagram
    participant C as Cliente / Web UI
    participant W as TodoRequestHandler
    participant S as TaskService
    participant R as JsonTaskRepository

    C->>W: POST /api/tasks/{id}/complete
    W->>S: complete_task(task_id)
    S->>R: list_all()
    R-->>S: list[Task]
    S->>S: Verificar existencia de task_id
    alt Alguna dependencia != "completada"
        S-->>W: DependencyError (409)
        W-->>C: HTTP 409 {"error": {"code": "DEPENDENCY_ERROR", ...}}
    else Todas las dependencias "completada"
        S->>S: status = "completada", updated_at & completed_at = UTC
        S->>R: save(task)
        R-->>S: Task persistida
        S-->>W: Task
        W-->>C: HTTP 200 {"task": {...}}
    end
```

### Ciclo de Estados de una Tarea

```mermaid
stateDiagram-v2
    [*] --> pendiente: Creación (defecto)
    [*] --> en_progreso: Creación explícita
    [*] --> completada: Creación (solo si sin deps pendientes)
    pendiente --> en_progreso: update_task
    en_progreso --> pendiente: update_task
    pendiente --> completada: complete_task / update_task [deps completadas]
    en_progreso --> completada: complete_task / update_task [deps completadas]
    completada --> pendiente: update_task [sin dependientes completadas]
    completada --> en_progreso: update_task [sin dependientes completadas]
```

---

## 2. Estructura de Paquetes y Archivos

```text
src/todo_list/
├── __init__.py          # Exporta API pública del paquete
├── __main__.py          # Permite ejecución via `python -m todo_list`
├── cli.py               # Parseo de argumentos y arranque del servidor localhost
├── models.py            # Enums, Dataclasses (Task, DTOs, SummaryStats), validadores y excepciones
├── repository.py        # Protocolo TaskRepository y JsonTaskRepository (atómico, RLock)
├── service.py           # TaskService (CRUD, filtros, búsqueda, DAG/ciclos, completado, resumen)
├── web.py               # ThreadingHTTPServer, enrutador REST JSON y servicio de estáticos
└── static/
    ├── index.html       # Panel web moderno en español (HTML5 semántico)
    ├── styles.css       # Diseño responsivo moderno (CSS Grid/Flexbox, variables CSS)
    └── app.js           # Cliente SPA ligero en JavaScript nativo (fetch API, escape XSS)
```

---

## 3. Esquemas de Datos y Jerarquía de Excepciones (`models.py`)

### 3.1 Excepciones de Dominio
Todas heredan de `TodoError(Exception)` con atributos `code: str`, `message: str` y `details: dict[str, Any]`:
- `ValidationError(TodoError)` -> HTTP `422` (`code = "VALIDATION_ERROR"`)
- `TaskNotFoundError(TodoError)` -> HTTP `404` (`code = "NOT_FOUND"`)
- `DependencyError(TodoError)` -> HTTP `409` (`code = "DEPENDENCY_ERROR"`)
- `CircularDependencyError(DependencyError)` -> HTTP `409` (`code = "CIRCULAR_DEPENDENCY"`)
- `StorageError(TodoError)` -> HTTP `500` (`code = "STORAGE_ERROR"`)

### 3.2 Enumeraciones
- `Priority(str, Enum)`: `BAJA = "baja"`, `MEDIA = "media"`, `ALTA = "alta"`.
- `TaskStatus(str, Enum)`: `PENDIENTE = "pendiente"`, `EN_PROGRESO = "en_progreso"`, `COMPLETADA = "completada"`.

### 3.3 Dataclasses de Dominio y Transferencia (DTOs)
- `Task`:
  - `id: str`
  - `title: str`
  - `description: str = ""`
  - `priority: Priority = Priority.MEDIA`
  - `status: TaskStatus = TaskStatus.PENDIENTE`
  - `due_date: str | None = None`
  - `tags: list[str] = field(default_factory=list)`
  - `depends_on: list[str] = field(default_factory=list)`
  - `created_at: str = ""`
  - `updated_at: str = ""`
  - `completed_at: str | None = None`
  - Métodos: `to_dict(self) -> dict[str, Any]`, `@classmethod from_dict(cls, data: Mapping[str, Any]) -> Task`.
- `TaskCreate`:
  - `title: str`
  - `description: str = ""`
  - `priority: Priority | str = Priority.MEDIA`
  - `status: TaskStatus | str = TaskStatus.PENDIENTE`
  - `due_date: str | None = None`
  - `tags: list[str] = field(default_factory=list)`
  - `depends_on: list[str] = field(default_factory=list)`
  - `task_id: str | None = None`
- `TaskUpdate`:
  - Usa centinela `UNSET` (`_UnsetType`) para distinguir campos omitidos de campos explícitamente asignados (ej. `due_date=None` para limpiar fecha límite):
  - `title: str | _UnsetType = UNSET`
  - `description: str | _UnsetType = UNSET`
  - `priority: Priority | str | _UnsetType = UNSET`
  - `status: TaskStatus | str | _UnsetType = UNSET`
  - `due_date: str | None | _UnsetType = UNSET`
  - `tags: list[str] | _UnsetType = UNSET`
  - `depends_on: list[str] | _UnsetType = UNSET`
- `SummaryStats`:
  - `total: int`
  - `by_status: dict[str, int]`
  - `by_priority: dict[str, int]`
  - `overdue: int`
  - `blocked: int`
  - `completion_rate: float`
  - Método: `to_dict(self) -> dict[str, Any]`.

---

## 4. Firmas Públicas de Repositorio, Servicio y Web

### 4.1 `repository.py`
```python
class TaskRepository(Protocol):
    def list_all(self) -> list[Task]: ...
    def get_by_id(self, task_id: str) -> Task | None: ...
    def save(self, task: Task) -> Task: ...
    def save_all(self, tasks: list[Task]) -> None: ...
    def delete(self, task_id: str) -> bool: ...

class JsonTaskRepository:
    def __init__(self, file_path: Path | str) -> None: ...
    @property
    def file_path(self) -> Path: ...
    def list_all(self) -> list[Task]: ...
    def get_by_id(self, task_id: str) -> Task | None: ...
    def save(self, task: Task) -> Task: ...
    def save_all(self, tasks: list[Task]) -> None: ...
    def delete(self, task_id: str) -> bool: ...
```
- **Persistencia Atómica:** `_write_payload` escribe JSON UTF-8 en un archivo temporal dentro de `file_path.parent` mediante `tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=..., delete=False)` y reemplaza con `os.replace(...)`.
- **Concurrencia:** Todas las operaciones públicas adquieren `self._lock` (`threading.RLock`).
- **Copia defensiva:** Los métodos retornan copias independientes de `Task` para impedir mutaciones accidentales fuera del repositorio.

### 4.2 `service.py`
```python
class TaskService:
    def __init__(
        self,
        repository: TaskRepository,
        clock: Callable[[], datetime] | None = None,
    ) -> None: ...

    def create_task(self, payload: TaskCreate) -> Task: ...
    def get_task(self, task_id: str) -> Task: ...
    def list_tasks(
        self,
        status: TaskStatus | str | None = None,
        priority: Priority | str | None = None,
        query: str | None = None,
        tag: str | None = None,
    ) -> list[Task]: ...
    def update_task(self, task_id: str, payload: TaskUpdate) -> Task: ...
    def complete_task(self, task_id: str) -> Task: ...
    def delete_task(self, task_id: str) -> None: ...
    def get_summary(self, reference_date: date | str | None = None) -> SummaryStats: ...
```

#### Algoritmo de Detección de Ciclos (`_validate_acyclic_graph`)
Dado el mapa de adyacencia `graph: dict[str, list[str]]` (donde `u -> v` significa "`u` depende de `v`"), al introducir o modificar aristas salientes de `target_id`:
1. Rechazar inmediatamente si `target_id in new_depends_on` (`CircularDependencyError`).
2. Ejecutar DFS iterativo/recursivo desde cada `dep_id in new_depends_on` siguiendo `graph[node]`. Si se alcanza `target_id`, existe un ciclo dirigido `target_id -> ... -> target_id` y se lanza `CircularDependencyError` con la ruta del ciclo en `details["cycle"]`.

### 4.3 `web.py` y `cli.py`
```python
class TodoWebServer(ThreadingHTTPServer):
    def __init__(
        self,
        server_address: tuple[str, int],
        service: TaskService,
        static_dir: Path | None = None,
    ) -> None: ...

def create_app_server(
    data_file: Path | str,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> TodoWebServer: ...

def run_server(argv: Sequence[str] | None = None) -> int: ...
```

---

## 5. Diseño de la Interfaz Web en Español (`static/`)

- **Estética y UX:** Paleta limpia tipo tablero moderno (fondo claro `#f4f6f9`, tarjetas elevadas blancas, acentos índigo/azul `#2563eb`, etiquetas semánticas por prioridad y estado, badge rojo para tareas vencidas, badge ámbar para tareas bloqueadas por dependencias).
- **Componentes en Pantalla:**
  1. **Encabezado:** Título de la aplicación, subtítulo y botón "+ Nueva Tarea" / limpieza de formulario.
  2. **Panel de Resumen Estadístico:** Tarjetas numéricas en tiempo real para Total, Pendientes, En Progreso, Completadas, **Vencidas** (resaltada en rojo si > 0), Bloqueadas y barra/porcentaje de progreso.
  3. **Barra de Filtros y Búsqueda:** Input de búsqueda textual en vivo, selector de estado, selector de prioridad, filtro por etiqueta y botón "Limpiar filtros".
  4. **Formulario de Creación / Edición:** Título, descripción, prioridad, estado, fecha límite (`<input type="date">`), etiquetas separadas por comas, selector múltiple de dependencias existentes (excluyendo la tarea editada) y feedback de errores en español.
  5. **Lista de Tareas:** Cada tarjeta muestra título, descripción, prioridad, estado, fecha límite (con indicador visual "Vencida" si aplica), etiquetas, dependencias previas (con estado actual de cada una), y botones de acción: **Completar**, **Editar**, **Eliminar**.
- **Seguridad:** Todo texto ingresado por el usuario se renderiza con `document.createTextNode` / `element.textContent` evitando inyección HTML/XSS.
