# redes/ · CA_EXTRA

Vacío a propósito: ningún caso de esta colección es una topología de circuito que se resuelva por MNA.

- Los casos de PLL son lazos de control (sintetizadores con divisores y mezcladores, o el lazo de segundo orden de `calc_pll`), que el motor resuelve con calculadoras, no con un netlist.
- Los casos de convertidores son especificaciones de diseño (bits, referencia, muestreo, reloj).
- El caso de estabilidad es un diseño de compensación de la realimentación.
- Los casos de ruido quedaron excluidos por no tener respuesta oficial.

Si en el futuro se cataloga un caso con esquemático, su netlist SPICE (`[engcircuit/8.0]`) irá aquí como `<id>.net` y el CATALOGO.md lo referenciará.
