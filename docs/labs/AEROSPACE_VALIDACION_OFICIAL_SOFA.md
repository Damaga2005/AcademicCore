# AerospaceLab — validación con el ejemplo oficial de la IAU (SOFA, regla 11)

> **Estado 2026-12-08.** Primer caso **oficial** para la orientación de la Tierra (A-02): cadena GCRS → ITRS
> IAU 1976/1980/1982/1994 basada en el equinoccio, con un motor nuevo, `orbital/earth_attitude.py`
> (`ae-earth-attitude/1`).
>
> **Resultado:** 33 de 33 cifras coinciden; 0 discrepan, 0 no soportadas y 4 excluidas (modelos IAU 2000/2006 no implementados).
>
> Ejecutado en local; **sin CI de GitHub**. Valida solo este instante y estos datos; no prueba la corrección general (reglas 1-2).

## Fuente

IAU SOFA Board, *SOFA Tools for Earth Attitude* (Standards of Fundamental Astronomy, International Astronomical
Union), software version 18, document revision 1.7. La versión Fortran y la versión C traen el mismo texto y las mismas cifras.
Se usan §5 «Examples», §5.1 «Preliminaries» y §5.2 «IAU 1976/1980/1982/1994, equinox based», pp. 17-21.
Descargada de <https://www.iausofa.org/cookbooks> el 2026-12-08.

El documento no se guarda en el repositorio: el test transcribe los datos y las cifras impresas.

**Qué tipo de fuente es.** Una publicación **oficial** de la Unión Astronómica Internacional, a través de su servicio SOFA, de
referencia para la IAU y el IERS, con resultados numéricos impresos «para comparación».

## Datos (§5) y método

- **Datos:** 2007 April 05, 12h 00m 00s.0 UTC; xp = +0″,0349282; yp = +0″,4833163; UT1−UTC = −0,072073685 s;
  dψ1980 = −0″,0550655; dε1980 = −0″,0063580.
- **Test:** `tests/test_aero_validacion_oficial_sofa.py`. Llama a la entrada pública
  `problems.orientacion_tierra_iau1980(date=..., ut1_minus_utc=..., xp=..., yp=..., dpsi=..., deps=...)`.
  El test solo transcribe; el motor calcula TAI−UTC desde su tabla, TT, UT1, P, N, NPB, EE, GMST, GAST y W.
- **Fecha:** se transcribe en formato ISO (`2007-04-05 12:00:00`). Es el mismo dato en otro formato.
- **Tolerancia:** una unidad del último dígito impreso.

## Casos

| Magnitud | Cifras oficiales | Coinciden |
|---|---:|---:|
| TT = 2454195,5 + 0,500754444444444 | 1 | 1 |
| UT1 = 2454195,5 + 0,499999165813831 | 1 | 1 |
| GST = 13°,412402380740 = 00h 53m 38s,976571378 | 4 (grados, h, min, s) | 4 |
| Matriz NPB (equinoccio) | 9 | 9 |
| Celeste → terrestre sin movimiento del polo | 9 | 9 |
| Celeste → terrestre con movimiento del polo | 9 | 9 |
| **Total** | **33** | **33** |

El motor da C2T[3][3] = 0,99999974575405752…; con 15 decimales redondea a la cifra impresa, …058.

## Excluido

| Apartado | Motivo |
|---|---|
| §5.3-§5.6 | IAU 2000A y 2006/2000A (CIO y equinoccio): el motor no implementa esos modelos, así que quedan fuera del alcance declarado |

## Motor

`orbital/earth_attitude.py` implementa:
- la tabla de segundos intercalares del IERS (1972-2017, válida hasta 2028; fuera da UNSUPPORTED);
- la precesión IAU 1976;
- la nutación IAU 1980 **completa (106 términos)**;
- la oblicuidad IAU 1980;
- EE IAU 1994 y GMST IAU 1982;
- el movimiento del polo IERS 1996.

Los coeficientes y algoritmos se transcriben de ERFA (derivado BSD de SOFA): `nut80.c`, `obl80.c`, `prec76.c`,
`pmat76.c`, `numat.c`, `eqeq94.c`, `gmst82.c` y `dat.c`.

Segundos caminos dentro del motor:
- ortogonalidad de todas las matrices (1E-40);
- ζ, z, θ contra `astrometry.precess_equatorial` (1E-30);
- Δψ y Δε contra la serie de 63 términos de Meeus (0,01″);
- GMST contra la forma de Meeus (2E-8°: Meeus redondea sus coeficientes; en 2007 la diferencia es de 4,7E-9°).

## Evidencia independiente y mutaciones

`tests/test_aero_orientacion_tierra.py` comprueba:
- los 63 términos de la tabla de Meeus, transcrita aparte, están idénticos entre los 106. Meeus omite coeficientes menores de 0,0003″;
- los 43 términos omitidos son ≤ 0,0003″;
- la precesión de estrellas contra `astrometry`;
- la fecha juliana contra Meeus;
- las fronteras de la tabla de segundos intercalares;
- el ritmo sidéreo;
- dominio y fallo cerrado.

**Mutaciones:** 12/12 mueren (coeficientes de la serie, GMST, EE, orden del polo, tabla de saltos, signo de N y vigencia de la tabla).

No se usó `pyerfa` como oráculo: su instalación en este entorno no estaba permitida.

## Qué no prueba

- No se validan IAU 2000/2006, que no están implementados.
- **Precesión de estrellas (TV-13) y GMST en otros instantes:** son las entradas públicas `precesion` y `gmst_deg`.
  Están ligadas a esta cadena por comprobaciones internas, pero ese ejemplo oficial no las ejercita directamente.
- **Ángulos aparentes (TV-17):** siguen usando la nutación de 63 términos.
