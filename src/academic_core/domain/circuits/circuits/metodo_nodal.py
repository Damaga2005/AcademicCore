# SPDX-License-Identifier: MIT
"""CI-1 (M-NODAL): tensiones de nodo con KCL explícita y supernudos.

Cada nodo no referencia aporta su KCL; una fuente de tensión entre dos
nodos no referencia funde sus KCL en un supernudo más la restricción
Vp−Vm=Vs. Solo R, V, I: con dependientes u op-amp el método no aplica
(eso es MNA). Se resuelve con el Gauss propio de CI-0, no con el MNA.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac, halla_ref, paso_sistema, resuelve_sistema,
)
from academic_core.domain.circuits.circuits.pasos import Traza


def aplicable(circuito: Circuit, perfil) -> tuple[bool, str]:
    if perfil.dependientes or perfil.opamps or perfil.trafos:
        return (False, "con dependientes, op-amp o trafo las ecuaciones de "
                       "nodos no salen directas; va por MNA")
    if perfil.reactivos or perfil.nolineales:
        return False, "no es lineal DC"
    return True, "KCL directa en cada nodo"


def coste(perfil) -> int:
    return len(perfil.nodos)


def ejecuta(circuito: Circuit, perfil, traza: Traza,
             metodo: str = "NODAL") -> SolucionDC:
    ref = halla_ref(circuito)
    nodos = sorted(perfil.nodos)
    idx = {n: i for i, n in enumerate(nodos)}
    comps = {c.ref.upper(): c for c in circuito.components}
    fijos: dict[str, Fraction] = {}
    # 1. fuentes a referencia fijan directo
    for r in perfil.refs_v:
        c = comps[r]
        p, m = c.pins["+"], c.pins["-"]
        vs = a_fraccion(c.value, c.ref)
        if m == ref:
            fijos[p] = vs
            traza.anade("FORMULATE", metodo, f"{p} fijo por {r}",
                        despues=f"V({p}) = {fmt_frac(vs, 'V')}",
                        motivo="fuente a referencia")
        elif p == ref:
            fijos[m] = -vs
            traza.anade("FORMULATE", metodo, f"{m} fijo por {r}",
                        despues=f"V({m}) = {fmt_frac(-vs, 'V')}",
                        motivo="fuente a referencia")
    # 2. propaga por fuentes entre nodos: un extremo fijo fija el otro
    internas = []
    for r in perfil.refs_v:
        c = comps[r]
        p, m = c.pins["+"], c.pins["-"]
        if p != ref and m != ref:
            internas.append((p, m, a_fraccion(c.value, c.ref), r))
    while True:
        avanzo = False
        for (p, m, vs, r) in internas:
            if p in fijos and m not in fijos:
                fijos[m] = fijos[p] - vs
                avanzo = True
                traza.anade("FORMULATE", metodo, f"{m} fijo por {r}",
                            despues=f"V({m}) = V({p})−{fmt_frac(vs, 'V')}",
                            motivo="restricción con extremo conocido")
            elif m in fijos and p not in fijos:
                fijos[p] = fijos[m] + vs
                avanzo = True
                traza.anade("FORMULATE", metodo, f"{p} fijo por {r}",
                            despues=f"V({p}) = V({m})+{fmt_frac(vs, 'V')}",
                            motivo="restricción con extremo conocido")
        if not avanzo:
            break
    # 3. grupos de libres unidos por fuentes: KCL combinada + restricciones
    libres = [n for n in nodos if n not in fijos]
    padre = {n: n for n in libres}

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for (p, m, _vs, _r) in internas:
        if p in padre and m in padre:
            padre[raiz(p)] = raiz(m)
    grupos: dict[str, list] = {}
    for n in libres:
        grupos.setdefault(raiz(n), []).append(n)
    n = len(nodos)
    # filas dispersas (columna -> coeficiente): Gauss las toma tal cual en vez de
    # recorrer n² ceros (§8.15); la ecuación es la misma
    a: list[dict[int, Fraction]] = [{} for _ in range(n)]
    b = [Fraction(0)] * n
    filas: list[str] = [""] * n
    usadas = [False] * n
    for nudo, valor in fijos.items():
        a[idx[nudo]][idx[nudo]] = Fraction(1)
        b[idx[nudo]] = valor
        usadas[idx[nudo]] = True
    aplazadas = []
    por_red = _por_red(circuito)
    for g, miembros in sorted(grupos.items()):
        # solo las fuentes con los dos extremos libres: un extremo ya fijado por otra
        # fuente (cadena masa → V → nodo → V → …) no está en `padre`
        dentro = [(p, m, vs, r) for (p, m, vs, r) in internas
                  if p in padre and m in padre and raiz(p) == g]
        # KCL combinada en el primer miembro (las V interiores se cancelan;
        # las fijas no entran: su corriente sale a posteriori por KCL)
        terminos, rhs, texto = _kcl_grupo(
            circuito, comps, miembros, nodos, idx, ref, set(fijos), por_red)
        primero = miembros[0]
        fila_kcl = a[idx[primero]]
        for j, v in terminos.items():
            fila_kcl[j] = fila_kcl.get(j, Fraction(0)) + v
        b[idx[primero]] += rhs
        usadas[idx[primero]] = True
        filas[idx[primero]] = f"KCL en {'+'.join(sorted(miembros))}: {texto}"
        resto = [x for x in miembros[1:]]
        for (pa, ma, vs, rr) in dentro:
            if not resto:
                aplazadas.append((pa, ma, vs, rr))
                continue
            fila = resto.pop(0)
            a[idx[fila]][idx[pa]] = Fraction(1)
            a[idx[fila]][idx[ma]] = Fraction(-1)
            b[idx[fila]] = vs
            usadas[idx[fila]] = True
            filas[idx[fila]] = (f"{rr}: V({pa})−V({ma}) = "
                                f"{fmt_frac(vs, 'V')} (supernudo)")
    if not all(usadas):
        faltan = [nodos[i] for i, u in enumerate(usadas) if not u]
        raise _error_interno(f"nodos sin ecuación: {faltan}")
    for i, f in enumerate(filas):
        if f:
            traza.anade("FORMULATE", metodo, f"ecuación {i + 1}",
                        antes=f, motivo="KCL sale del nodo")
    paso_sistema(traza, metodo, "matriz del sistema nodal (G·v = i)",
                 [f"V({nd})" for nd in nodos], a, b,
                 "las ecuaciones anteriores en forma matricial; cada fila es una de ellas")
    x = resuelve_sistema(a, b, "nodos")
    tensiones = {ref: Fraction(0)}
    for i, nudo in enumerate(nodos):
        tensiones[nudo] = x[i]
    for (pa, ma, vs, rr) in aplazadas:
        if tensiones[pa] - tensiones[ma] != vs:
            from academic_core.domain.circuits.mna.errors import (
                InconsistentSystemError,
            )
            raise InconsistentSystemError(
                f"fuentes en conflicto: {rr} exige V({pa})−V({ma}) = "
                f"{fmt_frac(vs, 'V')} pero sale "
                f"{fmt_frac(tensiones[pa] - tensiones[ma], 'V')}")
    traza.anade("SOLVE", metodo, f"{n} tensiones por Gauss exacto",
                motivo="sistema lineal determinado")
    corrientes = _corrientes_rama(circuito, tensiones, traza, metodo)
    return SolucionDC(tensiones=tensiones, corrientes=corrientes,
                      metodo=metodo)


def _por_red(circuito: Circuit) -> dict:
    """Red -> sus componentes (R, I, V), en el orden del circuito y sin repetir.

    2026-11-12 (CI-6 §8.15): `_kcl_grupo` recorría todos los componentes por
    cada nodo (O(nodos·componentes)); con este índice recorre solo los suyos,
    en el mismo orden, así que la ecuación y su texto no cambian."""
    out: dict[str, list] = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            redes = (c.pins["1"], c.pins["2"])
        elif t in ("I", "V"):
            redes = (c.pins["+"], c.pins["-"])
        else:
            continue
        for red in dict.fromkeys(redes):
            out.setdefault(red, []).append(c)
    return out


def _kcl_grupo(circuito: Circuit, comps: dict, miembros: list,
               nodos: list, idx: dict, ref: str, fijos: set,
               por_red: dict | None = None):
    """Suma de KCL (corrientes que SALEN) de los miembros libres.

    Las V interiores se cancelan (no aportan). No puede haber V con un
    extremo fuera del grupo: la propagación habría fijado el libre (si da
    a ref) o unido el grupo (si da a otro libre). Si aparece, es un fallo
    interno, no un circuito raro.
    """
    coef: dict[int, Fraction] = {}
    rhs = Fraction(0)
    partes = []
    if por_red is None:
        por_red = _por_red(circuito)
    for nudo in sorted(miembros):
        for c in por_red.get(nudo, ()):
            t = c.type.upper()
            if t == "R":
                redes = [c.pins["1"], c.pins["2"]]
                if nudo not in redes:
                    continue
                otro = redes[1] if redes[0] == nudo else redes[0]
                g = 1 / a_fraccion(c.value, c.ref)
                # lo que sale hacia el otro: (Vnudo−Votro)·g, sin signo de
                # pin-orden (el pin-orden manda al informar, no en física)
                coef[idx[nudo]] = coef.get(idx[nudo], Fraction(0)) + g
                if otro == ref:
                    partes.append(f"(V({nudo})−0)/{c.ref}")
                elif otro in idx:
                    coef[idx[otro]] = coef.get(idx[otro], Fraction(0)) - g
                    partes.append(f"(V({nudo})−V({otro}))/{c.ref}")
                else:
                    raise _error_interno(f"nodo {otro!r} fuera del perfil")
            elif t == "I":
                redes = [c.pins["+"], c.pins["-"]]
                if nudo not in redes:
                    continue
                im = a_fraccion(c.value, c.ref)
                # Is entra en +: sale del nodo −im si nodo es +
                sale = -im if redes[0] == nudo else im
                rhs -= sale
                # signo explícito sin depender de `f"{Fraction:+}"`, que Python 3.12
                # rechaza (los formatos de `Fraction` son los de coma flotante).
                partes.append(f"{'−' if sale < 0 else '+'} {abs(sale)} A ({c.ref})")
            elif t == "V":
                redes = [c.pins["+"], c.pins["-"]]
                if nudo not in redes:
                    continue
                dentro = [x for x in redes if x in miembros]
                fuera = [x for x in redes if x not in miembros]
                if len(dentro) == 2:
                    continue  # interior: se cancela en la suma
                if fuera == [ref] or set(fuera) <= fijos:
                    raise _error_interno(
                        f"{c.ref} une el grupo con nodo fijo: la propagación "
                        f"debió fijarlo")
                raise _error_interno(
                    f"{c.ref} cuelga del grupo {miembros} hacia {fuera}")
    return coef, rhs, _suma_texto(partes)


def _suma_texto(partes: list) -> str:
    """Los términos de la KCL como suma que sale del nodo: ``a + b − 1/500 A (I1) = 0``.

    2026-11-27 (CI-14): se unían con un espacio y sin «= 0», así que la ecuación de la traza
    se leía «(V(B)−V(A))/R1 (V(B)−0)/R2», sin operadores. Los términos de resistencia no
    llevan signo; los de fuente de corriente lo traen («+ x A» o «− x A»)."""
    if not partes:
        return "0 = 0"
    out = partes[0][2:] if partes[0][:2] in ("+ ", "− ") and partes[0][0] == "+" else partes[0]
    for p in partes[1:]:
        out += f" {p}" if p[:2] in ("+ ", "− ") else f" + {p}"
    return out + " = 0"


def _corrientes_rama(circuito: Circuit, tensiones: dict, traza: Traza,
                     metodo: str) -> dict:
    corrientes = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            a, b = c.pins["1"], c.pins["2"]
            r = a_fraccion(c.value, c.ref)
            corrientes[c.ref.upper()] = (tensiones[a] - tensiones[b]) / r
        elif t == "I":
            corrientes[c.ref.upper()] = -a_fraccion(c.value, c.ref)
    # V por KCL en cualquiera de sus terminales, hasta punto fijo (dos V
    # pueden compartir nodo: la que se despeja por el − libera a la otra)
    pendientes = [c for c in circuito.components if c.type.upper() == "V"]
    while pendientes:
        avanzo = False
        for c in list(pendientes):
            for p in (c.pins["+"], c.pins["-"]):
                sale = Fraction(0)
                completo = True
                for d in circuito.components:
                    if d.ref.upper() == c.ref.upper():
                        continue  # la que se está despejando
                    td = d.type.upper()
                    if td == "R":
                        rd = [d.pins["1"], d.pins["2"]]
                    elif td in ("V", "I"):
                        rd = [d.pins["+"], d.pins["-"]]
                    else:  # pragma: no cover - nodal solo ve R, V, I
                        continue  # no toca este nodo por KCL directa
                    if p not in rd:
                        continue  # no toca este nodo: no bloquea
                    if d.ref.upper() not in corrientes:
                        completo = False
                        break
                    if rd[0] == p:
                        sale += corrientes[d.ref.upper()]
                    else:
                        sale -= corrientes[d.ref.upper()]
                if completo:
                    # por el +: I(+→−) = −sale; por el −: I(+→−) = +sale
                    # (entra por el − lo que sale por el resto)
                    corrientes[c.ref.upper()] = (
                        -sale if p == c.pins["+"] else sale)
                    pendientes.remove(c)
                    avanzo = True
                    break
        if not avanzo:
            raise _error_interno(
                "corrientes de fuente acopladas sin camino KCL: "
                + ", ".join(c.ref for c in pendientes))
    return corrientes


def _error_interno(msg: str):
    from academic_core.domain.circuits.mna.errors import NumericalSolveError
    return NumericalSolveError(f"nodal: {msg}")


__all__ = ["aplicable", "coste", "ejecuta"]
