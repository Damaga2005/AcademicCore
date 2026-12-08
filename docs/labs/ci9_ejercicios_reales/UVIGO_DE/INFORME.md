# Informe CI-9 · UVigo DE I (Miguel Ángel Domínguez)

## Recuento

| Concepto | N.º | Casos |
|---|---|---|
| Casos intentados | 5 | 4 ejercicios de examen + 1 ejemplo de la guía |
| En alcance (con enunciado y respuesta oficial) | 4 | UVIGO-DE-01, 02, 03, 04 |
| **Coincide** | **3** | UVIGO-DE-01, UVIGO-DE-03, UVIGO-DE-04 |
| Discrepa | 0 | — |
| Parcial | 0 | — |
| No soportado | 1 | UVIGO-DE-02 |
| Excluido | 1 | UVIGO-DE-05 (guía sin ejercicio numérico) |

Solo los tres casos «coincide» cuentan como resueltos; el conjunto valida esos
ejercicios y no el motor en general.

## Resultados

| Caso | Magnitud | Oficial | Motor | Desviación |
|---|---|---|---|---|
| UVIGO-DE-01 | ID (NMOS) | 57,29519 mA | 57,295269058 mA | 1,4·10⁻⁶ |
| UVIGO-DE-03 | VDS (P-JFET) | −4,50353 V | −4,503474396 V | 1,2·10⁻⁵ |
| UVIGO-DE-04 | VA (dos JFET) | −2,35 V | −2,35 V | 0 |

Las desviaciones vienen del redondeo de las respuestas oficiales (6 cifras); la
tolerancia declarada es 1·10⁻⁴ en los casos 01 y 03 y 1·10⁻⁹ en el 04.

## Qué queda pendiente

- **UVIGO-DE-02** (JFET + diodo por tramos + rango de UE): falta un solver no
  lineal que combine el JFET con el diodo por tramos (`solve_nonlinear_dc` solo
  admite diodos Shockley; `solve_piecewise` no admite el JFET) y una calculadora
  de fuente de corriente con JFET que produzca el rango de cumplimiento
  (`UEmin` por saturación, `UEmax` por potencia del JFET y de R1/D1). El motor
  responde `ModeloInconsistente` al intentarlo.
- La guía `12_DE_uvigo_tema4.pdf` no aporta casos: es teoría y un ejemplo
  simbólico de filtrado, sin respuesta numérica oficial.

## Cómo se comprobó

Comandos dirigidos únicamente (no se ejecutó la suite completa), con
`PYTHONPATH=src`, construyendo cada circuito con `Circuit`/`Component` y
llamando a `academic_core.domain.circuits.mna.solve_nonlinear_dc`; el detalle de
cada llamada y de los parámetros de modelo usados está en `CATALOGO.md`.
