# Oráculo real de CCE: «Circuito 2» (PSpice)

Material de la asignatura **Circuitos y Componentes Electrónicos (CCE)**, 1.º
curso, 1.er cuatrimestre, práctica 1.2 «Verificación del teorema de Tellegen».
Lo aportó el usuario el 2026-10-31 desde su carpeta
`OneDrive\...\1.º Cuatrimestre\CCE\PSPICE\`.

| Fichero | Qué es | SHA-256 (con fin de línea LF) |
|---|---|---|
| `Circuito 2.cir` | el netlist de la práctica, tal cual | `004a7f02dc1bceafcce835626dda6e09c0ea6b83e85ba2644e9f674a92da371d` |
| `Circuito 2.out` | la salida de **PSpice Lite (October 2012)**, ejecutada el 12/11/23 17:48:12 | `9a1989126ff7b47662709c9f9ac22b55d70693263752b0c16d319b5612bea98a` |

Los originales tienen fin de línea CRLF; el repositorio los guarda en LF
(`.gitattributes`). El contenido es el mismo.

La tabla de Tellegen (tensión, corriente y potencia absorbida de los 12
elementos) sale del informe del usuario `PSPICE.pdf`, página 1, §1.2.1. El
PDF **no** está en el repositorio (es el informe personal del usuario); la
tabla está copiada, con esa cita, en
`tests/test_circuits_spice.py::INFORME_TELLEGEN`.

Qué demuestra: que el laboratorio reproduce **este** circuito (resistencias,
fuente de corriente, `H` y `G`) como PSpice. No demuestra nada sobre otros
circuitos ni sobre otros temas de la asignatura.
