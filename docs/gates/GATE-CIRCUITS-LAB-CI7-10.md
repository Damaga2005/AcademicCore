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

## 6. Corrección (auditoría 2026-10-23)

El §3 de esta puerta era **falso**: que la decimación aliasee **es** un fallo
del instrumento, no «la física del muestreo». La simulación ya está muestreada
sin aliasing; era el diezmado posterior, sin filtro, el que plegaba las
componentes altas. Medido antes de corregir:

| Entrada | Pico que se mostraba |
|---|---|
| senoide de 3 kHz, `fs = 8 kHz`, 2560 muestras | **200 Hz** (falso) |
| senoide de 900 Hz, `fs = 10 kHz`, 4000 muestras | **275 Hz** (falso) |
| misma senoide de amplitud 1, N = 64 / N = 256 | 30,1 dB / 42,1 dB |

La prueba de esta ola elegía a propósito una frecuencia que no se plegara, así
que no podía verlo.

Corregido en `circuits/simulacion.py::espectro_de_onda`:

- Antes de diezmar, un **filtro antialiasing** FIR (sinc con ventana Blackman,
  ≈ 74 dB de rechazo, corte en `0,4/paso` ciclos por muestra). Solo se
  muestra hasta `0,6` de la nueva Nyquist (`f_max`) y se informa de la
  fracción de potencia alterna que queda por encima (`potencia_fuera`).
- **Amplitud de pico de una cara** (`2·|X[k]|/N`), con su convención
  declarada (`CONVENCION_ESPECTRO`); solo se devuelve la mitad positiva, hasta
  Nyquist. Una frecuencia que no cae en un bin sale hasta 3,9 dB por debajo
  (ventana rectangular): está declarado, no corregido.
- Un **paso de muestreo no uniforme** se rechaza (`EntradaInvalida`) y la
  vista dice por qué no hay espectro, en vez de ocultarlo en silencio.

Pruebas: `tests/test_circuits_ci7_espectro.py` (19), con regresiones para los
tres casos de la tabla. Detalle en `GATE-CIRCUITS-LAB-AUDITORIA-2026-10-23.md`.
