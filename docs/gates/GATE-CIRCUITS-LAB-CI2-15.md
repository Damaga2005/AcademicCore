# Gate: CI-2 ola 15 — El barrido de `|H(jω)|∠φ` desde la UI

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.12 (verificación por segundo
camino independiente; tercer camino a `s = jω`) · Código:
`domain/engineering/circuits/simbolico.py` (`barrido_frecuencia`, `InformeBarrido`,
`PuntoBarrido`, y el trozo común `_a_hz`/`_evaluar_jw` factorizado con el contraste),
`application/engineering.py` (`BarridoView` y el servicio `barrido_frecuencia`) y
`ui/engineering.py`/`ui/dialogs.py` (el botón «Barrido…» y su copia de formulario) ·
Pruebas: `tests/test_circuits_barrido_jw.py` (10 nuevas) y
`tests/test_ux_engineering.py` (1 nueva).

La ola 12 contrastaba la `H(s)` simbólica en **una** frecuencia. El §4.12 dejaba
pendiente el **barrido**: la curva `|H(jω)|` completa, calculada desde la misma
expresión y contrastada, no solo un punto. Esta ola lo entrega **reutilizando** aquel
contraste, y lo lleva a la UI.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Barre `|H(jω)|∠φ` sobre un grid | ✔ | `test_el_barrido_rc_es_una_baja_y_coincide` (31 puntos), `test_el_servicio_barre_el_grid` |
| **Reutiliza** el contraste a `s = jω` | ✔ | el trozo común se factoriza: `_a_hz` (validar la frecuencia) y `_evaluar_jw` (evaluar en `s = jω` con el `DecimalComplex`/π del motor) los comparten el contraste de un punto y el barrido |
| Un punto del barrido == el contraste de la ola 12 | ✔ | `test_el_barrido_de_un_punto_es_el_contraste_de_siempre` (misma `|H|∠φ`, cadena a cadena) |
| El motor se llama **una vez** con toda la lista | ✔ | se usa `ac.response.frequency_response(chk, definicion, qs)` una sola vez, no un punto por llamada |
| El dominio **no inventa** frecuencias | ✔ | `barrido_frecuencia` recibe la lista explícita; el grid lo arma el servicio con `ac.bode.log_frequencies` |
| Coincidencia **estricta** (solo si coinciden todos) | ✔ | `estado = SOLVED` solo con `fallos == 0`; si no, `UNSUPPORTED` con el primer fallo en su fila |
| La forma física sale bien | ✔ | un RC es una **baja** monótona (`modulos == sorted(...)`), pasa de ≈1 a <0,1 |
| Lleva las **dependientes** de la ola 14 | ✔ | `test_el_barrido_lleva_dependientes`: una VCVS da `|H| = A` llana en todo el grid |
| No divisor → MNA simbólico → barrido | ✔ | `test_el_barrido_de_un_no_divisor_usa_el_mna` (puente con un condensador) |
| Sin aproximar: lo no cubierto se declara | ✔ | frecuencia inválida/lista vacía → `INVALID_INPUT`; `H(s)` que no se forma → `UNSUPPORTED` (`test_lo_que_no_es_del_modulo_se_declara`, `test_una_frecuencia_invalida_se_declara`, `test_sin_frecuencias_se_declara`) |
| La UI no recalcula; solo viaja el texto | ✔ | `_filas_barrido` copia las filas del servicio; `test_barrido_view_lists_the_points` compara las filas con `core.engineering.barrido_frecuencia` |
| Copia de formulario para el nuevo diálogo | ✔ | `FORM_COPY["Barrido"]`; lo exige `test_every_form_the_app_opens_has_copy` |
| Sin Qt en el dominio | ✔ | `simbolico.py` no importa Qt |
| Sin regresiones en la ola 12 | ✔ | `tests/test_circuits_ci2_jw.py` sigue verde tras factorizar `_a_hz`/`_evaluar_jw` |

**Pruebas**: 10 en `tests/test_circuits_barrido_jw.py` (la baja del RC, la equivalencia
punto a punto con el contraste, el divisor sin fuente, el no divisor por MNA, las
dependientes, la frecuencia inválida, la lista vacía, el tipo fuera de alcance y el
servicio con su grid imposible) y 1 en `tests/test_ux_engineering.py` (la tabla del
botón). Sin regresiones en el lote del área (simbólico, MNA, dependientes, CI-2/CI-3,
dominio y UI).

## 2. Decisiones

1. **El barrido es el contraste, muchas veces.** En vez de un camino nuevo, se
   factoriza el trozo común del contraste de la ola 12 —validar la frecuencia
   (`_a_hz`) y evaluar `H(s)` en `s = jω` (`_evaluar_jw`, con el `DecimalComplex` y el
   π del motor)— y lo usan los dos. Así la curva del barrido y el punto del contraste
   no pueden divergir: son el mismo cálculo.
2. **Una sola llamada al motor.** `frequency_response` ya acepta una lista y devuelve
   un punto por frecuencia; se le pasa **toda** la lista en vez de reconstruir el
   sistema por punto. El barrido no reinventa un bucle de `solve`.
3. **El dominio no inventa puntos.** `barrido_frecuencia` recibe las frecuencias
   explícitas; el grid logarítmico determinista lo arma el **servicio** con
   `ac.bode.log_frequencies` (que ya existía y usa el resto del laboratorio). El
   dominio se queda en lo que sabe hacer: evaluar y contrastar.
4. **La etiqueta se acorta, el cálculo no.** La frecuencia se rotula a 6 cifras para
   que una tabla de 31 filas se lea; el punto se resuelve y se contrasta con la
   frecuencia **exacta** del grid. El rótulo es presentación; el número es el del
   motor.
5. **Estricto, como la ola 12.** El barrido es `SOLVED` **solo si todos** los puntos
   coinciden; un solo fallo lo declara `UNSUPPORTED` y la fila concreta lleva el
   `NO COINCIDE` con los dos fasores. Nada se promedia ni se salta en silencio.

## 3. Límites que quedan

- **El grid lo elige el servicio, no el dominio.** `log_frequencies` es logarítmico
  (`f₀`, puntos por década, décadas); un grid lineal «desde/hasta» no se ofrece aún.
- **Sin gráfica.** El barrido va a «Resultados» como tabla ordenada; el dibujo de la
  curva (Bode de la `H(s)` simbólica) sigue pendiente del §8.
- **El transformador `T`** sigue fuera del simbólico (declarado desde la ola 14), y con
  él su barrido.
