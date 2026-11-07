# Gate: CI-R — cierre del renombrado del paquete de dominio `engineering` → `circuits` (§21.1)

Fecha: 2026-11-07 · Rama `claude/local-state-repository-1dca00` · Base `2355ff8` (main) ·
Spec `docs/labs/CIRCUITS_LAB.md` §21.1, §21.2.2 (fila CI-R) y D2.

## 1. Veredicto

**CI-R se cierra por decisión del usuario (2026-11-07), con salvedades.** El renombrado está
hecho y la parte rápida de la suite pasa salvo fallos ya clasificados y corregidos (§3). Las pruebas `slow`, `external` e `integration` se ejecutaron después
con LTspice, PSpice y ngspice reales (§3 bis): 7 fallos, **ninguno de CI-R**, sin corregir.
`perf` no se ha ejecutado y la CI de GitHub no ha corrido (merge sin CI por decisión del usuario).

## 2. Lo que quedaba abierto (fila CI-R, 2026-11-03) y qué se ha hecho

| Pendiente | Resultado |
|---|---|
| «Suite completa pendiente de clasificar (52 fallos al 95 %)» | Parte rápida medida y clasificada (§3). La suite completa con `slow` no terminó (§4) |
| Pruebas `slow`/`perf`/`external`/`integration` | `slow`/`external`/`integration` ejecutadas (§3 bis); `perf` no |
| `DESIGN.md` y `docs/testing/TEST-SUITE.md` revisados a mano | Revisados: sus «engineering» son el grupo de rutas `engineering` (`ui/routes.py`) y nombres de ficheros de prueba que existen (`test_ux_engineering.py`). Sin cambios |
| Alias `EngineeringService = CircuitsService` «durante una versión» (D2) | **Retirado**. Usos sustituidos en `src` (8 ficheros) y `tests` (11) |

## 3. Parte rápida de la suite y clasificación

Comando, en `2355ff8`:

```
QT_QPA_PLATFORM=offscreen python -m pytest -n auto -p no:cacheprovider -v -rfE \
  -m "not slow and not perf and not external and not integration"
```

Resultado: **7 fallan, 16 741 pasan, 24 omitidas, 2 errores** (1 h 41 min 45 s).

| Prueba | ¿De CI-R? | Causa | Corrección |
|---|---|---|---|
| `test_e01_explainable_expansion::test_e01_z05_f8q_package_untouched_and_hooks_are_optional` | **Sí** | `git diff 0cf3554 -- domain/circuits/digital` ve como nuevos todos los ficheros movidos por el `git mv`. Contenido: solo cambian las líneas de import (27 de 27) | Nuevo `tests/f8q_intacto.py`: compara fichero a fichero con el certificado admitiendo solo el cambio de prefijo del paquete; se **omite** (no pasa) si git o el commit no están |
| `test_e01r_limitations::test_r_l4_06_digital_package_still_untouched` | **Sí** | Igual | Igual |
| `test_e0_execution_trace::test_e0_q03_f8q_certified_modules_untouched` | **Sí** | Igual | Igual |
| `test_circuits_ci4_informe_docx_pdf::test_pdf_del_informe` | No (prueba del 2026-11-03, posterior a CI-R) | Con `offscreen` en Windows Qt arranca con **0 familias de fuentes** y `QTextDocument` pinta sin glifos: el PDF salía sin texto y sin aviso. Con `windows`, 288 familias y pasa | `ui/informe_pdf._asegura_fuentes`: registra fuentes de `%WINDIR%\Fonts` si no hay ninguna y lanza `RuntimeError` si sigue sin haber (antes, PDF vacío en silencio). Prueba nueva `test_pdf_sin_fuentes_falla_cerrado` |
| `test_circuits_ci4_rendimiento::test_atajos_con_escala_entera_dan_la_misma_imagen` y las 2 de escala fraccionaria (1.25, 1.5) | No (del 2026-11-05) | El subproceso no recibe `pythonpath = ["src"]` de pytest: `ModuleNotFoundError: academic_core` salvo con el paquete instalado | El guion del subproceso añade `src` a `sys.path` |
| `test_circuits_ci4_lib_asistente::test_lib_falla_cerrado[xxxx…]` (2 errores, setup y teardown) | No (del 2026-11-03) | El id del parámetro es el texto de 2 MB; pytest lo pone en `PYTEST_CURRENT_TEST` y Windows limita las variables de entorno a 32 767 caracteres | `ids=` explícitos |

### Evidencia tras las correcciones (commit de este gate)

| Comando | Resultado |
|---|---|
| Ficheros tocados por el alias y la guarda F8-Q (16 ficheros), `-o addopts="" -n auto -m "not slow and not perf"`, offscreen | **614 pasan** |
| Mutación de la guarda: una línea añadida a `digital/core.py` y un `digital/extra.py` nuevo | `['core.py']` y `['extra.py']`; limpio tras revertir: `[]` |
| `tests/test_circuits_ci4_lib_asistente.py` + `tests/test_circuits_ci4_rendimiento.py`, `-k "lib_falla_cerrado or atajos"`, `-m "not perf"`, offscreen | **40 pasan** |
| `tests/test_circuits_ci4_informe_docx_pdf.py` con `QT_QPA_PLATFORM=offscreen` y con `windows` | **10 pasan** en cada una |

La parte rápida completa **no** se ha vuelto a ejecutar después de las correcciones.

## 3 bis. Pruebas `slow`, `external` e `integration` (en `b1684d4`)

Con `ACORE_LTSPICE`, `ACORE_LTSPICE_LIB`, `ACORE_PSPICE`, ngspice 47 en el PATH y
`QT_QPA_PLATFORM=offscreen`:

| Tanda | Comando | Resultado |
|---|---|---|
| Paralela | `pytest -o addopts="" -n auto --dist worksteal -p no:faulthandler -m "(slow or external or integration) and not perf"`, sin los 3 ficheros de la serie | **7 fallan, 246 pasan, 2 omitidas** (2 h 27 min) |
| Serie | `test_circuits_ci4_dinamica_real.py`, `test_circuits_ci4_informe_word.py`, `test_circuits_ci5_traduccion_real.py` con `-n 0 -p no:faulthandler` | **424 pasan** (16 min) |

Omitidas: las 2 de `test_circuits_ci4_informe_libreoffice` (LibreOffice no instalado).

| Fallo | ¿De CI-R? | Causa |
|---|---|---|
| `test_circuits_ci4_lib_ltspice` (5) | No (prueba del 2026-11-03) | La prueba antepone `Z:` a la ruta (pensada para LTspice bajo Wine); en Windows nativo queda `Z:C:\…` y LTspice no encuentra el `.lib`. Sin corregir |
| `test_circuits_ci9_ola40_ngspice::test_ruido_mos_real_contra_ngspice` | No: falla igual (mismo número) en `012c999`, anterior al renombrado | Total 7,77·10⁻³ frente a 3,66·10⁻⁵ de ngspice; además el total no cuadra con las propias contribuciones (mayor: 6,03·10⁻⁵). Posible error real en el total del análisis de ruido. **Sin investigar** |
| `test_f7a_runtime::test_real_ngspice_no_orphan_processes` | No | Ve procesos `ngspice_con.exe` de otros workers en paralelo; sola en serie pasa |

## 4. Lo que no se ha verificado

* **Pruebas `perf`**: no ejecutadas. Las `slow`/`external`/`integration` sí (§3 bis), con 7
  fallos ajenos a CI-R sin corregir. Una ejecución de la suite completa en `2355ff8` (con `slow`) se cortó
  al 97 % al terminar la sesión, sin resumen; la barra de progreso contaba unos **39 fallos y
  2 errores**. Restando los 7 + 2 de la parte rápida, quedan **≈ 32 fallos sin identificar ni
  clasificar** en esas marcas (o por carga de la máquina). Pueden ser de CI-R o no: no se sabe.
* **CI de GitHub**: no ha corrido; el PR se fusiona sin CI por decisión del usuario.
* Las etiquetas de traza `engineering.*` siguen sin tocar a propósito (entran en los digests).

## 5. Fuera de CI-R

La salida de `mathlab`, `physics`, `signals`, `dsp`, `orbital`, `satcom` y `digital` de
`domain/circuits` es la fase aparte `docs/migration/PLAN-SEPARACION-PAQUETES.md` (S-0 a S-6,
ninguno ejecutado).
