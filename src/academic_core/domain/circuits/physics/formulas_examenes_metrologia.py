# SPDX-License-Identifier: MIT
"""Fórmulas generales (LaTeX) de los problemas canónicos de examen y de metrología y simulación."""

FORMULAS: dict[str, tuple[str, ...]] = {
    # 19 · Problemas canónicos de exámenes UPC
    "esferes_conductores_closca_connexio_terra": (r"V_{tierra}=0", r"V=\sum_j\frac{kQ_j}{r_j}"),
    "densitat_volum_no_uniforme_esfera_cilindre": (r"\rho(r)=ar^n", r"\oint\vec E\cdot d\vec S=\frac{Q_{enc}}{\varepsilon_0}", r"U=\int\tfrac12\varepsilon_0E^2\,dV"),
    "distribucio_lineal_no_uniforme_arc_varetes": (r"dq=\lambda(\theta)R\,d\theta", r"V_O=\frac{kQ}{R}"),
    "potencial_polinomic_i_flux_cub": (r"\vec E=-\nabla V", r"\rho=-\varepsilon_0\nabla^2V", r"\oint\vec E\cdot d\vec S=\int\nabla\cdot\vec E\,dV"),
    "fil_indefinit_espira_rectangular_forca_i_fem": (r"M=\frac{\mu_0h}{2\pi}\ln\frac{d+w}{d}", r"\Phi=MI", r"\mathcal E=-\frac{d\Phi}{dt}"),
    "solenoide_amb_espira_giratoria_acoblament": (r"B=\mu_0nI", r"\Phi=M(\alpha)I", r"\mathcal E=-\frac{d\Phi}{dt}"),
    "ona_electromagnetica_propagacio_arbitraria": (r"\nabla\times\vec E=-\frac{\partial\vec B}{\partial t}", r"\vec S=\vec E\times\vec H"),
    # 21 · Metrología y simulación
    "propagacion_errores": (r"\Delta(a\pm b)=\Delta a+\Delta b", r"\frac{\Delta c}{\lvert c\rvert}=\frac{\Delta a}{\lvert a\rvert}+\frac{\Delta b}{\lvert b\rvert}", r"\frac{\Delta a^n}{\lvert a^n\rvert}=\lvert n\rvert\frac{\Delta a}{\lvert a\rvert}"),
    "estadistica_experimental": (r"\bar v=\frac1N\sum v_j", r"s=\sqrt{\frac{\sum(v_j-\bar v)^2}{N-1}}", r"s_m=\frac{s}{\sqrt N}"),
    "regresion_experimental": (r"y=a+bx", r"b=\frac{S_{xy}}{S_{xx}}", r"R^2=\frac{S_{xy}^2}{S_{xx}S_{yy}}"),
    "calibracion_instrumento": (r"\bar e=\frac1n\sum(x_i-x_{ref,i})", r"u_A=\frac{s}{\sqrt n}"),
    "integrador_edo_convergencia": (r"\ddot x+\omega_0^2x=0", r"\dot x=-kx", r"p=\log_2\frac{e_h}{e_{h/2}}"),
    "simulacion_calor_1d_explicita": (r"\frac{\partial T}{\partial t}=\alpha\frac{\partial^2T}{\partial x^2}", r"r=\frac{\alpha\Delta t}{\Delta x^2}\le\tfrac12"),
    "simulacion_calor_2d_explicita": (r"\frac{\partial T}{\partial t}=\alpha\nabla^2T", r"r_x+r_y\le\tfrac12"),
}
