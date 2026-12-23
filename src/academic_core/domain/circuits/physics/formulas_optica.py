# SPDX-License-Identifier: MIT
"""Fórmulas generales (LaTeX) de óptica geométrica y ondulatoria, incidencia, guías y medios con pérdidas."""

_SEIDEL = (r"S_I=-\sum A^2y\,\Delta\!\left(\frac un\right)", r"n'u'=nu-y\Phi", r"\Phi=\frac{n'-n}{R}")
_SNELL = (r"n_1\sin\theta_i=n_2\sin\theta_t",)
_SAG = (r"\zeta(Y)=\frac{cY^2}{1+\sqrt{1-(1+k)c^2Y^2}}+\sum_ia_{2i+4}Y^{2i+4}",)

FORMULAS: dict[str, tuple[str, ...]] = {
    # 16 · Óptica geométrica y matricial
    "calculadora_snell_reflexio_total": _SNELL + (r"\sin\theta_c=\frac{n_2}{n_1}", r"R=\tfrac12(r_{TE}^2+r_{TM}^2)"),
    "calculadora_lents_primes_i_dioptres": (r"\frac1{f'}=\left(\frac{n_v}{n_m}-1\right)\left(\frac1{R_1}-\frac1{R_2}\right)", r"\frac1{s'}=\frac1{f'}+\frac1s", r"m=\frac{s'}{s}"),
    "calculadora_optica_matricial_abcd": (r"\begin{pmatrix}A&B\\C&D\end{pmatrix}=\prod M_i", r"f=-\frac1C"),
    "instrumentos_opticos_aumentos": (r"M_{lupa}=1+\frac Df", r"M_{tel}=-\frac{f_{ob}}{f_{oc}}", r"M_{mic}=-\frac{L}{f_{ob}}\frac{D}{f_{oc}}"),
    "aberracion_esferica_lente": _SNELL + (r"R=(n-1)f", r"\Delta f=f_{par}-f_{marg}"),
    "aberracion_cromatica_lente": (r"f(\lambda)=\frac{R}{n(\lambda)-1}", r"\Delta f=f_{roja}-f_{azul}"),
    "dispersion_vidrio_catalogo": (r"n^2-1=\sum_i\frac{B_i\lambda^2}{\lambda^2-C_i}", r"V_d=\frac{n_d-1}{n_F-n_C}"),
    "aberraciones_seidel_aplicacion": (r"W=W_{040}\rho^4+W_{131}h\rho^3\cos\theta+W_{222}h^2\rho^2\cos^2\theta+W_{220}h^2\rho^2+W_{311}h^3\rho\cos\theta",),
    "seidel_desde_traza_paraxial": _SEIDEL,
    "seidel_desde_geometria": _SEIDEL,
    "seidel_con_stop_desplazado": (r"\bar y'=\bar y+\epsilon y", r"\bar u'=\bar u+\epsilon u") + _SEIDEL[:1],
    "seidel_stop_desde_posicion": (r"\epsilon=-\frac{\bar y_{stop}}{y_{stop}}", r"\bar y'=\bar y+\epsilon y"),
    "trazado_optico_completo": _SNELL + (r"(z-z_c)^2+y^2=R^2",),
    "trazado_optico_conico": _SNELL + (r"y^2-2R\zeta+(1+k)\zeta^2=0",),
    "trazado_optico_asferico": _SNELL + _SAG,
    "trazado_optico_skew_3d": _SNELL + (r"x^2+y^2-2R\zeta+(1+k)\zeta^2=0",),
    "sensibilidad_tolerancias_optica": (r"\frac{\partial h}{\partial p}\approx\frac{h(p+\Delta p)-h(p-\Delta p)}{2\Delta p}",),
    "presupuesto_tolerancias_optica": (r"\sigma_h^2=\sum_j\left(\frac{\partial h}{\partial p_j}\sigma_j\right)^2",),
    "presupuesto_tolerancias_correlacionado": (r"\sigma^2=\sum_{ij}J_iJ_j\,\mathrm{Cov}_{ij}",),
    "epsilon_stop_trazado_exacto": (r"\epsilon=-\frac{\bar y(z_{stop})}{y(z_{stop})}",),
    # 17 · Óptica ondulatoria y polarización
    "calculadora_interferencia_young_films": (r"\Delta y=\frac{\lambda D}{d}", r"\Delta\phi=\frac{2\pi dy}{\lambda D}", r"I=4I_0\cos^2\frac{\Delta\phi}{2}", r"\lambda=\frac{d\sin\theta_m}{m}",),
    "calculadora_difraccio_fraunhofer_i_xarxes": (r"\sin\theta_{min}=\frac{\lambda}{a}", r"I=I_0\left(\frac{\sin\beta}{\beta}\right)^2", r"\theta_{Airy}=1.22\frac{\lambda}{D}", r"a=\frac{m\lambda}{\sin\theta_m}",),
    "calculadora_polaritzacio_malus_brewster": (r"I=I_0\cos^2\theta", r"\tan\theta_B=\frac{n_2}{n_1}"),
    "actividad_optica": (r"\theta=[\alpha]\,l\,c\,ee",),
    "difraccio_obertura_i_criteri_ona_plana": (r"\theta=1.22\frac\lambda D", r"z_R=\frac{\pi w_0^2}{\lambda}", r"F=\frac{w_0^2}{\lambda L}"),
    # 20 · Incidencia, contornos, guías y medios con pérdidas
    "calculadora_incidencia_oblicua_i_conductors": _SNELL + (r"k_{1z}=k_1\cos\theta_i", r"\lambda_0=\frac cf"),
    "calculadora_guia_ones_rectangular_i_slab": (r"f_{c,mn}=\frac c{2n}\sqrt{\left(\frac ma\right)^2+\left(\frac nb\right)^2}", r"\lambda_g=\frac{\lambda}{\sqrt{1-(f_c/f)^2}}"),
    "calculadora_medis_amb_perdues_general": (r"\tilde\varepsilon=\varepsilon'-j\varepsilon''", r"\delta=\frac{1}{\sqrt{\pi f\mu\sigma}}", r"R_s=\frac1{\sigma\delta}"),
    "incidencia_normal_dielectric_reflexio_transmissio": (r"\rho=\frac{n_1-n_2}{n_1+n_2}", r"\tau=\frac{2n_1}{n_1+n_2}", r"R=\rho^2", r"T=\frac{n_2}{n_1}\tau^2"),
    "multiples_reflexions_slab_dielectric": (r"\rho_{ij}=\frac{n_i-n_j}{n_i+n_j}", r"t=\frac{d}{v_1}"),
    "radar_pulsat_abast_atenuacio_i_ambiguitat": (r"L_{max}=\frac{1}{4\alpha}\ln\frac{u_0}{u_{min}}", r"f_{rep}\le\frac{v}{2L_{max}}"),
    "triangulacio_radar_directe_i_reflexio_terra": (r"c\,\Delta t=\ell_{ref}-\ell_{dir}",),
    "escalfament_termic_pols_electromagnetic": (r"Q=mc_e\Delta T", r"U_{em}=\frac{Q}{\eta_{abs}}"),
    "fibra_optica_parametros": (r"NA=\sqrt{n_1^2-n_2^2}", r"V=\frac{2\pi aNA}{\lambda}", r"M\approx\frac{V^2}{2}", r"\lambda_c=\frac{2\pi aNA}{2.405}"),
    "litografia_resolucion_dosis": (r"CD=k_1\frac{\lambda}{NA}", r"DOF=\frac{\lambda}{NA^2}"),
    "guia_canal_efectivo": (r"u\tan u=\sqrt{V^2-u^2}", r"V=k_0h\,NA"),
    "fibra_dispersion_modal": (r"\tau_m=\frac{Ln_1\Delta}{c}", r"\tau_c=\lvert D\rvert\Delta\lambda L", r"\tau=\sqrt{\tau_m^2+\tau_c^2}"),
}
