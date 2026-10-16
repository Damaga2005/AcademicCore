# Gate: CI-8 ola 3 — Dispositivos (§14.2.3)

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` §14.2.3 · Código:
`src/academic_core/domain/engineering/circuits/calc_dispositivos.py`

Tercera ola de CI-8: 12 calculadoras de dispositivos. Lo EXISTENTE se
verifica contra el motor de producción; lo NUEVO, por identidad física
ejecutada. Sin modelos nuevos: la física que falta (bandas, Early,
Zener no ideal) sigue en CI-9 y se dice.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Si intrínseco/dopado | ✔ | masas + neutralidad recompuestas |
| PN (Vbi/W/Emax/Cj) | ✔ | Cj = εA/W + W que invierte a Vbi−V |
| Diodo Shockley + Q | ✔ | bisección contra Newton no lineal |
| Zéner regulador | ✔ | KCL + cotas (fuera de rango = no sella) |
| Rectificador con C | ✔ | ΔV invertido; C pequeño se rechaza |
| BJT Q por divisor | ✔ | Thevenin en base contra Ebers-Moll (región + VCE) |
| BJT pequeña señal | ✔ | gm/rπ relativos al IC0 del motor |
| MOS Q (corte/triodo/saturación) | ✔ | punto de operación del nivel 1 |
| MOS pequeña señal | ✔ | gm del motor linealizado |
| JFET autopolarizado | ✔ | punto del cuadrático |
| Parásitas/fT/Miller | ✔ | identidad gm = 2π·fT·C |
| Térmica | ✔ | inversa P↔Tj |

**30 pruebas** en `tests/test_circuits_ci8_ola3.py`.

## 2. Bugs y decisiones (7)

| # | Punto |
|---|---|
| 1 | `1/300` en Python es float: el ni(T) mezclaba float en Decimal. Todo con `Decimal(1)/Decimal(300)`. |
| 2 | JFET con el signo al revés: VGS negativo REDUCE la corriente (`b2 = −2·Idss·RS/Vp − 1`). La cuadrática mal signada decía «sin corte» teniéndolo delante. |
| 3 | BJT-Q sin carga de base: Rth·IB = 1.5 V aquí, ignorarlo daba VE = 1.8 V con VB = 2.5 V. Thevenin completo en la base. |
| 4 | MOS-Q necesita la rama de triodo (cuadrática con A = −K·RD², raíz con VDS < Vov): sin ella, un K grande daba ID de saturación en triodo profundo (2.73 A con VDS < 0). |
| 5 | Newton cae en la raíz espuria de triodo del MOS con carga (VD ≈ 0, inalcanzable en el encendido). El segundo camino evalúa MI solución con `mos_operating_point` (sin raíces que elegir). Mismo patrón en JFET. |
| 6 | El motor habla inglés (`saturation`): mapa `_REGION_ES`, la ficha sigue en español. |
| 7 | BJT exponencial: 1 µV son 4e-5 en IC; la tolerancia motor-fórmula es 1e-3 (no 1e-9), documentada. Mi gm al 5 %. |

Convenios que hubo que leer del motor (no estaban en el spec):
`Kp_motor = 2·K_ficha` (ID = (Kp/2)·Vov²), `n_motor = N1/N2` ya fijado
en CI8-2, ramas `M1:D`/`J1:D` (no `M1`/`J1`), `Kp`/`Lambda` con
dimensión propia (no adimensional).

## 3. Límites honestos

1. **Sin Early, sin cuerpo, sin Vγ, sin Rs de diodo.** Todo lo no ideal
   es CI-9; cada ficha dice el suyo.
2. **NMOS/NPN/canal N.** PMOS/PNP por simetría en CI-9 (el motor los
   tiene; la calculadora aún no los expone).
3. **Zéner ideal y rectificador con C grande.** Sin modelo de ruptura
   ni simulación conmutada (CI-9/CI-6).
4. **Sin UI**, como las olas anteriores.
