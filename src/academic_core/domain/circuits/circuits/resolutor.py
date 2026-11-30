# SPDX-License-Identifier: MIT
"""Entrada única del motor de Circuitos: resolver un ejercicio y explicar la teoría (2026-11-30).

Tres funciones, pensadas para quien usa el laboratorio y no sabe qué módulo llamar:

* :func:`resolver` — un circuito (netlist SPICE o ``Circuit``) y lo que se pide (``"V(b)"``, ``"I(R1)"``,
  ``"P(R1)"``, ``"Thevenin(a,b)"``, ``"Norton(a,b)"``, ``"H(in,out)"``, ``"Z(a,b)"``, ``"EDO(in,out)"``, ``"Q"``).
  El motor elige el método (serie-paralelo, nodos, mallas, MNA, Thévenin; MNA simbólico para H, Z y EDO;
  punto de trabajo no lineal con diodos o transistores) y devuelve las respuestas, los pasos y la teoría
  del método usado.
* :func:`teoria` — una pregunta o un tema («Thévenin», «qué es el factor de calidad»): las leyes del
  catálogo de ecuaciones, las fichas de las calculadoras y los métodos que encajan, con su fórmula, su
  validez y cómo se comprueba.
* :func:`calcular` — una calculadora por su id o por un tema, con sus datos (``calcular("rlc", r="10 ohm", …)``).

No añade física nueva: encamina hacia lo que ya resuelve el motor y junta su explicación.
"""

from __future__ import annotations

import importlib
from decimal import Decimal
import inspect
import pkgutil
import re
from dataclasses import dataclass, field

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

# --------------------------------------------------------------------------- teoría de los métodos

METODOS = {
    "SERIE_PARALELO": ("Reducción serie-paralelo",
                       "Resistencias en serie se suman (R = R1 + R2); en paralelo se suman las conductancias "
                       "(1/R = 1/R1 + 1/R2). Con una sola fuente y una red que se reduce así, no hace falta plantear "
                       "ecuaciones: se reduce, se calcula la corriente total y se reparte con divisores de tensión "
                       "(V_k = V·R_k/ΣR) y de corriente (I_k = I·G_k/ΣG)."),
    "NODAL": ("Método de nodos",
              "Se toma un nodo de referencia y se escribe la ley de Kirchhoff de corrientes (KCL) en cada uno de los "
              "demás: Σ (V_i − V_j)/R_ij = corriente de las fuentes que entran. Salen N−1 ecuaciones lineales en las "
              "tensiones de nodo. Conviene cuando hay pocos nodos y fuentes de corriente."),
    "MALLAS": ("Método de mallas",
               "Se asigna una corriente a cada malla y se escribe la ley de Kirchhoff de tensiones (KVL): la suma de "
               "caídas R·I en la malla iguala a las fuentes de tensión. Salen tantas ecuaciones como mallas. Conviene "
               "cuando hay pocas mallas y fuentes de tensión."),
    "MNA": ("Análisis nodal modificado (MNA)",
            "Nodos más una incógnita de corriente por cada fuente de tensión (y por cada elemento que la necesite: "
            "op-amp ideal, fuentes controladas por corriente). Es el método general: vale para cualquier red lineal "
            "y es el que usan los simuladores tipo SPICE."),
    "THEVENIN": ("Teorema de Thévenin",
                 "Cualquier red lineal vista desde dos terminales equivale a una fuente V_Th en serie con R_Th. "
                 "V_Th es la tensión en vacío entre los terminales; R_Th es la resistencia vista con las fuentes "
                 "independientes anuladas (V en corto, I abiertas), o V_Th/I_cc. Norton es el dual: I_N = V_Th/R_Th "
                 "en paralelo con R_Th."),
    "NORTON": ("Teorema de Norton",
               "La red lineal vista desde dos terminales equivale a una fuente de corriente I_N (la de cortocircuito) "
               "en paralelo con R_N = R_Th. Se pasa de Thévenin a Norton con I_N = V_Th/R_Th."),
    "MNA_SIMBOLICO": ("MNA simbólico y función de transferencia",
                      "Cada elemento pasa a su impedancia en s (R, sL, 1/(sC)) y se resuelve el MNA con polinomios: "
                      "H(s) = V_salida/V_entrada es un cociente de polinomios en s. Sus raíces son ceros y polos; "
                      "con s = jω da la respuesta en frecuencia."),
    "EDO": ("Ecuación diferencial del circuito",
            "Si H(s) = N(s)/D(s), la salida y la entrada cumplen D(d/dt)·y = N(d/dt)·x: cada potencia de s es una "
            "derivada. Es la ecuación que se escribe a mano con KCL/KVL y las leyes de C (i = C dv/dt) y L "
            "(v = L di/dt)."),
    "TRANSITORIO": ("Régimen transitorio",
                    "Tras una conmutación en t = 0 la tensión de cada condensador y la corriente de cada bobina son "
                    "continuas (x(0⁺) = x(0⁻)). Con un almacenador, x(t) = x(∞) + [x(0⁺) − x(∞)]·e^(−t/τ) con τ = R_Th·C o "
                    "L/R_Th; con varios, la respuesta es una suma de modos e^(st) con s las raíces de la ecuación "
                    "característica (reales: sobreamortiguado; complejas: oscila amortiguado)."),
    "NO_LINEAL": ("Punto de trabajo con dispositivos no lineales",
                  "Con diodos o transistores las ecuaciones dejan de ser lineales (Shockley, Ebers-Moll, ley "
                  "cuadrática del MOS). Se resuelven por Newton-Raphson: se linealiza cada dispositivo alrededor de "
                  "una estimación y se itera hasta que KCL se cumple. Después se comprueba la región de cada "
                  "dispositivo (corte, activa/saturación, óhmica)."),
}


#: Temas de teoría conceptual (explicación de aula) que no son un método de resolución.
TEMAS = {
    "KIRCHHOFF": ("Leyes de Kirchhoff",
                  "KCL (corrientes): la suma de corrientes que entran en un nodo es cero, porque la carga no se "
                  "acumula en un nodo. KVL (tensiones): la suma de tensiones a lo largo de cualquier lazo cerrado es "
                  "cero, porque la tensión es una diferencia de potencial. Con la ley de cada elemento (Ohm, "
                  "i = C dv/dt, v = L di/dt) bastan para plantear cualquier circuito."),
    "DIVISORES": ("Divisores de tensión y de corriente",
                  "En serie la tensión se reparte en proporción a las resistencias: V_k = V·R_k/ΣR. En paralelo la "
                  "corriente se reparte en proporción a las conductancias: I_k = I·G_k/ΣG (con dos ramas, "
                  "I_1 = I·R_2/(R_1 + R_2)). Solo valen si no hay otra carga conectada en el punto intermedio."),
    "POTENCIA_AC": ("Potencia en alterna",
                    "Con fasores eficaces V e I: potencia compleja S = V·I* = P + jQ. P = V·I·cos φ (activa, W) es la "
                    "que se consume de verdad; Q = V·I·sen φ (reactiva, var) va y viene entre fuente y L/C; |S| = V·I "
                    "(aparente, VA). El factor de potencia es cos φ = P/|S|; se corrige añadiendo condensadores en "
                    "paralelo con una carga inductiva."),
    "TRIFASICA": ("Sistemas trifásicos",
                  "Tres tensiones iguales desfasadas 120°. En estrella, V_línea = √3·V_fase e I_línea = I_fase; en "
                  "triángulo, V_línea = V_fase e I_línea = √3·I_fase. La potencia de una carga equilibrada es "
                  "P = √3·V_L·I_L·cos φ, y la potencia instantánea total es constante."),
    "TRANSFORMADOR": ("Transformador ideal",
                      "Sin pérdidas ni dispersión: v_2/v_1 = N_2/N_1 e i_2/i_1 = −N_1/N_2 (potencia que entra = potencia "
                      "que sale). Una impedancia en el secundario se ve en el primario multiplicada por (N_1/N_2)². "
                      "El transformador real añade la inductancia magnetizante, la dispersión y las pérdidas."),
    "DIODO": ("Diodo y rectificadores",
              "El diodo conduce en directa (I = I_S·(e^{V/(nV_T)} − 1), unos 0,7 V en silicio) y bloquea en inversa. "
              "Modelos de examen: ideal (corto/abierto), con V_γ y con V_γ + R_s. Se resuelve suponiendo un estado, "
              "calculando y comprobando (I > 0 si conduce, V < V_γ si no). Un rectificador de media onda da V_dc = "
              "V_p/π; uno de onda completa, 2V_p/π; con un condensador de filtro, rizado ≈ I/(f·C)."),
    "BJT": ("Transistor bipolar (BJT): regiones",
            "Corte: las dos uniones en inversa, I_C ≈ 0. Activa directa: B-E en directa (V_BE ≈ 0,7 V) y B-C en "
            "inversa, I_C = β·I_B (amplifica). Saturación: las dos uniones en directa, V_CE ≈ 0,2 V (interruptor "
            "cerrado). Para polarizar se fija el punto Q en activa y se comprueba V_CE > V_CE,sat."),
    "MOSFET": ("Transistor MOS: regiones",
               "Corte: V_GS < V_T, I_D = 0. Óhmica (triodo): V_DS < V_GS − V_T, I_D = K[(V_GS − V_T)V_DS − V_DS²/2], "
               "se comporta como resistencia. Saturación: V_DS ≥ V_GS − V_T, I_D = (K/2)(V_GS − V_T)²(1 + λV_DS), es "
               "la región de amplificación. Se supone una región, se calcula y se comprueba la desigualdad."),
    "PEQUENA_SENAL": ("Modelo en pequeña señal",
                      "Alrededor del punto Q, cada dispositivo se sustituye por su modelo lineal: BJT con g_m = I_C/V_T, "
                      "r_π = β/g_m y r_o = V_A/I_C; MOS con g_m = √(2K·I_D) y r_o = 1/(λI_D). Las fuentes de continua se "
                      "anulan y los condensadores grandes son cortos; así se calculan ganancia, R_in y R_out."),
    "REALIMENTACION": ("Realimentación negativa",
                       "Con ganancia en lazo abierto A y factor de realimentación β, la ganancia en lazo cerrado es "
                       "A_f = A/(1 + Aβ) ≈ 1/β si Aβ ≫ 1: depende solo de la red de realimentación. A cambio de ganancia "
                       "se gana ancho de banda (×(1 + Aβ)), linealidad y estabilidad frente a A, y se modifican R_in y R_out."),
    "FILTROS": ("Filtros pasivos",
                "Un RC paso bajo tiene H = 1/(1 + jωRC) y corte f_c = 1/(2πRC): −3 dB y −20 dB/década por encima. "
                "El paso alto es el dual (H = jωRC/(1 + jωRC)). Con RLC salen filtros de segundo orden (−40 dB/década) "
                "con resonancia y factor de calidad; el paso banda tiene ancho de banda f_0/Q."),
    "OSCILADORES": ("Osciladores: criterio de Barkhausen",
                    "Un amplificador con realimentación positiva oscila a la frecuencia en que la ganancia de lazo vale "
                    "A·β = 1: módulo 1 y fase 0° (o 360°). Para que arranque se diseña |Aβ| algo mayor que 1, y una no "
                    "linealidad (saturación, limitador) fija la amplitud. Ejemplos: Wien (f = 1/(2πRC), A = 3), "
                    "desplazamiento de fase, Colpitts, Hartley, cristal."),
    "SEGUNDO_ORDEN": ("Respuesta de segundo orden",
                      "s² + 2ζω₀s + ω₀² = 0. Con ζ > 1 (sobreamortiguado) dos exponenciales; con ζ = 1 (crítico) la "
                      "más rápida sin sobreimpulso; con ζ < 1 (subamortiguado) oscila a ω_d = ω₀√(1 − ζ²) con "
                      "sobreimpulso e^(−πζ/√(1−ζ²)). En un RLC serie ζ = (R/2)√(C/L)."),
    "TELLEGEN": ("Teorema de Tellegen y conservación de la potencia",
                 "En cualquier circuito que cumpla KCL y KVL, Σ v_k·i_k = 0 sobre todas las ramas (con el mismo convenio "
                 "de signos): la potencia que entregan las fuentes es la que absorben los demás elementos. Es la "
                 "comprobación de balance que el motor hace en cada punto de trabajo."),
    "BUCK": ("Convertidor reductor (buck)",
             "El interruptor conecta la bobina a la entrada durante D·T y la deja en rueda libre por el diodo el resto "
             "del periodo. En régimen permanente la tensión media en la bobina es cero (balance de voltios-segundo): "
             "(V_in − V_o)·D·T = V_o·(1 − D)·T, así que V_o = D·V_in. Como 0 ≤ D ≤ 1, la salida es siempre menor que la "
             "entrada: el buck reduce la tensión y, sin pérdidas, multiplica la corriente por 1/D (P_in = P_out)."),
    "BOOST": ("Convertidor elevador (boost)",
              "Con el interruptor cerrado la bobina se carga desde la entrada; al abrirlo, su tensión se suma a la de "
              "entrada y descarga hacia la salida por el diodo. Voltios-segundo: V_in·D·T = (V_o − V_in)(1 − D)·T, de "
              "donde V_o = V_in/(1 − D) ≥ V_in."),
    "BUCK_BOOST": ("Convertidor reductor-elevador (buck-boost)",
                   "La bobina se carga desde la entrada (D·T) y se descarga sola en la salida ((1 − D)·T): "
                   "V_o = −V_in·D/(1 − D). Invierte la polaridad y puede subir o bajar la tensión según D > 0,5 o < 0,5."),
    "RESONANCIA": ("Resonancia y factor de calidad",
                   "Un RLC resuena a ω₀ = 1/√(LC), donde las reactancias de L y C se cancelan. El factor de calidad Q mide "
                   "lo selectivo que es: Q = ω₀/Δω (ancho de banda a −3 dB). En serie Q = (1/R)√(L/C); en paralelo "
                   "Q = R√(C/L). Con Q > 1/2 la respuesta libre oscila (subamortiguada); con Q < 1/2 no (sobreamortiguada)."),
    "SUPERPOSICION": ("Principio de superposición",
                      "En un circuito lineal, la respuesta a varias fuentes independientes es la suma de las respuestas "
                      "a cada una con las demás anuladas (fuentes de tensión en corto, de corriente abiertas). Las "
                      "fuentes dependientes no se anulan. No vale para potencias (no son lineales)."),
    "MAXIMA_POTENCIA": ("Máxima transferencia de potencia",
                        "Una carga R_L recibe la máxima potencia de un equivalente Thévenin (V_Th, R_Th) cuando "
                        "R_L = R_Th; esa potencia es V_Th²/(4R_Th) y el rendimiento es del 50 %. En alterna, la carga "
                        "óptima es la conjugada: Z_L = Z_Th*."),
    "TRANSITORIO_1": ("Transitorio de primer orden (RC, RL)",
                      "Con un solo almacenador, cualquier magnitud evoluciona como x(t) = x(∞) + [x(0⁺) − x(∞)]·e^(−t/τ), "
                      "con τ = R_Th·C o L/R_Th (R_Th vista desde el almacenador). La tensión de un C y la corriente de "
                      "una L son continuas: x(0⁺) = x(0⁻)."),
    "FASORES": ("Fasores e impedancia",
                "En régimen senoidal permanente cada magnitud se representa por un número complejo (amplitud y fase). "
                "Los elementos pasan a impedancias: Z_R = R, Z_L = jωL, Z_C = 1/(jωC), y se usan las mismas leyes "
                "(Kirchhoff, Thévenin, divisores) que en continua, con aritmética compleja."),
    "BODE": ("Diagrama de Bode",
             "Representa |H(jω)| en dB y la fase frente a log ω. Cada polo real resta 20 dB/década a partir de su "
             "frecuencia y −90° de fase; cada cero suma 20 dB/década y +90°. Las asíntotas permiten dibujarlo a mano."),
    "OPAMP_IDEAL": ("Amplificador operacional ideal",
                    "Con realimentación negativa, las entradas están a la misma tensión (cortocircuito virtual) y no "
                    "absorben corriente. Inversor: G = −R_f/R_1; no inversor: G = 1 + R_f/R_1. Fuera de la zona lineal "
                    "(saturación, slew rate) el modelo ideal deja de valer."),
    "ROUTH": ("Criterio de Routh-Hurwitz",
              "Un sistema continuo es estable si todas las raíces de su polinomio característico tienen parte real "
              "negativa. La tabla de Routh lo decide sin calcular raíces: el número de cambios de signo en la primera "
              "columna es el número de raíces en el semiplano derecho."),
    "MILLER": ("Efecto Miller",
               "Un condensador C entre la entrada y la salida de una etapa de ganancia −A se ve desde la entrada como "
               "C·(1 + A): la ganancia lo multiplica y baja la frecuencia de corte de la etapa. Es la razón de que el "
               "emisor común tenga poco ancho de banda y de que el cascodo lo mejore."),
}


def _norm(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(ch for ch in t if unicodedata.category(ch) != "Mn")


# --------------------------------------------------------------------------- resolver

@dataclass
class Resolucion:
    respuestas: dict = field(default_factory=dict)      # pedido -> texto con el valor y la unidad
    valores: dict = field(default_factory=dict)         # pedido -> valor (Fraction, Razon, dict…)
    pasos: list = field(default_factory=list)           # textos de los pasos del motor
    teoria: list = field(default_factory=list)          # (título, explicación) de los métodos usados
    avisos: list = field(default_factory=list)

    def texto(self) -> str:
        out = ["RESULTADOS"]
        out += [f"  {k} = {v}" for k, v in self.respuestas.items()]
        if self.pasos:
            out.append("\nPASOS")
            out += self.pasos
        if self.teoria:
            out.append("\nTEORÍA")
            for t, e in self.teoria:
                out.append(f"  {t}: {e}")
        if self.avisos:
            out.append("\nAVISOS")
            out += [f"  {a}" for a in self.avisos]
        return "\n".join(out)


def _circuito(c) -> tuple:
    if isinstance(c, Circuit):
        return c, []
    from academic_core.domain.circuits.circuits.spice import parse_spice
    texto = str(c)
    if not texto.lstrip().lower().startswith(("*", "title")) and "\n" in texto:
        primera = texto.lstrip().splitlines()[0]
        if re.match(r"^[A-Za-z]+\d*\s+\S+\s+\S+", primera):     # sin línea de título: se añade
            texto = "ejercicio\n" + texto
    circ, inf = parse_spice(texto)
    avisos = [f"línea ignorada: {l} ({m})" for l, m in inf.ignoradas] + list(inf.avisos)
    return circ, avisos


def _fmt(x, unidad: str = "") -> str:
    from fractions import Fraction
    if isinstance(x, Fraction):
        d = float(x)
        txt = f"{d:.6g}"
        if x.denominator != 1 and abs(x.denominator) < 1000:
            txt += f" (= {x})"
        return f"{txt} {unidad}".strip()
    return f"{x} {unidad}".strip()


def _no_lineal(c: Circuit) -> bool:
    return any(x.type.upper() in ("D", "Q", "M", "J") for x in c.components)


def _pedidos(pide) -> list:
    if isinstance(pide, str):
        partes, nivel, actual = [], 0, ""
        for ch in pide:                      # separa por comas/«;» fuera de paréntesis (admite anidados)
            if ch == "(":
                nivel += 1
            elif ch == ")":
                nivel -= 1
            if ch in ",;\n" and nivel == 0:
                partes.append(actual)
                actual = ""
            else:
                actual += ch
        partes.append(actual)
        pide = [p for p in partes if p.strip()]
    return [p.strip() for p in pide]


def resolver(circuito, pide, simbolos: dict | None = None, *, previo=None, iniciales: dict | None = None,
             frecuencia: str | None = None) -> Resolucion:
    """Resuelve lo que se pide del circuito (netlist SPICE o ``Circuit``); ver el docstring del módulo.

    ``simbolos`` (opcional) deja valores literales: ``{"R1": "R", "V1": "Vs"}`` da respuestas en función de
    R y Vs (por MNA simbólico).

    Transitorios: ``x(C1)`` (la tensión del C o la corriente de la L para t ≥ 0) o ``x(C1, 1m)`` (su valor en
    t = 1 ms). El circuito es el de después de la conmutación en t = 0; el estado inicial sale de ``previo``
    (circuito de antes: su régimen permanente), de ``iniciales`` ({"C1": 2, "L1": 0}) o de los ``IC=`` de la
    netlist.

    Alterna: ``V(b)@50Hz``, ``I(R1)@1kHz``, ``P(R1)@50Hz`` (o ``frecuencia="50 Hz"`` para todos los V, I, P):
    régimen senoidal permanente con las fuentes ``AC amplitud fase`` de la netlist; fasores en módulo∠fase y
    potencia media ½·Re(V·I*) (amplitudes de pico, el convenio de SPICE)."""
    c, avisos = _circuito(circuito)
    res = Resolucion(avisos=avisos)
    usados = []
    dc = None

    def dc_lineal():
        nonlocal dc
        if dc is None:
            from academic_core.domain.circuits.circuits.solver import resolver_dc
            dc = resolver_dc(c)
            res.pasos.append(dc.traza.texto())
            usados.append(dc.metodo)
        return dc

    for p in _pedidos(pide):
        fm = re.fullmatch(r"(?i)\s*(.+?)\s*@\s*([0-9.eE+-]+\s*[kKmMG]?Hz)\s*", p)
        f_ac = fm.group(2) if fm else frecuencia
        mt = re.fullmatch(r"(?i)\s*(Thevenin|Norton)\s*\(\s*([^)]*)\)\s*", fm.group(1)) if fm else None
        if mt:
            a_, b_ = [x.strip() for x in mt.group(2).split(",")]
            vth, _t = _alterna(c, f"V({a_},{b_})", f_ac, res, usados)
            zth, _t = _amplificador(c, "ZOUT", [a_, b_], f_ac, res, usados)
            vz = complex(float(vth.re), float(vth.im))
            if mt.group(1).lower() == "thevenin":
                res.valores[p] = {"Vth": vz, "Zth": zth}
                res.respuestas[p] = f"Vth = {_polar_c(vz)} V, Zth = {_polar_c(zth)} Ω a {f_ac}"
            else:
                if zth == 0:
                    raise EntradaInvalida("Zth = 0: no hay equivalente Norton")
                res.valores[p] = {"In": vz / zth, "Zn": zth}
                res.respuestas[p] = f"In = {_polar_c(vz / zth)} A, Zn = {_polar_c(zth)} Ω a {f_ac}"
            if "THEVENIN" not in usados:
                usados.append("THEVENIN")
            continue
        ma = re.fullmatch(r"(?i)\s*(Av|Zin|Zout)\s*\(\s*([^)]*)\)\s*", fm.group(1) if fm else p)
        if ma:
            if not f_ac:
                raise EntradaInvalida(f"{ma.group(1)} necesita la frecuencia: {ma.group(1)}(…)@1kHz")
            res.valores[p], res.respuestas[p] = _amplificador(c, ma.group(1).upper(),
                                                             [a.strip() for a in ma.group(2).split(",")], f_ac, res, usados)
            continue
        if f_ac and re.match(r"(?i)\s*[VIP]\s*\(", fm.group(1) if fm else p):
            res.valores[p], res.respuestas[p] = _alterna(c, fm.group(1) if fm else p, f_ac, res, usados)
            continue
        if re.match(r"(?i)\s*superposici[oó]n\s*\(", p):
            res.valores[p], res.respuestas[p] = _superposicion(c, p, res, usados)
            continue
        m = re.fullmatch(r"(?i)\s*(\w+)\s*(?:\(\s*([^)]*)\))?\s*", p)
        if not m:
            raise EntradaInvalida(f"no entiendo el pedido {p!r}")
        que, args = m.group(1).upper(), [a.strip() for a in (m.group(2) or "").split(",") if a.strip()]
        if que in ("V", "I", "P") and simbolos:
            from academic_core.domain.circuits.circuits import mna_simbolico as MS
            sol = MS.solucion_mna(c, simbolos)
            if sol is None or sol.estado != "SOLVED":
                raise EntradaInvalida("el MNA simbólico no resuelve este circuito")
            usados.append("MNA_SIMBOLICO")
            if que == "V":
                v = sol.tensiones[args[0]] if len(args) == 1 else None
                if v is None:
                    a, b = sol.tensiones[args[0]], sol.tensiones[args[1]]
                    v = MS.Razon(MS._suma(MS._prod(a.num, b.den), MS._neg(MS._prod(b.num, a.den))), MS._prod(a.den, b.den))
                res.valores[p], res.respuestas[p] = v, v.texto
            elif que == "I":
                v = sol.corrientes[args[0]]
                res.valores[p], res.respuestas[p] = v, v.texto + "  (del primer pin al segundo, por dentro)"
            else:
                raise EntradaInvalida("P con símbolos: pide V e I y multiplica (el MNA simbólico no da potencias)")
        elif que in ("V", "I", "P"):
            if _no_lineal(c):
                q = _punto_trabajo(c, res, usados)
                tens = q["tensiones"]
                if que == "V":
                    v = tens.get(args[0], 0) - (tens.get(args[1], 0) if len(args) > 1 else 0)
                    res.valores[p], res.respuestas[p] = v, f"{float(v):.6g} V"
                else:
                    corr = q["corrientes"]
                    if args[0] not in corr:
                        raise EntradaInvalida(f"el punto de trabajo no da la corriente de {args[0]}")
                    res.valores[p], res.respuestas[p] = corr[args[0]], f"{float(corr[args[0]]):.6g} A"
                continue
            d = dc_lineal()
            t, i = d.solucion.tensiones, d.solucion.corrientes
            if que == "V":
                v = t[args[0]] - (t[args[1]] if len(args) > 1 else 0)
                res.valores[p], res.respuestas[p] = v, _fmt(v, "V")
            elif que == "I":
                res.valores[p], res.respuestas[p] = i[args[0]], _fmt(i[args[0]], "A") + "  (del primer pin al segundo)"
            else:
                comp = next((x for x in c.components if x.ref == args[0]), None)
                if comp is None:
                    raise EntradaInvalida(f"no hay {args[0]}")
                pines = list(comp.pins.values())
                vab = t.get(pines[0], 0) - t.get(pines[1], 0)
                pot = vab * i[args[0]]
                res.valores[p] = pot
                res.respuestas[p] = _fmt(pot, "W") + ("  (absorbida)" if pot >= 0 else "  (entregada)")
        elif que in ("THEVENIN", "NORTON"):
            from academic_core.domain.circuits.circuits.solver import resolver_dc
            r = resolver_dc(c, que, (args[0], args[1]))
            res.pasos.append(r.traza.texto())
            usados += [r.metodo, que]
            res.valores[p] = r.equivalente
            res.respuestas[p] = ", ".join(f"{k} = {_fmt(v, 'V' if k.startswith('V') else 'A' if k.startswith('I') else 'Ω')}"
                                          for k, v in r.equivalente.items())
        elif que == "H":
            from academic_core.domain.circuits.circuits import mna_simbolico as MS
            h = MS.transferencia_mna(c, args[0], args[1], args[2] if len(args) > 2 else "0", simbolos)
            if h is None or h.estado != "SOLVED":
                raise EntradaInvalida("la función de transferencia queda fuera del MNA simbólico")
            usados.append("MNA_SIMBOLICO")
            res.valores[p], res.respuestas[p] = h, f"H(s) = {h.texto}"
            res.pasos.append(f"H(s): {h.comprobacion}")
        elif que == "Z":
            from academic_core.domain.circuits.circuits import mna_simbolico as MS
            z = MS.equivalente_mna(c, args[0], args[1], simbolos)
            if z is None or z.estado != "SOLVED":
                raise EntradaInvalida("la impedancia queda fuera del MNA simbólico")
            usados.append("MNA_SIMBOLICO")
            res.valores[p], res.respuestas[p] = z, f"Z(s) = {z.texto}"
        elif que == "EDO":
            from academic_core.domain.circuits.circuits import mna_simbolico as MS
            e = MS.ecuacion_diferencial_mna(c, args[0], args[1], args[2] if len(args) > 2 else "0", simbolos,
                                            nombres=(f"v_{args[0]}", f"v_{args[1]}"))
            if e is None or e.estado != "SOLVED":
                raise EntradaInvalida("la ecuación diferencial queda fuera del MNA simbólico")
            usados += ["MNA_SIMBOLICO", "EDO"]
            res.valores[p], res.respuestas[p] = e, e.texto
        elif que == "X":
            res.valores[p], res.respuestas[p] = _transitorio(c, args, previo, iniciales, res, usados)
        elif que == "SUPERPOSICION":
            res.valores[p], res.respuestas[p] = _superposicion(c, p, res, usados)
        elif que in ("FC", "BODE"):
            res.valores[p], res.respuestas[p] = _frecuencia(c, que, args, res, usados)
        elif que == "Q":
            q = _punto_trabajo(c, res, usados)
            res.valores[p] = q
            res.respuestas[p] = "; ".join(f"V({n}) = {float(v):.6g} V" for n, v in sorted(q["tensiones"].items()) if n != "0")
            if q["regiones"]:
                res.respuestas[p] += " | regiones: " + ", ".join(f"{r}: {g}" for r, g in q["regiones"])
        else:
            raise EntradaInvalida(f"pedido {que!r} desconocido: V, I, P, Thevenin, Norton, H, Z, EDO, Q, x, fc o Bode")
    vistos = []
    for u in usados:
        fuente = METODOS.get(u) or TEMAS.get(u)
        if fuente and u not in vistos:
            vistos.append(u)
            res.teoria.append(fuente)
    return res


def resolver_enunciado(texto: str, conexiones: str = "", **kw) -> Resolucion:
    """Resuelve un ejercicio a partir de su **enunciado en texto** y de las **conexiones** del esquema.

    ``conexiones``: una línea por elemento con sus nodos y, si el enunciado no lo da, su valor
    (``R1 a b``, ``R2 b 0``, ``V1 a 0``…). Del texto se leen los valores con nombre («R1 = 2 kΩ», «V1 vale
    12 V») y lo que se pide («la potencia en R3» → ``P(R3)``, «la corriente por R1» → ``I(R1)``, «la tensión en
    R2» → ``V`` entre sus nodos, «V_o» → ``V(o)``). La interpretación va al principio de ``pasos`` para que se
    revise; un valor que falta, un conflicto o una petición que no se sabe traducir se rehúsan diciendo cuál."""
    from academic_core.domain.circuits.exercises.enunciado import analiza
    from academic_core.domain.circuits.units import parse_quantity
    b = analiza(texto)
    if not conexiones.strip():
        fuentes = [d.nombre for d in b.datos if d.nombre[:1].upper() in "VI"]
        conexiones = conexiones_desde_texto(texto, fuentes[0] if fuentes else "V1")
    if b.conflictos:
        raise EntradaInvalida("el enunciado da dos valores para: " + ", ".join(n for n, _v in b.conflictos))
    valores = {}
    for d in b.datos:
        try:
            valores[d.nombre.upper()] = str(parse_quantity(d.texto).to_base())
        except Exception:   # noqa: BLE001
            pass
    lineas, nodos_de, interpretacion = [], {}, []
    for linea in conexiones.strip().splitlines():
        t = linea.split()
        if not t or t[0].startswith(("*", ".")):
            lineas.append(linea)
            continue
        ref = t[0].upper()
        n_pines = 4 if ref[0] in "EGM" else 3 if ref[0] in "Q" else 2
        pines = t[1:1 + n_pines]
        resto = t[1 + n_pines:]
        nodos_de[ref] = pines
        if not resto and ref[0] in "RCLVI":
            if ref not in valores:
                raise EntradaInvalida(f"el enunciado no da el valor de {t[0]} y las conexiones tampoco")
            resto = [valores[ref]]
            interpretacion.append(f"  {t[0]} = {valores[ref]} (del enunciado)")
        lineas.append(" ".join([t[0], *pines, *resto]))
    nodos = {n for ps in nodos_de.values() for n in ps}
    pedidos = []
    for pet in b.pide:
        m = re.fullmatch(r"([PIV])_(.+)", pet.magnitud)
        if m and m.group(2).upper() in nodos_de:
            ref = m.group(2).upper()
            q = m.group(1)
            ped = f"V({nodos_de[ref][0]},{nodos_de[ref][1]})" if q == "V" else f"{q}({ref})"
        elif m and m.group(1) == "V" and m.group(2).lower() in {n.lower() for n in nodos}:
            nodo = next(n for n in nodos if n.lower() == m.group(2).lower())
            ped = f"V({nodo})"
        else:
            raise EntradaInvalida(f"no sé traducir «{pet.fragmento}» a un pedido: escríbelo como V(n), I(R1)…")
        pedidos.append(ped)
        interpretacion.append(f"  se pide «{pet.fragmento}» → {ped}")
    if not pedidos:
        raise EntradaInvalida("el enunciado no dice qué se pide (usa «calcula…», «halla…», «determina…»)")
    res = resolver("\n".join(lineas), pedidos, **kw)
    res.pasos.insert(0, "INTERPRETACIÓN DEL ENUNCIADO (revísala)\n" + "\n".join(interpretacion)
                     + "\n  conexiones usadas:\n" + "\n".join("    " + l for l in lineas))
    res.avisos += list(b.avisos)
    return res


def _circuito_ac(c: Circuit, excita: str | None = None, valor: str = "1") -> Circuit:
    """Copia para el análisis en alterna: cada fuente vale su amplitud de alterna (``ac_mag``) o 0 si es solo de
    continua; con ``excita``, solo esa fuente vale ``valor`` y todas las demás se anulan (superposición)."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    nuevo = Circuit(c.name)
    for x in c.components:
        if x.type.upper() in ("V", "I"):
            unidad = "V" if x.type.upper() == "V" else "A"
            params = {k: v for k, v in (x.parameters or {}).items() if k not in ("ac_mag",)}
            if excita is not None:
                mag = Decimal(valor) if x.ref == excita else Decimal(0)
                params.pop("ac_phase", None)
                params.pop("phase", None)
            else:
                am = (x.parameters or {}).get("ac_mag")
                mag = Decimal(am.to_base()) if am is not None else Decimal(0)
            nuevo.add(Component(x.ref, x.type, Quantity(mag, parse_unit(unidad)), dict(x.pins), params))
        else:
            nuevo.add(x)
    nuevo.nets.update(c.nets)
    return nuevo


def _polar_c(w: complex) -> str:
    import cmath
    return f"{abs(w):.6g} ∠ {cmath.phase(w) * 180 / cmath.pi:.4g}°"


def _polar(z) -> str:
    import cmath
    w = complex(float(z.re), float(z.im))
    return f"{abs(w):.6g} ∠ {cmath.phase(w) * 180 / cmath.pi:.4g}°"


def _alterna(c: Circuit, pedido: str, f: str, res: Resolucion, usados: list):
    from academic_core.domain.circuits.ac import solve_ac
    m = re.fullmatch(r"(?i)\s*([VIP])\s*\(\s*([^)]*)\)\s*", pedido)
    if not m:
        raise EntradaInvalida(f"no entiendo el pedido en alterna {pedido!r}")
    que, args = m.group(1).upper(), [a.strip() for a in m.group(2).split(",") if a.strip()]
    if not any((x.parameters or {}).get("ac_mag") is not None for x in c.components):
        raise EntradaInvalida("ninguna fuente tiene amplitud de alterna: escribe V1 a 0 AC 10 0 (amplitud, fase)")
    r = solve_ac(_circuito_ac(c), f.replace("hz", "Hz").replace("HZ", "Hz"))
    if r.status.name != "SOLVED":
        raise EntradaInvalida(f"el análisis en alterna no se resolvió: {r.status.name}")
    if "FASORES" not in usados:
        usados.append("FASORES")
        res.pasos.append(f"Régimen senoidal a {f}: cada elemento a su impedancia (R, jωL, 1/(jωC)) y MNA complejo.")

    def v(n):
        x = r.voltage_of(n) if n != "0" else None
        from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
        return x if x is not None else DecimalComplex(0, 0)
    if que == "V":
        z = v(args[0]) if len(args) == 1 else v(args[0]) - v(args[1])
        return z, f"{_polar(z)} V (fasor, a {f})"
    i = next((b.current for b in r.branch_currents if b.ref == args[0]), None)
    if i is None:
        raise EntradaInvalida(f"el análisis no da la corriente de {args[0]}")
    if que == "I":
        return i, f"{_polar(i)} A (fasor, a {f})"
    comp = next(x for x in c.components if x.ref == args[0])
    pines = list(comp.pins.values())
    vab = v(pines[0]) - v(pines[1])
    pmed = (vab.re * i.re + vab.im * i.im) / 2
    return pmed, f"{float(pmed):.6g} W (media; {'absorbida' if pmed >= 0 else 'entregada'})"


# --------------------------------------------------------------------------- conexiones desde el texto

def _arbol_serie_paralelo(texto: str):
    """Lee una red serie-paralelo escrita en el enunciado y devuelve un árbol ("S"|"P", [hijos]) o un nombre.

    Admite: «R1 en serie con R2», «R2 en paralelo con R3», «el paralelo de R2 y R3», «la serie de R1 y R2»,
    paréntesis, y la notación compacta «R1 + (R2 // R3)» o «R1 + R2 || R3» (// y || ligan más que +)."""
    t = _norm(texto)
    t = re.sub(r"\bel paralelo de\b", " PAR( ", t)
    t = re.sub(r"\bla serie de\b", " SER( ", t)
    t = re.sub(r"\ben paralelo con\b|\|\||//", " | ", t)
    t = re.sub(r"\ben serie con\b|\+", " + ", t)
    t = re.sub(r"\b(?:y ambas|y ambos|y todo ello|y el conjunto|y esto|ambas|ambos)\b", " ", t)
    tokens = re.findall(r"PAR\(|SER\(|[()+|,]|\by\b|[a-z][a-z0-9_]*\d+[a-z0-9_]*|[rclRCL]\w*", t)
    pos = 0

    def ver():
        return tokens[pos] if pos < len(tokens) else None

    def toma():
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def atomo():
        tok = ver()
        if tok in ("PAR(", "SER("):
            toma()
            hijos = [expr()]
            while ver() in (",", "y"):
                toma()
                hijos.append(expr())
            if ver() == ")":
                toma()
            return ("P" if tok == "PAR(" else "S", hijos)
        if tok == "(":
            toma()
            e = expr()
            if ver() == ")":
                toma()
            return e
        if tok and re.fullmatch(r"[rcl]\w*\d\w*", tok):
            return toma().upper()
        raise EntradaInvalida(f"no entiendo la red descrita cerca de «{tok}»")

    def paralelo():
        hijos = [atomo()]
        while ver() == "|":
            toma()
            hijos.append(atomo())
        return hijos[0] if len(hijos) == 1 else ("P", hijos)

    def expr():
        hijos = [paralelo()]
        while ver() == "+":
            toma()
            hijos.append(paralelo())
        return hijos[0] if len(hijos) == 1 else ("S", hijos)

    e = expr()
    # «…, y ambas en serie con R1»: tras una coma, el operador se aplica a todo lo anterior
    while ver() == "," and pos + 1 < len(tokens) and tokens[pos + 1] in ("+", "|"):
        toma()
        op = toma()
        derecha = paralelo() if op == "+" else atomo()
        e = ("S" if op == "+" else "P", [e, derecha])
    if pos != len(tokens):
        raise EntradaInvalida("la descripción de la red tiene partes que no sé leer: " + " ".join(tokens[pos:]))
    return e


_NODO = r"(masa|tierra|gnd|el nodo [A-Za-z0-9_]+|el nudo [A-Za-z0-9_]+|el punto [A-Za-z0-9_]+|[A-Za-z][A-Za-z0-9_]*|\d+)"


def _nodo(txt: str) -> str:
    t = re.sub(r"(?i)^(el nodo|el nudo|el punto)\s+", "", txt.strip())
    return "0" if t.lower() in ("masa", "tierra", "gnd", "0") else t


def conexiones_por_nodos(texto: str) -> str:
    """Conexiones de un enunciado que describe cada elemento por sus nodos: «R1 entre A y B», «R2 conectada de B a
    masa», «V1 (+ en A) entre A y tierra», «M1 con drenador en D, puerta en G y fuente en masa». Devuelve la netlist
    sin valores, o "" si el texto no describe así al menos dos elementos. Una fuente se orienta con el primer nodo
    como borne +."""
    pat = re.compile(r"(?<![A-Za-z0-9_])([RCLVIDE]\d+\w*)\b[^.;\n]{0,40}?\b(?:entre|de)\s+" + _NODO
                     + r"\s+(?:y|a)\s+" + _NODO, re.I)
    lineas, vistos = [], set()
    for m in pat.finditer(texto):
        ref = m.group(1).upper()
        if ref in vistos:
            continue
        a, b = _nodo(m.group(2)), _nodo(m.group(3))
        if a == b:
            continue
        vistos.add(ref)
        lineas.append(f"{ref} {a} {b}")
    for m in re.finditer(r"(?<![A-Za-z0-9_])([MQ]\d+\w*)\b[^.;\n]{0,80}", texto, re.I):
        trozo = m.group(0)
        def borne(nombres):
            mm = re.search(r"(?i)(?:" + nombres + r")\s+(?:en|a)\s+" + _NODO, trozo)
            return _nodo(mm.group(1)) if mm else None
        ref = m.group(1).upper()
        if ref[0] == "M":
            d, g, s_ = borne("drenador|drain"), borne("puerta|gate"), borne("fuente|surtidor|source")
            if d and g and s_:
                lineas.append(f"{ref} {d} {g} {s_} {s_}")
        else:
            c_, b_, e_ = borne("colector"), borne("base"), borne("emisor")
            if c_ and b_ and e_:
                lineas.append(f"{ref} {c_} {b_} {e_}")
    return "\n".join(lineas) if len(lineas) >= 2 else ""


def conexiones_desde_texto(texto: str, fuente: str = "V1") -> str:
    """Conexiones (``R1 a b``…) de una fuente que alimenta una red serie-paralelo descrita en ``texto``.

    Busca en el enunciado la frase con «en serie», «en paralelo», «//», «||» o «+» entre componentes y monta la
    red entre el nodo ``n1`` (borne + de la fuente) y masa ``0``."""
    nodal = conexiones_por_nodos(texto)
    if nodal:
        return nodal
    frases = [f for f in re.split(r"(?<=[.;:])\s+|\n", texto)
              if re.search(r"(?i)en serie|en paralelo|//|\|\||[RCL]\d+\s*\+\s*[RCL(]", f)]
    if not frases:
        raise EntradaInvalida("el enunciado no describe la red (en serie / en paralelo); escribe las conexiones")
    frase = max(frases, key=len)
    m = re.search(r"(?i)((?:el paralelo de|la serie de|\(|[RCL]\d+).*)", frase)
    arbol = _arbol_serie_paralelo(m.group(1).rstrip(". ") if m else frase)
    lineas, contador = [], [1]

    def nuevo():
        contador[0] += 1
        return f"n{contador[0]}"

    def coloca(nodo, a, b):
        if isinstance(nodo, str):
            lineas.append(f"{nodo} {a} {b}")
            return
        tipo, hijos = nodo
        if tipo == "P":
            for h in hijos:
                coloca(h, a, b)
        else:
            nodos = [a] + [nuevo() for _ in hijos[:-1]] + [b]
            for h, x, y in zip(hijos, nodos, nodos[1:]):
                coloca(h, x, y)
    coloca(arbol, "n1", "0")
    return "\n".join([f"{fuente} n1 0"] + lineas)


_PREFIJOS = {"": 1, "p": "1e-12", "n": "1e-9", "u": "1e-6", "µ": "1e-6", "m": "1e-3", "k": "1e3"}


def _tiempo(txt: str):
    """«1m», «1 ms», «2.5u», «0.001» → segundos (Fraction)."""
    from fractions import Fraction
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+(?:[eE][+-]?\d+)?)\s*([pnuµmk]?)\s*s?\s*", str(txt))
    if not m:
        raise EntradaInvalida(f"instante {txt!r}: escribe por ejemplo 1m, 1 ms o 0.001")
    return Fraction(m.group(1)) * Fraction(str(_PREFIJOS[m.group(2)]))


def _transitorio(c: Circuit, args: list, previo, iniciales, res: Resolucion, usados: list):
    from fractions import Fraction

    from academic_core.domain.circuits.circuits.transitorio import (
        EstadoInicial, Tramo, solve_con_diodos, solve_transitorio,
    )
    from academic_core.domain.circuits.units import parse_quantity
    if not args:
        raise EntradaInvalida("x(C1) o x(L1): di de qué condensador o bobina")
    ref = args[0]
    alm = [x for x in c.components if x.type.upper() in ("C", "L")]
    if not any(x.ref == ref for x in alm):
        raise EntradaInvalida(f"{ref} no es un condensador ni una bobina del circuito")
    if previo is not None:
        prev, avisos = _circuito(previo)
        res.avisos += avisos
        estado = EstadoInicial("permanente", circuito_previo=prev)
        origen = "régimen permanente del circuito de antes de la conmutación"
    else:
        vals = {}
        for x in alm:
            if iniciales and x.ref in iniciales:
                vals[x.ref] = Fraction(str(iniciales[x.ref]))
                continue
            m = re.search(r"(?i)\bIC\s*=\s*([^\s]+)", str((x.parameters or {}).get("spice_extra", "")))
            if m:
                vals[x.ref] = Fraction(str(parse_quantity(m.group(1)).to_base())) if any(
                    ch.isalpha() for ch in m.group(1)) else Fraction(m.group(1))
        faltan = [x.ref for x in alm if x.ref not in vals]
        if faltan:
            raise EntradaInvalida(f"faltan las condiciones iniciales de {', '.join(faltan)}: da previo, iniciales o IC=")
        estado = EstadoInicial("valores", valores=vals)
        origen = "condiciones iniciales dadas"
    tramos = [Tramo(c, Fraction(0), None)]
    if any(x.type.upper() in ("Q", "M", "J") for x in c.components):
        return _transitorio_numerico(c, ref, args, estado, res, usados)
    if _no_lineal(c):
        from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
        modelos = {x.ref: ModeloDiodo(x.ref, "IDEAL", Fraction(0), Fraction(0)) for x in c.components
                   if x.type.upper() == "D"}
        sol = solve_con_diodos(tramos, ref, modelos, estado)
        res.avisos.append("diodos tratados como ideales en el transitorio")
    else:
        sol = solve_transitorio(tramos, ref, estado)
    usados.append("TRANSITORIO")
    unidad = "V" if sol.tipo == "C" else "A"
    res.pasos.append(f"Transitorio de {ref} ({origen}); {len(sol.tramos)} tramo(s):")
    for i, tr in enumerate(sol.tramos):
        linea = f"  tramo {i + 1} desde t = {float(tr.t_ini):.6g} s: {tr.formula}"
        if tr.tau is not None:
            linea += f"   [x(0⁺) = {float(tr.x0):.6g} {unidad}, x(∞) = {float(tr.xinf):.6g} {unidad}, τ = {float(tr.tau):.6g} s]"
        res.pasos.append(linea)
    if len(args) > 1:
        t = _tiempo(args[1])
        v = sol.evalua(t)
        return v, f"{float(v):.6g} {unidad} en t = {float(t):.6g} s"
    primero = sol.tramos[0]
    return sol, primero.formula if len(sol.tramos) == 1 else " | ".join(tr.formula for tr in sol.tramos)


def _transitorio_numerico(c: Circuit, ref: str, args: list, estado, res: Resolucion, usados: list):
    """Transitorio con transistores: integración numérica (trapecio, paso fijo) del simulador del motor."""
    from decimal import Decimal

    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.mna.transient import TransientConfig, solve_transient
    from academic_core.domain.circuits.units import Quantity, parse_unit
    if estado.kind != "valores":
        raise EntradaInvalida("con transistores da las condiciones iniciales (iniciales={…} o IC=), no el circuito previo")
    t_pedido = _tiempo(args[1]) if len(args) > 1 else None
    t_fin = t_pedido if t_pedido is not None else None
    if t_fin is None:
        raise EntradaInvalida("con transistores el transitorio es numérico: pide x(C1, t) con el instante")
    nuevo = Circuit(c.name)
    for x in c.components:
        if x.type.upper() in ("C", "L") and x.ref in estado.valores:
            v = estado.valores[x.ref]
            params = dict(x.parameters or {})
            params["ic"] = Quantity(Decimal(v.numerator) / Decimal(v.denominator),
                                    parse_unit("V" if x.type.upper() == "C" else "A"))
            nuevo.add(Component(x.ref, x.type, x.value, dict(x.pins), params))
        else:
            nuevo.add(x)
    nuevo.nets.update(c.nets)
    pasos = 4000
    h = Decimal(t_fin.numerator) / Decimal(t_fin.denominator) / pasos
    r = solve_transient(nuevo, TransientConfig(method="TR", tstop=h * pasos, h_init=h, h_min=h, h_max=h,
                                               reltol=Decimal("1e-6"), abstol=Decimal("1e-12"), adaptive=False))
    if r.status.name != "COMPLETED":
        raise EntradaInvalida(f"la simulación transitoria no terminó: {r.status.name}")
    comp = next(x for x in c.components if x.ref == ref)
    if comp.type.upper() == "C":
        a, b = comp.pins["1"], comp.pins["2"]
        va = r.node_trajectory(a) if a != "0" else None
        vb = r.node_trajectory(b) if b != "0" else None
        serie = [(Decimal(va[i]) if va else Decimal(0)) - (Decimal(vb[i]) if vb else Decimal(0)) for i in range(len(r.times))]
        unidad = "V"
    else:
        serie = [Decimal(x) for x in r.inductor_current(ref)]
        unidad = "A"
    usados += ["TRANSITORIO", "NO_LINEAL"]
    res.pasos.append(f"Transitorio de {ref} con transistores: integración numérica (trapecio, {pasos} pasos de "
                     f"{float(h):.3g} s); sin forma cerrada.")
    muestras = [serie[int(pasos * k / 5)] for k in range(6)]
    res.pasos.append("  " + ", ".join(f"t = {float(h * int(pasos * k / 5)):.3g} s: {float(v):.5g} {unidad}"
                                       for k, v in enumerate(muestras)))
    res.avisos.append("transitorio numérico: el error depende del paso (se usan 4000 pasos hasta el instante pedido)")
    return serie[-1], f"{float(serie[-1]):.6g} {unidad} en t = {float(t_fin):.6g} s (numérico)"


def _respuesta(c: Circuit, entrada: str, salida: str):
    """f → H(j2πf) = V(salida)/V(entrada) con la fuente que impone ``entrada`` excitada con AC 1."""
    from academic_core.domain.circuits.ac import solve_ac
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    fuente = next((x for x in c.components if x.type.upper() == "V" and entrada in x.pins.values()), None)
    if fuente is None:
        raise EntradaInvalida(f"no hay una fuente de tensión en el nodo {entrada}")
    nuevo = _circuito_ac(c, excita=fuente.ref)

    def h(f: float) -> complex:
        r = solve_ac(nuevo, f"{f:.12e} Hz")
        if r.status.name != "SOLVED":
            raise EntradaInvalida(f"el análisis en alterna no se resolvió a {f} Hz")
        vo = r.voltage_of(salida)
        vi = r.voltage_of(entrada)
        zo = complex(float(vo.re), float(vo.im)) if vo is not None else 0j
        zi = complex(float(vi.re), float(vi.im)) if vi is not None else 1 + 0j
        return zo / zi
    return h


def _hz(f: str) -> float:
    m = re.fullmatch(r"\s*([0-9.eE+-]+)\s*([kKmMG]?)Hz\s*", f)
    return float(m.group(1)) * {"": 1, "k": 1e3, "K": 1e3, "m": 1e-3, "M": 1e6, "G": 1e9}[m.group(2)]


def _amplificador(c: Circuit, que: str, args: list, f: str, res: Resolucion, usados: list):
    import cmath
    import math
    usados.append("FASORES")
    if que == "AV":
        z = _respuesta(c, args[0], args[1])(_hz(f))
        return z, (f"{abs(z):.6g} ∠ {cmath.phase(z) * 180 / math.pi:.4g}° "
                   f"({20 * math.log10(abs(z)) if abs(z) else float('-inf'):.4g} dB) a {f}")
    from academic_core.domain.circuits.ac import solve_ac
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    a, b = args[0], (args[1] if len(args) > 1 else "0")
    base = Circuit(c.name)
    k = 9800
    while any(x.ref == f"I{k}" for x in c.components):
        k += 1
    for x in c.components:
        base.add(x)
    base.add(Component(f"I{k}", "I", Quantity(Decimal(0), parse_unit("A")), {"+": a, "-": b}))
    base.nets.update(c.nets)
    nuevo = _circuito_ac(base, excita=f"I{k}")
    r = solve_ac(nuevo, f.replace("hz", "Hz"))
    if r.status.name != "SOLVED":
        raise EntradaInvalida(f"el análisis en alterna no se resolvió: {r.status.name}")
    va, vb = r.voltage_of(a), (r.voltage_of(b) if b != "0" else None)
    z = complex(float(va.re), float(va.im)) - (complex(float(vb.re), float(vb.im)) if vb is not None else 0)
    res.pasos.append(f"{que}({a},{b}) a {f}: 1 A de alterna inyectado entre {a} y {b}, demás fuentes de alterna anuladas; "
                     f"Z = V/I.")
    return z, f"{abs(z):.6g} ∠ {cmath.phase(z) * 180 / math.pi:.4g}° Ω  (= {z.real:.6g} {'+' if z.imag >= 0 else '−'} j{abs(z.imag):.6g} Ω) a {f}"


def _superposicion(c: Circuit, pedido: str, res: Resolucion, usados: list):
    """``Superposicion(V(b))`` / ``Superposicion(I(R1))``: la aportación de cada fuente independiente con las demás
    anuladas (V en corto, I abiertas) y la suma, que se compara con la solución completa."""
    from fractions import Fraction

    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.units import Quantity, parse_unit
    m = re.fullmatch(r"(?i)\s*superposici[oó]n\s*\(\s*([VI])\s*\(\s*([^)]*)\)\s*\)\s*", pedido)
    if not m:
        raise EntradaInvalida("escribe Superposicion(V(b)), Superposicion(V(a,b)) o Superposicion(I(R1))")
    if _no_lineal(c):
        raise EntradaInvalida("la superposición solo vale en circuitos lineales")
    que, args = m.group(1).upper(), [a.strip() for a in m.group(2).split(",")]
    fuentes = [x for x in c.components if x.type.upper() in ("V", "I")]

    def lee(sol):
        if que == "V":
            t = sol.tensiones
            return t.get(args[0], Fraction(0)) - (t.get(args[1], Fraction(0)) if len(args) > 1 else 0)
        return sol.corrientes[args[0]]
    aportes = []
    for f in fuentes:
        sub = Circuit(f"{c.name}·{f.ref}")
        for x in c.components:
            if x.type.upper() in ("V", "I") and x.ref != f.ref:
                if x.type.upper() == "V":     # fuente de tensión anulada: cortocircuito
                    sub.add(Component(x.ref, "V", Quantity(Decimal(0), parse_unit("V")), dict(x.pins)))
                continue                      # fuente de corriente anulada: abierta
            sub.add(x)
        sub.nets.update(c.nets)
        aportes.append((f.ref, lee(resolver_dc(sub).solucion)))
    total = lee(resolver_dc(c).solucion)
    suma = sum((a for _r, a in aportes), Fraction(0))
    unidad = "V" if que == "V" else "A"
    usados.append("SUPERPOSICION")
    res.pasos.append("Superposición: " + "; ".join(f"solo {r}: {_fmt(a, unidad)}" for r, a in aportes)
                     + f"; suma = {_fmt(suma, unidad)}"
                     + (" (= solución completa)" if suma == total else f" ≠ solución completa {_fmt(total, unidad)}"))
    return dict(aportes), " + ".join(f"{_fmt(a, unidad)} ({r})" for r, a in aportes) + f" = {_fmt(suma, unidad)}"


def _frecuencia(c: Circuit, que: str, args: list, res: Resolucion, usados: list):
    import cmath
    import math
    if len(args) < 2:
        raise EntradaInvalida(f"{que.lower()}(entrada,salida)")
    h = _respuesta(c, args[0], args[1])
    usados.append("BODE")
    rejilla = [10 ** (k / 4) for k in range(-4, 41)]            # 0,1 Hz … 10 GHz, 4 puntos por década
    mods = [abs(h(f)) for f in rejilla]
    if que == "BODE":
        filas = []
        for f in rejilla[::4]:
            z = h(f)
            db = 20 * math.log10(abs(z)) if abs(z) > 0 else float("-inf")
            filas.append(f"  f = {f:.3g} Hz: {db:.2f} dB, {cmath.phase(z) * 180 / math.pi:.1f}°")
        res.pasos.append(f"Bode de V({args[1]})/V({args[0]}):\n" + "\n".join(filas))
        return filas, "tabla en los pasos (una fila por década)"
    ref = max(mods)
    if ref == 0:
        raise EntradaInvalida("la salida es nula a todas las frecuencias")
    objetivo = ref / math.sqrt(2)
    k_ref = mods.index(ref)
    cortes = []
    for lado, rango in (("superior", range(k_ref, len(rejilla) - 1)), ("inferior", range(k_ref, 0, -1))):
        for k in rango:
            j = k + 1 if lado == "superior" else k - 1
            if (mods[k] - objetivo) * (mods[j] - objetivo) <= 0 and mods[k] != mods[j]:
                a, b = (rejilla[k], rejilla[j]) if rejilla[k] < rejilla[j] else (rejilla[j], rejilla[k])
                for _ in range(60):
                    m = math.sqrt(a * b)
                    if (abs(h(m)) - objetivo) * (abs(h(a)) - objetivo) > 0:
                        a = m
                    else:
                        b = m
                cortes.append((lado, math.sqrt(a * b)))
                break
    if not cortes:
        raise EntradaInvalida("no hay caída de −3 dB entre 0,1 Hz y 10 GHz")
    res.pasos.append(f"Corte a −3 dB: |H| = |H|máx/√2 = {objetivo:.6g} (|H|máx = {ref:.6g} a {rejilla[k_ref]:.3g} Hz)")
    texto = "; ".join(f"f_c {lado} = {f:.6g} Hz" for lado, f in cortes)
    return cortes, texto


def _punto_trabajo(c: Circuit, res: Resolucion, usados: list) -> dict:
    from decimal import Decimal

    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    from academic_core.domain.circuits.units import Quantity, parse_unit
    if any(x.type.upper() in ("C", "L") for x in c.components):    # en continua: C abierto, L en corto
        dc = Circuit(c.name)
        k = 9700
        for x in c.components:
            if x.type.upper() == "C":
                continue
            if x.type.upper() == "L":
                while any(y.ref == f"V{k}" for y in c.components):
                    k += 1
                dc.add(Component(f"V{k}", "V", Quantity(Decimal(0), parse_unit("V")), {"+": x.pins["1"], "-": x.pins["2"]}))
                k += 1
                continue
            dc.add(x)
        dc.nets.update(c.nets)
        res.pasos.append("Punto de trabajo en continua: condensadores abiertos y bobinas en cortocircuito.")
        c = dc
    r = solve_nonlinear_dc(c, limit_junctions=True)
    if r.status.name != "CONVERGED":
        raise EntradaInvalida(f"el punto de trabajo no converge ({r.status.name}): {'; '.join(r.diagnostics)}")
    tens = {nv.node: Decimal(nv.voltage.value) for nv in r.node_voltages}
    tens.setdefault("0", Decimal(0))
    corr = {bc.ref: Decimal(bc.current.value) for bc in r.branch_currents}
    regiones = []
    try:
        from academic_core.domain.circuits.circuits.sim_op import hipotesis_region, dispositivos
        disp = dispositivos(c, tens) if callable(dispositivos) else {}
        regiones = [(ref, reg) for ref, reg, _d in hipotesis_region(c, tens, disp)]
    except Exception:   # noqa: BLE001 — la región es informativa; si no se puede, se dice
        res.avisos.append("no se pudo clasificar la región de cada dispositivo")
    usados.append("NO_LINEAL")
    res.pasos.append(f"Newton-Raphson: {r.status.name}; comprobaciones de conservación: "
                     f"{'superadas' if r.conservation_checks and r.conservation_checks.passed else 'no superadas'}")
    return {"tensiones": tens, "corrientes": corr, "regiones": regiones}


# --------------------------------------------------------------------------- calculadoras y teoría

_FUNCIONES: dict | None = None


def _carga() -> dict:
    """{id de calculadora: función}; importa todos los módulos del laboratorio la primera vez."""
    global _FUNCIONES
    if _FUNCIONES is not None:
        return _FUNCIONES
    import academic_core.domain.circuits.circuits as paquete
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    funcs = {}
    for m in pkgutil.iter_modules(paquete.__path__):
        mod = importlib.import_module(f"{paquete.__name__}.{m.name}")
        for n, f in inspect.getmembers(mod, inspect.isfunction):
            if n.startswith("calc_") and f.__module__ == mod.__name__:
                funcs[n] = f
    out = {}
    for cid in CALC:
        nombre = "calc_" + cid.replace("CI-CALC-", "").replace("-", "_")
        if nombre in funcs:
            out[cid] = funcs[nombre]
            continue
        for f in funcs.values():                      # la que lee CALC["<id>"] en su código
            try:
                if f'CALC["{cid}"]' in inspect.getsource(f):
                    out[cid] = f
                    break
            except OSError:
                pass
    _FUNCIONES = out
    return out


def calculadoras(consulta: str = "") -> list:
    """Las calculadoras cuyo id, título o área contienen la consulta: [(id, título, entradas)]."""
    from academic_core.domain.circuits.circuits.calculadoras import CALC, busca
    _carga()
    lista = busca(consulta) if consulta else list(CALC.values())
    return [(c.id, c.titulo, ", ".join(n for n, _u in c.entradas)) for c in lista]


def calcular(consulta: str, **datos):
    """Ejecuta la calculadora ``consulta`` (id completo, id corto o tema con una sola coincidencia)."""
    from academic_core.domain.circuits.circuits.calculadoras import CALC, busca
    funcs = _carga()
    cid = consulta if consulta in CALC else f"CI-CALC-{consulta}" if f"CI-CALC-{consulta}" in CALC else None
    if cid is None:
        opciones = busca(consulta)
        if len(opciones) != 1:
            raise EntradaInvalida(f"«{consulta}» encaja con {len(opciones)} calculadoras: "
                                  + "; ".join(f"{c.id} ({c.titulo})" for c in opciones[:12]))
        cid = opciones[0].id
    f = funcs.get(cid)
    if f is None:
        raise EntradaInvalida(f"{cid} no tiene función ejecutable localizada")
    return f(**datos)


@dataclass(frozen=True)
class EntradaTeoria:
    titulo: str
    explicacion: str
    formula: str = ""
    validez: str = ""
    comprobacion: str = ""
    origen: str = ""          # "método", "ecuación ec:…", "calculadora CI-CALC-…"


def teoria(tema: str, maximo: int = 8) -> list:
    """Teoría del tema: métodos, leyes del catálogo de ecuaciones y fichas de calculadoras que encajan."""
    from academic_core.domain.circuits.circuits import ecuaciones as EC
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    from academic_core.domain.circuits.circuits.glosario import variantes
    _carga()
    vacias = {"que", "es", "el", "la", "los", "las", "de", "del", "un", "una", "por", "como", "cual", "para", "en",
              "y", "o", "se", "a", "al", "lo", "su", "sus", "con", "qué", "cómo"}
    palabras = [w for w in re.findall(r"\w+", _norm(tema)) if w not in vacias and len(w) > 1]
    if not palabras:
        raise EntradaInvalida("di un tema o una pregunta con alguna palabra clave")
    claves = set()
    for w in palabras:
        claves |= {_norm(v) for v in variantes(w)} | {w}

    import math
    docs = []
    for cod, (tit, exp) in METODOS.items():
        docs.append((_norm(tit + " " + exp), 1.0, EntradaTeoria(tit, exp, origen=f"método {cod}")))
    for cod, (tit, exp) in TEMAS.items():
        docs.append((_norm(tit + " " + cod.replace("_", " ") + " " + exp), 1.3, EntradaTeoria(tit, exp, origen=f"tema {cod}")))
    for e in EC.todas().values():
        docs.append((_norm(" ".join((e.nombre, e.id, e.validez, e.expresion))), 1.0,
                     EntradaTeoria(e.nombre, f"{e.nombre}: {e.expresion}", e.expresion, e.validez, e.metodo_alt,
                                   f"ecuación {e.id}")))
    for c in CALC.values():
        docs.append((_norm(" ".join((c.titulo, c.id, c.area, " ".join(str(x) for x in c.salidas),
                                     " ".join(str(u) for _n, u in c.entradas), c.convencion))), 1.0,
                     EntradaTeoria(c.titulo, c.convencion, c.convencion, c.validez, c.metodo_alt, f"calculadora {c.id}")))
    formas = {w: {w} | {_norm(v) for v in variantes(w)} for w in palabras}

    def esta(w, t):
        # palabra entera; con 5 letras o más también como prefijo (plurales y derivadas: fasor → fasores)
        return any(re.search(r"(?<!\w)" + re.escape(k) + (r"" if len(k) >= 5 else r"(?!\w)"), t) for k in formas[w])
    idf = {w: math.log((len(docs) + 1) / (1 + sum(1 for t, _p, _e in docs if esta(w, t)))) for w in palabras}
    cand = []
    for t, peso, e in docs:
        hits = [w for w in palabras if esta(w, t)]
        if hits and len(hits) * 2 >= len(palabras):        # al menos la mitad de las palabras clave
            en_titulo = sum(1 for w in hits if esta(w, _norm(e.titulo)))
            s_ = sum(idf[w] for w in hits) * peso * (1.5 if len(hits) == len(palabras) else 1) * (1 + en_titulo)
            cand.append((s_, e))
    cand.sort(key=lambda t: -t[0])
    return [e for _s, e in cand[:maximo]]


def teoria_texto(tema: str, maximo: int = 6) -> str:
    """:func:`teoria` en texto legible."""
    out = []
    for e in teoria(tema, maximo):
        out.append(f"■ {e.titulo}  [{e.origen}]")
        out.append(f"  {e.explicacion}")
        if e.validez:
            out.append(f"  Vale si: {e.validez}")
        if e.comprobacion:
            out.append(f"  Cómo se comprueba: {e.comprobacion}")
    return "\n".join(out) if out else f"No encuentro teoría sobre «{tema}» en el laboratorio."


__all__ = ["Resolucion", "resolver", "resolver_enunciado", "conexiones_desde_texto", "calcular", "calculadoras", "teoria", "teoria_texto", "EntradaTeoria", "METODOS", "TEMAS"]
