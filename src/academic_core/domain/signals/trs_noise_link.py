# SPDX-License-Identifier: MIT
"""Ruido de receptor y balance de enlace (nombre heredado trs_noise_link.py).

El prefijo heredado "trs_" no corresponde a Tractament del Senyal (230918): este módulo es de ruido de receptor / comunicaciones.

Cobreix el temari de soroll i enllaços de ràdio de TRS (ETSETB / UPC):
- Model de soroll tèrmic AWGN: N0 = k * T, N = k * T * B.
- Factor de soroll (F), Figura de soroll (NF en dB) i Temperatura equivalent Te.
- Fórmula de cascada de Friis per a cadenes d'etapes RF (LNA, filtre, mesclador, etc.).
- Balanç d'enllaç complet (Link Budget):
  * Potència transmesa Ptx, PIRE / EIRP.
  * Pèrdues d'espai lliure de Friis Lfs = 20*log10(4*pi*d/lambda) (exacta).
  * Potència rebuda Prx, sensibilitat de receptor, pis de soroll N_floor.
  * Marge de desvaniment (Fade Margin) i viabilitat de l'enllaç.
  * Figura de mèrit G/T (dB/K).
  * Cascada de nivells de potència pas a pas per al diagrama waterfall.

Contrato canónico (SIG-GAP-07, 2026-12-20): el motor de enlace y ruido es
``domain/circuits/satcom`` (Decimal, AerospaceLab; SIGNALS_LAB §38).  Este
módulo es un adaptador flotante:

* cascada de Friis: ``satcom.noise.friis_noise_factor`` (hasta 64 etapas,
  F >= 1, admite etapas sin ruido); Te = t0·(F − 1);
* pérdida de espacio libre exacta 20·log10(4πd/λ): ``satcom.link.fspl_db``
  (antes 32.44 + 20 log d + 20 log f, que se separa 0,0078 dB);
* EIRP, potencia recibida en la entrada del LNA, G/T y kTB:
  ``satcom.link`` y ``satcom.noise``.  G/T en el plano del canónico, la
  entrada del LNA: G/T = Grx − Lrx − 10·log10(Tsys).  El canónico omitía
  −Lrx en el código (AE-1, corregido el 2026-12-20), y por eso el G/T
  histórico de Signals no restaba Lrx; ahora sí lo resta.

Lo propio de SignalsLab es la conversión NF → F → Te a la temperatura de
referencia t0 (con el atenuador pasivo a su temperatura física), la
sensibilidad y el margen, y la cascada de niveles para el diagrama.
Rechazos del contrato canónico: pérdidas negativas, más de 64 etapas en la
cascada, NF < 0 dB y Tsys = 0 K (receptor sin ruido: el suelo de ruido sería −∞).
Antes se recortaba en silencio a 1e-25 W y a Tsys ≥ 1 K.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import List, Sequence, Tuple

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.certified import satcom_link as _cr_sat
from academic_core.domain.circuits.satcom import link as _sat_link
from academic_core.domain.circuits.satcom import noise as _sat_noise
from academic_core.domain.circuits.satcom.antennas import Antenna as _Antenna
from academic_core.domain.circuits.satcom.constants import boltzmann_k as _boltzmann_k
from academic_core.domain.circuits.satcom.losses import LossEntry as _LossEntry


# Constants físiques universals
BOLTZMANN_K: float = float(_boltzmann_k())  # J/K, SI 2019 exact (satcom.constants)
T0_STANDARD: float = 290.0          # K (temperatura de referència estàndard IEEE)
LIGHT_SPEED: float = 299792458.0    # m/s

LINK_BUDGET_ASSUMPTIONS: Tuple[str, ...] = (
    "Propagacion en espacio libre (Friis); sin obstruccion ni reflexiones del terreno.",
    "Temperatura de antena Ta dada por el usuario; Te del receptor desde la NF a 290 K.",
    "Perdidas de Rx/Tx y misc_losses_db son terminos agregados dados por el usuario.",
    "No modela por separado: perdidas feeder previas al LNA, desajuste de polarizacion, gases/lluvia, clutter, fading multitrayecto ni disponibilidad estadistica.",
    "El margen es determinista: fade_margin >= 0 dB equivale a enlace viable.",
    "Motor canónico satcom (Decimal): Prx y G/T en la entrada del LNA, G/T = Grx − Lrx − 10·log10(Tsys) (AE-1 corregido); FSPL exacta 20·log10(4πd/λ).",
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
        """10^(G/10), correctly rounded (2026-12-21; was 10.0 ** (G/10) in float)."""
        10.0 ** (self.gain_db / 10.0)  # keeps the float domain: OverflowError beyond ~3083 dB
        return _cr_sat.db_to_linear(self.gain_db)

    @property
    def is_passive_attenuator(self) -> bool:
        """G < 0 and |NF − |G|| < 1e-3 dB, decided on the exact values (2026-12-21: was a float
        subtraction, which could flip at the 1e-3 boundary)."""
        return _cr_sat.is_passive_attenuator(self.gain_db, self.noise_figure_db)

    def noise_factor_at(self, t0: float = T0_STANDARD) -> float:
        """Factor de ruido referido a la temperatura de referencia ``t0``.

        Para un atenuador pasivo a temperatura fisica Tp: F = 1 + (L - 1) * (Tp / t0),
        con L = 1/G >= 1 (gain_db <= 0). Para el resto de etapas, F se deriva de
        la NF declarada (entendida como medida a ``t0``): F = 10^(NF/10).
        Valor correctamente redondeado de la definición exacta (``certified.satcom_link``,
        2026-12-21), con la decisión de atenuador exacta (``is_passive_attenuator``).
        """
        if t0 <= 0:
            raise ValueError("La temperatura de referencia t0 debe ser estrictamente positiva.")
        self._float_domain()
        return _cr_sat.stage_noise_factor(self.gain_db, self.noise_figure_db, self.physical_temp_k, t0)

    def _float_domain(self) -> None:
        # the float API's domain: 10.0 ** (x/10) raises OverflowError beyond ~3083 dB
        10.0 ** (abs(self.gain_db) / 10.0)
        10.0 ** (self.noise_figure_db / 10.0)

    def equivalent_temp_at(self, t0: float = T0_STANDARD) -> float:
        """Temperatura equivalente de ruido referida a ``t0``: Te = t0·(F(t0) − 1), formada como t0·E
        sin la cancelación de F − 1 y correctamente redondeada (2026-12-21)."""
        if t0 <= 0:
            raise ValueError("La temperatura de referencia t0 debe ser estrictamente positiva.")
        self._float_domain()
        return _cr_sat.stage_equivalent_temp(self.gain_db, self.noise_figure_db, self.physical_temp_k, t0)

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


def _d(x: float) -> Decimal:
    # exact binary value of the float (Decimal(repr(x)) would move it by up to 0.5 ulp)
    return Decimal(float(x))


def _canon(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ControlError as exc:
        raise ValueError(str(exc)) from exc


def _canonical_cascade_terms(gains_lin: Sequence[float], temps_k: Sequence[float], t0: float) -> List[Decimal]:
    """Friis terms (Te_i/t0)/(G_1…G_{i−1}) from ``satcom.noise.friis_excess_terms``.

    Each stage enters by its excess factor E_i = Te_i/t0 >= 0 (the passive
    attenuator's Te at its physical temperature), never as F_i = 1 + E_i, so a
    low-noise stage keeps its full precision: the form has no cancellation and
    is what makes the float bound of ``compute_friis_cascade`` provable
    (SIGNALS_FLOAT_DECIMAL_BOUND.md).  A noiseless stage gives an exact zero term."""
    stages = []
    for g, t in zip(gains_lin, temps_k):
        if not (math.isfinite(g) and g > 0.0):
            raise ValueError("stage gains must be finite and > 0 (linear)")
        if not math.isfinite(t) or t < 0.0:
            raise ValueError("stage noise temperatures must be finite and >= 0 K")
        with localcontext() as ctx:
            ctx.prec = 50  # the engine's working precision (one rounding of Te_i/t0)
            stages.append((_d(t) / _d(t0), _d(g)))
    return list(_canon(_sat_noise.friis_excess_terms, tuple(stages)))


def compute_friis_cascade(
    stages: Sequence[StageNoise],
    t0: float = T0_STANDARD,
) -> FriisCascadeReport:
    """Cascada de Friis delegada en ``satcom.noise.friis_excess_terms`` (AE-12).

    Términos T_i = (Te_i/t0)/(G_1·…·G_{i−1}) >= 0 del motor canónico; F_casc = 1 + Σ T_i y
    Te_casc = t0·Σ T_i (= Te1 + Te2/G1 + …).  La contribución de la etapa i es T_i (la primera, 1 + T_1);
    si es exactamente 0 (etapa sin ruido tras la primera) su valor en dB es −inf (antes −120 dB).
    Todas las operaciones actúan sobre números no negativos: F, Te y la ganancia total salen con ≤ 1 ulp
    para toda entrada válida (demostración en SIGNALS_FLOAT_DECIMAL_BOUND.md).  Hasta el 2026-12-20 se
    usaba F_i = 1 + Te_i/t0 y Te = t0·(F − 1), que cancela cuando F ≈ 1.
    """
    if not stages:
        raise ValueError("Cal especificar com a mínim una etapa per a la cascada de Friis.")
    if t0 <= 0:
        raise ValueError("La temperatura de referencia t0 debe ser estrictamente positiva.")
    gains = [st.gain_linear for st in stages]
    temps = [st.equivalent_temp_at(t0) for st in stages]
    _canonical_cascade_terms(gains, temps, t0)  # canonical engine: domain and delegation
    # Every value below is the correctly rounded value of the exact cascade defined from the dB data
    # (10^(dB/10) exact, Σ G_dB exact), certified per call (certified.satcom_link, 2026-12-21).
    r = _cr_sat.friis_from_db([(st.gain_db, st.noise_figure_db, st.physical_temp_k) for st in stages], t0)
    return FriisCascadeReport(
        total_gain_db=r.total_gain_db,
        total_gain_linear=r.total_gain_linear,
        cascade_noise_factor=r.noise_factor,
        cascade_noise_figure_db=r.noise_figure_db,
        cascade_equivalent_temp_k=r.equivalent_temp_k,
        stage_contributions_db=r.contributions_db,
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


def _loss(value_db: float, label: str) -> Decimal:
    if not math.isfinite(value_db) or value_db < 0.0:
        raise ValueError(f"{label} must be a finite loss >= 0 dB (canonical satcom contract)")
    return _d(value_db)


def _leg(params: "LinkBudgetParameters | None", distance_km: float, frequency_mhz: float,
         tsys_k: float | None = None):
    """Canonical ``satcom.link.LinkLeg`` for the Signals parameters (powers in W)."""
    if not (math.isfinite(distance_km) and math.isfinite(frequency_mhz)) or distance_km <= 0 or frequency_mhz <= 0:
        raise ValueError("La distància i la freqüència han de ser estrictament positives.")
    kw = dict(direction="downlink", ptx_w=Decimal(1), tx_antenna=_Antenna(gain_dbi=Decimal(0)),
              ltx_db=Decimal(0), freq_hz=_d(frequency_mhz) * Decimal(1000000),
              distance_m=_d(distance_km) * Decimal(1000), rx_antenna=_Antenna(gain_dbi=Decimal(0)),
              tsys_k=Decimal(290))
    if params is not None:
        kw.update(
            ptx_w=_d(10.0 ** ((params.ptx_dbm - 30.0) / 10.0)),
            tx_antenna=_Antenna(gain_dbi=_d(params.gtx_dbi)),
            ltx_db=_loss(params.tx_losses_db, "tx_losses_db"),
            rx_antenna=_Antenna(gain_dbi=_d(params.grx_dbi)),
            lrx_db=_loss(params.rx_losses_db, "rx_losses_db"),
            losses=((_LossEntry("miscellaneous", _loss(params.misc_losses_db, "misc_losses_db")),)
                    if params.misc_losses_db else ()),
            bandwidth_hz=_d(params.bandwidth_hz),
            tsys_k=_d(tsys_k),
        )
    return _canon(_sat_link.LinkLeg, **kw)


def compute_free_space_path_loss(distance_km: float, frequency_mhz: float) -> float:
    """Pèrdua d'espai lliure de Friis en dB, exacta: 20·log10(4πd/λ).

    Delegada en ``satcom.link.fspl_db``.  La forma 32.44 + 20 log d_km +
    20 log f_MHz que hi havia abans és una aproximació que se'n separa
    0,0078 dB (32.4478 és la constant exacta amb c = 299 792 458 m/s).
    """
    if not (math.isfinite(distance_km) and math.isfinite(frequency_mhz)) or distance_km <= 0 or frequency_mhz <= 0:
        raise ValueError("La distància i la freqüència han de ser estrictament positives.")
    _canon(_sat_link.fspl_db, _leg(None, distance_km, frequency_mhz))
    return _cr_sat.fspl_db(distance_km, frequency_mhz)  # correctly rounded (2026-12-21)


def compute_link_budget(params: LinkBudgetParameters) -> LinkBudgetReport:
    """Balanç d'enllaç delegat en ``satcom.link`` / ``satcom.noise`` (contracte al docstring del mòdul)."""
    if not math.isfinite(params.bandwidth_hz) or params.bandwidth_hz <= 0:
        raise ValueError("L'amplada de banda (bandwidth_hz) ha de ser estrictament positiva.")
    if not math.isfinite(params.antenna_temp_k) or params.antenna_temp_k < 0:
        raise ValueError("antenna_temp_k debe ser >= 0 K.")
    if not math.isfinite(params.rx_noise_figure_db) or params.rx_noise_figure_db < 0:
        raise ValueError("rx_noise_figure_db debe ser >= 0 dB (F >= 1).")
    for name in ("ptx_dbm", "gtx_dbi", "grx_dbi", "required_snr_db"):
        if not math.isfinite(getattr(params, name)):
            raise ValueError(f"{name} must be finite")

    # Te del receptor (convención de SignalsLab: NF referida a T0 = 290 K) y Tsys
    # Te = T0·(10^(NF/10) − 1) como T0·expm1(NF·ln10/10): la resta cancelaba para NF pequeña (2026-12-21)
    te_rx = T0_STANDARD * math.expm1(params.rx_noise_figure_db * math.log(10.0) / 10.0)
    t_sys = params.antenna_temp_k + te_rx
    if t_sys <= 0.0:
        raise ValueError("Tsys = 0 K (NF = 0 dB y Ta = 0 K): receptor sin ruido, suelo de ruido −∞")

    leg = _leg(params, params.distance_km, params.frequency_mhz, t_sys)
    # canonical engine: domain checks and delegation contract
    _canon(_sat_link.received_power_dbw, leg)
    _canon(_sat_link.g_over_t_dbk, leg)
    _canon(_sat_noise.noise_power_w, _d(t_sys), _d(params.bandwidth_hz))
    # values: each one correctly rounded from the dB data (certified.satcom_link, 2026-12-21)
    r = _cr_sat.link_budget(
        ptx_dbm=params.ptx_dbm, gtx_dbi=params.gtx_dbi, ltx_db=params.tx_losses_db, distance_km=params.distance_km,
        frequency_mhz=params.frequency_mhz, grx_dbi=params.grx_dbi, lrx_db=params.rx_losses_db,
        misc_db=params.misc_losses_db, bandwidth_hz=params.bandwidth_hz, nf_db=params.rx_noise_figure_db,
        snr_db=params.required_snr_db, ta_k=params.antenna_temp_k, t0=T0_STANDARD)

    waterfall = [
        ("P_tx", params.ptx_dbm),
        ("Sortida Tx (Tx Loss)", r.after_tx_loss_dbm),
        ("PIRE / EIRP (+G_tx)", r.eirp_dbm),
        ("Camí (-L_fs)", r.after_path_dbm),
        ("Entrada Rx (+G_rx)", r.after_rx_antenna_dbm),
        ("P_rx Final (-Rx Loss)", r.prx_dbm),
        ("Sensibilitat", r.sensitivity_dbm),
    ]

    return LinkBudgetReport(
        eirp_dbm=r.eirp_dbm,
        free_space_loss_db=r.free_space_loss_db,
        wavelength_m=r.wavelength_m,
        prx_dbm=r.prx_dbm,
        thermal_noise_floor_dbm=r.noise_floor_dbm,
        system_temp_k=r.system_temp_k,
        g_over_t_dbk=r.g_over_t_dbk,
        receiver_sensitivity_dbm=r.sensitivity_dbm,
        fade_margin_db=r.fade_margin_db,
        link_viable=r.fade_margin_db >= 0.0,  # a correctly rounded value keeps the sign of the exact margin
        level_waterfall=waterfall,
        assumptions=LINK_BUDGET_ASSUMPTIONS,
    )
