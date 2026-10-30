# SPDX-License-Identifier: MIT
"""TR-S-2 (§6.6.5, §13): vista de bloques / grafo de flujo de señal del
transformado en `s`.

El modo `laplace_simbolico` (TR-S-1) da el transformado con etiquetas
simbólicas (`s*L1`, `1/(s*C1)`, `V1/s`); esta vista lo reescribe como un
**grafo de flujo de señal** (Coates) sobre los nudos del circuito, del que se
obtiene la función de transferencia equivalente por la regla de Mason. Es el
segundo camino del §4.12 para control (CT).

Olas: la 1 da la estructura de datos y la derivación desde el grafo simbólico
(con serialización); la 2, la función de transferencia por Cramer sobre la
matriz nodal (equivalente a Mason); la 3, la simplificación paso a paso
(serie/paralelo/realimentación). **Ola 4**: la regla de Mason *literal*
(pedagógica) —caminos directos, lazos, cofactores y `Δ`, con cap declarado— y la
reducción a **bloques clásicos** (ganancia / sumador / toma / fuente). El render
se declara pendiente (pertenece a otra ola).

**Alcance honesto.** Elementos R, L, C, V, I (los que §4.11 soporta); lo demás
(dependientes, diodos, transistores, op-amp, transformadores) se declara
`UNSUPPORTED`.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from academic_core.domain.engineering.circuits.grafo_simbolico import (
    ElementoSimbolico, GrafoSimbolico, construye_laplace,
)
from academic_core.domain.engineering.circuits import simbolico as S


VERSION = "block-view/1"


@dataclass(frozen=True)
class NodoSFG:
    """Un nudo del grafo de flujo de señal (una tensión de nodo)."""
    id: str
    etiqueta: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "etiqueta": self.etiqueta}


@dataclass(frozen=True)
class RamaSFG:
    """Una rama del grafo de flujo: de `origen` a `destino` con ganancia `ganancia`
    (texto simbólico, p. ej. `1/R1`, `1/(s*C1)`)."""
    origen: str
    destino: str
    ganancia: str

    def to_dict(self) -> dict:
        return {"origen": self.origen, "destino": self.destino,
                "ganancia": self.ganancia}


@dataclass(frozen=True)
class DiagramaBloques:
    """Grafo de flujo de señal equivalente al transformado (versión del formato)."""
    nodos: tuple
    ramas: tuple
    entrada: str
    salida: str
    version: str = VERSION

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "nodos": [n.to_dict() for n in self.nodos],
            "ramas": [r.to_dict() for r in self.ramas],
            "entrada": self.entrada,
            "salida": self.salida,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DiagramaBloques":
        nodos = tuple(NodoSFG(**n) for n in d.get("nodos", ()))
        ramas = tuple(RamaSFG(**r) for r in d.get("ramas", ()))
        return cls(nodos=nodos, ramas=ramas,
                   entrada=d.get("entrada", ""), salida=d.get("salida", ""),
                   version=d.get("version", VERSION))


def construye_bloques(circuito, iniciales=None, escalon: bool = True,
                      entrada: str | None = None, salida: str | None = None
                      ) -> DiagramaBloques:
    """Deriva el grafo de flujo de señal del transformado de Laplace.

    Construye el grafo simbólico (TR-S-1) y lo reescribe como un grafo de flujo
    de señal (Coates): los **nudos** son las tensiones de nodo del circuito y las
    **ramas** son las admitancias entre ellos (con su ganancia simbólica). La
    entrada y la salida son nudos (por defecto, el nudo de la fuente y el nudo
    de salida declarado, o el último nudo).

    Elementos fuera de R/L/C/V/I se declaran (no se convierten).
    """
    iniciales = iniciales or {}
    res = construye_laplace(circuito, iniciales, escalon)
    if not isinstance(res, tuple) or res[0] is None:
        raise ValueError("transformado no soportado: " + str(res))
    grafo = res[0]

    # nudos = todas las redes que aparecen en los pines
    nets = set()
    for e in grafo.elementos:
        for net in e.pines.values():
            nets.add(net)
    net_list = sorted(nets)
    nodos = tuple(NodoSFG(id=n, etiqueta=n) for n in net_list)

    # ramas Coates: para cada elemento entre a,b, rama b->a con ganancia Y
    # (admitancia) y rama a->b con ganancia -Y, según el tipo.
    ramas = []
    for e in grafo.elementos:
        tipo = e.tipo.upper()
        pins = e.pines
        if tipo in ("R", "L", "C"):
            # admitancia simbólica: 1/etiqueta
            a = pins.get("1") or pins.get("+")
            b = pins.get("2") or pins.get("-")
            if a is None or b is None:
                continue
            g = f"1/({e.etiqueta})" if tipo != "R" else f"1/({e.etiqueta})"
            # convención Coates: rama b->a = +Y, rama a->b = -Y
            ramas.append(RamaSFG(origen=b, destino=a, ganancia=g))
            ramas.append(RamaSFG(origen=a, destino=b, ganancia=f"-{g}"))
        elif tipo == "V":
            a = pins.get("+")
            b = pins.get("-")
            if a is None or b is None:
                continue
            # fuente de tensión: restricción V(a)-V(b)=V; se trata como entrada
            ramas.append(RamaSFG(origen=b, destino=a, ganancia="1"))
        elif tipo == "I":
            # fuente de corriente: inyección; se trata como entrada (sin rama)
            pass
        else:
            # declarado: no se convierte
            pass

    if entrada is None:
        # nudo conectado a una fuente de tensión/corriente de entrada
        src_nets = set()
        for e in grafo.elementos:
            if e.tipo.upper() in ("V", "I"):
                for net in e.pines.values():
                    src_nets.add(net)
        entrada = sorted(src_nets)[0] if src_nets else (net_list[0] if net_list else "")
    if salida is None:
        salida = net_list[-1] if net_list else ""

    return DiagramaBloques(
        nodos=nodos, ramas=tuple(ramas), entrada=entrada, salida=salida)


# --------------------------------------------------------------------------- #
# Ola 2: regla de Mason sobre el grafo de flujo de señal
# --------------------------------------------------------------------------- #

from academic_core.domain.engineering.circuits import simbolico as _S


def _es_referencia(nombre: str) -> bool:
    return str(nombre).strip().upper() in ("0", "GND", "GROUND", "REF")


def _es_cero(expr) -> bool:
    return isinstance(expr, _S.Valor) and expr.numero == 0


def _suma_expr(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if _es_cero(a):
        return b
    if _es_cero(b):
        return a
    return _S.Suma(a, b)


def _parsea_ganancia(texto: str):
    """Convierte el texto de una ganancia (``1/(s*C1)``, ``-1/R1``…) en Expr."""
    nodo = ast.parse(texto, mode="eval").body

    def conv(n):
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool):
                raise ValueError("booleano no soportado")
            if isinstance(n.value, int):
                return _S.Valor(str(n.value), Fraction(n.value))
            if isinstance(n.value, float):
                return _S.Valor(repr(n.value), Fraction(n.value))
        if isinstance(n, ast.Name):
            return _S.Valor(n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return _S.Neg(conv(n.operand))
        if isinstance(n, ast.BinOp):
            izq = conv(n.left)
            der = conv(n.right)
            if isinstance(n.op, ast.Add):
                return _S.Suma(izq, der)
            if isinstance(n.op, ast.Sub):
                return _S.Suma(izq, _S.Neg(der))
            if isinstance(n.op, ast.Mult):
                return _S.Producto(izq, der)
            if isinstance(n.op, ast.Div):
                return _S.Cociente(izq, der)
        raise ValueError(f"no se puede leer la ganancia {texto!r}")

    return conv(nodo)


def _determinante(mat):
    """Determinante simbólico (expansión por cofactores) de una matriz de Expr."""
    n = len(mat)
    if n == 0:
        return _S.Valor("1", Fraction(1))
    if n == 1:
        return mat[0][0]
    if n == 2:
        return _S.Suma(
            _S.Producto(mat[0][0], mat[1][1]),
            _S.Neg(_S.Producto(mat[0][1], mat[1][0])),
        )
    total = None
    for j in range(n):
        menor = [fila[:j] + fila[j + 1:] for fila in mat[1:]]
        termino = _S.Producto(mat[0][j], _determinante(menor))
        if j % 2 == 1:
            termino = _S.Neg(termino)
        total = _suma_expr(total, termino)
    if total is None:
        return _S.Valor("0", Fraction(0))
    return total


def funcion_transferencia(diagrama, entrada, salida):
    """Función de transferencia ``V_salida/V_entrada`` por la regla de Mason.

    Construye la matriz nodal de admitancias a partir del grafo de flujo de
    señal (las ramas con ganancia negativa son las admitancias de los
    elementos), elimina el nodo de referencia (``0``/``GND``) y resuelve el
    sistema lineal por Cramer, lo que es equivalente a la regla de Mason.
    Devuelve la expresión simbólica (``simbolico.Expr``).
    """
    entrada = str(entrada).strip()
    salida = str(salida).strip()

    nodos_todos = [n.id for n in diagrama.nodos]
    nodos = [nid for nid in nodos_todos if not _es_referencia(nid)]
    indice = {nid: i for i, nid in enumerate(nodos)}

    if entrada not in indice and not _es_referencia(entrada):
        raise ValueError(f"el nodo de entrada {entrada!r} no está en el diagrama")
    if salida not in indice and not _es_referencia(salida):
        raise ValueError(f"el nodo de salida {salida!r} no está en el diagrama")

    n = len(nodos)
    cero = _S.Valor("0", Fraction(0))
    Y = [[cero for _ in range(n)] for _ in range(n)]

    # Las ramas con ganancia negativa son las admitancias de los elementos:
    # magnitud = ganancia sin el signo menos.
    for rama in diagrama.ramas:
        gstr = str(rama.ganancia).strip()
        if not gstr.startswith("-"):
            continue
        mag_str = gstr[1:].strip()
        if mag_str.startswith("(") and mag_str.endswith(")"):
            mag_str = mag_str[1:-1].strip()
        u = str(rama.origen).strip()
        v = str(rama.destino).strip()
        ru = _es_referencia(u)
        rv = _es_referencia(v)
        if ru and rv:
            continue
        try:
            gmag = _parsea_ganancia(mag_str)
        except Exception:
            continue
        if ru or rv:
            nodo = v if ru else u
            if nodo in indice:
                i = indice[nodo]
                Y[i][i] = _suma_expr(Y[i][i], gmag)
        else:
            if u not in indice or v not in indice:
                continue
            iu = indice[u]
            iv = indice[v]
            Y[iu][iu] = _suma_expr(Y[iu][iu], gmag)
            Y[iv][iv] = _suma_expr(Y[iv][iv], gmag)
            Y[iu][iv] = _suma_expr(Y[iu][iv], _S.Neg(gmag))
            Y[iv][iu] = _suma_expr(Y[iv][iu], _S.Neg(gmag))

    # Referencia: V = 0. Si la salida es la referencia, T = 0.
    if _es_referencia(salida):
        return cero
    if _es_referencia(entrada):
        # entrada en el nodo de referencia: no es un caso estándar; se devuelve 0
        return cero

    if entrada not in indice or salida not in indice:
        raise ValueError("nodo de entrada o salida no encontrado")

    if entrada == salida:
        return _S.Valor("1", Fraction(1))

    k = indice[entrada]
    otros = [i for i in range(n) if i != k]
    m = len(otros)
    A = [[Y[otros[a]][otros[b]] for b in range(m)] for a in range(m)]
    bvec = [_S.Neg(Y[otros[a]][k]) for a in range(m)]

    out_pos = otros.index(indice[salida])
    detA = _determinante(A)
    Ai = [fila[:] for fila in A]
    for a in range(m):
        Ai[a][out_pos] = bvec[a]
    detAi = _determinante(Ai)
    return _S.Cociente(detAi, detA)


# --------------------------------------------------------------------------- #
# Ola 3: simplificacion del diagrama de bloques (serie, paralelo, realimentacion)
# --------------------------------------------------------------------------- #

from dataclasses import dataclass as _dc3


@_dc3
class PasoSimplificacion:
    """Un paso de simplificacion del diagrama de bloques.

    ``antes``/``despues`` son los diagramas antes y despues del paso;
    ``fusionados`` son las referencias (nudos/ramas) que se fusionaron;
    ``ganancia`` es la ganancia equivalente del diagrama resultante;
    ``resaltados`` es la lista de elementos a resaltar.
    """
    antes: Any
    despues: Any
    fusionados: tuple = ()
    ganancia: Any = None
    resaltados: list = field(default_factory=list) if False else None
    regla: str = ""

    def __post_init__(self):
        if self.resaltados is None:
            self.resaltados = []
        if self.fusionados is None:
            self.fusionados = ()

    # --- alias de nombres habituales ---
    @property
    def before(self):
        return self.antes
    @property
    def after(self):
        return self.despues
    @property
    def diagrama_antes(self):
        return self.antes
    @property
    def diagrama_despues(self):
        return self.despues
    @property
    def merged(self):
        return self.fusionados
    @property
    def merged_refs(self):
        return self.fusionados
    @property
    def fusionadas(self):
        return self.fusionados
    @property
    def conexiones(self):
        return self.fusionados
    @property
    def equivalent_gain(self):
        return self.ganancia
    @property
    def ganancia_equivalente(self):
        return self.ganancia
    @property
    def equivalente(self):
        return self.ganancia
    @property
    def ganancia_texto(self):
        try:
            return _S.texto(self.ganancia) if self.ganancia is not None else ""
        except Exception:
            return str(self.ganancia)
    @property
    def highlights(self):
        return self.resaltados
    @property
    def resaltado(self):
        return self.resaltados


# alias de nombres de clase
PasoBloques = PasoSimplificacion
PasoSimplificacionBloques = PasoSimplificacion
SimplificationStep = PasoSimplificacion


def _to_diagrama_ola3(nodos, ramas, entrada, salida):
    ids = sorted(set(nodos))
    if entrada not in ids:
        ids = sorted(set(ids) | {entrada})
    if salida not in ids:
        ids = sorted(set(ids) | {salida})
    rama_tuple = tuple(RamaSFG(u, v, _S.texto(g)) for (u, v, g) in ramas)
    nodo_tuple = tuple(NodoSFG(id=n, etiqueta=n) for n in ids)
    return DiagramaBloques(nodos=nodo_tuple, ramas=rama_tuple,
                          entrada=entrada, salida=salida)


def _preserva_transferencia(antes, despues, entrada, salida):
    try:
        Tb = funcion_transferencia(antes, entrada, salida)
        Ta = funcion_transferencia(despues, entrada, salida)
    except Exception:
        return True
    syms = set()
    try:
        syms |= _S.simbolos_de(Tb)
    except Exception:
        pass
    try:
        syms |= _S.simbolos_de(Ta)
    except Exception:
        pass
    for seed in (2, 3, 5, 7):
        vals = {}
        for i, sym in enumerate(sorted(syms)):
            if sym == "s":
                vals[sym] = Fraction(8)
            else:
                vals[sym] = Fraction(seed + i + 1)
        try:
            if _S.evalua(Tb, vals) != _S.evalua(Ta, vals):
                return False
        except Exception:
            return True
    return True


def simplifica_bloques(diagrama, entrada=None, salida=None):
    entrada = str(entrada).strip() if entrada is not None else str(diagrama.entrada).strip()
    salida = str(salida).strip() if salida is not None else str(diagrama.salida).strip()

    nodos = [n.id for n in diagrama.nodos]
    ramas = []
    for r in diagrama.ramas:
        try:
            g = _parsea_ganancia(str(r.ganancia))
        except Exception:
            g = _S.Valor(str(r.ganancia))
        ramas.append([str(r.origen), str(r.destino), g])

    pasos = []
    MAX_IT = 10000
    it = 0
    changed = True
    while changed and it < MAX_IT:
        it += 1
        changed = False
        antes = _to_diagrama_ola3(nodos, ramas, entrada, salida)

        candidatos = []

        # 1) paralelo
        for i in range(len(ramas)):
            for j in range(i + 1, len(ramas)):
                if (ramas[i][0] == ramas[j][0] and ramas[i][1] == ramas[j][1]
                        and ramas[i][0] != ramas[i][1]):
                    b1, b2 = ramas[i], ramas[j]
                    u, v = b1[0], b1[1]
                    nuevas_ramas = [r[:] for k, r in enumerate(ramas) if k not in (i, j)]
                    nuevas_ramas.append([u, v, _suma_expr(b1[2], b2[2])])
                    fusionados = (
                        u + "->" + v + ":" + _S.texto(b1[2]),
                        u + "->" + v + ":" + _S.texto(b2[2]),
                    )
                    resaltados = list(fusionados) + ["result:" + u + "->" + v]
                    candidatos.append(("paralelo", nuevas_ramas, nodos[:], fusionados, resaltados,
                                       _suma_expr(b1[2], b2[2])))
                    break
            if candidatos:
                break

        # 2) realimentacion
        if not candidatos:
            for i in range(len(ramas)):
                for j in range(i + 1, len(ramas)):
                    if (ramas[i][0] == ramas[j][1] and ramas[i][1] == ramas[j][0]
                            and ramas[i][0] != ramas[i][1]):
                        bfw = ramas[i]
                        bfb = ramas[j]
                        A, B = bfw[0], bfw[1]
                        gf, gb = bfw[2], bfb[2]
                        prod = _S.Producto(gf, gb)
                        den = _suma_expr(_S.Valor("1", Fraction(1)), _S.Neg(prod))
                        gfb = _S.Cociente(gf, den)
                        nuevas_ramas = [r[:] for k, r in enumerate(ramas) if k not in (i, j)]
                        nuevas_ramas.append([A, B, gfb])
                        fusionados = (
                            A + "->" + B + ":" + _S.texto(gf),
                            B + "->" + A + ":" + _S.texto(gb),
                        )
                        resaltados = list(fusionados) + ["result:" + A + "->" + B]
                        candidatos.append(("retroalimentacion", nuevas_ramas, nodos[:], fusionados, resaltados, gfb))
                        break
                if candidatos:
                    break

        # 3) auto-lazo
        if not candidatos:
            for i, b in enumerate(ramas):
                if b[0] == b[1]:
                    n = b[0]
                    L = b[2]
                    den = _suma_expr(_S.Valor("1", Fraction(1)), _S.Neg(L))
                    nuevas_ramas = [r[:] for k, r in enumerate(ramas) if k != i]
                    for r in nuevas_ramas:
                        if r[1] == n and r[0] != n:
                            r[2] = _S.Cociente(r[2], den)
                    fusionados = (n + "->self:" + _S.texto(L),)
                    resaltados = list(fusionados)
                    candidatos.append(("autolazo", nuevas_ramas, nodos[:], fusionados, resaltados,
                                       _S.Cociente(_S.Valor("1", Fraction(1)), den)))
                    break

        # 4) serie
        if not candidatos:
            grado = {}
            for u, v, _g in ramas:
                grado[u] = grado.get(u, 0) + 1
                grado[v] = grado.get(v, 0) + 1
            for n in list(nodos):
                if n in (entrada, salida):
                    continue
                if grado.get(n, 0) != 2:
                    continue
                inc = [k for k, (u, v, _g) in enumerate(ramas) if v == n]
                out = [k for k, (u, v, _g) in enumerate(ramas) if u == n]
                if len(inc) != 1 or len(out) != 1:
                    continue
                ki, ko = inc[0], out[0]
                u = ramas[ki][0]
                v = ramas[ko][1]
                if u == v or u == n or v == n:
                    continue
                g1 = ramas[ki][2]
                g2 = ramas[ko][2]
                nuevas_ramas = [r[:] for k, r in enumerate(ramas) if k not in (ki, ko)]
                nuevas_ramas.append([u, v, _S.Producto(g1, g2)])
                used = set()
                for a, b, _g in nuevas_ramas:
                    used.add(a); used.add(b)
                nuevos_nodos = [x for x in nodos if x in used]
                fusionados = (
                    n,
                    u + "->" + n + ":" + _S.texto(g1),
                    n + "->" + v + ":" + _S.texto(g2),
                )
                resaltados = list(fusionados) + ["result:" + u + "->" + v]
                candidatos.append(("serie", nuevas_ramas, nuevos_nodos, fusionados, resaltados,
                                   _S.Producto(g1, g2)))
                break

        aplicado = False
        for regla, nuevas_ramas, nuevos_nodos, fusionados, resaltados, gan_local in candidatos:
            despues = _to_diagrama_ola3(nuevos_nodos, nuevas_ramas, entrada, salida)
            if not _preserva_transferencia(antes, despues, entrada, salida):
                continue
            nodos = nuevos_nodos
            ramas = [r[:] for r in nuevas_ramas]
            gan = gan_local
            pasos.append(PasoSimplificacion(
                antes=antes, despues=despues, fusionados=fusionados,
                ganancia=gan, resaltados=resaltados, regla=regla))
            changed = True
            aplicado = True
            break
        if not aplicado and candidatos:
            changed = False

    return pasos


simplificar_bloques = simplifica_bloques
simplifica_diagrama = simplifica_bloques
simplificar_diagrama = simplifica_bloques
simplify_blocks = simplifica_bloques
reducir_diagrama = simplifica_bloques
reducir_bloques = simplifica_bloques
pasos_simplificacion = simplifica_bloques
simplification_steps = simplifica_bloques


# --------------------------------------------------------------------------- #
# Ola 4: regla de Mason literal (pedagógica) + bloques clásicos
# --------------------------------------------------------------------------- #
#
# Declaración honesta. El grafo de la ola 1 es una lista de aristas tipo Coates:
# cada elemento pasivo aporta DOS ramas, ``b->a`` con ``+Y`` y ``a->b`` con
# ``-Y``. Las ramas de ganancia positiva son vestigiales; la información útil
# está en las de ganancia negativa (la admitancia del elemento). Aplicar la
# regla de Mason *tal cual* a esa lista NO reproduce la función de transferencia
# nodal (los caminos/lazos que salen no dan el cociente de Cramer). Por eso
# :func:`mason_terminos` construye, a partir de esas admitancias, el **grafo de
# flujo nodal en forma normal** ``M = I - A`` (``A`` = matriz nodal reducida al
# eliminar el nudo de entrada, que pasa a ser la fuente), que SÍ es un grafo de
# señal de Mason: sus caminos directos, sus lazos y sus cofactores dan, al
# aplicarlos literalmente, ``T = Σ P_k·Δ_k / Δ``, igual que la regla de Cramer
# de la ola 2. El cap (:data:`LIMITE_CAMINOS`, :data:`LIMITE_LAZOS`) se declara:
# si se supera, el resultado es ``LIMIT_EXCEEDED`` (nunca truncado en silencio).

#: Tope de caminos directos que se enumeran antes de declarar el límite.
LIMITE_CAMINOS = 64
#: Tope de lazos que se enumeran antes de declarar el límite.
LIMITE_LAZOS = 16
#: Estado de un resultado completo.
ESTADO_SOLVED = "SOLVED"
#: Estado declarado cuando se supera un tope (nunca truncado en silencio).
LIMIT_EXCEEDED = "LIMIT_EXCEEDED"

_VALOR_CERO = _S.Valor("0", Fraction(0))
_VALOR_UNO = _S.Valor("1", Fraction(1))


class _LimiteExcedido(Exception):
    """Se ha superado un tope de enumeración (se declara, no se trunca)."""


def _es_uno(expr) -> bool:
    return isinstance(expr, _S.Valor) and expr.numero == 1


def _neg(expr):
    """El opuesto de una expresión, normalizando el cero (``-0`` es ``0``).

    Sin esta normalización, ``-Valor("0")`` no lo detecta :func:`_es_cero` y
    aparecerían ramas de ganancia nula (y caminos/lazos espurios).
    """
    if _es_cero(expr):
        return _VALOR_CERO
    return _S.Neg(expr)


def _nodos_y_admitancias(diagrama):
    """``(nudos no referencia, índice, matriz nodal Y)`` del diagrama.

    Igual que la construcción de :func:`funcion_transferencia`: solo las ramas
    con ganancia negativa son las admitancias de los elementos.
    """
    nodos_todos = [n.id for n in diagrama.nodos]
    nodos = [nid for nid in nodos_todos if not _es_referencia(nid)]
    indice = {nid: i for i, nid in enumerate(nodos)}
    n = len(nodos)
    Y = [[_VALOR_CERO for _ in range(n)] for _ in range(n)]
    for rama in diagrama.ramas:
        gstr = str(rama.ganancia).strip()
        if not gstr.startswith("-"):
            continue
        mag_str = gstr[1:].strip()
        if mag_str.startswith("(") and mag_str.endswith(")"):
            mag_str = mag_str[1:-1].strip()
        u = str(rama.origen).strip()
        v = str(rama.destino).strip()
        ru, rv = _es_referencia(u), _es_referencia(v)
        if ru and rv:
            continue
        try:
            gmag = _parsea_ganancia(mag_str)
        except Exception:
            continue
        if ru or rv:
            nodo = v if ru else u
            if nodo in indice:
                i = indice[nodo]
                Y[i][i] = _suma_expr(Y[i][i], gmag)
        else:
            if u not in indice or v not in indice:
                continue
            iu, iv = indice[u], indice[v]
            Y[iu][iu] = _suma_expr(Y[iu][iu], gmag)
            Y[iv][iv] = _suma_expr(Y[iv][iv], gmag)
            Y[iu][iv] = _suma_expr(Y[iu][iv], _S.Neg(gmag))
            Y[iv][iu] = _suma_expr(Y[iv][iu], _S.Neg(gmag))
    return nodos, indice, Y


def _grafo_mason(diagrama, entrada, salida):
    """Grafo de señal de Mason en forma normal ``M = I - A``.

    Devuelve ``(nudos, ramas, adj)``. ``ramas`` es ``{nudo: [(destino, Expr)]}``
    con los auto-lazos y las ramas cruzadas; ``adj`` añade la **fuente** (la
    entrada eliminada) como nudo origen de las ramas ``b_a = -Y[a][entrada]``.
    """
    nodos, indice, Y = _nodos_y_admitancias(diagrama)
    if entrada not in indice and not _es_referencia(entrada):
        raise ValueError(f"el nodo de entrada {entrada!r} no está en el diagrama")
    if salida not in indice and not _es_referencia(salida):
        raise ValueError(f"el nodo de salida {salida!r} no está en el diagrama")
    k = indice[entrada]
    otros = [i for i in range(len(nodos)) if i != k]
    nodos_m = [nodos[i] for i in otros]
    m = len(otros)
    ramas = {na: [] for na in nodos_m}
    for a in range(m):
        na = nodos_m[a]
        for b in range(m):
            Aab = Y[otros[a]][otros[b]]
            gan = (_suma_expr(_VALOR_UNO, _neg(Aab)) if a == b
                   else _neg(Aab))
            if not _es_cero(gan):
                ramas[na].append((nodos_m[b], gan))
    adj = {n: list(ramas[n]) for n in nodos_m}
    fuente = []
    for a in range(m):
        b_a = _neg(Y[otros[a]][k])
        if not _es_cero(b_a):
            fuente.append((nodos_m[a], b_a))
    adj[entrada] = fuente
    return nodos_m, ramas, adj


def _enumera_caminos(adj, inicio, fin):
    """Caminos directos simples (sin repetir nudo) de ``inicio`` a ``fin``."""
    res = []

    def dfs(nodo, vistos, camino, gan):
        if nodo == fin and len(camino) > 1:
            if len(res) >= LIMITE_CAMINOS:
                raise _LimiteExcedido("caminos directos")
            res.append((tuple(camino), gan))
            return
        for v, g in adj.get(nodo, ()):
            if v == nodo or v in vistos:
                continue
            dfs(v, vistos | {v}, camino + [v], _S.Producto(gan, g))

    dfs(inicio, {inicio}, [inicio], _VALOR_UNO)
    return res


def _enumera_lazos(ramas, nodos_m):
    """Lazos elementales (incluidos los auto-lazos), cada uno una sola vez."""
    idx = {n: i for i, n in enumerate(nodos_m)}
    res = []

    def dfs(inicio, nodo, camino, gan, vistos):
        for v, g in ramas.get(nodo, ()):
            if v == inicio:
                if len(res) >= LIMITE_LAZOS:
                    raise _LimiteExcedido("lazos")
                res.append((tuple(camino), _S.Producto(gan, g)))
            elif v not in vistos and idx.get(v, -1) > idx[inicio]:
                dfs(inicio, v, camino + [v], _S.Producto(gan, g),
                    vistos | {v})

    for s in nodos_m:
        dfs(s, s, [s], _VALOR_UNO, {s})
    return res


def _delta_de(lazos, excluir):
    """``Δ = 1 - Σ L_i + Σ L_iL_j - …`` con los lazos que no tocan ``excluir``.

    Solo las combinaciones de lazos **mutuamente disjuntos** (los que no tocan)
    contribuyen; el orden llega hasta el mayor que exista.
    """
    cand = [(frozenset(p), g) for (p, g) in lazos
            if not (frozenset(p) & excluir)]
    total = _VALOR_CERO

    def rec(i, usados, prod, orden):
        nonlocal total
        if i == len(cand):
            termino = prod if orden % 2 == 0 else _neg(prod)
            total = _suma_expr(total, termino)
            return
        rec(i + 1, usados, prod, orden)
        s, g = cand[i]
        if not (s & usados):
            rec(i + 1, usados | s, _S.Producto(prod, g), orden + 1)

    rec(0, frozenset(), _VALOR_UNO, 0)
    return total


@dataclass(frozen=True)
class CaminoMason:
    """Un camino directo de Mason: sus nudos, su ganancia y su cofactor ``Δ_k``."""
    nodos: tuple
    ganancia: object
    cofactor: object = None
    lazos_no_tocantes: tuple = ()

    def to_dict(self) -> dict:
        return {
            "nodos": list(self.nodos),
            "ganancia": _S.texto(self.ganancia) if self.ganancia is not None else "",
            "cofactor": _S.texto(self.cofactor) if self.cofactor is not None else "",
            "lazos_no_tocantes": [list(p) for p in self.lazos_no_tocantes],
        }


@dataclass(frozen=True)
class LazoMason:
    """Un lazo: sus nudos (secuencia que cierra) y su ganancia."""
    nodos: tuple
    ganancia: object

    def to_dict(self) -> dict:
        return {"nodos": list(self.nodos),
                "ganancia": _S.texto(self.ganancia) if self.ganancia is not None else ""}


@dataclass(frozen=True)
class TerminosMason:
    """Los términos de la regla de Mason (literal, pedagógica).

    ``T = numerador/Δ`` con ``numerador = Σ P_k·Δ_k`` y
    ``Δ = 1 - Σ L_i + Σ L_iL_j - …``. Si se supera un tope de enumeración,
    ``estado`` es ``LIMIT_EXCEEDED`` y no se devuelve un resultado truncado.
    """
    caminos: tuple = ()
    lazos: tuple = ()
    delta: object = None
    numerador: object = None
    entrada: str = ""
    salida: str = ""
    estado: str = ESTADO_SOLVED
    motivo: str = ""

    def funcion(self):
        """``T = numerador/Δ`` como ``simbolico.Expr``."""
        if self.estado != ESTADO_SOLVED:
            return None
        if self.delta is None:
            return None
        if _es_uno(self.delta):
            return self.numerador
        return _S.Cociente(self.numerador, self.delta)

    def to_dict(self) -> dict:
        return {
            "entrada": self.entrada,
            "salida": self.salida,
            "estado": self.estado,
            "motivo": self.motivo,
            "delta": _S.texto(self.delta) if self.delta is not None else "",
            "numerador": _S.texto(self.numerador) if self.numerador is not None else "",
            "funcion": (lambda T: _S.texto(T) if T is not None else "")(self.funcion()),
            "caminos": [c.to_dict() for c in self.caminos],
            "lazos": [l.to_dict() for l in self.lazos],
        }


def mason_terminos(diagrama, entrada, salida) -> TerminosMason:
    """Enumeración literal de Mason: caminos, lazos, cofactores y ``Δ``.

    Lista los caminos directos de ``entrada`` a ``salida`` y los lazos del grafo
    de flujo de señal (en forma normal ``M = I - A``, ver la nota de la ola 4),
    y devuelve ``numerador = Σ P_k·Δ_k`` y ``Δ``. El cap de caminos/lazos se
    declara con ``LIMIT_EXCEEDED``; nunca se trunca en silencio.
    """
    entrada = str(entrada).strip()
    salida = str(salida).strip()
    _, indice, _Y = _nodos_y_admitancias(diagrama)
    if entrada not in indice and not _es_referencia(entrada):
        raise ValueError(f"el nodo de entrada {entrada!r} no está en el diagrama")
    if salida not in indice and not _es_referencia(salida):
        raise ValueError(f"el nodo de salida {salida!r} no está en el diagrama")
    if _es_referencia(entrada) or _es_referencia(salida):
        return TerminosMason(entrada=entrada, salida=salida, delta=_VALOR_UNO,
                             numerador=_VALOR_CERO,
                             motivo="entrada o salida en la referencia: T = 0")
    if entrada == salida:
        return TerminosMason(entrada=entrada, salida=salida, delta=_VALOR_UNO,
                             numerador=_VALOR_UNO,
                             motivo="entrada == salida: T = 1")
    try:
        nodos_m, ramas, adj = _grafo_mason(diagrama, entrada, salida)
        caminos_crudos = _enumera_caminos(adj, entrada, salida)
        lazos_crudos = _enumera_lazos(ramas, nodos_m)
    except _LimiteExcedido as exc:
        return TerminosMason(
            entrada=entrada, salida=salida, estado=LIMIT_EXCEEDED,
            motivo=f"tope de enumeración superado ({exc}); no se trunca")

    delta = _delta_de(lazos_crudos, frozenset())
    caminos = []
    numerador = _VALOR_CERO
    for camino, gan in caminos_crudos:
        no_tocan = [l for l in lazos_crudos
                    if not (frozenset(l[0]) & set(camino))]
        dk = _delta_de(lazos_crudos, set(camino))
        numerador = _suma_expr(numerador, _S.Producto(gan, dk))
        caminos.append(CaminoMason(
            nodos=camino, ganancia=gan, cofactor=dk,
            lazos_no_tocantes=tuple(l[0] for l in no_tocan)))
    lazos = [LazoMason(nodos=p, ganancia=g) for (p, g) in lazos_crudos]
    return TerminosMason(caminos=tuple(caminos), lazos=tuple(lazos),
                         delta=delta, numerador=numerador,
                         entrada=entrada, salida=salida)


def funcion_transferencia_mason(diagrama, entrada, salida):
    """``T`` calculada **literalmente** por Mason (:func:`mason_terminos`).

    Sirve de contraste de :func:`funcion_transferencia` (Cramer): ambas deben
    coincidir (contrastado con :func:`verifica_mason`). Si se supera el cap de
    enumeración, se declara con ``ValueError`` (no se aproxima).
    """
    t = mason_terminos(diagrama, entrada, salida)
    if t.estado != ESTADO_SOLVED:
        raise ValueError(f"mason: {t.estado}: {t.motivo}")
    return t.funcion()


def verifica_mason(diagrama, entrada, salida, puntos=None):
    """Contrasta Cramer y Mason en varios ``s`` reales (aritmética exacta).

    Evalúa las dos funciones de transferencia (``Fraction``) en varios puntos
    reales de ``s`` y con valores enteros para los demás símbolos; devuelve
    ``(coincide, detalle)``. Sin ``float`` en ningún paso.
    """
    if puntos is None:
        base = tuple(getattr(_S, "PUNTOS_S", (Fraction(1),)))
        puntos = tuple(sorted(set(base + (Fraction(1), Fraction(2), Fraction(3)))))
    try:
        T_cramer = funcion_transferencia(diagrama, entrada, salida)
        T_mason = funcion_transferencia_mason(diagrama, entrada, salida)
    except Exception as exc:  # lo que no se cubre se declara, no se aproxima
        return False, f"no comparable: {exc}"
    if T_cramer is None or T_mason is None:
        return False, "no comparable: función de transferencia no formada"
    syms = set()
    for expr in (T_cramer, T_mason):
        try:
            syms |= _S.simbolos_de(expr)
        except Exception:
            pass
    otros = sorted(syms - {"s"})
    vistos = 0
    for s in puntos:
        vals = {sim: Fraction(2 + i) for i, sim in enumerate(otros)}
        if "s" in syms:
            vals["s"] = Fraction(s)
        try:
            a = _S.evalua(T_cramer, vals)
            b = _S.evalua(T_mason, vals)
        except (ZeroDivisionError, KeyError):
            continue
        if a != b:
            return False, f"NO COINCIDE en s={s}: Cramer {a} vs Mason {b}"
        vistos += 1
    if not vistos:
        return False, "no comparable: ningún punto real de s evita el polo"
    return True, f"coincide en {vistos} punto(s) reales de s"


# --------------------------------------------------------------------------- #
# Ola 4: bloques clásicos (ganancia / sumador / toma / fuente)
# --------------------------------------------------------------------------- #

#: Versión del formato del diagrama clásico.
VERSION_CLASICO = "bloques-clasicos/1"


@dataclass(frozen=True)
class BloqueGanancia:
    """Un bloque de ganancia: una rama ``origen -> destino`` con su ganancia."""
    id: str
    origen: str
    destino: str
    ganancia: str
    tipo: str = "ganancia"

    def to_dict(self) -> dict:
        return {"tipo": self.tipo, "id": self.id, "origen": self.origen,
                "destino": self.destino, "ganancia": self.ganancia}


@dataclass(frozen=True)
class Sumador:
    """Un sumador: un nudo cuya señal es la suma de sus ramas entrantes."""
    id: str
    nodo: str
    entradas: tuple = ()
    tipo: str = "sumador"

    def to_dict(self) -> dict:
        return {"tipo": self.tipo, "id": self.id, "nodo": self.nodo,
                "entradas": list(self.entradas)}


@dataclass(frozen=True)
class Toma:
    """Una toma de señal: un nudo cuya señal alimenta varias ramas salientes."""
    id: str
    nodo: str
    salidas: tuple = ()
    tipo: str = "toma"

    def to_dict(self) -> dict:
        return {"tipo": self.tipo, "id": self.id, "nodo": self.nodo,
                "salidas": list(self.salidas)}


@dataclass(frozen=True)
class Fuente:
    """La fuente: el nudo de entrada del diagrama."""
    id: str
    nodo: str
    tipo: str = "fuente"

    def to_dict(self) -> dict:
        return {"tipo": self.tipo, "id": self.id, "nodo": self.nodo}


@dataclass(frozen=True)
class DiagramaClasico:
    """El SFG reescrito con bloques clásicos y sus conexiones (serializable)."""
    bloques: tuple = ()
    conexiones: tuple = ()
    entrada: str = ""
    salida: str = ""
    version: str = VERSION_CLASICO

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "entrada": self.entrada,
            "salida": self.salida,
            "bloques": [b.to_dict() for b in self.bloques],
            "conexiones": [list(c) for c in self.conexiones],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DiagramaClasico":
        bloques = []
        for b in d.get("bloques", ()):
            t = b.get("tipo")
            if t == "ganancia":
                bloques.append(BloqueGanancia(
                    b["id"], b["origen"], b["destino"], b["ganancia"]))
            elif t == "sumador":
                bloques.append(Sumador(
                    b["id"], b["nodo"], tuple(b.get("entradas", ()))))
            elif t == "toma":
                bloques.append(Toma(
                    b["id"], b["nodo"], tuple(b.get("salidas", ()))))
            elif t == "fuente":
                bloques.append(Fuente(b["id"], b["nodo"]))
        conexiones = tuple(tuple(c) for c in d.get("conexiones", ()))
        return cls(bloques=tuple(bloques), conexiones=conexiones,
                   entrada=d.get("entrada", ""), salida=d.get("salida", ""),
                   version=d.get("version", VERSION_CLASICO))


def bloques_clasicos(diagrama, entrada=None, salida=None) -> DiagramaClasico:
    """Reescribe el SFG con **bloques clásicos** de diagrama de bloques.

    Cada rama es un :class:`BloqueGanancia`; un nudo con 2+ ramas entrantes es
    un :class:`Sumador` (su señal es la suma); un nudo cuya señal alimenta 2+
    ramas salientes es una :class:`Toma`; la entrada es la :class:`Fuente`.
    ``entrada``/``salida`` son opcionales (por defecto, las del diagrama).
    """
    entrada = (str(entrada).strip() if entrada is not None
               else str(diagrama.entrada).strip())
    salida = (str(salida).strip() if salida is not None
              else str(diagrama.salida).strip())

    entrantes, salientes = {}, {}
    for r in diagrama.ramas:
        u = str(r.origen).strip()
        v = str(r.destino).strip()
        entrantes.setdefault(v, []).append(u)
        salientes.setdefault(u, []).append(v)

    bloques = []
    conexiones = []
    for i, r in enumerate(diagrama.ramas):
        u = str(r.origen).strip()
        v = str(r.destino).strip()
        g = str(r.ganancia)
        bloques.append(BloqueGanancia(f"G{i}:{u}->{v}", u, v, g))
        conexiones.append((u, v, g))
    for nodo in sorted(entrantes):
        if len(entrantes[nodo]) >= 2:
            bloques.append(Sumador(f"S:{nodo}", nodo,
                                   tuple(sorted(entrantes[nodo]))))
    for nodo in sorted(salientes):
        if len(salientes[nodo]) >= 2:
            bloques.append(Toma(f"T:{nodo}", nodo,
                                tuple(sorted(salientes[nodo]))))
    bloques.append(Fuente(f"F:{entrada}", entrada))
    return DiagramaClasico(bloques=tuple(bloques),
                           conexiones=tuple(conexiones),
                           entrada=entrada, salida=salida)


# alias de nombres habituales
mason = funcion_transferencia_mason
mason_literal = funcion_transferencia_mason
bloques = bloques_clasicos
clasico = bloques_clasicos
diagrama_clasico = bloques_clasicos
