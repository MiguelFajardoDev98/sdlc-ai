# Gestor de Tareas (To-Do List) — Sprint 01

Aplicación web en español y API REST desarrollada en Python usando **exclusivamente la librería estándar** en tiempo de ejecución, con persistencia atómica en JSON, soporte de dependencias DAG sin ciclos y cálculo de tareas vencidas.

## Ejecución (sin dependencias externas)

```bash
./run.sh --host 127.0.0.1 --port 8000 --data-file data/tasks.json
```

O directamente con Python:

```bash
PYTHONPATH=src python3 -m todo_list --host 127.0.0.1 --port 8000 --data-file data/tasks.json
```

Luego abrir `http://127.0.0.1:8000` en el navegador.

## Verificación de Calidad (QA)

```bash
pytest --cov=src/todo_list --cov-report=term-missing
pylint src/todo_list tests
```
