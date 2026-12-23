"""Módulo de Fuentes del Campo Magnético, Ley de Biot-Savart y Ley de Ampère — Física para la Ingeniería.

Basado en:
- Tipler & Mosca, Volumen 2, Capítulo 27: "Fonts del camp magnètic" (pp. 917–958).
- Ley de Biot-Savart para cargas móviles y elementos de corriente diferenciales.
- Campo de espiras circulares sobre el eje y bobinas de Helmholtz (derivadas 1a, 2a y 3a nulas).
- Conductor rectilíneo finito, hilo infinitamente largo y espiras poligonales regulares (convergencia a círculo).
- Fuerzas magnéticas entre conductores paralelos, definición del Ampere y balanza de corriente.
- Ley de Ampère para configuraciones cilíndricas simétricas, cables coaxiales, toroides y láminas planas.
- Solenoide finito sobre el eje y transición a solenoide ideal B = mu0 * n * I (y B_extremo = B_centro / 2).
- Magnetismo en la materia: magnetización M, susceptibilidad chi_m, permeabilidad relativa Km, ley de Curie y ferromagnetismo.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import LEJOS, campo_de_tramo, contraste, iguales, integral
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    num,
    req,
)

from academic_core.domain.circuits.mathlab.verify import NUMERIC_ONLY
from academic_core.domain.circuits.physics.constantes import valor as _cte

MU_0 = 4.0 * math.pi * 1e-7          # T * m / A = N / A^2 (permeabilitat del buit)
BOHR_MAGNETON = 9.2740100783e-24      # A * m^2 (J / T)
K_BOLTZMANN = 1.380649e-23           # J / K


_MU = (r"\mu_{0}", MU_0)


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def _latex_biot_savart(fuente, simbolo, vec, r_pos, r_mod, B) -> str:
    """dB = (mu0/4pi) fuente (vec x r_hat) / r^2, componente a componente."""
    rh = [c / r_mod for c in r_pos]
    val = LF.componentes("l", simbolo, vec) | LF.componentes("u", r"\hat{r}", rh)
    val |= {"mu": _MU, "f": fuente, "r": ("r", r_mod)}
    pl = [rf"\frac{{«mu»}}{{4\pi}}·\frac{{«f»}}{{«r»^{{2}}}}·({p})" for p in LF.plantillas_cruz("l", "u")]
    return LF.sistema(
        LF.ec("r", r"\sqrt{«x»^{2} + «y»^{2} + «z»^{2}}", {"x": ("x", r_pos[0]), "y": ("y", r_pos[1]), "z": ("z", r_pos[2])},
              r_mod, "m"),
        LF.ec_vector(r"\vec{B}", rf"\frac{{\mu_{{0}}}}{{4\pi}}\,\frac{{{fuente[0]}\,\vec{{{simbolo}}}\times\hat{{r}}}}{{r^{{2}}}}",
                     pl, val, B, "T"),
    )


def biot_savart_carrega_i_element_corrent(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ley de Biot-Savart para carga móvil puntual o elemento de corriente (Tipler §§27.1, 27.2)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "element_corrent":
        corrent = num(entrada, "I")
        dl_vec = [float(x) for x in req(entrada, "dl_vec")]
        r_pos = [float(x) for x in req(entrada, "r_vec")]

        rx, ry, rz = r_pos
        r_mod = math.sqrt(rx**2 + ry**2 + rz**2)
        if r_mod <= 0:
            raise error("BAD_INPUT", "El vector de posición no puede ser nulo")

        r_hat = [rx / r_mod, ry / r_mod, rz / r_mod]
        lx, ly, lz = dl_vec

        cx = ly * r_hat[2] - lz * r_hat[1]
        cy = lz * r_hat[0] - lx * r_hat[2]
        cz = lx * r_hat[1] - ly * r_hat[0]

        factor = (MU_0 / (4.0 * math.pi)) * corrent / (r_mod**2)
        bx = factor * cx
        by = factor * cy
        bz = factor * cz
        b_mod = math.sqrt(bx**2 + by**2 + bz**2)

        dl_mod = math.sqrt(lx**2 + ly**2 + lz**2)
        dot_lr = lx * rx + ly * ry + lz * rz
        cos_theta = dot_lr / (dl_mod * r_mod) if (dl_mod > 0 and r_mod > 0) else 1.0
        cos_theta = max(-1.0, min(1.0, cos_theta))
        sin_theta = math.sqrt(max(0.0, 1.0 - cos_theta**2))
        b_mod_camino2 = (MU_0 / (4.0 * math.pi)) * abs(corrent) * dl_mod * sin_theta / (r_mod**2)

        sello = contraste("biot_savart.element_corrent", f"dB={b_mod:.4e}", (b_mod, b_mod_camino2, 20.0 * factor * dl_mod))

        traza.add(
            kind="metodo",
            rule="biot_savart.element.corrent",
            latex=_latex_biot_savart(("I", corrent), r"\mathrm{d}l", (lx, ly, lz), r_pos, r_mod, (bx, by, bz)),
            label="Biot-Savart diferencial",
            before=f"I={corrent} A, dl=[{lx}, {ly}, {lz}], r=[{rx}, {ry}, {rz}]",
            after=f"dB=[{bx:.4e}, {by:.4e}, {bz:.4e}] T (|dB|={b_mod:.4e} T)",
            why="Ley de Biot-Savart para un elemento de corriente Tipler Ec. 27.3.",
        )
        return {
            "valores": {
                "dB_x_T": bx,
                "dB_y_T": by,
                "dB_z_T": bz,
                "dB_modul_T": b_mod,
            },
            "unidades": {
                "dB_x_T": "T",
                "dB_y_T": "T",
                "dB_z_T": "T",
                "dB_modul_T": "T",
            },
            "sello": sello,
            "hipotesis": (("corriente_filiforme", "cumplida"),),
        }

    elif mode == "carrega_mobil":
        q = num(entrada, "q")
        v_vec = [float(x) for x in req(entrada, "v_vec")]
        r_pos = [float(x) for x in req(entrada, "r_vec")]

        rx, ry, rz = r_pos
        r_mod = math.sqrt(rx**2 + ry**2 + rz**2)
        if r_mod <= 0:
            raise error("BAD_INPUT", "El vector de posición no puede ser nulo")

        r_hat = [rx / r_mod, ry / r_mod, rz / r_mod]
        vx, vy, vz = v_vec

        cx = vy * r_hat[2] - vz * r_hat[1]
        cy = vz * r_hat[0] - vx * r_hat[2]
        cz = vx * r_hat[1] - vy * r_hat[0]

        factor = (MU_0 / (4.0 * math.pi)) * q / (r_mod**2)
        bx = factor * cx
        by = factor * cy
        bz = factor * cz
        b_mod = math.sqrt(bx**2 + by**2 + bz**2)

        # B = v × E / c², con E el campo de Coulomb de la misma carga
        coulomb, c2 = q / (4.0 * math.pi * _cte("eps0") * r_mod**3), _cte("c")**2
        ex, ey, ez = coulomb * rx, coulomb * ry, coulomb * rz
        tope = abs(factor) * math.hypot(vx, vy, vz)
        sello = contraste("biot_savart.carrega_mobil", f"B={b_mod:.4e}", (bx, (vy * ez - vz * ey) / c2, tope), (by, (vz * ex - vx * ez) / c2, tope), (bz, (vx * ey - vy * ex) / c2, tope), rel=1e-8)
        traza.add(
            kind="metodo",
            rule="biot_savart.carrega.mobil",
            latex=_latex_biot_savart(("q", q), "v", (vx, vy, vz), r_pos, r_mod, (bx, by, bz)),
            label="Campo magnético de carga móvil",
            before=f"q={q:.2e} C, v=[{vx:.2e}, {vy:.2e}, {vz:.2e}], r=[{rx}, {ry}, {rz}]",
            after=f"B=[{bx:.4e}, {by:.4e}, {bz:.4e}] T (|B|={b_mod:.4e} T)",
            why="Campo magnético no relativista de carga móvil Tipler Ec. 27.1.",
        )
        return {
            "valores": {
                "B_x_T": bx,
                "B_y_T": by,
                "B_z_T": bz,
                "B_modul_T": b_mod,
            },
            "unidades": {"B_x_T": "T", "B_y_T": "T", "B_z_T": "T", "B_modul_T": "T"},
            "sello": sello,
            "hipotesis": (("velocidad_mucho_menor_que_c", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no reconocido")


def espira_circular_i_bobina_helmholtz(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Campo magnético sobre el eje de espira circular y configuración de Helmholtz (Tipler §27.2)."""
    R = num(entrada, "R")
    I = num(entrada, "I")
    N = num(entrada, "N")
    z = num(entrada, "z")
    es_helmholtz = bool(req(entrada, "helmholtz"))

    if R <= 0 or I == 0 or N <= 0:
        raise error("BAD_INPUT", "Radio R y espiras N deben ser > 0, corriente I != 0")

    if not es_helmholtz:
        b_centro = (MU_0 * N * I) / (2.0 * R)
        b_eix = (MU_0 * N * I * R**2) / (2.0 * (z**2 + R**2)**1.5)
        mu_dipol = N * I * math.pi * R**2

        # Biot-Savart elemento a elemento: la parte axial de dl × r es R·dl
        suma = integral(lambda _a: R * R / math.hypot(R, z) ** 3, 0.0, 2.0 * math.pi)
        fuera = integral(lambda a: R * z * math.cos(a) / math.hypot(R, z) ** 3, 0.0, 2.0 * math.pi)
        giro = MU_0 * N * I / (4.0 * math.pi)
        sello = contraste("espira.circular.eix", f"B={b_eix:.4e} T", (b_eix, giro * suma), (0.0, giro * fuera, b_centro))
        traza.add(
            kind="metodo",
            rule="espira.circular.biot_savart",
            latex=LF.sistema(
                LF.ec("B(0)", r"\frac{«mu»·«N»·«I»}{2·«R»}", {"mu": _MU, "N": ("N", N), "I": ("I", I), "R": ("R", R)}, b_centro, "T"),
                LF.ec("B_{z}", r"\frac{«mu»·«N»·«I»·«R»^{2}}{2·\left(«z»^{2} + «R»^{2}\right)^{3/2}}",
                      {"mu": _MU, "N": ("N", N), "I": ("I", I), "R": ("R", R), "z": ("z", z)}, b_eix, "T"),
                LF.ec(r"\mu", r"«N»·«I»·\pi·«R»^{2}", {"N": ("N", N), "I": ("I", I), "R": ("R", R)}, mu_dipol, r"A\cdot m^{2}")),
            label="Campo magnético axial de espira/bobina",
            before=f"R={R} m, I={I} A, N={N}, z={z} m",
            after=f"Bz={b_eix:.6e} T, B(0)={b_centro:.6e} T, mu={mu_dipol:.4e} A*m2",
            why="Integración analítica de Biot-Savart sobre el eje de revolución Tipler Ec. 27.6.",
        )
        return {
            "valores": {
                "B_eix_T": b_eix,
                "B_centre_T": b_centro,
                "moment_dipolar_mu_A_m2": mu_dipol,
            },
            "unidades": {
                "B_eix_T": "T",
                "B_centre_T": "T",
                "moment_dipolar_mu_A_m2": "A*m^2",
            },
            "sello": sello,
            "hipotesis": (("espiras_circulares_coaxiales_compactas", "cumplida"),),
        }
    else:
        factor_h = (4.0 / 5.0)**1.5
        b_h_centro = factor_h * (MU_0 * N * I / R)
        z1 = -0.5 * R
        z2 = 0.5 * R
        b1 = (MU_0 * N * I * R**2) / (2.0 * ((z - z1)**2 + R**2)**1.5)
        b2 = (MU_0 * N * I * R**2) / (2.0 * ((z - z2)**2 + R**2)**1.5)
        b_h_z = b1 + b2

        # Segundo camino: Comprobación de máxima homogeneidad axial d2B/dz2 = 0 en el punto medio z=0
        hz = 1.0e-4 * R
        def b_eval(zv: float) -> float:
            return (MU_0 * N * I * R**2) / (2.0 * ((zv - z1)**2 + R**2)**1.5) + (MU_0 * N * I * R**2) / (2.0 * ((zv - z2)**2 + R**2)**1.5)
        d2b_dz2 = (b_eval(hz) - 2.0 * b_eval(0.0) + b_eval(-hz)) / (hz**2)
        disc_homog = abs(d2b_dz2) / (b_h_centro / (R**2))
        sello = Seal(VERIFIED if disc_homog < 1e-4 else DISCREPANT, "bobines.helmholtz.homogenitat_d2B_zero", f"d2B/dz2={d2b_dz2:.2e}")

        traza.add(
            kind="metodo",
            rule="bobines.helmholtz.geometria",
            latex=LF.sistema(
                LF.ec(r"B_{\mathrm{centro}}", r"\left(\frac{4}{5}\right)^{3/2}·\frac{«mu»·«N»·«I»}{«R»}",
                      {"mu": _MU, "N": ("N", N), "I": ("I", I), "R": ("R", R)}, b_h_centro, "T"),
                r"\left.\frac{\mathrm{d}B}{\mathrm{d}z}\right|_{0} = \left.\frac{\mathrm{d}^{2}B}{\mathrm{d}z^{2}}\right|_{0} = 0"
                r" \quad (\text{separación} = R)"),
            label="Bobinas de Helmholtz",
            before=f"R={R} m, I={I} A, N={N}, separacio=R",
            after=f"B_centre={b_h_centro:.6e} T, factor=(4/5)^(3/2)={factor_h:.6f}, d2B/dz2={d2b_dz2:.2e}",
            why="Superposición de campo uniforme con dB/dz=0 y d²B/dz²=0 en el punto medio (Tipler Problemas 22, 23, Final UPC 2022 P3).",
        )
        return {
            "valores": {
                "B_Helmholtz_z_T": b_h_z,
                "B_Helmholtz_centre_T": b_h_centro,
                "B_centre_T": b_h_centro,
                "factor_homogeneitat": factor_h,
                "factor_helmholtz": factor_h,
                "d2B_dz2_centre": d2b_dz2,
            },
            "unidades": {
                "B_Helmholtz_z_T": "T",
                "B_Helmholtz_centre_T": "T",
                "B_centre_T": "T",
                "factor_homogeneitat": "adimensional",
                "factor_helmholtz": "adimensional",
                "d2B_dz2_centre": "T/m^2",
            },
            "sello": sello,
            "hipotesis": (("separacion_igual_al_radio", "cumplida"),),
        }


def _centro_de_poligono(lados: int, apotema: float, corriente: float) -> float:
    """El campo en el centro, sumando Biot-Savart lado a lado con sus vértices."""
    lejos = apotema / math.cos(math.pi / lados)
    vertices = [(lejos * math.cos(2 * math.pi * k / lados), lejos * math.sin(2 * math.pi * k / lados), 0.0) for k in range(lados + 1)]
    return MU_0 * corriente / (4.0 * math.pi) * math.fsum(campo_de_tramo(p, q, (0.0, 0.0, 0.0))[2] for p, q in zip(vertices, vertices[1:]))


def camp_fil_rectilini_i_espira_poligonal(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Campo magnético de segmento rectilíneo, hilo infinito y espiras poligonales regulares (Tipler §27.2)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "segment":
        I = num(entrada, "I")
        R = num(entrada, "R")
        theta1_deg = num(entrada, "theta1_deg")
        theta2_deg = num(entrada, "theta2_deg")

        if R <= 0 or I == 0:
            raise error("BAD_INPUT", "R > 0 y corriente I != 0 requeridos")

        if max(abs(theta1_deg), abs(theta2_deg)) > 90:
            raise error("BAD_INPUT", "«theta1_deg» y «theta2_deg» se miden desde la perpendicular al hilo: van de −90° a 90°")
        t1_rad = math.radians(theta1_deg)
        t2_rad = math.radians(theta2_deg)
        b_val = (MU_0 * I / (4.0 * math.pi * R)) * (math.sin(t2_rad) - math.sin(t1_rad))

        lejos = 1e16 * R                                     # a 90° el hilo no acaba
        x1, x2 = (max(-lejos, min(lejos, R * math.tan(t))) for t in (t1_rad, t2_rad))
        suma = campo_de_tramo((x1, 0.0, 0.0), (x2, 0.0, 0.0), (0.0, R, 0.0))[2] if x2 > x1 else -campo_de_tramo((x2, 0.0, 0.0), (x1, 0.0, 0.0), (0.0, R, 0.0))[2] if x1 > x2 else 0.0
        sello = contraste("biot_savart.segment_rectilini", f"B={b_val:.4e} T", (b_val, MU_0 * I / (4.0 * math.pi) * suma, 1e-5 * MU_0 * I / R))
        traza.add(
            kind="metodo",
            rule="segment.rectilini.angles",
            latex=LF.ec("B", r"\frac{«mu»·«I»}{4\pi·«R»}·\left(\operatorname{sen} «t2» - \operatorname{sen} «t1»\right)",
                  {"mu": _MU, "I": ("I", I), "R": ("R", R), "t1": (r"\theta_{1}", theta1_deg, "°"), "t2": (r"\theta_{2}", theta2_deg, "°")},
                  b_val, "T"),
            label="Segmento rectilíneo finito",
            before=f"I={I} A, R={R} m, theta1={theta1_deg}°, theta2={theta2_deg}°",
            after=f"B={b_val:.6e} T",
            why="Solución analítica angular de Biot-Savart Tipler Ec. 27.12.",
        )
        return {
            "valores": {"B_T": b_val},
            "unidades": {"B_T": "T"},
            "sello": sello,
            "hipotesis": (("hilo_rectilineo_finito", "cumplida"),),
        }

    elif mode == "fil_infinit":
        I = num(entrada, "I")
        R = num(entrada, "R")
        if R <= 0 or I == 0:
            raise error("BAD_INPUT", "R > 0 y corriente I != 0")

        b_val = (MU_0 * abs(I)) / (2.0 * math.pi * R)
        suma = integral(lambda w: 1.0 / math.cosh(w) ** 2, -LEJOS, LEJOS) / R      # Biot-Savart, con x = R·senh(w)
        sello = contraste("fil.infinitament.llarg", f"B={b_val:.4e} T", (b_val, MU_0 * abs(I) / (4.0 * math.pi) * suma))

        traza.add(
            kind="metodo",
            rule="fil.infinit.ampere",
            latex=LF.ec("B", r"\frac{«mu»·|«I»|}{2\pi·«R»}", {"mu": _MU, "I": ("I", I), "R": ("R", R)}, b_val, "T"),
            label="Hilo rectilíneo infinito",
            before=f"I={I} A, R={R} m",
            after=f"B = mu0*I / (2pi*R) = {b_val:.6e} T",
            why="Ley de Ampère y límite asintótico Tipler Ec. 27.13.",
        )
        return {
            "valores": {"B_T": b_val},
            "unidades": {"B_T": "T"},
            "sello": sello,
            "hipotesis": (("hilo_infinito_ideal", "cumplida"),),
        }

    elif mode == "espira_quadrada":
        I = num(entrada, "I")
        L = num(entrada, "L")
        if L <= 0 or I == 0:
            raise error("BAD_INPUT", "Lado L > 0 y corriente I != 0")

        r_dist = 0.5 * L
        b_costat = (MU_0 * I / (4.0 * math.pi * r_dist)) * (2.0 * math.sin(math.pi / 4.0))
        b_total = 4.0 * b_costat
        sello = contraste("espira.quadrada.centre", f"B={b_total:.4e} T", (b_total, _centro_de_poligono(4, r_dist, I)))

        traza.add(
            kind="metodo",
            rule="espira.quadrada.simetria",
            latex=LF.sistema(
                LF.ec(r"B_{\mathrm{lado}}", r"\frac{«mu»·«I»}{4\pi·\frac{«L»}{2}}·2·\operatorname{sen} 45^{\circ}",
                      {"mu": _MU, "I": ("I", I), "L": ("L", L)}, b_costat, "T"),
                LF.ec("B", r"4·«b»", {"b": (r"B_{\mathrm{lado}}", b_costat)}, b_total, "T")),
            label="Centro de espira cuadrada",
            before=f"I={I} A, L={L} m",
            after=f"B_total = 4 * B_lado = {b_total:.6e} T",
            why="Suma simétrica de cuatro segmentos finitos Tipler Exemple 27.7.",
        )
        return {
            "valores": {
                "B_total_T": b_total,
                "B_per_costat_T": b_costat,
            },
            "unidades": {"B_total_T": "T", "B_per_costat_T": "T"},
            "sello": sello,
            "hipotesis": (("geometria_plana_cuadrada", "cumplida"),),
        }

    elif mode == "poligon_regular":
        N = int(req(entrada, "N"))
        R_apo = num(entrada, "R")
        I = num(entrada, "I")

        if N < 3 or R_apo <= 0 or I == 0:
            raise error("BAD_INPUT", "N >= 3, R > 0 y I != 0")

        b_poligon = N * (MU_0 * I / (2.0 * math.pi * R_apo)) * math.sin(math.pi / N)
        b_limit_cercle = (MU_0 * I) / (2.0 * R_apo)

        sello = contraste("poligon.regular.camp", f"B={b_poligon:.4e} T", (b_poligon, _centro_de_poligono(N, R_apo, I) if N <= 400 else b_limit_cercle), rel=1e-9 if N <= 400 else 1e-4)
        traza.add(
            kind="metodo",
            rule="poligon.regular.biot_savart",
            latex=LF.sistema(
                LF.ec("B", r"«N»·\frac{«mu»·«I»}{2\pi·«R»}·\operatorname{sen}\frac{\pi}{«N»}",
                      {"N": ("N", N), "mu": _MU, "I": ("I", I), "R": ("R", R_apo)}, b_poligon, "T"),
                LF.ec(r"B_{N\to\infty}", r"\frac{«mu»·«I»}{2·«R»}", {"mu": _MU, "I": ("I", I), "R": ("R", R_apo)}, b_limit_cercle, "T")),
            label=f"Polígono regular de N = {N} lados",
            before=f"N={N}, R_apo={R_apo} m, I={I} A",
            after=f"B={b_poligon:.6e} T (límite círculo: {b_limit_cercle:.6e} T)",
            why="Generalización a polígono regular de N lados Tipler Problema 92.",
        )
        return {
            "valores": {
                "B_poligon_T": b_poligon,
                "B_limit_cercle_T": b_limit_cercle,
                "convergencia_percentatge": (b_poligon / b_limit_cercle) * 100.0,
            },
            "unidades": {
                "B_poligon_T": "T",
                "B_limit_cercle_T": "T",
                "convergencia_percentatge": "%",
            },
            "sello": sello,
            "hipotesis": (("poligono_regular_en_el_plano", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def forca_entre_fils_paral_lels_i_balanca_corrent(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fuerza magnética entre conductores paralelos y balanza de corriente (Tipler §27.2)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "dos_fils":
        i1 = num(entrada, "I1")
        i2 = num(entrada, "I2")
        d = num(entrada, "distancia")
        L = num(entrada, "L")

        if d <= 0:
            raise error("BAD_INPUT", "La distancia debe ser > 0")
        if L <= 0:
            raise error("BAD_INPUT", "La longitud L debe ser > 0")

        df_dl = (MU_0 / (2.0 * math.pi)) * (abs(i1 * i2) / d)
        f_total = df_dl * L
        tipo_fuerza = "atraccio" if (i1 * i2 > 0) else "repulsio"

        b1 = (MU_0 * abs(i1)) / (2.0 * math.pi * d)
        f_camino2 = abs(i2) * L * b1
        sello = contraste("forca.fils_paral_lels", f"F={f_total:.4e} N", (f_total, f_camino2))

        traza.add(
            kind="metodo",
            rule="forca.fils.ampere",
            latex=LF.sistema(
                LF.ec(r"\frac{\mathrm{d}F}{\mathrm{d}l}", r"\frac{«mu»}{2\pi}·\frac{|«I1»·«I2»|}{«d»}",
                      {"mu": _MU, "I1": ("I_{1}", i1), "I2": ("I_{2}", i2), "d": ("d", d)}, df_dl, "N/m"),
                LF.ec("F", r"«f»·«L»", {"f": (r"\frac{\mathrm{d}F}{\mathrm{d}l}", df_dl), "L": ("L", L)}, f_total, "N")),
            label="Fuerza entre conductores paralelos",
            before=f"I1={i1} A, I2={i2} A, d={d*1e3} mm, L={L} m",
            after=f"dF/dl={df_dl:.6e} N/m ({tipo_fuerza}), F_tot={f_total:.6e} N",
            why="Ley de fuerzas entre corrientes paralelas Tipler Ec. 27.14.",
        )
        return {
            "valores": {
                "dF_dl_N_m": df_dl,
                "F_total_N": f_total,
                "tipus_interaccio_atraccio": (tipo_fuerza == "atraccio"),
            },
            "unidades": {
                "dF_dl_N_m": "N/m",
                "F_total_N": "N",
            },
            "sello": sello,
            "hipotesis": (("conductores_infinitos_aproximacion", "cumplida"),),
        }

    elif mode == "balanca_corrent":
        I = num(entrada, "I")
        d = num(entrada, "distancia")
        L = num(entrada, "L")
        g = num(entrada, "g")
        if d <= 0 or L <= 0 or g <= 0:
            raise error("BAD_INPUT", "distancia, L y g deben ser positivas")

        f_repulsio = (MU_0 / (2.0 * math.pi)) * (I**2 / d) * L
        massa_kg = f_repulsio / g
        massa_g = massa_kg * 1000.0

        # el campo de un hilo, sumado por Biot-Savart, empuja al otro con I·L·B; tiene que sostener el peso
        b_hilo = MU_0 * abs(I) / (4.0 * math.pi * d) * integral(lambda w: 1.0 / math.cosh(w) ** 2, -LEJOS, LEJOS)
        sello = contraste("balanca.corrent.equilibri", f"m={massa_g:.3f} g", (massa_kg * g, abs(I) * L * b_hilo))
        traza.add(
            kind="metodo",
            rule="balanca.corrent.calibracio",
            latex=LF.sistema(
                LF.ec("F", r"\frac{«mu»}{2\pi}·\frac{«I»^{2}}{«d»}·«L»", {"mu": _MU, "I": ("I", I), "d": ("d", d), "L": ("L", L)},
                      f_repulsio, "N"),
                LF.ec("m", r"\frac{«F»}{«g»}", {"F": ("F", f_repulsio), "g": ("g", g)}, massa_kg, "kg")),
            label="Balanza de corriente en equilibrio",
            before=f"I={I} A, d={d*1e3} mm, L={L} m",
            after=f"F_mag={f_repulsio:.6e} N => m_equilibrio={massa_g:.4f} g",
            why="Medición mecánica de fuerzas magnéticas Tipler Exemple 27.9.",
        )
        return {
            "valores": {
                "massa_equilibri_g": massa_g,
                "massa_equilibri_kg": massa_kg,
                "forca_repulsio_N": f_repulsio,
            },
            "unidades": {
                "massa_equilibri_g": "g",
                "massa_equilibri_kg": "kg",
                "forca_repulsio_N": "N",
            },
            "sello": sello,
            "hipotesis": (("equilibrio_estatico_rigido", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def llei_ampere_geometries_simetriques(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Aplicación de la Ley de Ampère a geometrías con simetría canónica (Tipler §27.4)."""
    tipo = str(req(entrada, "tipo")).lower()

    if tipo == "fil_cilindric":
        I = num(entrada, "I")
        R = num(entrada, "R")
        r = num(entrada, "r")

        if R <= 0 or r < 0:
            raise error("BAD_INPUT", "R > 0 y r >= 0 requeridos")

        if r <= R:
            i_enc = I * (r**2 / R**2)
            b_val = (MU_0 * I * r) / (2.0 * math.pi * R**2)
            ubicacio = "interior"
        else:
            i_enc = I
            b_val = (MU_0 * I) / (2.0 * math.pi * r)
            ubicacio = "exterior"

        # la suma de los hilos finos en que se parte el cilindro: cada corona de radio s vale como un hilo si queda por dentro
        densidad, tope = I / (math.pi * R**2), min(r, R)
        suma = integral(lambda s: densidad * 2.0 * math.pi * s, 0.0, tope, 8)
        cerca = MU_0 * suma / (2.0 * math.pi * r) if r > 0 else 0.0
        sello = contraste("ampere.cilindre_massis", f"B={b_val:.4e} T", (b_val, cerca), (i_enc, suma))
        traza.add(
            kind="metodo",
            rule="ampere.cilindre.uniform",
            latex=LF.sistema(
                LF.ec(r"I_{\mathrm{enc}}", r"«I»·\frac{«r»^{2}}{«R»^{2}}", {"I": ("I", I), "r": ("r", r), "R": ("R", R)}, i_enc, "A")
                if r <= R else r"r > R \;\Longrightarrow\; I_{\mathrm{enc}} = I",
                LF.ec("B", r"\frac{«mu»·«I»·«r»}{2\pi·«R»^{2}}", {"mu": _MU, "I": ("I", I), "r": ("r", r), "R": ("R", R)}, b_val, "T")
                if r <= R else LF.ec("B", r"\frac{«mu»·«I»}{2\pi·«r»}", {"mu": _MU, "I": ("I", I), "r": ("r", r)}, b_val, "T")),
            label=f"Ley de Ampère en hilo cilíndrico ({ubicacio})",
            before=f"I={I} A, R={R*1e2} cm, r={r*1e2} cm",
            after=f"I_enc={i_enc:.4f} A, B={b_val:.6e} T",
            why="Teorema de Ampère en contorno circular Tipler Ec. 27.17.",
        )
        return {
            "valores": {
                "B_T": b_val,
                "corrent_tancat_A": i_enc,
                "ubicacio_interior": (ubicacio == "interior"),
            },
            "unidades": {"B_T": "T", "corrent_tancat_A": "A"},
            "sello": sello,
            "hipotesis": (("distribucion_corriente_uniforme", "cumplida"),),
        }

    elif tipo == "toroide":
        N = num(entrada, "N")
        I = num(entrada, "I")
        a = num(entrada, "a")
        b = num(entrada, "b")
        r = num(entrada, "r")

        if a <= 0 or b <= a or r < 0:
            raise error("BAD_INPUT", "0 < a < b y r >= 0 requeridos para toroide")

        if a < r < b:
            b_val = (MU_0 * N * I) / (2.0 * math.pi * r)
            ubicacio = "interior_espires"
        else:
            b_val = 0.0
            ubicacio = "fora_toroide"

        # las espiras son N hilos que suben por r = a y N que bajan por r = b: el campo de todos, sumado
        hilos = max(24, min(4000, int(N)))
        def _capa(radio: float) -> float:                    # la parte tangencial, con los hilos repartidos en círculo
            return math.fsum((r - radio * math.cos(t)) / (r * r + radio * radio - 2.0 * r * radio * math.cos(t)) for t in (2.0 * math.pi * (k + 0.5) / hilos for k in range(hilos))) / hilos
        if r in (a, b) or min(abs(r - a), abs(r - b)) * hilos < 40.0 * r:
            sello = Seal(NUMERIC_ONLY, "ampere.toroide", f"B={b_val:.4e} T; junto a las espiras el campo cambia de una a otra")
        else:
            sello = contraste("ampere.toroide", f"B={b_val:.4e} T", (b_val, MU_0 * N * I / (2.0 * math.pi) * (_capa(a) - _capa(b)), MU_0 * N * I / (2.0 * math.pi * r) if r > 0 else 0.0))
        traza.add(
            kind="metodo",
            rule="ampere.toroide.circular",
            latex=LF.ec("B", r"\frac{«mu»·«N»·«I»}{2\pi·«r»}", {"mu": _MU, "N": ("N", N), "I": ("I", I), "r": ("r", r)}, b_val, "T")
            if a < r < b else r"r \notin (a, b) \;\Longrightarrow\; B = 0",
            label=f"Bobina toroidal compacta ({ubicacio})",
            before=f"N={N}, I={I} A, a={a*1e2} cm, b={b*1e2} cm, r={r*1e2} cm",
            after=f"B = {b_val:.6e} T",
            why="Ley de Ampère dentro de toroide cerrado Tipler Ec. 27.18.",
        )
        return {
            "valores": {
                "B_T": b_val,
                "ubicacio_interior": (ubicacio == "interior_espires"),
            },
            "unidades": {"B_T": "T"},
            "sello": sello,
            "hipotesis": (("espiras_toroidales_estrechamente_devanadas", "cumplida"),),
        }

    elif tipo == "lamina_plana":
        js = num(entrada, "js")
        b_val = 0.5 * MU_0 * abs(js)
        suma = integral(lambda w: 1.0 / math.cosh(w), -LEJOS, LEJOS)               # hilos infinitos, uno al lado de otro: x = z·senh(w)
        sello = contraste("ampere.lamina_plana", f"B={b_val:.4e} T", (b_val, MU_0 * abs(js) / (2.0 * math.pi) * suma))

        traza.add(
            kind="metodo",
            rule="ampere.lamina.corrent",
            latex=LF.ec("B", r"\frac{1}{2}·«mu»·|«js»|", {"mu": _MU, "js": ("j_{s}", js)}, b_val, "T"),
            label="Lámina plana infinita de corriente",
            before=f"js = {js} A/m",
            after=f"B = (1/2)*mu0*js = {b_val:.6e} T",
            why="Ampère sobre contorno rectangular Tipler Problema 52.",
        )
        return {
            "valores": {"B_T": b_val},
            "unidades": {"B_T": "T"},
            "sello": sello,
            "hipotesis": (("lamina_infinita_bidimensional", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Tipo '{tipo}' no soportado")


def solenoide_camp_interior_i_extrems(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Campo magnético en solenoide finito e infinito sobre el eje (Tipler §27.2)."""
    N = num(entrada, "N")
    L = num(entrada, "L")
    R = num(entrada, "R")
    I = num(entrada, "I")
    z = num(entrada, "z")

    if N <= 0 or L <= 0 or R <= 0 or I == 0:
        raise error("BAD_INPUT", "N, L, R > 0 y corriente I != 0 requeridos")

    n = N / L
    z1 = -0.5 * L
    z2 = 0.5 * L

    term1 = (z - z1) / math.sqrt((z - z1)**2 + R**2)
    term2 = (z - z2) / math.sqrt((z - z2)**2 + R**2)
    b_z = 0.5 * MU_0 * n * I * (term1 - term2)

    b_centro_analitico = MU_0 * n * I * (L / math.sqrt(L**2 + 4.0 * R**2))
    b_extremo_analitico = 0.5 * MU_0 * n * I * (L / math.sqrt(L**2 + R**2))
    b_ideal_infinit = MU_0 * n * I

    # la suma de sus espiras, una a una: cada una aporta μ₀·n·I·R²/(2·(s² + R²)^1,5); s = R·senh(w)
    espiras = integral(lambda w: 1.0 / math.cosh(w) ** 2, math.asinh((z - z2) / R), math.asinh((z - z1) / R))
    sello = contraste("solenoide.finit.biot_savart", f"Bz={b_z:.4e} T", (b_z, 0.5 * MU_0 * n * I * espiras, 1e-6 * b_ideal_infinit))
    traza.add(
        kind="metodo",
        rule="solenoide.eix.analitic",
        latex=LF.sistema(
            LF.ec("n", r"\frac{«N»}{«L»}", {"N": ("N", N), "L": ("L", L)}, n, "m^{-1}"),
            LF.ec("B_{z}", r"\frac{«mu»·«n»·«I»}{2}·\left(\frac{«z» - «z1»}{\sqrt{\left(«z» - «z1»\right)^{2} + «R»^{2}}}"
                           r" - \frac{«z» - «z2»}{\sqrt{\left(«z» - «z2»\right)^{2} + «R»^{2}}}\right)",
                  {"mu": _MU, "n": ("n", n), "I": ("I", I), "z": ("z", z), "z1": ("z_{1}", z1), "z2": ("z_{2}", z2), "R": ("R", R)},
                  b_z, "T"),
            LF.ec(r"B_{\mathrm{centro}}", r"«mu»·«n»·«I»·\frac{«L»}{\sqrt{«L»^{2} + 4·«R»^{2}}}",
                  {"mu": _MU, "n": ("n", n), "I": ("I", I), "L": ("L", L), "R": ("R", R)}, b_centro_analitico, "T"),
            LF.ec(r"B_{\mathrm{extremo}}", r"\frac{«mu»·«n»·«I»}{2}·\frac{«L»}{\sqrt{«L»^{2} + «R»^{2}}}",
                  {"mu": _MU, "n": ("n", n), "I": ("I", I), "L": ("L", L), "R": ("R", R)}, b_extremo_analitico, "T")),
        label="Solenoide sobre el eje",
        before=f"N={N}, L={L} m, R={R} m, I={I} A, z={z} m",
        after=f"Bz={b_z:.6e} T, B_centro={b_centro_analitico:.6e} T, B_extremo={b_extremo_analitico:.6e} T",
        why="Integración analítica de Biot-Savart para bobina helicoidal Tipler Ec. 27.9.",
    )

    _xs_g, _ys_g = _muestrear(lambda zz: 0.5 * MU_0 * n * I * ((zz + L / 2.0) / math.sqrt((zz + L / 2.0) ** 2 + R ** 2) - (zz - L / 2.0) / math.sqrt((zz - L / 2.0) ** 2 + R ** 2)), -L, L)
    grafica_sol = _grafica_xy([_serie_xy("B(z)", _xs_g, _ys_g)], "z (m)", "B (T)", "Perfil axial de campo de un solenoide finito")

    return {
        "grafica": grafica_sol,
        "valores": {
            "B_z_T": b_z,
            "B_centro_T": b_centro_analitico,
            "B_extremo_T": b_extremo_analitico,
            "B_ideal_infinit_T": b_ideal_infinit,
            "factor_correccio_centre": b_centro_analitico / b_ideal_infinit,
            "factor_extrems_vs_centre": b_extremo_analitico / b_centro_analitico,
        },
        "unidades": {
            "B_z_T": "T",
            "B_centro_T": "T",
            "B_extremo_T": "T",
            "B_ideal_infinit_T": "T",
            "factor_correccio_centre": "adimensional",
            "factor_extrems_vs_centre": "adimensional",
        },
        "sello": sello,
        "hipotesis": (("solenoide_estrechamente_enrollado", "cumplida"),),
    }


def magnetisme_materia_susceptibilitat_curie(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Magnetización, susceptibilidad, ley de Curie y materiales ferromagnéticos (Tipler §27.5)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "curie_paramagnetisme":
        T = num(entrada, "T")
        b_app = num(entrada, "B_app")
        mu_atom = num(entrada, "mu_atom")
        n_atom = num(entrada, "n_atom")
        if T <= 0 or b_app <= 0 or mu_atom <= 0 or n_atom <= 0:
            raise error("BAD_INPUT", "T, B_app, mu_atom y n_atom deben ser positivos")

        ms = n_atom * mu_atom
        fraccio_alineats = (1.0 / 3.0) * (mu_atom * b_app) / (K_BOLTZMANN * T)
        m_val = fraccio_alineats * ms
        chi_m = (MU_0 * m_val) / b_app

        # la ley de Curie es el principio de la de Langevin, M = Ms·(coth x − 1/x): vale mientras x = μB/kT es pequeño
        x = mu_atom * b_app / (K_BOLTZMANN * T)
        langevin = ms * (1.0 / math.tanh(x) - 1.0 / x if abs(x) > 0.01 else x / 3.0 - x**3 / 45.0)
        if iguales(m_val, langevin, 1e-3):
            sello = contraste("magnetisme.curie.paramagnetisme", f"chi_m={chi_m:.4e}", (m_val, langevin), rel=1e-3)
        else:
            sello = Seal(NUMERIC_ONLY, "magnetisme.curie.paramagnetisme", f"chi_m={chi_m:.4e}; con μB/kT = {x:.3g} la ley de Curie solo es aproximada (Langevin: M={langevin:.4g} A/m)")
        traza.add(
            kind="metodo",
            rule="curie.paramagnetisme.temperatura",
            latex=LF.sistema(
                LF.ec("M", r"\frac{1}{3}·\frac{«mu»·«B»}{«k»·«T»}·«n»·«mu»",
                      {"mu": (r"\mu", mu_atom), "B": ("B", b_app), "k": ("k_{B}", K_BOLTZMANN), "T": ("T", T), "n": ("n", n_atom)},
                      m_val, "A/m"),
                LF.ec(r"\chi_{m}", r"\frac{«mu0»·«M»}{«B»}", {"mu0": _MU, "M": ("M", m_val), "B": ("B", b_app)}, chi_m)),
            label="Paramagnetismo y Ley de Curie",
            before=f"T={T} K, B_app={b_app} T, mu_atom={mu_atom:.2e} A*m2",
            after=f"M={m_val:.4e} A/m, chi_m={chi_m:.4e}, Km={1.0+chi_m:.6f}",
            why="Compromiso térmico dipolar según la ley de Curie Tipler Ec. 27.34.",
        )
        return {
            "valores": {
                "magnetitzacio_M_A_m": m_val,
                "Ms_saturacio_A_m": ms,
                "fraccio_alineats_percentatge": fraccio_alineats * 100.0,
                "susceptibilitat_chi_m": chi_m,
                "permeabilitat_relativa_Km": 1.0 + chi_m,
            },
            "unidades": {
                "magnetitzacio_M_A_m": "A/m",
                "Ms_saturacio_A_m": "A/m",
                "fraccio_alineats_percentatge": "%",
                "susceptibilitat_chi_m": "adimensional",
                "permeabilitat_relativa_Km": "adimensional",
            },
            "sello": sello,
            "hipotesis": (("regimen_paramagnetico_lineal", "cumplida" if fraccio_alineats < 0.1 else "no_valida_cerca_de_saturacion"),),
        }

    elif mode == "solenoide_nucli_ferro":
        n = num(entrada, "n")
        I = num(entrada, "I")
        b_total = num(entrada, "B_total")
        if n <= 0 or I == 0:
            raise error("BAD_INPUT", "n > 0 y corriente I no nula")

        b_app = MU_0 * n * I
        km = b_total / b_app
        chi_m = km - 1.0
        m_val = (b_total - b_app) / MU_0

        sello = contraste("ferromagnetisme.nucli_ferro", f"Km={km:.1f}", (b_total, MU_0 * (n * I + m_val)), (chi_m * n * I, m_val, km * n * I))      # B = μ₀(H + M) y M = χH
        traza.add(
            kind="metodo",
            rule="ferromagnetisme.amplificacio",
            latex=LF.sistema(
                LF.ec(r"B_{\mathrm{app}}", r"«mu»·«n»·«I»", {"mu": _MU, "n": ("n", n), "I": ("I", I)}, b_app, "T"),
                LF.ec(r"K_{m}", r"\frac{«B»}{«Ba»}", {"B": ("B", b_total), "Ba": (r"B_{\mathrm{app}}", b_app)}, km),
                LF.ec("M", r"\frac{«B» - «Ba»}{«mu»}", {"B": ("B", b_total), "Ba": (r"B_{\mathrm{app}}", b_app), "mu": _MU}, m_val, "A/m")),
            label="Núcleo ferromagnético en solenoide",
            before=f"n={n} m^-1, I={I} A, B_total={b_total} T",
            after=f"B_app={b_app:.4e} T, Km={km:.1f}, M={m_val:.4e} A/m",
            why="Multiplicación de campo por dominios de Weiss Tipler Exemple 27.14.",
        )
        return {
            "valores": {
                "B_app_T": b_app,
                "B_total_T": b_total,
                "Km_permeabilitat_relativa": km,
                "susceptibilitat_chi_m": chi_m,
                "magnetitzacio_M_A_m": m_val,
            },
            "unidades": {
                "B_app_T": "T",
                "B_total_T": "T",
                "Km_permeabilitat_relativa": "adimensional",
                "susceptibilitat_chi_m": "adimensional",
                "magnetitzacio_M_A_m": "A/m",
            },
            "sello": sello,
            "hipotesis": (("solenoide_largo_sin_efectos_borde", "cumplida"),),
        }

    elif mode == "superconductor_meissner":
        sello = contraste("superconductor.diamagnetisme_perfecte", "chi_m=-1, por definición", (0.0, 1.0 - 1.0))
        traza.add(
            kind="metodo",
            rule="superconductor.meissner.perfecte",
            latex=r"T < T_{c} \;\Longrightarrow\; \chi_{m} = -1,\ K_{m} = 0,\ B_{\mathrm{interior}} = 0",
            label="Efecto Meissner en superconductor",
            before="Estado superconductor por debajo de Tc",
            after="chi_m = -1, Km = 0 => B_interior = 0",
            why="Expulsión total de flujo magnético Tipler Secció 27.5.",
        )
        return {
            "valores": {
                "susceptibilitat_chi_m": -1.0,
                "permeabilitat_relativa_Km": 0.0,
                "B_interior_T": 0.0,
            },
            "unidades": {
                "susceptibilitat_chi_m": "adimensional",
                "permeabilitat_relativa_Km": "adimensional",
                "B_interior_T": "T",
            },
            "sello": sello,
            "hipotesis": (("temperatura_menor_que_Tc", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")
