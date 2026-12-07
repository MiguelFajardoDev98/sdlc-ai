# CONTEXTO INTEGRAL DEL PROYECTO SDLC-AI
**Documento Maestro de Estado, Arquitectura, Pruebas y Parametrización**
*Última actualización: 2026-12-01 (Sincronización Multiproyecto, CI y Hardening OWASP)*

---

## 1. METADATOS Y CONTEXTO INSTITUCIONAL
- **Título de la Tesis:** *SDLC-AI: Framework de Inteligencia Artificial Agéntica para el Ciclo de Vida del Desarrollo de Software (Caso de Estudio: Sistema de Alertas de Inventario para el Sector Retail de Moda en Colombia)*.
- **Tesista / Investigador:** Miguel Ángel Fajardo Cossio.
- **Asesor de Grado:** Wilson Eduardo Soto Forero.
- **Institución:** Politécnico Grancolombiano — Facultad de Ingeniería, Diseño e Innovación (ETIC 2026-1).
- **Directorio Raíz del Proyecto:** `<REPO_ROOT>`

---

## 2. RECAPITULACIÓN CRONOLÓGICA (DESDE EL INICIO DE LA ENTREGA 1 HASTA HOY)

### A. Solicitud y Ajustes Críticos
1. **Convención Estricta de SKU:** Se definió obligatoriamente el formato `MODELO-TALLA-COLOR` (ejemplos: `CAMISA_OXFORD-M-AZUL`, `JEAN_SLIM-32-INDIGO`, `VESTIDO_SEDA-S-ROJO`). Esto reemplazó cualquier esquema previo y se integró mediante una expresión regular robusta (`^[A-Z0-9_]+-[A-Z0-9]+-[A-Z0-9]+$`).
2. **Incorporación de Notas del Curso de Desarrollo con IA:**
   - **Día 1 (`Apuntes-Curso-Desarrollo-IA-Dia-1.pdf`):** Harness engineering, configuración de OpenCode/Antigravity, context engineering, guardarraíles inmutables (`docs/constitution.md`), contratos de rol (`AGENTS.md`) y memoria viva (`MEMORY.md`).
   - **Día 2 (`Apuntes-Curso-Desarrollo-IA-Dia-2.pdf`):** Harness avanzado, comandos personalizados (`.opencode/commands/feature.md`), Agent Skills (`.agents/skills/`), y desarrollo guiado por especificaciones (Spec-Driven Development - SDD) con sintaxis EARS.
   - **Día 3 (`Apuntes-Curso-Desarrollo-IA-Dia-3.pdf`):** Arquitectura multi-agente desacoplada (Coordinator, Planner, Implementer, Reviewer), pipelines deterministas con LLM, bucles autónomos de desarrollo/pruebas (*Autonomous QA Loop*) y validación de calidad.
3. **Desarrollo de las 3 Entregas Académicas:** Se redactaron y compilaron los documentos en Markdown, Word (`.docx` con sangría francesa y formato ETIC 2026-1 mediante Pandoc y `fix_apa_docx.py`) y PDF.

---

### B. Módulos de Software Implementados (`case_studies/retail_inventory/src/`)
1. **`data_ingestion.py`:**
   - Dataclass `InventoryItem` con atributos tipados: `sku`, `modelo`, `talla`, `color`, `categoria`, `tienda_id`, `ciudad`, `stock_actual`, `ventas_ultimos_30d`, `precio_unitario`.
   - Función `parse_sku(sku: str) -> Tuple[str, str, str]` con regex `^[A-Z0-9_]+-[A-Z0-9]+-[A-Z0-9]+$`.
   - Función `load_inventory_csv(filepath: str) -> List[InventoryItem]` con control de registros corruptos.
2. **`kpi_calculator.py`:**
   - Dataclass `InventoryKPI`.
   - Cálculo del DCI (Días de Cobertura de Inventario): $DCI = \frac{StockActual}{VentaDiariaPromedio}$.
   - Cómputo de Tasa de Quiebre de Stock (TQS) y consolidación agregada por tienda mediante `calculate_store_kpis()`.
3. **`alert_engine.py`:**
   - Enums `AlertSeverity` (`CRITICAL`, `WARNING`, `INFO`, `OPPORTUNITY`) y `AlertType` (`CRITICAL_STOCKOUT`, `WARNING_LOW_STOCK`, `OVERSTOCK_RISK`, `HEALTHY`, `TRANSFER_OPPORTUNITY`).
   - Clase `AlertEngine` con umbrales configurables (`critical_dci=7.0`, `warning_dci=15.0`, `overstock_dci=45.0`, `min_safety_stock=5`).
   - Algoritmo de redistribución y transferencia multitienda (`detect_transfers()`) y cálculo de matriz de confusión 4×4 + Macro `F1-score` (`compute_metrics()`).
4. **`gemini_reporter.py`:**
   - Integración con Google Gemini (`gemini-2.5-flash` configurable vía `GEMINI_MODEL`, SDK oficial `google-genai`).
   - Generador determinista de respaldo (`deterministic_local_fallback`) que formula informes ejecutivos estructurados en Markdown aun sin conexión o sin API Key, registrando el modo usado en telemetría.
5. **`replenishment_exporter.py`:**
   - Cálculo de stock de seguridad, stock objetivo y unidades a reponer por *lead time* regional, exportación a Excel en dos hojas con semaforización y sanitización preventiva contra inyección de fórmulas (`=`, `+`, `-`, `@`).
6. **`main.py`:**
   - Orquestador del pipeline completo E2E.
   - Generación de informe narrativo en `logs/executive_report.md`, libro Excel en `logs/reporte_reposicion_inventario.xlsx` y telemetría en `logs/execution_metrics.json`.

---

### C. Suites de Pruebas Automatizadas (`tests/` y `case_studies/*/tests/`)
- Arnés raíz (`tests/test_agent_harness.py`): 4 pruebas de contrato de skills, agentes y métricas ágiles.
- `case_studies/docx_to_markdown/tests/`: 19 pruebas (ingesta OOXML, formato GFM, CLI y guardarraíl anti-*path traversal*).
- `case_studies/retail_inventory/tests/`: 30 pruebas (`test_ingestion.py`, `test_kpi.py`, `test_alert_engine.py`, `test_reporter.py`, `test_replenishment.py` con mitigación de fórmula Excel, `test_main.py`).
- `case_studies/todo_list/tests/`: 12 pruebas (modelos, repositorio con recuperación JSON, ciclos DAG, API REST y cabeceras HTTP de seguridad).

---

### D. Certificación de Puertas de Calidad (Quality Gates)
- **Pylint Score:** `10.00 / 10.00` en los 3 casos de estudio certificados (Umbral requerido $\ge 7.0$).
- **Cobertura Pytest (`pytest-cov`):** **90%** en `retail_inventory` (30 pruebas), **97%** en `docx_to_markdown` (19 pruebas) y **97%** en `todo_list` (12 pruebas) — total **65 pruebas automatizadas** + batería ciega `10/10` (umbral requerido $\ge 80\%$).
- **Macro F1-Score Analítico:** `0.9606` sobre las 450 instancias del dataset sintético (Umbral requerido $\ge 0.80$; 16 discrepancias de frontera en $6{,}36 \le DCI < 7{,}00$).
- **Reducción de Tiempo ($\Delta T$):** `79.04%` ($E_{trad} = 105.0\text{ h}$ vs. $T_{SDLC-AI} = 22.01\text{ h}$), resultado preliminar frente a estimación paramétrica (umbral $\ge 30\%$).

---

## 3. MAPA DE ARCHIVOS Y DOCUMENTOS GENERADOS

```text
<REPO_ROOT>/
├── .agents/skills/                            # Catálogo de 11 habilidades modulares
│   ├── python_architect/SKILL.md              # Estándares PEP 484, SOLID y tipado
│   └── retail_strategist/SKILL.md             # Heurísticas de moda en Colombia y SKU MODELO-TALLA-COLOR
├── .github/workflows/ci.yml                   # CI multiplataforma (Ubuntu + Windows, Python 3.11/3.12)
├── .opencode/
│   ├── agents/                                # Descriptores de roles (coordinator, planner, implementer, reviewer, *.json)
│   └── commands/                              # Comandos (/feature, /status, /approve-spec)
├── docs/
│   ├── constitution.md                        # Leyes inmutables y Quality Gates
│   ├── antigravity_cli_runbook.md             # Manual operativo del arnés Antigravity CLI
│   ├── agent_efficiency_benchmark.md          # Diseño y resultados del benchmark A/B
│   ├── CONTEXTO_PROYECTO.md                   # Documento maestro de estado y parametrización
│   └── GITHUB_WORKFLOW.md                     # Guía de flujo Git y publicación
├── scripts/
│   ├── run_all.py                             # Orquestador multiplataforma de Quality Gates
│   ├── validate_agent_harness.py              # Validador de contratos del arnés
│   └── thesis/                                # Scripts de figuras, métricas ágiles y auditoría APA 7
├── tests/
│   └── test_agent_harness.py                  # Suite de 4 pruebas de gobernanza del arnés
├── case_studies/
│   ├── docx_to_markdown/                      # Validación base CLI (19 pruebas, 97% cov, Pylint 10/10)
│   ├── retail_inventory/                      # Caso principal retail (30 pruebas, 90% cov, Macro F1 0.9606)
│   └── todo_list/                             # App Web local Sesión B1 (12 pruebas, 97% cov, Pylint 10/10)
├── benchmarks/todo_list/                      # Experimento controlado A/B (n = 3 réplicas + retrabajo)
├── Entregables/                               # Documentos locales (Tesis .docx/.pdf y Presentación .pptx, excluidos de Git)
├── AGENTS.md                                  # Contratos de transición agéntica
├── ANTIGRAVITY.md                             # Máquina de estados y handoffs mínimos
├── MEMORY.md                                  # Estado de avance y bitácora
├── README.md                                  # Documentación principal del repositorio
└── run.sh                                     # Orquestador Bash multiproyecto
```

---

## 4. CÓMO PROBAR LOS AGENTES Y EL SISTEMA

### A. Ejecución del Arnés Completo de Verificación
Para correr en un solo paso la suite de pruebas unitarias, el cálculo de cobertura, la auditoría estática con Pylint y la ejecución E2E de todos los proyectos:

```bash
cd <REPO_ROOT>
python3 scripts/run_all.py all
# o en entornos POSIX/Bash:
./run.sh all
```

### B. Pruebas Granulares del Caso Retail (`case_studies/retail_inventory`)
1. **Ejecutar pruebas unitarias con reporte de cobertura detallado por línea:**
   ```bash
   cd case_studies/retail_inventory
   PYTHONPATH=. pytest --cov=src --cov-report=term-missing tests/
   ```
2. **Ejecutar auditoría de código con Pylint:**
   ```bash
   cd case_studies/retail_inventory
   PYTHONPATH=. pylint src/
   ```
3. **Ejecutar solo el motor analítico sobre un dataset alternativo:**
   ```bash
   cd case_studies/retail_inventory
   PYTHONPATH=. python3 src/main.py data/otro_dataset.csv
   ```

### C. Cómo Simular y Evaluar la Interacción de los Agentes
1. **Flujo de la Fase Asistida (Especificación y Auditoría):**
   - **Agente Analista (`analyst`):** Redacta el archivo `spec.md` en formato EARS (`Cuando [evento], el sistema debe [acción]`).
   - **Agente Auditor (`auditor`):** Evalúa el `spec.md` contra `docs/constitution.md` y emite `audit_report.md`. No se avanza a implementación si el dictamen es `RECHAZADO`.
2. **Flujo de la Fase Autónoma (Planificador -> Desarrollador -> Revisor):**
   - **Agente Planificador (`planner.md`):** Genera el archivo `plan.md` con la estrategia TDD, contratos de datos y casos de prueba.
   - **Agente Implementador (`implementer.md`):** Genera el código en `src/`.
   - **Agente Revisor (`reviewer.md`):** Dispara `pytest` y `pylint`. Si la cobertura es $< 80\%$ o pylint $< 7.0$, retroalimenta al implementador con los errores exactos hasta que el código pase limpio.
3. **Uso del Comando Personalizado `/feature`:**
   - En OpenCode / Antigravity, puedes invocar:
     ```text
     /feature Agregar regla de alerta para temporada navideña con demanda multiplicada por 2.5
     ```
   - El agente generará el plan estructurado sin alterar el código de producción hasta recibir aprobación.

---

## 5. GUÍA DE PARAMETRIZACIÓN DEL SISTEMA

### A. Parametrización de Umbrales Logísticos de Inventario
Los umbrales se encuentran en `src/alert_engine.py` (clase `AlertEngine`):
- `critical_dci_threshold` (por defecto `7.0` días): DCI por debajo del cual se dispara `CRITICAL_STOCKOUT`.
- `warning_dci_threshold` (por defecto `15.0` días): DCI por debajo del cual se dispara `WARNING_LOW_STOCK`.
- `overstock_dci_threshold` (por defecto `45.0` días): DCI por encima del cual se dispara `OVERSTOCK_RISK`.
- `min_transfer_safety_stock` (por defecto `5` unidades): Stock de reserva mínimo que una tienda cedente debe conservar tras una transferencia.

*Para instanciar con parámetros personalizados en `src/main.py`:*
```python
engine = AlertEngine(
    critical_dci_threshold=5.0,
    warning_dci_threshold=12.0,
    overstock_dci_threshold=40.0,
    min_transfer_safety_stock=10
)
```

### B. Parametrización de Variables de Entorno (`.env`)
Crear el archivo `.env` en la raíz copiando `.env.example`:
```bash
cp .env.example .env
```
Contenido de `.env`:
```ini
# Clave de API de Google Gemini (si se deja vacía o no existe, usa el fallback determinista)
GEMINI_API_KEY=<TU_CLAVE_API_GEMINI>
GEMINI_MODEL=gemini-2.5-flash

# Ruta por defecto al dataset de inventario
RETAIL_DATA_PATH=data/synthetic_retail_data.csv
```

### C. Parametrización de la Línea Base Matemática de la Tesis
Los valores paramétricos fijados en el anteproyecto aprobado y codificados en `src/main.py`, `docs/constitution.md` y `MEMORY.md` son:
- **Tasa de esfuerzo tradicional ($r$):** `3.0` horas por Punto de Historia (PH).
- **Alcance del proyecto piloto:** `35` Puntos de Historia.
- **Esfuerzo tradicional estimado ($E_{trad}$):** $35 \times 3{,}0 = 105{,}0$ horas.
- **Tiempo real medido SDLC-AI ($T_{SDLC-AI}$):** `22.01` horas (22 h asistidas + 0.01 h computacionales autónomas).
- **Umbral de validación de hipótesis ($\Delta T$):** $\Delta T \ge 30{,}00\%$.

---

## 6. HITOS DE CIERRE Y TRABAJOS FUTUROS OPCIONALES
Los entregables del Trabajo de Grado se encuentran completados al 100 % (código multiproyecto, 65 pruebas automatizadas, integración continua en `.github/workflows/ci.yml`, monografía compilada en DOCX/PDF y presentación de sustentación `.pptx` en `Entregables/`). Como extensión futura fuera del alcance actual queda la conexión con extractos reales de sistemas ERP comerciales (SAP, SIIGO o PosBerry) bajo acuerdos de confidencialidad y cumplimiento de la Ley 1581 de 2012.

---

## 7. ACTUALIZACIÓN OPERATIVA (2026-10-20)

Se completó la preparación del arnés para Antigravity CLI 1.3.5:

- El punto de entrada es el `Coordinator`.
- `/feature` inicia la Fase A y debe crear solo `spec_draft.md` y
  `audit_report.md`.
- El flujo se detiene en `WAITING_APPROVAL`.
- `/approve-spec <task_id>` materializa `spec.md` y desbloquea el pipeline
  autónomo.
- Los handoffs usan un `task_id` único y rutas canónicas.
- Las skills se activan progresivamente por intención y dominio.

Se incorporaron skills para desarrollo web, BI, ciencia de datos, big data,
matemáticas/estadística, producto, ventas/mercado, logística/distribución y
conversión DOCX a Markdown.

### Subproyecto validado

`case_studies/docx_to_markdown/` completó el flujo `sprint_01_conversion`:

- 18/18 pruebas exitosas.
- Pylint 10/10.
- Cobertura total medida: 95%.
- Conversión E2E de `SDLC-AI_Tesis_Entrega1.docx`.
- Manifiesto de trazabilidad generado.
- Archivo DOCX fuente sin modificación.

La guía para publicar y mantener el proyecto en GitHub está en
`docs/GITHUB_WORKFLOW.md`. La medición comparativa de tokens/costo del benchmark de
agentes está registrada en `docs/agent_efficiency_benchmark.json`.

---

## 8. ACTUALIZACIÓN OPERATIVA — REPOSICIÓN EN EXCEL Y ENTREGABLES ACADÉMICOS (2026-10-20 23:20 COT)

Se implementó y certificó la extensión del motor de reposición y la actualización integral de los documentos de tesis:

1. **Nuevo Módulo de Reposición en Excel (`src/replenishment_exporter.py`):**
   - Filtra referencias en estado `CRITICAL_STOCKOUT` y `WARNING_LOW_STOCK`.
   - Modela *lead times* de entrega por ciudad (Bogotá: 3d, Medellín: 4d, Cali: 5d, Barranquilla: 6d, Bucaramanga: 5d).
   - Calcula matemáticamente el stock de seguridad ($\max(5, \lceil 3 \times Venta \rceil)$), stock objetivo y unidades de reposición sugeridas.
   - Exporta el reporte ordenado por criticidad ($DCI$ ascendente) a `logs/reporte_reposicion_inventario.xlsx`, con 203 SKUs priorizados.
2. **Ampliación de la Suite de Pruebas Automatizadas:**
   - Creación de `tests/test_replenishment.py` (4 pruebas unitarias adicionales).
   - Total de pruebas del núcleo: **30 pruebas pasando** al 100% en 0.76 segundos.
   - Cobertura de código Pytest-cov aumentada al **88%** (329 sentencias, 41 omitidas).
   - Calificación Pylint estática mantenida en **10.00 / 10.00**.
3. **Actualización y Compilación de Entregables Académicos:**
   - **Entrega 1 (`SDLC-AI_Tesis_Entrega1.docx` y `.pdf` - 21 páginas):** Fundamentación del framework, arnés Antigravity CLI 1.3.5 y ficha técnica del subproyecto `docx_to_markdown` como la primera prueba de ejecución autónoma de los agentes.
   - **Entrega 2 (`SDLC-AI_Tesis_Entrega2.docx` y `.pdf` - 25 páginas):** Enfoque exclusivo en el sistema analítico retail con 450 SKUs, algoritmo de ventas y cobertura ($DCI$), reporte narrativo gerencial y módulo operativo de reposición en Excel (`reporte_reposicion_inventario.xlsx`).
   - **Entrega 3 Final (`SDLC-AI_Tesis_Entrega3_Final.docx` y `.pdf` - 30 páginas):** Monografía completa (Capítulos 1 a 8), resultados empíricos ($\Delta T = 79{,}04\%$), conclusiones, trabajo futuro y repositorio oficial: <https://github.com/MiguelFajardoDev98/sdlc-ai>.
   - Formateo riguroso bajo normas APA 7ma edición con la skill `academico` (metadatos YAML, tablas proporcionales sin sangría residual mediante `fix_apa_docx.py` y sangría francesa en referencias).
