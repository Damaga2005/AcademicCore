# Gate: CI-7 ola 13 — los tres instrumentos que faltaban

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (los instrumentos:
osciloscopio ✓, **generador** ✓, multímetro ✓, **analizador de espectro** ✓,
**trazador** ✓) · Código: `src/academic_core/ui/plot.py`,
`src/academic_core/ui/generador.py` (nuevo), `src/academic_core/ui/smith.py`,
`src/academic_core/domain/engineering/circuits/smith.py`,
`src/academic_core/ui/simulation.py`, `src/academic_core/ui/engineering.py` ·
Pruebas: `tests/test_circuits_ci7_instrumentos.py` (10).

## 1. Veredicto

| Instrumento | Estado | Qué se hizo |
|---|---|---|
| La **lectura bajo el cursor** (antes llamada aquí «trazador de curvas»; el trazador del §8.10 sigue sin hacer, ver la auditoría 2026-10-23) | ✅ | la lectura bajo el cursor, en el **núcleo** (`PlotWidget.valor_en` ✓) con interpolación lineal ✓ y su texto visible en todos los gráficos ✓ |
| La **carta de Smith en Y** | ✅ | `circuits.smith.gamma_admisible` ✓, con el criterio **certificado** de `rf.smith.y_to_gamma` ✓, y el botón ofrece Z o Y ✓ |
| El **generador** de señales | ✅ | `ui/generador.py` ✓ sobre el generador **certificado** (`lab.stimulus.function_generator` ✓): senoide ✓, pulso ✓, cuadrada ✓ y continua ✓, con amplitud ✓, frecuencia ✓, desfase ✓ y ciclo de trabajo ✓ |

## 2. Los tres reutilizan motores que ya existían

- El **trazador** es geometría sobre las curvas que el núcleo ya tiene ✓.
- La **carta en Y** es el motor de RF (`rf.smith.y_to_gamma` ✓) aplicado a la
  admitancia normalizada ✓ — con **su** criterio ✓ (el de sus pruebas
  certificadas ✓), no con uno inventado aquí ✓.
- El **generador** es la vista de `lab.stimulus.function_generator` ✓: la
  forma de onda y sus parámetros se **preguntan** ✓ y el motor decide ✓ (si no
  se puede —un triangular ✓, un ruido ✓— se dice ✓, no se inventa ✓).

## 3. Lo declarado

- El generador **certificado** no sabe triangular ni ruido ✓: el panel no los
  ofrece ✓ y lo dice ✓.
- El pulso necesita el **ciclo de trabajo** ✓ (el motor lo exige ✓) → por eso
  el panel lo pregunta ✓.

## 4. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_instrumentos.py` (nuevo) | 10 |
| `tests/ -k circuits` | 1406 |

## 5. Corrección (auditoría 2026-10-23)

Lo que la tabla del §1 llamaba «trazador de curvas» es la **lectura del valor
bajo el cursor** (`PlotWidget.valor_en`, interpolación lineal sobre una curva
ya calculada). El trazador de curvas del §8.10 es otra cosa: un instrumento
que barre un dispositivo y dibuja sus características (`Id-Vds`, `Ic-Vce`, I-V)
con rango y límite de potencia. **No está hecho**, y `GATE-CIRCUITS-LAB-CI7-CIERRE.md`
lo cuenta ahora como pendiente.
