# Física: datos obligatorios, sin valores por defecto

Fecha de creación: 2026-11-18 (tanda D1). Última actualización: 2026-12-15 (§9.407; la matriz de §2 cubre D1 a D7 y el §6 recoge las reverificaciones posteriores). Reverificado el 2026-12-15 (§6, §9.407): la puerta global anti-defaults cubre también los módulos posteriores a D7, incluido `huecos_fisica.py`, y el registro vigente es de 332 operaciones / 1332 tests en 76 ficheros (auditoría 332/332). El §5 conserva la fotografía del 2026-12-11.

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

Conteo con AST de las llamadas `.get(clave, valor)` en cada fichero de `physics/`, fuera de `contrato.py`, `latex_fisica.py`, `muestras.py` y `calculadoras.py` (sus 8 `.get` son el sobre de la petición y la lectura del resultado, §1). Se cuentan **todas** las llamadas, también las anidadas de una cadena de alias (`e.get("a", e.get("b", 1))` cuenta 2). En D1 se hizo además un barrido de cadenas `if/elif` sobre `modo`/`tipo` que caen a un modo por defecto.

| Ámbito | Ficheros | Estado | Evidencia |
|:---|:---|:---|:---|
| Mecánica (28 operaciones en los seis módulos base + 6 de `clasica_motor.py` = 34) | `cinematica`, `dinamica`, `momento_cinetico`, `energia`, `oscilaciones`, `cinematica_elemental`, `clasica_motor` | **Sin defaults** (D1): 0 `.get` con valor; 0 caídas a modo por defecto; ramas `else` con valor sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults.py`: puerta AST, ablación y modos desconocidos |
| Funciones sueltas tocadas por los defectos | `induccio_magnetica.generador_corrent_altern_i_bobina_giratoria`; `electromagnetisme_motor`: modos RL y bimetálico | **Sin defaults** (D1) | ídem (tests de regresión) |
| Electromagnetismo (72 operaciones: 64 propias + 8 de `examens_upc_electromagnetisme` que solo delegan) | `electrostatica`, `capacitat`, `corrent_continu`, `camp_magnetic`, `fonts_camp_magnetic`, `induccio_magnetica`, `electromagnetisme_canonico`, `electromagnetisme_motor`, `medis_dielectrics_magnetics`, `maxwell_ones` | **Sin defaults** (D2): 0 `.get` con valor; 11 selectores cerrados; 11 ramas `else` (y un `.get(k)` + `else`) que fijaban un valor, sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults_em.py`: puertas AST, ablación, modos desconocidos, ramas sin dato y regresiones |
| Ondas electromagnéticas (31 operaciones) | `ones_electromagnetiques_motor`, `ones_electromagnetiques_pulsades`, `ones_electromagnetiques_cw`, `guies_dones_i_incidencia`, `medis_amb_perdues` | **Sin defaults** (D3): 0 `.get` con valor (eran 351); 16 selectores cerrados; ramas que fijaban un valor sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults_ondas.py`: puerta AST, ablación (también de las claves de los sub-dicts), modos desconocidos, ramas sin dato y regresiones |
| Ondas mecánicas, acústica y óptica (11 operaciones) | `vibracions_ones_optica`, `optica_ondulatoria`, `acustica_ones`, `optica_geometrica_abcd` | **Sin defaults** (D4): 0 `.get` con valor (eran 147); 9 selectores cerrados (incluido el tipo de elemento ABCD); ramas que fijaban un valor sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults_ondas_optica.py`: puerta AST, ablación de la muestra y de una variante por rama (también de las claves de los elementos de lista), modos desconocidos, ramas sin dato y regresiones |
| Termodinámica, calor y física estadística (18 operaciones) | `termodinamica`, `transferencia_calor`, `estadistica_termica` | **Sin defaults** (D5): 0 `.get` con valor (eran 99); 4 selectores cerrados; 7 booleanos obligatorios y validados; ramas que fijaban un valor sustituidas por `MISSING_INPUT` | `tests/test_fisica_sin_defaults_termo.py`: puerta AST, ablación (muestras, 18 variantes y elementos de lista), modos desconocidos, booleanos, ramas sin dato y regresiones |
| Sólido rígido, sistemas de partículas, colisiones, gravitación y fluidos (24 operaciones) | `solido_rigido`, `colisiones`, `sistema_particulas`, `gravitacio_i_fluids`, `camp_gravitatori` | **Sin defaults** (D6): 0 `.get` con valor (eran 149); 6 selectores cerrados; ramas que fijaban un valor sustituidas por `MISSING_INPUT`; nuevo `vector` en `contrato.py` | `tests/test_fisica_sin_defaults_mecanica2.py`: puerta AST, ablación (muestras, 16 variantes y elementos de lista), modos desconocidos, ramas sin dato y regresiones |
| Física moderna y errores (8 operaciones) | `relativitat_nuclear_particules`, `cuantica_estat_solid`, `errores` | **Sin defaults** (D7): 0 `.get` con valor (eran 68); 2 selectores cerrados (modo nuclear, proceso de partículas); el modo de partículas, que no comprobaba nada, ahora comprueba la conservación | `tests/test_fisica_sin_defaults_moderna.py`: puerta AST por fichero y **puerta global de todo `physics/`**, ablación, modos desconocidos, ramas sin dato y regresiones |

**Estado global tras D7**: 0 `.get(clave, valor)` en `physics/` salvo las 8 lecturas del sobre en `calculadoras.py` (§1). Lo comprueba `test_puerta_global_ningun_fichero_de_fisica_tiene_get_con_valor`. Esto cubre la forma `.get` con valor; otras formas de default (ramas `else` que fijan un número, caídas de selector) se han buscado fichero a fichero en D1–D7, sin una puerta automática que las detecte todas (§4).

**Corrección del conteo de D2.** El 814 de D2 contaba también las llamadas anidadas, aunque el texto decía lo contrario. Con el mismo método, D2 dejó 814 y D3 deja 463 (814 − 351). Sin contar las anidadas serían 707 y 396. El 1339 de D1 se midió de otra forma que no se ha reconstruido, así que no se compara con estos.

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

**Defecto hallado, sin corregir**: en `calculadora_electrostatica_continua_simetries` con simetría **plana**, el potencial y la energía se calculan con las fórmulas del cilindro (rama `else` común) y exigen `longitud_L_m`. Antes lo tapaba el default L = 1 m. No es un default; es física equivocada en esa rama. **Corregido después** (§3 octies).

## 3 ter. Tanda D3: ondas electromagnéticas (local, 2026-11-18)

**Qué cambió en el motor**

- 310 cadenas `.get(clave, valor)` (351 llamadas contando las anidadas) reescritas como `num`/`req`, incluidas los de los sub-dicts (`campo_E`, `campo_H`, `camp`, `posicio`, `superficie_flujo`, `detector_apertura`, componentes complejas `re`/`im`…). `c` (la velocidad de la luz, que antes era 3·10⁸ m/s «convenio docente» sin decirlo) es obligatoria donde se usa.
- Ramas que fijaban un valor: dirección de propagación +z y campo nulo en la onda plana general; Ex = 1 en el análisis de polarización; energía de pulso de 1 mJ, área de 1 m² y FWHM de 1 ns en el motor de pulsos; K0 = 1 A/m en la lámina de corriente; desfase de 90° en un retardador sin datos; 1 W/m² incidente; 1 mW en la guía; `ne = (nf + max(ns, nc))/2` cuando la guía dieléctrica no tenía ningún modo guiado (ahora `PHYSICAL_LIMIT`); y en `ona_pulsada_parametres_i_fwhm`, sin ninguna energía todo salía 0 y verificado (ahora `MISSING_INPUT`).
- Selectores cerrados (16): envolvente del pulso (cualquier texto era gaussiano), modos de sensores, de coordenadas curvilíneas (y el origen), `direccion_k`, `despejar_componente_E`, tipo de elemento óptico (antes se saltaba en silencio) y `retardo`, modo fasor/temporal, `direccion` de la onda 1D, `tipo_guia`, `polarizacion_modo`, `modo_operacion` (antes «TE» valía TE10 y TM10/TE00 se calculaban sin existir), `tipo_medio_2`, `modo` de la incidencia y `modo` de los medios con pérdidas.
- Defectos corregidos al quitar los defaults:
  - el pulso **rectangular** dado por `t0_s`/`z0_m` se calculaba con las fórmulas gaussianas;
  - con `delta_T_K` y `volumen_m3` (inversión térmica), la fluencia y la potencia media salían de la energía por defecto (1 mJ), no de la invertida; ahora la inversión fija la energía, y dar además una fuente de energía es `BAD_INPUT`;
  - `frecuencia_hz` se ignoraba en la onda plana general (se calculaba con 100 MHz);
  - con `vector_polarizacion_P` y sin dirección, la onda se daba por **verificada** sin comprobar k·E = 0 (la dirección era la +z inventada). Ahora se comprueba siempre. Un test de examen (13-10-2020) daba P = [−2, 1, −3] sin dirección. El enunciado no la da en ese apartado, que solo pide E = P/(8ε0), así que se le pone una dirección transversal a P, con la nota en el propio test;
  - resultados que no se pueden calcular ya no se devuelven como 0: la potencia media sin frecuencia de repetición (motor de pulsos y `ona_pulsada_parametres_i_fwhm`), y la fluencia y los campos sin área;
  - `base_polarizacion.e1` paralelo a k, vectores nulos (k, normal, dirección de corriente, `dir_H`) y componentes complejas no reconocidas daban un vector por defecto o 0. Ahora dan `BAD_INPUT`.
- Datos que se pedían y no se usaban, retirados: `T_fwhm_s` en la lámina de Hertz; `frecuencia` en la conversión fasor/temporal; frecuencia y λ en el análisis de polarización (solo se piden si un retardador da su longitud efectiva).
- `ones_electromagnetiques_pulsades`: la variable local `num` (que habría tapado el ayudante) se llama ahora `numerador`.

**Opcionales declarados** (`OPCIONALES` de `tests/test_fisica_sin_defaults_ondas.py`):

- `frecuencia` de la onda plana general: sale de |k_vec|.
- Solo añaden un resultado: `superficie_flujo` (el flujo), `f_rep_hz` (la potencia media), y `posiciones_sensores_z_m` / `sensors_pos` (los retardos de los sensores).
- `elementos_opticos`: sin ellos no hay cascada.
- `diametre_mm` de `ona_pulsada_parametres_i_fwhm`: sin área no se devuelven ni la fluencia ni los campos.

La potencia incidente de los medios con pérdidas sale de E0 si no se da. En el radar de esos medios, la atenuación se puede dar directamente o calcular con `alpha_incluye_k0`, que ahora es obligatorio si falta la atenuación.

**Herramienta de relleno.** Se amplió para los sub-dicts y para los defaults que dependían de la rama (por ejemplo `tan_delta`: 0,08 en el radar y 0 en el resto; o `E0_incidente_V_m`). Las 6 entradas que no se podían rellenar solas (sub-dicts ya presentes, entradas construidas en el test) se rellenaron a mano.

| Comprobación | Resultado |
|:---|:---|
| Diferencial D3: literales de test (11 ficheros) | **103 comparados, 3 diferentes**, los 3 intencionados: la dirección transversal del test de P, y `potencia_media_W` que ya no sale como 0 en 2 tests de pulsos sin frecuencia de repetición (ninguno la comprueba) |
| Muestras: motor anterior vs actual | **31/31 iguales** |
| Batería física (70 ficheros de test, `test_fisica_sin_defaults_em.py` aparte) | antes de D3: 1920 pasan, 31 omitidos, 14 xfail; después: **1965 pasan** (+45 nuevos), 31 omitidos, 14 xfail; `test_fisica_sin_defaults.py` + `_em.py`: 59 pasan |
| `tests/test_fisica_sin_defaults_ondas.py` | 45 tests; ablación de 188 supresiones (claves y sub-claves de las 31 muestras): 0 supervivientes fuera de los 7 declarados |
| Mutaciones (reintroducir 14 defaults/caídas: dirección +z, 1 mJ, pulso rectangular como gaussiano, P verificada sin comprobar, desfase de 90°, caída de modo de sensores, `frecuencia_hz` ignorada, ceros sin energía, campos a 0 sin área, `c` por defecto, 1 W/m², `ne` inventado, «TE» = TE10, caída de modo de medios) | **13/14 detectadas**; la viva es equivalente (el `else 1` es inalcanzable porque la validación del formato va antes) |
| Ruff en los ficheros tocados | 44 → 41 avisos, ninguno nuevo |

**Defecto hallado, sin corregir**: el modo `triangulacio_multicami` de `calculadora_sensors_triangulacio_multicami` **devuelve como resultado la altura y la distancia del avión que recibe como datos** (`H_avion_estimada_m`, `L_avion_estimada_m`; antes, 252 m y 184,5 m por defecto, que son la solución de un examen), y su «verificación» compara la entrada con una fórmula aproximada. No es un default; es un cálculo que no se hace. La operación `triangulacio_radar_directe_i_reflexio_terra` sí resuelve el problema. **Corregido después** (§3 octies).

**Otra limitación vista**: `escalfament_termic_pols_electromagnetic` tiene fija en el código la densidad del agua (1000 kg/m³). No es un `.get`; la función está escrita para agua.

## 3 quater. Tanda D4: ondas mecánicas, acústica y óptica (local, 2026-11-18)

**Qué cambió en el motor**

- Las 147 llamadas `.get(clave, valor)` reescritas a mano como `num`/`req`, con las cadenas de selección de rama (`if "k" in entrada … else: valor`) sustituidas por `MISSING_INPUT`, que nombra las formas de dar el dato.
- Ramas que fijaban un valor: ω = 2π rad/s (1 Hz) en el MAS; f = 100 Hz y v = 340 m/s en la onda armónica; focal de −15 cm en el espejo y de 20 cm en la lente; 60 dB (I = 10⁻⁶ W/m²) en acústica si no llegaba nada; lente con n = 1,5 y radios ±20 cm sin focal; la cascada ABCD de ejemplo si faltaban los elementos; y en acústica las constantes del aire (γ = 1,4, M = 0,02897 kg/mol, 101325 Pa), ahora obligatorias.
- Selectores cerrados (9): `modo` del motor de bachillerato (cualquier texto distinto de MAS u onda era óptica) y su `submodo` (lente por defecto); `sentido` de la onda (todo lo que no fuera «+x»/«derecha» era −x); tipo de interferencia (película por defecto), de difracción (red por defecto), de polarización (Brewster por defecto), de lente/dioptrio (dioptrio por defecto); el elemento ABCD desconocido, que se tomaba como la identidad; y el sistema de tubos (ya cerrado, ahora sin default).
- Resultados que no se pueden calcular ya no salen inventados: las energías del MAS sin masa (antes m = 1 kg); la intensidad de Young sin posición o sin I0 (antes y = 0 e I0 = 1 W/m²); la altura de la imagen sin altura del objeto; la desviación mínima del prisma sin vértice (antes 0); el poder de resolución de la red sin número de líneas (antes N = 1000); la distancia en acústica cuando no se da.
- Defectos corregidos al quitar los defaults:
  - la cascada ABCD exigía det(M) = 1, así que cualquier sistema con una interfaz entre medios distintos salía DISCREPANT aunque la matriz era correcta; ahora el determinante esperado es el producto de n1/n2 de las interfaces, y el dioptrio plano tiene su propio tipo (`dioptrio_plano`) en vez de un R = ∞ por defecto;
  - en acústica, I = 0 daba 0 dB (log10(0) no existe): ahora `BAD_INPUT`;
  - lente sin potencia (1/f' = 0) o dioptrio con el objeto en el foco daban infinitos: ahora `PHYSICAL_LIMIT`;
  - en Doppler, el sentido del movimiento solo se pide si esa velocidad no es nula.
- Booleanos obligatorios y validados (`true`/`false`): `haz_inicial_no_polarizado` (Malus) y los sentidos de Doppler.

**Opcionales declarados** (`OPCIONALES` del test): `y_objeto_m` (altura de la imagen), `posicion_y_m` de Young (desfase e intensidad en ese punto), `numero_lineas_iluminadas` (poder de resolución), `angulo_vertice_prisma_deg` (desviación mínima) y `altura_objeto_y_m` de `calculadora_lents_primes_i_dioptres`, que el motor **no usa** (no calcula la altura de la imagen; tampoco antes).

| Comprobación | Resultado |
|:---|:---|
| Diferencial D4: **todos** los literales de los 3 ficheros de test que usan estas operaciones (no solo los modificados) | **37 comparados, 3 diferentes**, intencionados: 2 de Snell ya no devuelven `desviacion_minima_prisma_deg = 0` sin prisma, y 1 de Young ya no devuelve intensidad ni desfase calculados con y = 0 e I0 = 1 inventados |
| Muestras: motor anterior vs actual | 11 comparadas, 2 diferentes por lo mismo (Snell sin prisma; Young sin I0) |
| `tests/test_fisica_sin_defaults_ondas_optica.py` | 32 tests; ablación de las 11 muestras y de 16 variantes (una por rama no recorrida): 0 supervivientes fuera de los 5 declarados |
| Mutaciones (17: modo por defecto, caída a óptica, ω = 2π, m = 1 kg, sentido por defecto, focal −15 cm, I0 = 1, caída de tipo, N = 1000, booleano por defecto, 60 dB, I = 0 admitido, sentido del observador en reposo, elemento identidad, det = 1, desviación 0, caída a dioptrio) | **16/17 detectadas**; la viva es equivalente (el sentido de un observador en reposo no influye) |
| Batería física (72 ficheros de test, con los de D1, D2 y D3, más el nuevo) | antes de D4: 1999 pasan; después: **2031 pasan** (+32 nuevos), 31 omitidos, 14 xfail, 0 fallos |
| Ruff en los ficheros tocados | 2 → 2 avisos (los mismos, anteriores) |

## 3 quinquies. Tanda D5: termodinámica, calor y física estadística (local, 2026-11-18)

**Qué cambió en el motor**

- Las 99 llamadas `.get(clave, valor)` reescritas a mano como `num`/`req`. Datos que antes ponía el motor y ahora hay que dar: grados de libertad (antes 5, gas diatómico), n = 1 mol, estados de los procesos (p2 = 1,5·p1, V2 = 2·V1…), índice politrópico 1,3, temperaturas de los ciclos, las propiedades del agua en la conducción cilíndrica (1000 kg/m³ y 4185,6 J/(kg·K)), la masa molar (O2 en Maxwell, N2 en la atmósfera), g = 9,81, degeneraciones g1 = g2 = 1, etc.
- Ramas que fijaban un valor: Wien sin T ni λ calculaba el cuerpo humano (36,5 °C); conducción sin capas usaba madera de 30 cm; radiación sin área usaba un cilindro de r = 20 cm y l = 40 cm; energías de Maxwell sin barrera usaban U0 = 50 meV; dos niveles sin ΔE usaban 0,5 eV; entropía de Boltzmann sin N usaba 1 mol; partición en dos mitades sin n1 usaba N/2.
- Selectores cerrados (4): tipo de gas en la equipartición (antes cualquier texto tomaba 5 grados de libertad, o los dados), proceso, modo de entropía de Boltzmann y `unidades_energia` (antes cualquier texto distinto de «j» era eV; ahora solo eV o J, y obligatorio con `U0`).
- Booleanos obligatorios y validados (7 usos: `en_kelvin` en 6 funciones, `expansion_libre`): antes `bool("no")` era `True`.
- Resultados que no se pueden calcular ya no salen inventados: la densidad del gas ideal sin masa molar (antes aire seco); las poblaciones absolutas de dos niveles sin N1 ni N_total (antes N1 = 10¹⁰).
- Deducciones que se mantienen (no son defaults): Cp = Cv + R (Mayer) si no se da Cp; Cv = f·R/2 si se dan los grados de libertad; N = n·N_A; la etiqueta de un cuerpo en el equilibrio (`cuerpo_i`), que ahora rechaza nombres repetidos (antes se pisaban en el resultado).
- Ahora se rechazan: la fracción de Maxwell con solo uno de los límites del intervalo (antes se ignoraba en silencio); `razon_expansion` ≤ 1 en Carnot; n, p1, V1 ≤ 0 en los procesos.

**Opcionales declarados**: `M_mol` del gas ideal (densidad), `v` de Maxwell (f(v) en ese punto), `N1`/`N_total` (poblaciones absolutas) y el `nombre` de un cuerpo.

| Comprobación | Resultado |
|:---|:---|
| Diferencial D5: todos los literales de los 4 ficheros de test que usan estas operaciones | **53 comparados, 1 diferente**, intencionado: el gas ideal ya no devuelve la densidad del aire sin masa molar |
| Muestras: motor anterior vs actual | 18 comparadas, 1 diferente (la misma densidad) |
| Batería física | antes de D5: 2031 pasan; después: 2031 + **29 nuevos** de `test_fisica_sin_defaults_termo.py`, 0 fallos |
| `tests/test_fisica_sin_defaults_termo.py` | 29 tests; ablación de 18 muestras y 18 variantes: 0 supervivientes fuera de los 5 declarados |
| Mutaciones (15: aire por defecto, f = 5 con tipo desconocido, `en_kelvin` por defecto, madera, cuerpo humano, nombres repetidos, cilindro, Cv = 2,5R, N = N_A, U0 = 50 meV, eV por defecto, ΔE = 0,5 eV, N1 = 10¹⁰, intervalo a medias, Cp fijo) | **15/15 detectadas** (la de Cp fijo sobrevivió al primer intento; el test comprueba ahora que los tres caminos de la entropía coinciden) |
| Ruff en los ficheros tocados | 6 → 5 avisos, ninguno nuevo (se va el `unsupported` sin uso de `transferencia_calor`) |

## 3 sexies. Tanda D6: sólido rígido, sistemas de partículas, colisiones, gravitación y fluidos (local, 2026-11-18)

**Qué cambió en el motor**

- 149 llamadas `.get(clave, valor)` reescritas: las simples con el reescritor automático y las de elementos de lista (`particulas[i].m`, `.v`, `.r`, `masas[i].pos`) y las ramas a mano. Nuevo `vector(d, clave)` en `contrato.py`: lista obligatoria de 1 a 3 números finitos (las componentes que faltan las sigue completando cada función con 0, como antes; es una convención de dimensión, no un dato inventado).
- Datos que antes ponía el motor: masas, radios, μ, g (9,8 o 9,81 según la función), `G`, la masa y el radio de la Tierra en el campo gravitatorio, la presión atmosférica y g = 9,80665 en hidrostática, las alturas de Bernoulli, etc.
- Ramas que fijaban un valor: 300 rpm en el freno de zapata; satélite LEO a 600 km sin radio ni altura; k = 1/L en la barra no uniforme; θ = 0,35 rad en el plano inclinado; r_eval = r_periapsis en Kepler.
- Selectores cerrados (6): geometría del momento de inercia (ahora solo pide sus dimensiones: antes leía R, L, a, b, R1 y R2 para cualquier forma, con 1 m por defecto), cuerpo de la rueda, del plano inclinado, del paso de deslizamiento a rodadura y de la energía del sólido rodante (antes un tipo desconocido era esfera o cilindro macizo), y el modo del campo gravitatorio (antes la presencia de `masas` forzaba la superposición).
- Resultados que no se pueden calcular ya no salen inventados: la prensa hidráulica y el empuje de Arquímedes en hidrostática solo si se dan sus datos (antes, áreas, fuerza, volumen y densidad por defecto; con áreas ≤ 0, F2 = 0); Torricelli y Poiseuille solo si se dan la altura y la longitud; `v_CM`/`P_CM` del centro de masas discreto solo si hay velocidades (en todas las partículas o en ninguna).
- Defectos corregidos: en la superposición gravitatoria, una masa en el punto de evaluación se saltaba en silencio (ahora `PHYSICAL_LIMIT`); la superposición exigía la masa y el radio de la Tierra aunque no los usa; Torricelli con h < 0 se recortaba a 0 (ahora `BAD_INPUT`); el reescritor automático dejaba dos alias (`h_altura_m`/`altura_km`, `r_orbita_destino_m`/`altura_destino_km`) evaluando el segundo antes de mirar el primero, corregido a mano.
- **Clave ignorada en una muestra**: la muestra de Kepler llevaba `m_satelite_kg = 500`, que el motor nunca leyó (lee `masa_satelite_kg`, que valía 1000 por defecto). Se quita de la muestra; el resultado no cambia.

**Opcionales declarados**: `t` del paso a rodadura (v y ω en ese instante), `h_torricelli_m`, `longitud_tuberia_m` y `altura_destino_km` (maniobra de cambio de órbita).

| Comprobación | Resultado |
|:---|:---|
| Diferencial D6: todos los literales de los 4 ficheros de test que usan estas operaciones | **63 comparados, 3 diferentes**, intencionados: Torricelli y Poiseuille ya no salen con altura y longitud por defecto (1), y el centro de masas sin velocidades ya no devuelve `v_CM = P_CM = 0` (2) |
| Muestras: motor anterior vs actual | 24 comparadas, 2 diferentes: solo faltan la prensa (hidrostática) y Torricelli/Poiseuille (Bernoulli), que salían de datos por defecto; el resto de valores, iguales |
| Batería física | antes de D6: 2060 pasan (con D4 y D5); después: 2060 + **26 nuevos**, 0 fallos |
| `tests/test_fisica_sin_defaults_mecanica2.py` | 26 tests; ablación de 24 muestras y 16 variantes: 0 supervivientes fuera de los 4 declarados |
| Mutaciones (15: dimensiones a 1 m, caída de tipo, 300 rpm, θ = 0,35, coeficiente por defecto en colisiones, velocidades a medias, `v_CM` = 0, k = 1/L, prensa siempre, Torricelli recortado, r_eval por defecto, LEO a 600 km, masa en el punto saltada, caída de modo, superposición que pide M) | **15/15 detectadas** (un primer mutante era idéntico al original, error mío; se sustituyó) |
| Ruff en los ficheros tocados | 7 → 5 avisos, ninguno nuevo |

## 3 septies. Tanda D7: física moderna y errores (local, 2026-11-18)

**Qué cambió en el motor**

- 68 llamadas `.get(clave, valor)` reescritas. Datos que antes ponía el motor: masa del electrón como masa en reposo, la carga del electrón para la partícula acelerada de De Broglie, el Sol (5800 K) en Planck, sodio (2,3 eV) y 250 nm en el fotoeléctrico, 90° en Compton, el electrón y 1 nm en el pozo, el silicio (Eg, Nc, Nv, movilidades, Nd = 10²² m⁻³) en semiconductores, Z = 2 y A = 4, la reacción D + T, N0 = 10²⁰, y a = b = 1 ± 0,01 en la propagación de errores.
- Ramas que fijaban un valor: 0,8 c sin velocidad; helio-4 (4,001506 u) sin masa del núcleo; T½ = 60 s sin periodo; proceso «beta menos» sin proceso.
- Selectores cerrados: `modo` nuclear (antes cualquier texto desconocido era radiactividad) y `proceso` de partículas.
- **Defecto corregido (cálculo que no se hacía)**: el modo de partículas devolvía «reacción permitida» y conservación de Q, B y L `True`, con sello verificado, **para cualquier proceso**, sin comprobar nada. Ahora suma Q, B, L_e y L_μ de reactivos y productos (catálogo explícito: leptones, neutrinos, fotón, protón, neutrón, piones; procesos con nombre: beta menos y más, muón, pion+), y verifica de forma independiente que la carga de cada hadrón sumada desde sus quarks coincide con el catálogo. Solo mira números cuánticos, no el balance de energía (lo dice la hipótesis del resultado): la beta más de un protón libre sale permitida por números cuánticos aunque esté prohibida por energía.
- **Defecto corregido**: la barrera de potencial con E ≥ V0 daba T = 1 y R = 0; ahora usa T = 1/(1 + V0² sin²(k₂a)/(4E(E−V0))) y, para E = V0, T = 1/(1 + m a² V0/(2ħ²)). E ≤ 0 es `BAD_INPUT`.
- **Defecto corregido**: en la propagación de errores, con a = 0 (o b = 0) el error relativo se tomaba 0 y el resultado salía más exacto de lo que es; ahora se usan derivadas parciales absolutas (|b|Δa + |a|Δb en el producto, Δa/|b| + |a|Δb/b² en el cociente, |n·a^(n−1)|Δa en la potencia), que coinciden con la suma de errores relativos cuando a, b ≠ 0 (segundo camino del sello). El error relativo no se devuelve si c = 0 (antes 0 %). a^n con a < 0 y n no entero, o a = 0 y n < 1, es `BAD_INPUT`.
- Resultados que no se pueden calcular ya no salen inventados: tiempo dilatado y longitud contraída sin t0/L0; potencia y densidad espectral de Planck sin área ni λ; el efecto túnel sin barrera (bloque opcional, con sus tres datos); λ y f de la transición desde n = 1 (antes 0).
- El reescritor automático habría evaluado `energia_cinetica_eV` antes de mirar `energia_cinetica_J`; se reescribió a mano.

**Opcionales declarados**: `area_m2` y `lambda_eval_m` (Planck), `tiempo_propio_s` y `longitud_propia_m`, `particula_m_kg` y `particula_V_acelerador` (De Broglie, que exige además `particula_q_C`); la barrera como bloque (quitar uno solo de sus tres datos falla, lo comprueba su propio test).

| Comprobación | Resultado |
|:---|:---|
| Diferencial D7: todos los literales de los 3 ficheros de test que usan estas operaciones | **52 comparados, 1 diferente**, intencionado: el modo de partículas ya no devuelve el catálogo ni las composiciones fijas; las banderas de conservación del test (beta menos) siguen `True`, ahora calculadas |
| Muestras: motor anterior vs actual | **8/8 iguales** |
| Batería física | antes de D7: 2086 pasan (con D4–D6); después: 2086 + **27 nuevos**, 0 fallos |
| `tests/test_fisica_sin_defaults_moderna.py` | 27 tests; ablación de 8 muestras y 15 variantes: 0 supervivientes fuera de los 6 declarados; puerta global de `physics/` |
| Mutaciones (15: 0,8 c, helio-4, 60 s, caída a radiactividad, «permitida» siempre, conservación siempre, beta menos por defecto, t0 = 1 µs, carga del electrón, barrera por defecto, T = 1 con E > V0, λ = 0 en n = 1, área de 1 m², error de a nulo, 0 % con c = 0) | **15/15 detectadas** (la del área sobrevivió al primer intento; se añadió su test) |
| Ruff en los ficheros tocados | 1 → 0 (un `SIM401` nuevo que pide `.get` con valor se silencia con su motivo) |

## 3 octies. Corrección de los defectos anotados en D2 y D3 (local, 2026-11-18)

**Triangulación multicamino** (`calculadora_sensors_triangulacio_multicami`, modo `triangulacio_multicami`). Ahora resuelve la geometría del rayo directo y el reflejado en el suelo con la velocidad del medio v = c/n: d_ref − d_dir = v·ΔT, con d_dir = (H_A − H_R)/sin θ1 y d_ref = (H_A + H_R)/sin(θ2 − 90°), de donde sale H_A (lineal) y L_A = (H_A − H_R)/tan θ1. Mismo convenio de ángulos que `triangulacio_radar_directe_i_reflexio_terra`. `H_avion_estimada_m` y `L_avion_estimada_m` se rechazan como datos (son el resultado). Ángulos fuera de rango, rayos paralelos y una solución por debajo del radar dan error. El sello comprueba que las longitudes recalculadas reproducen v·ΔT: es una comprobación de la inversión, **no** un camino independiente (lo dice el código).

- Contraste con un examen (regla 11): Final EAFO 19-01-2026 P2 (H_T = 67,5 m, ΔT = 360 ns, θ1 = 45°, θ2 = 150°). Solución oficial H_A = 252,017 m y L_A = 184,5 m, **tomada del test existente** `test_final_2026_01_19_p2_radar_aeropuerto_sonda_pista` (no se ha releído el PDF del examen). Con c = 3·10⁸ m/s el motor da H_A = 252,01703 m (tolerancia 10⁻⁵) y L_A = 184,517 m (10⁻³: la oficial está redondeada).
- **Observación, sin cambiar**: la operación de referencia `triangulacio_radar_directe_i_reflexio_terra` usa c = 299 792 458 m/s fija y da H_A = 252,305 m; su test la compara con 252,017 con una tolerancia del 1 %, que tapa la diferencia (0,11 %). La solución oficial corresponde a c = 3·10⁸.

**Simetría plana** (`calculadora_electrostatica_continua_simetries`). Placa de área A con carga en R1 ≤ |x| ≤ R2:

- la carga encerrada ahora descuenta R1 (antes se integraba desde 0);
- fuera de la placa el potencial es lineal, V = −E·(x − R2), y no el logaritmo del cilindro;
- la energía se integra con el elemento de volumen de la placa (2·A·dx) y es la energía **dentro** de la placa (fuera, con campo uniforme e indefinido, no es finita); con R1 = 0 se compara con la fórmula cerrada U = A·ρ0²·R2³/(ε0·(n+1)²·(2n+3)), que es una comprobación independiente de la cuadratura;
- ya no exige `longitud_L_m`. Se quitó de la entrada de placa del test de LaTeX de Física-B3, donde ahora sobraba (la ablación de D2 lo detectó).

| Comprobación | Resultado |
|:---|:---|
| `tests/test_fisica_defectos_triangulacion_placa.py` | 9 tests (examen oficial, rechazo del resultado como dato, dependencia de ΔT y de n, geometrías imposibles; potencial exterior lineal, interior y energía de la placa, placa hueca) |
| Mutaciones (7: H_A fijo, c en vez de v, aceptar el resultado como dato, logaritmo fuera de la placa, R1 ignorado, energía de media placa, sin fórmula cerrada) | **7/7 detectadas** |
| Batería física completa (76 ficheros de test, con todos los de D1–D7) | primer pase: 2121 pasan y 1 falla (la ablación de D2, por la clave sobrante); tras quitarla: **2122 pasan**, 31 omitidos, 14 xfail, 0 fallos |
| Ruff | 5 → 5 avisos (los mismos, anteriores) |

## 4. Lo que no está probado

- **Otras formas de default**: la puerta global solo mira `.get(clave, valor)`. Ramas `else` que fijan un número y caídas de selector se buscaron a mano en cada tanda; puede quedar alguna que no se vio.
- **Regla 11 en D7**: los valores rellenados en `test_physics_cuantica_fluids.py` (masa del electrón, parámetros del silicio) son los que ponía el motor, no se han cotejado con los enunciados.
- **Regla 11 en D6**: los valores rellenados en `test_physics_bloques_bachillerato_pau.py`, `test_physics_cuantica_fluids.py`, `test_physics_part2.py` (hoy `test_physics_sistema_particulas.py`) y `test_physics_problemas_upc.py` (g, μ, presión atmosférica, constantes de la Tierra…) son los que ponía el motor, no se han cotejado con los enunciados.
- **Regla 11 en D5**: los valores rellenados en `test_physics_problemas_upc.py` y `test_physics_part3.py` (hoy `test_physics_termodinamica_estadistica.py`) (grados de libertad = 5, `en_kelvin`, g = 9,81, propiedades del agua…) son los que ponía el motor, no se han cotejado con los enunciados UPC.
- **Regla 11 en D4**: los valores rellenados en los tests de bachillerato/PAU (`fase_inicial_rad` = 0, `sentido` = «+x») son los que ponía el motor, no se han cotejado con los enunciados.
- **Regla 11 en D3**: igual que en D2, los valores rellenados en tests de exámenes EAFO/UPC (`test_physics_examenes_*_eafo.py`, `test_physics_incidencia_guies_examenes.py`, `test_physics_medis_amb_perdues_examenes.py`, `test_physics_polaritzacio_examenes_upc.py`…) son los que ponía el motor (por ejemplo `c` = 3·10⁸ m/s), no se han cotejado con cada enunciado.
- **Regla 11 en D2**: los valores rellenados en tests de exámenes UPC y problemas (`test_physics_examens_upc_emg.py`, `test_physics_problemes_electromagnetisme_net.py`, `test_physics_bloques_bachillerato_pau.py`…) son los que ponía el motor; el diferencial prueba que el motor da lo mismo que antes, **no** que esos valores sean los del enunciado.
- **La ablación** solo recorre las entradas del corpus. Una rama que ninguna entrada visita no está probada. La puerta estática (0 `.get` con valor) sí cubre todo el código de mecánica, pero no detecta otras formas de default: las ramas `else` y las caídas se buscaron con barridos AST que pueden no verlo todo.
- **Defecto abierto (triangulación de referencia)**: `triangulacio_radar_directe_i_reflexio_terra` usa c = 299 792 458 m/s fija (H_A = 252,305 m) y su test admite un 1 % frente a la oficial 252,017 m, que corresponde a c = 3·10⁸. No se ha corregido: queda pendiente que acepte `c` como dato y que el test baje la tolerancia.
- **Regla 11 en la triangulación multicamino**: la solución oficial (252,017 m) se tomó del test existente; no se ha releído el PDF del examen EAFO 19-01-2026.
- **Partículas (D7)**: el modo de partículas comprueba solo la conservación de Q, B, L_e y L_μ; no comprueba energía, momento, espín ni extrañeza. Solo admite las partículas de `CATALOGO_PARTICULAS`.
- **CI no se ha ejecutado**; todo lo anterior es local. La rama se fusionó en `main` a petición del usuario **sin esperar al CI** (2026-11-19). Tampoco se ha verificado el `.exe` en Windows.

## 5. Reverificación del 2026-12-11 (oleadas 1–6 y visualización)

La política de §1 sigue vigente y la puerta global (`test_puerta_global_ningun_fichero_de_fisica_tiene_get_con_valor` en `tests/test_fisica_sin_defaults_moderna.py`) recorre hoy **todos** los ficheros de `physics/` salvo el sobre en `calculadoras.py`, incluidos los módulos creados después de D7: `constantes.py`, `contrato.py`, `corrector.py`, `materiales.py`, `unidades.py`, `inventario.py`, `enunciado.py`, `graficas.py`, `simulacion.py`, `materiales_avanzados.py`, `fab_fotonica_moderna.py` y `validacion_externa.py`. La ablación de la familia errores+cuántica cubre 10 operaciones (las 8 originales más `regresion_experimental` y `calibracion_instrumento` de la oleada 4, que no introducen opcionales: quitar cualquier dato hace fallar). La suite de física recogida el 2026-12-11 es de 53 ficheros y 845 tests, exit 0 (`audita_laboratorio_fisica()` 261/261). Las secciones §2–§4 describen el avance histórico D1–D7 y no se reescriben.

## 6. Reverificación del 2026-12-13 (documentos de física)

La política de §1 y la puerta global siguen vigentes; la puerta recorre todos los ficheros de `physics/` salvo el sobre en `calculadoras.py`, incluidos los módulos posteriores a D7 y `optica_trazado.py`, `cuantica_estados.py`, `particulas_reacciones.py`, `niveles_moleculares.py`, `materiales_respuesta.py` y `mecanica_avanzada.py` (antes `huecos_fisica.py`, troceados por dominio en §9.174). Registro re-auditado el 2026-12-13 contra el registro: **309 operaciones**, `audita_laboratorio_fisica()` **309/309**. La suite de física del último commit de código de motor (§9.407) recogió **76 ficheros / 1332 tests** con exit 0 en local (sin CI). Las secciones §2–§5 son el histórico D1–D7 y la reverificación del 2026-12-11 (53 ficheros / 845 tests / 261 operaciones en su fecha) y no se reescriben.
