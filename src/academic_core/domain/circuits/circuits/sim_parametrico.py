# SPDX-License-Identifier: MIT
"""CI-6 §8.4 y §8.7.1: paramétrico (`.step`), búsqueda de objetivo,
optimizador, barridos anidados, temperatura y curvas derivadas.

* **Valores** de un parámetro (`valores`): lista, lineal (`desde`, `hasta`,
  `paso`), década u octava (`n` puntos por década/octava, como SPICE, con
  los extremos incluidos) o **archivo** (el texto del archivo: números
  separados por comas, espacios o saltos de línea; el dominio no abre
  ficheros).
* **Familia** (`familia`): hasta **3 parámetros**, en producto cartesiano o
  «acoplados» (el i-ésimo valor de cada uno a la vez); para **cualquier**
  análisis de `corre` (OP, DC, AC, TRAN…); cada curva lleva su leyenda
  automática (`R1 = 1000, C1 = 1E-6`) y su propio segundo camino (el del
  análisis). Un parámetro es `REF` (su valor), `REF.campo` (un campo del
  registro cerrado del motor, p. ej. `M1.Kp`, `Q1.Bf`) o `TEMP`.
* **Temperatura** (`TEMP`, en °C): `Vt = k·T/q` en cada diodo y BJT. Con un
  **modelo térmico** (`modelo_t`, 2026-11-12; opcional, para no cambiar lo de
  antes) también, como SPICE, con los valores de las piezas a `tnom`:
  diodo `Is(T) = Is·(T/Tnom)^(XTI/n)·exp((T/Tnom − 1)·EG/(n·Vt(T)))`; BJT
  `Is(T) = Is·(T/Tnom)^XTI·exp((T/Tnom − 1)·EG/Vt(T))` y
  `Bf(T) = Bf·(T/Tnom)^XTB`; resistencia `R(T) = R·(1 + TC1·ΔT + TC2·ΔT²)`.
  Por defecto `tnom = 27 °C`, `xti = 3`, `eg = 1.11 eV` (Si), `xtb = 0`; los
  TC por resistencia (`tc: {"R1": (tc1, tc2)}`).
  Ampliado el 2026-11-12 (antes se rehusaban):
  - BJT `Br(T) = Br·(T/Tnom)^XTB`, como `Bf` (SPICE aplica XTB a los dos);
  - `eg_t = "varshni"`: el gap con la temperatura,
    `EG(T) = 1,16 − 7,02·10⁻⁴·T²/(T + 1108)` eV (los coeficientes de Si que
    usa SPICE3/ngspice para `egfet`), y entonces
    `Is(T) = Is·(T/Tnom)^(XTI/n)·exp((EG(Tnom)/Vt(Tnom) − EG(T)/Vt(T))/n)`
    (con `EG` constante esta fórmula es la de arriba); por defecto
    `"constante"` (el `eg` dado);
  - MOSFET (nivel 1): `Kp(T) = Kp·(T/Tnom)^BEX` (movilidad; `bex = −1,5`
    por defecto, el exponente fijo del nivel 1 de SPICE) y
    `Vto(T) = Vto + TCV·ΔT` sobre la magnitud del umbral (`tcv` en V/°C,
    0 por defecto: el nivel 1 de SPICE lo deriva de φ(T), que aquí no se
    modela; se da explícito);
  - JFET: `Vp(T) = Vp + VPTC·ΔT` (magnitud, V/°C, 0 por defecto) y
    `β(T) = β·1,01^(BETATCE·ΔT)` (BETATCE en %/°C, 0 por defecto; la forma
    de ngspice), con `Idss = β·Vp²`: `Idss(T) = Idss·1,01^(BETATCE·ΔT)·(Vp(T)/Vp)²`.
* **Búsqueda de objetivo** (`busca_objetivo`): «¿qué R1 da 20 dB?» por
  regula falsi con la modificación de Illinois dentro de un intervalo con
  cambio de signo (si no lo hay, se rehúsa: no se adivina) y tolerancia
  relativa en el parámetro.
* **Optimizador** (`optimiza`): minimiza `|m(p) − objetivo|` con límites,
  por sección áurea en cada coordenada (descenso coordenado, en escala log
  si los límites son positivos). Da un **mínimo local** dentro de los
  límites, no un óptimo certificado (§22.2).
* **Curvas derivadas** (§8.4): pendiente (diferencias centrales), `gm`/`ro`
  de un barrido, `Vth` y `Kp` por extrapolación de `√Id(Vgs)` (tangente de
  pendiente máxima), rango lineal (donde la ganancia incremental cae 1 dB
  respecto a su máximo) e intersección con una recta de carga (punto Q).
"""

from __future__ import annotations

import re
from decimal import Context, Decimal
from itertools import product

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota

MAX_PARAMETROS = 3
MAX_COMBINACIONES = 2000
#: k/q (V/K), CODATA 2018 (k = 1,380649e-23 J/K y q = 1,602176634e-19 C exactos).
#: 2026-11-12: a 50 cifras; antes se dividía con el contexto por defecto (28) al
#: importar y Vt(T) quedaba en 28 cifras aunque el resto fuera a 50.
K_SOBRE_Q = Context(prec=50).divide(Decimal("1.380649E-23"),
                                   Decimal("1.602176634E-19"))
CERO_ABSOLUTO = Decimal("273.15")


# ------------------------------------------------------------ valores ----

def valores(spec) -> list:
    if isinstance(spec, (list, tuple)):
        spec = {"modo": "lista", "valores": spec}
    modo = spec.get("modo", "lista")
    if modo == "lista":
        out = [Decimal(str(v)) for v in spec["valores"]]
    elif modo == "lin":
        a, b, h = (Decimal(str(spec[k])) for k in ("desde", "hasta", "paso"))
        if h <= 0 or b < a:
            raise EntradaInvalida("lin: paso > 0 y hasta ≥ desde")
        n = int((b - a) / h)
        out = [a + k * h for k in range(n + 1)]
        if out[-1] < b and (b - out[-1]) > h * Decimal("1e-12"):
            out.append(b)
    elif modo in ("dec", "oct"):
        a, b = Decimal(str(spec["desde"])), Decimal(str(spec["hasta"]))
        n = int(spec["n"])
        if a <= 0 or b < a or n < 1:
            raise EntradaInvalida(f"{modo}: 0 < desde ≤ hasta y n ≥ 1")
        base = Decimal(10) if modo == "dec" else Decimal(2)
        paso = base ** (Decimal(1) / n)
        out, k = [], 0
        while True:
            v = a * paso ** k
            if v > b * (1 + Decimal("1e-12")):
                break
            out.append(v)
            k += 1
    elif modo == "archivo":
        trozos = [t for t in re.split(r"[\s,;]+", str(spec["texto"]).strip()) if t]
        try:
            out = [Decimal(t) for t in trozos]
        except Exception as exc:  # noqa: BLE001 — se rehúsa con el motivo
            raise EntradaInvalida(f"archivo: valor no numérico ({exc})") from exc
    else:
        raise EntradaInvalida(f"modo {modo!r}: lista, lin, dec, oct o archivo")
    if not out:
        raise EntradaInvalida("el parámetro no tiene valores")
    if any(not v.is_finite() for v in out):
        raise EntradaInvalida("valores no finitos")
    return out


# --------------------------------------------------------- aplicar uno ----

#: modelo térmico por defecto (SPICE): °C, adimensional, eV, adimensional
MODELO_T = {"tnom": Decimal(27), "xti": Decimal(3), "eg": Decimal("1.11"), "xtb": Decimal(0),
            "bex": Decimal("-1.5"), "tcv": Decimal(0), "vptc": Decimal(0),
            "betatce": Decimal(0)}
_CLAVES_T = frozenset(MODELO_T) | {"tc", "eg_t"}
#: Varshni para el Si como en SPICE3/ngspice (`egfet`): EG(0) eV, α eV/K, β K
VARSHNI_SI = (Decimal("1.16"), Decimal("7.02E-4"), Decimal(1108))


def eg_varshni(t_k: Decimal) -> Decimal:
    from academic_core.domain.circuits.math.trig import make_context
    ctx = make_context()
    eg0, alfa, beta = VARSHNI_SI
    return ctx.subtract(eg0, ctx.divide(ctx.multiply(alfa, ctx.multiply(t_k, t_k)),
                                        ctx.add(t_k, beta)))


def _modelo_t(m: dict | None) -> dict | None:
    if m is None:
        return None
    sobra = set(m) - _CLAVES_T
    if sobra:
        raise EntradaInvalida(f"modelo_t: claves desconocidas {sorted(sobra)} "
                              f"(son {sorted(_CLAVES_T)})")
    out = {k: Decimal(str(m.get(k, v))) for k, v in MODELO_T.items()}
    if out["tnom"] + CERO_ABSOLUTO <= 0 or out["eg"] <= 0:
        raise EntradaInvalida("modelo_t: tnom por encima del cero absoluto y eg > 0")
    out["eg_t"] = str(m.get("eg_t", "constante"))
    if out["eg_t"] not in ("constante", "varshni"):
        raise EntradaInvalida("modelo_t.eg_t: constante o varshni")
    out["tc"] = {str(r).upper(): tuple(Decimal(str(x)) for x in v)
                 for r, v in (m.get("tc") or {}).items()}
    if any(len(v) != 2 for v in out["tc"].values()):
        raise EntradaInvalida("modelo_t.tc: (tc1, tc2) por resistencia")
    return out


def aplica(circuito: Circuit, parametro: str, valor: Decimal,
           modelo_t: dict | None = None) -> Circuit:
    """Copia con `parametro` (`REF`, `REF.campo` o `TEMP`) a `valor` (unidades base).

    Con `TEMP`, `modelo_t` (ver el docstring del módulo) añade Is(T), Bf(T) y
    R(T); sin él, solo `Vt` (como antes)."""
    from academic_core.domain.circuits.mna.analysis import ParamAddress, substitute
    from academic_core.domain.circuits.units import Quantity, parse_unit
    valor = Decimal(valor)
    if parametro.upper() == "TEMP":
        t_k = valor + CERO_ABSOLUTO
        if t_k <= 0:
            raise EntradaInvalida("TEMP por debajo del cero absoluto")
        vt = Context(prec=50).multiply(K_SOBRE_Q, t_k)  # a 50 cifras, no a 28
        mt = _modelo_t(modelo_t)
        if mt is not None:
            refs = {c.ref.upper(): c.type.upper() for c in circuito.components}
            malas = [r for r in mt["tc"] if refs.get(r) != "R"]
            if malas:
                raise EntradaInvalida(f"modelo_t.tc de piezas que no son R: {malas}")
        out = Circuit(f"{circuito.name}@T={valor}")
        for c in circuito.components:
            t = c.type.upper()
            if t in ("D", "Q") and "Vt" in (c.parameters or {}):
                params = {**c.parameters, "Vt": Quantity(vt, parse_unit("V"))}
                if mt is not None:
                    params.update(_termico(c, mt, t_k, vt))
                out.add(Component(c.ref, c.type, c.value, dict(c.pins), params,
                                  dict(c.metadata or {})))
            elif t in ("M", "J") and mt is not None:
                params = {**c.parameters, **_termico_fet(c, mt, t_k, valor - mt["tnom"])}
                out.add(Component(c.ref, c.type, c.value, dict(c.pins), params,
                                  dict(c.metadata or {})))
            elif t == "R" and mt is not None and c.ref.upper() in mt["tc"]:
                tc1, tc2 = mt["tc"][c.ref.upper()]
                dt = valor - mt["tnom"]
                f = 1 + tc1 * dt + tc2 * dt * dt
                if f <= 0:
                    raise EntradaInvalida(f"{c.ref}: R(T) ≤ 0 a {valor} °C con esos TC")
                out.add(Component(c.ref, c.type, Quantity(c.value.value * f, c.value.unit),
                                  dict(c.pins), dict(c.parameters or {}),
                                  dict(c.metadata or {})))
            else:
                out.add(c)
        return out
    ref, _, campo = parametro.partition(".")
    return substitute(circuito, {ParamAddress(ref, campo or "value"): valor}, dynamic=True)


def _termico(c, mt: dict, t_k: Decimal, vt: Decimal) -> dict:
    """Is(T) (y Bf(T) en el BJT) de SPICE, con los valores de la pieza a tnom."""
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.units import Quantity
    ctx = make_context()
    razon = ctx.divide(t_k, mt["tnom"] + CERO_ABSOLUTO)
    p = c.parameters
    is0 = p["Is"]
    n = p["n"].to_base() if c.type.upper() == "D" else Decimal(1)
    expo = ctx.divide(mt["xti"], n)
    if mt.get("eg_t", "constante") == "varshni":
        tn_k = mt["tnom"] + CERO_ABSOLUTO
        vt_n = ctx.multiply(K_SOBRE_Q, tn_k)
        arg = ctx.divide(ctx.subtract(ctx.divide(eg_varshni(tn_k), vt_n),
                                      ctx.divide(eg_varshni(t_k), vt)), n)
    else:
        arg = ctx.divide(ctx.multiply(ctx.subtract(razon, 1), mt["eg"]), ctx.multiply(n, vt))
    fac = ctx.multiply(ctx.power(razon, expo), ctx.exp(arg))
    out = {"Is": Quantity(ctx.multiply(is0.value, fac), is0.unit)}
    if c.type.upper() == "Q" and mt["xtb"] != 0:
        for campo in ("Bf", "Br"):              # 2026-11-12: Br también (SPICE)
            b = p[campo]
            out[campo] = Quantity(ctx.multiply(b.value, ctx.power(razon, mt["xtb"])), b.unit)
    return out


def _termico_fet(c, mt: dict, t_k: Decimal, dt: Decimal) -> dict:
    """MOSFET: Kp(T) y Vto(T); JFET: Vp(T) e Idss(T) (ver el docstring)."""
    from academic_core.domain.circuits.math.trig import make_context
    from academic_core.domain.circuits.units import Quantity
    ctx = make_context()
    razon = ctx.divide(t_k, mt["tnom"] + CERO_ABSOLUTO)
    p = c.parameters
    if c.type.upper() == "M":
        kp, vto = p["Kp"], p["Vto"]
        vto_t = ctx.add(vto.value, ctx.multiply(mt["tcv"], dt))
        if vto_t <= 0:
            raise EntradaInvalida(f"{c.ref}: Vto(T) ≤ 0 a ΔT = {dt} °C con tcv = {mt['tcv']}")
        return {"Kp": Quantity(ctx.multiply(kp.value, ctx.power(razon, mt["bex"])), kp.unit),
                "Vto": Quantity(vto_t, vto.unit)}
    vp, idss = p["Vp"], p["Idss"]
    vp_t = ctx.add(vp.value, ctx.multiply(mt["vptc"], dt))
    if vp_t <= 0:
        raise EntradaInvalida(f"{c.ref}: Vp(T) ≤ 0 a ΔT = {dt} °C con vptc = {mt['vptc']}")
    fac = ctx.multiply(ctx.power(Decimal("1.01"), ctx.multiply(mt["betatce"], dt)),
                       ctx.power(ctx.divide(vp_t, vp.value), 2))
    return {"Vp": Quantity(vp_t, vp.unit), "Idss": Quantity(ctx.multiply(idss.value, fac),
                                                            idss.unit)}


def _leyenda(asig: dict) -> str:
    return ", ".join(f"{k} = {v}" for k, v in asig.items())


def familia(circuito: Circuit, analisis, pasos: list, combinacion: str = "producto") -> list:
    """Corre `analisis` para cada combinación. `pasos`: [{"parametro", ...valores}]."""
    from academic_core.domain.circuits.circuits.simulacion import corre
    if not 1 <= len(pasos) <= MAX_PARAMETROS:
        raise EntradaInvalida(f"de 1 a {MAX_PARAMETROS} parámetros (hay {len(pasos)})")
    nombres = [p["parametro"] for p in pasos]
    if len(set(n.upper() for n in nombres)) != len(nombres):
        raise EntradaInvalida("un parámetro repetido")
    listas = [valores(p) for p in pasos]
    if combinacion == "producto":
        combos = list(product(*listas))
    elif combinacion == "acoplados":
        if len({len(x) for x in listas}) != 1:
            raise EntradaInvalida("acoplados: todos los parámetros con el mismo número de valores")
        combos = list(zip(*listas))
    else:
        raise EntradaInvalida("combinación: producto o acoplados")
    if len(combos) > MAX_COMBINACIONES:
        raise EntradaInvalida(f"{len(combos)} combinaciones > {MAX_COMBINACIONES}")
    from academic_core.domain.circuits.circuits.sim_control import recorre
    from academic_core.domain.circuits.mna.analysis import circuit_digest

    def una(i):
        c = circuito
        asig = dict(zip(nombres, combos[i]))
        for (nom, v), paso in zip(asig.items(), pasos):
            c = aplica(c, nom, v, paso.get("modelo_t"))
        return (_leyenda(asig), asig, corre(c, analisis))
    # cada combinación es una corrida aparte: reanudable (§8.1/§8.2)
    return recorre("PARAM", (circuit_digest(circuito), analisis.tipo,
                             repr(sorted(analisis.params.items(), key=str)),
                             repr(pasos), combinacion), len(combos), una,
                   "PARAM: combinación")


# --------------------------------------------------- medida de un circuito ----

def extrae(resultado, clave: str) -> Decimal:
    """`V(nodo)` de un OP o una ruta con puntos en `medidas` (p. ej. `metricas.fc`)."""
    m = re.fullmatch(r"V\((.+)\)", clave)
    if m:
        d = dict(resultado.puntos)
        if m.group(1) not in d:
            raise EntradaInvalida(f"sin tensión de {m.group(1)}")
        return Decimal(d[m.group(1)])
    x = resultado.medidas
    for trozo in clave.split("."):
        if not isinstance(x, dict) or trozo not in x:
            raise EntradaInvalida(f"la medida {clave!r} no está en el resultado")
        x = x[trozo]
    try:
        return Decimal(str(x)) if not isinstance(x, Decimal) else x
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"la medida {clave!r} no es un número") from exc


def medidor(analisis, clave: str):
    from academic_core.domain.circuits.circuits.simulacion import corre

    def m(circuito: Circuit) -> Decimal:
        return extrae(corre(circuito, analisis), clave)
    return m


# ---------------------------------------------------- búsqueda de objetivo ----

def busca_objetivo(circuito: Circuit, parametro: str, lo, hi, medida, objetivo,
                   tol: Decimal = Decimal("1e-9"), max_iter: int = 200) -> dict:
    """Valor de `parametro` en [lo, hi] con `medida(circuito) = objetivo`."""
    lo, hi, objetivo = Decimal(str(lo)), Decimal(str(hi)), Decimal(str(objetivo))
    if not lo < hi:
        raise EntradaInvalida("búsqueda: lo < hi")

    from academic_core.domain.circuits.circuits.sim_control import memo, punto

    def g(p):
        # con una memoria activa (`simulacion._objetivo`) reanudar repite la búsqueda
        # y saca de la memoria las evaluaciones ya hechas: mismas entradas, mismo valor
        def calcula():
            punto("OBJETIVO: evaluación")
            return medida(aplica(circuito, parametro, p))
        return memo(lambda: ("g", repr(p)), calcula) - objetivo
    a, b = lo, hi
    fa, fb = g(a), g(b)
    evals = 2
    if fa == 0:
        return {"valor": a, "residuo": fa, "evaluaciones": evals, "metodo": "extremo"}
    if fb == 0:
        return {"valor": b, "residuo": fb, "evaluaciones": evals, "metodo": "extremo"}
    if (fa < 0) == (fb < 0):
        raise EntradaInvalida(f"búsqueda: sin cambio de signo en [{lo}, {hi}] "
                              f"(m − objetivo = {fa} y {fb}); no se adivina")
    lado = 0
    for _ in range(max_iter):
        c = (a * fb - b * fa) / (fb - fa)
        fc = g(c)
        evals += 1
        if fc == 0 or abs(b - a) <= tol * max(abs(a), abs(b)):
            break
        if (fc < 0) == (fb < 0):
            b, fb = c, fc
            if lado == -1:
                fa /= 2
            lado = -1
        else:
            a, fa = c, fc
            if lado == 1:
                fb /= 2
            lado = 1
        if abs(b - a) <= tol * max(abs(a), abs(b)):
            break
    else:
        raise InvarianteRota("búsqueda: no converge en el tope de iteraciones")
    return {"valor": c, "residuo": fc, "evaluaciones": evals,
            "metodo": "regula falsi (Illinois) con cambio de signo",
            "intervalo_final": (a, b)}


# --------------------------------------------------------- optimizador ----

def optimiza(circuito: Circuit, limites: dict, medida, objetivo,
             barridas: int = 3, tol: Decimal = Decimal("1e-7")) -> dict:
    """Mínimo local de |medida − objetivo| con límites, por sección áurea por coordenada."""
    objetivo = Decimal(str(objetivo))
    lim = {k: (Decimal(str(a)), Decimal(str(b))) for k, (a, b) in limites.items()}
    for k, (a, b) in lim.items():
        if not a < b:
            raise EntradaInvalida(f"optimizador: límites de {k} con a < b")
    if not 1 <= len(lim) <= MAX_PARAMETROS:
        raise EntradaInvalida(f"optimizador: de 1 a {MAX_PARAMETROS} parámetros")
    x = {k: ((a * b).sqrt() if a > 0 else (a + b) / 2) for k, (a, b) in lim.items()}
    evals = [0]

    from academic_core.domain.circuits.circuits.sim_control import memo, punto

    def coste(xx):
        def calcula():
            punto("OPTIM: evaluación", evals[0])
            c = circuito
            for k, v in xx.items():
                c = aplica(c, k, v)
            return medida(c)
        evals[0] += 1
        # memoria de `simulacion._optim`: reanudar no repite las evaluaciones hechas
        return abs(memo(lambda: ("coste", repr(sorted(xx.items()))), calcula) - objetivo)
    phi = (Decimal(5).sqrt() - 1) / 2
    for _ in range(barridas):
        for k, (a, b) in lim.items():
            log = a > 0

            def f(u, k=k, log=log):
                return coste({**x, k: u.exp() if log else u})
            la, lb = (a.ln(), b.ln()) if log else (a, b)
            c_, d_ = lb - phi * (lb - la), la + phi * (lb - la)
            fc, fd = f(c_), f(d_)
            while (lb - la) > tol * max(abs(la), abs(lb), Decimal(1)):
                if fc < fd:
                    lb, d_, fd = d_, c_, fc
                    c_ = lb - phi * (lb - la)
                    fc = f(c_)
                else:
                    la, c_, fc = c_, d_, fd
                    d_ = la + phi * (lb - la)
                    fd = f(d_)
            u = (la + lb) / 2
            x[k] = u.exp() if log else u
    return {"valores": x, "coste": coste(x), "evaluaciones": evals[0],
            "aviso": "mínimo local dentro de los límites (sección áurea por coordenada); "
                     "no es un óptimo certificado"}


# ------------------------------------------------------ curvas derivadas ----

def derivada(xs, ys) -> list:
    xs, ys = [Decimal(x) for x in xs], [Decimal(y) for y in ys]
    if len(xs) < 3:
        raise EntradaInvalida("derivada: al menos 3 puntos")
    out = [(xs[0], (ys[1] - ys[0]) / (xs[1] - xs[0]))]
    for i in range(1, len(xs) - 1):
        out.append((xs[i], (ys[i + 1] - ys[i - 1]) / (xs[i + 1] - xs[i - 1])))
    out.append((xs[-1], (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])))
    return out


def vth_extrapolada(vgs, ids) -> dict:
    """Vth y Kp por la tangente de pendiente máxima de √Id(Vgs) (ley cuadrática)."""
    raiz = [Decimal(max(Decimal(0), Decimal(i))).sqrt() for i in ids]
    d = derivada(vgs, raiz)
    k = max(range(1, len(d) - 1), key=lambda i: d[i][1])
    pend = d[k][1]
    if pend <= 0:
        raise EntradaInvalida("Vth: √Id no crece con Vgs")
    x0 = Decimal(vgs[k]) - raiz[k] / pend
    return {"vth": x0, "kp": 2 * pend * pend, "en_vgs": Decimal(vgs[k])}


def rango_lineal(vi, vo, caida_db: Decimal = Decimal(1)) -> dict:
    """Intervalo contiguo alrededor de la ganancia máxima donde |dvo/dvi| no
    cae más de `caida_db` (1 dB por defecto)."""
    g = derivada(vi, vo)
    mods = [abs(x[1]) for x in g]
    k = max(range(len(mods)), key=lambda i: mods[i])
    umbral = mods[k] * Decimal(10) ** (-Decimal(caida_db) / 20)
    i = k
    while i > 0 and mods[i - 1] >= umbral:
        i -= 1
    j = k
    while j < len(mods) - 1 and mods[j + 1] >= umbral:
        j += 1
    return {"desde": g[i][0], "hasta": g[j][0], "ganancia_max": g[k][1], "en": g[k][0]}


def interseccion_recta(xs, ys, vcc, rl) -> list:
    """Cortes de y(x) con la recta de carga y = (vcc − x)/rl (punto Q)."""
    vcc, rl = Decimal(vcc), Decimal(rl)
    out = []
    for i in range(1, len(xs)):
        a = Decimal(ys[i - 1]) - (vcc - Decimal(xs[i - 1])) / rl
        b = Decimal(ys[i]) - (vcc - Decimal(xs[i])) / rl
        if a == 0:
            out.append((Decimal(xs[i - 1]), Decimal(ys[i - 1])))
        elif a * b < 0:
            t = a / (a - b)
            x = Decimal(xs[i - 1]) + t * (Decimal(xs[i]) - Decimal(xs[i - 1]))
            out.append((x, (vcc - x) / rl))
    return out


__all__ = ["valores", "aplica", "familia", "extrae", "medidor", "busca_objetivo",
           "optimiza", "derivada", "vth_extrapolada", "rango_lineal", "interseccion_recta",
           "MAX_PARAMETROS", "K_SOBRE_Q"]
