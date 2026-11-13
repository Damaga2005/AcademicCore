# Gate: CI-7 ola 25 — suma vectorial en cualquier lazo (§8.9.1)

Fecha: 2026-11-13 · Rama `claude/modest-faraday-mpfdtw` · Spec §8.9.1 («diagrama fasorial:
fasores, suma vectorial, triángulo de potencias») · Gate previo `GATE-CIRCUITS-LAB-CI7-23.md`
(la suma vectorial solo se dibujaba si el circuito era un solo lazo).

## 1. Veredicto

**Hecha la suma vectorial con cualquier topología. CI-7 sigue sin cierre formal.**

- `circuits/fasorial.lazos_fundamentales`: un árbol generador (por anchura) de las redes y una
  cuerda por lazo dan la base de lazos fundamentales. Cada lazo es una lista ordenada de
  `(rama, signo)`, con el signo de la caída en el sentido del recorrido. Si el lazo tiene una
  fuente de tensión, se recorre de modo que la fuente vaya la última y de − a +.
- `Diagrama.lazos`: para cada lazo da:
  - las caídas acumuladas punta con cola;
  - el **cierre**, que es la caída del último elemento cambiada de signo (si el lazo tiene una
    fuente, es el fasor de esa fuente);
  - el **residuo** de KVL, `max(|Re Σ|, |Im Σ|)`, calculado sobre los fasores del motor.
- Ramas que entran: todos los componentes de dos pines, incluidas las fuentes controladas E/G/H/F,
  que aquí tienen dos pines porque el control va en los parámetros; y cada **devanado** de un
  transformador ideal (`T1:1` = pines 1→2, `T1:2` = pines 3→4, el convenio del motor).
- El resto (Q, M, J, O, Z) queda fuera de la base y se avisa. Si un lazo no se puede dibujar
  porque el motor no da la tensión de una de sus ramas, también se avisa: no se omite en
  silencio.
- Vista: selector «Lazo» en `ui/fasorial.py`, con la suma de caídas, el cierre y el residuo en
  el texto.

**Defecto de la ola 23 corregido.** El transformador quedaba fuera de fasores y potencias, así que
Tellegen (`Σ S = 0`) no podía cumplirse en un circuito con transformador. Ahora entra por
devanados y hay prueba de regresión (Tellegen < 1e-35, y la potencia de los dos devanados suma 0).

## 2. Evidencia

`tests/test_circuits_ci7_ola25_lazos.py`: **27** pruebas. Además, las 13 de la ola 23 siguen
pasando.

| Qué | Oráculo |
|---|---|
| base en 12 grafos aleatorios (sin motor) | nº de lazos = ramas − redes + componentes; cada lazo, camino cerrado siguiendo pines; cada cuerda en un solo lazo; la fuente, última y de − a + |
| ramas en paralelo, árbol, elemento de 3 pines | casos construidos |
| dos mallas a 2 kHz | análisis de mallas con `mpmath` (60 cifras): cada caída acumulada y el cierre a 1e-35 |
| un solo lazo | coincide con la `cadena` de la ola 23 |
| 6 redes RLC aleatorias | residuo < 1e-30 en cada lazo |
| transformador, E y operacional | Tellegen < 1e-35; ΣS de los devanados = 0; O1 avisado |
| KVL rota a propósito (mock: +j·0,001 V en C1) | el residuo vale 0,001 en el lazo que pasa por C1 y 0 en el otro |

Las redes aleatorias que el motor no resolviera se saltarían con su motivo. En esta ejecución no
se saltó ninguna.

Mutaciones a mano: **17**, ejecutadas con `-B` y sin `__pycache__` (ver el gate 24).
- Detectadas a la primera: 14.
- Dos sobrevivieron porque KVL siempre se cumple: el residuo con solo la parte real y el cierre
  dibujado como el final de la cadena. Las detecta la prueba de KVL rota.
- La tercera es **equivalente**: el guarda del índice del selector. Con lazos el selector nunca
  está vacío, así que el índice −1 no se alcanza.

## 3. Lo que queda abierto

- La base es **una** de las posibles (depende del orden de los componentes). No se ofrece elegir
  un lazo arbitrario fuera de ella.
- Elementos de más de dos terminales no transformadores (Q, M, J, O, Z): fuera de los lazos.
- **Enlazar el diagrama con el esquema** (§6.6.5): hecho después, en la ola 28 (`-28.md`).
- CI de GitHub: ver el gate 24 (las ejecuciones acaban sin arrancar).

## Suite completa (2026-11-13, local, no CI)

Después de las olas 24 a 28: **18 959 pasan, 0 fallos**, 148 saltadas, 1 xfail, sin `slow`, `perf`
ni `external` (detalle en `docs/testing/TEST-SUITE.md`).
