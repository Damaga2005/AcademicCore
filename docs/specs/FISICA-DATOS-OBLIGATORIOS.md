# Física: datos obligatorios, sin valores por defecto

Fecha de creación: 2026-11-18 (tanda D1). Última actualización: 2026-11-18 (tanda D2, electromagnetismo).

## 1. Política

Desde la tanda D1, una operación de Física **no inventa datos**. Si a la entrada le falta un dato, el motor lanza `ValidationError` con el motivo `MISSING_INPUT` y el nombre del dato y sus alias. Por ejemplo: `MISSING_INPUT: falta el dato «g»`, o `falta el dato «theta0_rad» o «theta0_deg»`. Antes, `entrada.get("g", 9.81)` ponía en silencio un número que el usuario no había escrito, y nada lo avisaba.

La regla vale para:

- **los datos numéricos**, incluidas constantes que se pueden cambiar por la entrada, como `g` o `R_T`. Antes, distintas funciones usaban g = 9,8, 9,81 o 9,80665. En electromagnetismo (D2) esto incluye la carga `q` y la masa `m` de la partícula (antes se suponía un protón o un electrón según la función) y `Ke`;
- **los selectores** (`modo`, `tipo`, `tipo_gas`…). Un valor desconocido se rechaza con `BAD_INPUT … no soportado` y ya no cae en un modo «por defecto». Antes, por ejemplo, cualquier `tipo` desconocido calculaba un circuito RL, y cualquier modo distinto de `mcu` calculaba un MCUA;
- **las ramas `else` que fijaban un valor**, como «θ₀ = 90° si no se da» o «k = 5 N/m si no se da».

**Lo que no es un default**, y se mantiene:

- **datos opcionales que el motor deduce de la física** cuando faltan. Están declarados uno a uno en `OPCIONALES` de `tests/test_fisica_sin_defaults.py`. Hoy son dos: `phi_c_grados` y `vc` de `talud_cilindrico_despegue`, que salen de la condición de despegue;
- **resultados extra que solo se calculan si se da el dato**: por ejemplo la fuerza centrípeta si llega `masa_kg`, o el encuentro si llega `movil2`;
- **vectores de 2 componentes** en `leyes_newton` (z = 0): es la forma de escribir un vector plano, no un número inventado;
- **el sobre de la petición** (`convenciones`, `nivel_detalle` en `calcular`);
- **contenedores opcionales** que no aportan valores: `entrada.get("perfil") or {}` o `entrada.get("coeficientes") or {}` solo dicen dónde buscar; cada número que contienen sigue siendo obligatorio.

Herramientas (`physics/contrato.py`):

- `req(entrada, clave, *alias)` devuelve el valor de la primera clave presente. `None` cuenta como ausente.
- `num(...)` hace lo mismo y además exige un número finito.
- `angulo_rad(entrada, clave_rad, clave_grados)` acepta el ángulo en radianes o en grados.
- `falta(*opciones)` construye el error cuando el dato puede darse de varias formas.
- `num_en((d1, k1), (d2, k2), …)` (D2) busca un dato obligatorio en varios dicts (p. ej. `n` en la entrada o en `perfil`).

**Muestras canónicas** (`physics/muestras.py`): cada dato que antes ponía el motor se ha escrito explícitamente en la muestra, con **el mismo valor que tenía por defecto**. Las muestras siguen dando los mismos resultados. La UI del laboratorio carga la muestra en el editor JSON, así que el usuario ve todos los datos.

## 2. Matriz de avance

Conteo con AST de las llamadas `.get(clave, valor)` en cada fichero de `physics/`, fuera de `contrato.py`, `latex_fisica.py` y `muestras.py`. En D1 se hizo además un barrido de cadenas `if/elif` sobre `modo`/`tipo` que caen a un modo por defecto.

| Ámbito | Ficheros | Estado | Evidencia |
|:---|:---|:---|:---|
| Mecánica (31 operaciones de Física-A + 3 más de `clasica_motor.py`) | `cinematica`, `dinamica`, `momento_cinetico`, `energia`, `oscilaciones`, `cinematica_elemental`, `clasica_motor` | **Sin defaults** (D1): 0 `.get` con valor; 0 caídas a modo por defecto; ramas `else` con valor sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults.py`: puerta AST, ablación y modos desconocidos |
| Funciones sueltas tocadas por los defectos | `induccio_magnetica.generador_corrent_altern_i_bobina_giratoria`; `electromagnetisme_motor`: modos RL y bimetálico | **Sin defaults** (D1) | ídem (tests de regresión) |
| Electromagnetismo (72 operaciones: 64 propias + 8 de `examens_upc_electromagnetisme` que solo delegan) | `electrostatica`, `capacitat`, `corrent_continu`, `camp_magnetic`, `fonts_camp_magnetic`, `induccio_magnetica`, `electromagnetisme_canonico`, `electromagnetisme_motor`, `medis_dielectrics_magnetics`, `maxwell_ones` | **Sin defaults** (D2): 0 `.get` con valor; 11 selectores cerrados; 11 ramas `else` (y un `.get(k)` + `else`) que fijaban un valor, sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults_em.py`: puertas AST, ablación, modos desconocidos, ramas sin dato y regresiones |
| Resto de Física | 20 ficheros: ondas EM (CW, pulsadas, guías, medios con pérdidas, motor de ondas), ondas y óptica, termodinámica, sólido rígido, colisiones, gravitación, física moderna, errores | **Pendiente.** Quedan **814** `.get` con valor (conteo AST sin contar las anidadas; el conteo de D1, 1339 en 30 ficheros, sí contaba cada `.get` de una cadena de alias). El barrido de caídas encuentra **11** cadenas de selector que caen a un modo por defecto y **23** ramas `else` de selector por revisar (el barrido tiene falsos positivos) | — |

Pendiente por fichero (`.get` con valor, conteo de D2): `ones_electromagnetiques_motor` 115, `ones_electromagnetiques_pulsades` 81, `vibracions_ones_optica` 70, `ones_electromagnetiques_cw` 62, `guies_dones_i_incidencia` 52, `solido_rigido` 48, `medis_amb_perdues` 41, `relativitat_nuclear_particules` 38, `transferencia_calor` 35, `termodinamica` 32, `optica_ondulatoria` 32, `estadistica_termica` 32, `gravitacio_i_fluids` 28, `colisiones` 27, `sistema_particulas` 25, `acustica_ones` 24, `optica_geometrica_abcd` 21, `cuantica_estat_solid` 21, `camp_gravitatori` 21, `errores` 9.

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

## 3 bis. Tanda D2: electromagnetismo (local, 2026-11-18)

**Qué cambió en el motor**

- ≈ 440 `.get(clave, valor)` reescritos como `num`/`req`, más los que no eran literales: `q = E_CHARGE`, `m = M_PROTON`, `Ke = K_E`, `R3 = 1,2·R2`, `r_eval = (R1 + R2)/2`, `θ1 = −α/2`, `I2 = I1`, `x = L`, `t = d/2`, `v_partícula = v_selector`.
- Ramas que fijaban un valor: radio 0,815 mm y sección 2,08 mm² (corriente), radio 2 cm (dipolo), área 5 cm² (solenoide), E0 = 18 V/m y f = 100 MHz (onda plana), I = 100 W/m² (presión de radiación), α = 0 (espira en el solenoide), ρ0 = 1 µC/m³ (distribución radial), a = 1 µC/m (arco), ω = 2π·50 Hz (alternador PAU), **Q = 1 nC en el condensador multicapa** (lo encontró la ablación: era un `.get(k)` sin valor seguido de un `else` con número, patrón que los barridos no buscaban), conductividad del cobre si `sigma ≤ 0`, y electrón supuesto en la predicción de Thomson (ahora pide `q` y `m`).
- Selectores cerrados (antes caían en un modo): modo y submodo del canónico PAU, geometría de la distribución radial (cualquier texto era «plana»), acción de tierra de los conductores, tipo de magnetostática, modo de la distribución lineal (cualquier texto era «arco» y, dentro, «arco general»), RL (`tipus`), placa conductora (`mode`), conductor bimetálico (`mode`) y superficie de la presión de radiación.
- Arco: la amplitud `a` ya no se exige cuando la carga total `Q` la determina (antes se exigía y se descartaba). Se quita `angle_total_rad`, que solo servía para el default centrado: ahora `theta_1` y `theta_2` son obligatorios.
- Distribución radial: se quita `perfil.tipo`, que el motor nunca leía (la docstring anuncia un perfil lineal que no está implementado).
- `corrent_continu`: la reescritura dejó una variable local `req` que tapaba el ayudante y rompía la asociación de resistencias entera; renombrada a `r_eq` y con puerta AST nueva.

**Opcionales y alternativas declarados** (`OPCIONALES`/`ALTERNATIVAS` de `tests/test_fisica_sin_defaults_em.py`): `RL` del divisor (sin carga = en vacío), `delta_v_punts` (solo añade ΔV), `E0` de la onda plana del motor (sale de E0 = c·B0), `delta_y` de Thomson (sin él se predice Δy con la `q` y `m` dadas: es otro cálculo), `Q0` de la descarga RC (sale de Q0 = C·V0), y `Q`/`V` del condensador multicapa (dar uno de los dos).

**Herramienta de relleno: dos defectos hallados y corregidos.** Para escribir en muestras y tests el valor que ponía el motor se usó un script que lee los defaults de la versión anterior. (1) Si una clave tenía defaults distintos según la rama (p. ej. `theta_2` = π o 2π según el modo del arco, `radio`/`Q` según la geometría), tomaba el primero; un test lo detectó. Ahora marca esos casos como ambiguos y no rellena. (2) En dicts de varias líneas copiaba como sangría las claves anteriores de la línea, y repetía claves (con el mismo valor). Corregido, limpiado por AST y con puerta nueva (ningún literal de test ni de muestra repite claves).

**Comprobación diferencial** (la que garantiza que los tests siguen probando lo mismo): cada literal de test modificado se ejecuta con su versión original en el motor anterior y con su versión rellenada en el motor nuevo, y se comparan todos los valores (tolerancia relativa 10⁻¹²).

| Comprobación | Resultado |
|:---|:---|
| Diferencial D2: literales de test (13 ficheros) | **89 comparados, 0 diferentes** (tras corregir 5 que el primer pase sí detectó: arco uniforme centrado, arco sin(θ/2) hasta 2π, E0 = 18 de la onda plana) |
| Diferencial D2: entradas `EXTRA` de los oráculos B1/B2/B3 (listas por comprensión) | 33 cambiadas, **0 diferentes** (tras corregir 7 del primer pase: radio y carga por geometría) |
| Diferencial D1 repetido con la herramienta nueva (base `1f39378`) | literales 41 y `EXTRA` 44: solo difiere el pozo (cambio intencionado de D1) y la bobina en el último bit (redondeo) |
| Muestras: motor anterior vs actual | **72/72 iguales** |
| Batería física (69 ficheros de test + el nuevo) | línea base antes de D2: 1920 pasan, 31 omitidos, 14 xfail; después: **1954 pasan** (+34 nuevos), 31 omitidos, 14 xfail |
| `tests/test_fisica_sin_defaults_em.py` | 34 tests; ablación de 787 supresiones sobre 172 entradas: 0 supervivientes fuera de los declarados |
| Mutaciones (reintroducir 13 defaults/caídas: Q = 1 nC, E0 = 18, electrón supuesto, σ del cobre, `.get("radio", 0.04)`, caídas de magnetostática y bimetálico, ω = 2π·50, a = 1 µC/m, `req` local, α = 0, A = 5 cm², Q0 fijo) | **13/13 detectadas** |
| Ruff en los ficheros tocados | 33 → 31 avisos, ninguno nuevo |

**Defecto hallado, sin corregir**: en `calculadora_electrostatica_continua_simetries` con simetría **plana**, el potencial y la energía se calculan con las fórmulas del cilindro (rama `else` común) y exigen `longitud_L_m`. Antes lo tapaba el default L = 1 m. No es un default; es física equivocada en esa rama, y queda para una tanda de corrección.

## 4. Lo que no está probado

- **El resto de Física** (§2) sigue con valores por defecto.
- **Regla 11 en D2**: los valores rellenados en tests de exámenes UPC y problemas (`test_physics_examens_upc_emg.py`, `test_physics_problemes_electromagnetisme_net.py`, `test_physics_bloques_bachillerato_pau.py`…) son los que ponía el motor; el diferencial prueba que el motor da lo mismo que antes, **no** que esos valores sean los del enunciado.
- **La ablación** solo recorre las entradas del corpus. Una rama que ninguna entrada visita no está probada. La puerta estática (0 `.get` con valor) sí cubre todo el código de mecánica, pero no detecta otras formas de default: las ramas `else` y las caídas se buscaron con barridos AST que pueden no verlo todo.
- **CI no se ha ejecutado**; todo lo anterior es local. Tampoco se ha verificado el `.exe` en Windows.
