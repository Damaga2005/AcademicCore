# Gate: CI-7 ola 10 — el espectro (el analizador de espectro)

Fecha: 2026-10-20 · Spec: `docs/labs/CIRCUITS_LAB.md` §17.5 («espectro») ·
Código: `src/academic_core/domain/engineering/circuits/simulacion.py`,
`src/academic_core/ui/spectrum.py` (nuevo), `src/academic_core/ui/simulation.py`
· Pruebas: `tests/test_circuits_ci7_espectro.py` (7).

## 1. Veredicto

| Criterio | Estado | Evidencia |
|---|---|---|
| El espectro de una onda | ✅ | `circuits.simulacion.espectro_de_onda` + `ui/spectrum.py` ✅ |
| Reutiliza el motor del `mathlab` | ✅ | `mathlab.senales.dft` ✅ (que ya trae su comprobación con Parseval ✅) |
| Conectado a la simulación | ✅ | la página lo calcula a partir de la forma de onda de la corrida ✅ |
| Las frecuencias son **exactas** | ✅ | salen del muestreo ✅ (Decimal ✅) |
| Las magnitudes son **numéricas** | ✅ | declarado ✅ (las exponenciales de la DFT no son algebraicas ✗) |

## 2. El oráculo es la física

El espectro de una senoide de frecuencia `f` tiene su máximo en `f` ✅, y la
frecuencia de muestreo fija la resolución ✅ — comprobado con tres casos ✅:
la senoide pura ✅, la de una señal de 256 muestras ✅ y la de 512 (decimada ✅).

Un **fallo mío** que la prueba cazó: al decimar, el paso de muestreo cambia ✅
y con él la frecuencia efectiva ✅, pero yo seguía usando la original ✗ — las
frecuencias del espectro salían multiplicadas por el factor de decimación ✗.
Corregido ✅ (y ahora hay una prueba que lo fija ✅).

## 3. Lo declarado

- Las **magnitudes** vienen de una DFT en coma flotante ✅: el espectro es
  inherentemente numérico ✅ y se dice ✅ (el resto del dominio es exacto ✅).
- Si las muestras superan el tope (256 ✅) se **deciman** ✅ y se dice ✅: la
  resolución baja ✅ pero el espectro se ve ✅.
- La decimación **aliasea** lo que queda por encima de la nueva frecuencia de
  Nyquist ✅ — es la física del muestreo ✅, no un fallo ✅ (el test lo
  comprueba ✅ eligiendo una frecuencia que no se aliase ✅).

## 4. Lo que queda de CI-7

- Los instrumentos: **generador** y **trazador** ✅.
- Los gráficos: **parámetros S** ✅ y el **diagrama de ojo** ✅ (el diagrama
  polo-cero ✅ y el lugar de raíces ✅ ya los tiene la página de control ✅, con
  su propio lienzo ✅).
- Las **asíntotas superpuestas** del Bode ✅ (las tiene que dar el servicio ✅).

## 5. Conteo

| Suite | Pruebas |
|---|---|
| `tests/test_circuits_ci7_espectro.py` (nuevo) | 7 |
| `tests/ -k circuits` | 1384 |
