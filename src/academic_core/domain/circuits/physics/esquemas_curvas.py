# SPDX-License-Identifier: MIT
"""Curvas físicas: cada punto lo calcula el motor o son los datos del enunciado."""

from __future__ import annotations

import copy
import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)
from academic_core.errors import AcademicCoreError


def _motor(operacion, entrada, dato, x, nombre) -> float | None:
    from academic_core.domain.circuits.physics.calculadoras import calcular

    otra = copy.deepcopy(entrada)
    otra[dato] = x
    try:
        r = calcular({"operacion": operacion, "entrada": otra})
    except (AcademicCoreError, ArithmeticError, ValueError, TypeError, KeyError, IndexError):
        return None
    y = r.valores[nombre] if nombre in r.valores else None
    return y if isinstance(y, (int, float)) and math.isfinite(y) else None


def _serie(operacion, entrada, dato, nombre, a, b, n=60) -> list[tuple[float, float]]:
    xs = [a + (b - a) * i / n for i in range(n + 1)]
    return [(x, y) for x in xs for y in [_motor(operacion, entrada, dato, x, nombre)] if y is not None]


def _grafica(titulo, descripcion, series, ejex, ejey, marcas=(), lineas_y=(), puntos=False, nota="") -> Esquema | None:
    """series: [(puntos, color, nombre)]; marcas: [(x, y, rótulo)]; lineas_y: [(y, rótulo, color)]."""
    todos = [p for serie, _, _ in series for p in serie] + [(x, y) for x, y, _ in marcas]
    if len(todos) < 2:
        return None
    xs = [x for x, _ in todos]
    ys = [y for _, y in todos] + [y for y, _, _ in lineas_y]
    xa, xb, ya, yb = min(xs), max(xs), min(ys), max(ys)
    if xa == xb:
        return None
    margen = 0.08 * (yb - ya) or 0.1 * abs(yb) or 1.0
    lienzo = Lienzo()
    ejes = Ejes(xa, xb, ya - margen, yb + margen, (90, 55, 605, 340))
    lienzo.linea(90, 340, 605, 340, GRIS)
    lienzo.linea(90, 55, 90, 340, GRIS)
    for i in range(5):
        x, y = xa + (xb - xa) * i / 4, ya + (yb - ya) * i / 4
        lienzo.fijo(ejes.x(x), 358, numero(x), GRIS, 11, "middle")
        if yb > ya:
            lienzo.fijo(84, ejes.y(y) + 4, numero(y), GRIS, 11, "end")
    for serie, color, nombre in series:
        if puntos:
            for x, y in serie:
                lienzo.circulo(*ejes.p(x, y), 3.5, color, color, nombre=nombre)
        if len(serie) > 1:
            lienzo.curva([ejes.p(x, y) for x, y in serie], color, 2, nombre=nombre)
    for y, rotulo, color in lineas_y:
        lienzo.linea(90, ejes.y(y), 605, ejes.y(y), color, 1.4, True, nombre=rotulo)
        lienzo.texto(600, ejes.y(y) - 6, rotulo, color, ancla="end")
    for x, y, rotulo in marcas:
        lienzo.circulo(*ejes.p(x, y), 5, ROJO, ROJO, nombre="marca")
        lienzo.texto(ejes.x(x) + 8, ejes.y(y) - 8, rotulo, ROJO)
    lienzo.fijo(605, 380, ejex, NEGRO, 13, "end")
    lienzo.fijo(12, 44, ejey, NEGRO, 13)
    return lienzo.esquema(titulo, descripcion, nota)


def maxwell_velocidades(entrada, v) -> Esquema | None:
    op, vrms = "distribucion_maxwell_boltzmann_velocidades", v["rapidez_rms_m_s"]
    serie = _serie(op, entrada, "v", "densidad_probabilidad_f_v", vrms * 0.02, vrms * 2.6, 70)
    marcas = ([(entrada["v"], v["densidad_probabilidad_f_v"], f"v = {numero(entrada['v'], 'm/s')}")]
              if "v" in entrada else [])
    return _grafica("Distribución de Maxwell-Boltzmann", f"Rapidez más probable "
                    f"{numero(v['rapidez_mas_probable_v_p_m_s'], 'm/s')}, media {numero(v['rapidez_media_v_m_s'], 'm/s')}"
                    f" y cuadrática media {numero(vrms, 'm/s')}.", [(serie, AZUL, "f(v)")], "v (m/s)", "f(v)",
                    marcas, nota="Curva calculada por el motor punto a punto.")


def atmosfera(entrada, v) -> Esquema | None:
    z = v["altura_z_m"]
    serie = _serie("atmosfera_barometrica_distribucion", entrada, "z", "densidad_altura_rho_z", 0.0,
                   max(2 * z, 3 * v["altura_escala_H_m"]))
    return _grafica("Atmósfera isoterma", f"La densidad cae con la altura; escala H = "
                    f"{numero(v['altura_escala_H_km'], 'km')}.", [(serie, AZUL, "ρ(z)")], "altura z (m)", "ρ",
                    [(z, v["densidad_altura_rho_z"], f"ρ = {numero(v['densidad_altura_rho_z'])}")],
                    nota="Curva calculada por el motor.")


def batidos(entrada, v) -> Esquema | None:
    serie = _serie("batidos_ondas", entrada, "t_s", "valor_en_t", 0.0, v["periodo_batido_s"], 700) if (
        v["periodo_batido_s"] * v["frecuencia_media_Hz"] < 140) else []
    env = _serie("batidos_ondas", entrada, "t_s", "envolvente_en_t", 0.0, v["periodo_batido_s"], 120)
    series = [(serie, AZUL, "señal"), (env, ROJO, "envolvente"), ([(x, -y) for x, y in env], ROJO, "envolvente −")]
    return _grafica("Batidos", f"Dos frecuencias próximas dan una amplitud que late a "
                    f"{numero(v['frecuencia_batido_Hz'], 'Hz')}.", series, "t (s)", "amplitud",
                    nota="Un periodo de batido, calculado por el motor.")


def transmisibilidad(entrada, v) -> Esquema | None:
    aislar = "frecuencia_natural_Hz" in entrada
    op = "aislamiento_vibraciones_transmisibilidad" if aislar else "transmisibilidad_vibracion"
    dato, fn = (("frecuencia_excitacion_Hz", entrada["frecuencia_natural_Hz"]) if aislar
                else ("f_excitacion_Hz", entrada["f_natural_Hz"]))
    f = entrada[dato]
    serie = _serie(op, entrada, dato, "transmisibilidad", fn * 0.05, max(f * 1.3, fn * 3), 120)
    return _grafica("Transmisibilidad de vibraciones", f"A {numero(f, 'Hz')} pasa una fracción "
                    f"{numero(v['transmisibilidad'])}; resonancia cerca de {numero(fn, 'Hz')}.",
                    [(serie, AZUL, "T(f)")], "frecuencia de excitación (Hz)", "T",
                    [(f, v["transmisibilidad"], f"T = {numero(v['transmisibilidad'])}")],
                    lineas_y=[(1.0, "T = 1", GRIS)], nota="Curva calculada por el motor.")


def difusion(entrada, v) -> Esquema | None:
    x = entrada["x_evaluacion_m"]
    serie = _serie("difusion_arrhenius", entrada, "x_evaluacion_m", "concentracion_relativa_en_x", 0.0,
                   max(3 * v["longitud_difusion_m"], x))
    return _grafica("Perfil de difusión", f"Concentración relativa a lo largo de la profundidad; longitud de difusión "
                    f"{numero(v['longitud_difusion_m'], 'm')}.", [(serie, AZUL, "c(x)")], "profundidad x (m)", "C/Cs",
                    [(x, v["concentracion_relativa_en_x"], numero(v["concentracion_relativa_en_x"]))],
                    nota="Curva calculada por el motor.")


def magnetizacion(entrada, v) -> Esquema | None:
    B = entrada["B_T"]
    serie = _serie("magnetizacion_langevin_brillouin", entrada, "B_T", "magnetizacion_A_m", 0.01 * abs(B or 1),
                   2.5 * abs(B or 1))
    return _grafica("Curva de magnetización", f"La magnetización se satura al crecer B; en {numero(B, 'T')} vale "
                    f"{numero(v['magnetizacion_A_m'], 'A/m')}.", [(serie, AZUL, "M(B)")], "B (T)", "M (A/m)",
                    [(B, v["magnetizacion_A_m"], numero(v["magnetizacion_A_m"]))],
                    lineas_y=[(entrada["magnetizacion_saturacion_A_m"], "saturación", GRIS)],
                    nota="Curva calculada por el motor.")


def planck(entrada, v) -> Esquema | None:
    T, lm = v["temperatura_K"], v["lambda_max_micrometros"]
    xs = [lm * (0.2 + 0.04 * i) for i in range(120)]

    def forma(x):  # forma de Planck B(λ), normalizada a su máximo
        u = 4.965114 * lm / x
        return (lm / x) ** 5 * (math.exp(4.965114) - 1) / (math.exp(u) - 1)

    return _grafica("Ley de Wien", f"A {numero(T, 'K')} el cuerpo negro emite sobre todo en "
                    f"{numero(lm, 'μm')}.", [([(x, forma(x)) for x in xs], AZUL, "B(λ)")], "λ (μm)", "B / Bmáx",
                    [(lm, 1.0, f"máximo en {numero(lm, 'μm')}")], nota="Forma de la ley de Planck, normalizada.")


def maxwell_energias(entrada, v) -> Esquema | None:
    kT, U0 = v["k_B_T_eV"], v["barrera_U0_eV"]
    tope = max(6 * kT, 1.4 * U0)

    def f(e):
        return 2 * math.sqrt(e / math.pi) * math.exp(-e / kT) / kT ** 1.5

    xs = [tope * i / 120 for i in range(121)]
    cola = [(e, f(e)) for e in xs if e >= U0]
    return _grafica("Distribución de energías", f"Fracción de partículas por encima de {numero(U0, 'eV')}: "
                    f"{numero(v['porcentaje_superar_barrera'])} %.",
                    [([(e, f(e)) for e in xs], AZUL, "f(E)"), (cola, ROJO, "por encima de U0")], "E (eV)", "f(E)",
                    [(U0, f(U0), f"U0 = {numero(U0, 'eV')}")], nota="En rojo, la cola que supera la barrera.")


def posicion_tiempo(entrada, v) -> Esquema | None:
    if "t" in entrada:
        op, dato, nombre, t = "integrar_aceleracion_1d", "t", "x", entrada["t"]
    else:
        op, dato, nombre, t = "dinamica_inversa_analitica", "t_evaluacion_s", "posicion_m", entrada["t_evaluacion_s"]
    serie = _serie(op, entrada, dato, nombre, 0.0, 1.5 * t or 1.0)
    return _grafica("Posición frente al tiempo", f"En t = {numero(t, 's')} la posición es {numero(v[nombre], 'm')}.",
                    [(serie, AZUL, "x(t)")], "t (s)", "x (m)", [(t, v[nombre], f"x = {numero(v[nombre], 'm')}")],
                    nota="Curva calculada por el motor.")


def pozo_potencial(entrada, v) -> Esquema | None:
    x, E = v["x_eval_m"], entrada["energia_mecanica_E_J"]
    ancho = max(abs(x) * 2.5, 1.0)
    serie = _serie("calculadora_energia_pozo_potencial_general", entrada, "x_eval_m", "energia_potencial_J", -ancho,
                   ancho, 80)
    return _grafica("Energía potencial", f"En x = {numero(x, 'm')} la fuerza es "
                    f"{numero(v['fuerza_conservativa_N'], 'N')}; la línea marca la energía total.",
                    [(serie, AZUL, "U(x)")], "x (m)", "U (J)", [(x, v["energia_potencial_J"], "punto pedido")],
                    lineas_y=[(E, f"E = {numero(E, 'J')}", VERDE)], nota="Curva calculada por el motor.")


def potencial_orbital(entrada, v) -> Esquema | None:
    r, eps = entrada["r_m"], entrada["eps_energia_J_kg"]
    a, b = v["r_periapsis_m"], v["r_apoapsis_m"]
    if not (math.isfinite(a) and math.isfinite(b) and b > a > 0):
        return None
    serie = _serie("potencial_efectivo_orbita", entrada, "r_m", "U_efectivo_en_r_J_kg", a * 0.85, b * 1.2, 80)
    return _grafica("Potencial efectivo de la órbita", f"El radio oscila entre {numero(a, 'm')} y {numero(b, 'm')}.",
                    [(serie, AZUL, "Uef(r)")], "r (m)", "Uef (J/kg)",
                    [(r, v["U_efectivo_en_r_J_kg"], "r pedido")], lineas_y=[(eps, "energía", VERDE)],
                    nota="Curva calculada por el motor.")


def gravedad_altura(entrada, v) -> Esquema | None:
    h = entrada["h"]
    serie = _serie("gravedad_efectiva", entrada, "h", "g_exacto", 0.0, max(4 * h, entrada["R_T"] / 4))
    return _grafica("Gravedad con la altura", f"A {numero(h, 'm')} de altura g = {numero(v['g_exacto'], 'm/s²')}.",
                    [(serie, AZUL, "g(h)")], "altura (m)", "g (m/s²)",
                    [(h, v["g_exacto"], f"g = {numero(v['g_exacto'])}")], nota="Curva calculada por el motor.")


def saturacion_agua(entrada, v) -> Esquema | None:
    sat = "presion_MPa" not in entrada
    if sat:
        T = entrada["T_C"]
        serie = _serie("propiedades_saturacion_agua", entrada, "T_C", "presion_MPa", max(T - 80, 1.0), T + 80, 40)
        return _grafica("Curva de saturación del agua", f"A {numero(T, '°C')} el agua hierve a "
                        f"{numero(v['presion_MPa'], 'MPa')}.", [(serie, AZUL, "p(T)")], "T (°C)", "p (MPa)",
                        [(T, v["presion_MPa"], numero(v["presion_MPa"], "MPa"))],
                        nota="Tabla del motor; a la izquierda, líquido; a la derecha, vapor.")
    T = entrada["T_C"]
    serie = _serie("propiedades_sobrecalentado_agua", entrada, "T_C", "entalpia_kJ_kg",
                   v["temperatura_saturacion_C"], T + 120, 40)
    return _grafica("Vapor sobrecalentado", f"A {numero(entrada['presion_MPa'], 'MPa')} y {numero(T, '°C')} la "
                    f"entalpía es {numero(v['entalpia_kJ_kg'], 'kJ/kg')}.", [(serie, ROJO, "h(T)")], "T (°C)",
                    "h (kJ/kg)", [(T, v["entalpia_kJ_kg"], numero(v["entalpia_kJ_kg"]))], nota="Tabla del motor.")


def seccion_uranio(entrada, v) -> Esquema | None:
    E = entrada["energia_MeV"]
    serie = _serie("secciones_eficaces_235u_evaluadas", entrada, "energia_MeV", "seccion_barn", E * 0.5, E * 2.0, 40)
    return _grafica("Sección eficaz del U-235", f"Reacción de {entrada['reaccion']}: {numero(v['seccion_barn'])} barn "
                    f"a {numero(E, 'MeV')}.", [(serie, AZUL, "σ(E)")], "E (MeV)", "σ (barn)",
                    [(E, v["seccion_barn"], numero(v["seccion_barn"], "barn"))], nota="Valores del motor.")


def histeresis(entrada, v) -> Esquema | None:
    pts = [(float(h), float(b)) for h, b in entrada["puntos_H_B"]]
    return _grafica("Ciclo de histéresis", f"Remanencia {numero(v['remanencia_Br_T'], 'T')} y campo coercitivo "
                    f"{numero(v['coercitividad_Hc_A_m'], 'A/m')}.", [([*pts, pts[0]], AZUL, "B(H)")], "H (A/m)",
                    "B (T)", puntos=False, nota="Polígono que une los puntos dados.")


def historia_campo(entrada, v) -> Esquema | None:
    h = entrada["historia_campo_T"]
    return _grafica("Historia del campo aplicado", f"Secuencia de {len(h)} valores; la magnetización final es "
                    f"{numero(v['magnetizacion_final_A_m'], 'A/m')}.",
                    [([(float(i), float(x)) for i, x in enumerate(h)], AZUL, "B")], "paso", "B (T)", puntos=True,
                    nota="El resultado depende de todo el recorrido, no solo del último valor.")


def plasticidad(entrada, v) -> Esquema | None:
    pts = [(float(a), float(b)) for a, b in entrada["puntos_tension_deformacion"]]
    if pts[0][0] > pts[-1][0] or max(abs(a) for a, _ in pts) > max(abs(b) for _, b in pts):
        pts = [(b, a) for a, b in pts]  # deformación en horizontal
    return _grafica("Curva tensión-deformación", f"Fluencia en {numero(v['deformacion_fluencia'])} y módulo "
                    f"posterior {numero(v['modulo_tangente_postfluencia_Pa'], 'Pa')}.", [(pts, AZUL, "σ(ε)")],
                    "deformación", "tensión (Pa)", puntos=True, nota="Puntos del enunciado.")


def regresion(entrada, v) -> Esquema | None:
    pts = [(float(a), float(b)) for a, b in zip(entrada["x_datos"], entrada["y_datos"])]
    x = entrada["x_evaluacion"]
    xs = [min(min(p[0] for p in pts), x), max(max(p[0] for p in pts), x)]
    recta = [(a, v["pendiente"] * a + v["intercepto"]) for a in xs]
    return _grafica("Ajuste por mínimos cuadrados", f"Recta de pendiente {numero(v['pendiente'])} e intercepto "
                    f"{numero(v['intercepto'])}; r² = {numero(v['r_cuadrado'])}.",
                    [(recta, VERDE, "recta")],
                    "x", "y", [(a, b, "") for a, b in pts] + [(x, v["prediccion_en_x"], "predicción")],
                    nota="Puntos: datos y predicción.")


def calibracion(entrada, v) -> Esquema | None:
    pts = [(float(a), float(b)) for a, b in zip(entrada["referencias"], entrada["lecturas"])]
    ideal = [(min(a for a, _ in pts), min(a for a, _ in pts)), (max(a for a, _ in pts), max(a for a, _ in pts))]
    return _grafica("Calibración", f"Sesgo medio {numero(v['sesgo_medio'])}: corrección "
                    f"{numero(v['correccion_recomendada'])}.", [(ideal, GRIS, "ideal")], "referencia", "lectura",
                    [(a, b, "") for a, b in pts], nota="La línea gris sería un instrumento sin error.")


def histograma(entrada, v) -> Esquema | None:
    if "niveles_banda_dB" in entrada:
        def plano(x):  # el motor admite cada valor suelto o envuelto en una lista de uno
            return float(x[0] if isinstance(x, list) else x)

        datos = [plano(x) for x in entrada["niveles_banda_dB"]]
        etiquetas = [numero(plano(f), "Hz") for f in entrada["frecuencias_Hz"]]
        titulo, texto = "Espectro de ruido", f"Nivel total {numero(v['nivel_total_dB'], 'dB')}."
    else:
        datos, etiquetas = entrada["muestras"], [str(i + 1) for i in range(len(entrada["muestras"]))]
        titulo, texto = "Muestras y media", f"Media {numero(v['media_muestral'])} y desviación " \
                                            f"{numero(v['desviacion_estandar_s'])}."
    if not datos or len(datos) > 40:
        return None
    lienzo = Lienzo()
    bajo, alto = min(0.0, *datos), max(datos) or 1.0
    paso = 520 / len(datos)
    base = 340 - 270 * (0 - bajo) / (alto - bajo)
    lienzo.linea(70, base, 600, base, GRIS)
    for i, (d, e) in enumerate(zip(datos, etiquetas)):
        y = 340 - 270 * (d - bajo) / (alto - bajo)
        lienzo.rect(75 + paso * i, min(y, base), paso * 0.7, abs(base - y), AZUL, "none", nombre="barra")
        lienzo.fijo(75 + paso * (i + 0.35), min(y, base) - 6, numero(d), NEGRO, 11, "middle")
        lienzo.fijo(75 + paso * (i + 0.35), 362, e, GRIS, 11, "middle")
    if "media_muestral" in v:
        y = 340 - 270 * (v["media_muestral"] - bajo) / (alto - bajo)
        lienzo.linea(70, y, 600, y, ROJO, 1.6, True, nombre="media")
    return lienzo.esquema(titulo, texto, "Alturas a escala.")


def posiciones_medidas(entrada, v) -> Esquema | None:
    if "masas_kg" in entrada:
        pts = [(float(t), float(m)) for t, m in zip(entrada["tiempos_s"], entrada["masas_kg"])]
        return _grafica("Masa variable", f"La masa baja de {numero(v['masa_inicial_kg'], 'kg')} a "
                        f"{numero(v['masa_final_kg'], 'kg')} y se gana {numero(v['delta_v_total_m_s'], 'm/s')}.",
                        [(pts, AZUL, "m(t)")], "t (s)", "masa (kg)", puntos=True, nota="Datos del enunciado.")
    tiempos = entrada["tiempos_s"] if "tiempos_s" in entrada else entrada["t"]
    pos = entrada["posiciones_m"] if "posiciones_m" in entrada else entrada["x"]
    pts = [(float(t), float(x)) for t, x in zip(tiempos, pos)]
    extra = (f"fuerza máxima {numero(v['fuerza_maxima_abs_N'], 'N')}" if "fuerza_maxima_abs_N" in v
             else f"velocidad media {numero(v['v_media_global'], 'm/s')}")
    return _grafica("Posiciones medidas", f"Datos posición-tiempo; {extra}.", [(pts, AZUL, "x(t)")], "t (s)", "x (m)",
                    puntos=True, nota="Puntos del enunciado unidos por tramos rectos.")


def potencial_muestreado(entrada, v) -> Esquema | None:
    pts = [(float(x), float(u)) for x, u in entrada["muestras_potencial"]]
    return _grafica("Potencial y puntos de retorno", f"Oscila entre {numero(v['x_retorno_izquierdo_m'], 'm')} y "
                    f"{numero(v['x_retorno_derecho_m'], 'm')} con periodo {numero(v['periodo_s'], 's')}.",
                    [(pts, AZUL, "U(x)")], "x (m)", "U (J)", puntos=True,
                    lineas_y=[(entrada["energia_J"], "energía total", VERDE)], nota="Muestras del enunciado.")


def secciones_tabla(entrada, v) -> Esquema | None:
    pts = [(float(e), float(s)) for e, s in zip(entrada["energias_MeV"], entrada["secciones_barn"])]
    E = entrada["energia_incidente_MeV"]
    return _grafica("Sección eficaz de la reacción", f"A {numero(E, 'MeV')}, σ = "
                    f"{numero(v['seccion_eficaz_barn'], 'barn')}; camino libre medio "
                    f"{numero(v['camino_libre_medio_m'], 'm')}.", [(pts, AZUL, "σ(E)")], "E (MeV)", "σ (barn)",
                    [(E, v["seccion_eficaz_barn"], "interpolada")], puntos=True, nota="Tabla del enunciado.")


def canal(entrada, v) -> Esquema | None:
    pts = [(float(u), float(y)) for y, u in zip(v["perfil_y_m"], v["perfil_u_m_s"])]
    return _grafica("Perfil de velocidad en el canal", f"Flujo de {entrada['modo']}: velocidad máxima "
                    f"{numero(v['velocidad_maxima_m_s'], 'm/s')}.", [(pts, AZUL, "u(y)")], "u (m/s)", "y (m)",
                    puntos=True, nota="Perfil calculado por el motor.")


def fluencia(entrada, v) -> Esquema | None:
    t = entrada["t_s"]
    serie = _serie("viscoelasticidad_kelvin_voigt", entrada, "t_s", "deformacion", 0.0,
                   max(t * 1.5, 5 * v["tau_relajacion_s"]))
    return _grafica("Fluencia viscoelástica", f"La deformación crece hacia {numero(v['deformacion_asintotica'])} "
                    f"con tiempo característico {numero(v['tau_relajacion_s'], 's')}.", [(serie, AZUL, "ε(t)")],
                    "t (s)", "deformación", [(t, v["deformacion"], numero(v["deformacion"]))],
                    lineas_y=[(v["deformacion_asintotica"], "límite", GRIS)], nota="Curva calculada por el motor.")


def solucion_numerica(entrada, v) -> Esquema | None:
    if entrada["modo"] != "oscilador_armonico":
        return None
    T = entrada["t_final_s"]
    serie = _serie("integrador_edo_convergencia", entrada, "t_final_s", "x_final_numerico", T / 40, T, 39)
    return _grafica("Integración numérica", f"Solución con {entrada['metodo'].upper()}: error final "
                    f"{numero(v['error_absoluto_final'])}.", [(serie, AZUL, "x(t)")], "t (s)", "x",
                    [(T, v["x_final_numerico"], f"x = {numero(v['x_final_numerico'])}")],
                    nota="Curva calculada por el motor.")
