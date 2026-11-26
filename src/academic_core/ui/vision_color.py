# SPDX-License-Identifier: MIT
"""CI-16 A10 (§17.7): simular el daltonismo y medir si una paleta se sigue distinguiendo.

Sin dependencias (ni numpy): se usa en las pruebas y para documentar el criterio de las paletas
de `theme.SERIES_DALTONISMO`.

- **Simulación**: matrices de Machado, Oliveira y Fernandes (2009), severidad 1 (dicromacia:
  protanopía, deuteranopía y tritanopía), sobre sRGB **lineal**; el resultado se recorta a [0, 1].
- **Color**: sRGB → XYZ (D65, matriz de IEC 61966-2-1) → CIELAB.
- **Distancia**: ΔE*ab de 1976 (euclídea en CIELAB). Es la métrica más simple; las pruebas la
  contrastan además con la ΔE en CAM02-UCS de `colorspacious` cuando está instalado.

Criterio de `valida_paleta` (fijado antes de elegir las paletas):
- entre cada par de series, ΔE76 ≥ `MIN_ENTRE_SERIES` (15) con visión normal y con cada tipo;
- cada serie a ΔE76 ≥ `MIN_FRENTE_AL_TEXTO` (20) del color del texto, en cada visión;
- contraste WCAG ≥ 4,5:1 sobre cada fondo dado.

Qué **no** es: una garantía de que toda persona con daltonismo distinga los colores (hay
tricromacias anómalas de grados intermedios y la percepción depende de la pantalla); es un
criterio medible y reproducible. Las series se distinguen además por el trazo y el marcador (A9).
"""

from __future__ import annotations

from itertools import combinations

#: Machado et al. (2009), tabla de severidad 1,0; filas sobre RGB lineal
MACHADO = {
    "protanopia": ((0.152286, 1.052583, -0.204868),
                   (0.114503, 0.786281, 0.099216),
                   (-0.003882, -0.048116, 1.051998)),
    "deuteranopia": ((0.367322, 0.860646, -0.227968),
                     (0.280085, 0.672501, 0.047413),
                     (-0.011820, 0.042940, 0.968881)),
    "tritanopia": ((1.255528, -0.076749, -0.178779),
                   (-0.078411, 0.930809, 0.147602),
                   (0.004733, 0.691367, 0.303900)),
}
VISIONES = ("normal", *MACHADO)

MIN_ENTRE_SERIES = 15.0
MIN_FRENTE_AL_TEXTO = 20.0
MIN_CONTRASTE = 4.5

_XYZ = ((0.4124564, 0.3575761, 0.1804375),
        (0.2126729, 0.7151522, 0.0721750),
        (0.0193339, 0.1191920, 0.9503041))
_BLANCO_D65 = (0.95047, 1.0, 1.08883)


def _rgb(hexa: str) -> tuple[float, float, float]:
    h = hexa.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"color no válido: {hexa!r}")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def a_lineal(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lineal(hexa: str) -> tuple[float, float, float]:
    return tuple(a_lineal(c) for c in _rgb(hexa))


def simula(rgb_lineal, vision: str) -> tuple[float, float, float]:
    """RGB lineal tal como lo vería alguien con `vision` (recortado a [0, 1])."""
    if vision == "normal":
        return tuple(rgb_lineal)
    m = MACHADO[vision]
    return tuple(min(1.0, max(0.0, sum(m[i][j] * rgb_lineal[j] for j in range(3))))
                 for i in range(3))


def lab(rgb_lineal) -> tuple[float, float, float]:
    x, y, z = (sum(_XYZ[i][j] * rgb_lineal[j] for j in range(3)) / _BLANCO_D65[i]
               for i in range(3))

    def f(t):
        d = 6 / 29
        return t ** (1 / 3) if t > d ** 3 else t / (3 * d * d) + 4 / 29
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e76(a, b) -> float:
    return sum((p - q) ** 2 for p, q in zip(a, b)) ** 0.5


def distancia(hex_a: str, hex_b: str, vision: str = "normal") -> float:
    """ΔE76 entre dos colores tal como los ve `vision`."""
    return delta_e76(lab(simula(lineal(hex_a), vision)), lab(simula(lineal(hex_b), vision)))


def luminancia(hexa: str) -> float:
    r, g, b = lineal(hexa)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a: str, b: str) -> float:
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def valida_paleta(series, texto: str, fondos) -> list[str]:
    """Los incumplimientos del criterio (vacío si la paleta lo cumple). Falla cerrado: una
    paleta con menos de dos series o un color ilegible no pasa."""
    series = tuple(series)
    if len(series) < 2:
        return ["hacen falta al menos dos series"]
    fallos = []
    for v in VISIONES:
        for a, b in combinations(series, 2):
            d = distancia(a, b, v)
            if d < MIN_ENTRE_SERIES:
                fallos.append(f"{v}: {a} y {b} a ΔE {d:.1f} (< {MIN_ENTRE_SERIES:g})")
        for a in series:
            d = distancia(a, texto, v)
            if d < MIN_FRENTE_AL_TEXTO:
                fallos.append(f"{v}: {a} a ΔE {d:.1f} del texto {texto} (< {MIN_FRENTE_AL_TEXTO:g})")
    for a in series:
        for f in fondos:
            c = contraste(a, f)
            if c < MIN_CONTRASTE:
                fallos.append(f"{a} sobre {f}: {c:.2f}:1 (< {MIN_CONTRASTE:g})")
    return fallos


def peor_par(series, vision: str) -> tuple[float, str, str]:
    """El par de series más cercano para `vision`: (ΔE76, a, b)."""
    return min((distancia(a, b, vision), a, b) for a, b in combinations(tuple(series), 2))


__all__ = ["MACHADO", "MIN_CONTRASTE", "MIN_ENTRE_SERIES", "MIN_FRENTE_AL_TEXTO", "VISIONES",
           "contraste", "delta_e76", "distancia", "lab", "lineal", "luminancia", "peor_par",
           "simula", "valida_paleta"]
