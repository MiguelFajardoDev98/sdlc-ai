# Aplicación Web Local To-Do List (`todo_list` — Sesión B1 SDLC-AI)

Caso de estudio experimental del Trabajo de Grado **SDLC-AI**: aplicación Web local de gestión de tareas con grafo acíclico de dependencias, validación de invariantes y persistencia en JSON construida **exclusivamente con la librería estándar de Python** (cero dependencias externas en tiempo de ejecución).

---

## 1. Rol en la Investigación (Experimento Controlado A/B)

Este proyecto corresponde a la **Sesión B1** (condición gobernada por el arnés SDLC-AI) del experimento controlado A/B con $n = 3$ réplicas por condición (`A1–A3` sin arnés frente a `B1–B3` con SDLC-AI), cuya batería ciega de caos, réplicas adicionales y log de remediación se archivan en `../../benchmarks/todo_list/`.

- **Especificación formal:** `specs/sprint_01/spec.md` (12 requisitos en sintaxis EARS auditados).
- **Diseño técnico:** `specs/sprint_01/plan.md` (arquitectura en capas: `models`, `repository`, `service`, `web`).
- **Certificación QA:** `logs/qa_report.json`.

---

## 2. Métricas y Quality Gates Certificados (Sesión B1)

| Criterio de Calidad | Umbral Exigido | Resultado Sesión B1 | Referencia Media A/B ($n=3$) |
| :--- | :---: | :---: | :---: |
| **Análisis Estático (Pylint)** | $\ge 7{,}0 / 10{,}0$ | **10.00 / 10.0** (0 alertas) | `10.00 ± 0.00` vs. `9.26 ± 0.30` |
| **Cobertura de Pruebas (Pytest-cov)** | $\ge 85\%$ | **97%** (12 pruebas, incl. cabeceras OWASP/CSP) | `96.7 ± 1.5%` vs. `81.7 ± 5.8%` |
| **Batería Ciega de Caos (10 casos)** | $100\%$ integridad | **10 / 10 (100%)** | `93.3 ± 5.8%` vs. `73.3 ± 5.8%` |
| **Invariante de Grafo (`TC-09`)** | Bloqueo de reapertura | **Aprobado** | `0/3 fallos` vs. `3/3 fallos` sin arnés |

---

## 3. Estructura del Directorio

```text
case_studies/todo_list/
├── logs/
│   └── qa_report.json               # Certificación automatizada de QA
├── specs/sprint_01/                 # spec_draft.md, audit_report.md, spec.md, plan.md
├── src/todo_list/
│   ├── models.py                    # Entidades, enums y validaciones de frontera
│   ├── repository.py                # Persistencia atómica JSON y recuperación ante corrupción
│   ├── service.py                   # Reglas de negocio, detección de ciclos y consistencia DAG
│   ├── web.py                       # Servidor HTTP local + API REST en stdlib
│   └── static/                      # Interfaz gráfica (index.html, styles.css, app.js)
├── tests/
│   └── test_todo_list.py            # Suite de 12 pruebas unitarias e integración
├── pyproject.toml
├── run.sh
└── transcript_sesion_b.md           # Bitácora íntegra de trazabilidad de la Sesión B1
```

---

## 4. Ejecución Rápida

Desde la raíz del repositorio `SDLC-AI/`:

```bash
# Verificar pruebas, Pylint, servidor y batería ciega A/B:
python3 scripts/run_all.py todo

# Ejecutar el panel web local (http://localhost:8082):
PYTHONPATH=case_studies/todo_list/src python3 -m todo_list.web --port 8082
```
