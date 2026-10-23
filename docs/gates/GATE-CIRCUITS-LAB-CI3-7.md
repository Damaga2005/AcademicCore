# Gate: CI-3 ola 7 — Capas L10 (ruido) y L12 (anotaciones)

Fecha: 2026-10-17 · Spec: `docs/labs/CIRCUITS_LAB.md` §6.3 (estructura del esquema,
`SchematicDoc.annotations`), §6.6.5/§6.8.1 (capas L10/L12), §6.13 (T6-1) · Código:
`src/academic_core/domain/engineering/circuits/schematic.py` (`ANOTACION_KINDS`,
`SchematicDoc.anotaciones`), `src/academic_core/domain/engineering/circuits/dibujo.py`
(`ruido_de`, `capas["ruido"]`), `src/academic_core/ui/schematic.py` (L10/L12 en el
lienzo).

La ola 6 cerró el `TransformedGraph` completo. Esta ola cierra las **dos capas de
§6.8.1 que faltaban**, cada una con su verdad:

- **L10 Ruido** («contribución por fuente», solo M11) no tiene fuente de datos: el
  ruido es hoy especificación y parser de ngspice (CI-9/M11). Se implementa la capa
  y su **enganche de datos**, y se declara que ningún modo la llena.
- **L12 Anotaciones** (texto, flechas, regiones del usuario) es del **documento**
  (`SchematicDoc.annotations`), solo dibujo.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| L10 existe en el lienzo (checkbox «L10 Ruido», OFF por defecto) | ✅ | `test_las_capas_nuevas_estan_registradas`, `test_los_defectos_llegan_al_lienzo` |
| L10 pinta la contribución de ruido por fuente cuando llega un mapa | ✅ | `test_encender_l10_dibuja_la_contribucion_de_ruido` |
| Ningún modo emite ruido por sí solo (M11 no existe) | ✅ | `test_ningun_modo_emite_ruido_por_si_solo` (parametrizado sobre los 11) |
| El paso de resultado siempre lleva `capas["ruido"]` (vacío por defecto) | ✅ | `test_el_paso_de_resultado_siempre_lleva_la_capa_de_ruido` |
| `ruido_de` normaliza lista y mapa sin inventar | ✅ | `test_ruido_de_normaliza_una_lista`, `test_ruido_de_normaliza_un_mapa` |
| La contribución llega a las capas del paso final | ✅ | `test_la_contribucion_de_ruido_llega_a_las_capas_del_paso_final` |
| L12 existe en el lienzo (checkbox «L12 Anotaciones», ON por defecto) | ✅ | `test_las_capas_nuevas_estan_registradas`, `test_los_defectos_llegan_al_lienzo` |
| L12 pinta las anotaciones (texto/flecha/región) | ✅ | `test_apagar_l12_no_dibuja_las_anotaciones`, `test_los_tres_tipos_de_anotacion_se_dibujan` |
| `SchematicDoc.anotaciones` serializa como `annotations` solo cuando existen | ✅ | `test_sin_anotaciones_no_aparece_la_clave`, `test_las_anotaciones_van_y_vuelven_por_el_documento` |
| Las anotaciones son solo dibujo (no cambian lo que se simula) | ✅ | `test_las_anotaciones_son_dibujo_no_semantica` |
| Una anotación mala se rechaza al validar / deserializar | ✅ | `test_una_anotacion_mala_se_rechaza`, `test_from_json_rechaza_anotaciones_malas` |
| El esquema plano sigue sin la clave y con su digest | ✅ | `test_el_esquema_plano_sigue_sin_la_clave_y_con_su_digest` |

**32 pruebas nuevas** en `tests/test_circuits_ci3_ola7.py` (dominio + UI). Sin
regresiones: **934/934** en la batería de circuitos (0 fallos, 0 errores, 0 skips),
frente a 902/902 del árbol previo.

## 2. Qué construye (y qué no)

1. **L10 (ruido).** Capa en el lienzo (`layers["ruido"]`, OFF) y enganche de datos:
   `dibujo.ruido_de(contribuciones)` normaliza un `[(ref, texto), …]` o un
   `{ref: texto}` a `{ref: texto}`; el paso de resultado lleva siempre
   `capas["ruido"]` (vacío por defecto). La pintura dibuja el texto junto a cada
   componente que tiene entrada. **No hay solver de ruido** (CI-9/M11); la capa se
   pinta solo cuando llega un mapa.
2. **L12 (anotaciones).** `SchematicDoc.anotaciones: list` (clave `annotations` del
   `circuits/1`, aditiva: fuera cuando está vacía), con `ANOTACION_KINDS`
   (`text`/`arrow`/`region`/`probe`/`note`), validación de forma (`_valida_anotaciones`)
   y digest de dibujo (no el funcional). El lienzo las dibuja por defecto (ON):
   texto, flecha con punta, región punteada con relleno tenue.
3. **UI.** `SchematicView.anotaciones` + `set_anotaciones(...)` y `LAYER_LABELS`
   gana `("ruido", "L10 Ruido", False)` y `("anotaciones", "L12 Anotaciones", True)`.

## 3. Qué **no** entra (y así se declara)

- **Solver de ruido (M11/CI-9):** la capa L10 se pinta solo cuando llega un mapa;
  ningún modo lo emite hoy.
- **Creación/edición interactiva de anotaciones en el editor:** el lienzo las dibuja
  y el documento las guarda (round-trip), pero el gesto de crearlas en la UI y la
  carga de un `circuits/1` con anotaciones en el editor vivo quedan para CI-4/CI-3
  posterior.
- **`TR-S-2` (§13)** sigue fuera, como siempre.

## 4. Pruebas

`tests/test_circuits_ci3_ola7.py` (32): L10 (sin emisión en los 11 modos, `ruido_de`,
enganche, render), L12 (round-trip, digest, validación, rechazo, render de los tres
tipos, capas registradas y por defecto).

Verde: **934/934** en `tests/test_circuits*.py` (0 fallos, 0 errores, 0 skips),
902 de base + 32 nuevas.
