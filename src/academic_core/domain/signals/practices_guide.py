# SPDX-License-Identifier: MIT
"""Guiones de prácticas P0–P11 de SST (UPC 230913), verificador de dimensiones P0,
generación de código MATLAB/Python (Anexo F) e informe de práctica (SIGNALS_LAB.md §18, §27.5).

Regla D22: P3 y P8 carecen de material docente en el repositorio y quedan
explícitamente marcadas como ``RESERVADA`` (no se inventa contenido).
Regla D9: el laboratorio nunca ejecuta código arbitrario del alumno; genera
plantillas equivalentes en MATLAB (``nc_fitxer.m`` sin acentos) y Python.
"""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .errors import SignalsError, SignalsStatus, engine_entry


@dataclass(frozen=True)
class PracticeStep:
    """Un apartado numerado dentro de una práctica."""

    number: str
    section: str  # "estudio_previo" | "experimentacion" | "comprobacion"
    title: str
    objective: str
    recommended_tab: str
    matlab_snippet: str
    python_snippet: str


@dataclass(frozen=True)
class PracticeGuide:
    """Guión estructurado de una práctica P0..P11."""

    practice_id: str
    title: str
    status: str  # "DISPONIBLE" | "RESERVADA"
    summary: str
    prelab_questions: Tuple[str, ...]
    steps: Tuple[PracticeStep, ...]
    matlab_filename_stem: str


@dataclass(frozen=True)
class MatrixDimensionCheck:
    """Resultado del verificador de dimensiones de P0 (§18.3)."""

    expression: str
    op: str
    shape_a: Tuple[int, int]
    shape_b: Optional[Tuple[int, int]]
    valid: bool
    result_shape: Optional[Tuple[int, int]]
    reason: str


def sanitize_matlab_filename(initials: str, stem: str) -> str:
    """Aplica la nomenclatura de la guía UPC: ``nc_fitxer.m`` sin acentos ni diéresis."""
    raw = f"{initials.strip().lower()}_{stem.strip().lower()}"
    norm = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    clean = re.sub(r"[^a-z0-9]+", "_", norm).strip("_")
    if not clean or not clean[0].isalpha():
        clean = "xx_" + clean
    return f"{clean}.m"


@engine_entry
def verify_matlab_dimension_op(
    op: str,
    shape_a: Tuple[int, int],
    shape_b: Optional[Tuple[int, int]] = None,
    *,
    expression: str = "",
) -> MatrixDimensionCheck:
    """Verificador de dimensiones de MATLAB para P0 (§18.3).

    Soporta: ``+``, ``-``, ``*``, ``/``, ``\\``, ``.*``, ``./``, ``.^``, ``^``, ``'``, ``.'``.
    """
    if len(shape_a) != 2 or shape_a[0] <= 0 or shape_a[1] <= 0:
        raise SignalsError(SignalsStatus.INVALID, f"Dimensión A inválida: {shape_a}")
    r1, c1 = int(shape_a[0]), int(shape_a[1])
    expr = expression or (f"A {op} B" if shape_b else f"A{op}")

    if op in ("'", ".'"):
        return MatrixDimensionCheck(expr, op, (r1, c1), None, True, (c1, r1),
                                    f"Transpuesta válida: ({r1}×{c1}) → ({c1}×{r1}).")

    if shape_b is None:
        raise SignalsError(SignalsStatus.INVALID, f"El operador binario {op!r} requiere shape_b")
    if len(shape_b) != 2 or shape_b[0] <= 0 or shape_b[1] <= 0:
        raise SignalsError(SignalsStatus.INVALID, f"Dimensión B inválida: {shape_b}")
    r2, c2 = int(shape_b[0]), int(shape_b[1])

    if op in ("+", "-", ".*", "./", ".^"):
        if (r1, c1) == (r2, c2):
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, (r1, c1),
                                        f"Operación elemento a elemento válida: ambas son ({r1}×{c1}).")
        if (r1, c1) == (1, 1) or (r2, c2) == (1, 1):
            out = (max(r1, r2), max(c1, c2))
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, out,
                                        f"Escalar con matriz: resultado ({out[0]}×{out[1]}).")
        return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), False, None,
                                    f"Dimensiones incompatibles para '{op}': ({r1}×{c1}) vs ({r2}×{c2}).")

    if op == "*":
        if (r1, c1) == (1, 1) or (r2, c2) == (1, 1):
            out = (max(r1, r2), max(c1, c2))
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, out,
                                        f"Producto por escalar: resultado ({out[0]}×{out[1]}).")
        if c1 == r2:
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, (r1, c2),
                                        f"Producto matricial válido: columnas de A ({c1}) == filas de B ({r2}) → ({r1}×{c2}).")
        return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), False, None,
                                    f"Producto matricial imposible: columnas de A ({c1}) ≠ filas de B ({r2}).")

    if op == "/":
        if (r2, c2) == (1, 1):
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, (r1, c1),
                                        f"División por escalar válida: ({r1}×{c1}).")
        if c1 == c2:
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, (r1, r2),
                                        f"División derecha A/B válida (mismo nº de columnas {c1}) → ({r1}×{r2}).")
        return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), False, None,
                                    f"División derecha A/B incompatible: columnas A ({c1}) ≠ columnas B ({c2}).")

    if op == "\\":
        if (r1, c1) == (1, 1):
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, (r2, c2),
                                        f"División izquierda por escalar válida: ({r2}×{c2}).")
        if r1 == r2:
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, (c1, c2),
                                        f"División izquierda A\\B válida (mismo nº de filas {r1}) → ({c1}×{c2}).")
        return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), False, None,
                                    f"División izquierda A\\B incompatible: filas A ({r1}) ≠ filas B ({r2}).")

    if op == "^":
        if r1 == c1 and (r2, c2) == (1, 1):
            return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), True, (r1, c1),
                                        f"Potencia matricial válida: A cuadrada ({r1}×{c1}) elevada a escalar.")
        return MatrixDimensionCheck(expr, op, (r1, c1), (r2, c2), False, None,
                                    f"Potencia matricial '^' requiere matriz cuadrada y exponente escalar (recibido ({r1}×{c1}) ^ ({r2}×{c2})).")

    raise SignalsError(SignalsStatus.INVALID, f"Operador MATLAB desconocido: {op!r}")


def _build_p9_steps() -> Tuple[PracticeStep, ...]:
    """Construye los 34 apartados de P9 (DFT) según §18.10."""
    blocks = [
        ("1-6", "experimentacion", "DFT de sinusoide con fuga y relleno de ceros (N=30 vs N=4096)",
         "Medir pico, frecuencia y amplitud para fx=2000 Hz y fx=2147 Hz con L=30, comparar N=30 y N=4096.",
         "1. Muestreo y Aliasing",
         "n = 0:29; x = 4*cos(2*pi*(2000/8000)*n); X = fft(x, 30); stem(0:29, abs(X));",
         "res = svc.compute_spectrum(x, N=30)"),
        ("7-10", "experimentacion", "Sinusoide en bin exacto (fx=2400 Hz) y relleno de ceros (N=512, 1024)",
         "Comprobar un solo bin k=9 (|X|=60) cuando N·fx/fm es entero, y verificar IDFT con ceros.",
         "1. Muestreo y Aliasing",
         "x = 4*cos(2*pi*(2400/8000)*(0:29)); X = fft(x, 30); y = ifft(fft(x, 512), 512);",
         "res = svc.compute_spectrum(x, N=512)"),
        ("11-18", "experimentacion", "Enventanado triangular centrada vs causal y relación lóbulo lateral",
         "Comparar ventana rectangular y triangular (n=-9..9, pico 20 en k=128 y 384 con N=512).",
         "4. Diseño de Filtros",
         "n = -9:9; w = [1:10 9:-1:1]/10; y = 4*cos(2*pi*0.25*n).*w; Y = fft(y, 512);",
         "spec = svc.calc_c7_windowed_peak_amplitude(4.0, 19, WindowKind.TRIANGULAR)"),
        ("19-21", "experimentacion", "Retardo circular (n0=10 y n0=500) y modulación circular",
         "Observar envolvente circular con n0=500 y desplazamiento espectral por exp(j2πk0n/N).",
         "3. Convolución",
         "k = 0:511; z = ifft(Y .* exp(-1j*2*pi*k*500/512));",
         "# Retardo circular en dominio DFT"),
        ("22-24", "experimentacion", "Convolución circular vs lineal de p6 * p6 (N=16, 15, 9; mínimo N=11)",
         "Comprobar solape temporal para N=9 y condición exacta N >= L1 + L2 - 1 = 11.",
         "3. Convolución",
         "p6 = ones(1,6); y_lin = conv(p6, p6); y_c9 = ifft(fft(p6,9).^2);",
         "res = svc.calc_c8_dft_size(6, 6, N_chosen=9)"),
        ("25-29", "experimentacion", "Filtrado continuo aproximado por DFT (h(t)=exp(-t/10)u(t))",
         "Elegir fm, Lx, Lh (duración efectiva 46 s) y N; comparar y_c, y(nT) y DFT con factor T.",
         "3. Convolución",
         "t_ef = 10*log(100); % 46.05 s",
         "res = svc.calc_c23_effective_duration(10.0, 100.0)"),
        ("30-34", "comprobacion", "Diseño FIR por muestreo en frecuencia (N=128) y comparación",
         "Evaluar respuesta con N=4096, comparar con ventanas L=126/256 y Parks-McClellan.",
         "4. Diseño de Filtros",
         "h_fs = real(ifft(Hd, 128)); H4096 = fft(h_fs, 4096);",
         "res = svc.design_fir_frequency_sampling(...)"),
    ]
    return tuple(PracticeStep(*b) for b in blocks)


PRACTICES_CATALOG: Dict[str, PracticeGuide] = {
    "P0": PracticeGuide(
        "P0", "Introducción a MATLAB, matrices y verificación de dimensiones", "DISPONIBLE",
        "Entorno, scripts con cabecera, fórmula cuadrática y compatibilidad de dimensiones matriciales.",
        ("¿Qué diferencia hay entre '*' y '.*' en MATLAB?", "¿Cuándo es válida la división derecha A/B?"),
        (
            PracticeStep("1", "experimentacion", "Aritmética básica y script estructurado",
                         "Verificar log10(((5*4+80)^3))/3 = 2 y estructura de script.",
                         "18. Calculadoras (C1–C25)",
                         "r = log10(((5*4+80)^3))/3; % 2", "r = math.log10(((5*4+80)**3))/3"),
            PracticeStep("2", "comprobacion", "Verificador de dimensiones matriciales",
                         "Evaluar compatibilidad de +, -, *, /, \\, .*, ./, .^, ^, ' y .'.",
                         "20. Prácticas P0–P11 e Informes",
                         "a = [1 2 3]; b = [4; 5; 6]; r2 = a*b; r3 = a'.*b;",
                         "chk = svc.verify_matlab_dimension_op('*', (1, 3), (3, 1))"),
        ),
        "p0_introduccion",
    ),
    "P1": PracticeGuide(
        "P1", "Señal de audio: muestras, fm, estadísticas, energía y duración", "DISPONIBLE",
        "Carga de audio WAV, cálculo de máximo, mínimo, media, energía Σx² y duración L/fm.",
        ("¿Cómo se obtiene la duración en segundos a partir de L y fm?",),
        (
            PracticeStep("1", "experimentacion", "Carga y estadísticas de audio",
                         "Leer WAV, medir L, fm, máx, mín, media, energía y duración.",
                         "11. Laboratorio Acústico y Audio Real",
                         "[x, fm] = audioread('audio.wav'); E = sum(x.^2); dur = length(x)/fm;",
                         "sig, acq = svc.load_wav_with_acquisition(path)"),
        ),
        "p1_audio",
    ),
    "P2": PracticeGuide(
        "P2", "Generación de señales digitales y convolución con eje explícito", "DISPONIBLE",
        "Secuencias delta, escalón, p_L[n], exponencial, diente y convolución nc_conv con regímenes.",
        ("¿Cuál es el eje n de x[n]*h[n] si x empieza en n_x0 y h en n_h0?",),
        (
            PracticeStep("1", "experimentacion", "Señales básicas y diente desplazado",
                         "Generar p_L[n] y diente (1-n/L)p_L[n] retardado/adelantado 5 muestras.",
                         "3. Convolución",
                         "n = -10:20; d = (1 - n/6).*(n>=0 & n<6); stem(n, d);",
                         "# Señal discreta con origen n0 arbitrario"),
            PracticeStep("2", "comprobacion", "Convolución discreta y comprobación Σz = Σx·Σy",
                         "Ejecutar los 5 casos de convolución y verificar los 3 regímenes de p50 * 2·0.9^n u[n].",
                         "3. Convolución",
                         "[z, nz] = nc_conv(x, nxi, h, nhi); assert(abs(sum(z)-sum(x)*sum(h))<1e-9);",
                         "res = svc.calc_c9_discrete_convolution(x, nxi, h, nhi)"),
        ),
        "p2_convolucion",
    ),
    "P3": PracticeGuide(
        "P3", "Reservada (sin material docente en el repositorio, D22)", "RESERVADA",
        "Hueco de numeración en la carpeta del curso; no se inventa contenido.",
        (), (), "p3_reservada",
    ),
    "P4": PracticeGuide(
        "P4", "Transformada de Fourier de señales digitales (DTFT)", "DISPONIBLE",
        "Evaluación de X(F) para p11[n+5] (fase cero) y a^n u[n] (a = ±0,8).",
        ("¿Por qué X(F) de p11[n+5] es puramente real?",),
        (
            PracticeStep("1", "experimentacion", "DTFT de p11[n+5] y a^n u[n]",
                         "Comprobar máximo 11 en F=0, ceros en k/11, y extremos 5 y 0,5556 para a=±0,8.",
                         "1. Muestreo y Aliasing",
                         "n = -5:5; F = -0.5:0.001:0.5; X = exp(-1j*2*pi*F'*n)*ones(11,1);",
                         "# Evaluar DTFT densa y contrastar con sin(11*pi*F)/sin(pi*F)"),
        ),
        "p4_dtft",
    ),
    "P5": PracticeGuide(
        "P5", "Enventanado, resolución espectral y teclado telefónico DTMF", "DISPONIBLE",
        "Análisis de ventanas Π(t/T) y Λ(2t/T) con T=15 ms y detección de dígitos DTMF.",
        ("¿Por qué el par más próximo fila-columna (941 y 1209 Hz) exige revisar el ancho del lóbulo?",),
        (
            PracticeStep("1", "experimentacion", "Ventanas rectangular vs triangular (T=15 ms)",
                         "Medir primer cero (66,7 Hz vs 133,3 Hz) y relación lóbulo lateral (−13,3 vs −26,5 dB).",
                         "4. Diseño de Filtros",
                         "w1 = rectwin(L); w2 = triang(L);",
                         "res = svc.calc_c5_spectral_resolution(120, 8000.0, WindowKind.TRIANGULAR)"),
            PracticeStep("2", "comprobacion", "Detección de tecla DTMF",
                         "Identificar par de frecuencias fila/columna en una ráfaga DTMF de 15 ms.",
                         "11. Laboratorio Acústico y Audio Real",
                         "% Tecla 5: 770 Hz y 1336 Hz",
                         "res = svc.calc_c21_note_dtmf(dtmf_key='5')"),
        ),
        "p5_ventanas_dtmf",
    ),
    "P6": PracticeGuide(
        "P6", "Modulación, multiplexación FDM y filtrado", "DISPONIBLE",
        "Multiplexor y demultiplexor FDM a fm = 16 kHz con limitación de banda B = 4 kHz.",
        ("¿Qué condición debe cumplir la portadora F1 para evitar solape módulo 1?",),
        (
            PracticeStep("1", "experimentacion", "Planificación FDM y comprobación de solape",
                         "Verificar ocupación espectral en [-0,5; 0,5) y demultiplexar canal 2.",
                         "7. Modulación y FDM",
                         "h = 2*B*sinc(2*B*(-M:M));",
                         "res = svc.calc_c16_fdm_tdm_planner([4000, 4000], [0, 8000], 16000.0)"),
        ),
        "p6_fdm",
    ),
    "P7": PracticeGuide(
        "P7", "Señales periódicas, eco y simulacro de parcial", "DISPONIBLE",
        "Eco FIR, inverso IIR (b=-a, n0=L), estabilidad |a|<1 y filtrado de onda cuadrada.",
        ("¿Cuándo es estable el cancelador inverso causal de un eco y[n]=x[n]+a·x[n-L]?",),
        (
            PracticeStep("1", "experimentacion", "Eco analógico/digital y su inverso",
                         "Calcular |H(f)| del eco (máx 1,5, mín 0,5 con a=0,5) y parámetros del inverso.",
                         "2. Sistemas LTI y Plano Z",
                         "% Inverso: b = -a, n0 = L",
                         "res = svc.calc_c14_echo_reverb(0.5, 100, fm_hz=100000.0)"),
            PracticeStep("2", "comprobacion", "Serie de Fourier de onda cuadrada (A=2)",
                         "Verificar amplitud fundamental 4A/π = 2,546 y armónicos pares nulos.",
                         "12. Síntesis de Fourier y Fenómeno de Gibbs",
                         "A = 2; c1 = 4*A/pi;",
                         "# Serie de Fourier cerrada en pestaña 12"),
        ),
        "p7_periodicas_eco",
    ),
    "P8": PracticeGuide(
        "P8", "Reservada (sin material docente en el repositorio, D22)", "RESERVADA",
        "Hueco de numeración en la carpeta del curso; no se inventa contenido.",
        (), (), "p8_reservada",
    ),
    "P9": PracticeGuide(
        "P9", "DFT: sinusoides, enventanado, propiedades y filtros (34 apartados)", "DISPONIBLE",
        "Guión completo de los 34 apartados de la práctica P9 de DFT.",
        ("¿Por qué el relleno de ceros interpola el espectro pero no aumenta la resolución?",),
        _build_p9_steps(),
        "p9_dft",
    ),
    "P10": PracticeGuide(
        "P10", "Diseño de filtros FIR (ventanas y Parks-McClellan)", "DISPONIBLE",
        "Plantilla fm=16 kHz, fp=3,6 kHz, fa=4 kHz, αp=1 dB, αa=40 dB (δp=0,0575, δa=0,010575).",
        ("¿Por qué la ventana rectangular nunca alcanza 40 dB de atenuación en banda eliminada?",),
        (
            PracticeStep("1", "estudio_previo", "Conversión de tolerancias α ↔ δ",
                         "Calcular δp = 0,05750 y δa = 0,010575.",
                         "18. Calculadoras (C1–C25)",
                         "dp = (10^(1/20)-1)/(10^(1/20)+1); da = (1+dp)*10^(-40/20);",
                         "res = svc.calc_c10_filter_tolerances(alpha_p_db=1.0, alpha_a_db=40.0)"),
            PracticeStep("2", "experimentacion", "Comparación de ventanas y Parks-McClellan",
                         "Comparar longitud mínima de Hamming (~121-131), Kaiser (~91) y Parks-McClellan (~53).",
                         "4. Diseño de Filtros",
                         "[M, fo, ao, w] = firpmord([3600 4000], [1 0], [dp da], 16000);",
                         "res = svc.calc_c12_fir_length_estimate(3600, 4000, 1.0, 40.0, 16000.0)"),
        ),
        "p10_filtros_fir",
    ),
    "P11": PracticeGuide(
        "P11", "Diseño de filtros IIR (Butterworth, Chebyshev I/II y Elíptico)", "DISPONIBLE",
        "Plantilla fm=16 kHz, fp=3,7 kHz, fa=4 kHz, αp=1 dB, αa=60 dB: órdenes 65, 17, 17, 8 y SOS.",
        ("¿Por qué la forma directa (b, a) de orden 65 sufre inestabilidad numérica y se requiere SOS?",),
        (
            PracticeStep("1", "estudio_previo", "Órdenes mínimos IIR (bilineal)",
                         "Obtener órdenes 65 (Butterworth), 17 (Chebyshev I/II) y 8 (Elíptico).",
                         "18. Calculadoras (C1–C25)",
                         "[nB, ~] = buttord(3700/8000, 4000/8000, 1, 60);",
                         "res = svc.calc_c11_iir_min_order(3700, 4000, 1.0, 60.0, 16000.0)"),
            PracticeStep("2", "experimentacion", "Estabilidad en forma directa vs SOS",
                         "Verificar |p| < 1 en cascada SOS y aviso de precisión en forma directa.",
                         "4. Diseño de Filtros",
                         "[z, p, k] = butter(nB, Wn); sos = zp2sos(z, p, k);",
                         "# Diseño SOS en pestaña 4"),
        ),
        "p11_filtros_iir",
    ),
}

PRACTICE_IDS: Tuple[str, ...] = tuple(f"P{i}" for i in range(12))


@engine_entry
def get_practice_guide(practice_id: str) -> PracticeGuide:
    pid = practice_id.strip().upper()
    if pid not in PRACTICES_CATALOG:
        raise SignalsError(SignalsStatus.INVALID, f"Práctica desconocida: {practice_id!r} (válidas: P0..P11)")
    return PRACTICES_CATALOG[pid]


@engine_entry
def generate_practice_matlab_script(
    practice_id: str,
    author: str,
    initials: str = "xx",
    date_str: str = "2026-12-23",
) -> Tuple[str, str]:
    """Genera ``(nombre_fichero.m, codigo_matlab)`` con cabecera conforme a la guía UPC."""
    guide = get_practice_guide(practice_id)
    filename = sanitize_matlab_filename(initials, guide.matlab_filename_stem)
    lines = [
        f"% {filename} - {guide.practice_id}: {guide.title}",
        f"% Autor/a: {author}",
        f"% Fecha: {date_str}",
        "% Generado por SignalsLab (AcademicCore) - equivalencia MATLAB (Anexo F)",
        "",
        "clear; clc; close all;",
        "",
    ]
    if guide.status == "RESERVADA":
        lines.append("% Practica reservada (sin material docente en el repositorio, D22).")
    else:
        for st in guide.steps:
            lines.append(f"%% Apartado {st.number}: {st.title}")
            lines.append(f"% Objetivo: {st.objective}")
            lines.append(st.matlab_snippet)
            lines.append("")
    return filename, "\n".join(lines)


@engine_entry
def render_practice_report_markdown(
    practice_id: str,
    authors: Sequence[str],
    group: str,
    date_str: str,
    observations: Optional[Dict[str, str]] = None,
    conclusions: str = "",
) -> str:
    """Genera el informe de práctica en Markdown siguiendo la Guía d'entrega UPC (§18.1, §27.5)."""
    guide = get_practice_guide(practice_id)
    obs = observations or {}
    auth_str = ", ".join(a.strip() for a in authors if a.strip()) or "Sin especificar"
    lines = [
        f"# Informe de práctica {guide.practice_id} — {guide.title}",
        "",
        f"- **Autores:** {auth_str}",
        f"- **Grupo:** {group or 'Sin especificar'}",
        f"- **Fecha:** {date_str}",
        f"- **Estado del guión:** {guide.status}",
        "",
        "## Resumen",
        guide.summary,
        "",
    ]
    if guide.prelab_questions:
        lines.append("## Estudio previo")
        for idx, q in enumerate(guide.prelab_questions, start=1):
            lines.append(f"{idx}. {q}")
            if f"prelab_{idx}" in obs:
                lines.append(f"   - *Respuesta:* {obs[f'prelab_{idx}']}")
        lines.append("")
    if guide.steps:
        lines.append("## Resultados por apartado")
        for st in guide.steps:
            lines.append(f"### Apartado {st.number} — {st.title}")
            lines.append(f"- **Objetivo:** {st.objective}")
            lines.append(f"- **Pestaña recomendada:** {st.recommended_tab}")
            if st.number in obs:
                lines.append(f"- **Observaciones / parámetros:** {obs[st.number]}")
            lines.append("")
    lines.append("## Conclusiones")
    lines.append(conclusions.strip() or "Pendiente de redactar por el estudiante.")
    lines.append("")
    return "\n".join(lines)


@engine_entry
def render_practice_report_html(
    practice_id: str,
    authors: Sequence[str],
    group: str,
    date_str: str,
    observations: Optional[Dict[str, str]] = None,
    conclusions: str = "",
) -> str:
    """Genera el informe de práctica en HTML limpio (listo para exportar a PDF en Qt)."""
    guide = get_practice_guide(practice_id)
    obs = observations or {}
    auth_str = html.escape(", ".join(a.strip() for a in authors if a.strip()) or "Sin especificar")
    parts = [
        f"<h1>Informe de práctica {html.escape(guide.practice_id)} — {html.escape(guide.title)}</h1>",
        f"<p><b>Autores:</b> {auth_str} · <b>Grupo:</b> {html.escape(group or 'Sin especificar')} · <b>Fecha:</b> {html.escape(date_str)}</p>",
        f"<p>{html.escape(guide.summary)}</p>",
    ]
    if guide.steps:
        parts.append("<h2>Apartados</h2>")
        for st in guide.steps:
            parts.append(f"<h3>Apartado {html.escape(st.number)} — {html.escape(st.title)}</h3>")
            parts.append(f"<p>{html.escape(st.objective)}</p>")
            if st.number in obs:
                parts.append(f"<p><i>Notas:</i> {html.escape(obs[st.number])}</p>")
    parts.append("<h2>Conclusiones</h2>")
    parts.append(f"<p>{html.escape(conclusions.strip() or 'Pendiente de redactar por el estudiante.')}</p>")
    return "\n".join(parts)
