# Informe de Benchmark Empírico ($n = 3$): Línea Base (Sin Arnés) vs. Marco SDLC-AI

**Caso de Estudio Experimental:** Aplicación Web Local de Gestión de Tareas (*To-Do List*) con Grafo de Dependencias y Persistencia JSON.  
**Diseño Experimental:** 3 réplicas independientes por condición (`A1–A3` sin arnés frente a `B1–B3` con arnés SDLC-AI) bajo el mismo prompt funcional (`sha256:8f94e2c1...`) más medición cronometrada de retrabajo sobre `A1`.  
**Última actualización:** 29 de noviembre de 2026

---

## 1. Resumen Estadístico Comparativo ($n = 3$ por Condición)

| Dimensión / Métrica | Línea Base Sin Arnés ($\bar{x} \pm s$) | Marco SDLC-AI ($\bar{x} \pm s$) | Rango A vs. Rango B |
| :--- | :---: | :---: | :--- |
| **Tiempo de Generación ($T_{gen}$)** | `279,3 ± 168,7 s` | `593,3 ± 266,6 s` | `175,0–474,0 s` vs. `430,0–901,0 s` |
| **Pasos de Planificación** | `17,3 ± 3,1` | `28,7 ± 1,5` | `14–20` vs. `27–30` |
| **Llamadas a Herramientas** | `16,3 ± 3,1` | `51,0 ± 3,6` | `13–19` vs. `47–54` |
| **Calificación Estática (`pylint`)** | `9,26 ± 0,30` | **`10,00 ± 0,00`** | `8,92–9,50` vs. **`10,00–10,00`** |
| **Advertencias Estáticas (`pylint`)** | `45,0 ± 21,2` | **`0,0 ± 0,0`** | `29–69` vs. **`0–0`** |
| **Cobertura de Pruebas (`pytest-cov`)** | `81,7 ± 5,8 %` | **`96,7 ± 1,5 %`** | `75,0–85,0 %` vs. **`95,0–98,0 %`** |
| **Batería Ciega de Caos (10 casos)** | `73,3 ± 5,8 %` (`7–8/10`) | **`93,3 ± 5,8 %` (`9–10/10`)** | Fallo recurrente en `TC-09` (3/3 en A vs. 0/3 en B) |
| **Tokens Totales Estimados** | `22.827 ± 11.166` | `59.177 ± 25.093` | Mayor costo por fases EARS y bucle QA (`2 retries`) |
| **Costo API Referencial (Flash / Pro)** | `$0,019 / $0,079 USD` | `$0,050 / $0,203 USD` | `~2,6×` mayor costo en tokens, `0` defectos estáticos |

---

## 2. Desglose Individual de las 6 Réplicas (`A1–A3` y `B1–B3`)

| Sesión | Tiempo (s) | Pasos / Tools | Retries QA | Pylint (Alertas) | Cobertura | Batería Ciega | Fallos en Frontera |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **A1 (Original)** | `474,0` | `14 / 13` | `0` | `8,92 (69)` | `75,0 %` (`6` tests) | `7/10 (70 %)` | `TC-08`, `TC-09`, `TC-10` |
| **A2 (Réplica 2)** | `175,0` | `18 / 17` | `0` | `9,35 (37)` | `85,0 %` (`8` tests) | `8/10 (80 %)` | `TC-08`, `TC-09` |
| **A3 (Réplica 3)** | `189,0` | `20 / 19` | `0` | `9,50 (29)` | `85,0 %` (`7` tests) | `7/10 (70 %)` | `TC-08`, `TC-09`, `TC-10` |
| **B1 (Original)** | `901,0` | `27 / 47` | `2` | **`10,00 (0)`** | **`97,0 %`** (`11` tests) | **`10/10 (100 %)`** | Ninguno |
| **B2 (Réplica 2)** | `449,0` | `30 / 52` | `2` | **`10,00 (0)`** | **`98,0 %`** (`31` tests) | **`9/10 (90 %)`** | `TC-08` (lanzó `StorageError` controlado) |
| **B3 (Réplica 3)** | `430,0` | `29 / 54` | `2` | **`10,00 (0)`** | **`95,0 %`** (`20` tests) | **`9/10 (90 %)`** | `TC-08` (lanzó `StorageError` controlado) |

---

## 3. Hallazgos Clave y Retrabajo Cronometrado

1. **Recurrencia del defecto `TC-09` (3/3 en A vs. 0/3 en B):** El 100 % de las sesiones sin arnés (`A1`, `A2`, `A3`) permitió reabrir una tarea prerrequisito a `pendiente` cuando su tarea dependiente ya estaba `completada`. El 100 % de las sesiones con SDLC-AI (`B1`, `B2`, `B3`) bloqueó esa transición inválida mediante auditoría EARS previa.
2. **Comportamiento frente a JSON corrupto (`TC-08`):** Mientras `A1` y `A3` fallaron con excepciones no controladas (`RuntimeError` / `JSONDecodeError`), `B1` recuperó el archivo creando respaldo `.corrupt` (`10/10`) y `B2`/`B3` capturaron explícitamente el fallo mediante `StorageError` tipado (`9/10` bajo la regla estricta de recuperación silenciosa).
3. **Remediación Cronometrada sobre `A1` (`sesion_a_remediated/`, `remediation_log.json`):**
   - Tiempo inicial de `A1`: `474,0 s` (`7,90 min`).
   - Tiempo cronometrado de corrección asistida (`TC-08`, `TC-09`, `TC-10`, ampliación de tests a `90 %` y refactorización de 69 alertas a `Pylint 10,00/10`): **`155,69 s` (`2,60 min`)**, elevando el total efectivo de `A1` a **`629,69 s` (`10,50 min`)** sin contabilizar el diagnóstico manual externo necesario para descubrir los defectos ocultos.
