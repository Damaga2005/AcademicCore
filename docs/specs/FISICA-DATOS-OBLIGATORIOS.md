# Física: datos obligatorios, sin valores por defecto

Fecha de creación: 2026-11-18 (tanda D1). Última actualización: 2026-11-18 (tanda D1).

## 1. Política

Desde la tanda D1, una operación de Física **no inventa datos**. Si a la entrada le falta un dato, el motor lanza `ValidationError` con el motivo `MISSING_INPUT` y el nombre del dato y sus alias. Por ejemplo: `MISSING_INPUT: falta el dato «g»`, o `falta el dato «theta0_rad» o «theta0_deg»`. Antes, `entrada.get("g", 9.81)` ponía en silencio un número que el usuario no había escrito, y nada lo avisaba.

La regla vale para:

- **los datos numéricos**, incluidas constantes que se pueden cambiar por la entrada, como `g` o `R_T`. Antes, distintas funciones usaban g = 9,8, 9,81 o 9,80665;
- **los selectores** (`modo`, `tipo`, `tipo_gas`…). Un valor desconocido se rechaza con `BAD_INPUT … no soportado` y ya no cae en un modo «por defecto». Antes, por ejemplo, cualquier `tipo` desconocido calculaba un circuito RL, y cualquier modo distinto de `mcu` calculaba un MCUA;
- **las ramas `else` que fijaban un valor**, como «θ₀ = 90° si no se da» o «k = 5 N/m si no se da».

**Lo que no es un default**, y se mantiene:

- **datos opcionales que el motor deduce de la física** cuando faltan. Están declarados uno a uno en `OPCIONALES` de `tests/test_fisica_sin_defaults.py`. Hoy son dos: `phi_c_grados` y `vc` de `talud_cilindrico_despegue`, que salen de la condición de despegue;
- **resultados extra que solo se calculan si se da el dato**: por ejemplo la fuerza centrípeta si llega `masa_kg`, o el encuentro si llega `movil2`;
- **vectores de 2 componentes** en `leyes_newton` (z = 0): es la forma de escribir un vector plano, no un número inventado;
- **el sobre de la petición** (`convenciones`, `nivel_detalle` en `calcular`).

Herramientas (`physics/contrato.py`):

- `req(entrada, clave, *alias)` devuelve el valor de la primera clave presente. `None` cuenta como ausente.
- `num(...)` hace lo mismo y además exige un número finito.
- `angulo_rad(entrada, clave_rad, clave_grados)` acepta el ángulo en radianes o en grados.
- `falta(*opciones)` construye el error cuando el dato puede darse de varias formas.

**Muestras canónicas** (`physics/muestras.py`): cada dato que antes ponía el motor se ha escrito explícitamente en la muestra, con **el mismo valor que tenía por defecto**. Las muestras siguen dando los mismos resultados. La UI del laboratorio carga la muestra en el editor JSON, así que el usuario ve todos los datos.

## 2. Matriz de avance

Conteo con AST de las llamadas `.get(clave, valor)` en cada fichero de `physics/`, fuera de `contrato.py`, `latex_fisica.py` y `muestras.py`. En D1 se hizo además un barrido de cadenas `if/elif` sobre `modo`/`tipo` que caen a un modo por defecto.

| Ámbito | Ficheros | Estado | Evidencia |
|:---|:---|:---|:---|
| Mecánica (31 operaciones de Física-A + 3 más de `clasica_motor.py`) | `cinematica`, `dinamica`, `momento_cinetico`, `energia`, `oscilaciones`, `cinematica_elemental`, `clasica_motor` | **Sin defaults** (D1): 0 `.get` con valor; 0 caídas a modo por defecto; ramas `else` con valor sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults.py`: puerta AST, ablación y modos desconocidos |
| Funciones sueltas tocadas por los defectos | `induccio_magnetica.generador_corrent_altern_i_bobina_giratoria`; `electromagnetisme_motor`: modos RL y bimetálico | **Sin defaults** (D1) | ídem (tests de regresión) |
| Resto de Física | 30 ficheros: electromagnetismo, ondas, óptica, termodinámica, sólido rígido, colisiones, física moderna… | **Pendiente.** Quedan **1339** `.get` con valor sobre datos de entrada (más 8 de `calculadoras.py`, que son el sobre de la petición y el resultado, no datos) y **22** cadenas de selector que caen a un modo por defecto | — |

Pendiente por fichero (`.get` con valor): `electromagnetisme_motor` 144, `ones_electromagnetiques_motor` 115, `ones_electromagnetiques_pulsades` 81, `vibracions_ones_optica` 70, `ones_electromagnetiques_cw` 62, `fonts_camp_magnetic` 56, `corrent_continu` 54, `electromagnetisme_canonico` 52, `guies_dones_i_incidencia` 52, `solido_rigido` 48, `capacitat` 44, `camp_magnetic` 43, `medis_amb_perdues` 41, `medis_dielectrics_magnetics` 41, `electrostatica` 39, `relativitat_nuclear_particules` 38, `induccio_magnetica` 35, `transferencia_calor` 35, `estadistica_termica` 32, `optica_ondulatoria` 32, `termodinamica` 32, `gravitacio_i_fluids` 28, `colisiones` 27, `sistema_particulas` 25, `acustica_ones` 24, `camp_gravitatori` 21, `cuantica_estat_solid` 21, `optica_geometrica_abcd` 21, `maxwell_ones` 17, `errores` 9.

## 3. Evidencia de D1 (local, 2026-11-18)

| Comprobación | Cómo | Resultado |
|:---|:---|:---|
| `req`/`num`/`angulo_rad`: falta → `MISSING_INPUT`; no número o no finito → `BAD_INPUT`; alias; `None` = ausente | `tests/test_fisica_sin_defaults.py` | pasa |
| Ningún `return error(...)`/`return unsupported(...)` en `physics/` (AST); 5 caminos que antes los devolvían ahora lanzan su error | ídem | pasa |
| Mecánica sin `.get` con valor (AST) | ídem | 0 |
| Ablación: quitar **cada** clave de **cada** entrada del corpus de mecánica (34 muestras + `EXTRA` de Física-A) hace fallar el cálculo, salvo los 2 opcionales declarados | ídem | **0 supervivientes** en ≥ 300 supresiones |
| Modos/tipos desconocidos y ramas sin dato (ángulo del péndulo y del peralte, ω del MCU, k/A del oscilador) | ídem | rechazados con su mensaje |
| Las muestras dan lo mismo que antes | script local de comparación entre HEAD y el árbol de trabajo (no está en la suite): 48 muestras de los 9 ficheros tocados | 47 iguales (tolerancia relativa 10⁻¹²); la 48.ª es el pozo, que cambia a propósito (§11 de `PASOS-LATEX-COBERTURA.md`) |
| Datos exigidos y no usados | barrido AST: variables asignadas con `num`/`req` que la función no lee | 1 hallado (`A0` en `oscilador_amortiguado`), **retirado** |
| Mutaciones de los tests nuevos: volver a `return error`, reintroducir `get("g", 9.81)`, reintroducir A = 0,1, deshacer el arreglo del río y el del pozo | manual | 5/5 detectadas (A = 0,1 sobrevivía en el primer intento; ahora tiene su caso). Un sexto mutante era equivalente |

**Tests que dependían de defaults.** Se midió antes de empezar, instrumentando `calcular`: **265 tests** de Física llamaban al motor con algún dato que el motor ponía por defecto, en 436 pares operación/clave. En D1 solo se han tocado los que llaman a mecánica y a las funciones arregladas: 7 ficheros de test, a los que se añadió el dato con **el mismo valor** que ponía el motor. Entre ellos hay tests de problemas y exámenes (`test_physics_problemas_upc.py`, `test_physics_bloques_bachillerato_pau.py`, `test_physics_part1.py`). **No se ha auditado** que esos valores (p. ej. g = 9,81 o v0 = 0) coincidan con el enunciado de cada fuente (regla 11).

## 4. Lo que no está probado

- **El resto de Física** (§2) sigue con valores por defecto.
- **La ablación** solo recorre las entradas del corpus. Una rama que ninguna entrada visita no está probada. La puerta estática (0 `.get` con valor) sí cubre todo el código de mecánica, pero no detecta otras formas de default: las ramas `else` y las caídas se buscaron con barridos AST que pueden no verlo todo.
- **CI no se ha ejecutado**; todo lo anterior es local. Tampoco se ha verificado el `.exe` en Windows.
