# SPDX-License-Identifier: MIT
"""Lectura visual local de gráficas de señales, espectros de rayas y secuencias discretas en imagen (OpenCV + Tesseract, sin red).

Alcance declarado (fail-closed):
- **Pulsos rectangulares** ``x(t) = A·rect((t - t0)/τ)`` dibujados sobre ejes ``(t, x(t))`` con cotas de amplitud y tiempo.
- **Pulsos triangulares** ``x(t) = A·tri((t - t0)/W)`` dibujados sobre ejes ``(t, x(t))``.
- **Diente de sierra / rampa** ``x(t) = A·(t/T)·rect((t - T/2)/T)`` dibujado sobre ejes ``(t, x(t))``.
- **Señales senoidales / cosenoidales** ``A·cos(2*pi*f0*t)`` o ``A·sin(2*pi*f0*t)`` dibujadas sobre ejes ``(t, x(t))``.
- **Secuencias discretas (diagrama de tallos / stem plot)** ``x[n]`` con cabezas circulares y cotas → secuencia ``[x0, x1, ...]``.
- **Espectros de rayas en frecuencia** ``X(f)`` con impulsos en ``±f0`` → reconstrucción temporal ``2A·cos(2*pi*f0*t)``.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.errors import InfrastructureError
from academic_core.infrastructure import vision as V

_NUM_RE = re.compile(r"^(?P<val>[-−]?\d+(?:[.,]\d+)?)(?:\s*(?P<unit>ms|us|µs|s|kHz|MHz|Hz))?$", re.IGNORECASE)


class SenalImagenError(InfrastructureError):
    """No se pudo reconocer una gráfica de señal, espectro o secuencia discreta válida en la imagen."""


@dataclass(frozen=True)
class SenalImagen:
    tipo: str                  # "rect", "tri", "rampa", "senoidal", "espectro", "discreta"
    signal: str                # expresión lista para fourier_study (o descripción de x[n])
    period: str                # periodo si es periódica, o ""
    unit: str                  # "s", "ms", "us"
    why: str                   # explicación legible para el usuario
    muestras: tuple[float, ...] = ()
    avisos: tuple[str, ...] = ()


def _fmt(v: float) -> str:
    """Formatea un número limpio (redondeando a entero o 2 decimales si está muy cerca)."""
    r_int = round(v)
    if abs(v - r_int) < 0.08:
        return str(int(r_int))
    r_half = round(v * 2) / 2.0
    if abs(v - r_half) < 0.06:
        return f"{r_half:g}"
    return f"{v:.3g}"


def _centro(c: V.Caja) -> tuple[float, float]:
    return (c.x0 + c.x1) / 2.0, (c.y0 + c.y1) / 2.0


def _detectar_ejes(binaria) -> tuple[int, int] | None:
    """Encuentra el eje horizontal (y_t) y el eje vertical (x_0) más largos."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (max(40, int(w * 0.38)), 1))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(40, int(h * 0.35))))
    horiz = cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kh)
    vert = cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kv)

    row_sums = (horiz > 0).sum(axis=1)
    if int(row_sums.max()) < w * 0.35:
        return None
    y_t = int(np.argmax(row_sums))

    col_sums = (vert > 0).sum(axis=0)
    if int(col_sums.max()) >= h * 0.30:
        x_0 = int(np.argmax(col_sums))
    else:
        x_0 = int(w * 0.12)
    return x_0, y_t


def _leer_etiquetas_ejes(gris, binaria, x_0: int, y_t: int) -> list[V.PalabraOCR]:
    """Lee etiquetas numéricas y de ejes borrando temporalmente los ejes y recortando cada cota suelta."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    palabras = V.palabras(gris, psm=11, idioma="eng")

    # También buscar cotas sueltas cerca de los ejes (Tesseract psm=11 suele omitir dígitos sueltos)
    solo = binaria.copy()
    cv2.line(solo, (0, y_t), (w - 1, y_t), 0, thickness=12)
    cv2.line(solo, (x_0, 0), (x_0, h - 1), 0, thickness=12)
    # Borrar también segmentos horizontales largos (p. ej. techo de un pulso rectangular que cruza el eje y)
    kh_sig = cv2.getStructuringElement(cv2.MORPH_RECT, (55, 1))
    solo = cv2.bitwise_and(solo, cv2.bitwise_not(cv2.dilate(cv2.morphologyEx(solo, cv2.MORPH_OPEN, kh_sig), np.ones((5, 5), np.uint8))))

    # Quedarnos con la franja alrededor de los dos ejes para no recortar la propia onda
    banda = np.zeros_like(solo)
    banda[max(0, y_t - 60) : min(h, y_t + 65), :] = 255
    banda[:, max(0, x_0 - 80) : min(w, x_0 + 70)] = 255
    cerca = cv2.bitwise_and(solo, banda)

    agrup = cv2.dilate(cerca, cv2.getStructuringElement(cv2.MORPH_RECT, (10, 4)))
    n_lab, _lbl, stats, _ = cv2.connectedComponentsWithStats(agrup, connectivity=8)
    for idx in range(1, n_lab):
        x = int(stats[idx, cv2.CC_STAT_LEFT])
        y = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        if bw < 6 or bh < 10 or bw > 140 or bh > 55:
            continue
        x0, y0 = max(0, x - 4), max(0, y - 4)
        x1, y1 = min(w, x + bw + 4), min(h, y + bh + 4)
        # Evitar duplicar una palabra ya leída en la misma posición
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        if any(abs(_centro(pw.caja)[0] - cx) < 16 and abs(_centro(pw.caja)[1] - cy) < 16 for pw in palabras):
            continue
        rec = gris[y0:y1, x0:x1]
        rec_pad = cv2.copyMakeBorder(rec, 18, 18, 18, 18, cv2.BORDER_CONSTANT, value=255)
        leidas = V.palabras(rec_pad, psm=7, idioma="eng") or V.palabras(rec_pad, psm=10, idioma="eng")
        for pw in leidas:
            palabras.append(V.PalabraOCR(pw.texto, V.Caja(x0, y0, x1, y1), pw.confianza, pw.linea))
    return palabras


def _calibrar_ejes(palabras: list[V.PalabraOCR], x_0: int, y_t: int):
    """Separa ticks horizontales (x_px, val), ticks verticales (y_px, val), dominio ('t'|'f'|'n') y unidad."""
    x_ticks: list[tuple[float, float]] = []
    y_ticks: list[tuple[float, float]] = []
    dominio = "t"
    unit = "s"
    texto_low = " ".join(w.texto for w in palabras).lower()
    if any(tok in texto_low for tok in ("x(f)", "hz", "khz", "espectro", "f (")):
        dominio = "f"
    elif any(tok in texto_low for tok in ("x[n]", "x(n)", "discret", "stem")):
        dominio = "n"
    if "ms" in texto_low:
        unit = "ms"
    elif "us" in texto_low or "µs" in texto_low:
        unit = "us"

    for w in palabras:
        raw = w.texto.strip().strip(",;()[]|")
        cx, cy = _centro(w.caja)
        if raw.lower() == "f" and abs(cy - y_t) < 55 and cx > x_0 + 40:
            dominio = "f"
            continue
        if raw.lower() == "n" and abs(cy - y_t) < 55 and cx > x_0 + 40:
            dominio = "n"
            continue
        m = _NUM_RE.match(raw)
        if not m:
            continue
        val = float(m["val"].replace("−", "-").replace(",", "."))
        if m["unit"]:
            u = m["unit"].lower()
            if u in ("hz", "khz", "mhz"):
                dominio = "f"
            elif u == "ms":
                unit = "ms"
            elif u in ("us", "µs"):
                unit = "us"
        # ¿Está pegado al eje horizontal o al vertical?
        near_h = abs(cy - y_t) <= 55 and abs(cx - x_0) >= 18
        near_v = abs(cx - x_0) <= 75 and abs(cy - y_t) >= 14
        if near_h and not near_v:
            # Evitar duplicados en la misma x
            if not any(abs(px - cx) < 18 for px, _ in x_ticks):
                x_ticks.append((cx, val))
        elif near_v and not near_h:
            if not any(abs(py - cy) < 16 for py, _ in y_ticks):
                y_ticks.append((cy, val))
    return x_ticks, y_ticks, dominio, unit


def _escala_x(x_ticks: list[tuple[float, float]], x_0: int) -> tuple[float, float] | None:
    """Ajuste lineal t = m * (x - x_0) + b; si hay ticks con signo opuesto, ancla (x_0 -> 0)."""
    pts = list(x_ticks)
    if not any(abs(v) < 1e-9 for _, v in pts):
        pts.append((float(x_0), 0.0))
    if len(pts) < 2:
        return None
    xs = [p[0] for p in pts]
    vs = [p[1] for p in pts]
    mx = sum(xs) / len(xs)
    mv = sum(vs) / len(vs)
    den = sum((x - mx) ** 2 for x in xs)
    if den < 1e-6:
        return None
    slope = sum((x - mx) * (v - mv) for x, v in pts) / den
    intercept = mv - slope * mx
    if abs(slope) < 1e-9:
        return None
    return slope, intercept


def _escala_y(y_ticks: list[tuple[float, float]], y_t: int) -> float | None:
    """Devuelve unidades_por_pixel (>0) a partir de las marcas del eje vertical."""
    ratios = []
    for py, val in y_ticks:
        dy = y_t - py
        if abs(dy) > 10 and abs(val) > 1e-9 and (dy * val) > 0:
            ratios.append(val / dy)
    if not ratios:
        return None
    ratios.sort()
    return ratios[len(ratios) // 2]


def _detectar_tallos_discretos(binaria, x_0: int, y_t: int, y_scale: float | None, dominio: str) -> SenalImagen | None:
    """Detecta un diagrama de tallos (stem plot) de una secuencia discreta x[n]."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    sin_ejes = binaria.copy()
    cv2.line(sin_ejes, (0, y_t), (w - 1, y_t), 0, thickness=10)
    cv2.line(sin_ejes, (x_0, 0), (x_0, h - 1), 0, thickness=10)

    # Buscar cabezas circulares rellenas de tallos (radio 4..16 px)
    cnts, _ = cv2.findContours(sin_ejes, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    # También aislar discos borrando los tallos finos con MORPH_OPEN circular
    k_disk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    discos = cv2.morphologyEx(sin_ejes, cv2.MORPH_OPEN, k_disk)
    cnts_d, _ = cv2.findContours(discos, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    cabezas: list[tuple[float, float]] = []
    for cnt in cnts_d:
        area = float(cv2.contourArea(cnt))
        if not (35.0 <= area <= 1200.0):
            continue
        peri = float(cv2.arcLength(cnt, True))
        if peri <= 1e-6:
            continue
        circ = 4.0 * math.pi * area / (peri * peri)
        if circ < 0.72:
            continue
        (cx, cy), _rad = cv2.minEnclosingCircle(cnt)
        # Comprobar que haya un tallo vertical conectando (cx, cy) con y_t
        if abs(cy - y_t) < 12:
            continue
        y_lo, y_hi = sorted((int(cy), y_t))
        col_slice = sin_ejes[y_lo : y_hi + 1, max(0, int(cx) - 3) : min(w, int(cx) + 4)]
        if col_slice.size > 0 and (col_slice.max(axis=1) > 0).mean() >= 0.75:
            cabezas.append((float(cx), float(cy)))

    if len(cabezas) < 3:
        return None
    cabezas.sort(key=lambda p: p[0])
    # Verificar separación horizontal razonable entre tallos
    if any(cabezas[i + 1][0] - cabezas[i][0] < 16 for i in range(len(cabezas) - 1)):
        return None

    vals: list[float] = []
    for _cx, cy in cabezas:
        dy = y_t - cy
        v = dy * y_scale if y_scale is not None else dy / max(abs(y_t - c[1]) for c in cabezas)
        vals.append(round(v, 3))

    vals_str = ", ".join(_fmt(v) for v in vals)
    return SenalImagen(
        tipo="discreta",
        signal=f"[{vals_str}]",
        period="",
        unit="s",
        why=f"Secuencia discreta x[n] reconocida desde foto ({len(vals)} muestras): [{vals_str}]",
        muestras=tuple(vals),
        avisos=("Secuencia discreta reconocida desde diagrama de tallos: revisa las amplitudes.",),
    )


def _snap_tick(pos_px: float, ticks: list[tuple[float, float]], tol_px: float = 28.0) -> float | None:
    """Si un extremo o pico coincide con la posición de una marca etiquetada del eje, usa su valor exacto."""
    mejor = None
    mejor_d = tol_px
    for t_px, val in ticks:
        d = abs(pos_px - t_px)
        if d < mejor_d:
            mejor_d = d
            mejor = val
    return mejor


def _detectar_espectro_rayas(binaria, x_0: int, y_t: int, x_scale: tuple[float, float] | None, y_scale: float | None, x_ticks: list[tuple[float, float]], y_ticks: list[tuple[float, float]], cajas_texto: list[V.Caja]) -> SenalImagen | None:
    """Detecta un espectro de rayas (impulsos verticales en frecuencia f) y reconstruye x(t)."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    sin_ejes = binaria.copy()
    cv2.line(sin_ejes, (0, y_t), (w - 1, y_t), 0, thickness=10)
    cv2.line(sin_ejes, (x_0, 0), (x_0, h - 1), 0, thickness=10)
    for c in cajas_texto:
        sin_ejes[max(0, c.y0 - 3) : min(h, c.y1 + 3), max(0, c.x0 - 3) : min(w, c.x1 + 3)] = 0

    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 25))
    rayas_img = cv2.morphologyEx(sin_ejes, cv2.MORPH_OPEN, kv)
    n_lab, _lbl, stats, _ = cv2.connectedComponentsWithStats(rayas_img, connectivity=8)
    impulsos: list[tuple[float, float]] = []
    for idx in range(1, n_lab):
        x = int(stats[idx, cv2.CC_STAT_LEFT])
        y = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        if bw > 22 or bh < 25:
            continue
        cx = x + bw / 2.0
        if abs(cx - x_0) < 12:
            continue
        if y + bh >= y_t - 18 and y < y_t - 20:
            impulsos.append((cx, float(y_t - y)))

    if not impulsos or x_scale is None:
        return None
    slope, intercept = x_scale
    pares: list[tuple[float, float]] = []
    for cx, h_px in impulsos:
        f_snap = _snap_tick(cx, x_ticks, tol_px=30.0)
        f_val = f_snap if f_snap is not None else (slope * cx + intercept)
        a_snap = _snap_tick(y_t - h_px, y_ticks, tol_px=24.0)
        amp = a_snap if (a_snap is not None and a_snap > 0) else (h_px * y_scale if y_scale is not None else 1.0)
        pares.append((f_val, amp))

    # Agrupar pares simétricos ±f0 -> 2*A*cos(2*pi*f0*t)
    pos = sorted([(f, a) for f, a in pares if f > 0.05], key=lambda t: t[0])
    neg = [(abs(f), a) for f, a in pares if f < -0.05]
    if not pos:
        return None
    terminos: list[str] = []
    for f0, amp in pos:
        tiene_sim = any(abs(fn - f0) <= max(0.15 * f0, 1.0) for fn, _ in neg)
        coef = 2.0 * amp if tiene_sim else amp
        terminos.append(f"{_fmt(coef)}*cos(2*pi*{_fmt(f0)}*t)")
    expr = " + ".join(terminos)
    return SenalImagen(
        tipo="espectro",
        signal=expr,
        period="",
        unit="s",
        why=f"Espectro de rayas X(f) reconocido desde foto ({len(impulsos)} impulsos) → x(t) = {expr}",
        avisos=("Espectro reconocido desde imagen: revisa frecuencias y alturas de las rayas.",),
    )


def leer_senal_imagen(datos: bytes) -> SenalImagen:
    """Reconoce una gráfica de señal continua, espectro de rayas o secuencia discreta desde una imagen."""
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise SenalImagenError("la imagen está vacía")
    if V.tesseract() is None:
        raise SenalImagenError("OCR no disponible: instala Tesseract para leer gráficas de señales")

    gris = V.cargar(bytes(datos))
    binaria = V.tinta(gris)
    ejes = _detectar_ejes(binaria)
    if ejes is None:
        raise SenalImagenError("no se detectaron ejes coordenados de una señal en la imagen")
    x_0, y_t = ejes

    palabras = _leer_etiquetas_ejes(gris, binaria, x_0, y_t)
    x_ticks, y_ticks, dominio, unit = _calibrar_ejes(palabras, x_0, y_t)
    x_scale = _escala_x(x_ticks, x_0)
    y_scale = _escala_y(y_ticks, y_t)
    cajas_texto = [w.caja for w in palabras if any(ch.isalnum() for ch in w.texto)]

    # 1. Espectro de rayas en frecuencia X(f)
    if dominio == "f":
        if (esp := _detectar_espectro_rayas(binaria, x_0, y_t, x_scale, y_scale, x_ticks, y_ticks, cajas_texto)) is not None:
            return esp

    # 2. Secuencia discreta (diagrama de tallos / stem plot)
    if (disc := _detectar_tallos_discretos(binaria, x_0, y_t, y_scale, dominio)) is not None:
        return disc

    # 3. Señal continua x(t): borrar ejes y cajas de texto y extraer perfil y(x)
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    trazo = binaria.copy()
    cv2.line(trazo, (0, y_t), (w - 1, y_t), 0, thickness=10)
    cv2.line(trazo, (x_0, 0), (x_0, h - 1), 0, thickness=10)
    for c in cajas_texto:
        trazo[max(0, c.y0 - 4) : min(h, c.y1 + 4), max(0, c.x0 - 4) : min(w, c.x1 + 4)] = 0

    # Extraer desplazamiento vertical máximo por columna x respecto a y_t
    xs_act: list[int] = []
    vs_act: list[float] = []
    for x in range(w):
        ys = np.where(trazo[:, x] > 0)[0]
        if ys.size == 0:
            continue
        # Elegir el punto más alejado del eje horizontal y_t
        diffs = y_t - ys
        best = float(diffs[int(np.argmax(np.abs(diffs)))])
        if abs(best) >= 8.0:
            xs_act.append(x)
            vs_act.append(best)

    if len(xs_act) < 20:
        raise SenalImagenError("no se encontró un trazo de señal reconocible sobre los ejes")

    max_v = max(vs_act)
    min_v = min(vs_act)
    amp_px = max(abs(max_v), abs(min_v))
    amp_snap = _snap_tick(y_t - amp_px, y_ticks, tol_px=34.0)
    if amp_snap is not None and amp_snap > 0:
        amp = amp_snap
    else:
        amp = amp_px * y_scale if y_scale is not None else 1.0

    # 3a. Señal oscilatoria (seno / coseno): valores significativos positivos y negativos
    if max_v > 18.0 and min_v < -0.45 * max_v:
        # Detectar cruces por cero de subida (de <0 a >0) para medir el periodo en píxeles
        cruces_sub: list[int] = []
        for i in range(1, len(vs_act)):
            if vs_act[i - 1] < -5.0 and vs_act[i] > 5.0 and (xs_act[i] - xs_act[i - 1]) < 35:
                if not cruces_sub or (xs_act[i] - cruces_sub[-1]) > 25:
                    cruces_sub.append(xs_act[i])
        cruces_baj: list[int] = []
        for i in range(1, len(vs_act)):
            if vs_act[i - 1] > 5.0 and vs_act[i] < -5.0 and (xs_act[i] - xs_act[i - 1]) < 35:
                if not cruces_baj or (xs_act[i] - cruces_baj[-1]) > 25:
                    cruces_baj.append(xs_act[i])

        periodos_px = [cruces_sub[i + 1] - cruces_sub[i] for i in range(len(cruces_sub) - 1)]
        if not periodos_px:
            periodos_px = [cruces_baj[i + 1] - cruces_baj[i] for i in range(len(cruces_baj) - 1)]
        if periodos_px and x_scale is not None:
            T_px = sorted(periodos_px)[len(periodos_px) // 2]
            T_val = abs(x_scale[0] * T_px)
            if T_val > 1e-9:
                f0 = 1.0 / T_val
                # Valor cerca de x_0 (t = 0) para distinguir cos vs sin
                cerca_0 = [v for x, v in zip(xs_act, vs_act) if abs(x - x_0) <= 14]
                v0 = sum(cerca_0) / len(cerca_0) if cerca_0 else 0.0
                if abs(v0) >= 0.55 * amp_px:
                    signo = "-" if v0 < 0 else ""
                    expr = f"{signo}{_fmt(amp)}*cos(2*pi*{_fmt(f0)}*t)"
                    nombre = "Coseno"
                else:
                    expr = f"{_fmt(amp)}*sin(2*pi*{_fmt(f0)}*t)"
                    nombre = "Seno"
                return SenalImagen(
                    tipo="senoidal",
                    signal=expr,
                    period=_fmt(T_val),
                    unit=unit,
                    why=f"{nombre} reconocido desde foto (A ≈ {_fmt(amp)}, T ≈ {_fmt(T_val)} {unit}, f₀ ≈ {_fmt(f0)}): {expr}",
                    avisos=("Señal periódica reconocida desde gráfica: revisa amplitud y frecuencia.",),
                )

    # 3b. Pulso único (rectangular, triangular o rampa/diente de sierra)
    pos_pts = [(x, v) for x, v in zip(xs_act, vs_act) if v >= 0.05 * max_v]
    if len(pos_pts) < 15 or x_scale is None:
        raise SenalImagenError("la gráfica no tiene suficientes cotas en los ejes para reconstruir la señal")

    x_start, x_end = pos_pts[0][0], pos_pts[-1][0]
    span = max(1, x_end - x_start)
    fill_ratio = sum(v for _, v in pos_pts) / (len(pos_pts) * max_v)
    top_flat = sum(1 for _, v in pos_pts if v >= 0.85 * max_v) / len(pos_pts)
    x_peak = max(pos_pts, key=lambda p: p[1])[0]
    peak_rel = (x_peak - x_start) / span

    slope, intercept = x_scale
    t_start_snap = _snap_tick(float(x_start), x_ticks, tol_px=30.0)
    t_end_snap = _snap_tick(float(x_end), x_ticks, tol_px=30.0)
    t_start = t_start_snap if t_start_snap is not None else (slope * x_start + intercept)
    t_end = t_end_snap if t_end_snap is not None else (slope * x_end + intercept)
    tau = abs(t_end - t_start)
    t0 = 0.5 * (t_start + t_end)
    if tau <= 1e-9:
        raise SenalImagenError("no se pudo determinar la duración del pulso")

    amp_s = _fmt(amp)
    t0_s = _fmt(abs(t0))

    if top_flat >= 0.65 and fill_ratio >= 0.78:
        tau_s = _fmt(tau)
        arg = f"t/{tau_s}" if abs(t0) < 0.08 * tau else (f"(t - {t0_s})/{tau_s}" if t0 > 0 else f"(t + {t0_s})/{tau_s}")
        expr = f"{amp_s}*rect({arg})"
        return SenalImagen(
            tipo="rect",
            signal=expr,
            period="",
            unit=unit,
            why=f"Pulso rectangular reconocido desde foto (A = {amp_s}, [{_fmt(t_start)}, {_fmt(t_end)}] {unit}): {expr}",
            avisos=("Pulso reconocido desde gráfica: revisa amplitud y límites en t.",),
        )

    if 0.35 <= fill_ratio <= 0.72 and top_flat < 0.35:
        if 0.32 <= peak_rel <= 0.68:
            half_w = _fmt(tau / 2.0)
            arg = f"t/{half_w}" if abs(t0) < 0.08 * tau else (f"(t - {t0_s})/{half_w}" if t0 > 0 else f"(t + {t0_s})/{half_w}")
            expr = f"{amp_s}*tri({arg})"
            return SenalImagen(
                tipo="tri",
                signal=expr,
                period="",
                unit=unit,
                why=f"Pulso triangular reconocido desde foto (A = {amp_s}, [{_fmt(t_start)}, {_fmt(t_end)}] {unit}): {expr}",
                avisos=("Pulso triangular reconocido desde gráfica: revisa amplitud y base.",),
            )
        if peak_rel > 0.72:
            tau_s = _fmt(tau)
            expr = f"{amp_s}*(t/{tau_s})*rect((t - {_fmt(tau / 2.0)})/{tau_s})"
            return SenalImagen(
                tipo="rampa",
                signal=expr,
                period="",
                unit=unit,
                why=f"Rampa / diente de sierra reconocido desde foto (A = {amp_s}, T = {tau_s} {unit}): {expr}",
                avisos=("Rampa reconocida desde gráfica: revisa amplitud y duración.",),
            )

    raise SenalImagenError("no se pudo clasificar con seguridad la forma de onda dibujada en la imagen")


__all__ = ["SenalImagen", "SenalImagenError", "leer_senal_imagen"]
