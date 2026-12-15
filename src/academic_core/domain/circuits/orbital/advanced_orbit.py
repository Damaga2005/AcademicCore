"""Motor orbital avanzado: fachada de compatibilidad.

Las implementaciones viven en modulos por tema (ver AGENTS.md, Module organization). Este modulo re-exporta los nombres originales.

Capa 255: particion por temas de advanced_orbit.py.
"""

from __future__ import annotations

from .orbit_common import ADVANCED_ORBIT_VERSION, _D, _G0, _SIGMA_SB, _MU0_OVER_4PI, D, _fail, _dec, _pos, _nonneg, _vec3, _dot, _cross, _norm, _add, _sub, _scale, _unit, _invert_matrix, _solve, _asin_dec  # noqa: E402,F401
from .orbit_perturbations import j2_acceleration_m_s2, exponential_density_kg_m3, drag_acceleration_m_s2, srp_acceleration_m_s2, third_body_acceleration_m_s2, PerturbedAcceleration, Rk4Propagation, rk4_propagate, _steps_for  # noqa: E402,F401
from .low_thrust_rendezvous import edelbaum_delta_v, low_thrust_propellant_fraction, LowThrustSpiral, low_thrust_spiral, _cw_blocks, clohessy_wiltshire_state, CwRendezvous, cw_rendezvous  # noqa: E402,F401
from .collision_avoidance import CollisionProbability, _mat3, collision_probability, EncounterResult, _stm_fd, _pos_covariance_from_6x6, collision_probability_at_encounter, AvoidanceManeuverResult, collision_avoidance_maneuver  # noqa: E402,F401
from .orbit_determination import OrbitDetermination, batch_orbit_determination, _gmst_rad, _rot_z, _wrap_pi, _mod_pos_lv, batch_od_general, _cov6, _mat6_mul, _mat6_transpose, _sym6, SequentialOdResult, sequential_range_orbit_determination  # noqa: E402,F401
from .constellations_tle import WalkerSatellite, walker_constellation, walker_satellite_position_m, walker_coverage_fraction, TleElements, _jdn, _parse_bstar, parse_tle, SecularElements, _cbrt, tle_secular_propagate, sgp4_propagate_tle_lines  # noqa: E402,F401
from .attitude_dynamics import _q_norm, _q_mul, quaternion_propagate_constant_omega, quaternion_rotate_vector, earth_dipole_field_tesla, magnetic_torque_n_m, ReactionWheelSizing, reaction_wheel_sizing, _lvlh_basis, _lvdt_accel, lvdt_propagate  # noqa: E402,F401
from .spacecraft_sizing import battery_capacity_ah, solar_array_area_m2, flat_plate_temperature_k, CircularDecayResult, circular_orbit_decay  # noqa: E402,F401
from .structures_mechanics import euler_buckling_load_n, cantilever_beam_frequency_hz, thin_wall_vessel_thickness_m, von_mises_mpa, prandtl_meyer_rad, mach_from_prandtl_meyer_rad, simply_supported_plate_frequency_hz, cylinder_external_buckling_pressure_pa, goodman_allowable_alternating_mpa, CombinedStress, combined_axial_bending_stress, plate_buckling_stress_pa, axial_shell_buckling_stress_pa, eccentric_column_max_stress_pa, margin_of_safety  # noqa: E402,F401
from .fem_structures import FemBarResult, fem_bar_analysis, FemBeamResult, fem_beam_analysis, beam_max_bending_stress_pa, FemTriangleResult, fem_triangles_plane_stress, _vec2_dec, FemQuadResult, fem_quads_plane_stress, FemPlateResult, fem_plate_mindlin, FemFrame3dResult, fem_frame3d_analysis, FemTruss3dResult, fem_truss3d_analysis, fem_beam_buckling_load_n  # noqa: E402,F401
from .fem_solids import FemHexResult, _HEX_CORNERS, fem_hex_plane, FemTetResult, fem_tetrahedra_3d, FemHex20Result, _HEX20_EDGES, _hex20_shape, _solve_linear_float, fem_hex20_3d, FemTet10Result, _TET10_EDGES, _tet10_shape, fem_tet10_3d, FemAxisymResult, fem_axisymmetric_rz  # noqa: E402,F401
from .fem_thermal import FemThermalResult, fem_thermal_bar_1d, FemThermalPlate2dResult, _thermal_plate2d_system, fem_thermal_plate_2d, FemThermalPlate2dTransientResult, fem_thermal_plate_2d_transient, FemThermalTransientResult, fem_thermal_bar_transient, ctx_pos_rho  # noqa: E402,F401
from .materials import MaterialSpec, MaterialDerivedResult, validate_material, material_derived_properties, material_from_registry, material_from_data, embedded_material, embedded_materials  # noqa: E402,F401
from .bolted_welded_joints import BoltPreload, bolt_preload, BoltGroupResult, bolted_joint_shear_group, BoltTensionGroupResult, bolted_joint_tension_group, bolt_bearing_stress_pa, WeldGroupResult, weld_rectangular_group, WeldBendingResult, weld_rectangular_group_bending, BoltPryingFlexibleResult, bolted_joint_prying_flexible, BoltPryingResult, bolted_joint_prying, PreloadedJointResult, preloaded_bolted_joint  # noqa: E402,F401
from .fatigue_fracture import basquin_life_cycles, MinerResult, miner_cumulative_damage, RainflowCycle, _turning_points, rainflow_cycles, rainflow_miner_damage, ctx_half, ParisLifeResult, fatigue_paris_life, critical_crack_length_m, fatigue_paris_life_variable_y, fatigue_walker_life, geometry_factor_center_crack_finite_width, ElastoplasticBarResult, elastoplastic_bar_stress_history  # noqa: E402,F401
from .propulsion_aero import _isentropic_pe_pc_from_mach, conical_nozzle_thrust_coefficient, divergence_factor, conical_nozzle_cf, optimum_cone_half_angle_rad, finite_wing_lift_slope_per_rad, finite_wing_lift_coefficient, turbomachinery_euler_specific_work_j_kg, turbomachinery_temperature_rise_k  # noqa: E402,F401
from .monte_carlo_cr3bp import MonteCarloResult, _cholesky6, monte_carlo_orbital_propagation, Cr3bpResult, _cr3bp_f, cr3bp_collinear_points, cr3bp_propagate  # noqa: E402,F401
from .propagation_benchmarks import FidelityBenchmarkResult, propagation_fidelity_benchmark, BallisticFitResult, fit_ballistic_coefficient, Sgp4ComparisonResult, sgp4_numerical_comparison, PerformanceRow, PerformanceBenchmarkResult, engine_performance_benchmark  # noqa: E402,F401
