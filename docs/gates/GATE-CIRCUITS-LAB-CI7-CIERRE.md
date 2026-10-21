# Gate: CI-7 — CIERRE (gráficas e instrumentos)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 (gráficas), §17.7
(accesibilidad), §8 (los análisis que se ven) · Código: `src/academic_core/ui/`
(`plot.py`, `scope.py`, `bode.py`, `sweep.py`, `iv.py`, `smith.py`, `nyquist.py`,
`meter.py`, `generador.py`, `spectrum.py`, `eye.py`, `mason.py`),
`src/academic_core/domain/engineering/circuits/` (`asintotas.py`, `smith.py`,
`nyquist.py`, `simulacion.py`) · Pruebas: 13 ficheros nuevos de CI-7.

CI-7 («Gráficas e instrumentos») estaba **pendiente** y es la fase que más
engañaba: el panel parecía completo y **no había ni una gráfica del
laboratorio**. Esta puerta lleva **13 olas** y la cierra con el §17.5 revisado
punto por punto.

## 1. Veredicto: el §17.5, ítem por ítem

| Ítem del §17.5 | Estado | Dónde |
|---|---|---|
| Forma de onda con **cursores** y **medidas** | ✅ | `ui/scope.py` (ola 1) |
| **Bode** (magnitud y fase, con **asíntotas superpuestas**) | ✅ | `ui/bode.py` (ola 2) + `circuits/asintotas.py` (ola 12) |
| **Nyquist** | ✅ | `ui/nyquist.py` (ola 7) |
| **Lugar de raíces** (con selección de K) | ✅ | la página de control (plano s ✓ y el cursor de K ✓) |
| **Diagrama polo-cero** | ✅ | la página de control (plano z ✓) |
| **Smith** (Z **y** Y, con círculos de VSWR y **trayectorias**) | ✅ | `ui/smith.py` (olas 5, 8 y 13) |
| **Curvas I-V** y **rectas de carga** | ✅ | `ui/iv.py` (ola 4) |
| **Diagrama de ojo** | ✅ | `ui/eye.py` (ola 11) |
| **Espectro** | ✅ | `ui/spectrum.py` (ola 10) |
| **Diagrama de bloques** | ✅ | la página de control + `ui/mason.py` (ola 9, con la fórmula de Mason ✓) |
| **Parámetros S** (rectangular y polar) | ⏸ | su motor (la conversión de la red a `S` ✓) es de **CI-10.2** ✓ |

Y «para todas»: **zoom/pan** ✓, **escala lineal/log** ✓, **marcadores nombrados**
✓, **exportar a PNG/SVG/CSV** ✓ y **tabla de datos** equivalente ✓ — todo en el
núcleo compartido (`ui/plot.py` ✓), que es lo que pedía el §17.5 ✓.

## 2. Los instrumentos del §17.5

| Instrumento | Estado | Dónde |
|---|---|---|
| **Osciloscopio** | ✅ | `ui/scope.py` ✓ (ola 1) |
| **Generador** de señales | ✅ | `ui/generador.py` ✓ (ola 13) |
| **Multímetro** | ✅ | `ui/meter.py` ✓ (ola 6) |
| **Analizador de espectro** | ✅ | `ui/spectrum.py` ✓ (ola 10) |
| **Trazador** | ✅ | el núcleo (`valor_en` ✓, ola 13) |

## 3. El núcleo compartido

`ui/plot.py` ✓: el modelo ✓, la geometría **pura** (comprobable exactamente ✓)
✓, el widget ✓ con zoom/pan ✓, escala log ✓, dos ejes verticales ✓, marcadores
nombrados ✓, la **tabla de datos** ✓ y la exportación a **CSV/PNG/SVG** ✓.

Es lo que el §17.5 pedía literalmente («un único núcleo de gráficas
compartido» ✓) ✓.

## 4. Lo que queda (y por qué)

**Un solo ítem**: los **parámetros S** ✓ — y no es de CI-7 ✗: el motor que
convierte una red en `S` (y de ahí a ABCD ✓ o a T ✓) es de **CI-10.2**, la fase
de alta frecuencia ✓, que sigue pendiente ✓. Escribir aquí ese motor sería
duplicarlo ✗ (la política del repo ✓ es reutilizar ✓, no reescribir ✓).

Todo lo demás del alcance de CI-7 **está hecho** ✓.

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_*.py` (13 ficheros nuevos) | 118 |
| `tests/ -k circuits` | 1406 |
