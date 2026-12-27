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

from decimal import Decimal
import inspect
import re
from dataclasses import dataclass, field

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.bobinas_en_continua import (
    camino, corrientes_de_bobinas, corto_en_continua, reparte,
)
from academic_core.domain.circuits.circuits.condicion_inicial import condicion_inicial
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.revision_pedido import revisa_pedido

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
    detalle: list = field(default_factory=list)         # los mismos pasos, cada uno un ``pasos.Paso``
    interpretacion: tuple = ()                          # resolver_enunciado: (lecturas, netlist, pedidos)

    def anota(self, paso) -> None:
        """Añade una traza del motor o un paso en texto (la primera línea dice qué se hizo; el resto, el resultado)."""
        from academic_core.domain.circuits.circuits.pasos import Paso, Traza
        if isinstance(paso, Traza):
            self.pasos.append(paso.texto())
            self.detalle += paso.pasos
            return
        self.pasos.append(paso)
        regla, _, resto = str(paso).partition("\n")
        self.detalle.append(Paso("SOLVE", "—", regla.strip(), despues=resto.strip()))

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


def _continua_de_fuentes(c: Circuit) -> Circuit:
    """Una fuente escrita solo con «AC 1» vale 0 en continua (SPICE), o lo que valga su onda en t = 0; el lector la
    marca y aquí se aplica."""
    if not any((x.metadata or {}).get("solo_ac") for x in c.components):
        return c
    from dataclasses import replace

    from academic_core.domain.circuits.units import Quantity
    nuevo = Circuit(c.name)
    nuevo.notes, nuevo.parametros = c.notes, dict(c.parametros)
    for x in c.components:
        marcas = x.metadata or {}
        nuevo.add(replace(x, value=Quantity(Decimal(marcas.get("continua", "0")), x.value.unit)) if marcas.get("solo_ac") else x)
    nuevo.nets.update(c.nets)
    return nuevo


_MODELOS = {"D": "D(Is=1e-14)", "Q": "NPN(Bf=100)", "M": "NMOS(Kp=2m Vto=1)", "J": "NJF(Beta=1m Vto=-2)"}


def _sin_modelo(c: Circuit, inf) -> list:
    """Los semiconductores que se leyeron pero no tienen parámetros: sin modelo, o con uno que no está."""
    de = {v: k for k, v in inf.renombrados.items()}
    out = []
    for x in c.components:
        t = x.type.upper()
        if t in _MODELOS and not x.parameters:
            m = (x.metadata or {}).get("spice_model_name")
            out.append(f"{de.get(x.ref, x.ref)}: " + (f"el modelo {m} no está en la netlist" if m else "falta el modelo")
                       + f"; añade la línea «.model {m or 'MOD'} {_MODELOS[t]}» con sus parámetros"
                       + ("" if m else " y pon MOD al final de su línea"))
    return out


def _perdidas(ignoradas: list) -> list:
    """Los elementos que el lector no pudo traer, dichos para quien escribe la netlist."""
    out = []
    for linea, motivo in ignoradas:
        t = linea.split()
        if not t or t[0].startswith("."):
            continue                              # una directiva no cambia el circuito
        pines = {"D": 2, "Q": 3, "M": 4, "J": 3}.get(t[0][0].upper())
        if pines and len(t) <= pines + 1:
            motivo = (f"falta el nombre del modelo: «{linea} MOD» y, en otra línea, "
                      f"«.model MOD {_MODELOS[t[0][0].upper()]}»" if len(t) == pines + 1 else "faltan nodos")
        out.append(f"no se puede leer «{linea}»: {motivo}")
    return out


def aviso_mega(ref: str, valor: str) -> str:
    """«1M» en una resistencia: SPICE lee mili y las calculadoras y la gente, mega. Se avisa; no se cambia (CI-22)."""
    m = re.fullmatch(r"([0-9.]+)M(\d*)(?:ohms?|Ω)?", valor)
    if not m:
        return ""
    mil, mega = (f"{m.group(1)}{'.' + m.group(2) if m.group(2) else ''}{s}" for s in (" mΩ", "Meg"))
    return f"{ref} = {valor} se lee como {mil}: en una netlist la M sola es mili. Si querías megaohmios, escribe {mega}"


def _circuito(c) -> tuple:
    if isinstance(c, Circuit):
        return _continua_de_fuentes(c), [], {}
    from academic_core.domain.circuits.circuits.spice import parse_spice
    texto = str(c)
    if not texto.lstrip().lower().startswith(("*", "title")) and texto.strip():
        primera, sola = texto.lstrip().splitlines()[0], "\n" not in texto.strip()
        # una sola línea también puede ser un circuito («R1 a 0 1k»), pero entonces tiene que llevar su valor
        if re.match(r"^[A-Za-z][\w.]*\s+\S+\s+\S+" + (r"\s+\S+" if sola else ""), primera):     # sin línea de título: se añade (también con «Gm_Q1»)
            texto = "ejercicio\n" + texto
    circ, inf = parse_spice(texto)
    perdidas = _perdidas(inf.ignoradas) + _sin_modelo(circ, inf)
    if perdidas:                                  # sin ese elemento el circuito resuelto sería otro
        raise EntradaInvalida("; ".join(perdidas))
    avisos = [f"línea ignorada: {l} ({m})" for l, m in inf.ignoradas] + list(inf.avisos)
    for linea in texto.splitlines():
        t = linea.split()
        if len(t) >= 4 and t[0][0].upper() == "R" and (aviso := aviso_mega(t[0], t[3])):
            avisos.append(aviso)
    return _continua_de_fuentes(circ), avisos, dict(inf.renombrados)


def _signo_spice(c: Circuit) -> tuple:
    """(copia, volteadas): el lector SPICE guarda I, F y G con el valor negado; un símbolo puesto ahí saldría
    con el signo cambiado (CI-10). Se dan la vuelta (pines y valor) y es la misma fuente con el signo escrito."""
    from dataclasses import replace

    from academic_core.domain.circuits.units import Quantity
    nuevo, volteadas = Circuit(c.name), set()
    for x in c.components:
        if x.type.upper() in ("I", "F", "G") and x.value is not None:
            x = replace(x, value=Quantity(-x.value.value, x.value.unit), pins={"+": x.pins["-"], "-": x.pins["+"]})
            volteadas.add(x.ref)
        nuevo.add(x)
    nuevo.nets.update(c.nets)
    return nuevo, volteadas


def _traduce(pedido: str, ren: dict) -> str:
    """Los nombres SPICE libres (RC, VCC, RL…) que el importador renombra (R9201…) → el nombre interno, solo donde
    el pedido nombra un componente: I(…), P(…), x(…)."""
    if not ren:
        return pedido
    mayus = {k.upper(): v for k, v in ren.items()}

    def cambia(m):
        return m.group(1) + mayus.get(m.group(2).upper(), m.group(2))
    return re.sub(r"(?i)(\b[IPx]\s*\(\s*)(\w+)", cambia, pedido)


def _fmt(x, unidad: str = "") -> str:
    from fractions import Fraction
    if isinstance(x, Fraction):
        d = float(x)
        txt = f"{d:.6g}"
        if x.denominator != 1 and abs(x.denominator) < 1000:
            txt += f" (= {x})"
        return f"{txt} {unidad}".strip()
    return f"{x} {unidad}".strip()


_SIN_ALTERNA = ("en alterna el circuito no tiene una solución única: mira si algún nodo queda al aire, si dos fuentes se "
                "contradicen o si es una resonancia sin pérdidas")


def _con_permanente(c: Circuit) -> Circuit:
    """El mismo circuito, si tiene régimen permanente de continua; si una bobina cortocircuita una fuente, se dice."""
    if porque := corto_en_continua(c):
        raise EntradaInvalida(porque)
    return c


def _no_lineal(c: Circuit) -> bool:
    return any(x.type.upper() in ("D", "Q", "M", "J") for x in c.components)


def _no_hay_nodo(c: Circuit, nodos) -> str:
    malos = [n for n in nodos if n not in c.nets]
    return f"no hay ningún nodo {', '.join(malos)}: los del circuito son {', '.join(sorted(c.nets))}"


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
             frecuencia: str | None = None, metodo: str | None = None) -> Resolucion:
    """Resuelve lo que se pide del circuito (netlist SPICE o ``Circuit``); ver el docstring del módulo.

    ``simbolos`` (opcional) deja valores literales: ``{"R1": "R", "V1": "Vs"}`` da respuestas en función de
    R y Vs (por MNA simbólico).

    Transitorios: ``x(C1)`` (la tensión del C o la corriente de la L para t ≥ 0) o ``x(C1, 1m)`` (su valor en
    t = 1 ms). El circuito es el de después de la conmutación en t = 0; el estado inicial sale de ``previo``
    (circuito de antes: su régimen permanente), de ``iniciales`` ({"C1": 2, "L1": 0}) o de los ``IC=`` de la
    netlist.

    Alterna: ``V(b)@50Hz``, ``I(R1)@1kHz``, ``P(R1)@50Hz`` (o ``frecuencia="50 Hz"`` para todos los V, I, P):
    régimen senoidal permanente con las fuentes ``AC amplitud fase`` de la netlist; fasores en módulo∠fase y
    potencia media ½·Re(V·I*) (amplitudes de pico, el convenio de SPICE).

    ``metodo`` obliga a resolver V, I y P de una red lineal por ese camino (``NODAL``, ``MALLAS``, ``MNA``…, ver
    :func:`metodos_de`); si no se puede aplicar, se rehúsa diciendo por qué."""
    c, avisos, ren = _circuito(circuito)
    volteadas = set()
    if simbolos:
        simbolos = {next((v for k_, v in ren.items() if k_.upper() == str(k).upper()), k): s
                    for k, s in simbolos.items()}
        if not isinstance(circuito, Circuit):
            c, volteadas = _signo_spice(c)
    res = Resolucion(avisos=avisos)
    usados = []
    dc = punto = None

    c_dc, bobinas = _equivalente_continua(c)
    if c_dc is not c:
        res.avisos.append("hay condensadores o bobinas: V, I, P, Thévenin y Norton sin @frecuencia son del régimen "
                          "permanente en continua (C abierto, L en cortocircuito)")

    def dc_lineal():
        nonlocal dc
        if dc is None:
            from academic_core.domain.circuits.circuits.solver import resolver_dc
            _con_permanente(c)
            dc = resolver_dc(c_dc, metodo=metodo)
            res.anota(dc.traza)
            usados.append(dc.metodo)
            if bobinas:                                   # I(L1) = corriente de su cortocircuito
                dc.solucion.corrientes.update(corrientes_de_bobinas(c, bobinas, dc.solucion.corrientes))
            for x in c.components:
                if x.type.upper() == "C":
                    dc.solucion.corrientes.setdefault(x.ref, 0)
        return dc

    for p_original in _pedidos(pide):
        p = revisa_pedido(c, _traduce(p_original, ren), ren)
        fm = re.fullmatch(r"(?i)\s*(.+?)\s*@\s*([0-9.eE+-]+\s*[kKmMG]?Hz)\s*", p)
        f_ac = fm.group(2) if fm else frecuencia
        mp = re.fullmatch(r"(?i)\s*(PequenaSenal|Peque[nñ]aSe[nñ]al|PS)\s*(?:\(\s*([^)]*)\))?\s*",
                          fm.group(1) if fm else p)
        if mp:
            args_ps = [a.strip() for a in (mp.group(2) or "").split(",") if a.strip()]
            res.valores[p_original], res.respuestas[p_original] = _pequena_senal(c, args_ps, fm.group(2) if fm else None,
                                                                                 res, usados)
            continue
        mt = re.fullmatch(r"(?i)\s*(Thevenin|Norton)\s*\(\s*([^)]*)\)\s*", fm.group(1)) if fm else None
        if mt:
            a_, b_ = [x.strip() for x in mt.group(2).split(",")]
            vth, _t = _alterna(c, f"V({a_},{b_})", f_ac, res, usados)
            zth, _t = _amplificador(c, "ZOUT", [a_, b_], f_ac, res, usados)
            vz = complex(float(vth.re), float(vth.im))
            if mt.group(1).lower() == "thevenin":
                res.valores[p_original] = {"Vth": vz, "Zth": zth}
                res.respuestas[p_original] = f"Vth = {_polar_c(vz)} V, Zth = {_polar_c(zth)} Ω a {f_ac}"
            else:
                if zth == 0:
                    raise EntradaInvalida("Zth = 0: no hay equivalente Norton")
                res.valores[p_original] = {"In": vz / zth, "Zn": zth}
                res.respuestas[p_original] = f"In = {_polar_c(vz / zth)} A, Zn = {_polar_c(zth)} Ω a {f_ac}"
            if "THEVENIN" not in usados:
                usados.append("THEVENIN")
            continue
        ma = re.fullmatch(r"(?i)\s*(Av|Zin|Zout)\s*\(\s*([^)]*)\)\s*", fm.group(1) if fm else p)
        if ma:
            if not f_ac:
                raise EntradaInvalida(f"{ma.group(1)} necesita la frecuencia: {ma.group(1)}(…)@1kHz")
            args_a = [a.strip() for a in ma.group(2).split(",")]
            if _no_lineal(c):
                if punto is None:
                    punto = _punto_trabajo(c, res, usados)
                r0 = _ss(c, _hz(f_ac))
                res.anota("Modelo en pequeña señal en el punto Q\n" + "\n".join(_parametros_ps(r0)))
                que, a, b = ma.group(1).upper(), args_a[0], args_a[1] if len(args_a) > 1 else "0"
                q0 = r0.dc_operating_point
                if que == "AV":
                    z = _medidas_ps(c, a, b, _hz(f_ac), q0)["Av"]
                    if z is None:
                        raise EntradaInvalida(f"no llega señal a {a}: la ganancia no se puede dar")
                    res.anota(f"Ganancia: v({b})/v({a}) con las fuentes de continua anuladas, a {f_ac}")
                else:
                    z, como = _z_puerto_ps(c, que, a, b, _hz(f_ac), q0)
                    res.anota(f"Impedancia de {'entrada' if que == 'ZIN' else 'salida'} en {a}" + (f" respecto de {b}" if b != "0" else "") + f": {como}, a {f_ac}")
                res.valores[p_original] = z
                res.respuestas[p_original] = f"{_polar_c(z)}{' Ω' if que != 'AV' else ''} a {f_ac} (pequeña señal)"
                usados.append("PEQUENA_SENAL")
                continue
            res.valores[p_original], res.respuestas[p_original] = _amplificador(c, ma.group(1).upper(), args_a, f_ac,
                                                                                res, usados)
            continue
        if f_ac and re.match(r"(?i)\s*[VIP]\s*\(", fm.group(1) if fm else p):
            res.valores[p_original], res.respuestas[p_original] = _alterna(c, fm.group(1) if fm else p, f_ac, res, usados)
            continue
        if re.match(r"(?i)\s*superposici[oó]n\s*\(", p):
            res.valores[p_original], res.respuestas[p_original] = _superposicion(_con_permanente(c) and c_dc, p, res, usados)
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
                res.valores[p_original], res.respuestas[p_original] = v, v.texto
            elif que == "I":
                v = sol.corrientes[args[0]]
                if args[0] in volteadas:
                    v = MS.Razon(MS._neg(v.num), v.den)
                res.valores[p_original], res.respuestas[p_original] = v, v.texto + "  (del primer pin al segundo, por dentro)"
            else:
                raise EntradaInvalida("P con símbolos: pide V e I y multiplica (el MNA simbólico no da potencias)")
        elif que in ("V", "I", "P"):
            if que in ("I", "P") and args and not any(x.ref.upper() == args[0].upper() for x in c.components):
                raise EntradaInvalida(f"no hay ningún componente {args[0]}: los del circuito son "
                                      + ", ".join(sorted(x.ref for x in c.components)))
            if _no_lineal(c):
                from academic_core.domain.circuits.circuits.tabla_operacion import _tabla
                if punto is None:
                    punto = _punto_trabajo(c, res, usados)
                tens = punto["tensiones"]
                if que == "V":
                    if any(n not in c.nets for n in args):
                        raise EntradaInvalida(_no_hay_nodo(c, args))
                    v = tens.get(args[0], 0) - (tens.get(args[1], 0) if len(args) > 1 else 0)
                    res.valores[p_original], res.respuestas[p_original] = v, f"{float(v):.6g} V"
                    continue
                fila = _tabla(c, tens, punto["corrientes"], punto["dispositivos"], {}, False).elemento(args[0])
                if fila is None:
                    raise EntradaInvalida(f"el punto de trabajo no da la corriente de {args[0]}")
                if que == "I":
                    cual = {"Q": "  (I_C)", "M": "  (I_D)", "J": "  (I_D)"}.get(fila.tipo, "  (del primer pin al segundo)")
                    res.valores[p_original], res.respuestas[p_original] = fila.i, f"{float(fila.i):.6g} A{cual}"
                else:
                    res.valores[p_original] = fila.p
                    res.respuestas[p_original] = f"{float(fila.p):.6g} W  ({'absorbida' if fila.p >= 0 else 'entregada'})"
                continue
            if que == "V" and any(n not in c.nets for n in args):
                raise EntradaInvalida(_no_hay_nodo(c, args))
            d = dc_lineal()
            t, i = d.solucion.tensiones, d.solucion.corrientes
            if que == "V":
                v = t[args[0]] - (t[args[1]] if len(args) > 1 else 0)
                res.valores[p_original], res.respuestas[p_original] = v, _fmt(v, "V")
            elif que == "I":
                res.valores[p_original], res.respuestas[p_original] = i[args[0]], _fmt(i[args[0]], "A") + "  (del primer pin al segundo)"
            else:
                comp = next((x for x in c_dc.components if x.ref == args[0]), None)
                if comp is None and args[0] in bobinas or any(x.ref == args[0] and x.type.upper() == "C"
                                                               for x in c.components):
                    res.valores[p_original], res.respuestas[p_original] = 0, "0 W (en régimen permanente de continua)"
                    continue
                if comp is None:
                    raise EntradaInvalida(f"no hay {args[0]}")
                pines = list(comp.pins.values())
                vab = t.get(pines[0], 0) - t.get(pines[1], 0)
                pot = vab * i[args[0]]
                res.valores[p_original] = pot
                res.respuestas[p_original] = _fmt(pot, "W") + ("  (absorbida)" if pot >= 0 else "  (entregada)")
        elif que in ("THEVENIN", "NORTON"):
            from academic_core.domain.circuits.circuits.solver import resolver_dc
            if any(n not in c.nets for n in args):
                raise EntradaInvalida(_no_hay_nodo(c, args))
            if _no_lineal(c):
                raise EntradaInvalida("con diodos o transistores la red no es lineal: no tiene un equivalente de "
                                      "Thévenin o Norton para todas las cargas (pide Zout(…)@f en pequeña señal)")
            if que == "NORTON" and _tension_fija(c_dc, args[0], args[1]):
                raise EntradaInvalida(f"no existe el equivalente de Norton entre {args[0]} y {args[1]}: una fuente de "
                                      "tensión ideal fija esa tensión, Rth = 0 y la corriente de cortocircuito no "
                                      "tiene límite; usa el de Thévenin")
            _con_permanente(c)
            r = resolver_dc(c_dc, que, (args[0], args[1]))
            res.anota(r.traza)
            usados += [r.metodo, que]
            res.valores[p_original] = r.equivalente
            res.respuestas[p_original] = ", ".join(f"{k} = {_fmt(v, 'V' if k.startswith('V') else 'A' if k.startswith('I') else 'Ω')}"
                                          for k, v in r.equivalente.items())
        elif que == "H":
            from academic_core.domain.circuits.circuits import mna_simbolico as MS
            h = MS.transferencia_mna(c, args[0], args[1], args[2] if len(args) > 2 else "0", simbolos)
            if h is None or h.estado != "SOLVED":
                raise EntradaInvalida("H(s) es de circuitos lineales: con diodos o transistores pide la ganancia en pequeña "
                                      f"señal, Av({args[0]},{args[1]})@1kHz" if _no_lineal(c)
                                      else "la función de transferencia queda fuera del MNA simbólico")
            usados.append("MNA_SIMBOLICO")
            from academic_core.domain.circuits.circuits.lectura_respuesta import lee_transferencia
            lectura = lee_transferencia(h.num, h.den) if h.den else None
            res.valores[p_original] = h
            res.respuestas[p_original] = f"H(s) = {lectura['texto'] if lectura else h.texto}"
            for q in h.pasos:
                res.anota(f"{q.regla if hasattr(q, 'regla') else q[0]}\n{q.detalle if hasattr(q, 'detalle') else ''}")
            if lectura:
                res.anota("Lectura de H(s)" + (f": {lectura['tipo']}" if lectura["tipo"] else "") + "\n"
                          + "\n".join(f"{n}: {v}" for n, v in lectura["filas"]))
            res.anota(f"Comprobación de H(s)\n{h.comprobacion}")
        elif que == "Z":
            from academic_core.domain.circuits.circuits import mna_simbolico as MS
            z = MS.equivalente_mna(c, args[0], args[1], simbolos)
            if z is None or z.estado != "SOLVED":
                raise EntradaInvalida("la impedancia queda fuera del MNA simbólico")
            usados.append("MNA_SIMBOLICO")
            res.valores[p_original], res.respuestas[p_original] = z, f"Z(s) = {z.texto}"
        elif que == "EDO":
            from academic_core.domain.circuits.circuits import mna_simbolico as MS
            e = MS.ecuacion_diferencial_mna(c, args[0], args[1], args[2] if len(args) > 2 else "0", simbolos,
                                            nombres=(f"v_{args[0]}", f"v_{args[1]}"))
            if e is None or e.estado != "SOLVED":
                raise EntradaInvalida("la ecuación diferencial es de circuitos lineales: con diodos o transistores no hay una sola"
                                      if _no_lineal(c) else "la ecuación diferencial queda fuera del MNA simbólico")
            usados += ["MNA_SIMBOLICO", "EDO"]
            res.valores[p_original], res.respuestas[p_original] = e, e.texto
        elif que == "X":
            res.valores[p_original], res.respuestas[p_original] = _transitorio(c, args, previo, iniciales, res, usados)
        elif que == "SUPERPOSICION":
            res.valores[p_original], res.respuestas[p_original] = _superposicion(_con_permanente(c) and c_dc, p, res, usados)
        elif que in ("FC", "BODE"):
            res.valores[p_original], res.respuestas[p_original] = _frecuencia(c, que, args, res, usados)
        elif que == "Q":
            q = punto = punto or _punto_trabajo(c, res, usados)
            res.valores[p_original] = q
            res.respuestas[p_original] = "; ".join(f"V({n}) = {float(v):.6g} V" for n, v in sorted(q["tensiones"].items()) if n != "0")
            if q["regiones"]:
                res.respuestas[p_original] += " | regiones: " + ", ".join(f"{r}: {g}" for r, g in q["regiones"])
        else:
            raise EntradaInvalida(f"pedido {que!r} desconocido: V, I, P, Thevenin, Norton, H, Z, EDO, Q, x, fc o Bode")
    if ren:                                   # en lo que se enseña, los nombres que puso el alumno (RC, VCC…)
        def originales(t):
            for orig, canon in ren.items():
                t = re.sub(rf"(?<![A-Za-z0-9]){re.escape(canon)}(?![A-Za-z0-9])", orig, t)
            return t
        res.respuestas = {k: originales(v) if isinstance(v, str) else v for k, v in res.respuestas.items()}
        res.pasos = [originales(t) if isinstance(t, str) else t for t in res.pasos]
        from dataclasses import fields, replace
        res.detalle = [replace(p, **{f.name: originales(getattr(p, f.name)) for f in fields(p)
                                     if isinstance(getattr(p, f.name), str) and f.name != "fase"})
                       for p in res.detalle]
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
        elif pet.fragmento in nodos and re.search(rf"(?i)(tensi[oó]n|potencial|voltaje)\b[^.;,]*\b(en|del?)\s+(el\s+)?"
                                                  rf"((n[ou]do|punto)\s+)?{re.escape(pet.fragmento)}\b", texto):
            ped = f"V({pet.fragmento})"
        else:
            raise EntradaInvalida(f"no sé traducir «{pet.fragmento}» a un pedido: escríbelo como V(n), I(R1)…")
        pedidos.append(ped)
        interpretacion.append(f"  se pide «{pet.fragmento}» → {ped}")
    if not pedidos:
        raise EntradaInvalida("el enunciado no dice qué se pide (usa «calcula…», «halla…», «determina…»)")
    res = resolver("\n".join(lineas), pedidos, **kw)
    res.interpretacion = (interpretacion, lineas, pedidos)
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
    if _no_lineal(c):                                 # alrededor de Q: la continua fija el punto y la alterna se suma
        r = _ss(c, _hz(f.replace("hz", "Hz").replace("HZ", "Hz")))
        if "PEQUENA_SENAL" not in usados:
            usados.append("PEQUENA_SENAL")
            _punto_trabajo(c, res, usados)
            res.anota("Modelo en pequeña señal en el punto Q\n" + "\n".join(_parametros_ps(r)))
            res.anota(f"Componente alterna de cada nodo a {f}, con las fuentes de continua anuladas\n"
                      + "\n".join(f"V({n}) = {_polar(r.voltage_of(n))} V" for n in sorted(c.nets) if n != "0" and r.voltage_of(n) is not None))
    else:
        r = solve_ac(_circuito_ac(c), f.replace("hz", "Hz").replace("HZ", "Hz"))
    if r.status.name != "SOLVED":
        raise EntradaInvalida(_SIN_ALTERNA)
    if "FASORES" not in usados and "PEQUENA_SENAL" not in usados:
        usados.append("FASORES")
        res.anota(f"Régimen senoidal a {f}: cada elemento por su impedancia (R, jωL, 1/(jωC))\n"
                  + "\n".join(_impedancias(c, f)))
        fasores = [f"V({n}) = {_polar(r.voltage_of(n))} V" for n in sorted(c.nets)
                   if n != "0" and r.voltage_of(n) is not None]
        res.anota("Tensión de cada nodo: análisis nodal con esas impedancias\n" + "\n".join(fasores))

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


# «el n[ou]do X»: el enunciado puede escribir nodo o su variante con u; se acepta, no se muestra
_NODO = r"(masa|tierra|gnd|el n[ou]do [A-Za-z0-9_]+|el punto [A-Za-z0-9_]+|[A-Za-z][A-Za-z0-9_]*|\d+)"


def _nodo(txt: str) -> str:
    t = re.sub(r"(?i)^(el n[ou]do|el punto)\s+", "", txt.strip())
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
    m = re.fullmatch(r"\s*([0-9]*\.?[0-9]+(?:[eE][+-]?\d+)?)\s*([pnuµmk]?)\s*s?\s*", str(txt).replace("\u03bc", "\u00b5"))
    if not m:
        raise EntradaInvalida(f"instante {txt!r}: escribe por ejemplo 1m, 1 ms o 0.001")
    return Fraction(m.group(1)) * Fraction(str(_PREFIJOS[m.group(2)]))


def _transitorio(c: Circuit, args: list, previo, iniciales, res: Resolucion, usados: list):
    from fractions import Fraction

    from academic_core.domain.circuits.circuits.transitorio import (
        EstadoInicial, Tramo, solve_con_diodos, solve_transitorio,
    )
    if not args:
        raise EntradaInvalida("x(C1) o x(L1): di de qué condensador o bobina")
    ref = args[0]
    alm = [x for x in c.components if x.type.upper() in ("C", "L")]
    if not any(x.ref == ref for x in alm):
        raise EntradaInvalida(f"{ref} no es un condensador ni una bobina del circuito")
    if previo is not None:
        prev, avisos, _ren = _circuito(previo)
        res.avisos += [a for a in avisos if a not in res.avisos]
        estado = EstadoInicial("permanente", circuito_previo=prev)
        origen = "régimen permanente del circuito de antes de la conmutación"
    else:
        vals = {}
        for x in alm:
            if iniciales and x.ref in iniciales:
                vals[x.ref] = Fraction(str(iniciales[x.ref]))
                continue
            if (dado := condicion_inicial(x)) is not None:
                vals[x.ref] = dado
        faltan = [x.ref for x in alm if x.ref not in vals]
        origen = "condiciones iniciales dadas"
        if faltan:                     # sin dato: el circuito arranca en reposo (lo habitual al conectar en t = 0)
            for r_ in faltan:
                vals[r_] = Fraction(0)
            aviso = (f"sin condición inicial para {', '.join(faltan)}: se supone en reposo en t = 0 "
                     "(condensador descargado, bobina sin corriente); si no es así, da IC=, iniciales o el "
                     "circuito de antes de t = 0")
            if aviso not in res.avisos:
                res.avisos.append(aviso)
            origen = "reposo en t = 0 (supuesto) y condiciones dadas"
        estado = EstadoInicial("valores", valores=vals)
    tramos = [Tramo(c, Fraction(0), None)]
    if any(x.type.upper() in ("Q", "M", "J") for x in c.components):
        return _transitorio_numerico(c, ref, args, estado, res, usados)
    if _no_lineal(c):
        from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
        modelos = {}
        alguno_ideal = False
        for x in c.components:
            if x.type.upper() != "D":
                continue
            p = {k.lower(): v for k, v in (x.parameters or {}).items()}
            vg_raw = p.get("vgamma") or p.get("von") or p.get("v_on")
            rs_raw = p.get("rs")
            vz_raw = p.get("vz") or p.get("bv")
            vg = Fraction(str(vg_raw)) if vg_raw is not None else Fraction(0)
            rs = Fraction(str(rs_raw)) if rs_raw is not None else Fraction(0)
            if vz_raw is not None:
                modelos[x.ref] = ModeloDiodo(x.ref, "ZENER", vg, rs, vz=Fraction(str(vz_raw)))
            elif vg > 0 or rs > 0:
                modelos[x.ref] = ModeloDiodo(x.ref, "VGAMMA_RS" if rs > 0 else "VGAMMA", vg, rs)
            else:
                modelos[x.ref] = ModeloDiodo(x.ref, "IDEAL", Fraction(0), Fraction(0))
                alguno_ideal = True
        sol = solve_con_diodos(tramos, ref, modelos, estado)
        if alguno_ideal:
            res.avisos.append("diodos sin Vγ/Rs explícitos tratados como ideales en el transitorio")
    else:
        sol = solve_transitorio(tramos, ref, estado)
    usados.append("TRANSITORIO")
    unidad = "V" if sol.tipo == "C" else "A"
    if estado.kind == "valores":
        dado, nace = float(estado.valores[ref]), float(sol.evalua(Fraction(0)))
        if abs(dado - nace) > 1e-9 * max(abs(dado), abs(nace)):
            que = "tensión" if unidad == "V" else "corriente"
            res.avisos.append(f"{ref} partía de {dado:g} {unidad}, pero el circuito obliga a que su {que} sea {nace:g} {unidad} "
                              "en cuanto se conecta: salta de golpe (en la realidad lo limita la resistencia de los cables)")
    res.anota(f"Transitorio de {ref} ({origen}); {len(sol.tramos)} tramo(s):")
    if len(sol.tramos) == 1 and sol.tramos[0].tau is not None and sol.tramos[0].xinf is not None and sol.x_es_de_ref:
        res.anota("Primer orden: con tres datos basta\n" + _primer_orden(sol.tramos[0], ref, unidad))
    for i, tr in enumerate(sol.tramos):
        linea = f"  tramo {i + 1} desde t = {float(tr.t_ini):.6g} s: {tr.formula}"
        if tr.tau is not None:
            linea += f"   [x(0⁺) = {float(tr.x0):.6g} {unidad}, x(∞) = {float(tr.xinf):.6g} {unidad}, τ = {float(tr.tau):.6g} s]"
        res.anota(linea)
    if len(args) > 1:
        t = _tiempo(args[1])
        v = sol.evalua(t)
        return v, f"{float(v):.6g} {unidad} en t = {float(t):.6g} s"
    from academic_core.domain.circuits.circuits.lectura_respuesta import formula_temporal, magnitud
    textos = []
    for tr in sol.tramos:
        leida = formula_temporal(tr, unidad)
        desde = f" (t desde {magnitud(tr.t_ini, 's')})" if tr.t_ini else ""
        textos.append(f"{'v' if sol.tipo == 'C' else 'i'}_{ref}(t) = {leida}{desde}" if leida else tr.formula)
    return sol, " | ".join(textos)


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
    pasos = 1000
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
    res.anota(f"Transitorio de {ref} con transistores: integración numérica (trapecio, {pasos} pasos de "
                     f"{float(h):.3g} s); sin forma cerrada.")
    muestras = [serie[int(pasos * k / 5)] for k in range(6)]
    res.anota("  " + ", ".join(f"t = {float(h * int(pasos * k / 5)):.3g} s: {float(v):.5g} {unidad}"
                                       for k, v in enumerate(muestras)))
    res.avisos.append("transitorio numérico: el error depende del paso (se usan 1000 pasos hasta el instante pedido)")
    return serie[-1], f"{float(serie[-1]):.6g} {unidad} en t = {float(t_fin):.6g} s (numérico)"


def _respuesta(c: Circuit, entrada: str, salida: str):
    """f → H(j2πf) = V(salida)/V(entrada) con la fuente que impone ``entrada`` excitada con AC 1."""
    from academic_core.domain.circuits.ac import solve_ac
    fuente = next((x for x in c.components if x.type.upper() == "V" and entrada in x.pins.values()), None)
    if fuente is None:
        raise EntradaInvalida(f"no hay una fuente de tensión en el nodo {entrada}")
    if _no_lineal(c):
        from academic_core.domain.circuits.circuit import Component
        from academic_core.domain.circuits.units import Quantity, parse_unit
        solo = _sin_ac(c)
        lin = Circuit(c.name)
        for x in solo.components:
            lin.add(Component(x.ref, x.type, x.value, dict(x.pins), {**(x.parameters or {}), "ac_mag": Quantity(Decimal(1), parse_unit("V"))})
                    if x.ref == fuente.ref else x)
        lin.nets.update(c.nets)
        q = _ss(lin, 1e3).dc_operating_point            # el punto Q es el mismo a cualquier frecuencia

        def h_ps(f: float) -> complex:
            r = _ss(lin, f, q)
            vi = _v(r, entrada)
            return _v(r, salida) / vi if vi else 0j
        return h_ps
    nuevo = _circuito_ac(c, excita=fuente.ref)

    def h(f: float) -> complex:
        r = solve_ac(nuevo, f"{f:.12e} Hz")
        if r.status.name != "SOLVED":
            raise EntradaInvalida(f"a {f} Hz: {_SIN_ALTERNA}")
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
                   f"({f'{20 * math.log10(abs(z)):.4g}' if abs(z) else '−∞'} dB) a {f}")
    from academic_core.domain.circuits.ac import solve_ac
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    a, b = args[0], (args[1] if len(args) > 1 else "0")
    base = Circuit(c.name)
    k = 9800
    while any(x.ref == f"I{k}" for x in c.components):
        k += 1
    quitadas = []
    for x in c.components:
        if que == "ZIN" and x.type.upper() == "V" and set(x.pins.values()) == {a, b}:
            quitadas.append(x.ref)     # la propia fuente de señal: en paralelo con el puerto daría 0 Ω (CI-9)
            continue
        base.add(x)
    base.add(Component(f"I{k}", "I", Quantity(Decimal(0), parse_unit("A")), {"+": a, "-": b}))
    base.nets.update(c.nets)
    nuevo = _circuito_ac(base, excita=f"I{k}")
    r = solve_ac(nuevo, f.replace("hz", "Hz"))
    if r.status.name != "SOLVED":
        if camino([x for x in base.components if x.ref != f"I{k}" and x.type.upper() in "RCLV"], a, b) is None:
            raise EntradaInvalida(f"nada une {a} con {b} por dentro del circuito: no entra corriente y la impedancia es infinita")
        raise EntradaInvalida(_SIN_ALTERNA)
    va, vb = r.voltage_of(a), (r.voltage_of(b) if b != "0" else None)
    z = complex(float(va.re), float(va.im)) - (complex(float(vb.re), float(vb.im)) if vb is not None else 0)
    res.anota(f"{que}({a},{b}) a {f}: 1 A de alterna inyectado entre {a} y {b}, demás fuentes de alterna anuladas"
                     + (f"; se retira {', '.join(quitadas)}, la fuente que alimenta esa entrada" if quitadas else "")
                     + "; Z = V/I.")
    return z, f"{abs(z):.6g} ∠ {cmath.phase(z) * 180 / math.pi:.4g}° Ω (= {z.real:.6g} {'+' if z.imag >= 0 else '−'} j{abs(z.imag):.6g} Ω) a {f}"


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
    if que == "V" and any(n not in c.nets for n in args):
        raise EntradaInvalida(_no_hay_nodo(c, args))
    if que == "I" and not any(x.ref == args[0] for x in c.components):
        raise EntradaInvalida(f"no hay ningún componente {args[0]} por el que pase corriente continua")
    fuentes = [x for x in c.components if x.type.upper() in ("V", "I")]

    def lee(sol):
        if que == "V":
            t = sol.tensiones
            return t.get(args[0], Fraction(0)) - (t.get(args[1], Fraction(0)) if len(args) > 1 else 0)
        return sol.corrientes[args[0]]
    aportes = []
    for f in [x for x in fuentes if x.value is None or x.value.value] or fuentes[:1]:      # los cables de las bobinas no aportan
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
    res.anota("Una fuente cada vez (las demás de tensión, en corto; las de corriente, abiertas)\n" + "\n".join(
        f"solo {r}: {_fmt(a, unidad)}" for r, a in aportes))
    res.anota("Superposición: " + "; ".join(f"solo {r}: {_fmt(a, unidad)}" for r, a in aportes)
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
        res.anota(f"Bode de V({args[1]})/V({args[0]}):\n" + "\n".join(filas))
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
    res.anota(f"Corte a −3 dB: |H| = |H|máx/√2 = {objetivo:.6g} (|H|máx = {ref:.6g} a {rejilla[k_ref]:.3g} Hz)")
    texto = "; ".join(f"f_c {lado} = {f:.6g} Hz" for lado, f in cortes)
    return cortes, texto


def _equivalente_continua(c: Circuit):
    """(circuito de continua, {bobina: fuente de 0 V que la sustituye}). Un SIN o un PULSE vale su continua. Sin nada de eso, el mismo circuito."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.circuits.ondas_spice import sin_ondas
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c = sin_ondas(c)
    if not any(x.type.upper() in ("C", "L") for x in c.components):
        return c, {}
    dc = Circuit(c.name)
    bobinas = {}
    sobran = {x.ref for x, _camino in reparte(c)[1]}      # cierran malla con otras bobinas: un cable en paralelo con otro
    k = 9700
    for x in c.components:
        if x.type.upper() == "C" or x.ref in sobran:
            continue
        if x.type.upper() == "L":
            while any(y.ref == f"V{k}" for y in c.components):
                k += 1
            dc.add(Component(f"V{k}", "V", Quantity(Decimal(0), parse_unit("V")), {"+": x.pins["1"], "-": x.pins["2"]}))
            bobinas[x.ref] = f"V{k}"
            k += 1
            continue
        dc.add(x)
    dc.nets.update(c.nets)
    return dc, bobinas


def _impedancias(c: Circuit, f: str) -> list:
    """``Z_C1 = 1/(jωC) = −j159,2 Ω`` de cada R, C y L, con la ω."""
    import math

    from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud
    from academic_core.domain.circuits.units import parse_quantity
    w = 2 * math.pi * float(parse_quantity(f.replace("hz", "Hz").replace("HZ", "Hz")).to_base())
    filas = [f"ω = 2π·f = {magnitud(w, 'rad/s')}"]
    for x in c.components:
        t, v = x.type.upper(), float(x.value.to_base()) if x.value is not None else 0.0
        if t == "R":
            filas.append(f"Z_{x.ref} = {magnitud(v, 'Ω')}")
        elif t == "L":
            filas.append(f"Z_{x.ref} = jω·{x.ref} = j{magnitud(w * v, 'Ω')}")
        elif t == "C" and v:
            filas.append(f"Z_{x.ref} = 1/(jω·{x.ref}) = −j{magnitud(1 / (w * v), 'Ω')}")
    return filas


def _primer_orden(tr, ref: str, unidad: str) -> str:
    """Los tres datos de un circuito de primer orden y su fórmula, como se escribe a mano."""
    from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud
    x, r = ("v" if unidad == "V" else "i") + f"_{ref}", magnitud(tr.rth, "Ω") if tr.rth else ""
    tau = magnitud(tr.tau, "s")
    filas = [f"valor inicial: {x}(0⁺) = {magnitud(tr.x0, unidad)} (no puede saltar: conserva el de antes)",
             f"valor final: {x}(∞) = {magnitud(tr.xinf, unidad)} (continua: "
             + ("el condensador, abierto)" if unidad == "V" else "la bobina, en corto)")]
    if r:
        filas.append(f"R_th vista desde {ref}: {r}")
        filas.append("τ = " + (f"R_th·{ref}" if unidad == "V" else f"{ref}/R_th") + f" = {tau}")
    else:
        filas.append(f"τ = {tau}")
    filas.append(f"{x}(t) = {x}(∞) + [{x}(0⁺) − {x}(∞)]·e^(−t/τ)")
    return "\n".join(filas)


def _tension_fija(c: Circuit, a: str, b: str) -> bool:
    """¿Hay entre ``a`` y ``b`` un camino solo de fuentes de tensión, bobinas o salidas de op-amp? Entonces Rth = 0."""
    lados: dict = {}
    for x in c.components:
        t = x.type.upper()
        par = (x.pins["+"], x.pins["-"]) if t in ("V", "E", "H") else \
            (x.pins["1"], x.pins["2"]) if t == "L" else (x.pins["o"], "0") if t == "O" else None
        if par:
            lados.setdefault(par[0], []).append(par[1])
            lados.setdefault(par[1], []).append(par[0])
    vistos, cola = {a}, [a]
    while cola:
        for n in lados.get(cola.pop(), ()):
            if n not in vistos:
                vistos.add(n)
                cola.append(n)
    return b in vistos


def metodos_de(circuito) -> list:
    """Los métodos con los que se puede resolver la red en continua: ``[(código, nombre, se puede, motivo)]``.

    Vacía si hay diodos o transistores (van por Newton, sin elección)."""
    from academic_core.domain.circuits.circuits import (
        metodo_mallas, metodo_millman, metodo_mna, metodo_nodal, metodo_reduccion,
    )
    from academic_core.domain.circuits.circuits.perfil import clasifica
    c, _avisos, _ren = _circuito(circuito)
    if _no_lineal(c):
        return []
    dc, _bobinas = _equivalente_continua(_con_permanente(c))
    perfil = clasifica(dc, "DC_OP", None)
    out = []
    for codigo, mod in (("SERIE_PARALELO", metodo_reduccion), ("MILLMAN", metodo_millman), ("NODAL", metodo_nodal),
                        ("MALLAS", metodo_mallas), ("MNA", metodo_mna)):
        ok, motivo = mod.aplicable(dc, perfil)
        out.append((codigo, METODOS[codigo][0] if codigo in METODOS else codigo.capitalize(), ok, motivo))
    return out


def _punto_trabajo(c: Circuit, res: Resolucion, usados: list) -> dict:
    from decimal import Decimal

    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    cortos = {}
    entero = c
    if any(x.type.upper() in ("C", "L") for x in c.components):    # en continua: C abierto, L en corto
        _con_permanente(c)
        dc, cortos = _equivalente_continua(c)
        res.anota("Punto de trabajo en continua: condensadores abiertos y bobinas en cortocircuito.")
        c = dc
    r = solve_nonlinear_dc(c, limit_junctions=True)
    if r.status.name == "CONVERGED":
        tens = {nv.node: Decimal(nv.voltage.value) for nv in r.node_voltages}
        corr = {bc.ref: Decimal(bc.current.value) for bc in r.branch_currents}
        como = ("Newton-Raphson converge; comprobaciones de conservación: "
                f"{'superadas' if r.conservation_checks and r.conservation_checks.passed else 'no superadas'}")
    else:                       # los rescates del simulador (arranque flotante, GMIN, fuentes en rampa)
        from academic_core.domain.circuits.circuits.pasos import Traza
        from academic_core.domain.circuits.circuits.sim_op import SimulacionSinConvergencia, op_no_lineal
        try:
            sol = op_no_lineal(c, {}, Traza())[0]
        except SimulacionSinConvergencia as exc:
            raise EntradaInvalida("no se llega a un punto de trabajo en continua: mira si a un diodo o a un transistor no le "
                                  "limita la corriente ninguna resistencia, o si un nodo queda al aire") from exc
        tens, corr = dict(sol.tensiones), dict(sol.corrientes)
        como = (f"Newton-Raphson desde cero no arranca ({r.status.name}); {sol.rescate}: converge, con KCL y balance de "
                "potencias comprobados")
    tens.setdefault("0", Decimal(0))
    regiones, disp = [], {}
    try:
        from academic_core.domain.circuits.circuits.sim_op import hipotesis_region, dispositivos
        disp = dispositivos(c, tens) if callable(dispositivos) else {}
        regiones = [(ref, reg) for ref, reg, _d in hipotesis_region(c, tens, disp)]
    except Exception:   # noqa: BLE001 — la región es informativa; si no se puede, se dice
        res.avisos.append("no se pudo clasificar la región de cada dispositivo")
    usados.append("NO_LINEAL")
    res.anota(como)
    if cortos:
        corr.update(corrientes_de_bobinas(entero, cortos, corr))
    return {"tensiones": tens, "corrientes": corr, "regiones": regiones, "dispositivos": disp}


# --------------------------------------------------------------------------- pequeña señal completa

def _fuente_senal(c: Circuit):
    """La fuente de señal: la que tiene ``AC`` en la netlist (si hay varias, error)."""
    con_ac = [x for x in c.components if x.type.upper() in ("V", "I") and (x.parameters or {}).get("ac_mag") is not None]
    if len(con_ac) != 1:
        raise EntradaInvalida("marca una sola fuente de señal con «AC 1» en la netlist (p. ej. «VS s 0 DC 0 AC 1»); "
                              f"hay {len(con_ac)}")
    return con_ac[0]


def _c(z) -> complex:
    return complex(float(z.re), float(z.im))


def _ss(c: Circuit, f: float, dc=None):
    from academic_core.domain.circuits.ac.small_signal import solve_small_signal_ac
    r = solve_small_signal_ac(c, f"{f:.12e} Hz", dc_result=dc)
    if r.status.name != "SOLVED":
        if any("DC operating point failed" in str(d) for d in r.diagnostics):
            raise EntradaInvalida("no se llega a un punto de trabajo en continua, y sin él no hay pequeña señal: mira si algún "
                                  "nodo queda al aire")
        raise EntradaInvalida(f"en pequeña señal, a {f:.4g} Hz el circuito no tiene una solución única: "
                              "mira si algún nodo queda al aire o si dos fuentes se contradicen")
    return r


def _v(r, nodo: str) -> complex:
    if nodo == "0":
        return 0j
    for nv in r.node_voltages:
        if nv.node == nodo:
            return _c(nv.phasor)
    raise EntradaInvalida(f"no hay nodo {nodo!r}")


def _sin_ac(c: Circuit, extra=None) -> Circuit:
    """Copia con todas las excitaciones de alterna a 0 (la polarización se queda) y, si se da, un componente más."""
    from academic_core.domain.circuits.circuit import Component
    nuevo = Circuit(c.name)
    for x in c.components:
        if x.type.upper() in ("V", "I") and (x.parameters or {}).get("ac_mag") is not None:
            params = {k: v for k, v in x.parameters.items() if k not in ("ac_mag", "ac_phase", "phase", "ac")}
            x = Component(x.ref, x.type, x.value, dict(x.pins), params)
        nuevo.add(x)
    if extra is not None:
        nuevo.add(extra)
    nuevo.nets.update(c.nets)
    return nuevo


def _medidas_ps(c: Circuit, entrada: str, salida: str, f: float, dc=None) -> dict:
    """Ganancias e impedancias de pequeña señal a la frecuencia ``f`` (Hz), linealizando en el punto Q.

    ``Av = v(salida)/v(entrada)``, ``Avs = v(salida)/v_fuente``; ``Zin_fuente = v_fuente/i_fuente`` (lo que ve la
    fuente de señal, con su resistencia serie si la hay); ``Zin = v(entrada)/i_fuente`` solo si entre la fuente y la
    entrada hay una cadena serie (cada nodo intermedio con dos terminales), si no ``None``; ``Zout`` = tensión en la
    salida al inyectar 1 A de alterna con la señal anulada (incluye lo conectado en la salida, también la carga)."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    fu = _fuente_senal(c)
    if fu.type.upper() != "V":
        raise EntradaInvalida("la fuente de señal tiene que ser de tensión para Av y Zin")
    nmas, nmenos = fu.pins["+"], fu.pins["-"]
    r = _ss(c, f, dc)
    vf = _v(r, nmas) - _v(r, nmenos)
    i_f = next((_c(b.current) for b in r.branch_currents if b.ref == fu.ref), None)
    vin, vout = _v(r, entrada), _v(r, salida)
    med = {"f": f, "Av": vout / vin if vin != 0 else None, "Avs": vout / vf if vf != 0 else None,
           "Zin_fuente": None, "Zin": None, "Zout": None, "resultado": r}
    if i_f is not None and i_f != 0:
        med["Zin_fuente"] = vf / -i_f            # la corriente de la fuente en MNA va de + a − por dentro
        grado = {}
        for x in c.components:
            for n in x.pins.values():
                grado[n] = grado.get(n, 0) + 1
        if entrada == nmas:
            med["Zin"] = med["Zin_fuente"]
        else:
            # cadena serie fuente → entrada: nodos intermedios de grado 2
            actual, previo, ok = nmas, fu.ref, True
            for _ in range(len(c.components)):
                sig = [x for x in c.components if x.ref != previo and actual in x.pins.values()]
                if len(sig) != 1 or len(sig[0].pins) != 2:
                    ok = False
                    break
                otro = [n for n in sig[0].pins.values() if n != actual][0]
                previo, actual = sig[0].ref, otro
                if actual == entrada:
                    break
                if grado.get(actual, 0) != 2:
                    ok = False
                    break
            if ok and actual == entrada:
                med["Zin"] = vin / -i_f
    k = 9900
    while any(x.ref == f"I{k}" for x in c.components):
        k += 1
    prueba = Component(f"I{k}", "I", Quantity(Decimal(0), parse_unit("A")), {"+": salida, "-": "0"},
                       {"ac_mag": Quantity(Decimal(1), parse_unit("A"))})
    r2 = _ss(_sin_ac(c, prueba), f)
    med["Zout"] = _v(r2, salida)
    return med


def _z_puerto_ps(c: Circuit, que: str, a: str, b: str, f: float, dc=None) -> tuple[complex, str]:
    """Impedancia de pequeña señal entre ``a`` y ``b``, y cómo se ha calculado.

    ``Zin`` en la entrada (la fuente de señal está ahí o llega por una cadena serie) es v/i de esa fuente: lo que ve la
    señal, sin contar lo que hay antes. En cualquier otro par de nodos, y siempre para ``Zout``, se inyecta 1 A con la
    señal anulada, y entra todo lo conectado. Antes, un nodo que no era la entrada daba la impedancia de la fuente."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    if que == "ZIN":
        try:
            fu = _fuente_senal(c)
        except EntradaInvalida:
            fu = None
        if fu is not None and fu.type.upper() == "V" and fu.pins["-"] == b:
            z = _medidas_ps(c, a, a, f, dc)["Zin"]
            if z is not None:
                return z, "v/i de la señal que entra"
    k = 9900
    while any(x.ref == f"I{k}" for x in c.components):
        k += 1
    prueba = Component(f"I{k}", "I", Quantity(Decimal(0), parse_unit("A")), {"+": a, "-": b}, {"ac_mag": Quantity(Decimal(1), parse_unit("A"))})
    r = _ss(_sin_ac(c, prueba), f)
    return _v(r, a) - (_v(r, b) if b != "0" else 0), "señal anulada, 1 A de prueba entre esos nodos y v/i"


def _parametros_ps(r0) -> list:
    """Los parámetros de pequeña señal de cada dispositivo en el punto Q, una línea por pieza."""
    lineas = []
    for b in r0.bjt_parameters:
        j = b.jacobian
        go = float(j[0][0]) if j and j[0] else 0.0
        ro = f"{1 / go:.4g} Ω" if go > 1e-15 else "∞ (sin efecto Early en el modelo)"
        lineas.append(f"{b.ref} ({b.polarity}): I_C = {float(b.i_c0):.4g} A, V_CE = {float(b.v_ce0):.4g} V, "
                      f"V_BE = {float(b.v_be0):.4g} V; g_m = {float(b.g_m):.4g} S, r_π = {float(b.r_pi):.4g} Ω, r_o = {ro}")
    for m in list(r0.mosfet_parameters) + list(r0.jfet_parameters):
        ro = f"{1 / float(m.g_ds):.4g} Ω" if float(m.g_ds) > 1e-15 else "∞ (λ = 0)"
        lineas.append(f"{m.ref} ({m.polarity}, {m.region}): I_D = {float(m.i_d0):.4g} A, V_GS = {float(m.v_gs0):.4g} V, "
                      f"V_DS = {float(m.v_ds0):.4g} V; g_m = {float(m.g_m):.4g} S, r_o = {ro}")
    for d in r0.diode_parameters:
        lineas.append(f"{d.ref}: r_d = {float(d.r_d):.4g} Ω")
    return lineas


def _pequena_senal(c: Circuit, args: list, f_txt, res: Resolucion, usados: list):
    """``PequenaSenal(entrada, salida)`` [``@f``]: el análisis de un amplificador entero.

    1. Punto de trabajo (Newton) y región de cada dispositivo. 2. Parámetros de pequeña señal (g_m, r_π, r_o) del
    jacobiano en Q. 3. Frecuencia media: la de |Av| máxima en un barrido de 1 Hz a 1 GHz (o la ``@f`` dada).
    4. Av, Avs, Zin, Zout a esa frecuencia. 5. Cortes a −3 dB inferior y superior (si caen en el barrido).
    Numérico: el punto Q sale de un Newton, no de una fórmula cerrada."""
    import cmath
    import math
    disp = [x for x in c.components if x.type.upper() in ("Q", "M", "J", "D")]
    if not disp:
        raise EntradaInvalida("no hay diodos ni transistores: para un circuito lineal pide Av(…)@f, H(…), fc(…) o Bode(…)")
    fu = _fuente_senal(c)
    if not args:
        args = [fu.pins["+"]]
    if len(args) < 2:
        raise EntradaInvalida("PequenaSenal(entrada, salida): falta el nodo de salida")
    entrada, salida = args[0], args[1]
    q = _punto_trabajo(c, res, usados)
    r0 = _ss(c, 1e3)
    dc = r0.dc_operating_point
    lineas = _parametros_ps(r0)
    res.anota("Parámetros de pequeña señal en el punto Q (jacobiano de terminales):\n  " + "\n  ".join(lineas))
    hay_reactivos = any(x.type.upper() in ("C", "L") for x in c.components)

    def av(f):
        rr = _ss(c, f, dc)
        vi = _v(rr, entrada)
        return abs(_v(rr, salida) / vi) if vi != 0 else 0.0
    cortes = []
    if f_txt:
        fm = _hz(f_txt)
    elif not hay_reactivos:
        fm = 1e3
    else:
        rejilla = [10 ** (k / 4) for k in range(0, 37)]          # 1 Hz … 1 GHz
        mods = [av(f) for f in rejilla]
        k_ref = max(range(len(mods)), key=mods.__getitem__)
        objetivo = mods[k_ref] / math.sqrt(2)
        meseta = [k for k, m in enumerate(mods) if m >= 0.99 * mods[k_ref]]
        if meseta[-1] == len(rejilla) - 1:      # sin corte superior en el modelo: una década por encima del inicio
            fm = min(rejilla[meseta[0]] * 10, rejilla[-1])
        else:
            fm = math.sqrt(rejilla[meseta[0]] * rejilla[meseta[-1]])
        for lado, rango in (("inferior", range(k_ref, 0, -1)), ("superior", range(k_ref, len(rejilla) - 1))):
            for k in rango:
                j = k - 1 if lado == "inferior" else k + 1
                if (mods[k] - objetivo) * (mods[j] - objetivo) <= 0 and mods[k] != mods[j]:
                    a, b = sorted((rejilla[k], rejilla[j]))
                    for _ in range(40):
                        m = math.sqrt(a * b)
                        if (av(m) - objetivo) * (av(a) - objetivo) > 0:
                            a = m
                        else:
                            b = m
                    cortes.append((lado, math.sqrt(a * b)))
                    break
        res.anota(f"Frecuencia media: centro de la meseta (|Av| ≥ 99 % del máximo) del barrido 1 Hz–1 GHz, "
                         f"4 puntos por década: {fm:.4g} Hz; cortes donde |Av| cae a |Av|máx/√2.")
    med = _medidas_ps(c, entrada, salida, fm, dc)

    def pol(z, unidad=""):
        if z is None:
            return "—"
        return f"{abs(z):.5g} ∠ {cmath.phase(z) * 180 / math.pi:.4g}°{unidad}"
    filas = ["Q: " + "; ".join(f"V({n}) = {float(v):.4g} V" for n, v in sorted(q["tensiones"].items()) if n != "0")]
    if q["regiones"]:
        filas.append("regiones: " + ", ".join(f"{r_}: {g}" for r_, g in q["regiones"]))
    filas += lineas
    db = f" ({20 * math.log10(abs(med['Av'])):.4g} dB)" if med["Av"] else ""
    filas.append(f"a {fm:.4g} Hz: Av = v({salida})/v({entrada}) = {pol(med['Av'])}{db}")
    if fu.pins["+"] != entrada:
        filas.append(f"Avs = v({salida})/v_{fu.ref} = {pol(med['Avs'])}")
    filas.append(f"Zin vista por {fu.ref} = {pol(med['Zin_fuente'], ' Ω')}")
    if fu.pins["+"] != entrada:
        filas.append(f"Zin en {entrada} = {pol(med['Zin'], ' Ω')}" if med["Zin"] is not None
                     else f"Zin en {entrada}: entre la fuente y la entrada no hay una cadena serie; mira «Zin vista por la fuente»")
    filas.append(f"Zout en {salida} = {pol(med['Zout'], ' Ω')} (con todo lo conectado a {salida}, carga incluida)")
    for lado, f in cortes:
        filas.append(f"f_c {lado} = {f:.5g} Hz")
    if hay_reactivos and not f_txt and len(cortes) < 2:
        faltan = {"inferior", "superior"} - {l for l, _ in cortes}
        filas.append("sin corte " + " ni ".join(sorted(faltan)) + " entre 1 Hz y 1 GHz")
    for t in ("PEQUENA_SENAL", "BJT" if any(x.type.upper() == "Q" for x in disp) else "MOSFET"):
        usados.append(t)
    valores = {"Q": q, "f_media": fm, "Av": med["Av"], "Avs": med["Avs"], "Zin_fuente": med["Zin_fuente"],
               "Zin": med["Zin"], "Zout": med["Zout"], "cortes": dict(cortes)}
    return valores, "\n  " + "\n  ".join(filas)


# --------------------------------------------------------------------------- qué se puede calcular de este circuito

def _solo_fuentes(c: Circuit) -> Circuit:
    """Solo las fuentes independientes de tensión: los nodos que fijan ellas no son la salida de nada."""
    v = Circuit(c.name)
    for x in c.components:
        if x.type.upper() == "V":
            v.add(x)
    return v


def _salida_transistor(comps: list, transistores: list, fijos: set) -> str | None:
    """El nodo de salida del último transistor: colector o drenador; si lo fija la alimentación (seguidor), el
    emisor o la fuente. Si de ahí sale un condensador hacia otro nodo libre, ese nodo."""
    q = transistores[-1]
    c_, e_ = (q.pins["C"], q.pins["E"]) if q.type.upper() == "Q" else (q.pins["D"], q.pins["S"])
    nodo = c_ if c_ not in fijos and c_ != "0" else e_
    if nodo in fijos or nodo == "0":
        return None
    entradas = {t.pins["B" if t.type.upper() == "Q" else "G"] for t in transistores}
    for x in comps:
        if x.type.upper() == "C" and nodo in x.pins.values():
            otro = next((n for n in x.pins.values() if n != nodo), "0")
            if otro != "0" and otro not in fijos and otro not in entradas:
                return otro
    return nodo


def analisis_posibles(circuito) -> dict:
    """Reconoce el circuito y propone lo que tiene sentido pedir, de lo más simple a lo más completo.

    Devuelve ``{"resumen": str, "tipo": str, "opciones": [(grupo, descripción, pedido), …]}``. ``pedido`` es el texto
    que entiende :func:`resolver`. Es una propuesta: no comprueba que cada opción tenga solución (p. ej. un corte a
    −3 dB fuera del barrido); eso lo dice ``resolver`` al calcularla."""
    c, _av, ren = _circuito(circuito)
    inverso = {v: k for k, v in ren.items()}
    nombre = lambda ref: inverso.get(ref, ref)          # noqa: E731
    comps = list(c.components)
    tipos = {}
    for x in comps:
        tipos.setdefault(x.type.upper(), []).append(x)
    nodos = sorted(n for n in c.nets if n != "0")
    fuentes = tipos.get("V", []) + tipos.get("I", [])
    con_ac = [x for x in fuentes if (x.parameters or {}).get("ac_mag") is not None]
    reactivos = tipos.get("C", []) + tipos.get("L", [])
    transistores = tipos.get("Q", []) + tipos.get("M", []) + tipos.get("J", [])
    diodos = tipos.get("D", [])
    no_lineal = bool(transistores or diodos)
    pasivos = [x for x in comps if x.type.upper() in ("R", "C", "L")]
    ops: list = []
    # salida probable: el nodo con la carga (RL…), el de nombre conocido, la salida del op-amp, la del último
    # transistor (tras su condensador de acoplo si lo hay) o el último nodo que no fija una fuente
    c_dc, _bob = _equivalente_continua(c)
    fijos = {n for n in nodos if _tension_fija(_solo_fuentes(c), n, "0")}
    carga = next((x for x in comps if nombre(x.ref).upper().startswith(("RL", "RCARGA"))), None)
    salida = None
    if carga is not None and not _tension_fija(_solo_fuentes(c), *list(carga.pins.values())[:2]):
        salida = next((n for n in carga.pins.values() if n != "0"), None)
    if salida is None:
        salida = next((n for n in c.nets if n.lower() in ("out", "vo", "vout", "o", "salida", "sal")), None)
    if salida is None and tipos.get("O"):
        salida = tipos["O"][-1].pins["o"]
    if salida is None and transistores:
        salida = _salida_transistor(comps, transistores, fijos)
    if salida is None:
        libres = [n for n in nodos if n not in fijos]
        salida = (libres or nodos or ["0"])[-1]
    entrada = None
    if con_ac:
        entrada = con_ac[0].pins.get("+")
    elif fuentes:
        entrada = next((n for n in fuentes[0].pins.values() if n != "0"), None)

    if transistores:
        tipo = ("amplificador" if con_ac else "circuito con transistores") + " (" + \
            ", ".join(sorted({"BJT" if x.type.upper() == "Q" else "MOSFET" if x.type.upper() == "M" else "JFET"
                              for x in transistores})) + ")"
    elif diodos:
        tipo = "circuito con diodos"
    elif reactivos and con_ac:
        tipo = "circuito en alterna / filtro"
    elif reactivos:
        tipo = "circuito con condensadores o bobinas (transitorio o régimen permanente)"
    else:
        tipo = "red resistiva lineal"

    for n in nodos:
        ops.append(("Tensiones", f"Tensión en el nodo {n}", f"V({n})"))
    for x in pasivos + fuentes:
        if x.type.upper() in ("R", "V", "I"):
            ops.append(("Corrientes", f"Corriente por {nombre(x.ref)}", f"I({nombre(x.ref)})"))
    for x in diodos + transistores + tipos.get("O", []):
        cual = {"D": "Corriente por", "O": "Corriente de salida de"}.get(x.type.upper(), "Corriente de colector o drenador de")
        ops.append(("Corrientes", f"{cual} {nombre(x.ref)}", f"I({nombre(x.ref)})"))
    for x in comps:
        if x.type.upper() in ("R", "V", "I", "D", "Q", "M", "J"):
            ops.append(("Potencias", f"Potencia en {nombre(x.ref)}", f"P({nombre(x.ref)})"))
    if not no_lineal:
        for n in nodos:
            ops.append(("Equivalentes", f"Thévenin entre {n} y masa", f"Thevenin({n},0)"))
            if not _tension_fija(c_dc, n, "0"):      # con la tensión fijada Rth = 0: no hay Norton (CI-7)
                ops.append(("Equivalentes", f"Norton entre {n} y masa", f"Norton({n},0)"))
        if len([x for x in fuentes]) > 1:
            for n in nodos:
                ops.append(("Superposición", f"Aporte de cada fuente a V({n})", f"Superposicion(V({n}))"))
    if no_lineal:
        ops.insert(0, ("Punto de trabajo", "Punto de trabajo (Q) y región de cada dispositivo", "Q"))
    if reactivos and not no_lineal and entrada:
        if any(x.value is not None and x.value.value for x in fuentes) or any(
                re.search(r"(?i)\bIC\s*=", str((x.parameters or {}).get("spice_extra", ""))) for x in reactivos):
            for x in reactivos:              # sin continua ni estado inicial todo se queda a cero
                ops.append(("Transitorio", f"{'Tensión' if x.type.upper() == 'C' else 'Corriente'} de "
                            f"{nombre(x.ref)} para t ≥ 0", f"x({nombre(x.ref)})"))
        if salida != entrada:
            ops.append(("Dominio s", f"Función de transferencia V({salida})/V({entrada})", f"H({entrada},{salida})"))
            ops.append(("Dominio s", f"Ecuación diferencial de V({salida})", f"EDO({entrada},{salida})"))
            ops.append(("Frecuencia", f"Frecuencias de corte de V({salida})/V({entrada})", f"fc({entrada},{salida})"))
            ops.append(("Frecuencia", "Diagrama de Bode", f"Bode({entrada},{salida})"))
    elif reactivos and no_lineal:
        for x in reactivos:
            ops.append(("Transitorio", f"{'Tensión' if x.type.upper() == 'C' else 'Corriente'} de {nombre(x.ref)} "
                        "para t ≥ 0 (numérico)", f"x({nombre(x.ref)}, 1m)"))
    if con_ac and not no_lineal and entrada:
        if salida != entrada:
            ops.append(("Alterna", f"Ganancia V({salida})/V({entrada}) a 1 kHz", f"Av({entrada},{salida})@1kHz"))
        ops.append(("Alterna", f"Impedancia de entrada en {entrada} a 1 kHz", f"Zin({entrada},0)@1kHz"))
        ops.append(("Alterna", f"Impedancia de salida en {salida} a 1 kHz", f"Zout({salida},0)@1kHz"))
        for n in nodos:
            ops.append(("Alterna", f"Fasor de V({n}) a 1 kHz", f"V({n})@1kHz"))
    if transistores and entrada and con_ac:
        ent_amp = entrada
        ops.append(("Pequeña señal", f"Análisis completo en pequeña señal ({ent_amp} → {salida}): Q, g_m, r_π, r_o, "
                    "Av, Zin, Zout y cortes", f"PequenaSenal({ent_amp},{salida})"))
        ops.append(("Pequeña señal", f"Ganancia v({salida})/v({ent_amp}) a 1 kHz", f"Av({ent_amp},{salida})@1kHz"))
        ops.append(("Pequeña señal", f"Impedancia de entrada en {ent_amp} a 1 kHz", f"Zin({ent_amp},0)@1kHz"))
        ops.append(("Pequeña señal", f"Impedancia de salida en {salida} a 1 kHz", f"Zout({salida},0)@1kHz"))
    if corto_en_continua(c):                 # una bobina cortocircuita la fuente: en continua no hay nada que dar
        ops = [o for o in ops if o[0] in ("Transitorio", "Dominio s", "Frecuencia", "Alterna", "Pequeña señal")]
    cuenta = ", ".join(f"{len(v)} {k}" for k, v in sorted(tipos.items()))
    resumen = (f"{tipo}: {len(nodos)} nodos además de masa ({', '.join(nodos)}); componentes: {cuenta}"
               + (f"; fuente de señal {nombre(con_ac[0].ref)}" if con_ac else "")
               + (f"; salida probable {salida}" if salida and salida != "0" else ""))
    if transistores and not con_ac:
        resumen += "; para la pequeña señal, da amplitud de alterna a la fuente de señal («AC 1»)"
    return {"resumen": resumen, "tipo": tipo, "opciones": ops, "entrada": entrada, "salida": salida}


# --------------------------------------------------------------------------- calculadoras y teoría

_FUNCIONES: dict | None = None


def _carga() -> dict:
    """{id de calculadora: función}; importa los módulos que las definen la primera vez.

    La lista de módulos es fija y literal (CI-16 D2: nada de ``import_module`` con nombres
    construidos); ``tests/test_circuits_resolutor_calculadoras.py`` comprueba que ningún módulo
    del paquete con una calculadora de ``CALC`` se queda fuera."""
    global _FUNCIONES
    if _FUNCIONES is not None:
        return _FUNCIONES
    from academic_core.domain.circuits.circuits import (
        amplificadores_an, analisis_biquad, analisis_filtros, calc_ac, calc_analogico, calc_dc,
        calc_dispositivos, calc_dispositivos_fisica, calc_integrador, calc_opamp,
        calc_potencia_conmutada, calc_tiempo, calc_unidades, circuitos_basicos, convenciones_ac,
        convertidores, convertidores_datos, diseno_banda, dispositivos_ext, etapas,
        filtros_certificado, fisica_semiconductores, instrumentos, inversor_mos,
        limites_dispositivos, magneticos, medida, no_lineales_an, pll_sintesis, polarizacion_bjt,
        potencia_ac, potencia_avanzada, reciprocidad, recortadores, respuesta_general,
        rf_dispersion, rf_lineas, rf_sistemas, sc_no_ideal, semiconductores, sistemas_an,
        tecnologia, teoremas, tramos_fet, trazabilidad_metrologica,
    )
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    funcs = {}
    for mod in (amplificadores_an, analisis_biquad, analisis_filtros, calc_ac, calc_analogico,
                calc_dc, calc_dispositivos, calc_dispositivos_fisica, calc_integrador, calc_opamp,
                calc_potencia_conmutada, calc_tiempo, calc_unidades, circuitos_basicos,
                convenciones_ac, convertidores, convertidores_datos, diseno_banda,
                dispositivos_ext, etapas, filtros_certificado, fisica_semiconductores,
                instrumentos, inversor_mos, limites_dispositivos, magneticos, medida,
                no_lineales_an, pll_sintesis, polarizacion_bjt, potencia_ac, potencia_avanzada,
                reciprocidad, recortadores, respuesta_general, rf_dispersion, rf_lineas,
                rf_sistemas, sc_no_ideal, semiconductores, sistemas_an, tecnologia, teoremas,
                tramos_fet, trazabilidad_metrologica):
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


__all__ = ["Resolucion", "analisis_posibles", "metodos_de", "resolver", "resolver_enunciado", "conexiones_desde_texto", "calcular", "calculadoras", "teoria", "teoria_texto", "EntradaTeoria", "METODOS", "TEMAS"]
