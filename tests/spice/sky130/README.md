# Modelos SKY130 reducidos (pruebas de metaestabilidad de DL-8b)

Lo usa `tests/test_dl8b_metaestabilidad_sky130.py`. Son modelos BSIM4 (nivel 54) del
proceso SkyWater SKY130 (130 nm), dispositivos `sky130_fd_pr__nfet_01v8` y
`sky130_fd_pr__pfet_01v8`, esquina **tt**.

## Procedencia

- Repositorio: `google/skywater-pdk-libs-sky130_fd_pr`, commit
  `f62031a1be9aefe902d6d54cddd6f59b57627436`.
- Licencia: Apache-2.0 (copia en `LICENSE`; cabecera original conservada en cada archivo).
- SHA-256 de los originales (el script de extracción los comprueba antes de usarlos):

| Archivo original | SHA-256 |
|---|---|
| `cells/nfet_01v8/sky130_fd_pr__nfet_01v8__tt.pm3.spice` | `3d706d50cf2e57175aea78bcf27e4ee07d9f750b154a4b06e6090531364a831b` |
| `cells/nfet_01v8/sky130_fd_pr__nfet_01v8__mismatch.corner.spice` | `24a3b29d7d7f26f99098811c31eb5497950a3aed520ab83768a96f35467fe818` |
| `cells/pfet_01v8/sky130_fd_pr__pfet_01v8__tt.pm3.spice` | `bf40d8c358fc11998f60f3734208dce44c206b0007a51c7bb5680f55d41a5c55` |
| `cells/pfet_01v8/sky130_fd_pr__pfet_01v8__tt.corner.spice` | `641d251a08bf9ddcfc67ba4bd4698ae1978d09447eb6ebf90055fdf3d21917ab` |
| `cells/pfet_01v8/sky130_fd_pr__pfet_01v8__mismatch.corner.spice` | `f4d560668712678ea60641de923fce7691e64acda951949f840986837c31741a` |
| `models/parameters/lod.spice` | `6200b50c14eebb68d8009ca68e452d4c045e2d25d7438ee417c155883527fd7c` |

## Cambios respecto al original (Apache-2.0 §4b)

Hechos con `tools/sky130_subconjunto.py`:

- De los dos `*__tt.pm3.spice` solo se quedan la cabecera (hasta el primer `.model`), los
  `.model` cuyo intervalo cerrado [lmin, lmax] × [wmin, wmax] contiene alguna geometría que
  usan las pruebas (`GEOMETRIAS` en el script) y el `.ends`: 12 de 180 bins del nfet y 10 de
  108 del pfet. El texto de cada bin no se toca. SHA-256 de los reducidos: nfet
  `99012d30d09d4f47e538c58be1f0bed2d9f44c5c1f2b30cb3068d2afbe232526`, pfet
  `29a71de87245c08b549a4a4d7d0ee02ab3c3fae3b660f1bc5a78b658ca633b98`.
- Los demás archivos (corner, mismatch, `lod.spice`) se copian enteros, todos en este
  directorio (el `.include` del `tt.corner` del pfet encuentra así el reducido).
- `sky130_min.spice` es nuestro (MIT): incluye los anteriores y fija con sus valores de la
  esquina tt los parámetros que en el PDK vienen de `all.spice` y `corners/tt/nonfet.spice`,
  con el mismatch del PDK apagado (`mc_mm_switch = 0`; la variación la ponen las pruebas
  con semilla fija, porque la de ngspice no se puede fijar).

Comprobación hecha al extraer (2026-12-04): un inversor con cada geometría de la lista da
el mismo retardo con el subconjunto que con los archivos completos.

## Límites

Un transistor fuera de esas geometrías no encuentra bin y ngspice falla: para otra
geometría hay que añadirla a `GEOMETRIAS` y volver a extraer. Solo esquina tt (sin ss/ff ni
los demás dispositivos del PDK).
