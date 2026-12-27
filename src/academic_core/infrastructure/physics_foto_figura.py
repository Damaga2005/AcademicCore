# SPDX-License-Identifier: MIT
"""Lectura visual local de diagramas y esquemas físicos dibujados en imagen (OpenCV + Tesseract, sin red).

Alcance declarado (fail-closed):
- **Plano inclinado con bloque**: cuña triangular + masa (kg/g) + ángulo (°) + opcional rozamiento (μ) y fuerza (N)
  → ``calculadora_dinamica_newton_general``.
- **Polea / máquina de Atwood**: círculo superior (polea) + 2 bloques o 2 masas (kg/g)
  → ``despeje_de_formulas`` (``tema="dos_pesos_en_una_polea"``).
- **Bloque sobre superficie horizontal con fuerza y/o rozamiento**: rectángulo + suelo + masa (kg) + fuerza (N) + opcional μ
  → ``calculadora_dinamica_newton_general`` (``angulo_plano_deg=0.0``).
- **Tiro parabólico / proyectil**: trayectoria curva o vector lanzamiento + velocidad (m/s, km/h) + ángulo (°)
  → ``despeje_de_formulas`` (``tema="parabolico"``).
- **Sistema masa–muelle**: bloque/muelle + constante elástica k (N/m) + masa (kg/g)
  → ``despeje_de_formulas`` (``tema="muelle"``).
- **Cargas puntuales**: ≥2 círculos + cargas eléctricas (C, mC, µC/uC, nC, pC) + distancia (m, cm, mm)
  → ``potencial_sistema_carregues_puntuals``.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.errors import InfrastructureError
from academic_core.infrastructure import vision as V

_NUM = r"[-−+]?\d+(?:[.,]\d+)?"

_MASS_RE = re.compile(rf"(?:m\d?\s*=\s*)?(?P<val>{_NUM})\s*(?P<unit>kg|g)\b", re.IGNORECASE)
_FORCE_RE = re.compile(rf"(?:F\d?\s*=\s*)?(?P<val>{_NUM})\s*(?P<unit>kN|N)\b")
_ANGLE_RE = re.compile(rf"(?:[θθαβ]\s*=\s*)?(?P<val>{_NUM})\s*(?:°|º|deg|grados?)", re.IGNORECASE)
_MU_RE = re.compile(rf"(?:μ|µ|mu|u)\s*[cske]?\s*=\s*(?P<val>{_NUM})", re.IGNORECASE)
_VEL_RE = re.compile(rf"(?:v[0o]?\s*=\s*)?(?P<val>{_NUM})\s*(?P<unit>m/s|km/h)\b", re.IGNORECASE)
_SPRING_RE = re.compile(rf"(?:k\s*=\s*)?(?P<val>{_NUM})\s*(?P<unit>kN/m|N/m)\b", re.IGNORECASE)
_CHARGE_RE = re.compile(rf"(?:q\d?\s*=\s*)?(?P<val>{_NUM})\s*(?P<unit>mC|uC|µC|μC|nC|pC|C)\b")
_DIST_RE = re.compile(rf"(?:[drL]\s*=\s*)?(?P<val>{_NUM})\s*(?P<unit>cm|mm|km|m)\b", re.IGNORECASE)

_CHARGE_SCALE = {"C": 1.0, "mC": 1e-3, "uC": 1e-6, "µC": 1e-6, "μC": 1e-6, "nC": 1e-9, "pC": 1e-12}
_DIST_SCALE = {"m": 1.0, "cm": 1e-2, "mm": 1e-3, "km": 1e3}


class FiguraFisicaError(InfrastructureError):
    """No se pudo reconocer un diagrama físico con cotas suficientes en la imagen."""


@dataclass(frozen=True)
class FiguraFisica:
    tipo: str          # "plano_inclinado", "polea_atwood", "bloque_fuerzas", "parabolico", "muelle", "cargas_puntuales"
    op: str            # operación de PhysicsLab
    entry: dict        # entrada lista para physics_desk.solve(op, entry)
    why: str           # explicación legible para el usuario
    avisos: tuple[str, ...] = ()


def _f(s: str) -> float:
    return float(s.replace("−", "-").replace(",", "."))


def _detectar_primitivas(binaria):
    """Detecta triángulos (planos inclinados), círculos (poleas/cargas) y rectángulos (bloques)."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    area_img = h * w
    cerrada = cv2.morphologyEx(binaria, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    cnts, _ = cv2.findContours(cerrada, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    triangulos = 0
    circulos: list[tuple[float, float, float]] = []
    rectangulos: list[tuple[float, float, float, float]] = []

    for cnt in cnts:
        area = float(cv2.contourArea(cnt))
        if area < 280.0 or area > area_img * 0.85:
            continue
        peri = float(cv2.arcLength(cnt, True))
        if peri <= 1e-6:
            continue
        circ = 4.0 * math.pi * area / (peri * peri)
        approx = cv2.approxPolyDP(cnt, 0.025 * peri, True)
        n = len(approx)
        if n == 3 and area >= max(1800.0, area_img * 0.015):
            triangulos += 1
        elif circ >= 0.78 and 10.0 <= cv2.minEnclosingCircle(cnt)[1] <= min(h, w) * 0.28:
            (cx, cy), rad = cv2.minEnclosingCircle(cnt)
            if not any(math.hypot(cx - ox, cy - oy) < max(rad, orad) * 0.85 for ox, oy, orad in circulos):
                circulos.append((float(cx), float(cy), float(rad)))
        elif n == 4 and cv2.isContourConvex(approx) and area >= 600.0:
            x, y, bw, bh = cv2.boundingRect(approx)
            if not any(abs(x - ox) < 12 and abs(y - oy) < 12 for ox, oy, _, _ in rectangulos):
                rectangulos.append((float(x), float(y), float(bw), float(bh)))

    # Comprobar si hay alguna línea horizontal larga (suelo)
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (max(50, w // 4), 1))
    tiene_suelo = bool((cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kh) > 0).sum() > w * 0.25)
    return triangulos, circulos, rectangulos, tiene_suelo


def _leer_texto_diagrama(gris, binaria) -> str:
    """Lee el texto OCR del diagrama combinando psm=11 y recorte de etiquetas sueltas si hace falta."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    palabras = V.palabras(gris, psm=11, idioma="eng")
    # Agrupar por líneas aproximadas en Y para conservar pares "m = 5 kg", "k = 200 N/m", "mu = 0.2"
    palabras_ord = sorted(palabras, key=lambda p: (round(p.caja.y0 / 20), p.caja.x0))
    partes = [p.texto for p in palabras_ord]

    # También pasar psm=6 sobre una copia sin líneas largas horizontales/verticales ni contornos grandes
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (max(55, w // 6), 1))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(55, h // 6)))
    lineas = cv2.bitwise_or(cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kh), cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kv))
    limpia = gris.copy()
    limpia[cv2.dilate(lineas, np.ones((5, 5), np.uint8)) > 0] = 255
    palabras2 = V.palabras(limpia, psm=11, idioma="eng")
    palabras2_ord = sorted(palabras2, key=lambda p: (round(p.caja.y0 / 20), p.caja.x0))
    txt1 = " ".join(partes)
    txt2 = " ".join(p.texto for p in palabras2_ord)
    return f"{txt1}\n{txt2}".strip()


def _extraer_magnitudes(texto: str):
    """Extrae masas (kg), fuerzas (N), ángulos (°), μ, velocidades (m/s), k (N/m), cargas (C) y distancias (m)."""
    # Evitar duplicados exactos por combinar txt1 y txt2: usar la primera línea rica y complementar con la segunda
    lineas = [ln for ln in texto.splitlines() if ln.strip()]
    base = lineas[0] if lineas else ""
    extra = lineas[1] if len(lineas) > 1 else ""

    def _buscar(rx, conv):
        out = [conv(m) for m in rx.finditer(base)]
        if not out and extra:
            out = [conv(m) for m in rx.finditer(extra)]
        return out

    masas = _buscar(_MASS_RE, lambda m: _f(m["val"]) * (1e-3 if m["unit"].lower() == "g" else 1.0))
    fuerzas = _buscar(_FORCE_RE, lambda m: _f(m["val"]) * (1e3 if m["unit"] == "kN" else 1.0))
    angulos = _buscar(_ANGLE_RE, lambda m: _f(m["val"]))
    mus = _buscar(_MU_RE, lambda m: _f(m["val"]))
    vels = _buscar(_VEL_RE, lambda m: _f(m["val"]) / (3.6 if m["unit"].lower() == "km/h" else 1.0))
    ks = _buscar(_SPRING_RE, lambda m: _f(m["val"]) * (1e3 if m["unit"].lower() == "kn/m" else 1.0))
    cargas = _buscar(_CHARGE_RE, lambda m: _f(m["val"]) * _CHARGE_SCALE[m["unit"]])
    # Filtrar distancias que no sean parte de "m/s" o "N/m"
    sin_comp = re.sub(r"\b(?:m/s|N/m|kN/m|m/s2|m/s\^2)\b", " ", base, flags=re.I)
    dists = [_f(m["val"]) * _DIST_SCALE[m["unit"].lower()] for m in _DIST_RE.finditer(sin_comp)]
    if not dists and extra:
        sin_comp2 = re.sub(r"\b(?:m/s|N/m|kN/m|m/s2|m/s\^2)\b", " ", extra, flags=re.I)
        dists = [_f(m["val"]) * _DIST_SCALE[m["unit"].lower()] for m in _DIST_RE.finditer(sin_comp2)]

    return {
        "masas": [v for v in masas if v > 0],
        "fuerzas": fuerzas,
        "angulos": [v for v in angulos if 0.0 < v < 90.0],
        "mus": [v for v in mus if 0.0 <= v < 2.0],
        "vels": [v for v in vels if v > 0],
        "ks": [v for v in ks if v > 0],
        "cargas": [v for v in cargas if v != 0],
        "dists": [v for v in dists if v > 0],
    }


def leer_figura_imagen(datos: bytes) -> FiguraFisica:
    """Reconoce un diagrama físico dibujado en imagen y genera la entrada exacta para PhysicsLab."""
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise FiguraFisicaError("la imagen está vacía")
    if V.tesseract() is None:
        raise FiguraFisicaError("OCR no disponible: instala Tesseract para leer diagramas de Física")

    gris = V.cargar(bytes(datos))
    binaria = V.tinta(gris)
    triangulos, circulos, rectangulos, tiene_suelo = _detectar_primitivas(binaria)
    texto = _leer_texto_diagrama(gris, binaria)
    mag = _extraer_magnitudes(texto)

    # 1. Cargas puntuales (>=2 círculos y >=2 cargas eléctricas + distancia)
    if len(mag["cargas"]) >= 2 and mag["dists"] and (len(circulos) >= 2 or "q" in texto.lower()):
        q1, q2 = mag["cargas"][0], mag["cargas"][1]
        d = mag["dists"][0]
        return FiguraFisica(
            tipo="cargas_puntuales",
            op="potencial_sistema_carregues_puntuals",
            entry={
                "cargas": [
                    {"q": q1, "pos": [0.0, 0.0, 0.0]},
                    {"q": q2, "pos": [d, 0.0, 0.0]},
                ],
                "punto": [d / 2.0, 0.0, 0.0],
            },
            why=f"Diagrama de 2 cargas puntuales reconocido desde foto (q₁ = {q1:g} C, q₂ = {q2:g} C, d = {d:g} m): potencial y campo en el punto medio",
            avisos=("Diagrama físico reconocido desde imagen: revisa signos de cargas y distancia.",),
        )

    # 2. Sistema masa-muelle (constante k en N/m + masa)
    if mag["ks"] and mag["masas"]:
        k_val = mag["ks"][0]
        m_val = mag["masas"][0]
        return FiguraFisica(
            tipo="muelle",
            op="despeje_de_formulas",
            entry={
                "tema": "muelle",
                "constante_N_m": k_val,
                "alargamiento_m": None,
                "fuerza_N": None,
                "energia_elastica_J": None,
                "masa_kg": m_val,
                "periodo_s": None,
                "frecuencia_Hz": None,
                "pulsacion_rad_s": None,
                "pide": "pulsacion_rad_s",
            },
            why=f"Sistema masa–muelle reconocido desde foto (k = {k_val:g} N/m, m = {m_val:g} kg): pulsación, periodo y frecuencia",
            avisos=("Diagrama físico reconocido desde imagen: revisa k y m.",),
        )

    # 3. Polea / máquina de Atwood (círculo arriba + 2 masas)
    if len(mag["masas"]) >= 2 and (circulos or len(rectangulos) >= 2):
        m1, m2 = mag["masas"][0], mag["masas"][1]
        if abs(m1 - m2) > 1e-9:
            return FiguraFisica(
                tipo="polea_atwood",
                op="despeje_de_formulas",
                entry={
                    "tema": "dos_pesos_en_una_polea",
                    "masa_mayor_kg": max(m1, m2),
                    "masa_menor_kg": min(m1, m2),
                    "aceleracion_m_s2": None,
                    "tension_N": None,
                    "lo_que_baja_m": None,
                    "tiempo_en_dos_pesos_en_una_polea_s": None,
                    "velocidad_en_dos_pesos_en_una_polea_m_s": None,
                    "gravedad_m_s2": 9.8,
                    "pide": "aceleracion_m_s2,tension_N",
                },
                why=f"Polea / máquina de Atwood reconocida desde foto (m₁ = {m1:g} kg, m₂ = {m2:g} kg): aceleración y tensión",
                avisos=("Diagrama físico reconocido desde imagen: revisa las dos masas.",),
            )

    # 4. Plano inclinado con bloque (triángulo + masa + ángulo)
    if triangulos >= 1 and mag["masas"] and mag["angulos"]:
        m_val = mag["masas"][0]
        ang = mag["angulos"][0]
        mu = mag["mus"][0] if mag["mus"] else 0.0
        f_ext = mag["fuerzas"][0] if mag["fuerzas"] else 0.0
        return FiguraFisica(
            tipo="plano_inclinado",
            op="calculadora_dinamica_newton_general",
            entry={
                "gravedad_m_s2": 9.80665,
                "masa_kg": m_val,
                "angulo_plano_deg": ang,
                "coeficiente_rozamiento_estatico": mu,
                "coeficiente_rozamiento_cinetico": mu,
                "fuerza_externa_paralela_N": f_ext,
            },
            why=f"Plano inclinado reconocido desde foto (m = {m_val:g} kg, θ = {ang:g}°, μ = {mu:g}, F = {f_ext:g} N): normal, rozamiento y aceleración",
            avisos=("Diagrama físico reconocido desde imagen: revisa masa, ángulo y rozamiento.",),
        )

    # 5. Tiro parabólico / proyectil (velocidad + ángulo, sin triángulo de plano inclinado)
    if mag["vels"] and mag["angulos"] and triangulos == 0:
        v0 = mag["vels"][0]
        ang = mag["angulos"][0]
        return FiguraFisica(
            tipo="parabolico",
            op="despeje_de_formulas",
            entry={
                "tema": "parabolico",
                "velocidad_inicial_en_parabolico_m_s": v0,
                "angulo_en_parabolico_deg": ang,
                "alcance_m": None,
                "altura_maxima_en_parabolico_m": None,
                "tiempo_vuelo_en_parabolico_s": None,
                "gravedad_m_s2": 9.8,
                "pide": "alcance_m",
            },
            why=f"Tiro parabólico reconocido desde foto (v₀ = {v0:g} m/s, θ = {ang:g}°): alcance, altura máxima y tiempo de vuelo",
            avisos=("Diagrama físico reconocido desde imagen: revisa velocidad inicial y ángulo.",),
        )

    # 6. Bloque en superficie horizontal con fuerza y/o rozamiento
    if mag["masas"] and mag["fuerzas"] and (rectangulos or tiene_suelo):
        m_val = mag["masas"][0]
        f_val = mag["fuerzas"][0]
        mu = mag["mus"][0] if mag["mus"] else 0.0
        return FiguraFisica(
            tipo="bloque_fuerzas",
            op="calculadora_dinamica_newton_general",
            entry={
                "gravedad_m_s2": 9.80665,
                "masa_kg": m_val,
                "angulo_plano_deg": 0.0,
                "coeficiente_rozamiento_estatico": mu,
                "coeficiente_rozamiento_cinetico": mu,
                "fuerza_externa_paralela_N": f_val,
            },
            why=f"Bloque horizontal con fuerza reconocido desde foto (m = {m_val:g} kg, F = {f_val:g} N, μ = {mu:g}): normal, rozamiento y aceleración",
            avisos=("Diagrama físico reconocido desde imagen: revisa masa, fuerza y rozamiento.",),
        )

    raise FiguraFisicaError("no se reconoció un diagrama físico con magnitudes suficientes en la imagen")


__all__ = ["FiguraFisica", "FiguraFisicaError", "leer_figura_imagen"]
