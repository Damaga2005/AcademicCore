"""Constelaciones avanzadas 256-QAM/APSK-16 con mapeo Gray/natural."""
from __future__ import annotations
import enum
import math
from dataclasses import dataclass
from typing import List

# ---------------------------------------------------------------------------
# 1. Modulaciones y Mapeos Avanzados
# ---------------------------------------------------------------------------

class MappingScheme(str, enum.Enum):
    """Esquema de asignación de bits a símbolos."""
    GRAY = "gray"
    NATURAL = "natural"


@dataclass(frozen=True)
class AdvancedConstellationPoint:
    """Punto de constelación con información de bits Gray y Natural."""
    symbol_index: int
    gray_bits: str
    natural_bits: str
    i: float
    q: float


def get_gray_code_table(num_bits: int) -> List[str]:
    """Genera la secuencia reflejada estándar de Gray de longitud 2^num_bits."""
    if num_bits <= 0:
        return [""]
    if num_bits == 1:
        return ["0", "1"]
    sub = get_gray_code_table(num_bits - 1)
    return ["0" + s for s in sub] + ["1" + s for s in reversed(sub)]


def generate_qam256_points() -> List[AdvancedConstellationPoint]:
    """Genera la constelación 256-QAM rectangular (16x16) normalizada a Es=1."""
    # Niveles 1D: -15, -13, -11, ..., +15
    # Potencia media 1D: E[x^2] = (16^2 - 1) / 3 = 255 / 3 = 85.
    # Potencia media 2D: Es = 85 + 85 = 170.
    norm = 1.0 / math.sqrt(170.0)
    levels = [(-15.0 + 2.0 * k) * norm for k in range(16)]

    gray_4 = get_gray_code_table(4)
    nat_4 = [f"{k:04b}" for k in range(16)]

    pts: List[AdvancedConstellationPoint] = []
    s_idx = 0
    for r_idx, q_val in enumerate(levels):
        for c_idx, i_val in enumerate(levels):
            g_bits = gray_4[c_idx] + gray_4[r_idx]
            n_bits = nat_4[c_idx] + nat_4[r_idx]
            pts.append(
                AdvancedConstellationPoint(
                    symbol_index=s_idx,
                    gray_bits=g_bits,
                    natural_bits=n_bits,
                    i=i_val,
                    q=q_val,
                )
            )
            s_idx += 1
    return pts


def generate_apsk16_points(radius_ratio_gamma: float = 2.6) -> List[AdvancedConstellationPoint]:
    """Genera la constelación 16-APSK estándar de satélite (DVB-S2).
    
    Consta de 2 anillos concéntricos:
    - Anillo interno: 4 puntos a R1 con ángulos pi/4, 3pi/4, 5pi/4, 7pi/4.
    - Anillo externo: 12 puntos a R2 = gamma * R1 con espaciado uniforme pi/6.
    """
    gamma = max(1.5, min(4.0, radius_ratio_gamma))
    # Potencia media Es = (4*R1^2 + 12*R2^2)/16 = R1^2 * (4 + 12*gamma^2)/16 = 1
    r1 = math.sqrt(16.0 / (4.0 + 12.0 * (gamma ** 2)))
    r2 = gamma * r1

    pts: List[AdvancedConstellationPoint] = []
    gray_table = get_gray_code_table(4)

    # 4 puntos internos
    for k in range(4):
        theta = (2.0 * math.pi * k / 4.0) + (math.pi / 4.0)
        pts.append(
            AdvancedConstellationPoint(
                symbol_index=k,
                gray_bits=gray_table[k],
                natural_bits=f"{k:04b}",
                i=r1 * math.cos(theta),
                q=r1 * math.sin(theta),
            )
        )

    # 12 puntos externos
    for k in range(12):
        theta = (2.0 * math.pi * k / 12.0) + (math.pi / 12.0)
        s_idx = 4 + k
        pts.append(
            AdvancedConstellationPoint(
                symbol_index=s_idx,
                gray_bits=gray_table[s_idx],
                natural_bits=f"{s_idx:04b}",
                i=r2 * math.cos(theta),
                q=r2 * math.sin(theta),
            )
        )

    return pts


