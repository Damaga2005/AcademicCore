# SPDX-License-Identifier: MIT
"""Fórmulas de óptica geométrica, interferencia, difracción, polarización y fotónica (ver ``desarrollo.py``)."""

from __future__ import annotations

from collections.abc import Mapping

from .datos_vidrios import entrada_vidrio
from .desarrollo import Ley


def _malus(d: Mapping):
    angulos = d.get("angulos_polarizadores_deg") or []
    natural = bool(d.get("haz_inicial_no_polarizado"))
    s = {"I": "I_{0}|intensidad_incidente_W_m2|W/m^{2}", "T": "T|transmitancia_total|"}
    lineas = [("Ley de Malus", "", r"I_{n}\;=\;I_{n-1}\,\cos^{2}\left(\theta_{n} - \theta_{n-1}\right)")]
    for i in range(len(angulos)):
        s[f"a{i}"], s[f"I{i}"] = rf"\theta_{{{i + 1}}}|angulos_polarizadores_deg.{i}|°", f"I_{{{i + 1}}}|trazado_intensidades_etapas.{i}|W/m^{{2}}"
        if i:
            lineas.append(("", f"I{i}", rf"«I{i - 1}»·\cos^{{2}}\left(«a{i}» - «a{i - 1}»\right)"))
        elif natural:
            lineas.append(("", "I0", r"\frac{«I»}{2}"))
    if angulos:
        lineas.append(("Fracción que pasa", "T", rf"\frac{{«I{len(angulos) - 1}»}}{{«I»}}"))
    return s, lineas



def _pelicula(d: Mapping):
    a, n, m = d["n_medio_exterior"], d["n_pelicula"], d["n_substrato"]
    iguales = (a < n) == (n < m)                            # las dos reflexiones cambian (o no) de signo a la vez
    return {
        "l": r"\lambda|longitud_onda_m|m", "a": "n_{0}|n_medio_exterior|", "n": "n|n_pelicula|", "s": "n_{s}|n_substrato|", "t": "t|grosor_minimo_m|m", "o": "n_{ideal}|n_pelicula_optimo|"}, [
        ("Las dos reflexiones se anulan", "", r"2\,n\,t\;=\;\frac{\lambda}{2}" if iguales else r"2\,n\,t\;=\;\lambda"), ("", "t", r"\frac{«l»}{4·«n»}" if iguales else r"\frac{«l»}{2·«n»}"),
        ("Índice que no deja reflejo", "o", r"\sqrt{«a»·«s»}")]


_SNELL = {
    "n": "n_{1}|n1|", "m": "n_{2}|n2|", "i": r"\theta_{1}|angulo_incidencia_deg|°", "t": r"\theta_{2}|angulo_refraccion_deg|°", "c": r"\theta_{c}|angulo_critico_deg|°",
    "a": r"r_{s}||", "b": r"r_{p}||", "R": "R|reflectancia_R|", "T": "T|transmitancia_T|", "A": "A|angulo_vertice_prisma_deg|°", "N": "n||", "d": r"\delta_{min}|desviacion_minima_prisma_deg|°",
}


def _snell(d: Mapping):
    n, m = d["n1"], d["n2"]
    return _SNELL, [
        ("Ley de Snell", "", r"n_{1}\sin\theta_{1}\;=\;n_{2}\sin\theta_{2}"), ("", "t", r"\arcsin\left(\frac{«n»·\sin «i»}{«m»}\right)"),
        *([("Ángulo crítico", "c", r"\arcsin\left(\frac{«m»}{«n»}\right)")] if n > m else []),
        ("Luz reflejada (Fresnel)", "a", r"\frac{«n»·\cos «i» - «m»·\cos «t»}{«n»·\cos «i» + «m»·\cos «t»}"), ("", "b", r"\frac{«m»·\cos «i» - «n»·\cos «t»}{«m»·\cos «i» + «n»·\cos «t»}"),
        ("", "R", r"\frac{«a»^{2} + «b»^{2}}{2}"), ("", "T", "1 - «R»"),
        ("Desviación mínima del prisma", "N", r"\frac{«m»}{«n»}" if m >= n else r"\frac{«n»}{«m»}"), ("", "d", r"2·\arcsin\left(«N»·\sin\left(\frac{«A»}{2}\right)\right) - «A»"),
    ]


_FIBRA = {
    "n": "n_{1}|n1|", "m": "n_{2}|n2|", "a": "a|radio_nucleo_m|m", "l": r"\lambda|lambda_vacio_m|m", "L": "L|longitud_m|m", "k": r"\alpha|atenuacion_db_km|dB/km", "A": "NA|apertura_numerica|", "V": "V|parametro_V|",
    "t": r"\theta_{a}|angulo_aceptacion_rad|rad", "M": "M|modos_aprox|", "c": r"\lambda_{c}|lambda_corte_m|m", "P": "P|perdida_total_dB|dB", "j": "j_{0,1}|=2.405|",
    "s": r"\Delta\tau_{modal}|tau_modal_s|s", "D": r"D|D_cromatica_ps_nm_km|ps/(nm\cdot km)", "d": r"\Delta\lambda|delta_lambda_nm|nm", "r": r"\Delta\tau_{crom}|tau_cromatica_s|s", "x": r"\Delta\tau|tau_total_s|s", "C": "c|=c|m/s",
}
_NA = [("Apertura numérica", "A", r"\sqrt{«n»^{2} - «m»^{2}}"), ("Parámetro V", "V", r"\frac{2·\pi·«a»·«A»}{«l»}")]

_X = "calculadora_difraccio_fraunhofer_i_xarxes"

def _fibra(d):
    # con NA ≥ 1 entra la luz de cualquier ángulo: no hay arcoseno que hacer
    entra_todo = float(d["n1"]) ** 2 - float(d["n2"]) ** 2 >= 1
    angulo = ("Entra la luz de cualquier ángulo", "", r"NA \ge 1\;\Rightarrow\;\theta_{a} = 90^{\circ}") if entra_todo else ("Ángulo de aceptación", "t", r"\arcsin\left(«A»\right)")
    return _FIBRA, [*_NA, angulo, ("Modos que caben", "M", r"\frac{«V»^{2}}{2}"), ("Longitud de onda de corte", "c", r"\frac{2·\pi·«a»·«A»}{«j»}"), ("Pérdida total", "P", r"«k»·\frac{«L»}{1000}")]


def _vidrio(d):
    """n² = 1 + Σ Bᵢλ²/(λ² − Cᵢ) con los coeficientes del catálogo, en el color pedido y en las tres rayas del número de Abbe."""
    try:
        c = entrada_vidrio(d["vidrio"])
    except ValueError:
        return {}, []
    s = {"l": r"\lambda|longitud_onda_um|\mu m", "n": r"n(\lambda)|indice_n|", "d": "n_{d}|nd_calculado|", "F": "n_{F}||", "C": "n_{C}||", "V": "V_{d}|Vd_calculado|", "a": r"\lambda_{d}|=0.58756|\mu m", "b": r"\lambda_{F}|=0.48613|\mu m", "e": r"\lambda_{C}|=0.65627|\mu m"}
    s |= {f"{x}{i}": f"{x}_{{{i}}}|={c[f'{x}{i}']!r}|" + (r"\mu m^{2}" if x == "C" else "") for x in "BC" for i in (1, 2, 3)}

    def n(onda: str) -> str:
        return r"\sqrt{1 + " + " + ".join(rf"\frac{{«B{i}»·«{onda}»^{{2}}}}{{«{onda}»^{{2}} - «C{i}»}}" for i in (1, 2, 3)) + "}"
    return s, [("Fórmula de Sellmeier, con los coeficientes del vidrio", "n", n("l")), ("Índice en las rayas d, F y C", "d", n("a")), ("", "F", n("b")), ("", "C", n("e")), ("Número de Abbe: cuanto mayor, menos dispersa", "V", r"\frac{«d» - 1}{«F» - «C»}")]


LEYES: list[Ley] = [
    Ley("calculadora_snell_reflexio_total", {}, (), segun=_snell),
    Ley("calculadora_lents_primes_i_dioptres", {
        "s": "s|posicion_objeto_s_m|m", "f": "f'|distancia_focal_f_m|m", "P": "P|potencia_dioptrias_D|D", "i": "s'|posicion_imagen_s_prima_m|m", "b": r"\beta|aumento_lateral|", "y": "y|altura_objeto_y_m|m", "Y": "y'||m"}, [
        ("Potencia de la lente", "P", r"\frac{1}{«f»}"), ("Ecuación de la lente", "", r"\frac{1}{s'} - \frac{1}{s}\;=\;\frac{1}{f'}"), ("", "i", r"\frac{«s»·«f»}{«s» + «f»}"),
        ("Aumento y tamaño de la imagen", "b", r"\frac{«i»}{«s»}"), ("", "Y", "«b»·«y»"),
    ], {"tipo": "lente_delgada"}),
    Ley("calculadora_lents_primes_i_dioptres", {
        "n": "n_{1}|n1|", "m": "n_{2}|n2|", "R": "R|radio_curvatura_R_m|m", "s": "s|posicion_objeto_s_m|m", "i": "s'|posicion_imagen_s_prima_m|m", "b": r"\beta|aumento_lateral|", "P": "P|potencia_dioptrio|D"}, [
        ("Potencia de la superficie", "P", r"\frac{«m» - «n»}{«R»}"), ("Ecuación del dioptrio", "", r"\frac{n_{2}}{s'} - \frac{n_{1}}{s}\;=\;\frac{n_{2} - n_{1}}{R}"), ("", "i", r"\frac{«m»}{«P» + \frac{«n»}{«s»}}"),
        ("Aumento lateral", "b", r"\frac{«n»·«i»}{«m»·«s»}"),
    ], {"tipo": "dioptrio_esferico"}),
    Ley("calculadora_optica_matricial_abcd", {"A": "A|A|", "B": "B|B|m", "C": "C|C|m^{-1}", "D": "D|D|", "d": r"\det M|determinante|", "f": "f|distancia_focal_efectiva_m|m", "p": "f_{ant}|focal_frontal_m|m", "q": "f_{post}|focal_posterior_m|m"}, [
        ("El sistema es el producto de sus matrices", "", r"M\;=\;M_{n}\cdots M_{2}\,M_{1}"), ("Comprobar el determinante", "d", "«A»·«D» - «B»·«C»"), ("Focal del conjunto", "f", r"-\frac{1}{«C»}"), ("", "p", r"-\frac{«D»}{«C»}"), ("", "q", r"-\frac{«A»}{«C»}"),
    ]),
    Ley("instrumentos_opticos_aumentos", {"o": "f_{ob}|focal_objetivo_m|m", "e": "f_{oc}|focal_ocular_m|m", "M": "M|aumento|"}, [("Aumento del telescopio", "M", r"-\frac{«o»}{«e»}")], {"modo": "telescopio"}),
    Ley("instrumentos_opticos_aumentos", {"f": "f|focal_m|m", "D": "D|distancia_observacion_m|m", "M": "M|aumento|", "N": r"M_{\infty}|aumento_imagen_en_infinito|"}, [
        ("Imagen en el infinito, ojo relajado", "N", r"\frac{«D»}{«f»}"), ("Imagen en el punto próximo", "M", r"1 + \frac{«D»}{«f»}")], {"modo": "lupa"}),
    Ley("instrumentos_opticos_aumentos", {"o": "f_{ob}|focal_objetivo_m|m", "e": "f_{oc}|focal_ocular_m|m", "L": "L|distancia_tubo_m|m", "D": "D|distancia_observacion_m|m", "a": "m_{ob}|aumento_objetivo|", "b": "M_{oc}|aumento_ocular|", "M": "M|aumento|"}, [
        ("Aumento del objetivo", "a", r"-\frac{«L»}{«o»}"), ("Aumento del ocular", "b", r"1 + \frac{«D»}{«e»}"), ("Aumento total", "M", "«a»·«b»")], {"modo": "microscopio"}),
    Ley("aberracion_cromatica_lente", {
        "a": "n_{azul}|indice_azul|", "r": "n_{rojo}|indice_rojo|", "R": "R|radio_curvatura_m|m", "A": "f_{azul}|focal_azul_m|m", "B": "f_{rojo}|focal_roja_m|m", "D": r"\Delta f|delta_focal_m|m"}, [
        ("Cada color tiene su índice y su focal", "A", r"\frac{«R»}{«a» - 1}"), ("", "B", r"\frac{«R»}{«r» - 1}"), ("Aberración cromática", "D", "«B» - «A»")]),
    Ley("calculadora_interferencia_young_films", {
        "l": r"\lambda|longitud_onda_m|m", "L": "L|distancia_pantalla_m|m", "d": "d|separacion_rendijas_d_m|m", "y": "y|posicion_y_m|m", "i": r"\Delta y|interfranja_Delta_y_m|m", "p": r"\Delta\varphi|desfase_rad|rad", "I": r"\frac{I}{I_{max}}||"}, [
        ("Diferencia de camino", "", r"\Delta\;=\;d\,\sin\theta\;\approx\;d\,\frac{y}{L}"), ("Distancia entre franjas", "i", r"\frac{«l»·«L»}{«d»}"), ("Desfase en el punto", "p", r"\frac{2·\pi·«d»·«y»}{«l»·«L»}"), ("", "I", r"\cos^{2}\left(\frac{«p»}{2}\right)"),
    ], {"modo": "doble_rendija"}),
    Ley("calculadora_interferencia_young_films", {}, (), {"modo": "pelicula_delgada"}, _pelicula),
    Ley(_X, {
        "l": r"\lambda|longitud_onda_m|m", "N": "n|densidad_lineas_por_mm|mm^{-1}", "m": "m|orden_m|", "L": "N|numero_lineas_iluminadas|", "d": "d|espaciado_red_d_m|m", "t": r"\theta|angulo_difraccion_deg|°", "R": "R|poder_resolucion_R|",
        "D": r"\Delta\lambda|resolucion_longitud_onda_minima_m|m"}, [
        ("Separación entre líneas", "d", r"\frac{10^{-3}}{«N»}"), ("Ecuación de la red", "", r"d\,\sin\theta\;=\;m\,\lambda"), ("", "t", r"\arcsin\left(\frac{«m»·«l»}{«d»}\right)"),
        ("Poder de resolución", "R", "«m»·«L»"), ("", "D", r"\frac{«l»}{«R»}")], {"tipo": "red_difraccion"}),
    Ley(_X, {"l": r"\lambda|longitud_onda_m|m", "a": "a|ancho_rendija_a_m|m", "D": "D|distancia_pantalla_D_m|m", "t": r"\theta_{1}|angulo_primer_minimo_rad|rad", "w": r"2\theta_{1}|ancho_angular_central_rad|rad", "W": r"\Delta y|ancho_lineal_central_m|m"}, [
        ("Primer mínimo", "", r"a\,\sin\theta_{1}\;=\;\lambda"), ("", "t", r"\arcsin\left(\frac{«l»}{«a»}\right)"), ("Ancho del máximo central", "w", "2·«t»"), ("", "W", r"2·«D»·\tan «t»")], {"tipo": "rendija_simple"}),
    Ley(_X, {"l": r"\lambda|longitud_onda_m|m", "D": "D|diametro_apertura_D_m|m", "t": r"\theta_{R}|angulo_resolucion_rayleigh_rad|rad", "s": r"\theta_{R}|angulo_resolucion_rayleigh_arcsec|''"}, [
        ("Criterio de Rayleigh", "t", r"\frac{1.22·«l»}{«D»}"), ("", "s", r"«t»·\frac{180·3600}{\pi}")], {"tipo": "abertura_circular"}),
    Ley("calculadora_polaritzacio_malus_brewster", {"n": "n_{1}|n1|", "m": "n_{2}|n2|", "b": r"\theta_{B}|angulo_brewster_deg|°", "t": r"\theta_{2}|angulo_transmitido_deg|°"}, [
        ("Ángulo de Brewster", "b", r"\arctan\left(\frac{«m»}{«n»}\right)"), ("Rayo que pasa", "t", r"\arcsin\left(\frac{«n»·\sin «b»}{«m»}\right)")], {"modo": "brewster"}),
    Ley("calculadora_polaritzacio_malus_brewster", {}, (), {"modo": "ley_malus"}, _malus),
    Ley("actividad_optica", {"a": r"\left[\alpha\right]|rotacion_especifica_deg_cm3_g_dm|°", "l": "l|longitud_dm|dm", "c": "c|concentracion_g_ml|g/mL", "e": "ee|exceso_enantiomerico|", "t": r"\theta|angulo_rotacion_grados|°"}, [
        ("Ley de Biot", "t", "«a»·«l»·«c»·«e»")]),
    Ley("difraccio_obertura_i_criteri_ona_plana", {
        "c": "c|c|m/s", "f": "f|frecuencia|Hz", "D": "D|diametro_apertura|m", "L": "L|distancia_L|m", "l": r"\lambda|longitud_onda_m|m", "t": r"\theta|angulo_divergencia_rad|rad", "R": "z_{R}|distancia_rayleigh_m|m", "F": "N_{F}|numero_fresnel|"}, [
        ("Longitud de onda", "l", r"\frac{«c»}{«f»}"), ("Divergencia del haz", "t", r"\frac{1.22·«l»}{«D»}"), ("Distancia de Rayleigh", "R", r"\frac{\pi·\left(\frac{«D»}{2}\right)^{2}}{«l»}"), ("Número de Fresnel", "F", r"\frac{\left(\frac{«D»}{2}\right)^{2}}{«l»·«L»}")]),
    Ley("fibra_optica_parametros", _FIBRA, (), segun=_fibra),
    Ley("fibra_dispersion_modal", _FIBRA, [*_NA, ("Los rayos llegan a distinta hora", "s", r"\frac{«L»·\left(«n» - «m»\right)}{«C»}"), ("Dispersión cromática", "r", r"«D»·«d»·\frac{«L»}{1000}·10^{-12}"), ("Dispersión total", "x", r"\sqrt{«s»^{2} + «r»^{2}}")]),
    Ley("litografia_resolucion_dosis", {
        "l": r"\lambda|lambda_nm|nm", "A": "NA|NA|", "k": "k_{1}|factor_k1|", "D": "D|dosis_mJ_cm2|mJ/cm^{2}", "U": "D_{u}|umbral_resist_mJ_cm2|mJ/cm^{2}", "C": "CD|CD_min_nm|nm", "F": "DOF|DOF_total_nm|nm", "m": r"\frac{D}{D_{u}}|margen_dosis|"}, [
        ("Tamaño mínimo", "C", r"«k»·\frac{«l»}{«A»}"), ("Profundidad de foco", "F", r"\frac{«l»}{«A»^{2}}"), ("Margen de dosis", "m", r"\frac{«D»}{«U»}")]),
    Ley("dispersion_vidrio_catalogo", {}, (), segun=_vidrio),
    Ley("aberracion_esferica_lente", {
        "n": "n|indice_n|", "f": "f|focal_paraxial_m|m", "a": "a|radio_lente_m|m", "y": "y|altura_rayo_m|m", "R": "R||m", "e": "e||m", "z": "z||m", "i": "i||rad", "t": "t||rad", "Y": "y'||m", "g": r"\varphi||rad", "F": "f_{y}|focal_marginal_m|m",
        "P": "z_{p}|foco_paraxial_desde_vertice_m|m", "D": "LA|aberracion_longitudinal_m|m", "B": "D|diametro_circulo_confusion_en_foco_m|m"}, [
        ("Lente plano-convexa: radio y grosor", "R", r"\left(«n» - 1\right)·«f»"), ("", "e", r"«R» - \sqrt{«R»^{2} - «a»^{2}}"),
        ("El rayo entra por la cara curva", "z", r"«R» - \sqrt{«R»^{2} - «y»^{2}}"), ("", "i", r"\arcsin\left(\frac{«y»}{«R»}\right)"), ("", "t", r"\arcsin\left(\frac{«y»}{«n»·«R»}\right)"),
        ("Llega a la cara plana más bajo y sale", "Y", r"«y» - \left(«e» - «z»\right)·\tan\left(«i» - «t»\right)"), ("", "g", r"\arcsin\left(«n»·\sin\left(«i» - «t»\right)\right)"),
        ("Dónde corta el eje", "F", r"«e» + \frac{«Y»}{\tan\left(«g»\right)}"), ("Foco paraxial, medido desde el vértice", "P", r"«f» + «e»·\left(1 - \frac{1}{«n»}\right)"), ("", "D", "«P» - «F»"), ("Mancha en el foco paraxial", "B", r"2·\left|«Y» - \left(«P» - «e»\right)·\tan\left(«g»\right)\right|")]),
    Ley("aberraciones_seidel_aplicacion", {
        "a": "W_{040}|W040_esferica_lambdas|\\lambda", "b": "W_{131}|W131_coma_lambdas|\\lambda", "c": "W_{222}|W222_astigmatismo_lambdas|\\lambda", "d": "W_{220}|W220_curvatura_campo_lambdas|\\lambda", "e": "W_{311}|W311_distorsion_lambdas|\\lambda",
        "h": "H|altura_campo_relativa|", "l": r"\lambda|longitud_onda_nm|nm", "B": "W_{coma}|termino_coma_borde_lambdas|\\lambda", "C": "W_{ast}|termino_astigmatismo_borde_lambdas|\\lambda", "D": "W_{cur}|termino_curvatura_campo_borde_lambdas|\\lambda",
        "E": "W_{dis}|termino_distorsion_borde_lambdas|\\lambda", "P": r"W(0^{\circ})|W_borde_theta0_lambdas|\lambda", "Q": r"W(90^{\circ})|W_borde_theta90_lambdas|\lambda", "R": r"W(180^{\circ})|W_borde_theta180_lambdas|\lambda", "N": r"W(0^{\circ})|W_borde_theta0_nm|nm"}, [
        ("Error de la onda en la pupila", "", r"W\;=\;W_{040}\,\rho^{4} + W_{131}H\,\rho^{3}\cos\theta + W_{222}H^{2}\rho^{2}\cos^{2}\theta + W_{220}H^{2}\rho^{2} + W_{311}H^{3}\rho\cos\theta"),
        ("", "B", "«b»·«h»"), ("", "C", "«c»·«h»^{2}"), ("", "D", "«d»·«h»^{2}"), ("", "E", "«e»·«h»^{3}"),
        ("En el borde de la pupila", "P", "«a» + «B» + «C» + «D» + «E»"), ("", "Q", "«a» + «D»"), ("", "R", "«a» - «B» + «C» + «D» - «E»"), ("", "N", "«P»·«l»")]),
]

__all__ = ["LEYES"]
