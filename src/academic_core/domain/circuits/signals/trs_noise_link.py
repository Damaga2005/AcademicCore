# SPDX-License-Identifier: MIT
"""Ruido de receptor y balance de enlace (nombre heredado trs_noise_link.py).

El prefijo heredado "trs_" no corresponde a Tractament del Senyal (230918): este módulo es de ruido de receptor / comunicaciones.

Cobreix el temari de soroll i enllaços de ràdio de TRS (ETSETB / UPC):
- Model de soroll tèrmic AWGN: N0 = k * T, N = k * T * B.
- Factor de soroll (F), Figura de soroll (NF en dB) i Temperatura equivalent Te.
- Fórmula de cascada de Friis per a cadenes d'etapes RF (LNA, filtre, mesclador, etc.).
- Balanç d'enllaç complet (Link Budget):
  * Potència transmesa Ptx, PIRE / EIRP.
  * Pèrdues d'espai lliure de Friis Lfs = 32.44 + 20*log10(d_km) + 20*log10(f_MHz).
  * Potència rebuda Prx, sensibilitat de receptor, pis de soroll N_floor.
  * Marge de desvaniment (Fade Margin) i viabilitat de l'enllaç.
  * Figura de mèrit G/T (dB/K).
  * Cascada de nivells de potència pas a pas per al diagrama waterfall.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple


# Constants físiques universals
BOLTZMANN_K: float = 1.380649e-23  # J/K
T0_STANDARD: float = 290.0          # K (temperatura de referència estàndard IEEE)
LIGHT_SPEED: float = 299792458.0    # m/s

LINK_BUDGET_ASSUMPTIONS: Tuple[str, ...] = (
    "Propagacion en espacio libre (Friis); sin obstruccion ni reflexiones del terreno.",
    "Temperatura de antena Ta dada por el usuario; Te del receptor desde la NF a 290 K.",
    "Perdidas de Rx/Tx y misc_losses_db son terminos agregados dados por el usuario.",
    "No modela por separado: perdidas feeder previas al LNA, desajuste de polarizacion, gases/lluvia, clutter, fading multitrayecto ni disponibilidad estadistica.",
    "El margen es determinista: fade_margin >= 0 dB equivale a enlace viable.",
)


# ---------------------------------------------------------------------------
# Ruido i Cascada de Friis
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StageNoise:
    """Etapa d'una cadena de recepció o transmissió."""

    name: str
    gain_db: float
    noise_figure_db: float
    physical_temp_k: float = T0_STANDARD

    @property
    def gain_linear(self) -> float:
        return 10.0 ** (self.gain_db / 10.0)

    def noise_factor_at(self, t0: float = T0_STANDARD) -> float:
        """Factor de ruido referido a la temperatura de referencia ``t0``.

        Para un atenuador pasivo a temperatura fisica Tp: F = 1 + (L - 1) * (Tp / t0),
        con L = 1/G >= 1 (gain_db <= 0). Para el resto de etapas, F se deriva de
        la NF declarada (entendida como medida a ``t0``): F = 10^(NF/10).
        """
        if t0 <= 0:
            raise ValueError("La temperatura de referencia t0 debe ser estrictamente positiva.")
        if self.gain_db < 0 and abs(self.noise_figure_db - abs(self.gain_db)) < 1e-3:
            loss_lin = 10.0 ** (abs(self.gain_db) / 10.0)
            return 1.0 + (loss_lin - 1.0) * (self.physical_temp_k / t0)
        return 10.0 ** (self.noise_figure_db / 10.0)

    def equivalent_temp_at(self, t0: float = T0_STANDARD) -> float:
        """Temperatura equivalente de ruido referida a ``t0``: Te = t0 * (F(t0) - 1)."""
        return t0 * (self.noise_factor_at(t0) - 1.0)

    @property
    def noise_factor(self) -> float:
        return self.noise_factor_at(T0_STANDARD)

    @property
    def equivalent_temp_k(self) -> float:
        return self.equivalent_temp_at(T0_STANDARD)


@dataclass(frozen=True)
class FriisCascadeReport:
    """Informe analític de la fórmula de cascada de Friis."""

    total_gain_db: float
    total_gain_linear: float
    cascade_noise_factor: float
    cascade_noise_figure_db: float
    cascade_equivalent_temp_k: float
    stage_contributions_db: List[float]
    reference_temp_k: float = T0_STANDARD


def compute_friis_cascade(
    stages: Sequence[StageNoise],
    t0: float = T0_STANDARD,
) -> FriisCascadeReport:
    """Aplica la fórmula de cascada de Friis per a soroll i temperatura equivalent.

    F_casc = F1 + (F2 - 1)/G1 + (F3 - 1)/(G1*G2) + ...
    Te_casc = Te1 + Te2/G1 + Te3/(G1*G2) + ...
    """
    if not stages:
        raise ValueError("Cal especificar com a mínim una etapa per a la cascada de Friis.")
    if t0 <= 0:
        raise ValueError("La temperatura de referencia t0 debe ser estrictamente positiva.")

    total_gain_lin = 1.0
    total_gain_db = 0.0
    f_casc = 0.0
    te_casc = 0.0
    accum_gain = 1.0
    stage_contribs: List[float] = []

    for i, st in enumerate(stages):
        f_i = st.noise_factor_at(t0)
        te_i = st.equivalent_temp_at(t0)

        if i == 0:
            contrib_f = f_i
            contrib_te = te_i
        else:
            contrib_f = (f_i - 1.0) / accum_gain
            contrib_te = te_i / accum_gain

        f_casc += contrib_f
        te_casc += contrib_te
        stage_contribs.append(10.0 * math.log10(max(1e-12, contrib_f)))

        accum_gain *= st.gain_linear
        total_gain_lin *= st.gain_linear
        total_gain_db += st.gain_db

    nf_casc_db = 10.0 * math.log10(max(1.0, f_casc))

    return FriisCascadeReport(
        total_gain_db=total_gain_db,
        total_gain_linear=total_gain_lin,
        cascade_noise_factor=f_casc,
        cascade_noise_figure_db=nf_casc_db,
        cascade_equivalent_temp_k=te_casc,
        stage_contributions_db=stage_contribs,
        reference_temp_k=t0,
    )


# ---------------------------------------------------------------------------
# Balanç d'Enllaç i Propagació (Link Budget)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LinkBudgetParameters:
    """Paràmetres complets per al càlcul d'un balanç d'enllaç de ràdio."""

    ptx_dbm: float
    gtx_dbi: float
    tx_losses_db: float
    distance_km: float
    frequency_mhz: float
    grx_dbi: float
    rx_losses_db: float
    bandwidth_hz: float
    rx_noise_figure_db: float
    required_snr_db: float
    antenna_temp_k: float = T0_STANDARD
    misc_losses_db: float = 0.0  # pèrdues addicionals per pluja, desalineament, etc.


@dataclass(frozen=True)
class LinkBudgetReport:
    """Informe detallat de balanç d'enllaç."""

    eirp_dbm: float
    free_space_loss_db: float
    wavelength_m: float
    prx_dbm: float
    thermal_noise_floor_dbm: float
    system_temp_k: float
    g_over_t_dbk: float
    receiver_sensitivity_dbm: float
    fade_margin_db: float
    link_viable: bool
    level_waterfall: List[Tuple[str, float]]
    assumptions: Tuple[str, ...] = ()


def compute_free_space_path_loss(distance_km: float, frequency_mhz: float) -> float:
    """Calcula la pèrdua d'espai lliure de Friis en dB.

    Lfs(dB) = 32.44 + 20*log10(d_km) + 20*log10(f_MHz)
    """
    if distance_km <= 0 or frequency_mhz <= 0:
        raise ValueError("La distància i la freqüència han de ser estrictament positives.")
    return 32.44 + 20.0 * math.log10(distance_km) + 20.0 * math.log10(frequency_mhz)


def compute_link_budget(params: LinkBudgetParameters) -> LinkBudgetReport:
    """Calcula el balanç d'enllaç complet amb cascada de potències i marge de desvaniment."""
    if params.bandwidth_hz <= 0:
        raise ValueError("L'amplada de banda (bandwidth_hz) ha de ser estrictament positiva.")
    if params.antenna_temp_k < 0:
        raise ValueError("antenna_temp_k debe ser >= 0 K.")
    if params.rx_noise_figure_db < 0:
        raise ValueError("rx_noise_figure_db debe ser >= 0 dB (F >= 1).")

    # Longitud d'ona lambda = c / f
    f_hz = params.frequency_mhz * 1e6
    lam = LIGHT_SPEED / f_hz

    # PIRE / EIRP = Ptx + Gtx - Ltx
    eirp = params.ptx_dbm + params.gtx_dbi - params.tx_losses_db

    # Pèrdua en espai lliure
    lfs = compute_free_space_path_loss(params.distance_km, params.frequency_mhz)

    # Potència rebuda Prx = EIRP + Grx - Lfs - Lmisc - Lrx
    prx = eirp + params.grx_dbi - lfs - params.misc_losses_db - params.rx_losses_db

    # Temperatura equivalent del receptor Te_rx = T0 * (10^(NF/10) - 1)
    f_lin = 10.0 ** (params.rx_noise_figure_db / 10.0)
    te_rx = T0_STANDARD * (f_lin - 1.0)

    # Temperatura de sistema Tsys = Ta + Te_rx (aproximat sense cable intermedi)
    t_sys = params.antenna_temp_k + te_rx

    # G/T de l'estació receptora: Grx - 10*log10(Tsys)
    g_over_t = params.grx_dbi - 10.0 * math.log10(max(1.0, t_sys))

    # Pis de soroll tèrmic en l'amplada de banda B:
    # N = k * Tsys * B  (en W) -> en dBm: 10*log10(k*Tsys*B) + 30
    noise_power_w = BOLTZMANN_K * t_sys * params.bandwidth_hz
    noise_floor_dbm = 10.0 * math.log10(max(1e-25, noise_power_w)) + 30.0

    # Sensibilitat del receptor = Pis de soroll + SNR requerida
    p_sens = noise_floor_dbm + params.required_snr_db

    # Marge de desvaniment (Fade Margin) = Prx - Sensibilitat
    fade_margin = prx - p_sens
    viable = fade_margin >= 0.0

    # Construcció de la cascada de potències per al gràfic waterfall (nivell acumulatiu en dBm)
    waterfall = [
        ("P_tx", params.ptx_dbm),
        ("Sortida Tx (Tx Loss)", params.ptx_dbm - params.tx_losses_db),
        ("PIRE / EIRP (+G_tx)", eirp),
        ("Camí (-L_fs)", eirp - lfs),
        ("Entrada Rx (+G_rx)", eirp - lfs + params.grx_dbi),
        ("P_rx Final (-Rx Loss)", prx),
        ("Sensibilitat", p_sens),
    ]

    return LinkBudgetReport(
        eirp_dbm=eirp,
        free_space_loss_db=lfs,
        wavelength_m=lam,
        prx_dbm=prx,
        thermal_noise_floor_dbm=noise_floor_dbm,
        system_temp_k=t_sys,
        g_over_t_dbk=g_over_t,
        receiver_sensitivity_dbm=p_sens,
        fade_margin_db=fade_margin,
        link_viable=viable,
        level_waterfall=waterfall,
        assumptions=LINK_BUDGET_ASSUMPTIONS,
    )
