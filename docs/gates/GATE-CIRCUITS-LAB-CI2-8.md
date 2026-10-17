# Gate: CI-2 ola 8 — Equivalente simbólico serie/paralelo (formato «//»)

Fecha: 2026-10-16 · Spec: `docs/labs/CIRCUITS_LAB.md` §4.11 (cálculo simbólico y
formato de expresiones) y §4.12 (segundo camino independiente) · Código:
`src/academic_core/domain/engineering/circuits/simbolico.py`, `application/engineering.py`
(`equivalente_simbolico`) y `ui/engineering.py` (el diálogo «Thévenin/Norton…»).

Octava ola de CI-2, primera tajada de §4.11: los exámenes piden **expresiones**
(`R_th = R1//R2+R3`), no solo números. Aquí no hay un CAS completo: se reduce una
red pasiva de dos terminales con las dos reglas (serie y paralelo) y se escribe el
resultado en el formato estilo UPC.

## 1. Veredicto

| Criterio | Estado | Cómo se comprueba |
|---|---|---|
| Serie y paralelo, con formato `//` | ✔ | `R1+R2`, `R1//R2`, `R1//R2+R3` (precedencia: ∥ liga más que +) |
| Valores simbólicos y numéricos mezclados | ✔ | `R1+'3 kΩ'`; el símbolo lo fija la aplicación (`ref → ref`) |
| Fuentes anuladas (Thévenin) | ✔ | tensión a corto (funde nudos), corriente a abierto (se va) |
| Segundo camino **independiente** | ✔ | el mismo valor, con datos sembrados, sale de `analyze_thevenin` (fuente de prueba + MNA), que no usa estas reglas; comparación **exacta** |
| Doble vista (§4.11) | ✔ | expresión simbólica + valor numérico con unidades (`R1//R2+R3 = 2500 Ω`) |
| Lo no reducible se declara | ✔ | un puente de 5 resistencias ⇒ `UNSUPPORTED`, sin aproximar |
| Tope declarado | ✔ | > 12 símbolos ⇒ `LIMIT_EXCEEDED`; 12 entran |
| Pasos con su regla | ✔ | cada paso dice «paralelo»/«serie» y la red resultante |
| En la UI, sin ver el dominio | ✔ | `_filas_simbolicas(sim)`; el panel recibe `SimbolicoView` (cadenas) |

**Pruebas**: 20 en `tests/test_circuits_simbolico.py` —las dos reglas y la poda de
ramas colgando, el ejemplo del spec, la precedencia al renderizar, el corto de la
fuente de tensión y el abierto de la de corriente, el corto entre terminales
(`0`), el puente declarado, el circuito abierto, un tipo fuera de alcance, el tope
de símbolos, los terminales inválidos, la coincidencia **exacta** con el motor de
Thévenin en tres topologías, los pasos, el álgebra mínima (`evalua`/`simbolos_de`),
el servicio y la vista en el diálogo—. Sin regresiones en el lote del área.

## 2. Decisiones

1. **Se reduce, no se resuelve.** Un CAS multivariable completo (MNA simbólico con
   fuentes dependientes, `H(s)`) es grande; la reducción serie/paralelo cubre el
   caso que más piden los exámenes (`R_th = R1//R2+R3`) y produce expresiones
   limpias. Lo que no es serie/paralelo (un puente) **se declara**, no se aproxima.
2. **El segundo camino es el motor de Thévenin, no estas reglas.** Con los datos
   numéricos sembrados, el mismo valor sale de `analyze_thevenin` (fuente de prueba
   + MNA). Si no coincide, el informe lo dice (la lección de CI-0: un banco que se
   comprueba con el mismo código no comprueba nada).
3. **El álgebra es mínima y local.** `Valor`/`Serie`/`Paralelo` con su precedencia
   y su evaluación exacta (`Fraction`) bastan para estas dos reglas; no se toca
   `symbolic/expr.py` (su `normal`/`solve` son de una sola variable y no hacen
   falta aquí).
4. **Datos de prueba enteros.** El circuito de comprobación pasa por `Decimal`
   (`Quantity`); con enteros no redondea, así que la comparación con el motor
   exacto es **exacta** y no «casi».
5. **El símbolo es el `ref` del componente.** En la aplicación, cada R se nombra
   con su propio `ref`, de modo que la expresión habla el idioma del circuito
   (`R1//R2+R3`) y el valor numérico real se da al lado (doble vista).
6. **La vista no ve el árbol.** `equivalente_simbolico` devuelve `SimbolicoView`
   (cadenas) y el diálogo lo pinta; el mismo patrón que `OnePortView`.

## 3. Límites que quedan

- **Solo serie/paralelo.** Un puente u otra topología no reducible se declara
  `UNSUPPORTED`; no se inventa una expresión.
- **Sin fuentes dependientes.** El token cubre R, V e I; E/G/H/F/O/T quedan fuera
  (para `Av0 = −gm·RD/(1+gm·RS1)` hace falta el MNA simbólico).
- **Sin `s`.** R, L y C se tratan como en DC (solo R); el constructor transformado
  de Laplace (`H(s)`, §4.12) y la tabla/antitransformada siguen pendientes.

## Erratas (auditoría 2026-10-17)

- La comparación con `analyze_thevenin` no es exacta: `simbolico._coincide` acepta una diferencia relativa ≤ 10⁻¹² (`TOLERANCIA`), porque el motor pasa por `Decimal`. Es lo que ya dice el gate CI2-9 §2.5.
