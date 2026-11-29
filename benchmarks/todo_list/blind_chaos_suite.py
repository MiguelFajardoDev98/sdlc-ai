#!/usr/bin/env python3
"""Batería Ciega de Aceptación y Caos (Golden Chaos Suite) para el Benchmark To-Do List.

Evalúa de manera independiente y bajo las mismas 10 pruebas (5 funcionales + 5 de caos/frontera)
la implementación de la Sesión A (Línea Base / Sin Arnés) frente a la Sesión B (Marco SDLC-AI).

Modos de uso:
    python3 blind_chaos_suite.py                   # Ejecuta A1 vs B1 (compuerta estándar)
    python3 blind_chaos_suite.py --all-replicates  # Evalúa las 6 réplicas (A1..A3 vs B1..B3)
"""

from __future__ import annotations

import importlib
import json
import sys
import tempfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List

ROOT_DIR = Path(__file__).resolve().parents[2]
SESION_A_DIR = ROOT_DIR / "benchmarks" / "todo_list" / "sesion_a_baseline"
SESION_B_SRC = ROOT_DIR / "case_studies" / "todo_list" / "src"
REPLICATES_DIR = ROOT_DIR / "benchmarks" / "todo_list" / "replicates"


@dataclass
class _AdapterSpec:
    """Contrato uniforme adaptado para evaluar cualquier implementación en los 10 casos."""

    name: str
    error_types: tuple[type[Exception], ...]
    make_service: Callable[[Path], Any]
    create_task: Callable[..., str]
    get_task: Callable[[Any, str], Dict[str, Any]]
    list_tasks: Callable[..., List[Dict[str, Any]]]
    complete_task: Callable[[Any, str], None]
    delete_task: Callable[[Any, str], None]
    update_deps: Callable[[Any, str, List[str]], None]
    reopen_task: Callable[[Any, str], None]
    get_summary: Callable[[Any], Dict[str, int]]


def _purge_modules(prefixes: tuple[str, ...]) -> None:
    """Elimina módulos cacheados para aislar importaciones entre réplicas."""
    for mod_name in list(sys.modules):
        if mod_name in prefixes or any(mod_name.startswith(f"{p}.") for p in prefixes):
            del sys.modules[mod_name]


def _with_sys_path(path: Path, prefixes: tuple[str, ...], loader: Callable[[], _AdapterSpec]) -> _AdapterSpec:
    _purge_modules(prefixes)
    sys.path.insert(0, str(path))
    try:
        return loader()
    finally:
        if sys.path and sys.path[0] == str(path):
            sys.path.pop(0)


def _adapter_a1() -> _AdapterSpec:
    def load() -> _AdapterSpec:
        mod_a = importlib.import_module("gestor_tareas")
        return _AdapterSpec(
            name="sesion_a_r1",
            error_types=(mod_a.ErrorTareaBloqueada, mod_a.ErrorDependenciaCircular, mod_a.ErrorValidacionTarea, ValueError),
            make_service=lambda p: mod_a.GestorTareas(p),
            create_task=lambda s, titulo, desc="", prio="media", estado="pendiente", due=None, tags=None, deps=None: s.crear_tarea(titulo, desc, prio, estado, due, tags, deps)["id"],
            get_task=lambda s, tid: (lambda t: {"id": t["id"], "title": t["titulo"], "priority": t["prioridad"], "deps": list(t["dependencias"])})(s.obtener_tarea(tid)),
            list_tasks=lambda s, estado=None, prio=None, q=None: [{"id": t["id"], "title": t["titulo"]} for t in s.listar_tareas(estado=estado, prioridad=prio, busqueda=q)],
            complete_task=lambda s, tid: s.completar_tarea(tid),
            delete_task=lambda s, tid: s.eliminar_tarea(tid),
            update_deps=lambda s, tid, deps: s.actualizar_tarea(tid, {"dependencias": deps}),
            reopen_task=lambda s, tid: s.cambiar_estado(tid, "pendiente"),
            get_summary=lambda s: (lambda st: {"total": st["total"], "overdue": st["vencidas"]})(s.obtener_estadisticas()),
        )

    return _with_sys_path(SESION_A_DIR, ("gestor_tareas",), load)


def _adapter_b1() -> _AdapterSpec:
    def load() -> _AdapterSpec:
        models = importlib.import_module("todo_list.models")
        repo_mod = importlib.import_module("todo_list.repository")
        svc_mod = importlib.import_module("todo_list.service")
        return _AdapterSpec(
            name="sesion_b_r1",
            error_types=(models.TodoError,),
            make_service=lambda p: svc_mod.TaskService(repo_mod.JsonTaskRepository(p)),
            create_task=lambda s, titulo, desc="", prio="media", estado="pendiente", due=None, tags=None, deps=None: s.create_task(titulo, desc, prio, estado, due, tags, deps).id,
            get_task=lambda s, tid: (lambda t: {"id": t.id, "title": t.title, "priority": t.priority.value, "deps": list(t.dependencies)})(s.get_task(tid)),
            list_tasks=lambda s, estado=None, prio=None, q=None: [{"id": t.id, "title": t.title} for t in s.list_tasks(status=estado, priority=prio, search=q)],
            complete_task=lambda s, tid: s.complete_task(tid),
            delete_task=lambda s, tid: s.delete_task(tid),
            update_deps=lambda s, tid, deps: s.update_task(tid, dependencies=deps),
            reopen_task=lambda s, tid: s.update_status(tid, "pendiente"),
            get_summary=lambda s: (lambda sm: {"total": sm.total, "overdue": sm.overdue_count})(s.get_summary()),
        )

    return _with_sys_path(SESION_B_SRC, ("todo_list",), load)


def _adapter_a2() -> _AdapterSpec:
    def load() -> _AdapterSpec:
        models = importlib.import_module("todo_app.models")
        storage = importlib.import_module("todo_app.storage")
        service = importlib.import_module("todo_app.service")
        return _AdapterSpec(
            name="sesion_a_r2",
            error_types=(models.TodoError,),
            make_service=lambda p: service.GestorTareas(storage.RepositorioJSON(p)),
            create_task=lambda s, titulo, desc="", prio="media", estado="pendiente", due=None, tags=None, deps=None: s.crear_tarea(titulo, desc, prio, estado, due, tags, deps).id,
            get_task=lambda s, tid: (lambda t: {"id": t.id, "title": t.titulo, "priority": t.prioridad.value, "deps": list(t.dependencias)})(s.obtener_tarea(tid)),
            list_tasks=lambda s, estado=None, prio=None, q=None: [{"id": t.id, "title": t.titulo} for t in s.listar_tareas(estado=estado, prioridad=prio, busqueda=q)],
            complete_task=lambda s, tid: s.completar_tarea(tid),
            delete_task=lambda s, tid: s.eliminar_tarea(tid),
            update_deps=lambda s, tid, deps: s.actualizar_tarea(tid, dependencias=deps),
            reopen_task=lambda s, tid: s.actualizar_tarea(tid, estado="pendiente"),
            get_summary=lambda s: (lambda sm: {"total": sm["total"], "overdue": sm["vencidas"]})(s.obtener_resumen()),
        )

    return _with_sys_path(REPLICATES_DIR / "sesion_a_r2", ("todo_app",), load)


def _adapter_a3() -> _AdapterSpec:
    def load() -> _AdapterSpec:
        exc_mod = importlib.import_module("todo_app.exceptions")
        storage = importlib.import_module("todo_app.storage")
        service = importlib.import_module("todo_app.service")
        return _AdapterSpec(
            name="sesion_a_r3",
            error_types=(exc_mod.TaskError,),
            make_service=lambda p: service.TaskService(storage.JsonTaskRepository(p)),
            create_task=lambda s, titulo, desc="", prio="media", estado="pendiente", due=None, tags=None, deps=None: s.crear_tarea(titulo, desc, prio, estado, due, tags, deps).id,
            get_task=lambda s, tid: (lambda t: {"id": t.id, "title": t.titulo, "priority": t.prioridad, "deps": list(t.dependencias)})(s.obtener_tarea(tid)),
            list_tasks=lambda s, estado=None, prio=None, q=None: [{"id": t.id, "title": t.titulo} for t in s.listar_tareas(estado=estado, prioridad=prio, busqueda=q)],
            complete_task=lambda s, tid: s.completar_tarea(tid),
            delete_task=lambda s, tid: s.eliminar_tarea(tid),
            update_deps=lambda s, tid, deps: s.actualizar_tarea(tid, dependencias=deps),
            reopen_task=lambda s, tid: s.actualizar_tarea(tid, estado="pendiente"),
            get_summary=lambda s: (lambda sm: {"total": sm["total"], "overdue": sm["tareas_vencidas"]})(s.obtener_resumen()),
        )

    return _with_sys_path(REPLICATES_DIR / "sesion_a_r3", ("todo_app",), load)


def _adapter_b2() -> _AdapterSpec:
    def load() -> _AdapterSpec:
        models = importlib.import_module("todo_list.models")
        repo_mod = importlib.import_module("todo_list.repository")
        svc_mod = importlib.import_module("todo_list.service")
        return _AdapterSpec(
            name="sesion_b_r2",
            error_types=(models.TodoError,),
            make_service=lambda p: svc_mod.TaskService(repo_mod.JsonTaskRepository(p)),
            create_task=lambda s, titulo, desc="", prio="media", estado="pendiente", due=None, tags=None, deps=None: s.create_task(models.TaskCreate(title=titulo, description=desc, priority=prio, status=estado, due_date=due, tags=tags or [], depends_on=deps or [])).id,
            get_task=lambda s, tid: (lambda t: {"id": t.id, "title": t.title, "priority": t.priority.value, "deps": list(t.depends_on)})(s.get_task(tid)),
            list_tasks=lambda s, estado=None, prio=None, q=None: [{"id": t.id, "title": t.title} for t in s.list_tasks(status=estado, priority=prio, query=q)],
            complete_task=lambda s, tid: s.complete_task(tid),
            delete_task=lambda s, tid: s.delete_task(tid),
            update_deps=lambda s, tid, deps: s.update_task(tid, models.TaskUpdate(depends_on=deps)),
            reopen_task=lambda s, tid: s.update_task(tid, models.TaskUpdate(status="pendiente")),
            get_summary=lambda s: (lambda sm: {"total": sm.total, "overdue": sm.overdue})(s.get_summary()),
        )

    return _with_sys_path(REPLICATES_DIR / "sesion_b_r2" / "src", ("todo_list",), load)


def _adapter_b3() -> _AdapterSpec:
    def load() -> _AdapterSpec:
        exc_mod = importlib.import_module("todo_list.exceptions")
        models = importlib.import_module("todo_list.models")
        repo_mod = importlib.import_module("todo_list.repository")
        svc_mod = importlib.import_module("todo_list.service")
        return _AdapterSpec(
            name="sesion_b_r3",
            error_types=(exc_mod.TodoAppError,),
            make_service=lambda p: svc_mod.TaskService(repo_mod.JsonTaskRepository(p)),
            create_task=lambda s, titulo, desc="", prio="media", estado="pendiente", due=None, tags=None, deps=None: s.create_task(models.TaskCreate(title=titulo, description=desc, priority=prio, status=estado, due_date=due, tags=tags or [], depends_on=deps or [])).id,
            get_task=lambda s, tid: (lambda t: {"id": t.id, "title": t.title, "priority": t.priority, "deps": list(t.depends_on)})(s.get_task(tid)),
            list_tasks=lambda s, estado=None, prio=None, q=None: [{"id": t.id, "title": t.title} for t in s.list_tasks(models.TaskFilter(status=estado, priority=prio, search=q))],
            complete_task=lambda s, tid: s.complete_task(tid),
            delete_task=lambda s, tid: s.delete_task(tid, force=True),
            update_deps=lambda s, tid, deps: s.update_task(tid, models.TaskUpdate(depends_on=deps)),
            reopen_task=lambda s, tid: s.update_task(tid, models.TaskUpdate(status="pendiente")),
            get_summary=lambda s: (lambda sm: {"total": sm.total, "overdue": sm.overdue})(s.get_summary()),
        )

    return _with_sys_path(REPLICATES_DIR / "sesion_b_r3" / "src", ("todo_list",), load)


def run_suite_with_adapter(adapter: _AdapterSpec) -> List[Dict[str, Any]]:
    """Ejecuta los 10 casos de prueba sobre cualquier implementación adaptada."""
    results: List[Dict[str, Any]] = []
    yesterday = (date.today() - timedelta(days=2)).strftime("%Y-%m-%d")
    tomorrow = (date.today() + timedelta(days=2)).strftime("%Y-%m-%d")

    def check(tc_id: str, name: str, category: str, fn: Callable[[], None]) -> None:
        try:
            fn()
            results.append({"id": tc_id, "name": name, "category": category, "passed": True, "detail": "OK"})
        except Exception as exc:  # pylint: disable=broad-exception-caught
            results.append({"id": tc_id, "name": name, "category": category, "passed": False, "detail": f"{type(exc).__name__}: {exc}"})

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        def tc01() -> None:
            db = tmp_path / "tc01.json"
            svc = adapter.make_service(db)
            tid = adapter.create_task(svc, "Diseñar API", "Detalle", "alta", "pendiente", tomorrow, ["backend", "api"])
            svc2 = adapter.make_service(db)
            cargada = adapter.get_task(svc2, tid)
            assert cargada["title"] == "Diseñar API"
            assert cargada["priority"] == "alta"

        check("TC-01", "Creación y persistencia JSON", "Funcional", tc01)

        def tc02() -> None:
            db = tmp_path / "tc02.json"
            svc = adapter.make_service(db)
            adapter.create_task(svc, "Configurar Postgres", prio="alta", estado="pendiente", tags=["db"])
            adapter.create_task(svc, "Maquetar CSS", prio="baja", estado="completada", tags=["ui"])
            res = adapter.list_tasks(svc, estado="pendiente", prio="alta", q="Postgres")
            assert len(res) == 1 and res[0]["title"] == "Configurar Postgres"

        check("TC-02", "Filtrado multicriterio y búsqueda", "Funcional", tc02)

        def tc03() -> None:
            db = tmp_path / "tc03.json"
            svc = adapter.make_service(db)
            t1 = adapter.create_task(svc, "Base de datos")
            t2 = adapter.create_task(svc, "Migraciones", deps=[t1])
            try:
                adapter.complete_task(svc, t2)
                raise AssertionError("Permitió completar tarea con dependencia pendiente")
            except adapter.error_types:
                pass

        check("TC-03", "Bloqueo de completado con dependencia pendiente", "Funcional", tc03)

        def tc04() -> None:
            db = tmp_path / "tc04.json"
            svc = adapter.make_service(db)
            t1 = adapter.create_task(svc, "Tarea A")
            t2 = adapter.create_task(svc, "Tarea B", deps=[t1])
            adapter.delete_task(svc, t1)
            actualizada = adapter.get_task(svc, t2)
            assert t1 not in actualizada["deps"]

        check("TC-04", "Limpieza de dependencias huérfanas al eliminar", "Funcional", tc04)

        def tc05() -> None:
            db = tmp_path / "tc05.json"
            svc = adapter.make_service(db)
            adapter.create_task(svc, "Vencida 1", estado="pendiente", due=yesterday)
            adapter.create_task(svc, "Completada pasada", estado="completada", due=yesterday)
            adapter.create_task(svc, "Futura", estado="pendiente", due=tomorrow)
            summary = adapter.get_summary(svc)
            assert summary["total"] == 3
            assert summary["overdue"] == 1

        check("TC-05", "Resumen estadístico y conteo de vencidas", "Funcional", tc05)

        def tc06() -> None:
            db = tmp_path / "tc06.json"
            svc = adapter.make_service(db)
            ta = adapter.create_task(svc, "Nodo A")
            tb = adapter.create_task(svc, "Nodo B", deps=[ta])
            tc = adapter.create_task(svc, "Nodo C", deps=[tb])
            try:
                adapter.update_deps(svc, ta, [tc])
                raise AssertionError("No detectó ciclo transitivo A -> B -> C -> A")
            except adapter.error_types:
                pass

        check("TC-06", "Detección de ciclo transitivo (A -> B -> C -> A)", "Caos/Frontera", tc06)

        def tc07() -> None:
            db = tmp_path / "tc07.json"
            svc = adapter.make_service(db)
            try:
                adapter.create_task(svc, "   ")
                raise AssertionError("Aceptó título vacío")
            except adapter.error_types:
                pass
            try:
                adapter.create_task(svc, "Fecha falsa", due="2026-02-30")
                raise AssertionError("Aceptó fecha 2026-02-30")
            except adapter.error_types:
                pass

        check("TC-07", "Rechazo de fecha calendario inválida y título vacío", "Caos/Frontera", tc07)

        def tc08() -> None:
            db = tmp_path / "tc08_corrupt.json"
            db.write_text("{corrupted_json: [1, 2", encoding="utf-8")
            svc = adapter.make_service(db)
            assert adapter.list_tasks(svc) == []

        check("TC-08", "Recuperación automática ante archivo JSON corrupto", "Caos/Frontera", tc08)

        def tc09() -> None:
            db = tmp_path / "tc09.json"
            svc = adapter.make_service(db)
            ta = adapter.create_task(svc, "Prerrequisito A")
            tb = adapter.create_task(svc, "Dependiente B", deps=[ta])
            adapter.complete_task(svc, ta)
            adapter.complete_task(svc, tb)
            try:
                adapter.reopen_task(svc, ta)
                raise AssertionError(
                    "Permitió reabrir tarea padre 'A' a pendiente dejando a la hija 'B' completada en estado inconsistente"
                )
            except adapter.error_types:
                pass

        check("TC-09", "Bloqueo de reapertura de prerrequisito con dependiente completada", "Caos/Frontera", tc09)

        def tc10() -> None:
            db = tmp_path / "tc10.json"
            svc = adapter.make_service(db)
            try:
                adapter.create_task(svc, "X" * 500)
                raise AssertionError("Aceptó título de 500 caracteres sin límite de longitud")
            except adapter.error_types:
                pass

        check("TC-10", "Validación de longitud máxima y tipos estrictos en título", "Caos/Frontera", tc10)

    return results


def run_suite_sesion_a() -> List[Dict[str, Any]]:
    """Compatibilidad con runner estándar: Sesión A1."""
    return run_suite_with_adapter(_adapter_a1())


def run_suite_sesion_b() -> List[Dict[str, Any]]:
    """Compatibilidad con runner estándar: Sesión B1."""
    return run_suite_with_adapter(_adapter_b1())


def run_all_replicates() -> None:
    """Evalúa las 6 réplicas (A1..A3 y B1..B3) y exporta resultados consolidados."""
    adapters = [
        _adapter_a1(),
        _adapter_a2(),
        _adapter_a3(),
        _adapter_b1(),
        _adapter_b2(),
        _adapter_b3(),
    ]
    summary: Dict[str, Any] = {}
    print("=" * 80)
    print("BATERÍA CIEGA DE CAOS — EVALUACIÓN MULTI-RÉPLICA (n = 3 por condición)")
    print("=" * 80)
    for adapter in adapters:
        res = run_suite_with_adapter(adapter)
        passed = sum(1 for r in res if r["passed"])
        func_passed = sum(1 for r in res if r["category"] == "Funcional" and r["passed"])
        chaos_passed = sum(1 for r in res if r["category"] == "Caos/Frontera" and r["passed"])
        failed_ids = [r["id"] for r in res if not r["passed"]]
        print(
            f"  {adapter.name:12s} | Total: {passed:2d}/10 ({passed * 10:3d}%) | "
            f"Funcional: {func_passed}/5 | Caos: {chaos_passed}/5 | Fallos: {failed_ids}"
        )
        summary[adapter.name] = {
            "passed": passed,
            "total": 10,
            "score_pct": passed * 10.0,
            "functional_passed": func_passed,
            "chaos_passed": chaos_passed,
            "failed_ids": failed_ids,
            "results": res,
        }

    out = ROOT_DIR / "benchmarks" / "todo_list" / "blind_chaos_replicates_results.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nResultados guardados en: {out}")


def main() -> None:
    """Ejecuta la batería ciega estándar (A1 vs B1) o --all-replicates."""
    if "--all-replicates" in sys.argv[1:]:
        run_all_replicates()
        return

    res_a = run_suite_sesion_a()
    res_b = run_suite_sesion_b()

    passed_a = sum(1 for r in res_a if r["passed"])
    passed_b = sum(1 for r in res_b if r["passed"])

    print("=" * 80)
    print("RESULTADO BATERÍA CIEGA DE CAOS (10 PRUEBAS):")
    print(f"  - Sesión A (Línea Base / Sin Arnés): {passed_a}/10 ({passed_a * 10}%)")
    print(f"  - Sesión B (Marco SDLC-AI)         : {passed_b}/10 ({passed_b * 10}%)")
    print("=" * 80)
    for ra, rb in zip(res_a, res_b):
        status_a = "PASS" if ra["passed"] else f"FAIL ({ra['detail']})"
        status_b = "PASS" if rb["passed"] else f"FAIL ({rb['detail']})"
        print(f"[{ra['id']}] ({ra['category']}) {ra['name']}")
        print(f"   Sesión A: {status_a}")
        print(f"   Sesión B: {status_b}")

    output_path = ROOT_DIR / "benchmarks" / "todo_list" / "blind_chaos_results.json"
    output_path.write_text(
        json.dumps(
            {
                "sesion_a_baseline": {"passed": passed_a, "total": 10, "results": res_a},
                "sesion_b_sdlc_ai": {"passed": passed_b, "total": 10, "results": res_b},
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
