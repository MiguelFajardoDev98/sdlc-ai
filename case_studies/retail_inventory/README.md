# Sistema Analítico de Alertas y Reposición de Inventario (`retail_inventory`)

Caso de estudio principal del Trabajo de Grado **SDLC-AI**: sistema analítico modular en Python para el diagnóstico de inventarios multitienda, detección de traslados horizontales y generación de órdenes de reposición en Excel para el sector retail de moda en Colombia.

---

## 1. Estado del Proyecto en SDLC-AI

- **Alcance:** 4 Sprints (`sprint_01_ingestion` a `sprint_04_devops`), 11 Historias de Usuario (`HU-01`–`HU-11`), 35 Puntos de Historia (PH).
- **Estado del Pipeline:** `COMPLETED` (100 % de historias y Quality Gates certificados).
- **Convención de SKU:** `MODELO-TALLA-COLOR` (validado con `^[A-Z0-9_]+-[A-Z0-9]+-[A-Z0-9]+$`).
- **Dataset de Validación:** `data/synthetic_retail_data.csv` (450 SKUs sintéticos en Bogotá, Medellín, Cali, Barranquilla y Bucaramanga).

---

## 2. Métricas y Quality Gates Certificados

| Criterio de Calidad | Umbral Exigido | Resultado Medido | Estado |
| :--- | :---: | :---: | :---: |
| **Análisis Estático (Pylint)** | $\ge 7{,}0 / 10{,}0$ | **10.00 / 10.0** (0 alertas) | ✅ SUPERADO |
| **Cobertura de Pruebas (Pytest-cov)** | $\ge 80\%$ | **90%** (30 pruebas pasando, incl. anti-fórmulas Excel) | ✅ SUPERADO |
| **Desempeño Analítico (Macro F1)** | $\ge 0{,}80$ | **0.9606** (matriz de confusión 4×4) | ✅ SUPERADO |
| **Exportación Operativa Excel** | `.xlsx` válido | **203 SKUs** priorizados en 2 hojas | ✅ SUPERADO |
| **Reducción Preliminar de Tiempo ($\Delta T$)** | $\ge 30\%$ | **79.04%** (`22.01 h` vs. `105.00 h`) | ✅ SUPERADO |

---

## 3. Arquitectura de Módulos (`src/`)

```text
case_studies/retail_inventory/
├── data/
│   └── synthetic_retail_data.csv        # 450 SKUs en 5 ciudades colombianas
├── logs/
│   ├── confusion_matrix_retail.json     # Matriz de confusión 4×4 y Macro F1 (0.9606)
│   ├── execution_metrics.json           # Telemetría E2E y validación de Delta T
│   ├── executive_report.md              # Informe gerencial (respaldo determinista / Gemini)
│   ├── metricas_gestion_proyecto.json   # Puntos de historia, Burndown y Velocidad
│   └── reporte_reposicion_inventario.xlsx # Libro Excel (ignorado en Git, generado al correr)
├── specs/                               # SRS EARS, auditorías y TDD de Sprints 1 a 4
├── src/
│   ├── data_ingestion.py                # Validación regex de SKU e ingesta segura de CSV
│   ├── kpi_calculator.py                # Cálculo de DCI, TQS y valorización COP
│   ├── alert_engine.py                  # 4 niveles de alerta, traslados y Macro F1
│   ├── gemini_reporter.py               # Reportería con gemini-2.5-flash + fallback local
│   ├── replenishment_exporter.py        # Exportación Excel priorizada por criticidad
│   └── main.py                          # Orquestador CLI extremo a extremo
├── tests/                               # 30 pruebas unitarias e integración
├── pyproject.toml
└── run.sh
```

---

## 4. Ejecución Rápida

Desde la raíz del repositorio `SDLC-AI/`:

```bash
# Opción multiplataforma (Linux, macOS, Windows):
python3 scripts/run_all.py retail

# Opción Bash:
./run.sh retail
```

O directamente dentro de este directorio:

```bash
cd case_studies/retail_inventory
./run.sh
```
