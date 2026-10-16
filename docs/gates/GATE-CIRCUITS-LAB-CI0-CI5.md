# Gate: CI-0 completo (formato) + CI-5 núcleo (SPICE)

Fecha: 2026-10-14 · Spec: `docs/labs/CIRCUITS_LAB.md` Anexo B.1, B.6, §21 (CI-5) · Código: `src/academic_core/domain/engineering/circuits/{schematic,spice}.py`

Dos entregas en una: se cierra el sexto entregable de CI-0 (formato `circuits/1`) y el núcleo de dominio de CI-5 (SPICE de subconjunto en las dos direcciones, verificado contra el `.cir`/`.out` real de CCE).

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| `circuits/1` lee y escribe (B.1) | ✔ | ida y vuelta + digests separados + schema mayor rechazado + `\r\n` |
| SPICE ⊂ B.6 lee | ✔ | R/C/L/V/I/E/G/H/D/Q/M/J, DC/AC/formas, `.MODEL`, subcircuitos, análisis como dato |
| SPICE genera canónico | ✔ | determinista ordenado; viaje redondo |
| Seguridad `.INCLUDE` | ✔ | siempre rechazado con motivo |
| Oráculo real PSpice | ✔ | Circuito 2: 8 nudos + 4 corrientes cuadra con el `.out` |
| CI-0 6 de 6 | ✔ | nada pendiente salvo UI posterior |

**11 pruebas** en `tests/test_circuits_spice.py` (el oráculo se salta sin el fichero local).

## 2. Decisiones y trampas cazadas

1. **Signo I/G/F en la frontera SPICE→canónico** (la caza gorda): SPICE mete Is por el + y saca G/F por el +; el canónico entrega en el +. Sin negar, V(1) sale +14.25 en vez de −4.25. Se niega al importar y se deshace al exportar; E/H son tensiones y no se tocan. Verificado contra el `.out`, no contra la intuición (que decía lo contrario tres veces).
2. **VHELP y refs libres**: SPICE admite cualquier ref; el canónico exige LETRA+dígitos. Se renombra con tabla (VHELP→V9200) y los `control_ref` se reescriben después del pase.
3. **`4K7` infijo y `M` de mili**: el parser es sensible a caja donde importa (m/M) y la K no es kelvin aquí. `1F` es femto en SPICE: el generador emite pelado (`1`) con prefijo vacío.
4. **Nudo 10 sin misterio**: cuelga de R5 pero lo cortocircuita VHELP (0 V); PSpice da 0.0 y el MNA también. Casi se archiva como errata.
5. **`.out` como oráculo, no como entrada**: el fichero de resultados solo se lee en tests, nunca en el parser.

## 3. Límites honestos

1. **Sin lienzo**: posiciones opcionales (auto-coloca CI-4); el formato viaja sin UI.
2. **Sin `.PARAM` evaluado ni ruido/transitorio ejecutado**: se leen como dato; ejecutar es de `sim/` (CI-6).
3. **Sin ngspice empaquetado** (D6): el oráculo aquí es el `.out` archivado.
