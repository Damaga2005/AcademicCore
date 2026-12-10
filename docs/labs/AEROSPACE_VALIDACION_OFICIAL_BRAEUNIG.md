# AerospaceLab — validación con los problemas resueltos de Braeunig (regla 11)

> **Estado 2026-12-06 (corte «huecos»).** Segundo catálogo de validación del laboratorio aeroespacial.
> Cubre los cortes «AE maniobras» y «AE estado orbital, Lambert y propulsión»
> (`domain/circuits/orbital/{maneuvers,rocket,orbit_state,lambert}.py` y sus entradas de
> `problems.py`; matrices en [`AEROSPACE_AE_MANIOBRAS_MATRIX.md`](AEROSPACE_AE_MANIOBRAS_MATRIX.md) y
> [`AEROSPACE_AE_ESTADO_LAMBERT_PROPULSION_MATRIX.md`](AEROSPACE_AE_ESTADO_LAMBERT_PROPULSION_MATRIX.md)).
> **Todos los problemas de la página con cifra impresa están ya en el test** (capítulos 1, 3, 4 y 5): ninguno
> queda como «no soportado». Ejecutado en local (Linux, Python 3.13); **la CI de GitHub no se ha ejecutado**.
> Una coincidencia valida solo el apartado nombrado, no la corrección general del motor (reglas 1-2).

## Fuente

Robert A. Braeunig, *Rocket & Space Technology*, «Example Problems»:
<http://www.braeunig.us/space/problem.htm>. Constantes: «Basic Constants»,
<http://www.braeunig.us/space/constant.htm>. Ambas descargadas el 2026-12-06 por HTTP (el HTTPS del sitio
presenta un certificado de otro dominio). Las páginas **no** se guardan en el repositorio: el test
transcribe enunciado y cifra impresa y cita el número de problema.

**Qué tipo de fuente es.** Una colección de problemas con solución desarrollada que publica su autor en
su web; **no** es un examen universitario ni un libro revisado por pares. Una cifra de esta fuente es una
referencia publicada, no una verdad garantizada: las discrepancias se diagnostican y no se dan por buenas
ni por malas sin más.

**Constantes.** Los enunciados no dan μ ni radios; las soluciones los toman de «Basic Constants» y los
imprimen, y el test usa **los valores que imprime la solución**: radio de la Tierra 6 378,14 km, GM de la
Tierra 3,986005×10¹⁴ m³/s², GM del Sol 1,327124×10²⁰ m³/s² y 1 AU = 149,597870×10⁹ m (5.1, 5.3), GM de Marte
4,282831×10¹³ m³/s² (4.26, 5.7), GM de Júpiter 1,26686×10¹⁷ m³/s² (5.8). J2 = 0,00108263 (4.17) viene de la
página de constantes (la solución usa coeficientes ya combinados).

**Enunciados encadenados.** Si un enunciado remite a otro («the satellite in problem 4.8», «for the Mars
transfer orbit in Problem 5.3»), se transcriben **los datos de ese otro enunciado**, nunca los resultados
intermedios redondeados de su solución. Así, 4.27 parte de r, v y φ de 4.26 (no de a = −1 675 400 m y
e = 5,0715 redondeados), y 5.4–5.7 resuelven de nuevo el Lambert de 5.3.

## Método

- Test: `tests/test_aero_validacion_oficial_braeunig.py`.
- Cada caso **solo transcribe** el enunciado como texto «valor unidad» (`"200 km"`, `"89 deg"`,
  `"50 atm"`, `"0.473265 AU"`, `"2000-10-20 15:00 UT"`) y la cifra impresa; el motor hace todas las
  cuentas. El test solo **lee** atributos del resultado (`a.b`, `v[i]`); no opera con ellos.
- **Tolerancia**: una unidad del último dígito impreso. **Los ceros finales de un entero cuentan como
  significativos** (lectura estricta): la fuente no dice cuántas cifras quiso dar y no se adivina a
  posteriori.
- Cada problema se resuelve además por segundo camino dentro del motor (`verified`);
  `test_every_problem_verified_by_second_path` lo exige para todos los problemas del catálogo.
- **Parciales**: si el test aporta un dato que no está en el enunciado (Tc, M, k leídos de gráficas;
  L* elegido por el autor; Lc de una figura; densidades de tabla; ρ y H de la tabla de atmósfera; área
  frontal multiplicada a partir de las dimensiones), el caso se compara pero **no cuenta como resuelto**
  (`test_partial_items_never_counted_as_solved`).

## Recuento

| Categoría | Apartados |
|---|---|
| En alcance resueltos por el motor desde el enunciado | **177** |
| — coinciden | **151** |
| — discrepan (`xfail` estricto, diagnóstico abajo) | **26** |
| Parciales (el test aporta datos de gráficas/tablas) | **12** (11 coinciden, 1 discrepa) — no cuentan |
| No soportados | **0** |
| Excluidos | 0 |

Problemas parciales: 1.5, 1.7, 1.8, 1.9, 1.11. `test_catalogue_counts` fija 151 / 26 / 11 / 1 / 0. El 4.18 ahora se resuelve desde el enunciado (`arrastre_desde_altitud`): la velocidad coincide y da/dP/dV/vida discrepan porque la atmósfera 1976 del motor (ρ = 2.80E-12, H ≈ 56.5 km a 400 km) difiere de la tabla de la fuente (ρ = 2.62E-12, H = 58.2 km); quedan como mismatch estricto.

## Tabla de casos

Valores del motor redondeados a 8 cifras para la tabla; el test compara con 50 dígitos.

| Id | Oficial | Motor | Unidad | Tolerancia | Resultado |
|---|---|---|---|---|---|
| 1.1-F | 96500 | 96500 | N | 1 | coincide |
| 1.2-dv | 192 | 191.81375 | m/s | 1 | coincide |
| 1.3-M0 | 94000 | 93999.98 | kg | 1 | coincide |
| 1.3-Mp | 19000 | 18999.98 | kg | 1 | coincide |
| 1.4-t | 377 | 377.11183 | s | 1 | coincide |
| 1.6-Isp | 255 | 254.92905 | s | 1 | coincide |
| 1.12-C1 | 2550 | 2549.729 | m/s | 1 | coincide |
| 1.12-C2 | 3138 | 3138.128 | m/s | 1 | coincide |
| 1.12-dv1 | 3313 | 3312.8195 | m/s | 1 | coincide |
| 1.12-dv2 | 5623 | 5622.7706 | m/s | 1 | coincide |
| 1.12-dvT | 8936 | 8935.5901 | m/s | 1 | coincide |
| 4.1-v | 7784 | 7784.2605 | m/s | 1 | coincide |
| 4.2-P | 5310 | 5309.6466 | s | 1 | coincide |
| 4.19-ViA | 7784 | 7784.2605 | m/s | 1 | coincide |
| 4.19-VfB | 3075 | 3074.6601 | m/s | 1 | coincide |
| 4.19-VtxA | 10239 | 10238.848 | m/s | 1 | coincide |
| 4.19-VtxB | 1597 | 1597.3887 | m/s | 1 | coincide |
| 4.19-dvA | 2455 | 2454.5873 | m/s | 1 | coincide |
| 4.19-dvB | 1478 | 1477.2715 | m/s | 1 | coincide |
| 4.20-e | 0.780729 | 0.78072867 | — | 0.000001 | coincide |
| 4.20-nu | 157.670 | 157.67028 | deg | 0.001 | coincide |
| 4.20-phi | 46.876 | 46.875557 | deg | 0.001 | coincide |
| 4.20-ViA | 7784 | 7784.2605 | m/s | 1 | coincide |
| 4.20-VfB | 3075 | 3074.6601 | m/s | 1 | coincide |
| 4.20-VtxA | 10388 | 10387.624 | m/s | 1 | coincide |
| 4.20-VtxB | 2371 | 2370.7354 | m/s | 1 | coincide |
| 4.20-dvA | 2604 | 2603.3639 | m/s | 1 | coincide |
| 4.20-dvB | 2260 | 2260.1626 | m/s | 1 | coincide |
| 4.20-dvT | 4864 | 4863.5265 | m/s | 1 | coincide |
| 4.20-E | 2.11688 | 2.1168881 | rad | 0.00001 | coincide |
| 4.20-TOF_s | 11931 | 11931.457 | s | 1 | coincide |
| 4.20-TOF_h | 3.314 | 3.3142936 | h | 0.001 | coincide |
| 4.21-Vi | 7558 | 7557.8641 | m/s | 1 | coincide |
| 4.21-dv | 1054 | 1054.4199 | m/s | 1 | coincide |
| 4.22-dvA | 2455 | 2454.5873 | m/s | 1 | coincide |
| 4.22-dvB | 1826 | 1825.4095 | m/s | 1 | coincide |
| 4.23-theta | 3.259 | 3.2591787 | deg | 0.001 | coincide |
| 4.25-vesc | 11009 | 11008.607 | m/s | 1 | coincide |
| 4.29-vinf | 3325 | 3325.7444 | m/s | 1 | coincide |
| 5.1-e | 0.230769 | 0.23076923 | — | 0.000001 | coincide |
| 5.1-nu | 146.488 | 146.48806 | deg | 0.001 | coincide |
| 5.1-E | 2.41383 | 2.4138332 | rad | 0.00001 | coincide |
| 5.1-TOF_d | 194.77 | 194.76221 | días | 0.01 | coincide |
| 5.2-gamma | 44.43 | 44.432659 | deg | 0.01 | coincide |
| 1.10-r | 10.23 | 10.225652 | mm/s | 0.01 | coincide |
| 1.10-q | 546 | 546.12216 | kg/s | 1 | coincide |
| 3.1-XN | 186 | 186.4 | mm | 1 | coincide |
| 3.1-CNT | -0.72 | -0.72 | — | 0.01 | coincide |
| 3.1-XT | 958 | 957.77778 | mm | 1 | coincide |
| 3.1-CNF | 8.01 | 8.006114 | — | 0.01 | coincide |
| 3.1-XF | 1860 | 1860 | mm | 1 | coincide |
| 3.1-CNR | 9.29 | 9.286114 | — | 0.01 | coincide |
| 3.1-X | 1570 | 1569.5017 | mm | 1 | coincide |
| 4.4-Vp | 7826 | 7826.286 | m/s | 1 | coincide |
| 4.4-Va | 7542 | 7541.8237 | m/s | 1 | coincide |
| 4.5-hA | 427.0 | 427.0029 | km | 0.1 | coincide |
| 4.6-e | 0.01696 | 0.016961675 | — | 0.00001 | coincide |
| 4.7-Rp | 6633 | 6633 | km | 1 | coincide |
| 4.7-hp | 254.9 | 254.86 | km | 0.1 | coincide |
| 4.7-Ra | 6767 | 6767 | km | 1 | coincide |
| 4.7-ha | 388.9 | 388.86 | km | 0.1 | coincide |
| 4.8-C | 1.927179 | 1.9271787 | — | 0.000001 | coincide |
| 4.8-q1 | 0.996019 | 0.99601912 | — | 0.000001 | coincide |
| 4.8-q2 | 1.082521 | 1.0825217 | — | 0.000001 | coincide |
| 4.8-hp | 223.6 | 223.61416 | km | 0.1 | coincide |
| 4.8-ha | 797.0 | 796.96512 | km | 0.1 | coincide |
| 4.9-e | 0.0416170 | 0.041616957 | — | 0.0000001 | coincide |
| 4.10-nu | 25.794 | 25.794066 | deg | 0.001 | coincide |
| 4.11-a | 6888430 | 6888429.6 | m | 1 | coincide |
| 4.12-i | 32.223 | 32.222666 | deg | 0.001 | coincide |
| 4.12-u | 83.630 | 83.630233 | deg | 0.001 | coincide |
| 4.12-w | 57.836 | 57.836167 | deg | 0.001 | coincide |
| 4.12-dlam | 82.483 | 82.482824 | deg | 0.001 | coincide |
| 4.12-lam1 | -142.483 | -142.48282 | deg | 0.001 | coincide |
| 4.13-E0 | 0.47557 | 0.47556781 | rad | 0.00001 | coincide |
| 4.13-E | 1.47063 | 1.4706289 | rad | 0.00001 | coincide |
| 4.13-M0 | 0.42978 | 0.42978348 | rad | 0.00001 | coincide |
| 4.13-M | 1.37113 | 1.3711302 | rad | 0.00001 | coincide |
| 4.13-n | 0.00097202 | 0.00097202408 | rad/s | 0.00000001 | coincide |
| 4.13-t | 968.4 | 968.43967 | s | 0.1 | coincide |
| 4.14-M | 2.53755 | 2.5375591 | rad | 0.00001 | coincide |
| 4.14-nu_serie | 2.63946 | 2.6394658 | rad | 0.00001 | coincide |
| 4.14-nu_serie_deg | 151.2 | 151.23025 | deg | 0.1 | coincide |
| 4.14-E | 2.58996 | 2.5899664 | rad | 0.00001 | coincide |
| 4.14-nu | 2.64034 | 2.6403436 | rad | 0.00001 | coincide |
| 4.14-nu_deg | 151.3 | 151.28054 | deg | 0.1 | coincide |
| 4.15-r | 7989977 | 7989976.7 | m | 1 | coincide |
| 4.15-phi | -4.351 | -4.3513159 | deg | 0.001 | coincide |
| 4.15-v | 6828 | 6828.4992 | m/s | 1 | coincide |
| 4.16-n | 15.5 | 15.550756 | rev/día | 0.1 | coincide |
| 4.16-OmMoon | -0.000135 | -0.0001350082 | deg/día | 0.000001 | coincide |
| 4.16-wMoon | 0.000101 | 0.00010097371 | deg/día | 0.000001 | coincide |
| 4.16-wSun | 0.000046 | 4.6005775e-05 | deg/día | 0.000001 | coincide |
| 4.17-Om | -5.067 | -5.0673208 | deg/día | 0.001 | coincide |
| 4.17-w | 8.250 | 8.2500857 | deg/día | 0.001 | coincide |
| 4.24-lat1 | 23.965 | 23.965438 | deg | 0.001 | coincide |
| 4.24-lon1 | 125.346 | 125.34555 | deg | 0.001 | coincide |
| 4.24-lat2 | -23.965 | -23.965438 | deg | 0.001 | coincide |
| 4.24-lon2 | 305.346 | 305.34555 | deg | 0.001 | coincide |
| 4.26-e | 5.0715 | 5.0715136 | — | 0.0001 | coincide |
| 4.26-a | -1675400 | -1675400.1 | m | 1 | coincide |
| 4.26-delta | 22.744 | 22.744178 | deg | 0.001 | coincide |
| 4.26-eta | 101.37 | 101.37209 | deg | 0.01 | coincide |
| 4.26-nu | -96.633 | -96.633342 | deg | 0.001 | coincide |
| 4.26-b | 8330.0 | 8329.9995 | km | 0.1 | coincide |
| 4.26-r0 | 6821.4 | 6821.4144 | km | 0.1 | coincide |
| 4.26-p | 41416 | 41416.311 | km | 1 | coincide |
| 4.27-phi | 64.729 | 64.728719 | deg | 0.001 | coincide |
| 4.27-v | 5508.7 | 5508.7139 | m/s | 0.1 | coincide |
| 4.28-F0 | 0.07614 | 0.076138609 | — | 0.00001 | coincide |
| 4.28-F | 1.10023 | 1.100231 | — | 0.00001 | coincide |
| 4.28-t | 5035 | 5035.0681 | s | 1 | coincide |
| 4.28-t_h | 1.399 | 1.39863 | h | 0.001 | coincide |
| 5.3-r1 | 1.016153 | 1.0161532 | AU | 0.000001 | coincide |
| 5.3-r2 | 1.562993 | 1.5629926 | AU | 0.000001 | coincide |
| 5.3-k | 2.960511 | 2.9605108 | AU² | 0.000001 | coincide |
| 5.3-l | 2.579146 | 2.5791458 | AU | 0.000001 | coincide |
| 5.3-m | 0.215969 | 0.21596916 | AU² | 0.000001 | coincide |
| 5.3-p_i | 0.914764 | 0.91476392 | AU | 0.000001 | coincide |
| 5.3-p_ii | 1.540388 | 1.5403878 | AU | 0.000001 | coincide |
| 5.3-p | 1.250633 | 1.2506324 | AU | 0.000001 | coincide |
| 5.3-a | 1.320971 | 1.3209705 | AU | 0.000001 | coincide |
| 5.4-f | -1.329580 | -1.3295807 | — | 0.000001 | coincide |
| 5.4-g | 3591258 | 3591258.9 | s | 1 | coincide |
| 5.4-v1x | 28996.2 | 28996.235 | m/s | 0.1 | coincide |
| 5.4-v1y | 15232.7 | 15232.684 | m/s | 0.1 | coincide |
| 5.4-v1z | 1289.2 | 1289.1733 | m/s | 0.1 | coincide |
| 5.4-v2x | -21147.0 | -21147.045 | m/s | 0.1 | coincide |
| 5.4-v2y | 3994.5 | 3994.4134 | m/s | 0.1 | coincide |
| 5.4-v2z | -663.3 | -663.328 | m/s | 0.1 | coincide |
| 5.5-v | 32779.2 | 32779.235 | m/s | 0.1 | coincide |
| 5.5-a | 1.97614E11 | 1.9761438e+11 | m | 1000000 | coincide |
| 5.5-Om | 297.76 | 297.75824 | deg | 0.01 | coincide |
| 5.5-w | 359.77 | 359.76655 | deg | 0.01 | coincide |
| 5.5-u0 | 0 | 1.4034542e-23 | deg | 1 | coincide |
| 5.5-Pi | 297.53 | 297.52479 | deg | 0.01 | coincide |
| 5.5-L0 | 297.76 | 297.75824 | deg | 0.01 | coincide |
| 5.6-vinf | 3683.0 | 3682.9827 | m/s | 0.1 | coincide |
| 5.6-V0 | 11608.4 | 11608.35 | m/s | 0.1 | coincide |
| 5.6-dv | 3824.1 | 3824.0893 | m/s | 0.1 | coincide |
| 5.6-zenith | 87.677 | 87.676824 | deg | 0.001 | coincide |
| 5.7-vinf | 2438.2 | 2438.1798 | m/s | 0.1 | coincide |
| 5.7-e | 1.6136 | 1.613644 | — | 0.0001 | coincide |
| 5.8-vinf | 7667 | 7666.5209 | m/s | 1 | coincide |
| 5.8-theta_i | 134.67 | 134.67383 | deg | 0.01 | coincide |
| 5.8-e | 1.2963 | 1.2962652 | — | 0.0001 | coincide |
| 5.8-delta | -100.96 | -100.96803 | deg | 0.01 | coincide |
| 5.8-theta_f | 33.71 | 33.705803 | deg | 0.01 | coincide |
| 5.8-Vf | 19698 | 19697.344 | m/s | 1 | coincide |
| 5.8-gamma_f | 14.07 | 14.06791 | deg | 0.01 | coincide |
| 4.3-r | 42164170 | 42164175 | m | 1 | discrepa (xfail estricto) |
| 4.19-atx | 24371155 | 24371157 | m | 1 | discrepa (xfail estricto) |
| 4.19-dvT | 3933 | 3931.8588 | m/s | 1 | discrepa (xfail estricto) |
| 4.22-dvT | 4281 | 4279.9968 | m/s | 1 | discrepa (xfail estricto) |
| 4.30-R | 925000 | 924613.28 | km | 1 | discrepa (xfail estricto) |
| 5.1-TOF_s | 16827800 | 16827455 | s | 1 | discrepa (xfail estricto) |
| 4.5-Ra | 6805140 | 6805142.9 | m | 1 | discrepa (xfail estricto) |
| 4.8-Rp | 6601750 | 6601754.2 | m | 1 | discrepa (xfail estricto) |
| 4.8-Ra | 7175100 | 7175105.1 | m | 1 | discrepa (xfail estricto) |
| 4.12-Om | 111.892 | 111.89568 | deg | 0.001 | discrepa (xfail estricto) |
| 4.16-OmSun | -0.0000617 | -6.151261e-05 | deg/día | 0.0000001 | discrepa (xfail estricto) |
| 4.27-r | 17909000 | 17908948 | m | 1 | discrepa (xfail estricto) |
| 5.3-dnu | 149.770967 | 149.77097 | deg | 0.000001 | discrepa (xfail estricto) |
| 5.4-gdot | -0.514536 | -0.51453751 | — | 0.000001 | discrepa (xfail estricto) |
| 5.5-e | 0.230751 | 0.23075375 | — | 0.000001 | discrepa (xfail estricto) |
| 5.5-i | 2.255 | 2.2539654 | deg | 0.001 | discrepa (xfail estricto) |
| 5.5-nu0 | 0.226 | 0.23344883 | deg | 0.001 | discrepa (xfail estricto) |
| 5.7-theta | 150.451 | 150.44991 | deg | 0.001 | discrepa (xfail estricto) |
| 5.7-b | 9123.6 | 9123.9095 | km | 0.1 | discrepa (xfail estricto) |
| 5.7-a | -7204.3 | -7204.4278 | km | 0.1 | discrepa (xfail estricto) |
| 5.8-b | -1777900 | -1777801.7 | km | 1 | discrepa (xfail estricto) |
| 5.8-a | -2155200 | -2155420.3 | km | 1 | discrepa (xfail estricto) |
| 1.5-Ve | 2749 | 2749.3502 | m/s | 1 | parcial, coincide (no cuenta) |
| 1.7-Pt | 2.839 | 2.8392374 | MPa | 0.001 | parcial, coincide (no cuenta) |
| 1.7-Tt | 3125 | 3124.7186 | K | 1 | parcial, coincide (no cuenta) |
| 1.7-At | 0.1756 | 0.17560065 | m^2 | 0.0001 | parcial, coincide (no cuenta) |
| 1.8-Nm2 | 10.15 | 10.146488 | — | 0.01 | parcial, coincide (no cuenta) |
| 1.8-Nm | 3.185 | 3.1853552 | — | 0.001 | parcial, coincide (no cuenta) |
| 1.8-ratio | 8.12 | 8.1122016 | — | 0.01 | parcial, coincide (no cuenta) |
| 1.9-Dt | 47.3 | 47.284426 | cm | 0.1 | parcial, coincide (no cuenta) |
| 1.9-Vc | 193160 | 193160.72 | cm^3 | 1 | parcial, coincide (no cuenta) |
| 1.9-Dc | 56.6 | 56.590371 | cm | 0.1 | parcial, coincide (no cuenta) |
| 1.11-rho | 1.767 | 1.7670272 | g/ml | 0.001 | parcial, coincide (no cuenta) |
| 4.18-V | 7669 | 7668.558 | m/s | 1 | coincide |
| 4.18-da | -16.2 | -17.2809 | m | 0.1 | discrepa por modelo de atmósfera (xfail estricto) |
| 4.18-dP | -0.0199 | -0.0212385 | s | 0.0001 | discrepa por modelo de atmósfera (xfail estricto) |
| 4.18-dV | 0.00914 | 0.0097755 | m/s | 0.00001 | discrepa por modelo de atmósfera (xfail estricto) |
| 1.8-Ae | 1.426 | 1.4245079 | m^2 | 0.001 | parcial, discrepa (xfail estricto, no cuenta) |
| 4.18-L | 3600 | 3266.61 | rev | 1 | discrepa por modelo de atmósfera (xfail estricto) |

## Diagnóstico de las discrepancias (no demostrado)

Ninguna se ha corregido en el motor ni en la tolerancia. Casi todas siguen el mismo patrón: **la solución
encadena resultados intermedios ya redondeados**, y la cifra final hereda ese redondeo.

- **4.3-r, 4.5-Ra, 4.8-Rp, 4.8-Ra, 4.27-r, 4.30-R**: la cifra impresa está redondeada a 6–7 cifras
  significativas (42 164 170; 6 805 140; 6 601 750; 7 175 100; 17 909 000; 925 000); con la lectura estricta
  (el cero final cuenta) difieren entre 4 y 387 unidades. En 4.27 además la solución parte de a y e
  redondeados de 4.26.
- **4.19-atx, 4.19-dvT, 4.22-dvT**: la solución suma valores ya redondeados (radio de 4.3; 2 455 + 1 478;
  2 455 + 1 826).
- **5.1-TOF_s**: usa el semieje redondeado a = 194,48×10⁹ m (≈ +360 s); la cifra en días sí coincide.
- **4.12-Ω** (111,892° frente a 111,8957°): la solución toma el tiempo sidéreo «7h 27' 34"» de una
  efeméride; el motor usa la fórmula IAU 1982 de Meeus (validada con los ejemplos 12.a/12.b de Meeus en las
  pruebas de dominio), que da 7h 27' 35,0". La diferencia es ~1 s de tiempo sidéreo.
- **4.16-ΩSun** (−0,0000617 frente a −0,0000615 deg/día): la solución usa n = 1436/92,6 = 15,5 rev/día
  (día sidéreo en minutos) redondeado; el motor usa n = 1440/92,6 (día solar). Con 1436 y n redondeado a
  15,5 sale −0,0000617. La Luna y los perigeos coinciden con ambas lecturas a la precisión impresa.
- **5.3-Δν** (149,770967 frente a 149,7709695°) y **5.4-ġ** (−0,514536 frente a −0,5145375): la solución
  calcula Δν con |r1| y |r2| redondeados a 6 decimales; ġ hereda ese Δν.
- **5.5-e, 5.5-i, 5.5-ν0**: la solución parte de v1 redondeado a 0,1 m/s (28 996,2; 15 232,7; 1 289,2) y de
  h, n, e con 6 cifras. ν0 ≈ 0,23° es un ángulo pequeño obtenido por arccos (mal condicionado cerca de 1):
  un error relativo de 10⁻⁶ en cos ν0 basta para moverlo centésimas de grado.
- **5.7-θ, 5.7-b, 5.7-a** y **5.8-b, 5.8-a**: la solución usa V∞ y θ redondeados (2 438,2 m/s, 150,451°;
  7 667 m/s, 134,67°); b = d·sin θ y a = −μ/V∞² amplifican ese redondeo. e y los ángulos finales coinciden.
- **1.8-Ae** (parcial; 1,426 frente a 1,4245 m²): la solución usa Nm² = 10,15 y At = 0,1756 redondeados.
- **4.18-da/dP/dV/L** (desde el enunciado con US76-1976 del motor; −17,28 m, −0,02124 s,
  0,009776 m/s y 3267 vueltas frente a −16,2, −0,0199, 0,00914 y 3600 impresos): la diferencia es el
  modelo de atmósfera —la fuente usa ρ = 2,62E-12 kg/m³ y H = 58,2 km de su tabla; US76-1976 del motor
  da ρ = 2,80E-12 y H ≈ 56,5 km—, no un error de la fórmula de arrastre (con ρ/H de la fuente el motor
  coincidía, como en el corte anterior).

### Diagnósticos puestos a prueba (`tests/test_aero_diagnostico_braeunig.py`, no validación)

Las discrepancias siguen como xfail estricto y no cuentan. Para comprobar la causa propuesta, el motor se
ejecuta con los intermedios redondeados de la propia solución, o su valor se lee con las cifras
significativas impresas:

| Discrepancia | Prueba | Resultado |
|---|---|---|
| 4.3-r, 4.5-Ra, 4.8-Rp, 4.8-Ra, 4.30-R | valor del motor redondeado a las cifras significativas impresas | **demostrado**: sale la cifra impresa |
| 4.19-dvT, 4.22-dvT | la fuente suma sus impulsos ya redondeados (2 455 + 1 478; 2 455 + 1 826), cada uno a ±1 del motor | **demostrado**: diferencia del total entre 1 y 2 |
| 5.1-TOF_s | UA redondeada a 149,6·10⁹ m (a = 194,48·10⁹ m) | **demostrado**: 16 827 815 s, que a 6 cifras es 16 827 800 |
| 4.16-ΩSun | n = 15,5 rev/día (1 436 min) | **demostrado**: −0,0000617 |
| 5.5-e, 5.5-i, 5.5-ν0 | v1 redondeado a 0,1 m/s | **no demostrado**: e = 0,2307521, i = 2,25401°, ν0 = 0,2332° (impresas 0,230751; 2,255; 0,226). Hace falta además la cadena de h, n, e redondeados, que no se ha reproducido |
| 4.12-Ω, 4.27-r, 5.3-Δν, 5.4-ġ, 5.7-θ/b/a, 5.8-b/a | — | **no demostrado**: diagnóstico plausible, sin reproducir |

## Hallazgos del motor durante este corte

Al cerrar estos problemas las pruebas de dominio encontraron y se corrigieron (con regresión) tres
defectos del motor que la validación de Braeunig **no** detectaba:

- `standard_atmosphere` usaba la R* CODATA (8 314,4626) en lugar de la de la norma de 1976
  (8 314,32 J/(kmol·K)): presión desviada 2,6×10⁻⁵ relativo a 11 km y 1,7×10⁻⁴ a 71 km (detectado con los
  valores tabulados de la norma). La cifra de 1.8 no cambiaba a la precisión impresa.
- `burnout_orbit` con estado exactamente circular lanzaba `decimal.DivisionUndefined` (0/0 en ν); ahora
  falla cerrado con `UNSUPPORTED`.
- `lambert_p_iteration` rechazaba transferencias contenidas en el plano de referencia (su segundo camino
  pedía elementos con nodo definido); el segundo camino es ahora vis-viva en ambos extremos y conservación
  de h = r × v.

## Caso publicado de bielíptica (no oficial, parcial)

Braeunig no tiene bielíptica. El único ejemplo resuelto publicado encontrado es el de Wikipedia,
«Bi-elliptic transfer», sección *Example* (oldid=1233203053): 6 700 km → 93 800 km, con Hohmann y
apocentros 268 000 / 507 688 / 11 770 000 km. Test: `tests/test_aero_validacion_bieliptica_publicada.py`.
**No es una fuente oficial** y **no imprime μ**: el test usa μ = 3,986004418×10¹⁴ m³/s² (IERS/WGS-84),
elegido por el test. Con ese μ coinciden las **15 cifras** impresas (Δv de cada impulso y totales) y los
tiempos en su redondeo («15 hours and 34 minutes», «17 days», «4.5 years»); con 3,986005×10¹⁴ cambia
la última cifra de 608,825. Por eso se cataloga como **parcial y no oficial** y no cuenta como resuelto.
Otras fuentes buscadas sin ejemplo numérico de bielíptica: apuntes AOE 4134 de Virginia Tech (capítulo 6).

## Qué no demuestra este catálogo

- No demuestra corrección general: valida solo los 150 apartados que coinciden.
- No contrasta el modelo (dos cuerpos, impulsivo, atmósfera exponencial en 4.18, Barrowman subsónico,
  tobera isentrópica) con vuelos o ensayos reales.
- No sustituye a una fuente universitaria: es una colección publicada por su autor.
- Los parciales dependen de datos leídos de gráficas y tablas que el motor no contiene.
- CI de GitHub sin ejecutar.

## Comandos y resultados (local, Linux, Python 3.13, 2026-12-06)

```
python -m pytest -p no:cacheprovider tests/test_aero_validacion_oficial_braeunig.py tests/test_aero_validacion_bieliptica_publicada.py -rxX
```

Resultado observado: `185 passed, 24 xfailed` (150 casos + 15 parciales + comprobaciones de segundo camino, recuento y bielíptica; 22 discrepancias y 2 parciales discrepantes como `xfail` estricto).
