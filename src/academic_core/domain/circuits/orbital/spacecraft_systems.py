"""Sistemas de nave: fachada de compatibilidad.

Las implementaciones viven en módulos por tema (`spacecraft_common`,
`spacecraft_attitude`, `spacecraft_power`, `spacecraft_thermal`,
`spacecraft_structures`, `spacecraft_reliability`, `spacecraft_environment`,
`contact_scheduling`, `optical_pat`, `gnss_ins_navigation`,
`mission_operations`, `launch_ascent`). Este módulo re-exporta todos los
nombres públicos y privados que el resto del repo importa desde aquí.

Capa 223: partición por temas de spacecraft_systems.py (ver AGENTS.md,
«Module organization»). El historial por capas queda en los docstrings
de cada función y en docs/labs/AEROSPACE_ESTADO_Y_LIMITACIONES.md.
"""

from __future__ import annotations

SPACECRAFT_SYSTEMS_VERSION = "ae-spacecraft-systems/1"

from .spacecraft_common import _fail, _dec, _pos, _nonneg, _f, _vec3f, _steps  # noqa: E402,F401
from .spacecraft_attitude import _q_mul, _q_conj, _q_norm, _pointing_error_rad, AttitudeClosedLoopResult, attitude_closed_loop_simulation, _mm, _mt, _mv, _inv3, _quat_exp, _skew, _angle_between, AttitudeEkfResult, RigidBodyDecimalResult, attitude_propagate_decimal, AttitudeClosedLoopDecimalResult, attitude_closed_loop_decimal, attitude_ekf_closed_loop_simulation, AttitudeEkfDecimalResult, attitude_ekf_decimal  # noqa: E402,F401
from .spacecraft_power import EpsOrbitProfileResult, eps_orbit_power_profile, EpsLoadRow, EpsDistributionResult, eps_distribution_network  # noqa: E402,F401
from .spacecraft_thermal import _thermal_links, _thermal_boundaries, ThermalNetworkResult, thermal_node_network_transient, ThermalSteadyResult, _solve_decimal, thermal_node_network_steady_state  # noqa: E402,F401
from .spacecraft_structures import FemModalResult, _chol_lower, _solve_lower, _jacobi_eigenvalues, fem_beam_modal_frequencies, HingeDeploymentResult, hinge_deployment_simulation  # noqa: E402,F401
from .spacecraft_reliability import MissionReliabilityResult, mission_reliability, _tree_events, _prune_minimal, fault_tree_minimal_cut_sets, fault_tree_top_probability, FmeaRow, FmeaResult, _fmea_rating, fmea_table, fmea_critical_items  # noqa: E402,F401
from .spacecraft_environment import RadiationDoseResult, radiation_dose_gy, solar_wind_pressure_pa, TrappedSpectrumResult, trapped_dose_from_spectrum_table  # noqa: E402,F401
from .contact_scheduling import ContactSegment, ContactScheduleResult, contact_schedule, ContactOptimalScheduleResult, contact_schedule_optimal, ContactDeadlineOptimalResult, contact_schedule_deadlines_optimal, DtnDelivery, DtnResult, dtn_route_bundles, dtn_route_bundles_prioritized, DtnPreemptiveResult, dtn_preemptive_schedule, GuaranteedClassService, GuaranteedRateResult, dtn_guaranteed_rate_schedule, DtnGuaranteeFeasibility, dtn_guarantee_feasibility  # noqa: E402,F401
from .optical_pat import OpticalPatResult, optical_pat_budget, OpticalPatFineResult, OpticalPatDynamicsResult, optical_pat_tracking_dynamics, OpticalFadingResult, optical_atmospheric_fading, optical_pat_fine_tracking  # noqa: E402,F401
from .gnss_ins_navigation import GnssInsResult, gnss_ins_fusion, GnssIns3dResult, StrapdownResult, StrapdownGnssResult, strapdown_gnss_ekf, StrapdownAttitudeGnssResult, strapdown_gnss_ekf_attitude, StrapdownObservabilityResult, strapdown_observability, strapdown_ins_propagate, gnss_ins_fusion_3d, StrapdownObsRankResult, strapdown_observability_rank  # noqa: E402,F401
from .mission_operations import MissionOpsResult, mission_operations_simulation, CosimulationResult, coupled_cosimulation, ops_power_thermal_cosimulation, ops_eps_thermal_cosimulation, ops_attitude_link_cosimulation, MissionMcResult, _decode_param, _encode_param, _telemetry_digest, mission_monte_carlo_availability, mission_evidence_export, mission_replay_from_evidence, _pearson, _ranks, _spearman, SensitivityResult, monte_carlo_sensitivity  # noqa: E402,F401
from .ap8_ae8 import ap8_ae8_integral_flux_cm2_s, ap8_ae8_bin_fluences_cm2  # noqa: E402,F401
from .cr3bp_halo import Cr3bpHaloResult, cr3bp_halo_orbit, Cr3bpHaloGuess, cr3bp_halo_guess, cr3bp_richardson_guess  # noqa: E402,F401
from .launch_ascent import LaunchAscentResult, launch_ascent_maxq, _percentile_linear, LaunchAscentMonteCarloResult, launch_ascent_monte_carlo  # noqa: E402,F401
