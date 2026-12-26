# SPDX-License-Identifier: MIT
"""CI-2 (§4.7 + §4.8): transitorio por tramos con N condensadores y bobinas.

El de tres constantes (`transitorio.py`) cubre un almacenador por tramo tras la
reducción serie/paralelo. Lo que no se reduce a uno (un C y un L, dos C separados
por una resistencia, puentes) y la conmutación que redistribuye carga o flujo de
golpe llegan aquí, desde `solve_transitorio`, y se resuelven **por tramo con el
circuito transformado de Laplace** (`laplace_circuito`):

1. el estado al empezar el tramo es el vector de todas las `v_C` y las `i_L`
   (dato, permanente previo o el final del tramo anterior);
2. el MNA en `s` del tramo lleva esas condiciones como fuentes y las fuentes DC
   como escalón (`V₀/s`), que es exacto para `t ≥ t_ini` porque el pasado entero
   cabe en el estado;
3. de las tensiones de nodo en `s` sale cada estado: `v_C(s) = V_a − V_b` e
   `i_L(s) = (V_a − V_b)/(s·L) + i_L(0⁻)/s`;
4. se antitransforma: exacto con la tabla si las raíces lo permiten; si no, por
   la vía numérica de Aberth (50 cifras, **rotulada** `exacto = False`);
5. el estado al final del tramo pasa al siguiente (a 50 cifras, como el `x0`
   del de tres constantes).

La redistribución impulsiva (un C cargado que entra en paralelo con otro) sale
sola: la transformada unilateral usa las condiciones en `0⁻` y la `v_C(0⁺)`
resultante ya es la de después del salto.

**Segundos caminos.** Por tramo, (a) las `V(s)` de los nodos de los almacenadores
contra el MNA exacto en `s` real (`circuito_en_s` + `resolver_dc`, otro motor),
(b) la recombinación exacta de cada descomposición (la numérica trae la suya), y
(c) cuando el motor numérico lo admite, `x(t)` contra `solve_transient` (TR) con
las condiciones como `ic`. Si (c) no es aplicable (lazos de condensadores o
cortes de bobinas dan una matriz singular con `ic`) se registra en la traza; si
se aplica y no coincide, no se muestra nada.

**Fuera.** Fuentes no DC, diodos, acoplos y el transformador ideal (el
transformado cubre R, L, C, V, I, las dependientes E/G/H/F y el op-amp ideal O);
los topes del MNA en `s` (L7); una bobina con corriente que desaparece del
circuito (interrumpirla exige una tensión infinita).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, con_precision,
)
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.metodo_comun import a_fraccion
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import Quantity, parse_unit

_CERO = Fraction(0)


def almacenadores(circuito: Circuit) -> dict:
    """`ref → (tipo, valor, (pin1, pin2))` de cada C y L del circuito."""
    out = {}
    for c in circuito.components:
        t = c.type.upper()
        if t in ("C", "L"):
            out[c.ref.upper()] = (t, a_fraccion(c.value, c.ref),
                                  (c.pins["1"], c.pins["2"]))
    return out


def permanente_de_todos(circuito: Circuit, traza: Traza) -> dict:
    """Régimen DC de cada almacenador: C abierto (`v_C`), L en corto (`i_L`).

    Un solo DC sellado: los C se quitan (sus nodos siguen) y cada L se cambia por
    una fuente de 0 V con + en el pin 1, cuya corriente +→− es la de 1 a 2. Si un
    nodo queda flotando (dos C en serie sin otra rama) la tensión de cada uno en DC
    depende de la historia: el DC no la fija y se rehúsa en voz alta.
    """
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    alm = almacenadores(circuito)
    if not alm:
        raise EntradaInvalida("el circuito previo no tiene C ni L")
    dc = Circuit(f"{circuito.name}-permanente")
    usados = {c.ref.upper() for c in circuito.components}
    sustituta = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            continue
        if t == "L":
            k = 9200
            while f"V{k}" in usados:
                k += 1
            usados.add(f"V{k}")
            sustituta[c.ref.upper()] = f"V{k}"
            dc.add(Component(f"V{k}", "V", Quantity(Decimal(0), parse_unit("V")),
                             {"+": c.pins["1"], "-": c.pins["2"]}))
        else:
            dc.add(c)
    dc.nets.update(circuito.nets)
    try:
        inf = resolver_dc(dc)
    except Exception as exc:  # el motivo va en el mensaje
        raise UnsupportedElementError(
            f"el permanente previo no fija el estado de cada almacenador "
            f"({exc}); da las condiciones iniciales con EstadoInicial('valores')"
        ) from exc
    v = inf.solucion.tensiones
    out = {}
    for ref, (t, _valor, (a, b)) in alm.items():
        if t == "C":
            if a not in v or b not in v:
                raise UnsupportedElementError(
                    f"{ref}: un borne queda flotando con los C abiertos; su "
                    f"tensión en DC depende de la historia")
            out[ref] = Fraction(v[a]) - Fraction(v[b])
        else:
            out[ref] = Fraction(inf.solucion.corrientes[sustituta[ref]])
    traza.anade("SOLVE", "ORDEN_N", "permanente previo de todos los almacenadores",
                antes="C abiertos, L en corto",
                despues="; ".join(f"{r}(0⁻) = {x}" for r, x in sorted(out.items())),
                motivo="en DC no circula corriente por un C ni cae tensión en un L")
    return out


def solucion_permanente(circuito: Circuit):
    """2026-11-29: el régimen DC de un circuito con C y L (C abiertos, L en cortocircuito), con
    todas sus tensiones de nodo y corrientes (de las L, por su fuente de 0 V sustituta, que se
    devuelve con la ref de la bobina)."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    dc = Circuit(f"{circuito.name}-permanente")
    usados = {c.ref.upper() for c in circuito.components}
    sust = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "C":
            continue
        if t == "L":
            k = 9200
            while f"V{k}" in usados:
                k += 1
            usados.add(f"V{k}")
            sust[f"V{k}"] = c.ref
            dc.add(Component(f"V{k}", "V", Quantity(Decimal(0), parse_unit("V")),
                             {"+": c.pins["1"], "-": c.pins["2"]}))
        else:
            dc.add(c)
    dc.nets.update(circuito.nets)
    sol = resolver_dc(dc).solucion
    for v, l_ in sust.items():
        sol.corrientes[l_] = sol.corrientes.pop(v)
    return sol


def _estados_en_s(circuito: Circuit, iniciales: dict, refs) -> tuple:
    """`X(s)` de cada almacenador pedido y las `V(s)` de los nodos usados."""
    _nodos, _f, matriz, rhs, indice, ref = LC._mna_en_s(circuito, iniciales, True)
    alm = almacenadores(circuito)
    vs: dict = {}

    def v_de(n):
        if n == ref:
            return LC.Racional.const(0)
        if n not in vs:
            vs[n] = LC._resuelve_nudo(matriz, rhs, indice[n])
        return vs[n]

    out = {}
    for r in refs:
        t, valor, (a, b) = alm[r]
        dv = v_de(a) - v_de(b)
        if t == "C":
            out[r] = dv
        else:
            y = LC.Racional(*LC._normaliza((Fraction(1),), (valor, _CERO)))
            out[r] = dv * y + LC.Racional.en_s(iniciales.get(r, _CERO))
    return out, vs


def _contrasta_en_s(circuito: Circuit, vs: dict, iniciales: dict) -> str:
    """Las `V(s)` contra el MNA exacto en `s` real (otro motor)."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    vistos = 0
    for s in LC.PUNTOS_S:
        try:
            objetivo = {n: v.evalua(s) for n, v in vs.items()}
        except ZeroDivisionError:
            continue
        sol = resolver_dc(LC.circuito_en_s(circuito, s, iniciales, True)
                          ).solucion.tensiones
        for n, x in objetivo.items():
            dado = Fraction(sol.get(n, _CERO))
            if not LC._coincide(x, dado):
                raise InvarianteRota(
                    f"V({n}, s={s}) = {float(x):g} no coincide con el MNA exacto "
                    f"en s real ({float(dado):g}): el tramo no se muestra")
        vistos += 1
    if vistos == 0:
        raise InvarianteRota("ningún punto de s real comparable: sin segundo camino")
    return f"V(s) de {len(vs)} nodo(s) = MNA exacto en {vistos} punto(s) reales de s"


def _antitransforma(x: LC.Racional, traza: Traza, que: str) -> tuple:
    """`(terminos, exacto, formula, polos_numericos)` de `X(s)`."""
    if x.cero:
        return (), True, "0", ()
    try:
        # sin impulsos ni suma sobre raíces: aquí lo que no sale con raíces en
        # forma cerrada va al camino numérico de abajo (una resolución por trozo)
        terminos = tuple(L.fracciones_parciales(x.num, x.den, traza, impulsos=False,
                                                raices=False)[0])
    except EntradaInvalida as exc_exacto:
        from academic_core.domain.circuits.circuits.laplace_numerico import (
            antitransformada_numerica,
        )
        try:
            resp = antitransformada_numerica(x.num, x.den)
        except (EntradaInvalida, InvarianteRota) as exc:
            raise UnsupportedElementError(
                f"{que}: ni exacto ({exc_exacto}) ni numérico ({exc})") from exc
        traza.anade("ASSUME", "ORDEN_N", f"{que}: antitransformada NUMÉRICA",
                    antes=f"el camino exacto rehúsa: {exc_exacto}",
                    despues=resp.texto(),
                    motivo="raíces por Aberth a 50 cifras; rotulada como no exacta")
        return (LC._TerminoNumerico(resp),), False, resp.texto(), tuple(resp.polos)
    ok, txt = LC._comprueba_recombina(x, terminos, traza)
    if not ok:
        raise InvarianteRota(f"{que}: {txt}")
    return terminos, True, LC._junta_formulas(terminos), ()


def _dec(x: Fraction) -> Decimal:
    with con_precision():
        return Decimal(x.numerator) / Decimal(x.denominator)


def _ritmos(polos) -> list:
    """``[(|Re p|, |Im p|, decae)]`` de los polos no nulos. Aberth deja en el polo de una entrada
    constante (s = 0) y en la parte imaginaria de uno real un resto del orden de su precisión, que
    no es ni un modo lentísimo ni una oscilación: por debajo de 10⁻¹⁵ del mayor polo es cero."""
    if not polos:
        return []
    chico = max(abs(p.re) + abs(p.im) for p in polos) * Decimal("1e-15")
    limpio = [(p.re if abs(p.re) > chico else Decimal(0), abs(p.im) if abs(p.im) > chico else Decimal(0))
              for p in polos]
    return [(abs(r), i, r < 0) for r, i in limpio if r or i]


def _ritmo_lento(x: LC.Racional, polos_numericos) -> Decimal | None:
    """`1/min|Re p|` de los polos que decaen: la escala del tramo infinito."""
    from academic_core.domain.circuits.circuits.laplace_numerico import _aberth
    polos = polos_numericos
    if not polos:
        try:
            polos = _aberth(x.den) if len(x.den) > 1 else ()
        except Exception:  # noqa: BLE001 - sin escala, sin contraste numérico
            return None
    res = [r for r, _i, decae in _ritmos(polos) if decae]
    return (1 / min(res)) if res else None


def solve_transitorio_orden_n(tramos: list, ref: str, estado, traza: Traza,
                              reduccion: str | None = None):
    """Tramo a tramo por Laplace con el vector de estado completo."""
    from academic_core.domain.circuits.circuits.transitorio import (
        SolucionTransitorio, TramoResuelto, _verifica_pieza,
    )
    ref = ref.upper()
    por_tramo = [almacenadores(t.circuito) for t in tramos]
    todos: dict = {}
    for k, alm in enumerate(por_tramo):
        for r, (t, valor, _p) in alm.items():
            if r in todos and todos[r] != (t, valor):
                raise EntradaInvalida(
                    f"{r} cambia de tipo o de valor en el tramo {k}: cada "
                    f"almacenador conserva su estado, la red es lo que cambia")
            todos[r] = (t, valor)
    for k, alm in enumerate(por_tramo):
        if ref not in alm:
            raise EntradaInvalida(f"{ref} no está en el tramo {k}")
    tipo = todos[ref][0]
    traza.anade("CLASSIFY", "ORDEN_N",
                f"{len(todos)} almacenadores: {', '.join(sorted(todos))}",
                motivo="no se reducen a uno por serie/paralelo (o el grupo cambia "
                       "entre tramos): se resuelve por tramos con Laplace y el "
                       "vector de estado completo")
    # estado inicial de todos
    if estado.kind == "valores":
        faltan = sorted(set(todos) - {str(r).upper() for r in estado.valores})
        if faltan:
            raise EntradaInvalida(
                f"faltan condiciones iniciales de {', '.join(faltan)}: con "
                f"varios almacenadores se dan todas (no se supone reposo)")
        x = {str(r).upper(): Fraction(v) for r, v in estado.valores.items()}
        traza.anade("ASSUME", "ORDEN_N", "estado inicial (dato)",
                    despues="; ".join(f"{r}(0⁻) = {v}" for r, v in sorted(x.items())),
                    motivo="condiciones iniciales del enunciado")
    elif estado.kind == "permanente":
        x = permanente_de_todos(estado.circuito_previo, traza)
        faltan = sorted(set(todos) - set(x))
        if faltan:
            raise EntradaInvalida(
                f"{', '.join(faltan)} no está(n) en el circuito previo: sin "
                f"condición inicial")
    else:
        raise EntradaInvalida(
            f"con {len(todos)} almacenadores la condición inicial de {ref} sola no "
            f"basta: usa EstadoInicial('valores', valores={{ref: valor, ...}}) o "
            f"'permanente'")
    resueltos = []
    for k, tramo in enumerate(tramos):
        alm = por_tramo[k]
        for r, v in list(x.items()):
            if r not in alm and todos.get(r, ("",))[0] == "L" and v != 0:
                raise EntradaInvalida(
                    f"{r} sale del circuito en el tramo {k} con i = {v} A: cortar "
                    f"la corriente de una bobina exige una tensión infinita")
        iniciales = {r: x[r] for r in alm}
        refs = [ref] if tramo.t_fin is None else sorted(alm)
        try:
            xs, vs = _estados_en_s(tramo.circuito, iniciales, refs)
        except UnsupportedElementError as exc:
            raise UnsupportedElementError(
                f"tramo {k}, orden N por Laplace: {exc}") from exc
        texto_s = _contrasta_en_s(tramo.circuito, vs, iniciales)
        traza.anade("VERIFY", "ORDEN_N", f"tramo {k}: segundo camino en s",
                    despues=texto_s,
                    motivo="en s real el transformado es resistivo y lo resuelve "
                           "el DC exacto, sin fracciones parciales")
        resp = {}
        for r in refs:
            resp[r] = _antitransforma(xs[r], traza, f"tramo {k}, {r}")
        terminos, exacto, formula, polos_n = resp[ref]
        try:
            xinf = L.valor_final(xs[ref].num, xs[ref].den) if not xs[ref].cero else _CERO
        except EntradaInvalida:
            xinf = None
        evalua = _suma(terminos)
        with con_precision():
            x0 = evalua(Decimal(0))
        traza.anade("SOLVE", "ORDEN_N", f"tramo {k}: {ref}(t − {tramo.t_ini})",
                    antes=f"X(s) = {xs[ref].texto()}", despues=formula,
                    motivo="fracciones parciales y tabla" if exacto else
                           "Aberth a 50 cifras (no exacto)")
        resueltos.append(TramoResuelto(
            tramo.t_ini, tramo.t_fin, None, None, x0, xinf,
            f"x(t) = {formula}, t medido desde {tramo.t_ini}",
            terminos=terminos, exacto=exacto,
            iniciales=dict(iniciales)))
        _contraste_numerico(tramo, ref, tipo, iniciales, evalua, xs[ref],
                            polos_n, traza, k, _verifica_pieza)
        if tramo.t_fin is not None:
            dt = tramo.t_fin - tramo.t_ini
            for r in refs:
                with con_precision():
                    x[r] = Fraction(_suma(resp[r][0])(_dec(dt)))
    return SolucionTransitorio(ref, tipo, "V" if tipo == "C" else "A", resueltos,
                               reduccion, True, almacenadores=len(todos))


def _suma(terminos):
    def f(dt) -> Decimal:
        with con_precision():
            return sum((t.evalua(dt) for t in terminos), Decimal(0))
    return f


def _ventanas(x_s, polos_numericos, dur: Decimal) -> list:
    """``[(método, duración, pasos, desde)]`` para comparar cuando los polos están muy separados.

    La primera ventana cubre el modo más rápido (o cuatro ciclos de la oscilación más rápida, a 400
    pasos por ciclo). Las demás se alargan de diez en diez hasta el final con BDF2, que no arrastra
    el rizado del trapecio, y se comparan desde el 5 % (lo anterior lo cubre la ventana previa). Si
    una oscilación sigue viva, no se alarga más: los primeros ciclos ya llevan su frecuencia y su
    amortiguamiento, y el contraste exacto en ``s`` cubre el resto.
    """
    from academic_core.domain.circuits.circuits.laplace_numerico import _aberth
    ritmo = [(r, i) for r, i, _d in _ritmos(polos_numericos or _aberth(x_s.den))]
    if not ritmo:
        return []
    w = max(i for _r, i in ritmo)
    corta, pasos = 8 / max(r + i for r, i in ritmo), 400
    if w > 0:
        corta, pasos = max(corta, Decimal("25.13274") / w), 1600
    if corta >= dur:
        return [("TR", dur, pasos, Decimal(0))]
    out = [("TR", corta, pasos, Decimal(0))]
    largo = corta
    while largo < dur:
        largo = min(largo * 10, dur)
        desde = largo / 20                    # 20 pasos para que se apague lo que el paso no sigue
        if any(i * largo / 400 > Decimal("0.05") and r * desde < 10 for r, i in ritmo):
            break                             # queda una oscilación que este paso no resuelve
        out.append(("BDF2", largo, 400, desde))
    return out


def _contraste_numerico(tramo, ref, tipo, iniciales, evalua, x_s, polos_n,
                        traza, k, verifica_pieza) -> None:
    """`x(t)` contra `solve_transient` con todas las `ic`, si el motor lo admite."""
    escala = None
    if tramo.t_fin is None:
        escala = _ritmo_lento(x_s, polos_n)
        if escala is None:
            traza.anade("VERIFY", "ORDEN_N", f"tramo {k}: sin contraste numérico",
                        motivo="tramo infinito sin polos que decaigan: no hay "
                               "una duración natural que simular")
            return
    ics = {r: _dec(v) for r, v in iniciales.items()}
    ini = tramo.t_ini

    def en_absoluto(t):
        with con_precision():
            return evalua(Decimal(t) - _dec(Fraction(ini)) if not isinstance(t, Decimal)
                          else t - _dec(Fraction(ini)))

    hecho = verifica_pieza(tramo.circuito, ref, tipo,
                           list(almacenadores(tramo.circuito)[ref][2]),
                           tramo.t_ini, tramo.t_fin, ics[ref],
                           escala, en_absoluto, traza, f"tramo {k}",
                           ics=ics, tolera_fallo=True,
                           ventanas=lambda dur: _ventanas(x_s, polos_n, dur))
    if not hecho:
        traza.anade("VERIFY", "ORDEN_N", f"tramo {k}: sin contraste numérico",
                    motivo="solve_transient no arranca con estas ic (lazo de "
                           "condensadores o corte de bobinas: matriz singular); "
                           "queda el contraste en s")
