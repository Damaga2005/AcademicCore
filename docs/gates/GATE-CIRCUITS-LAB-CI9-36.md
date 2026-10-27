# Gate: CI-9.11 (ola 36) — catálogo CI-AN, rangos del generador y flujo en la UI

Fecha: 2026-10-26 · Spec: `docs/labs/CIRCUITS_LAB.md` §10.17, §10.23, §21.3 (c) ·
Rama: `claude/ci9-cierre-subolas`.

**Estado: hecha en su alcance.** El generador de ejercicios es de CI-13; esta
ola fija los rangos y restricciones que el spec pide al bloque y deja un
muestreo reproducible que los cumple.

## 1. Catálogo CI-AN (§10.17)

- **Completitud**: los 57 ítems CI-AN del spec están en la matriz trazable y
  todos sus símbolos se importan (`test_los_57_items_ci_an_estan_enlazados_y_se_importan`).
- **Ejemplos del spec**: las 23 fichas con ejemplo numérico se reproducen con
  el solver que la matriz enlaza (CI-AN-01, 04, 12, 16, 17, 18, 21, 22, 25, 29,
  33, 36, 37, 39, 41, 42, 43, 46, 48, 50, 51, 52, 53); CI-AN-02, que no trae
  ejemplo, se prueba con un caso propio calculado a mano. El oráculo es el
  número del temario con sus cifras.
- **Fichas nuevas**: CI-AN-01 y 02 no tenían solver propio (la matriz las
  enlazaba a un divisor y a ABCD de RF): `amplificacion.efecto_carga` y
  `amplificacion.cascada`, con el MNA de producción y el balance de potencias.

### Defectos encontrados al pasar los ejemplos por el solver

| Ficha | Defecto | Arreglo |
|---|---|---|
| CI-AN-42 | `calc_orden_filtro` evaluaba la atenuación con ε = 1 (corte a −3 dB) en vez de ε² = 10^(Ap/10) − 1: con Ap = 1 dB salía «DIFIERE» siempre y «As con N−1» era 42,1 dB en vez de 36,3 dB | la atenuación con ε del diseño |
| CI-AN-43 | `analisis_filtros.calc_sallen_key` admite R4 = 0 (ganancia 1) pero su segundo camino estampaba 0 Ω y salía «DIFIERE» para un resultado correcto | con R4 = 0, seguidor |
| CI-AN-33 | `calc_schmitt` se llamaba «no inversor» con la fórmula del inversor, y su segundo camino (recomponer Vsat desde H) era tautológico | nombre correcto, opción `no_inversor` y la KCL del nudo V+ en los umbrales con cambio de signo |

## 2. Rangos del generador (§10.23)

`rangos_generador.FAMILIAS` y `muestrea(familia, semilla, serie, **opciones)`:
nueve familias, muestreo log-uniforme/uniforme con `random.Random` sembrado,
redondeo a la serie E, **rechazo y nuevo muestreo** con la restricción
evaluada por el solver del dominio (Newton de producción con Ebers-Moll para
el BJT y nivel 1 para el MOS, Shockley para el diodo, `calc_union_perfil`,
`disena_wien`). Cada instancia guarda semilla, versión e intentos.

Prueba: 200 semillas por familia y variante (12 variantes): rangos, serie E,
la restricción **recalculada en la prueba** con fórmulas propias (Shockley
con `brentq`, ecuaciones del MOS en saturación y en tríodo, excursión,
`GBW ≥ 20·f0·Q`, margen del 5 % del Wien), reproducibilidad y variedad
(> 150 instancias distintas).

## 3. Flujo en la UI (§21.3 c)

- `application/ci9_lab.py`: 17 cálculos de CI-9.1, 9.6, 9.10 y 9.11 con un
  único servicio (`EngineeringService.calculo_ci9`) que devuelve texto; y
  `ruido_de_circuito` para el circuito guardado.
- `ui/ci9_lab.py` (`CalculoPanel`: magnitudes, comprobaciones sí/no, pasos,
  convención, avisos y el **SVG de bandas**) y dos botones en la página de
  circuitos: «Dispositivos y analógico…» y «Ruido del circuito…».
- Prueba: cada cálculo con sus valores por defecto sale `SOLVED` con todas
  sus comprobaciones verdaderas; entradas malas vuelven con motivo; los dos
  botones de punta a punta con los diálogos sustituidos.
- Los osciladores de RF y cristal (ola 32) se ven en el diálogo de
  osciladores y el op-amp real de los filtros (ola 31) en el de filtros.

## 4. Comandos

| Comando | Resultado |
|---|---|
| `python -m pytest -o addopts="" tests/test_circuits_ci9_11_catalogo.py -q -n 4` | **50 passed** |
| `python -m pytest -o addopts="" tests/test_circuits_ci9_lab_ui.py -q` | **22 passed** |
| `PYTHONPATH=src python tests/circuits_matriz_logica.py --write` y `tests/test_circuits_matriz_trazable.py` | matriz regenerada (260/260 ENLAZADO, 123 con límite); **10 passed** |

## 5. Lo que no está probado

Las plantillas de enunciado, la corrección y el banco del generador (CI-13);
las fichas CI-AN sin ejemplo numérico en el spec solo tienen sus pruebas
propias; los ejercicios **reales** de examen de CA (no hay material en el
repositorio); la UI se prueba sin pantalla (offscreen) y sin interacción
humana.

## 6. Suite completa (local, olas 31–36 juntas)

`QT_QPA_PLATFORM=offscreen python -m pytest -o addopts="" tests -q -n 4 -p no:cacheprovider`
(local, ngspice 42 instalado): **15081 passed, 3 failed, 37 skipped, 1 xfailed**
en 26 min 57 s. Los 3 fallos (`test_f7a_runtime.py::test_real_ngspice_version_and_detection`,
`::test_real_ngspice_health_check`, `test_f7b1_simulation.py::test_real_ngspice_dc_operating_point_voltage_divider`)
exigen literalmente la versión `47` de ngspice y el contenedor tiene la 42; esos
ficheros no los toca esta rama. **No es CI**: la rama no tiene PR ni ejecución de CI.

## 7. Cierre (ola 41, 2026-10-27)

Las 33 fichas CI-AN sin ejemplo en el spec tienen un oráculo independiente
(`test_circuits_ci9_ola41_catalogo_oraculos.py`, 36 pruebas): ngspice,
sympy/mpmath o numpy/scipy. Las plantillas del generador siguen siendo de
CI-13 (fase no empezada).
