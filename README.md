# SDLC-AI: Framework de Inteligencia Artificial Agéntica para el Ciclo de Vida del Software

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![Code Quality: Pylint](https://img.shields.io/badge/pylint-10.00%2F10.0-brightgreen.svg)]()
[![Coverage: Pytest](https://img.shields.io/badge/coverage-90%25-brightgreen.svg)]()
[![Quality Gates](https://img.shields.io/badge/Quality%20Gates-Certified-success.svg)]()
[![Architecture](https://img.shields.io/badge/architecture-Multi--Project%20Workspace-informational.svg)]()
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![CI Quality Gates](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF.svg)](.github/workflows/ci.yml)

> **Framework de Investigación Aplicada en Ingeniería de Software**  
> **Institución:** Politécnico Grancolombiano — Facultad de Ingeniería, Diseño e Innovación (FIDI)  
> **Investigador Líder:** Miguel Ángel Fajardo Cossio  
> **Asesor Académico:** Wilson Eduardo Soto Forero  
> **Arquitectura:** Engine Multiproyecto con Especificación Front-Loaded (Sintaxis EARS) y Bucle Cerrado de QA

---

## 1. Descripción del Framework
**SDLC-AI** es una plataforma de Inteligencia Artificial Agéntica concebida para automatizar, orquestar y controlar con rigor técnico las fases del Ciclo de Vida del Desarrollo de Software (SDLC): análisis de requisitos, diseño arquitectónico, desarrollo, pruebas automatizadas y despliegue.

A diferencia de los asistentes conversacionales aislados que dependen de supervisión humana permanente línea a línea, SDLC-AI implementa el paradigma de **Spec-Driven Development (SDD)** y **Harness Engineering** sobre un entorno multi-proyecto:

1. **Fase de Especificación Asistida (Humano + Agentes):** El investigador colabora con el `Coordinator`, el `Analyst_Agent` y el `Auditor_Agent` para consolidar un Documento de Requisitos (SRS) en sintaxis formal EARS libre de ambigüedades. El flujo se detiene en la pausa obligatoria `WAITING_APPROVAL`.
2. **Pipeline de Ejecución Autónoma (Agentes en Bucle Cerrado):** Tras la aprobación humana explícita (`/approve-spec <task_id>`), el Coordinator materializa la especificación inmutable y encadena a los agentes `Architect`, `Developer`, `Tester` y `DevOps` sin intervención manual hasta certificar los *Quality Gates*.

---

## 2. Arquitectura del Sistema Multi-Agente

```mermaid
flowchart TD
    subgraph ENGINE ["SDLC-AI Framework Engine (Raíz)"]
        Coord["Coordinator Agent\n(/feature, /status, /approve-spec)"]
        Analyst["Analyst Agent\n(SRS en sintaxis EARS)"]
        Auditor["Auditor Agent\n(Auditoría y Cero Ambigüedades)"]
        Architect["Architect Agent\n(TDD, SOLID, PEP 484)"]
        Developer["Developer Agent\n(Codificación modular)"]
        Tester["Tester Agent\n(Loop cerrado: pytest + pylint)"]
        DevOps["DevOps Agent\n(Empaquetado y Telemetría)"]
    end

    subgraph PROJECTS ["Casos de Estudio y Validaciones (Subrutas Aisladas en case_studies/)"]
        Sub1["case_studies/docx_to_markdown/\nHerramienta CLI Base (97% cov, Pylint 10/10)"]
        Sub2["case_studies/retail_inventory/\nSistema Analítico Retail (90% cov, Pylint 10/10)"]
        Sub3["case_studies/todo_list/\nApp Web Local + Benchmark A/B (97% cov, Pylint 10/10)"]
    end

    ENGINE ==>|Orquesta| Sub1
    ENGINE ==>|Orquesta| Sub2
    ENGINE ==>|Orquesta| Sub3
```

---

## 3. Puertas de Calidad Innegociables (Quality Gates)

| Métrica de Calidad | Umbral Exigido | Resultado Obtenido en SDLC-AI | Estado |
| :--- | :---: | :---: | :---: |
| **Análisis Estático (Pylint)** | $\ge 7{,}0 / 10{,}0$ | **10.00 / 10.0** (3 subproyectos certificados) | ✅ SUPERADO |
| **Cobertura de Pruebas (Pytest-cov)** | $\ge 80\%$ | **90%** (Retail) / **97%** (DOCX) / **97%** (To-Do) | ✅ SUPERADO |
| **Precisión Analítica (Macro F1-score)** | $\ge 0{,}80$ | **0.9606** sobre 450 SKUs (matriz de confusión 4×4) | ✅ SUPERADO |
| **Batería Ciega de Caos (Benchmark A/B)** | $100\%$ no-regresión | **10/10 (100%)** vs. 7/10 (70%) sin arnés | ✅ SUPERADO |
| **Reducción Preliminar de Tiempo ($\Delta T$)** | $\ge 30\%$ | **79.04%** frente a estimación paramétrica | ✅ SUPERADO |

---

## 4. Estructura del Repositorio (Patrón Engine Multi-Proyecto)

```text
.
├── .agents/skills/                   # Catálogo de 11 habilidades modulares progresivas
│   ├── python_architect/             # Directrices SOLID, PEP 484 y diseño TDD
│   ├── web_engineering/              # Ingeniería web y APIs
│   ├── data_science/                 # Análisis numérico y modelos de datos
│   ├── big_data/                     # Procesamiento escalable
│   ├── business_intelligence/        # Modelado de métricas e indicadores
│   ├── math_statistics/              # Fórmulas y validaciones estadísticas
│   ├── document_conversion/          # Manipulación OOXML y Markdown
│   └── retail_strategist/            # Heurísticas de dominio (caso de estudio)
├── .opencode/
│   ├── agents/                       # Descriptores universales de agentes (100% agnósticos)
│   └── commands/                     # Comandos CLI (/feature, /status, /approve-spec)
├── .github/workflows/ci.yml          # Integración Continua (Ubuntu + Windows, Python 3.11/3.12)
├── docs/
│   ├── constitution.md               # Leyes invariables y Quality Gates del framework
│   ├── antigravity_cli_runbook.md    # Manual operativo del arnés Antigravity CLI
│   ├── agent_efficiency_benchmark.md # Benchmark experimental de calidad y tokens
│   ├── CONTEXTO_PROYECTO.md          # Documento maestro de estado y parametrización
│   └── GITHUB_WORKFLOW.md            # Guía operativa de ramas, CI y publicación
├── scripts/
│   ├── run_all.py                    # Orquestador multiplataforma de Quality Gates (CI/CD)
│   ├── validate_agent_harness.py     # Validador de contratos del arnés agéntico
│   └── thesis/                       # Scripts de figuras, métricas ágiles y auditoría APA 7
├── tests/
│   └── test_agent_harness.py         # Suite de pruebas de gobernanza del framework
├── AGENTS.md                         # Protocolo de roles y políticas de contexto
├── ANTIGRAVITY.md                    # Máquina de estados, handoffs mínimos y despacho
├── MEMORY.md                         # Estado vivo, cronograma y registro de ADRs
├── LICENSE                           # Licencia abierta MIT
├── pyproject.toml                    # Configuración de entorno de pruebas raíz
├── requirements.txt                  # Dependencias Python del workspace
├── run.sh                            # Orquestador multi-proyecto Bash "one-click"
│
├── case_studies/
│   ├── docx_to_markdown/             # Validación Base: Convertidor DOCX a Markdown (CLI)
│   │   ├── src/                      # Código fuente del convertidor (97% cov, anti-traversal)
│   │   ├── tests/                    # Suite de 19 pruebas unitarias (Pylint 10/10)
│   │   ├── logs/                     # Certificación QA (qa_report_sprint_01_conversion.json)
│   │   ├── specs/                    # Especificaciones EARS (sprint_01_conversion)
│   │   └── run.sh                    # Verificador autónomo del subproyecto
│   │
│   ├── retail_inventory/             # Caso de Estudio 1: Sistema Analítico Retail de Moda
│   │   ├── src/                      # Ingesta, KPIs, alertas, Gemini y Excel (90% cov, anti-fórmulas)
│   │   ├── tests/                    # Suite de 30 pruebas unitarias (Pylint 10/10)
│   │   ├── data/                     # Dataset de validación con 450 SKUs
│   │   ├── specs/                    # Especificaciones EARS de los Sprints 1 a 4
│   │   ├── logs/                     # Reporte narrativo, Excel de reposición y telemetría
│   │   └── run.sh                    # Verificador autónomo del caso de estudio
│   │
│   └── todo_list/                    # Caso de Estudio 2: App Web Local To-Do List (Sesión B1)
│       ├── src/todo_list/            # Arquitectura limpia + cabeceras HTTP seguras (CSP/OWASP)
│       ├── tests/                    # Suite de 12 pruebas unitarias (97% cobertura, Pylint 10/10)
│       ├── specs/sprint_01/          # Especificación EARS auditada y plan técnico
│       └── run.sh                    # Verificador autónomo del caso de estudio
│
└── benchmarks/todo_list/             # Experimento Controlado A/B (n = 3 réplicas + retrabajo)
    ├── sesion_a_baseline/            # Solución A1 sin arnés y bitácora exportada
    ├── sesion_a_remediated/          # Remediación cronometrada sobre A1 (155.69 s)
    ├── replicates/                   # Réplicas independientes A2, A3, B2 y B3
    ├── blind_chaos_suite.py          # Batería ciega de 10 pruebas funcionales y de caos
    └── REPORTE_COMPARATIVO_TESIS.md  # Informe comparativo de tiempos y calidad
```

---

## 5. Instrucciones de Ejecución Rápida

### Requisitos Previos
- Python 3.10 o superior en Linux, macOS o Windows.
- Git (y opcionalmente Bash en entornos POSIX).

### Ejecución Integral de Todos los Proyectos (Linux / macOS / Windows)
```bash
git clone https://github.com/MiguelFajardoDev98/sdlc-ai.git
cd sdlc-ai

# Opción A (Multiplataforma: Windows, macOS, Linux):
python scripts/run_all.py all

# Opción B (POSIX / Bash):
chmod +x run.sh case_studies/docx_to_markdown/run.sh case_studies/retail_inventory/run.sh case_studies/todo_list/run.sh
./run.sh all
```

> El repositorio cuenta además con flujo de Integración Continua en [`.github/workflows/ci.yml`](.github/workflows/ci.yml) (matriz Ubuntu y Windows, Python 3.11 y 3.12, mínimo privilegio `contents: read`), controles OWASP (cabeceras HTTP/CSP, anti-*path traversal* y anti-*formula injection* en Excel), integración con Google Gemini (`gemini-2.5-flash` vía `google-genai`, con respaldo determinista local sin clave de API) y licencia abierta [MIT](LICENSE).

### Ejecución Focalizada por Proyecto
```bash
# Probar únicamente el arnés y contratos agénticos:
./run.sh harness

# Probar el subproyecto de conversión documental:
./run.sh docx

# Probar el caso de estudio de retail de moda:
./run.sh retail

# Probar el caso de estudio To-Do List y el benchmark comparativo A/B:
./run.sh todo
```

---

## 6. ¿Cómo Crear un Nuevo Caso de Estudio o Herramienta?

El framework SDLC-AI permite crear cualquier nuevo desarrollo en su propia subruta sin tocar el código existente:

1. **Solicitar el nuevo requerimiento al Coordinator:**
   ```text
   /feature Desarrollar una API de procesamiento de pagos bancarios --project case_studies/fintech_payments
   ```
2. **Fase Asistida:** El `Analyst_Agent` y el `Auditor_Agent` generan `case_studies/fintech_payments/specs/spec.md`.
3. **Aprobación:** Ejecutas `/approve-spec fintech_payments`.
4. **Pipeline Autónomo:** Los agentes `Architect`, `Developer`, `Tester` y `DevOps` generan el código en `src/`, las pruebas en `tests/` y el ejecutor `run.sh` dentro de esa subruta, certificando los Quality Gates de forma 100% aislada.

---

## 7. Créditos y Citación Académica
- **Investigador:** Miguel Ángel Fajardo Cossio (`manfajardoc@poligran.edu.co`)
- **Asesor:** Wilson Eduardo Soto Forero
- **Trabajo de Grado:** *SDLC-AI: Framework de Inteligencia Artificial Agéntica para el Ciclo de Vida del Desarrollo de Software*. Politécnico Grancolombiano, 2026.
