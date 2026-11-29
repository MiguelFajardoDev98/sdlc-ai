# Reporte de Auditoría de Especificación — Sprint 01

**Proyecto:** Aplicación Web de Lista de Tareas (To-Do List) con Dependencias y Persistencia JSON  
**ID de Sprint:** `sprint_01`  
**Rol Ejecutor:** `Auditor_Agent` (Fase A — Control de Calidad de Requisitos)  
**Documento Auditado:** `specs/sprint_01/spec_draft.md`  
**STATUS:** `APPROVED`  
**DICTAMEN:** `DICTAMEN: APROBADO SIN OBSERVACIONES CRÍTICAS O MAYORES`  

---

## 1. Resumen del Proceso de Auditoría Estricta

La auditoría verificó `specs/sprint_01/spec_draft.md` contra los criterios de rechazo inmediato establecidos en `AGENTS.md` y `docs/constitution.md`:
1. Ausencia de términos subjetivos sin umbral numérico verificable.
2. Definición explícita de tipos de datos, longitudes máximas, enumeraciones y formatos de entrada/salida.
3. Criterios de aceptación 100% verificables mediante pruebas automatizadas (`pytest`).
4. Completitud de reglas de frontera (dependencias circulares, bloqueo de completado, fechas límite, eliminación con referencias dependientes, persistencia y seguridad HTTP).

### Historial de Iteración de Auditoría (Ciclo 1 -> Revisión -> Ciclo 2)
- **Ciclo 1 (Revisión Inicial):** Se detectaron 3 brechas potenciales (*Mayores* antes de la revisión):
  1. Falta de ordenamiento determinista especificado para `RF-02` (`list_tasks`).
  2. Ausencia de tabla explícita de rutas HTTP REST, esquema de error JSON y esquema del archivo JSON en `RF-08`.
  3. Falta de umbral numérico de rendimiento en `RNF` y restricción explícita sobre creación directa con `status="completada"` y dependencias pendientes en `RF-01`.
- **Ciclo 2 (Post-Refinamiento del `Analyst_Agent`):** Todas las observaciones fueron resueltas en `spec_draft.md` (secciones 2.1, 2.3, RF-01, RF-02, RF-08 y RNF-06).

---

## 2. Matriz de Verificación de Reglas de Frontera y Testabilidad

| Regla / Criterio Auditado | Verificación de Completitud | Trazabilidad a Pruebas Automatizadas | Severidad Residual |
| :--- | :--- | :--- | :--- |
| **Frontera 1:** Título vacío, espacios o > 200 caracteres | Tipo `str`, `1 <= len(title.strip()) <= 200` | `test_models.py`, `test_service.py`, `test_web.py` (`422`) | Ninguna |
| **Frontera 2:** Descripción > 2000 caracteres o `None` | Normalización `None -> ""`, máx. 2000 | `test_models.py` | Ninguna |
| **Frontera 3:** Enumeraciones `priority` y `status` | Valores cerrados (`baja/media/alta`, `pendiente/en_progreso/completada`), normalizados | `test_models.py`, `test_service.py` | Ninguna |
| **Frontera 4:** Formato de fecha `YYYY-MM-DD` | Regex + `date.fromisoformat`, rechazo de fechas inexistentes (`2026-02-31`) | `test_models.py`, `test_service.py` | Ninguna |
| **Frontera 5:** Etiquetas (`tags`) | Trim, descarte vacías, deduplicación case-insensitive, máx. 20 etiquetas, máx. 40 chars c/u | `test_models.py` | Ninguna |
| **Frontera 6:** Bloqueo de completado por dependencias previas | Aplica tanto en `complete_task` como en `create_task`/`update_task` con `status="completada"` | `test_service.py`, `test_web.py` (`409`) | Ninguna |
| **Frontera 7:** Invariante de reapertura / edición de dependencias | No permitir agregar dependencia incompleta a tarea completada ni reabrir tarea si tiene dependientes completadas | `test_service.py` | Ninguna |
| **Frontera 8:** Prevención de dependencias circulares | Detección en autodependencia (`A->A`), ciclo 2-nodos (`A->B->A`) y ciclo transitivo (`A->B->C->A`) | `test_service.py`, `test_web.py` (`409`) | Ninguna |
| **Frontera 9:** Dependencias inexistentes | Rechazo explícito si cualquier ID en `depends_on` no existe | `test_service.py`, `test_web.py` (`409`) | Ninguna |
| **Frontera 10:** Eliminación limpia de tareas dependidas | Remueve ID eliminado de `depends_on` de otras tareas y persiste JSON | `test_service.py`, `test_web.py` | Ninguna |
| **Frontera 11:** Conteo de tareas vencidas (`overdue`) | `due_date is not None and due_date < reference_date and status != "completada"` (vence hoy no es vencida) | `test_service.py`, `test_web.py` | Ninguna |
| **Frontera 12:** Persistencia JSON atómica y recuperación | Escritura atómica, archivo inexistente inicializa vacío, JSON corrupto lanza `StorageError` | `test_repository.py` | Ninguna |
| **Frontera 13:** Seguridad y límites HTTP | Límite de cuerpo `1_048_576` bytes, bloqueo *path traversal*, cabeceras `application/json; charset=utf-8` | `test_web.py` | Ninguna |

---

## 3. Registro de Observaciones

### Observaciones Críticas
- **0 encontradas.**

### Observaciones Mayores
- **0 encontradas** (las 3 observaciones del Ciclo 1 fueron subsanadas antes de emitir el dictamen final).

### Observaciones Menores (Informativas, no bloqueantes)
- **MIN-01:** En `RF-08`, tanto `PUT /api/tasks/{id}` como `PATCH /api/tasks/{id}` aceptarán actualizaciones parciales de campos proporcionados en el JSON para máxima ergonomía del cliente web y de consumidores API.
- **MIN-02:** Para `python -m todo_list`, la carpeta padre del `--data-file` (ej. `data/`) debe crearse automáticamente si no existe al momento de guardar por primera vez.

---

## 4. Dictamen Final

Con base en la verificación exhaustiva de completitud, consistencia lógica, definiciones de frontera y verificabilidad automatizada:

- **STATUS: APPROVED**
- **DICTAMEN: APROBADO SIN OBSERVACIONES CRÍTICAS O MAYORES**

Se autoriza la materialización inmutable de `specs/sprint_01/spec.md` y la transición al pipeline autónomo de Etapa 2 (`Architect_Agent`, `Developer_Agent`, `Tester_Agent`, `DevOps_Agent`).
