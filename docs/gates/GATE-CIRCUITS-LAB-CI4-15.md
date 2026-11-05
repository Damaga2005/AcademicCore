# GATE-CIRCUITS-LAB-CI4-15 — lo que quedaba de CI-4 (§7.2, §7.3, §7.9) y contraste con programas reales

Fecha: 2026-11-03. Sigue a `GATE-CIRCUITS-LAB-CI4-14.md` §5. **CI-4 no queda cerrada**: falta
§21.3 (b) (ejercicios reales de examen; no hay en el repositorio) y CI de GitHub (no consultada).

## 1. Matriz: ítem → implementación → pruebas → evidencia independiente → resultado → hueco

| Ítem (§) | Implementación | Pruebas | Evidencia independiente | Resultado | Hueco |
|---|---|---|---|---|---|
| `.param` en parámetros de modelo D/Q/M/J (§7.2) | `parametros.py` (`EXPR_MODELO`, `valor_modelo`, `fija/quita_expresion_modelo`, `reevalua_componentes`, `usos`); `application/schematic.set_model_parameters`; UI doble clic (`{expr}` en cada parámetro); `circuits/1` `expr_params` (solo si hay) | `test_circuits_ci4_param_modelo.py` | Shockley por bisección en float; `spice_modelos.aplica` con el entorno nuevo; ngspice 42 (`…_param_modelo_ngspice.py`); LTspice 26.1.1 (`…_ltspice.py`) | pasan | `Vt` por expresión no tiene equivalente SPICE (se avisa); una pieza de `.MODEL` importado no se edita por expresión (se rechaza con motivo: la tarjeta es la que se reexporta) |
| `{expr}` en `.MODEL` y en la instancia al **importar** | `spice._lee_model` (llaves con espacios, comas, sin paréntesis, continuación tras el paréntesis), `_expresiones_de_modelo` (AREA, W/L, \|VTO\|, BETA·VTO²; comprobación cerrada contra `aplica`), `_semi` guarda la instancia cruda | ídem | ngspice y LTspice simulan el netlist reexportado tras cambiar un `.param` | pasan | RS/RB… por expresión quedan con su valor al importar (aviso) |
| `params:` al importar SPICE (§7.2/CI-5) | `spice._separa_params`, `_pares_params`, `_entorno_sub`; `.param` locales de un `.subckt`; anidados | ídem; `test_circuits_ci5_cierre.py::test_params_de_subckt_se_importan` (sustituye a la prueba que fijaba «ignorados») | aritmética de la prueba; ngspice 42 y LTspice 26.1.1 con el mismo netlist | pasan | — |
| Importar `.lib` de fabricante (§7.3) | `circuits/importa_lib.py` (procedencia nueva «modelo de fabricante» con origen + SHA-256; UTF-16/Latin-1; cifrados, `.include`/`.lib` anidados y sin origen se rechazan; `.SUBCKT` y tipos fuera del motor, con motivo; límites de catálogo `Vpk/Iave/Vceo/Icrating`); servicio `importar_lib`; botón «Importar .lib…» | `test_circuits_ci4_lib_asistente.py` | `aplica`; `hashlib`; **bibliotecas reales de LTspice 26** (`…_lib_ltspice.py`, externo): inventario completo y honestidad de la marca «aproximado» contra LTspice | pasan | modelos VDMOS y diodos por tramos de LTspice no entran (otro modelo); la parte dinámica no se importa |
| Piezas comerciales de serie | **no hechas** | `test_circuits_ci4_biblioteca_componentes.py` (la serie no trae ninguna) | — | — | Ver §4 |
| Asistente de nuevo componente + banco de caracterización (§7.3) | `circuits/asistente_componente.py` (plantilla por tipo, `crea_item` falla cerrado), `circuits/banco_caracterizacion.py` (R, D, Q, M, J; continuación en Ib para el BJT; punto sin convergencia = `None`, estado PARCIAL; aviso de Pmax); servicio `banco_componente`/`guardar_componente`; botón «Nuevo componente…» (3 pasos) | `test_circuits_ci4_lib_asistente.py` | Shockley, Ebers-Moll por bisección, leyes cuadráticas del MOS y del JFET en float; `.dc` de ngspice (D, Q, M); `.dc` de LTspice (D) | pasan | C/L/fuentes/op-amp/T sin banco (lo dice) |
| Word / LibreOffice | `documents/render_docx.py` sin cambios | `test_circuits_ci4_informe_libreoffice.py` (externo) | **LibreOffice 24.2.7.2** lo abre y lo convierte a texto y PDF A4 | pasan | **Word no** (no hay en el entorno) |
| LTspice | lanzador `tests/circuits_ltspice_wine.sh`, ayudante `tests/circuits_ltspice.py` | `test_circuits_ci4_ltspice.py`, `test_circuits_ci4_lib_ltspice.py` (externos) | **LTspice 26.1.1 para Windows bajo wine 9.0** (descargado de analog.com; no se distribuye) | pasan | solo los casos de esas pruebas; **PSpice no** (sin licencia de Cadence) |

## 2. Defectos hallados (todos con prueba de regresión)

1. **AREA por expresión perdida al importar**: `Q1 c b 0 QX {ar}` se sustituía por su número antes de llegar al dispositivo; el `.param` dejaba de seguirse y el netlist reexportado llevaba el número viejo. Ahora se guarda la instancia cruda.
2. **ngspice 42 no lee un AREA posicional con llaves** (`QX {ar}` → «could not find a valid modelname»; `area={ar}` sí). El exportador escribe `area={…}`.
3. **`params:` de una `X` anidada** se tomaba como nudos (`params:` acababa de nombre de subcircuito).
4. **Diodo por tramos de LTspice** (`Ron/Roff/Vfwd/Vrev`, sin `IS`; p. ej. SMBJ24CA): entraba como Shockley con el `IS` por defecto y **sin** marca de aproximado, tanto en la importación de `.lib` como en la de netlists. Lo encontró la prueba contra LTspice. Ahora se rechaza el modelo (`spice_modelos.SOLO_LTSPICE`).
5. **Parámetros desconocidos tratados como «dinámica»**: cualquier clave que no estaba en las listas se daba por inocua para la continua. Ahora hay una lista cerrada de los que no la cambian (`SIN_EFECTO_DC`); el resto se avisa como «desconocido» y la pieza importada se marca aproximada.
6. **`LibItem.valida` no comprobaba el signo** de los parámetros (`Bf = -3` pasaba); ahora aplica la regla `pos`/`nonneg` del registro del motor.
7. **Bibliotecas en UTF-16** (`standard.bjt` de LTspice) se leían como basura: `importa_lib.decodifica`.
8. **Banco del BJT**: una fuente de corriente sola en la base no converge desde cero (Newton sin limitar la unión diverge, comprobado en 63/63 puntos); se arranca por continuación en Ib. El diodo con 0,9 V directos en una fuente ideal (≈13 A) no converge en 50 iteraciones: el banco va de 0 a 0,8 V.

## 3. Pruebas de mutación (a mano: aplicar, ejecutar, restaurar)

26 mutaciones sobre el código nuevo, con `test_circuits_ci4_param_modelo.py`,
`test_circuits_ci4_lib_asistente.py`, `test_circuits_ci4_param_modelo_ngspice.py` y
`test_circuits_ci5_cierre.py`. En la primera pasada se detectaron **23**. Las 3 vivas
eran huecos de las pruebas, no mutantes equivalentes:

* `params:` evaluado sin el entorno del padre: solo había casos con llaves, y esas se
  sustituyen antes. Se añade `RV=g` sin llaves.
* el banco sin reintento en frío: ningún arranque en caliente fallaba. Se añade uno
  forzado.
* el esquema perdía `expr_params` al abrirse: solo se miraba el número. Ahora se
  comprueba que la expresión sigue viva.

Con esas pruebas: **26/26 detectadas**. Las mutaciones cubren el signo en `valor_modelo`,
la reevaluación de modelo, `usos`, el `.MODEL` importado editable, el signo de VTO del
PMOS, la BETA del JFET, AREA y W/L en la expresión, `area={…}`, la precedencia de
`params:` y el no declarado, los anidados, el diodo por tramos, `.lib` sin origen, la
marca aproximado, los cifrados, UTF-16, el fabricante sin referencia, el signo en
`LibItem`, la continuación en Ib, PARCIAL→COMPLETA, la base del PNP, los parámetros que
faltan en el asistente y el esquema.

## 4. Piezas comerciales: por qué no

El laboratorio sigue sin traer piezas con nombre comercial. Las únicas fuentes a mano son las bibliotecas de LTspice, y su licencia (Analog Devices, §1 y §4) prohíbe redistribuirlas. No hay en el repositorio hojas de datos verificadas, y §7.3 prohíbe inventar parámetros. Lo que sí hay ahora es el camino honesto: importar el `.lib` del fabricante con su origen y su huella. Contra las bibliotecas reales de LTspice ese camino convierte 924 diodos, 296 BJT y 138 JFET, y **todos** quedan **aproximados**, porque llevan RS, VAF, BV, IS de puerta y otros parámetros que el motor no modela. Se rechazan con su motivo 1 203 VDMOS, 1 MOS de nivel 3, 1 tarjeta AKO y 2 diodos por tramos.

## 5. Comandos y resultados (locales; CI no consultada)

* Pruebas nuevas no externas: `test_circuits_ci4_param_modelo.py` (27) y
  `test_circuits_ci4_lib_asistente.py` (42). Todas pasan.
* Externas, todas pasan:
  * ngspice 42: `…_param_modelo_ngspice.py` (6).
  * LTspice 26.1.1: `…_ltspice.py` (6) y `…_lib_ltspice.py` (9).
  * LibreOffice 24.2.7.2: `…_informe_libreoffice.py` (2).
  * Ejecución conjunta con `…_parametros_ngspice.py` y `test_circuits_matriz_trazable.py`:
    **35 pasan, 0 fallan, 0 omitidas.**
  * Entorno:
    `WINEPREFIX=… DISPLAY=:77 LTSPICE_EXE=…/LTspice.exe ACORE_LTSPICE=tests/circuits_ltspice_wine.sh ACORE_LTSPICE_LIB=…/lib/cmp python -m pytest -rA …`
* Batería de los **86 ficheros** `tests/test_*.py` que tocan SPICE, `.param`, esquema,
  biblioteca o el panel, con `-m 'not slow and not perf and not external and not integration'`:
  **2 741 pasan, 2 omitidas, 0 fallan** (salida 0).
  * Corrió **antes** de las tres pruebas que cerraron las mutaciones vivas. Esas tres solo
    añaden casos, y sus ficheros se volvieron a ejecutar enteros después: pasan.
* `CIRCUITS_MATRIX.md` regenerado con `tests/circuits_matriz_logica.py --write`; su gate
  (`test_circuits_matriz_trazable.py`) pasa.
* **No** hay suite completa ni CI de GitHub para este cambio: se fusionó a `main` sin CI a petición expresa del usuario (2026-11-03).

## 6. Lo que no se ha probado o no se ha hecho

> Seguimiento (2026-11-03): Word, PSpice, `TRADUCCION` fila a fila, la parte dinámica en el AC y la pantalla real se trabajan en `GATE-CIRCUITS-LAB-CI4-16.md`, con el alcance que dice allí (§7.12 sigue sin cumplirse). La lista de abajo es la de este gate, sin tocar.

* Microsoft Word y PSpice: no se han ejecutado.
* LTspice: solo los casos de las dos pruebas externas; la tabla `TRADUCCION` no está contrastada fila a fila.
* Piezas comerciales de serie (§4).
* Parte dinámica de las tarjetas importadas (CJO, TT, TF…): no se importa ni se simula.
* `.param` en parámetros de modelo dentro de hojas de la exportación jerárquica: no probado.
* Rendimiento con GPU real; §21.3 (b); CI de GitHub.
