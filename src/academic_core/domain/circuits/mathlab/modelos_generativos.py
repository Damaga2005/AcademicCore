# SPDX-License-Identifier: MIT
"""Vae y gan, en el bloque escindido de ``aprende.py`` (§17).

Spec: MATH_LAB ML-19, bloque 13 (§8.2 O) (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``aprende.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: ResultadoVAE, vae_perdida, ResultadoGAN, gan_perdida.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.aprende_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class ResultadoVAE:
    kl_divergencia: float
    reconstruccion_mse: float
    perdida_total: float
    kl_por_dimension: list[float]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"Pérdida de un VAE:\n"
            f"  Pérdida Total = {self.perdida_total:.6f}\n"
            f"  Reconstrucción (MSE) = {self.reconstruccion_mse:.6f}\n"
            f"  Divergencia KL = {self.kl_divergencia:.6f}\n"
            f"  KL por dimensión: {[round(x, 4) for x in self.kl_por_dimension]}"
        )


def vae_perdida(mu: list[float], logvar: list[float], x: list[float],
                 x_recuperado: list[float], trace: Trace | None = None) -> ResultadoVAE:
    """Calcula la función de pérdida del VAE: Reconstrucción MSE + Divergencia KL analítica."""
    trace = trace if trace is not None else Trace()
    if len(mu) != len(logvar):
        raise _error("BAD_INPUT", "mu y logvar deben tener la misma dimensión latente")
    if len(x) != len(x_recuperado):
        raise _error("BAD_INPUT", "x y x_recuperado deben tener la misma dimensión observable")

    # KL Divergence: -0.5 * sum(1 + log(sigma^2) - mu^2 - sigma^2)
    kl_dims: list[float] = []
    for m, lv in zip(mu, logvar):
        sigma2 = math.exp(lv)
        k = -0.5 * (1.0 + lv - (m ** 2) - sigma2)
        kl_dims.append(k)

    kl_total = sum(kl_dims)
    trace.metodo("vae.perdida", f"Pérdida VAE (Reconstrucción MSE + Divergencia KL: D_KL={kl_total:.6f})",
                 why="Divergencia analítica entre Gaussiana diagonal y prior N(0, I)")

    # MSE Reconstrucción
    mse_total = sum((xi - xr) ** 2 for xi, xr in zip(x, x_recuperado)) / len(x)
    trace.regla("vae.mse", f"MSE Reconstrucción = {mse_total:.6f}")

    total = mse_total + kl_total

    # Verificación: D_KL >= 0 (propiedad matemática fundamental de Kullback-Leibler)
    verificado = kl_total >= -1e-9 and mse_total >= 0.0
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "no-negatividad estricta de la divergencia de Kullback-Leibler",
        f"KL={kl_total:.4f}, MSE={mse_total:.4f}"
    )

    return ResultadoVAE(kl_total, mse_total, total, kl_dims, trace, sello)


@dataclass(frozen=True)
class ResultadoGAN:
    loss_discriminador: float
    loss_generador: float
    prob_real_media: float
    prob_fake_media: float
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"Pérdida de una GAN:\n"
            f"  Pérdida Discriminador = {self.loss_discriminador:.6f}\n"
            f"  Pérdida Generador (no-saturante) = {self.loss_generador:.6f}\n"
            f"  D(x_real) promedio = {self.prob_real_media:.4f}\n"
            f"  D(G(z)) promedio = {self.prob_fake_media:.4f}"
        )


def gan_perdida(d_real: list[float], d_fake: list[float], eps: float = 1e-12,
                trace: Trace | None = None) -> ResultadoGAN:
    """Calcula las pérdidas minimax / no-saturantes de Discriminador y Generador en GANs."""
    trace = trace if trace is not None else Trace()
    if not d_real or not d_fake:
        raise _error("BAD_INPUT", "d_real y d_fake no pueden ser listas vacías")

    def _clamp(p: float) -> float:
        return max(eps, min(1.0 - eps, float(p)))

    # Loss D: - [ E[log D(x)] + E[log(1 - D(G(z)))] ]
    ld_real = -sum(math.log(_clamp(p)) for p in d_real) / len(d_real)
    ld_fake = -sum(math.log(1.0 - _clamp(p)) for p in d_fake) / len(d_fake)
    loss_d = ld_real + ld_fake

    # Loss G (heurística no-saturante): - E[log D(G(z))]
    loss_g = -sum(math.log(_clamp(p)) for p in d_fake) / len(d_fake)

    p_real_mean = sum(d_real) / len(d_real)
    p_fake_mean = sum(d_fake) / len(d_fake)

    trace.metodo("gan.perdidas", "cálculo de pérdidas minimax no-saturantes de GAN",
                 why="evaluación de entropía cruzada binaria en generador y discriminador")
    trace.regla("gan.valores",
                f"Loss_D = {loss_d:.4f} (real={ld_real:.4f}, fake={ld_fake:.4f}), Loss_G = {loss_g:.4f}")

    verificado = loss_d >= 0.0 and loss_g >= 0.0
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "no-negatividad de entropía cruzada binaria en [0, 1]",
        f"L_D={loss_d:.4f}, L_G={loss_g:.4f}"
    )

    return ResultadoGAN(loss_d, loss_g, p_real_mean, p_fake_mean, trace, sello)
