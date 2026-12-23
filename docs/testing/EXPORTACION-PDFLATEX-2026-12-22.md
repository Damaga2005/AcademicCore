# Exportación a PDF con pdflatex — comprobación del 2026-12-22

**Estado:** defecto abierto, sin arreglar. Responde a `NX-4` de
`docs/roadmap/PENDIENTES_MOTOR_REDISENO_UI.md` (¿compila el informe con ∠, ₀ y ⁻? **No**).

**Entorno:** Linux, TeX Live 2023 (Debian), Python 3.13.18, PySide6 6.12.1.
Árbol: `main` en `58217d3`.

## Resultado

| Prueba | Resultado |
|---|---|
| `test_circuits_ci15_informe_ui.py`, `test_dl10_informe.py`, `test_circuits_ci4_cierre_ui.py` con `pdflatex` | 100 pasan, ninguno omitido |
| `circuitikz` de un circuito V-R-C, estilos `iec` y `ansi` | compila |
| Informe de Circuitos (LaTeX), 159 caracteres, uno por documento, en el enunciado | 76 no compilan |
| Informe de Digital (LaTeX), los mismos, en el nombre del diseño | 103 no compilan |

Los 159 caracteres son los no ASCII de las cadenas (sin docstrings) de
`domain/circuits/{circuits,control,tutor}` y `domain/digital`, más `∠ ₀ ⁻`.

Ejemplos en el informe de Circuitos:

- `Calcula V₁ con fase ∠30°` no compila (`Unicode character ₁ (U+2081) not set up for use with LaTeX`).
- `Resistencia ρ y τ = R·C` no compila (`ρ`, U+03C1).
- `V1 = 5 V, fase 30°, ñ áé ² µF Ω` compila.

## Caracteres que no compilan en el informe de Circuitos (76)

```
U+0304 U+0305 (combinantes)
Γ Λ Π Σ Φ δ ε ζ η ν ξ ρ σ τ χ ψ
ᵀ ᵏ ᵢ U+2002 ′ ″ ⁰ ⁴ ⁵ ⁶ ⁹ ⁺ ⁻ ⁿ ₀ ₁ ₂ ₃ ₄ ₅ ₉ ₊ ₋
ℓ ℚ ℛ ℜ ⇔ ∈ ∏ ∓ ∘ ∙ ∝ ∠ ∧ ∨ ∫ ≢ ≪ ≫ ≲ ⊕ ⊙ ⋅ ⌈ ⌉ ⌊ ⌋
─ └ ┘ ├ ■ □ ⚠ ✓ ✗
```

El informe de Digital falla en esos 76 y además en:

```
Δ Ω α β γ θ λ μ π φ ω ↔ ⇒ ∂ ∑ − √ ∞ ∥ ≈ ≠ ≡ ≤ ≥ ⊥ ✔ ✘
```

## Causa

`pdflatex` con `inputenc` exige declarar cada carácter de este tipo.

- Circuitos: `domain/circuits/circuits/salidas.py`, `_UNICODE_LATEX` declara solo una parte.
- Digital: `application/digital_informe.py`, el preámbulo LaTeX no declara ninguno.

## Arreglo propuesto (no aplicado)

Toca código de los laboratorios de Circuitos y Digital.

1. Una tabla común de declaraciones `\DeclareUnicodeCharacter` usada por los dos informes.
2. Un test de regresión que compile cada carácter de la tabla y los ejemplos de arriba.

## Cómo reproducirlo

Desde la raíz, con `pdflatex` instalado:

```bash
PYTHONPATH=src QT_QPA_PLATFORM=offscreen ACADEMICCORE_EXIGIR_EXTERNOS=pdflatex \
  python -m pytest tests/test_circuits_ci15_informe_ui.py tests/test_dl10_informe.py \
  tests/test_circuits_ci4_cierre_ui.py -q
```

```python
# PYTHONPATH=src python este_fichero.py
import pathlib, subprocess, tempfile
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.salidas import informe_practica, render_informe
from academic_core.domain.circuits.units import parse_quantity as q

c = Circuit("div")
c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
c.add(Component("R1", "R", q("4700 ohm"), {"1": "in", "2": "0"}, {}, {"x": 10, "y": 0}))
for texto in ("Calcula V₁ con fase ∠30°", "Resistencia ρ y τ = R·C"):
    with tempfile.TemporaryDirectory() as d:
        tex = render_informe(informe_practica(c, enunciado=texto), "latex")
        pathlib.Path(d, "a.tex").write_text(tex, encoding="utf-8")
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "a.tex"],
                           cwd=d, capture_output=True)
        print(repr(texto), "compila" if r.returncode == 0 else "NO compila")
```

## Lo que no está comprobado

- Cuántos de esos caracteres generan los motores por sí solos en un informe real.
- Combinaciones de caracteres, otros campos del informe y otros tipos de circuito.
- Otros motores (XeLaTeX, LuaLaTeX), MiKTeX o Windows.
- La exportación a PDF hecha con Qt, sin LaTeX.
