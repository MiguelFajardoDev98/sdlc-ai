# Reporte de Auditoría Estricta de Especificación — Sprint 01

**Artefacto Auditado:** `specs/sprint_01/spec_draft.md`  
**Rol Auditor:** `Auditor_Agent`  
**Criterios de Evaluación:** `AGENTS.md` §1.2 y `docs/constitution.md` Principio 2.

---

## Iteración de Auditoría 01 (Revisión Inicial sobre Borrador v0.1)

**Dictamen Parcial:** `REJECTED` (Requiere subsanación de observaciones Mayores antes de materializar `spec.md`).

### Hallazgos Clasificados (v0.1)

| ID | Severidad | Sección | Descripción del Hallazgo | Estado |
| :--- | :--- | :--- | :--- | :--- |
| **AUD-01** | **Mayor** | HU-01 / HU-03 | Faltaba regla explícita para creación directa con `status="completada"` teniendo dependencias sin completar y asignación de `completed_at`. | Subsanado en v0.2 (BR-08, HU-01). |
| **AUD-02** | **Mayor** | Sección 3 / API | Faltaba contrato formal de endpoints REST, códigos HTTP, query parameters y formato uniforme de error JSON. | Subsanado en v0.2 (Sección 4). |
| **AUD-03** | **Menor** | Sección 2.1 / HU-04 | Faltaba normalización explícita de `due_date=""`, deduplicación de `tags`, orden determinista y manejo de JSON corrupto. | Subsanado en v0.2 (BR-04, BR-05, BR-10, BR-11). |
| **AUD-04** | **Menor** | HU-08 | Término subjetivo "moderna" sin criterios objetivos verificables en UI. | Subsanado en v0.2 (HU-08 criterios 1-5). |

---

## Iteración de Auditoría 02 (Re-auditoría Estricta sobre Borrador v0.2)

### Lista de Verificación de Completitud y Reglas de Frontera

| Regla / Criterio | Verificación Estricta | Testeabilidad Automatizada | Estado |
| :--- | :--- | :--- | :--- |
| **BR-01 (Título)** | Tipos no-`str`, vacío tras `.strip()`, `> 200` chars -> `ValidationError` (`HTTP 400`). | Pruebas unitarias y HTTP de frontera (`0`, `1`, `200`, `201` chars). | Cumple |
| **BR-02 (Descripción)** | `None -> ""`, tipo no-`str`, `> 2000` chars -> `ValidationError` (`HTTP 400`). | Pruebas unitarias (`2000` ok, `2001` error). | Cumple |
| **BR-03 (Dominios cerrados)** | `priority in {"baja","media","alta"}`, `status in {"pendiente","en_progreso","completada"}`. | Parametrización `pytest` de valores válidos e inválidos. | Cumple |
| **BR-04 (Fecha límite)** | `"" -> None`, regex `^\d{4}-\d{2}-\d{2}$` + `date.fromisoformat`. | Pruebas con `"2026-02-30"`, `"2026-13-01"`, `""`, `"2026-12-31"`. | Cumple |
| **BR-05 (Etiquetas)** | Strip, `[1, 50]` chars, máx `20`, deduplicación *case-insensitive*. | Pruebas con duplicados, etiqueta vacía, `21` etiquetas, `51` chars. | Cumple |
| **BR-06 (Existencia deps)** | Rechazo con `ValidationError` (`HTTP 400`) si un ID de `depends_on` no existe. | Prueba de creación y actualización con ID inexistente. | Cumple |
| **BR-07 (DAG Acíclico)** | Bloqueo de autodependencia y ciclos directos/transitivos (`CircularDependencyError` / `HTTP 409`). | Pruebas `A->A`, `A<->B`, `A->B->C->A`. | Cumple |
| **BR-08 (Bloqueo completado)** | Bloqueo de completar con dependencias no completadas y bloqueo de reapertura con dependientes completadas (`DependencyBlockedError` / `HTTP 409`). | Pruebas de transición directa, `complete_task` y reapertura. | Cumple |
| **BR-09 (Integridad borrado)** | Rechazo con `HTTP 409` si tiene dependientes con `force=False`; desvinculación limpia si `force=True`. | Pruebas unitarias y REST con `force=false` y `force=true`. | Cumple |
| **BR-10 (Filtros y búsqueda)** | Conjunción `AND`, búsqueda *case-insensitive* en `title`, `description`, `tags`, filtro `overdue_only` con `reference_date`. | Pruebas combinadas y determinismo de orden `(created_at, id)`. | Cumple |
| **BR-11 (Persistencia JSON)** | `RLock`, escritura atómica `os.replace`, esquema `{"version": 1, "tasks": [...]}`, `StorageError` en corrupción. | Pruebas de persistencia entre instancias y archivo corrupto. | Cumple |
| **Contrato REST & UI** | Rutas `/api/*`, límite `1 MiB` (`413`), `Content-Type` (`415`), path traversal, frontend español sin CDNs. | Pruebas de integración contra `ThreadingHTTPServer` en puerto efímero (`port=0`). | Cumple |

### Conteo Final de Observaciones (v0.2)
- **Observaciones Críticas:** `0`
- **Observaciones Mayores:** `0`
- **Observaciones Menores:** `0`

---

**STATUS: APPROVED**  
**DICTAMEN: APROBADO SIN OBSERVACIONES CRÍTICAS O MAYORES**

Se autoriza la materialización del artefacto inmutable `specs/sprint_01/spec.md` (SRS v1.0) y el inicio del Pipeline Autónomo (Etapa 2: Fases B, C, D y E).
