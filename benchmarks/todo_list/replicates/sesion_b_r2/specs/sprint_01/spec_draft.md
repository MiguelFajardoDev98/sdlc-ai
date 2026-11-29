# Borrador de Especificación de Requisitos de Software (SRS Draft) — Sprint 01

**Proyecto:** Aplicación Web de Lista de Tareas (To-Do List) con Dependencias y Persistencia JSON  
**ID de Sprint:** `sprint_01`  
**Fase SDLC:** Fase A — Análisis y Elicitación (`Analyst_Agent`)  
**Estado:** `SPEC_DRAFTING`  
**Idioma de Interfaz y Mensajes:** Español (`es`)  

---

## 1. Propósito y Alcance

Desarrollar en **Python 3.10+** (utilizando **exclusivamente la librería estándar de Python** en tiempo de ejecución, sin dependencias externas de terceros) una aplicación modular de **Lista de Tareas (To-Do List)** que exponga:

1. Una capa de dominio, repositorio JSON y servicio con API pública en Python.
2. Un servidor HTTP local (`localhost`) con API REST JSON.
3. Una interfaz gráfica web moderna en español (`HTML5`, `CSS3`, `JavaScript`) servida desde el mismo proceso Python, que permita gestionar tareas, dependencias entre tareas, filtros, búsqueda textual, completado validado y visualización de estadísticas en tiempo real incluyendo tareas vencidas.

### 1.1 Restricciones Tecnológicas Innegociables
- **Cero dependencias externas en tiempo de ejecución:** Todo el paquete `src/todo_list/` debe importar únicamente módulos de la biblioteca estándar de Python (`dataclasses`, `datetime`, `enum`, `http.server`, `json`, `os`, `pathlib`, `re`, `threading`, `typing`, `urllib.parse`, `uuid`, `argparse`, `mimetypes`, etc.).
- **Persistencia en archivo JSON:** Almacenamiento durable en disco en formato UTF-8 legible (`indent=2`, `ensure_ascii=False`) con escritura atómica para prevenir corrupción de datos.
- **Interfaz en español:** Todas las etiquetas de UI, botones, mensajes de estado, validaciones y errores de negocio orientados al usuario deben estar redactados en español claro.

---

## 2. Modelo de Datos y Reglas de Frontera

### 2.1 Entidad `Task` (Tarea)

| Campo | Tipo Python | Obligatorio | Valor por defecto | Reglas de Validación y Frontera |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `str` | Sí (autogenerado si no se provee) | UUID v4 hex/string (`uuid4().hex[:12]` o UUID estándar) | Cadena no vacía tras `strip()`, única dentro del repositorio. Longitud máxima: 64 caracteres. |
| `title` | `str` | Sí | — | Cadena no vacía tras `strip()`. Longitud mínima: 1 carácter efectivo; longitud máxima: 200 caracteres. |
| `description` | `str` | No | `""` | Cadena de texto. Se aplica `strip()` en extremos; si se recibe `None`, se normaliza a `""`. Longitud máxima: 2000 caracteres. |
| `priority` | `Priority` (`str, Enum`) | No | `"media"` | Valores permitidos exclusivamente: `"baja"`, `"media"`, `"alta"`. Se normaliza a minúsculas y `strip()`. Cualquier otro valor lanza error de validación. |
| `status` | `TaskStatus` (`str, Enum`) | No | `"pendiente"` | Valores permitidos exclusivamente: `"pendiente"`, `"en_progreso"`, `"completada"`. Se normaliza a minúsculas y `strip()`. |
| `due_date` | `str \| None` | No | `None` | `None` (o cadena vacía normalizada a `None`) o fecha estricta en formato ISO `YYYY-MM-DD` validada con `datetime.date.fromisoformat()` y regex `^\d{4}-\d{2}-\d{2}$`. Fechas inválidas como `"2026-02-30"` o `"29-11-2026"` deben ser rechazadas. |
| `tags` | `list[str]` | No | `[]` | Lista de etiquetas de texto. Cada etiqueta se recorta (`strip()`), se descartan vacías y se eliminan duplicados (comparación case-insensitive conservando la primera aparición). Máximo 20 etiquetas por tarea y máximo 40 caracteres por etiqueta. |
| `depends_on` | `list[str]` | No | `[]` | Lista de IDs únicos de tareas existentes de las que depende esta tarea. Se preservan sin duplicados. No se permite autodependencia (`task.id in task.depends_on`), referencias a IDs inexistentes ni ciclos en el grafo dirigido de dependencias. |
| `created_at` | `str` | Sí (autogenerado) | Timestamp UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`) | Inmutable tras la creación. |
| `updated_at` | `str` | Sí (autogenerado) | Timestamp UTC ISO-8601 | Actualizado automáticamente en cada modificación o cambio de estado. |
| `completed_at` | `str \| None` | No | `None` | Timestamp UTC ISO-8601 cuando `status == "completada"`; `None` cuando `status` es `"pendiente"` o `"en_progreso"`. |

### 2.2 Entidad `SummaryStats` (Resumen Estadístico)

| Campo | Tipo | Descripción |
| :--- | :--- | :--- |
| `total` | `int` | Número total de tareas almacenadas (`>= 0`). |
| `by_status` | `dict[str, int]` | Conteo exacto para las 3 claves: `"pendiente"`, `"en_progreso"`, `"completada"`. |
| `by_priority` | `dict[str, int]` | Conteo exacto para las 3 claves: `"baja"`, `"media"`, `"alta"`. |
| `overdue` | `int` | Cantidad de tareas con `due_date is not None`, `due_date < reference_date` (ISO `YYYY-MM-DD`) y `status != "completada"`. |
| `blocked` | `int` | Cantidad de tareas con `status != "completada"` que poseen al menos una dependencia cuyo estado actual no sea `"completada"`. |
| `completion_rate` | `float` | Porcentaje de completado redondeado a 2 decimales: `0.0` si `total == 0`, en otro caso `round((by_status["completada"] / total) * 100, 2)`. |

### 2.3 Reglas de Negocio y Frontera (Boundary Rules)

1. **Bloqueo de completado por dependencias pendientes:**
   - Una tarea $T$ NO puede pasar a estado `"completada"` (ya sea mediante la operación explícita de completar o mediante actualización directa de su estado) si existe al menos un identificador $D \in T.\text{depends\_on}$ cuya tarea correspondiente tenga estado distinto de `"completada"`.
   - En ese caso se debe rechazar la operación indicando los IDs/títulos de las tareas previas sin completar.
2. **Invariante de consistencia al editar dependencias o reabrir tareas:**
   - Si una tarea ya está en estado `"completada"` y se intenta añadirle mediante actualización una dependencia cuyo estado no es `"completada"`, la operación debe ser rechazada.
   - Si una tarea $A$ está `"completada"` y existen tareas $B$ en estado `"completada"` que dependen de $A$, y se intenta cambiar $A$ a `"pendiente"` o `"en_progreso"`, la operación debe ser rechazada mientras existan dependientes completadas (para evitar estados inconsistentes en el grafo), o requerir primero reabrir las tareas dependientes.
3. **Prevención de dependencias circulares:**
   - No se permite crear ni actualizar una tarea si el grafo dirigido resultante contiene cualquier ciclo:
     - Autodependencia directa: $A \rightarrow A$.
     - Ciclo de longitud 2: $A \rightarrow B \rightarrow A$.
     - Ciclo transitivo de longitud $k \ge 3$: $A \rightarrow B \rightarrow C \rightarrow \dots \rightarrow A$.
4. **Integridad referencial al crear/actualizar dependencias:**
   - Todo ID en `depends_on` debe corresponder a una tarea actualmente existente en el repositorio. Si algún ID no existe, la operación se rechaza.
5. **Eliminación de tareas con dependientes:**
   - Si se elimina una tarea $A$ del sistema, se debe eliminar la referencia a $A$ de la lista `depends_on` de cualquier otra tarea que dependiera de ella, preservando la integridad referencial del archivo JSON sin dejar IDs huérfanos.
6. **Cálculo de tareas vencidas (`overdue`):**
   - Una tarea se considera vencida respecto a una fecha de referencia $R$ (por defecto `date.today()` del sistema) si y solo si:
     $$\text{due\_date} \neq \text{None} \;\land\; \text{due\_date} < R \;\land\; \text{status} \neq \text{"completada"}$$
   - Una tarea cuya `due_date == R` vence *hoy*, por lo tanto NO está vencida todavía.
   - Una tarea en estado `"completada"` nunca se contabiliza como vencida aunque su `due_date < R`.

---

## 3. Requisitos Funcionales (Formato EARS + Gherkin)

### RF-01: Creación de Tareas
- **EARS:** *Cuando* el usuario envíe una solicitud de creación con un título válido y atributos opcionales (descripción, prioridad, estado inicial, fecha límite, etiquetas, dependencias), *el sistema deberá* validar todas las reglas de frontera (incluyendo que si `status="completada"` todas las `depends_on` ya existan y estén en `"completada"`), asignar un ID único y marcas de tiempo UTC, persistir la tarea en el archivo JSON y retornar la tarea creada.
- **Criterio Gherkin:**
  ```gherkin
  Escenario: Crear tarea válida con atributos completos
    Dado un repositorio vacío
    Cuando se crea una tarea con título "Preparar informe", prioridad "alta", fecha límite "2026-12-15", etiquetas ["trabajo", "urgente"]
    Entonces el sistema almacena la tarea con estado "pendiente"
    Y la tarea persiste en el archivo JSON al recargar el repositorio.

  Escenario: Rechazar creación con título vacío o fecha inválida
    Dado un repositorio inicializado
    Cuando se intenta crear una tarea con título "   " o fecha límite "2026-02-31"
    Entonces el sistema lanza un error de validación en español
    Y no modifica el archivo JSON.
  ```

### RF-02: Listado, Filtrado y Búsqueda Textual
- **EARS:** *Cuando* el usuario solicite listar tareas especificando opcionalmente filtro por `status`, filtro por `priority`, filtro por `tag` y/o texto de búsqueda `query`, *el sistema deberá* retornar las tareas que cumplan simultáneamente todos los criterios (conjunción lógica AND), ordenadas de forma determinista ascendente por `(created_at, id)`.
- **Regla de búsqueda textual (`query`):** Se aplica `strip()` y búsqueda insensible a mayúsculas/minúsculas (`casefold()`) por subcadena sobre `title`, `description` y cada elemento de `tags`. Si `query` es `None` o cadena vacía tras `strip()`, no filtra por texto.
- **Criterio Gherkin:**
  ```gherkin
  Escenario: Filtrar por estado, prioridad y texto
    Dado un conjunto de tareas con distintos estados, prioridades y etiquetas
    Cuando se consulta con status="pendiente", priority="alta" y query="informe"
    Entonces se retornan únicamente las tareas pendientes de prioridad alta cuyo título, descripción o etiquetas contengan "informe" (sin distinguir mayúsculas/minúsculas).
  ```

### RF-03: Actualización de Tareas
- **EARS:** *Cuando* el usuario solicite actualizar campos de una tarea existente, *el sistema deberá* validar los nuevos valores, verificar integridad de dependencias y prevención de ciclos, actualizar `updated_at` y `completed_at` según corresponda, y persistir los cambios en JSON.

### RF-04: Completado Seguro con Validación de Dependencias
- **EARS:** *Si* una tarea tiene al menos una dependencia cuyo estado no es `"completada"`, *entonces el sistema deberá* bloquear la transición a `"completada"` y devolver un error de conflicto indicando las dependencias pendientes.
- **Criterio Gherkin:**
  ```gherkin
  Escenario: Bloquear completado con dependencia previa sin completar
    Dado una tarea A en estado "pendiente" y una tarea B que depende de A
    Cuando se intenta marcar la tarea B como completada
    Entonces el sistema rechaza la operación por dependencias incompletas
    Y la tarea B conserva su estado previo.

  Escenario: Permitir completado cuando las dependencias están completadas
    Dado una tarea A en estado "completada" y una tarea B que depende de A
    Cuando se marca la tarea B como completada
    Entonces el estado de B cambia a "completada" y se registra completed_at.
  ```

### RF-05: Prevención de Dependencias Circulares
- **EARS:** *Si* una creación o actualización introduce un ciclo directo o transitivo en el grafo de dependencias, *entonces el sistema deberá* rechazar la operación antes de persistir cambios.
- **Criterio Gherkin:**
  ```gherkin
  Escenario: Rechazar ciclo transitivo A -> B -> C -> A
    Dado que C depende de B y B depende de A
    Cuando se intenta actualizar A para que dependa de C
    Entonces el sistema rechaza la operación indicando dependencia circular.
  ```

### RF-06: Eliminación de Tareas
- **EARS:** *Cuando* el usuario solicite eliminar una tarea existente por su ID, *el sistema deberá* remover la tarea del almacenamiento, limpiar su ID de la lista `depends_on` de cualquier tarea dependiente y persistir el archivo JSON. Si el ID no existe, debe informar error de recurso no encontrado.

### RF-07: Resumen Estadístico y Conteo de Vencidas
- **EARS:** *Cuando* el usuario solicite el resumen estadístico, *el sistema deberá* calcular los totales por estado, por prioridad, tareas bloqueadas, porcentaje de completado y el conteo exacto de tareas vencidas respecto a la fecha actual (o fecha de referencia inyectada).

### RF-08: API REST Local e Interfaz Web Moderna en Español
- **EARS:** *Mientras* el servidor HTTP esté activo en `localhost`, *el sistema deberá* servir la interfaz web en español en `GET /` (con CSS y JS modernos sin dependencias externas) y exponer endpoints JSON para todas las operaciones CRUD, completado, filtrado, búsqueda y resumen estadístico con códigos HTTP semánticos (`200`, `201`, `400`, `404`, `409`, `422`).

#### Contrato de Endpoints HTTP REST
| Método | Ruta | Parámetros / Cuerpo | Respuesta Exitosa | Errores Esperados |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | — | `200 OK` (`text/html; charset=utf-8`) | `404` si faltan activos |
| `GET` | `/static/{archivo}` | `styles.css` o `app.js` | `200 OK` (`text/css` / `application/javascript`) | `404` / `403` si intenta *path traversal* |
| `GET` | `/api/health` | — | `200 OK` `{"status": "ok"}` | — |
| `GET` | `/api/tasks` | Query opcional: `status`, `priority`, `tag`, `query` (alias `q`) | `200 OK` `{"tasks": [...], "count": int}` | `422` si `status` o `priority` inválidos |
| `POST` | `/api/tasks` | JSON con `title` y campos opcionales | `201 Created` `{"task": {...}}` | `400` JSON inválido/tamaño > 1 MiB, `422` validación, `409` dependencia inexistente/ciclo/bloqueo |
| `GET` | `/api/tasks/{id}` | ID en ruta | `200 OK` `{"task": {...}}` | `404` si no existe |
| `PUT` / `PATCH` | `/api/tasks/{id}` | JSON con campos a actualizar (`title`, `description`, `priority`, `status`, `due_date`, `tags`, `depends_on`) | `200 OK` `{"task": {...}}` | `400`, `404`, `409`, `422` |
| `POST` | `/api/tasks/{id}/complete` | Cuerpo opcional `{}` | `200 OK` `{"task": {...}}` | `404` si no existe, `409` si tiene dependencias sin completar |
| `DELETE` | `/api/tasks/{id}` | ID en ruta | `200 OK` `{"deleted_id": str}` | `404` si no existe |
| `GET` | `/api/summary` | Query opcional `reference_date=YYYY-MM-DD` | `200 OK` `{"summary": {...}}` | `422` si `reference_date` inválida |

#### Formato Estándar de Error JSON
Toda respuesta de error de la API (`/api/*`) deberá devolver `Content-Type: application/json; charset=utf-8` con estructura:
```json
{
  "error": {
    "code": "VALIDATION_ERROR | NOT_FOUND | DEPENDENCY_ERROR | CIRCULAR_DEPENDENCY | BAD_REQUEST | STORAGE_ERROR",
    "message": "Descripción clara en español",
    "details": {}
  }
}
```

#### Esquema de Archivo de Persistencia JSON
```json
{
  "version": 1,
  "tasks": [
    {
      "id": "...",
      "title": "...",
      "description": "...",
      "priority": "media",
      "status": "pendiente",
      "due_date": null,
      "tags": [],
      "depends_on": [],
      "created_at": "2026-11-29T16:40:00Z",
      "updated_at": "2026-11-29T16:40:00Z",
      "completed_at": null
    }
  ]
}
```

#### Interfaz de Línea de Comandos (`CLI`)
El paquete debe poder ejecutarse con `python -m todo_list` soportando:
- `--host` (por defecto `127.0.0.1`)
- `--port` (por defecto `8000`, `0` para puerto efímero en pruebas)
- `--data-file` (ruta al archivo JSON, por defecto `data/tasks.json`)

---

## 4. Requisitos No Funcionales (RNF)

1. **RNF-01 (Cero Dependencias):** `src/todo_list/` debe ejecutarse con Python 3.10+ puro sin instalar paquetes adicionales.
2. **RNF-02 (Calidad de Código):** Pylint `>= 7.0` (objetivo del proyecto: `10.00/10.00`) y cobertura de pruebas `>= 85%` con `pytest-cov`.
3. **RNF-03 (Seguridad Web):** La interfaz web debe escapar contenido dinámico en el DOM (usar `textContent` o escape HTML explícito para evitar XSS), el servidor debe limitar cuerpos JSON a `1_048_576` bytes (1 MiB) y rechazar rutas fuera del directorio `static/`.
4. **RNF-04 (Concurrencia Local):** El repositorio y el servidor HTTP (`ThreadingHTTPServer`) deben proteger las lecturas/escrituras sobre el archivo JSON mediante `threading.RLock`.
5. **RNF-05 (Usabilidad en Español):** Panel web responsivo (desktop y móvil), tema moderno limpio, tarjetas de resumen estadístico (incluyendo alerta visual para tareas vencidas y bloqueadas), formulario de creación/edición, selector múltiple de dependencias, filtros por estado/prioridad y barra de búsqueda en vivo.
6. **RNF-06 (Tiempo de Respuesta Local):** En condiciones locales normales con hasta 500 tareas en JSON, cada operación API debe completarse en `< 100 ms`.
