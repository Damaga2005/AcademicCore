# Gate: CI-3 ola 4 — El modo `s` (M6): el circuito transformado, dibujado

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.6.5 (regla `TR-S-1`
del dominio s) y §4.8/§4.12 (el circuito transformado) · Código:
`src/academic_core/domain/engineering/circuits/dibujo.py` (`a_laplace`, modo
`laplace`) y `src/academic_core/domain/engineering/circuits/laplace_circuito.py`
(`circuito_en_s`, que ahora emite su paso a paso) · UI:
`src/academic_core/ui/engineering.py` (`_ask_transform_params`).

La fila CI-2 listaba como falta «el dibujo del circuito transformado (el modo
`s` de `dibujo.py`)». Esta ola lo cierra, y lo cierra **sin inventar un
dibujo**: el transformado en un `s` **real** es resistivo y ya lo construye,
certificado, el segundo camino de §4.12.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Modo `laplace` en `MODOS` + `LEYENDAS` + `_REGLA` (M6) | ✅ | `test_laplace_es_un_modo_con_leyenda_y_regla`; `test_leyenda_de_todos_los_modos` (CI-3 ola 1) recorre los 10 |
| En `s` real, impedancias exactas (`s·L`, `1/(s·C)`) | ✅ | `test_laplace_es_resistivo_con_las_impedancias_exactas` (125 kΩ para 1 µF a s=8), `test_laplace_la_bobina_es_s_por_l` (0.08 Ω) |
| Las c.i. como fuentes | ✅ | `test_laplace_la_condicion_inicial_del_condensador_es_una_fuente` (`C·v₀`), `..._de_la_bobina...` (`−i₀/s`) |
| La DC como escalón (`V₀/s`) | ✅ | `test_laplace_la_fuente_dc_entra_como_escalon` (12 V → 1.5 V a s=8; con `escalon=False`, 12 V) |
| **Es** el transformado certificado de §4.12 | ✅ | `test_laplace_es_el_transformado_certificado_de_ci2` (RC con/sin c.i., RL, divisor: `to_storage` = `circuito_en_s`) |
| Se resuelve con el motor exacto | ✅ | `a_laplace` llama a `resolver_dc` sobre el transformado; si no resuelve, lo **declara** (`not aplicable`) |
| Paso a paso con la regla fina `TR-S-1` y `destinos` | ✅ | `test_laplace_los_pasos_terminan_en_el_certificado` |
| Tipos fuera de R/L/C/V/I se declaran | ✅ | `test_laplace_declara_los_tipos_que_no_cubre` (el diodo: «fuera: D») |
| `s` real positiva, o se rechaza | ✅ | `test_laplace_necesita_un_s_real_positivo` (0, −1, 0.0), `test_laplace_con_s_no_numerica_se_rechaza` |
| La condición se lee con o sin unidad | ✅ | `test_laplace_lee_la_condicion_con_o_sin_unidad` («2 A» = 2 = «2000 mA») |
| La UI pide `s` y las c.i. y las pasa al servicio | ✅ | `test_laplace_pide_la_s_y_las_condiciones_iniciales`, `test_el_panel_calcula_los_pasos_del_modo_s` |

**22 pruebas nuevas** en `tests/test_circuits_ci3_ola4.py` (dominio) y **3 + 1
caso** en `tests/test_circuits_ci3_ui.py`. Sin regresiones: `test_circuits_ci3.py`
(26), `test_circuits_ci3_ui_ola3.py` (20), `test_circuits_ci2_laplace_circuito.py`,
`test_circuits_simbolico.py`, `test_ux_engineering.py`, `test_ux_dialogs.py`,
`test_ui_engineering.py` y el resto de la suite de circuitos.

## 2. Qué se dibuja y por qué es **honesto**

En `s` **real** toda impedancia es una resistencia (`s·L`, `1/(s·C)` son
números) y cada condición inicial es una fuente, así que el transformado se
vuelve **resistivo** y se dibuja con sus valores exactos:

- `L` → `R = s·L` (el ref pasa a `R`; modelo Norton) y, con `i_L(0⁻)`, su
  fuente `−i₀/s` en paralelo.
- `C` → `R = 1/(s·C)` y, con `v_C(0⁻)`, su fuente `C·v₀` en paralelo.
- `V`/`I` DC → escalón `V₀/s` / `I₀/s` (el convenio declarado de §4.8).

Esto **no es una reimplementación**: el modo llama a
`laplace_circuito.circuito_en_s`, el **mismo** transformado que resuelve el
segundo camino de §4.8/§4.12. Para el paso a paso, `circuito_en_s` gana un
parámetro opcional `emitir` que **avisa tras sustituir cada elemento** con el
circuito parcial y los textos (`ref, antes, despues, motivo, regla, destinos`),
así que el dibujo arma sus pasos **sin repetir** la construcción. La prueba
`test_laplace_es_el_transformado_certificado_de_ci2` fija esa igualdad (mismo
`to_storage`) sobre cuatro circuitos.

## 3. Límite honesto que queda: la vista **simbólica**

La spec describe el dibujo del «circuito de Laplace **completo**» con `sL` y
`1/(sC)` **simbólicos** (con `s` variable). Eso **no cabe** en el modelo de
dibujo actual: `Component.value` es un `Quantity` (un número), y una
impedancia simbólica no lo es. La spec §6.4 prevé un grafo aparte
(`TransformedGraph` con `GElement` de `params` simbólicos) que **no existe** en
`dibujo.py` (que reutiliza `Circuit`). Por eso:

- **No se dibuja** una etiqueta `s·L` fingiendo un valor que no es; **se
  declara** en la `LEYENDAS`, en la `docstring` del modo y aquí.
- Lo que sí se dibuja —el transformado en un `s` real— es **exacto** y es,
  precisamente, el circuito que el motor resuelve: la vista del camino 2 de
  §4.12 hecha imagen.

La vista simbólica (y el `MNA simbólico` de CI-2) queda como paso siguiente,
ligada al grafo de §6.4.

## 4. La UI

`_ask_transform_params("laplace")` pide un `s` (defecto `8`) y la condición
inicial de cada `C`/`L` (opcional; sin ella, reposo). El panel ya dibuja los
pasos con Anterior/Siguiente, deslizador, Reproducir y capas; el modo nuevo
aparece en el selector al recorrer `D.MODOS`. No se recalcula nada en la UI:
`D.pasos(circuito, "laplace", s=…, condiciones=…)` es la fuente.

## 5. Pruebas

`tests/test_circuits_ci3_ola4.py` (22): impedancias exactas, c.i. como fuentes,
el escalón de la DC, la igualdad con `circuito_en_s`, el paso a paso y su
regla, los tipos fuera, el `s` inválido y la lectura de la condición con/sin
unidad. En `tests/test_circuits_ci3_ui.py`: el caso `laplace` en la secuencia
verificada, el formulario (pide `s` + c.i.), el cancelado y el panel que
dibuja los pasos del modo `s`.

Verde: `test_circuits_ci3.py` (26), `test_circuits_ci3_ui.py` (28),
`test_circuits_ci3_ui_ola3.py` (20), `test_circuits_ci2_laplace_circuito.py`,
`test_circuits_simbolico.py`, `test_ux_engineering.py`, `test_ux_dialogs.py`,
`test_ui_engineering.py` y la suite de circuitos.
