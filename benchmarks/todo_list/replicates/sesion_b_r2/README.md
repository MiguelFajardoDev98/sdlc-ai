# Aplicación Web de Lista de Tareas (To-Do List)

Aplicación web moderna en español para gestión de tareas con prioridades, fechas límite, etiquetas, grafo acíclico de dependencias y persistencia atómica en archivo JSON, implementada usando **exclusivamente la librería estándar de Python 3.10+** en tiempo de ejecución.

## Requisitos
- Python 3.10 o superior (cero dependencias externas en tiempo de ejecución).

## Ejecución Rápida
```bash
chmod +x run.sh
./run.sh
```
O directamente con Python:
```bash
PYTHONPATH=src python3 -m todo_list --host 127.0.0.1 --port 8000 --data-file data/tasks.json
```
Luego abre `http://127.0.0.1:8000` en tu navegador.

## Pruebas y Calidad
```bash
PYTHONPATH=src pytest --cov=src/todo_list --cov-report=term-missing -v
PYTHONPATH=src pylint src/todo_list tests
```
