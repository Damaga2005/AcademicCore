# Laboratorios: especificaciones de diseño

Especificaciones de los laboratorios de la aplicación. Son **documentos de
diseño**, no código: describen qué resuelve cada calculadora, qué pasos muestra,
cómo se verifica cada resultado y en qué fases se entrega. La implementación
vive en `src/academic_core/domain/engineering/`.

| Documento | Laboratorio | Estado de la implementación |
|---|---|---|
| `MATH_LAB.md` | Matemáticas (20 bloques temáticos, 121 calculadoras) | **Implementado y auditado**: 121 operaciones activas, certificación M-06 (Càlcul Vectorial UPC) al 100%, EDOs, Laplace, Fourier, Z, EDPs 2D, Espacios de Hilbert $L^2$ y Trayectorias Ortogonales. |
| `CIRCUITS_LAB.md` | Circuitos y dispositivos electrónicos | **En implementación activa**: fases CI-0, CI-1 y CI-2 (DC, AC fasorial, transitorios, diodos a tramos, amplificadores operacionales, Bode y MNA). |
| `SIGNALS_LAB.md` | Señales y sistemas | **Implementado y auditado al 100%**: motor matemático puro en 22 módulos de dominio (`signals/`), servicio `SignalsService`, UI interactiva `SignalsLabPanel` (5 pestañas), 91 tests automatizados superados al 100% (cobertura total de los 40 casos `ES-01` a `ES-40`), STFT, multirate, cuantización, DTMF, estimador Welch PSD y calculadoras C1-C25. |
| `DIGITAL_DESIGN_LAB.md` | Diseño digital y álgebra de Boole | **Especificación aprobada**: simulación de puertas lógicas, minimización Booleana paso a paso (Karnaugh, Quine-McCluskey), lógica secuencial y FSMs. |
| `AEROSPACE_LAB.md` | Aeroespacial y telecomunicación espacial | **Especificación de diseño**: mecánica orbital (Kepler, Hohmann, perturbaciones $J_2$), balance de enlace y satcom. |
| `PHYSICS_LAB.md` | Física clásica, moderna y de la ingeniería | **Especificación de diseño**: cinemática, dinámica, oscilaciones y ondas, termodinámica, electromagnetismo, óptica y fundamentos cuánticos. Integrado con `units.py` y `mathlab`. |

## Cómo se relacionan

Las especificaciones se cruzan entre sí a propósito, y el reparto está escrito
en `MATH_LAB.md` §16 («qué va dónde»). La regla que lo gobierna:

> **El laboratorio de matemáticas ofrece la capa matemática genérica; los demás
> laboratorios no aportan modelos a cambio.** La dependencia va
> `digital → math`, `signals → math`, `circuits → math`, `physics → math`. Nunca al revés.

Para que eso no se rompa, el motor de matemáticas expone el contrato estable de
`MATH_LAB.md` §5.9 (`mathlab.contract.calcular`) y acepta que otro laboratorio
registre su motor como **plug-in de verificación**. La puerta de arquitectura
está en `tests/test_mathlab_arch.py`: si un módulo de `mathlab` llegara a
importar `dsp`, `ac`, `rf` o cualquier otro laboratorio, la prueba falla.

## Dos reglas que atraviesan todas las especificaciones

1. **Nada se muestra como correcto sin un segundo camino independiente**
   (`MATH_LAB.md` §5.3). Un resultado que no se puede comprobar lleva un sello
   `⚠ Solo numérico`, y uno que se contradice lleva `✘ Discrepa`.
2. **La honestidad por encima de la respuesta** (§5.4). Si el motor no sabe
   resolver algo de forma exacta, lo dice y ofrece el valor numérico con su
   error acotado. Nunca redondea un resultado a una fracción «exacta» que no
   sale del cálculo.

## Fases

El orden de entrega de cada laboratorio está en su propio §10. El de matemáticas
es el único con una fase terminada, y su documento de estado es
[`docs/architecture/MATH_LAB_ML0.md`](../architecture/MATH_LAB_ML0.md), que
incluye también la lista explícita de lo que **no** existe todavía.

## Catálogo maestro de cobertura

La cobertura de este laboratorio se audita también en `docs/labs/COVERAGE_CATALOG.md`. Ese catálogo fija el contrato común de familia temática, estados y criterio de completitud; documentar una capacidad no implica que esté implementada.
