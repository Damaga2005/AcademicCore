# Diseño: un circuito, cuatro vistas enlazadas

**Fecha:** 2026-12-22. **Estado:** propuesta; no hay nada implementado.

## Problema

Circuito, ecuación diferencial, función de transferencia y respuesta temporal o en frecuencia
se estudian por separado. La app ya calcula varias, pero cada una como un resultado suelto:
no se ve que son el mismo objeto ni cómo cambia una al cambiar el circuito.

## Qué hace

1. **Un circuito y cuatro paneles:** esquema; ecuación diferencial y `H(s)`; polos en el plano s;
   respuesta al escalón y Bode.
2. **Un control por componente.** Al moverlo cambian los cuatro paneles.
3. **Enlaces:** al tocar un término (`R·C`, un polo, el pico del Bode) se resalta lo que le
   corresponde en los otros.
4. **Una frase con el porqué**, generada por reglas deterministas a partir de ζ y ω₀
   (por ejemplo: «ζ ha pasado de 0,5 a 1: ya no oscila»).

Los puntos 3 y 4 son los que la distinguen de un simulador.

## Primer corte

- Solo RLC serie, salida en el condensador, escalón de 1 V, reposo inicial.
- Sin editor de circuitos.
- Fuera: orden distinto de 2, fuentes dependientes, no lineales y otras topologías.

## Evidencia (2026-12-22)

`CircuitsService.resolver_ejercicio`, `main` en `1851db5`, Linux, 4 núcleos, Python 3.13.
Netlist: `V1 in 0 1` / `R1 in a R` / `L1 a out 10m` / `C1 out 0 1u`.

Con R = 100 Ω: `H(s) = 1/(10⁻⁸·s² + 10⁻⁴·s + 1)`,
`v_in = v_out + 10⁻⁴·v_out' + 10⁻⁸·v_out''`, `v_C(1 ms) = 1,00217 V`, y tabla de Bode.

Tiempo por petición, con R = 10, 20, 50, 100, 150, 199, 200, 201, 250, 300, 500, 1000 y 2000 Ω:

| Petición | Mediana | Máximo |
|---|---:|---:|
| `H(in,out)` | 3 ms | 11 ms |
| `EDO(in,out)` | 3 ms | 4 ms |
| `Bode(in,out)` | 40 ms | 74 ms |
| `x(C1, 1m)` | 255 ms | 380 ms |

**`x(C1, 1m)` falla en 4 de esos 13 valores:**

| R | Error |
|---|---|
| 10 Ω, 20 Ω | `InvarianteRota`: la fórmula se aparta del contraste numérico y no se muestra |
| 1000 Ω, 2000 Ω | `Overflow` de `decimal` |

`H`, `EDO` y `Bode` no dieron excepción en los 13. Solo se ha comprobado que responden, no que
cada valor sea correcto. No se ha investigado la causa de los fallos; es código del laboratorio
de Circuitos.

## Consecuencias para el diseño

- `H(s)`, polos, EDO y Bode pueden actualizarse mientras se mueve el control.
- El transitorio no: es lento para eso y falla en parte del rango. Opciones:
  (a) arreglarlo en Circuitos y recalcularlo al soltar el control;
  (b) en el primer corte, dibujar la curva con la solución cerrada de segundo orden en un módulo
  propio, **contrastada en tests contra el motor** en los valores donde este responde.
- Si una vista no se puede calcular o verificar, su panel lo dice; no conserva la curva anterior.

## Arquitectura

- Un módulo de dominio nuevo (parámetros, polos, ζ, ω₀, reglas de explicación) y un servicio de
  aplicación que use el resolutor sin modificarlo.
- El servicio actual devuelve texto. Para dibujar hacen falta datos estructurados: hay que
  comprobar si `resolver(...).valores` los da.
- Ningún cálculo en la interfaz.

## Criterios de aceptación del primer corte

1. En una rejilla declarada de R, L y C (sub, crítico y sobreamortiguado), `H(s)` coincide con la
   del motor, y los polos y la respuesta al escalón con un oráculo independiente.
2. ζ = 1 y sus vecinos, R muy pequeña y muy grande: resultado o aviso explícito.
3. Entradas no válidas (cero, negativas) se rechazan.
4. Actualización de `H`, polos y Bode por debajo de 100 ms, medida en el equipo de destino.
5. Regla 11: al menos un ejercicio oficial de RLC con solución, resuelto por el motor.

## Abierto

- Pantalla en QML o en widgets: acordarlo con quien esté haciendo la migración a QML.
- Extensión posterior a Señales y Control (la misma `H(s)` como sistema LTI).
