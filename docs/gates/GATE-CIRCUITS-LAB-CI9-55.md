# Gate: CI-9 — familia de Colpitts con el protocolo limpio (nº 1) y Hartley con Gummel–Poon

Fecha: 2026-10-30 · Rama: `claude/ci9-54-shooting-log0`. Sigue al CI9-54 (§6, «Lo que no se ha probado»).
Linux, Python 3.13, ngspice 42, scipy 1.18. **Todo local, no es CI.** Son medidas con scripts, no pruebas
del repositorio: el procedimiento está en `tests/circuits_familia_limpio.py` (modo `umbral`/`sigma`/`ppc`).

| Pendiente (CI9-54 §6) | Estado |
|---|---|
| Nº 1, 5, 6, 7, 8 de la familia con el protocolo limpio | **Parcial: solo el nº 1** (§1). Nº 5: no obtenido (§2). Nº 6, 7, 8 (Pierce con cristal): no medidos (§2) |
| Hartley con GP | Dominio medido (K = 12); **sin contraste** con ninguna referencia independiente (§3) |
| Pierce con GP | **No intentado** |
| Umbral de A y B frente a ngspice | **No tocado** |

## 1. Nº 1 (L 10,29 µH, C1 1,255 nF, C2 4,685 nF, 1,643 mA, R 725,4 Ω)

Umbral (CE, F). Dominio: 6 armónicos, el valor fijado en `test_circuits_ci9_53_ngspice._FAMILIA`.

| Magnitud | Valor |
|---|---|
| Dominio | 5,153331776·10⁻⁷ |
| Shooting, constantes CODATA | 5,153201281·10⁻⁷ → dominio **+2,53·10⁻⁵** |
| Shooting, constantes de ngspice | 5,153192092·10⁻⁷ |
| Frecuencia de la envolvente (shooting) | 1985,2 Hz |

σ (1/s) en CE·(0,99; 1; 1,01) del umbral del shooting con las constantes de ngspice; ngspice con `uic`
sobre la órbita exacta, perturbación 2·10⁻³ en el modo lento, 100 puntos por ciclo, 20 000 ciclos:

| CE / umbral | shooting | ngspice 100 ppc | ngspice − shooting |
|---|---|---|---|
| 0,99 | −140,277 | −145,994 | −5,72 |
| 1,00 | +0,000 | −3,586 | −3,59 |
| 1,01 | +137,724 | +138,636 | +0,91 |

Con 100 ppc, σ de ngspice se anula en CE·1,000252: el umbral de ngspice queda 2,5·10⁻⁴ por encima del
shooting, y el del dominio a ≈ −2,3·10⁻⁴ de ngspice, que reproduce el −0,024 % antiguo. **Ahí no hay
sesgo de protocolo (como en el nº 3), sino otra cosa**; la prueba siguiente la acota.

σ de ngspice en CE·1,0 (umbral del shooting) al afinar el paso, con el mismo protocolo:

| ppc | σ ngspice (1/s) | residuo del ajuste |
|---|---|---|
| 100 | −3,586 | 0,0135 |
| 200 | +1,148 | 0,0240 |
| 400 | +0,206 | 0,0150 |

Shooting: 0. A 400 ppc la diferencia es +0,21 1/s, **dentro de la resolución del ajuste** (≈ 0,5 1/s,
medida con el nº 3 en CI9-54 §1); con la pendiente de σ en CE (≈ 1,4·10⁴ 1/s por unidad relativa de CE)
son ≈ 1,5·10⁻⁵ en CE. **Lo probado:** para el nº 1 el −0,024 % de ngspice a 100 ppc se debe en lo
esencial al paso de ngspice; refinando, ngspice converge al shooting. **No probado:** que el dominio
coincida con ngspice a 400 ppc *medido* (no se midió el umbral con ngspice a 400 ppc, solo σ en un punto);
que los nº 5–8 tengan la misma causa; la extrapolación de Richardson (de 100/200/400 ppc, con 0,5 1/s de
resolución, da −0,1 ± ~0,5, no concluyente).

## 2. Lo que no se obtuvo

* **Nº 5** (colpitts, 10 armónicos): el Newton del shooting desborda (`overflow in exp`, resultados NaN)
  al buscar la órbita en CE ≈ 0,9·umbral; el proceso quedó más de una hora sin avanzar y se paró. El
  asentamiento del transitorio sí es finito, así que el fallo está en la búsqueda de la órbita (Newton sin
  amortiguamiento con una órbita de gran amplitud). **No diagnosticado a fondo ni corregido.** Sin
  resultado: ni umbral por shooting ni σ de ngspice.
* **Nº 6, 7, 8** (Pierce con cristal): `circuits_shooting` solo tiene Colpitts (`colpitts_em`, `colpitts_gp`).
  Medirlos exige un modelo nuevo del Pierce con cristal (sistema rígido: Q alto) como oráculo. **No hecho.**
* Nº 0, 2, 4 de la familia: siguen sin medida (CI9-53 §4).

## 3. Hartley con GP

Modelo GP del Colpitts A de CI9-54 (IS 1e-15, TF 0,8 ns, CJE 10 pF, CJC 4 pF, RB 50, RBM 5, IRB 50 µA,
VCB 30 V), Hartley 10 µH / 5 µH / 1 nF / M 2 µH, R 1 kΩ, I 0,1 mA, β 10⁵, `floquet_gummel_poon`:

| Armónicos | Resultado | Tiempo |
|---|---|---|
| 3 | **falla cerrado** (`estable = None`): truncación (x, f y el umbral cambian por encima de las tolerancias) | 126 s |
| 6 | **falla cerrado** por lo mismo | 236 s |
| 12 | `estable = True`, todas las filas de verificación pasan; **CE crítica 8,66454·10⁻⁹ F** | 772 s |

(Con BJT ideal el Floquet del dominio daba 8,5925 nF frente a ngspice 8,595 nF: el GP desplaza el umbral
+0,84 %.) Los valores de K = 3 y K = 6 (8,466 y 8,655 nF) **no valen**: el motor los rechaza.

**Sin contraste.** ngspice con el `.model` GP completo en este Hartley **aborta**: `Timestep too small;
time = 5,83·10⁻⁶ s ... trouble with node "b"` (≈ 7 ciclos). Aislado hasta ahora:

* sin `CJE`/`CJC`, o solo con `IS`: la simulación termina;
* sin `RBM`/`IRB`: aborta igual (a 5,831·10⁻⁶ s), luego no es la resistencia de base;
* `method=gear`: aborta antes (2,1·10⁻⁸ s);
* solo `CJE`: tardó más de 900 s y se cortó por tiempo (**sin conclusión**; el script de aislamiento se
  detuvo ahí y no se probaron `CJC` ni `TF` por separado).

Por tanto **no hay umbral de ngspice con GP para el Hartley**, y el 8,66454 nF del dominio queda sin
referencia independiente. Un shooting propio del Hartley con GP sería un oráculo nuevo (no existe).

## 4. Qué no se ha comprobado

* Cualquier afirmación sobre los nº 5, 6, 7, 8 de la familia.
* El Hartley y el Pierce con GP frente a ngspice o al shooting.
* Que los resultados del nº 1 se mantengan con otro ngspice (aquí 42; el producto fija 47) o con otro
  `reltol`/método de integración.
* CI de GitHub: no ejecutado (en `main` el CI falla en 2 s sin logs).

## 5. Comandos

Prefijo: `PYTHONPATH=src`.

| Comando | Resultado |
|---|---|
| `python tests/circuits_familia_limpio.py umbral 1` | umbral por shooting: 5,153201281·10⁻⁷ (**reproducido** desde el fichero del repo) |
| modo `sigma` y modo `ppc` | las tablas de §1 salieron de un script previo equivalente (carpeta de la sesión, no guardada); los modos `sigma` y `ppc` del fichero del repo **no se han vuelto a ejecutar** |
| `floquet_gummel_poon` del Hartley con K = 3, 6, 12 (script de la sesión) | §3 |
