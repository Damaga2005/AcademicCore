# Gate: olas 47–49 — más «opcionales» del spec de circuits

Tras las olas 44–46 quedaban «opcionales» del spec sin inventariar. Un grep por palabras clave en `src` y `tests`
(2026-11-14) dio esto:

- **Ya tenían código**, aunque nadie ha comprobado aquí que cumplan el spec al detalle:
  - la correlación `LOT`/`DEV` (`sim_mc.py`, ley `lotdev`);
  - el optimizador y la búsqueda de objetivo (`sim_parametrico.py`);
  - Varshni (`sim_parametrico.eg_varshni` y la calculadora de CI-9) y Caughey-Thomas (`dispositivos_ext.py`);
  - los fantasmas del transformado (`grafo_transformado.py`, `ui/schematic.py`).
- **Tres sin código**:
  - el acoplo térmico `Tj = Ta + Rθ·P` (§7.5), hecho en la ola 47;
  - importar LTspice `.asc` (§18.2, D12), hecho en parte en la ola 48;
  - importar Falstad/CircuitJS (§18.2, D12), ola 49, **pendiente** cuando se escribió esta parte.

| Ola | Spec | Qué |
|---|---|---|
| 47 | §7.5 «`Tj = Ta + Rθ·P` (acoplo térmico opcional)» | OP con `acoplo_termico` |
| 48 | §18.2 «LTspice `.asc` — importar (opcional, después)» | Importación con alcance reducido a lo comprobable |

Todo es local; la CI de GitHub no se ha ejecutado.

## 1. Ola 47: acoplo térmico

### Qué hace

- El OP acepta `acoplo_termico = {"rtheta": {ref: K/W}, "ta": °C, "modelo_t": …, "t_max": °C, "tol": K}`. Lo
  implementa `circuits/acoplo_termico.py` y se llama desde `simulacion._op`.
- Cada pieza con `Rθ` (R, D, Q, M, J) va a su `Tj`; el resto se queda a `Ta`.
- La pieza a su temperatura usa el modelo térmico que ya existía (`sim_parametrico.aplica` con `TEMP` y `modelo_t`).
- **Método**: punto fijo `T ← T + ω·(Ta + Rθ·P(T) − T)` con `ω = 1, 1/2, 1/4, 1/8`. Converge cuando ningún `Tj`
  cambia más de `tol`; después se comprueba el residuo con un OP más.
- **Ganancia de lazo**: `G_ij = Rθ_i·∂P_i/∂T_j`, por diferencias centrales (1 mK). Con una pieza se dice si
  `G < 1` (equilibrio estable). Con varias, la estabilidad depende de las `Cθ`, que no se modelan, y no se afirma
  nada (`estable = None`).
- **Sin la clave, el OP no cambia.** Con la clave, otros parámetros del OP (`nodeset`…) se rehúsan en vez de
  ignorarse.

### Falla cerrado (`FugaTermica`, `AC-SIM-007`, nuevo en `ERROR-CODES.md`)

- **Con todos los ω, `Tj` pasa de `t_max`**: el mensaje dice «posible fuga térmica **o** un punto de trabajo por
  encima del tope». No afirma cuál de las dos ni que no exista punto.
- **Ningún ω converge**, porque el modelo deja de valer, el OP no converge o se agotan las iteraciones: el mensaje
  dice «no se afirma que haya fuga».
- **Defecto cazado por la prueba.** La primera versión decía «fuga térmica (G ≥ 1)» siempre que pasaba del tope. Con
  Rθ = 200 el punto existe a 1017 °C con G = 0,8, así que era falso. Ahora el mensaje dice las dos posibilidades.

### Evidencia

`tests/test_circuits_ci7_ola47_acoplo_termico.py`, 37 pruebas. Oráculos:

- R con TC1 en corriente: forma cerrada `x = (a + c)/(1 − α·c)` y `G = α·c`; fuga para `α·c ≥ 1`.
- R con TC1 en tensión: la raíz de la cuadrática y `G` analítica (negativa).
- R con TC2 en tensión: `G < −1`, solo converge relajando. Contrastado con la raíz de la cúbica en `mpmath`.
- Diodo en corriente: `Is(T)` de SPICE reescrito en `mpmath` y `findroot` (1e-6 K); `G` con `mp.diff`.
- BJT, metamórfica: la solución cumple `Tj − Ta = Rθ·P` con un OP isotérmico aparte a `Tj`. Con Rθ = 5000 K/W, fuga.
- `Rθ = 0`: es el OP a `Ta`.
- Dos piezas sin acoplo mutuo: cada una con su forma cerrada y `G` fuera de la diagonal nula.
- Entradas inválidas (13 casos) y la traza.

**Mutaciones**: 21 errores metidos a mano, 21 detectados. En la primera pasada se escapó uno (la distinción entre
«fuga» y «no converge»); se añadió la prueba que faltaba.

### Lo que no hace

- Sin acoplo mutuo (disipador común), sin `Cθ` ni redes de Foster/Cauer, y sin transitorio térmico.
- `Rθ` no depende de la temperatura.
- No hay interfaz: solo el dominio y `corre`.

## 2. Ola 48: importar LTspice `.asc`

### Qué hace

- `circuits/importa_ltspice.py`, más `CircuitsService.importar_ltspice` y el botón «Importar LTspice…»
  (`ui/circuits.py`).
- **Alcance, lo comprobable**:
  - los símbolos `res`, `cap`, `ind`, `voltage` y `diode`, con los pines de sus `.asy` de LTspice (copias en el
    repositorio de `spicelib`);
  - las orientaciones R0, R90, R180, R270, M0 y M180;
  - las conexiones por puntos que coinciden y las banderas (`0` y `GND` son tierra);
  - valores SPICE (`m` = mili, `meg`), con la unidad como mucho;
  - UTF-16LE (con o sin BOM), UTF-8 y Latin-1.
- **Se rehúsa** (falla cerrado; con `parcial=True` se dejan fuera las piezas y se dice):
  - transistores, fuente de corriente y otros símbolos: no se encontró una copia fiable de su `.asy`;
  - M90 y M270: dependen del orden entre giro y espejo y no hay netlist de LTspice que lo fije;
  - un punto en mitad de un cable: LTspice lo une, pero no se ha contrastado. Se rehúsa siempre;
  - `{parámetros}`, `PULSE(…)` y otras ondas, `4k7`, buses (`BUSTAP`), líneas que no se conocen y versiones
    distintas de la 4.
- **Con aviso**:
  - `Value2` (`AC 1 0`), `SpiceLine` y las directivas se ignoran;
  - una fuente sin valor se toma como 0 V;
  - el diodo lleva los parámetros por defecto del editor;
  - «Vin» pasa a V1, porque el motor pide la letra y un número.

### Evidencia

`tests/test_circuits_ci7_ola48_ltspice.py`, 81 pruebas; 11 de ellas son `external`.

- **Oráculo LTspice (indirecto)**: 9 pares `.asc`/`.net` en los que la netlist la escribió LTspice (su cabecera nombra
  el `.asc`):
  - 8 de `spicelib` (commit `d8f8ecc…`) y 1 de `PyLTSpice` (`d187f88…`);
  - se compara la partición de los pines en redes (biyección; las redes con bandera, con el mismo nombre);
  - cubren R0, R90, R270 y M0, con R, C, V y D; la L no aparece en ningún par.
- **Corpus GPL-3.0**: no se copia al repositorio. La prueba lee `ACORE_LTSPICE_CORPUS` (con `spicelib/` y
  `PyLTSpice/`), comprueba el commit y se salta sin él.
- **Pares descartados**: un `.net` de `spicelib` salió de un `.qsch` de QSPICE, no del `.asc` (otras referencias), y
  no se usa. Los `.net` de `unittests/golden` son variantes editadas del mismo `DC sweep` y no añaden geometría.
- **Metamórficas**:
  - girar el esquema entero 90°, 180° o 270° no cambia la partición en redes;
  - reflejarlo (R0↔M0, R180↔M180) tampoco;
  - las orientaciones forman un grupo coherente: R180 = R90², M180 = M0·R180.
- **OP**: el divisor importado da 2,5 V exactos; el diodo, en directa.
- Valores (22 aceptados y 10 rehusados), formato, codificaciones, banderas, renombres y la interfaz.

**Mutaciones**: 31 errores metidos a mano, 31 detectados. En la primera pasada se escapó uno (qué nombre gana cuando
dos banderas caen en la misma red); se añadió la prueba.

### Lo que no se ha demostrado

- Que R180, M180 y la bobina coincidan con LTspice: no hay par en el corpus. R180 y M180 salen por composición, y la
  bobina comparte los pines de `res`, según su `.asy`.
- El nombre de una red con dos banderas sigue una regla propia: `0` y, si no, la menor. No se sabe cuál elige LTspice.
- No hay LTspice en el contenedor. Los `.asy` son copias de terceros, no del instalador de LTspice.

## 3. Comandos (local, no CI)

```
PYTHONPATH=src timeout 600 python -m pytest tests/test_circuits_ci7_ola47_acoplo_termico.py -q -o addopts="" -p no:cacheprovider
ACORE_LTSPICE_CORPUS=<dir con spicelib/ y PyLTSpice/> PYTHONPATH=src QT_QPA_PLATFORM=offscreen python -m pytest tests/test_circuits_ci7_ola48_ltspice.py -q -o addopts="" -p no:cacheprovider
```

Resultados observados:

- **Ola 47:** 37 pasan. Su batería local (los `test_circuits_ci6_*.py`, la ola 47, la matriz trazable,
  `test_f4_security.py` y `test_f15_app.py`, con `-m "not slow and not perf and not external"`) dio
  1132 pasan y 1 falla. El fallo era la propia prueba nueva: esperaba 1119 °C, sacado de un ensayo a mano con
  Ta = 27 °C, y la prueba usa 25 °C (1108,26 °C, recalculado a mano). Corregida, el fichero pasa entero.
- **Ola 48:** 81 pasan con el corpus.

Copia local del corpus:

```
git clone https://github.com/nunobrum/spicelib.git spicelib   && git -C spicelib checkout d8f8ecceeb361741f1f660f03b03ac49697f8700
git clone https://github.com/nunobrum/PyLTSpice.git PyLTSpice && git -C PyLTSpice checkout d187f88a4890028e2863429c0c7ca49174f1624a
```
