# Informe CI-9 · UVigo DE I (Miguel Ángel Domínguez)

## Recuento

| Concepto | N.º | Casos |
|---|---|---|
| Casos intentados | 5 | 4 ejercicios de examen + 1 ejemplo de la guía |
| En alcance (con enunciado y respuesta oficial) | 4 | UVIGO-DE-01, 02, 03, 04 |
| **Coincide** | **4** | UVIGO-DE-01, 02, 03, 04 |
| Discrepa | 0 | — |
| Parcial | 0 | — |
| No soportado | 0 | — (UVIGO-DE-02 lo era hasta el 2026-12-10) |
| Excluido | 1 | UVIGO-DE-05 (guía sin ejercicio numérico) |

Solo los cuatro casos «coincide» cuentan como resueltos; el conjunto valida esos
ejercicios y no el motor en general.

## Resultados

| Caso | Magnitud | Oficial | Motor | Desviación |
|---|---|---|---|---|
| UVIGO-DE-01 | ID (NMOS) | 57,29519 mA | 57,295269058 mA | 1,4·10⁻⁶ |
| UVIGO-DE-03 | VDS (P-JFET) | −4,50353 V | −4,503474396 V | 1,2·10⁻⁵ |
| UVIGO-DE-04 | VA (dos JFET) | −2,35 V | −2,35 V | 0 |
| UVIGO-DE-02 | I | 16 mA | 16 mA | 0 |
| UVIGO-DE-02 | UEmin | 23,6035 V | 23,60352 V | 8·10⁻⁷ |
| UVIGO-DE-02 | UEmax (limita P_J) | 39,9035 V | 39,90352 V | 5·10⁻⁷ |

Las desviaciones vienen del redondeo de las respuestas oficiales (6 cifras); la
tolerancia declarada es 1·10⁻⁴ en los casos 01 y 03, 1·10⁻⁹ en el 04 y 1·10⁻⁵ en el 02.

Desde el 2026-12-10 los cuatro tienen prueba de regla 11 con su id: `tests/test_circuits_uvigo_de_oficial.py`. El 01, el 03 y el 04 pasan por `solve_nonlinear_dc`; la VDS del 03 la da `sim_op.dispositivos`, no una resta en el test. El 02 pasa por `calc_jfet_fuente_corriente`.

## Qué queda pendiente

- **UVIGO-DE-02**: resuelto el 2026-12-10 con la calculadora
  `calc_jfet_fuente_corriente`. Da el rango de cumplimiento: `UEmin` por saturación y `UEmax` por
  V_DS,max o la potencia del JFET, y comprueba las potencias de R1 y D1. Su segundo camino resuelve la
  malla serie con el JFET completo, óhmica incluida.
  - Sigue sin existir un solver no lineal general que combine el JFET con el diodo por tramos:
    `solve_piecewise` no admite el JFET. La calculadora cubre solo esta topología serie.
- La guía `12_DE_uvigo_tema4.pdf` no aporta casos: es teoría y un ejemplo
  simbólico de filtrado, sin respuesta numérica oficial.

## Cómo se comprobó

Comandos dirigidos únicamente (no se ejecutó la suite completa), con
`PYTHONPATH=src`, construyendo cada circuito con `Circuit`/`Component` y
llamando a `academic_core.domain.circuits.mna.solve_nonlinear_dc`; el detalle de
cada llamada y de los parámetros de modelo usados está en `CATALOGO.md`.
