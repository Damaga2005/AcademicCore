# SPDX-License-Identifier: MIT
"""ML-9 (§4.6): probabilidad básica, vectores aleatorios discretos y gaussianos.

Todo con ``Fraction`` (§5.1): un árbol de Bayes con datos racionales da la
posterior exacta. Los segundos caminos (§5.3):

- **Bayes y probabilidad total**: la tabla conjunta ``P(Aᵢ ∩ B)`` reconstruida
  por otra vía (complementarios) y ``Σ P(Aᵢ | B) = 1``; simulación sembrada del
  árbol como contraste.
- **Combinatoria**: la fórmula cerrada frente a la **enumeración** directa cuando
  el espacio es pequeño (≤ 2·10⁵ casos).
- **Inclusión-exclusión**: frente a la enumeración de las regiones de Venn cuando
  los datos son de conjuntos con intersecciones dadas.
- **Tabla conjunta**: marginales que suman 1, ``Cov = E[XY] − E[X]E[Y]`` frente a
  ``E[(X−μX)(Y−μY)]`` calculado sin la fórmula abreviada.
- **Vector gaussiano**: ``Y = AX + b`` con ``μ_Y = Aμ + b`` y ``Σ_Y = AΣAᵀ``
  (exacto sobre ℚ); la condicionada y la estimación lineal óptima con la
  ortogonalidad del error ``E[e·X] = 0`` comprobada exactamente.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Bayes, bayes, Conteo, combinatoria, inclusion_exclusion, Conjunta, tabla_conjunta, semidefinida_positiva, gaussiano_lineal, gaussiano_condicional, densidad_gaussiana_2d, Generatriz, generatriz, competicion_exponencial, lmmse, esperanza_condicional, distribucion_trinomial, decision_bayes_umbral.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import probabilidad_base
from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    # antes del 2026-12-07 faltaba: un modelo continuo desconocido daba NameError
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _f(v, que="la probabilidad") -> Fraction:
    return probabilidad_base.fraccion(v, que)


# ---------------------------------------------------------------------------
# probabilidad total y Bayes
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Bayes:
    hipotesis: tuple[str, ...]
    previas: tuple[Fraction, ...]
    verosimilitudes: tuple[Fraction, ...]
    conjuntas: tuple[Fraction, ...]
    total: Fraction
    posteriores: tuple[Fraction, ...]
    evidencia: str

    def texto(self) -> str:
        lineas = [f"P({self.evidencia}) = {self.total} ≈ {float(self.total):.6g}"]
        for h, q in zip(self.hipotesis, self.posteriores):
            lineas.append(f"P({h} | {self.evidencia}) = {q} ≈ {float(q):.6g}")
        return "; ".join(lineas)

    def arbol(self) -> list[dict]:
        """El árbol como datos dibujables (§6): raíz → Aᵢ → B / no B."""
        nodos = [{"id": "Ω", "padre": None, "etiqueta": "Ω", "p": "1"}]
        for h, pa, pb in zip(self.hipotesis, self.previas, self.verosimilitudes):
            nodos.append({"id": h, "padre": "Ω", "etiqueta": h, "p": str(pa)})
            nodos.append({"id": f"{h}∩{self.evidencia}", "padre": h,
                          "etiqueta": self.evidencia, "p": str(pb)})
            nodos.append({"id": f"{h}∩no {self.evidencia}", "padre": h,
                          "etiqueta": f"no {self.evidencia}", "p": str(1 - pb)})
        return nodos


def bayes(previas: dict, verosimilitudes: dict, evidencia: str | None = None,
          trace: Trace | None = None, semilla: int = 20261007) -> Bayes:
    """``previas = {"A1": "0.5", ...}``, ``verosimilitudes = {"A1": "0.02", ...}``
    (``P(B | Aᵢ)``). Las hipótesis tienen que ser una partición: se comprueba.

    El nombre de la evidencia no puede coincidir con el de una hipótesis: con
    hipótesis «A» y «B» y evidencia «B» salía «P(B | B) = 2/3» (auditoría
    2026-12-07). Si no se da, se elige «B» o, si está ocupado, «E», «D»…"""
    trace = trace if trace is not None else Trace()
    if set(previas) != set(verosimilitudes):
        raise _error("BAD_INPUT", "cada hipótesis necesita su P(Aᵢ) y su P(B | Aᵢ)")
    nombres = tuple(previas)
    ocupados = {str(h) for h in nombres}
    if evidencia is None:
        evidencia = next(n for n in ("B", "E", "D", "S", "O", "Ev") if n not in ocupados)
    elif str(evidencia) in ocupados:
        raise _error("BAD_INPUT", f"la evidencia «{evidencia}» se llama igual que una "
                     "hipótesis: P(" + str(evidencia) + " | " + str(evidencia) + ") no "
                     "tendría sentido; dale otro nombre")
    pa = tuple(_f(previas[h], f"P({h})") for h in nombres)
    pb = tuple(_f(verosimilitudes[h], f"P({evidencia} | {h})") for h in nombres)
    for q, h in zip(pa + pb, nombres + nombres):
        if not 0 <= q <= 1:
            raise _error("BAD_INPUT", f"{q} no es una probabilidad ({h})")
    suma = sum(pa, Fraction(0))
    trace.hipotesis("bayes.particion", f"Σ P(Aᵢ) = {suma}: las hipótesis forman una "
                                       "partición (disjuntas y cubren Ω)",
                    "se cumple" if suma == 1 else "NO se cumple")
    if suma != 1:
        raise _error("BAD_INPUT", f"Σ P(Aᵢ) = {suma} ≠ 1: las hipótesis no son una partición "
                                  "(¿falta el complementario?)")
    conj = tuple(a * b for a, b in zip(pa, pb))
    for h, a, b, c in zip(nombres, pa, pb, conj):
        trace.regla("bayes.conjunta", f"P({h} ∩ {evidencia}) = P({h})·P({evidencia} | {h}) "
                                      f"= {a}·{b} = {c}",
                    why="regla del producto: cada rama del árbol multiplica sus probabilidades")
    total = sum(conj, Fraction(0))
    trace.metodo("bayes.total", f"P({evidencia}) = Σ P(Aᵢ)·P({evidencia} | Aᵢ) = {total}",
                 why="teorema de la probabilidad total: las Aᵢ son una partición, así que B "
                     "se reparte entre ellas sin solaparse")
    if total == 0:
        raise _error("BAD_INPUT", f"P({evidencia}) = 0: no se puede condicionar a un suceso "
                                  "de probabilidad nula")
    post = tuple(c / total for c in conj)
    for h, c, q in zip(nombres, conj, post):
        trace.regla("bayes.posterior", f"P({h} | {evidencia}) = P({h} ∩ {evidencia})/P("
                                       f"{evidencia}) = {c if c.denominator == 1 else f'({c})'}/{total if total.denominator == 1 else f'({total})'} = {q}",
                    why="teorema de Bayes: la probabilidad condicionada es la fracción de B "
                        "que corresponde a cada hipótesis")
    # segundo camino: por el complementario y la normalización
    no_b = sum((a * (1 - b) for a, b in zip(pa, pb)), Fraction(0))
    if total + no_b != 1 or sum(post, Fraction(0)) != 1:
        raise _error("DISCREPANT", "P(B) + P(no B) ≠ 1 o las posteriores no suman 1")
    trace.verificacion("bayes.complementario",
                       f"P({evidencia}) + P(no {evidencia}) = {total} + {no_b} = 1 y "
                       f"Σ P(Aᵢ | {evidencia}) = 1 (exacto)")
    sim = probabilidad_intervalos.simula(lambda g: _rama(g, pa, pb), 20000, semilla)
    if not sim.dentro(float(total)):
        raise _error("DISCREPANT", f"simulación del árbol {sim.texto()} lejos de P(B) = {total}")
    trace.verificacion("bayes.simulacion", f"simulación sembrada del árbol: P({evidencia}) ≈ "
                                           f"{sim.texto()}")
    return Bayes(nombres, pa, pb, conj, total, post, evidencia)


def _rama(g, pa, pb) -> float:
    i = g.eleccion([float(a) for a in pa])
    return 1.0 if g.uniforme() < float(pb[i]) else 0.0


# ---------------------------------------------------------------------------
# combinatoria (con convenciones: orden, repetición, distinguibles)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Conteo:
    tipo: str
    formula: str
    valor: int
    enumerado: int | None
    recurrente: int | None = None                           # contado de otra forma, cuando son demasiados para escribirlos


def numeros(cifras: list[int], largo: int, repite: bool, condicion: str, trace: Trace | None = None) -> tuple[int, str]:
    """(cuántos números de ``largo`` cifras salen con esas cifras, la cuenta). No pueden empezar por 0.

    ``condicion``: "", "pares", "impares", "multiplos de 5"… Se cuentan por la última cifra y, aparte, escribiéndolos todos."""
    trace = trace if trace is not None else Trace()
    ds = sorted(set(cifras))
    if len(ds) != len(cifras) or not ds or any(not 0 <= d <= 9 for d in ds) or not 1 <= largo <= 6:
        raise _error("BAD_INPUT", "las cifras van del 0 al 9 sin repetir en la lista, y los números tienen de 1 a 6 cifras")
    vale = {"": lambda u: True, "pares": lambda u: u % 2 == 0, "impares": lambda u: u % 2 == 1, "multiplos de 5": lambda u: u % 5 == 0}.get(condicion.lower().replace("ú", "u").strip())
    if vale is None:
        raise _error("BAD_INPUT", f"no sé contar los que son «{condicion}»: valen pares, impares y múltiplos de 5")
    trace.convencion("numeros.cero", "un número no empieza por 0" if largo > 1 and 0 in ds else "cada cifra se elige de la lista")
    total, sumandos = 0, []
    for u in (d for d in ds if vale(d)):
        if largo == 1:
            cuantos, dicho = 1, "1"
        else:
            quedan = ds if repite else [d for d in ds if d != u]
            primera = len([d for d in quedan if d != 0])
            medio = len(ds) ** (largo - 2) if repite else math.perm(max(len(quedan) - 1, 0), largo - 2)
            cuantos, dicho = primera * medio, f"{primera}·{medio}"
        total += cuantos
        sumandos.append(f"si acaba en {u}: {dicho} = {cuantos}")
    trace.regla("numeros.final", "; ".join(sumandos) or "ninguna cifra vale al final", after=f"en total, {total}", why="se elige primero la última cifra, luego la primera, que no puede ser 0, y al final las de en medio")
    todos = itertools.product(ds, repeat=largo) if repite else itertools.permutations(ds, largo)
    contados = sum(1 for c in todos if (largo == 1 or c[0] != 0) and vale(c[-1]))
    if contados != total:
        raise _error("DISCREPANT", f"escribiéndolos todos salen {contados} y no {total}")
    trace.verificacion("numeros.uno_a_uno", f"escribiéndolos todos: {contados}")
    return total, "; ".join(sumandos)


def suma_dados(dados: int, suma: int, caras: int = 6, trace: Trace | None = None):
    """(probabilidad, casos favorables, casos posibles) de que ``dados`` dados iguales sumen ``suma``."""
    trace = trace if trace is not None else Trace()
    if not 1 <= dados <= 60 or not 2 <= caras <= 100:
        raise _error("BAD_INPUT", "entre 1 y 60 dados, de 2 a 100 caras")
    cuenta = {0: 1}
    for _ in range(dados):
        nueva: dict[int, int] = {}
        for s, n in cuenta.items():
            for c in range(1, caras + 1):
                nueva[s + c] = nueva.get(s + c, 0) + n
        cuenta = nueva
    favorables, posibles = cuenta.get(suma, 0), caras**dados
    # otro camino: inclusión y exclusión sobre los dados que se pasan de caras
    otra = sum((-1) ** j * math.comb(dados, j) * math.comb(suma - caras * j - 1, dados - 1) for j in range(dados + 1) if suma - caras * j >= dados)
    if otra != favorables:
        raise _error("DISCREPANT", f"dado a dado salen {favorables} casos y con números combinatorios {otra}")
    trace.metodo("prob.suma_dados", "Se cuentan las tiradas que dan esa suma, dado a dado", why="todas las tiradas son igual de probables: la probabilidad es casos favorables entre casos posibles")
    trace.regla("prob.casos", f"Casos posibles: {caras}^{dados} = {posibles}. Casos con suma {suma}: {favorables}")
    return Fraction(favorables, posibles), favorables, posibles


def combinatoria(tipo: str, n: int, k: int | None = None, trace: Trace | None = None,
                 grupos: list[int] | None = None) -> Conteo:
    """``tipo`` ∈ variaciones, variaciones_rep, permutaciones, circulares, permutaciones_rep,
    combinaciones, combinaciones_rep, ocupacion_distinguibles (k bolas distintas en n
    urnas), ocupacion_indistinguibles, sobreyecciones (todas las urnas ocupadas),
    desarreglos."""
    trace = trace if trace is not None else Trace()
    if n < 0 or (k is not None and k < 0):
        raise _error("BAD_INPUT", "n y k tienen que ser ≥ 0")
    t = tipo.strip().lower()
    perm = math.perm
    if t == "variaciones":
        valor, formula = perm(n, k), f"V({n},{k}) = {n}!/({n}−{k})!"
        enum = _enumera(lambda: itertools.permutations(range(n), k), n, k)
        conv = "importa el orden, sin repetición"
    elif t == "variaciones_rep":
        valor, formula = n ** k, f"VR({n},{k}) = {n}^{k}"
        enum = _enumera(lambda: itertools.product(range(n), repeat=k), n, k)
        conv = "importa el orden, con repetición"
    elif t == "permutaciones":
        valor, formula = math.factorial(n), f"P({n}) = {n}!"
        enum = _enumera(lambda: itertools.permutations(range(n)), n, n)
        conv = "se ordenan los n elementos"
    elif t == "circulares":
        if n < 1:
            raise _error("BAD_INPUT", "alrededor de una mesa tiene que sentarse alguien")
        valor, formula = math.factorial(n - 1), f"PC({n}) = ({n} − 1)!"
        enum = len({min(p[i:] + p[:i] for i in range(n)) for p in itertools.permutations(range(n))}) if n <= 7 else None
        conv = "alrededor de una mesa: girar a todos un sitio no cambia nada, así que se fija uno y se ordenan los demás"
    elif t == "permutaciones_rep":
        g = grupos or []
        if sum(g) != n:
            raise _error("BAD_INPUT", f"los grupos suman {sum(g)} y no n = {n}")
        valor = math.factorial(n)
        for m in g:
            valor //= math.factorial(m)
        formula = f"{n}!/(" + "·".join(f"{m}!" for m in g) + ")"
        multiconjunto = [i for i, m in enumerate(g) for _ in range(m)]
        enum = (len(set(itertools.permutations(multiconjunto)))
                if math.factorial(n) <= 200000 else None)
        conv = "permutaciones de un multiconjunto (elementos repetidos indistinguibles)"
    elif t == "combinaciones":
        valor, formula = math.comb(n, k), f"C({n},{k}) = {n}!/({k}!·({n}−{k})!)"
        enum = _enumera(lambda: itertools.combinations(range(n), k), n, k)
        conv = "no importa el orden, sin repetición"
    elif t == "combinaciones_rep":
        valor, formula = math.comb(n + k - 1, k), f"CR({n},{k}) = C({n}+{k}−1, {k})"
        enum = _enumera(lambda: itertools.combinations_with_replacement(range(n), k), n, k)
        conv = "no importa el orden, con repetición"
    elif t == "ocupacion_distinguibles":
        valor, formula = n ** k, f"{n}^{k} (cada una de las {k} bolas elige urna)"
        enum = _enumera(lambda: itertools.product(range(n), repeat=k), n, k)
        conv = f"{k} bolas DISTINGUIBLES en {n} urnas"
    elif t == "ocupacion_indistinguibles":
        valor, formula = math.comb(n + k - 1, k), f"C({n}+{k}−1, {k}) (barras y estrellas)"
        enum = _enumera(lambda: itertools.combinations_with_replacement(range(n), k), n, k)
        conv = f"{k} bolas INDISTINGUIBLES en {n} urnas"
    elif t == "sobreyecciones":
        valor = sum((-1) ** j * math.comb(n, j) * (n - j) ** k for j in range(n + 1))
        formula = f"Σ_j (−1)^j·C({n},j)·({n}−j)^{k} (inclusión-exclusión)"
        enum = (sum(1 for c in itertools.product(range(n), repeat=k) if len(set(c)) == n)
                if n ** k <= 200000 else None)
        conv = f"{k} bolas distinguibles en {n} urnas, ninguna vacía"
    elif t == "desarreglos":
        valor = sum((-1) ** j * math.factorial(n) // math.factorial(j) for j in range(n + 1))
        formula = f"!{n} = {n}!·Σ_j (−1)^j/j!"
        enum = (sum(1 for p in itertools.permutations(range(n)) if all(p[i] != i for i in range(n)))
                if math.factorial(n) <= 200000 else None)
        conv = "permutaciones sin ningún punto fijo"
    else:
        raise _error("BAD_INPUT", f"tipo de recuento «{tipo}» no reconocido")
    otro = _paso_a_paso(t, n, k, grupos or []) if enum is None else None
    trace.convencion("combinatoria.modelo", conv)
    trace.regla("combinatoria.formula", f"{formula} = {valor}",
                why="se elige la fórmula por las dos preguntas del modelo: ¿importa el orden? "
                    "¿se puede repetir?")
    if enum is not None:
        if enum != valor:
            raise _error("DISCREPANT", f"la enumeración da {enum} y la fórmula {valor}")
        trace.verificacion("combinatoria.enumeracion", f"enumeración directa: {enum} casos")
    elif otro is not None:
        if otro != valor:
            raise _error("DISCREPANT", f"sumando elemento a elemento salen {otro} y con la fórmula {valor}")
        trace.verificacion("combinatoria.recurrencia", f"añadiendo los elementos de uno en uno, solo con sumas, salen {otro}")
    else:
        trace.aviso("combinatoria.sin_enumeracion", "espacio demasiado grande para "
                                                    "enumerarlo: solo la fórmula")
    return Conteo(t, formula, valor, enum, otro)


def _pascal(n: int, k: int) -> int:
    """C(n, k) solo con sumas: el último elemento está o no está."""
    fila = [1] + [0] * k
    for _ in range(n):
        for j in range(k, 0, -1):
            fila[j] += fila[j - 1]
    return fila[k]


def _paso_a_paso(tipo: str, n: int, k: int | None, grupos: list[int]) -> int | None:
    """El mismo recuento por recurrencia, sin factoriales: qué pasa con el último elemento."""
    m = n if k is None else k
    if max(n, 1) * max(m, 1) > 200000:
        return None
    if tipo in ("variaciones", "permutaciones", "circulares"):
        fila = [1] + [0] * m                                 # V(n, j) = V(n − 1, j) + j·V(n − 1, j − 1)
        for _ in range(n):
            for j in range(m, 0, -1):
                fila[j] += j * fila[j - 1]
        return fila[m] // n if tipo == "circulares" else fila[m]
    if tipo == "combinaciones":
        return _pascal(n, m)
    if tipo in ("combinaciones_rep", "ocupacion_indistinguibles"):
        fila = [1] + [0] * m
        for _ in range(n):
            for j in range(1, m + 1):
                fila[j] += fila[j - 1]
        return fila[m]
    if tipo in ("variaciones_rep", "ocupacion_distinguibles"):
        total = 1
        for _ in range(m):
            total = sum(total for _ in range(n))
        return total
    if tipo == "permutaciones_rep":
        total, sitios = 1, n
        for g in grupos:                                     # primero los sitios del primer grupo, luego los del segundo…
            total *= _pascal(sitios, g)
            sitios -= g
        return total
    if tipo == "sobreyecciones":
        fila = [1] + [0] * n                                 # s(b, u) = u·(s(b − 1, u) + s(b − 1, u − 1))
        for _ in range(m):
            fila = [0] + [u * (fila[u] + fila[u - 1]) for u in range(1, n + 1)]
        return fila[n]
    if tipo == "desarreglos":
        a, b = 1, 0
        for i in range(2, n + 1):
            a, b = b, (i - 1) * (a + b)
        return a if n == 0 else b
    return None


def _enumera(gen, n, k) -> int | None:
    if k is None:
        return None
    try:
        tam = max(n, 1) ** max(k, 1)
    except OverflowError:
        return None
    if tam > 200000 and math.comb(n + k, k) > 200000:
        return None
    contador = 0
    for _ in gen():
        contador += 1
        if contador > 400000:
            return None
    return contador


# ---------------------------------------------------------------------------
# inclusión-exclusión y Venn
# ---------------------------------------------------------------------------


def inclusion_exclusion(datos: dict, trace: Trace | None = None) -> dict:
    """``{"A": "0.5", "B": "0.4", "C": "0.3", "AB": "0.2", "AC": "0.1", "BC": "0.1",
    "ABC": "0.05"}`` → P(A ∪ B ∪ C), las regiones de Venn y la independencia."""
    trace = trace if trace is not None else Trace()
    simples = sorted(c for c in datos if len(c) == 1)
    if not 1 <= len(simples) <= 4:
        raise _error("BAD_INPUT", "entre 1 y 4 sucesos de una letra")
    p = {}
    for r in range(1, len(simples) + 1):
        for comb in itertools.combinations(simples, r):
            clave = "".join(comb)
            if clave not in datos:
                raise _error("BAD_INPUT", f"falta P({'∩'.join(comb)})")
            p[clave] = _f(datos[clave], f"P({clave})")
    union = Fraction(0)
    for r in range(1, len(simples) + 1):
        s = sum((p["".join(c)] for c in itertools.combinations(simples, r)), Fraction(0))
        union += (-1) ** (r + 1) * s
        trace.regla("ie.termino", f"{'+' if r % 2 else '−'} Σ intersecciones de {r} = {s}")
    trace.metodo("ie.union", f"P({' ∪ '.join(simples)}) = {union}",
                 why="inclusión-exclusión: se suman los sucesos, se restan las intersecciones "
                     "dobles que se contaron dos veces, se suman las triples…")
    # segundo camino: regiones de Venn por Möbius (cada región exclusiva ≥ 0)
    regiones = {}
    for r in range(len(simples), 0, -1):
        for comb in itertools.combinations(simples, r):
            clave = "".join(comb)
            exclusiva = p[clave] - sum((regiones[o] for o in regiones
                                        if set(clave) < set(o)), Fraction(0))
            regiones[clave] = exclusiva
    for k, v in regiones.items():
        if v < 0:
            raise _error("BAD_INPUT", f"los datos son incoherentes: la región solo-{k} tendría "
                                      f"probabilidad {v} < 0")
    suma_reg = sum(regiones.values(), Fraction(0))
    if suma_reg != union or union > 1:
        raise _error("DISCREPANT", f"las regiones suman {suma_reg} y la unión da {union}")
    trace.verificacion("ie.venn", f"las {len(regiones)} regiones de Venn (todas ≥ 0) suman "
                                  f"{suma_reg}, igual que la unión")
    indep = {}
    for r in range(2, len(simples) + 1):
        for comb in itertools.combinations(simples, r):
            prod = Fraction(1)
            for c in comb:
                prod *= p[c]
            indep["".join(comb)] = (p["".join(comb)] == prod, prod)
    return {"union": union, "ninguno": 1 - union, "regiones": regiones, "independencia": indep}


# ---------------------------------------------------------------------------
# vector discreto (tabla conjunta)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Conjunta:
    xs: tuple[Fraction, ...]
    ys: tuple[Fraction, ...]
    p: tuple[tuple[Fraction, ...], ...]
    px: tuple[Fraction, ...]
    py: tuple[Fraction, ...]
    EX: Fraction
    EY: Fraction
    VX: Fraction
    VY: Fraction
    EXY: Fraction
    cov: Fraction
    rho2: Fraction            # ρ² exacto (ρ puede ser irracional)
    independientes: bool
    recta: tuple[Fraction, Fraction] | None   # Ŷ = a + b·X (estimación lineal óptima)
    condicionada: tuple[Fraction, ...]        # E[Y | X = xᵢ]

    def rho(self) -> float:
        if self.VX == 0 or self.VY == 0:
            return math.nan
        return float(self.cov) / math.sqrt(float(self.VX * self.VY))


def tabla_conjunta(xs, ys, p, trace: Trace | None = None) -> Conjunta:
    """``p[i][j] = P(X = xs[i], Y = ys[j])``."""
    trace = trace if trace is not None else Trace()
    X = tuple(_f(v, "x") for v in xs)
    Y = tuple(_f(v, "y") for v in ys)
    if len(p) != len(X) or any(len(fila) != len(Y) for fila in p):
        raise _error("BAD_INPUT", "la tabla tiene que ser len(xs) × len(ys)")
    T = tuple(tuple(_f(v) for v in fila) for fila in p)
    if any(v < 0 for fila in T for v in fila):
        raise _error("BAD_INPUT", "una probabilidad negativa")
    total = sum((v for fila in T for v in fila), Fraction(0))
    trace.hipotesis("conjunta.normalizada", f"Σ p(x, y) = {total}", "se cumple" if total == 1
                    else "NO se cumple")
    if total != 1:
        raise _error("BAD_INPUT", f"la tabla suma {total} y no 1")
    px = tuple(sum(fila, Fraction(0)) for fila in T)
    py = tuple(sum((T[i][j] for i in range(len(X))), Fraction(0)) for j in range(len(Y)))
    trace.regla("conjunta.marginales", f"p_X = ({', '.join(map(str, px))}); "
                                       f"p_Y = ({', '.join(map(str, py))})",
                why="la marginal suma la conjunta sobre la otra variable")
    EX = sum((x * q for x, q in zip(X, px)), Fraction(0))
    EY = sum((y * q for y, q in zip(Y, py)), Fraction(0))
    VX = sum((x * x * q for x, q in zip(X, px)), Fraction(0)) - EX * EX
    VY = sum((y * y * q for y, q in zip(Y, py)), Fraction(0)) - EY * EY
    EXY = sum((X[i] * Y[j] * T[i][j] for i in range(len(X)) for j in range(len(Y))), Fraction(0))
    cov = EXY - EX * EY
    trace.regla("conjunta.momentos", f"E[X] = {EX}, E[Y] = {EY}, Var X = {VX}, Var Y = {VY}, "
                                     f"E[XY] = {EXY}, Cov = E[XY] − E[X]E[Y] = {cov}")
    cov2 = sum(((X[i] - EX) * (Y[j] - EY) * T[i][j] for i in range(len(X))
                for j in range(len(Y))), Fraction(0))
    if cov2 != cov:
        raise _error("DISCREPANT", f"Cov por definición {cov2} ≠ {cov}")
    trace.verificacion("conjunta.cov_definicion", "E[(X − μX)(Y − μY)] da la misma covarianza "
                                                  "(exacto)")
    indep = all(T[i][j] == px[i] * py[j] for i in range(len(X)) for j in range(len(Y)))
    if indep:
        trace.regla("conjunta.independencia", "p(x, y) = p_X(x)·p_Y(y) en TODAS las casillas: "
                                              "independientes")
    else:
        i, j = next((i, j) for i in range(len(X)) for j in range(len(Y))
                    if T[i][j] != px[i] * py[j])
        trace.regla("conjunta.independencia",
                    f"no independientes: p({X[i]}, {Y[j]}) = {T[i][j]} ≠ {px[i]}·{py[j]} = "
                    f"{px[i] * py[j]}" + (" (aunque Cov = 0: incorreladas no implica "
                                          "independientes)" if cov == 0 else ""))
    rho2 = cov * cov / (VX * VY) if VX and VY else Fraction(0)
    recta = None
    if VX:
        b = cov / VX
        a = EY - b * EX
        recta = (a, b)
        trace.metodo("conjunta.estimacion_lineal", f"Ŷ = a + b·X con b = Cov/Var X = {b}, "
                                                   f"a = E[Y] − b·E[X] = {a}",
                     why="minimiza E[(Y − a − bX)²]: derivando en a y b sale el error "
                         "ortogonal a 1 y a X")
        e_err = sum(((Y[j] - a - b * X[i]) * T[i][j] for i in range(len(X))
                     for j in range(len(Y))), Fraction(0))
        ex_err = sum(((Y[j] - a - b * X[i]) * X[i] * T[i][j] for i in range(len(X))
                      for j in range(len(Y))), Fraction(0))
        if e_err != 0 or ex_err != 0:
            raise _error("DISCREPANT", "el error de la recta no es ortogonal")
        trace.verificacion("conjunta.ortogonalidad", "E[e] = 0 y E[e·X] = 0 exactos")
    cond = tuple((sum((Y[j] * T[i][j] for j in range(len(Y))), Fraction(0)) / px[i])
                 if px[i] else Fraction(0) for i in range(len(X)))
    trace.regla("conjunta.esperanza_condicional",
                "E[Y | X = x] = " + ", ".join(f"{c} (x = {x})" for x, c in zip(X, cond)),
                why="es el mejor estimador (no necesariamente lineal) de Y a partir de X")
    return Conjunta(X, Y, T, px, py, EX, EY, VX, VY, EXY, cov, rho2, indep, recta, cond)


# ---------------------------------------------------------------------------
# vector gaussiano
# ---------------------------------------------------------------------------


def _mat(M) -> list[list[Fraction]]:
    return [[_f(v, "un elemento") for v in fila] for fila in M]


def _mul(A, B):
    return [[sum((A[i][k] * B[k][j] for k in range(len(B))), Fraction(0))
             for j in range(len(B[0]))] for i in range(len(A))]


def _t(A):
    return [list(c) for c in zip(*A)]


def _inv(A):
    n = len(A)
    M = [list(f) + [Fraction(int(i == j)) for j in range(n)] for i, f in enumerate(A)]
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] != 0), None)
        if piv is None:
            raise _error("SINGULAR", "la matriz de covarianza no es invertible")
        M[c], M[piv] = M[piv], M[c]
        pv = M[c][c]
        M[c] = [v / pv for v in M[c]]
        for r in range(n):
            if r != c and M[r][c] != 0:
                f = M[r][c]
                M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return [fila[n:] for fila in M]


def _det(A) -> Fraction:
    n = len(A)
    M = [list(f) for f in A]
    det = Fraction(1)
    for c in range(n):
        piv = next((r for r in range(c, n) if M[r][c] != 0), None)
        if piv is None:
            return Fraction(0)
        if piv != c:
            M[c], M[piv] = M[piv], M[c]
            det = -det
        det *= M[c][c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return det


def semidefinida_positiva(S) -> bool:
    """Todos los menores principales (no solo los directores) ≥ 0: criterio exacto."""
    n = len(S)
    for r in range(1, n + 1):
        for idx in itertools.combinations(range(n), r):
            if _det([[S[i][j] for j in idx] for i in idx]) < 0:
                return False
    return True


def gaussiano_lineal(mu, S, A, b=None, trace: Trace | None = None) -> dict:
    """``Y = A·X + b`` con ``X ~ N(μ, Σ)``: ``μ_Y = Aμ + b``, ``Σ_Y = AΣAᵀ``."""
    trace = trace if trace is not None else Trace()
    mu = [_f(v, "μ") for v in mu]
    S = _mat(S)
    A = _mat(A)
    n = len(mu)
    if len(S) != n or any(len(f) != n for f in S) or any(len(f) != n for f in A):
        raise _error("BAD_INPUT", "dimensiones incompatibles")
    if any(S[i][j] != S[j][i] for i in range(n) for j in range(n)):
        raise _error("BAD_INPUT", "Σ no es simétrica")
    if not semidefinida_positiva(S):
        raise _error("BAD_INPUT", "Σ no es semidefinida positiva: no es una covarianza")
    trace.hipotesis("gauss.covarianza", "Σ simétrica y semidefinida positiva (menores "
                                        "principales ≥ 0)", "se cumple")
    bb = [_f(v, "b") for v in (b or [0] * len(A))]
    muY = [sum((A[i][k] * mu[k] for k in range(n)), Fraction(0)) + bb[i] for i in range(len(A))]
    SY = _mul(_mul(A, S), _t(A))
    trace.regla("gauss.lineal", f"μ_Y = Aμ + b = {[str(v) for v in muY]}; Σ_Y = AΣAᵀ = "
                                f"{[[str(v) for v in f] for f in SY]}",
                why="una transformación lineal de un vector gaussiano es gaussiana; la media "
                    "y la covarianza se transforman así por linealidad de la esperanza")
    # segundo camino: Cov(Yi, Yj) = Σ_k Σ_l a_ik a_jl σ_kl elemento a elemento
    for i in range(len(A)):
        for j in range(len(A)):
            c = sum((A[i][k] * A[j][l] * S[k][l] for k in range(n) for l in range(n)), Fraction(0))
            if c != SY[i][j]:
                raise _error("DISCREPANT", "AΣAᵀ por elementos no coincide")
    trace.verificacion("gauss.elementos", "Cov(Yᵢ, Yⱼ) = Σₖₗ aᵢₖ·aⱼₗ·σₖₗ elemento a elemento "
                                          "(exacto)")
    indep = [(i, j) for i in range(len(A)) for j in range(i + 1, len(A)) if SY[i][j] == 0]
    return {"media": muY, "cov": SY, "incorreladas": indep}


def gaussiano_condicional(mu, S, observadas: dict, trace: Trace | None = None) -> dict:
    """``X_a | X_b = x_b``: ``μ = μ_a + Σ_ab Σ_bb⁻¹ (x_b − μ_b)``,
    ``Σ = Σ_aa − Σ_ab Σ_bb⁻¹ Σ_ba`` (índices desde 1)."""
    trace = trace if trace is not None else Trace()
    mu = [_f(v, "μ") for v in mu]
    S = _mat(S)
    n = len(mu)
    b = sorted(int(k) - 1 for k in observadas)
    if any(not 0 <= i < n for i in b):
        raise _error("BAD_INPUT", "índice observado fuera de rango")
    a = [i for i in range(n) if i not in b]
    xb = [_f(observadas[str(i + 1)] if str(i + 1) in observadas else observadas[i + 1], "x")
          for i in b]
    Sab = [[S[i][j] for j in b] for i in a]
    Sbb = [[S[i][j] for j in b] for i in b]
    Saa = [[S[i][j] for j in a] for i in a]
    K = _mul(Sab, _inv(Sbb))
    media = [mu[a[r]] + sum((K[r][c] * (xb[c] - mu[b[c]]) for c in range(len(b))), Fraction(0))
             for r in range(len(a))]
    cov = [[Saa[r][s] - sum((K[r][c] * Sab[s][c] for c in range(len(b))), Fraction(0))
            for s in range(len(a))] for r in range(len(a))]
    trace.regla("gauss.condicional", f"μ_(a|b) = μ_a + Σ_ab·Σ_bb⁻¹·(x_b − μ_b) = "
                                     f"{[str(v) for v in media]}; Σ_(a|b) = Σ_aa − Σ_ab·Σ_bb⁻¹·Σ_ba "
                                     f"= {[[str(v) for v in f] for f in cov]}",
                why="la condicionada de un vector gaussiano es gaussiana; Σ_ab·Σ_bb⁻¹ es la "
                    "matriz de la estimación lineal óptima, que aquí es además la óptima")
    # segundo camino: el error X_a − E[X_a | X_b] es incorrelado con X_b
    for r in range(len(a)):
        for c in range(len(b)):
            v = Sab[r][c] - sum((K[r][k] * Sbb[k][c] for k in range(len(b))), Fraction(0))
            if v != 0:
                raise _error("DISCREPANT", "el error no es ortogonal a las observaciones")
    trace.verificacion("gauss.ortogonalidad", "Cov(X_a − K·X_b, X_b) = Σ_ab − K·Σ_bb = 0 "
                                              "(exacto)")
    return {"indices": [i + 1 for i in a], "media": media, "cov": cov, "K": K}


def densidad_gaussiana_2d(mu, S):
    """La densidad conjunta de un vector gaussiano 2D, para las curvas de nivel."""
    s11, s12, s22 = float(S[0][0]), float(S[0][1]), float(S[1][1])
    det = s11 * s22 - s12 * s12
    m1, m2 = float(mu[0]), float(mu[1])

    def f(x, y):
        dx, dy = x - m1, y - m2
        q = (s22 * dx * dx - 2 * s12 * dx * dy + s11 * dy * dy) / det
        return math.exp(-q / 2) / (2 * math.pi * math.sqrt(det))
    return f


# ---------------------------------------------------------------------------
# función generatriz de probabilidad (y la de momentos)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Generatriz:
    G: str            # G_X(z) = E[z^X]
    M: str            # M_X(t) = G_X(e^t)
    media: Fraction
    varianza: Fraction

    def texto(self) -> str:
        return (f"G(z) = {self.G}; M(t) = {self.M}; E[X] = G′(1) = {self.media}; "
                f"Var X = G″(1) + G′(1) − G′(1)² = {self.varianza}")


def generatriz(ley: str | None = None, parametros: dict | None = None,
               pmf: dict | None = None, trace: Trace | None = None) -> Generatriz:
    """G_X(z) = E[z^X] de una ley con nombre o de una pmf finita sobre enteros ≥ 0.

    E[X] = G′(1) y Var X = G″(1) + G′(1) − G′(1)². Segundo camino: se derivan G
    simbólicamente y se evalúan en z = 1, y el resultado se contrasta con la
    media y la varianza calculadas directamente (Σ k·p_k con la pmf, o la
    fórmula de la ley).
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import multiple_base
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_walk

    trace = trace if trace is not None else Trace()
    params = dict(parametros or {})
    if pmf is not None:
        ks: list[tuple[int, Fraction]] = []
        for k, v in dict(pmf).items():
            kk = Fraction(str(k))
            if kk.denominator != 1 or kk < 0:
                raise _error("BAD_INPUT", "la función generatriz de probabilidad pide valores enteros ≥ 0")
            ks.append((int(kk), probabilidad_base.fraccion(v, f"P(X = {k})")))
        if any(p < 0 for _, p in ks) or sum(p for _, p in ks) != 1:
            raise _error("BAD_INPUT", "las probabilidades son ≥ 0 y suman 1")
        ks.sort()
        G = " + ".join(f"{p}·z^{k}" for k, p in ks if p)
        media = sum(k * p for k, p in ks)
        varianza = sum(k * k * p for k, p in ks) - media ** 2
        trace.regla("generatriz.pmf", f"G(z) = Σ p_k z^k = {G}")
    else:
        nombre = probabilidad_distribuciones.ALIAS.get(str(ley or "").lower())
        if nombre == "binomial":
            n = int(probabilidad_base.fraccion(params.get("n"), "n"))
            p = probabilidad_base.fraccion(params.get("p"), "p")
            G, media, varianza = f"(1 - {p} + {p}*z)^{n}", n * p, n * p * (1 - p)
        elif nombre == "bernoulli":
            p = probabilidad_base.fraccion(params.get("p"), "p")
            G, media, varianza = f"1 - {p} + {p}*z", p, p * (1 - p)
        elif nombre == "poisson":
            lam = probabilidad_base.fraccion(params.get("lambda", params.get("λ")), "λ")
            G, media, varianza = f"exp({lam}*(z - 1))", lam, lam
        elif nombre == "geometrica":
            p = probabilidad_base.fraccion(params.get("p"), "p")
            desde = int(params.get("desde", 1))
            if desde not in (0, 1) or p <= 0:
                raise _error("BAD_INPUT", "geométrica: p > 0 y desde 0 (fracasos) o 1 (ensayos)")
            q = 1 - p
            if desde == 1:
                G, media = f"{p}*z/(1 - {q}*z)", 1 / p
            else:
                G, media = f"{p}/(1 - {q}*z)", q / p
            varianza = q / p ** 2
        else:
            raise _error("BAD_INPUT", "función generatriz: «pmf» finita o ley binomial, "
                         "bernoulli, poisson o geometrica")
        trace.regla("generatriz.ley", f"{nombre}: G(z) = {G}",
                    why="G_X(z) = E[z^X] de la ley, en forma cerrada")
    Gx = multiple_base.leer(G.replace("·", "*"))
    d1 = DM.differentiate(Gx, "z")
    d2 = DM.differentiate(d1, "z")
    g1 = mvexpr_evaluacion_especiales.valor_real(d1, {"z": 1.0})
    g2 = mvexpr_evaluacion_especiales.valor_real(d2, {"z": 1.0})
    var_g = g2 + g1 - g1 ** 2
    if abs(g1 - float(media)) > 1e-9 * max(1.0, abs(float(media))) or \
            abs(var_g - float(varianza)) > 1e-9 * max(1.0, abs(float(varianza))):
        raise _error("INTERNAL", "G′(1) o G″(1) no coinciden con la media o la varianza directas")
    trace.verificacion("generatriz.momentos",
                       f"G′(1) = {g1:.10g} = E[X]; G″(1) + G′(1) − G′(1)² = {var_g:.10g} = Var X")
    M = mvexpr_presentacion.text(multiple_integrando._limpio(mvexpr_walk.substitute(Gx, "z", expresiones_ast.Call("exp", (expresiones_ast.Sym("t"),)))))
    return Generatriz(mvexpr_presentacion.text(multiple_integrando._limpio(Gx)), M, media, varianza)


# ---------------------------------------------------------------------------
# competición de exponenciales, estimador lineal óptimo y E[X | Y] continua
# ---------------------------------------------------------------------------


def competicion_exponencial(tasas: list, trace: Trace | None = None) -> dict:
    """X_i ~ Exp(λ_i) independientes: min X_i ~ Exp(Σλ) y P(gana i) = λ_i/Σλ.

    Segundo camino: P(X_i sea el mínimo) = ∫₀^∞ λ_i e^{−λ_i t}·Π_{j≠i} e^{−λ_j t} dt
    integrada numéricamente (Simpson en [0, 40/Σλ]) frente a la fórmula exacta.
    """
    trace = trace if trace is not None else Trace()
    lam = [probabilidad_base.fraccion(v, f"λ_{i + 1}") for i, v in enumerate(tasas)]
    if len(lam) < 2 or any(v <= 0 for v in lam):
        raise _error("BAD_INPUT", "al menos dos tasas λ > 0")
    total = sum(lam)
    trace.regla("exp.minimo", f"P(min > t) = Π e^(−λ_i t) = e^(−{total}t) ⇒ min ~ Exp({total})",
                why="independencia: el mínimo supera t solo si todas lo superan")
    gana = [v / total for v in lam]
    trace.regla("exp.gana", "P(X_i = min) = λ_i/Σλ = " + ", ".join(map(str, gana)))
    T = 40.0 / float(total)
    n = 4000
    h = T / n
    for i, li in enumerate(lam):
        def g(t, li=float(li)):
            return li * math.exp(-float(total) * t)
        s = g(0) + g(T) + sum((4 if k % 2 else 2) * g(k * h) for k in range(1, n))
        if abs(s * h / 3 - float(gana[i])) > 1e-6:
            raise _error("INTERNAL", "la integral no confirma P(gana i)")
    trace.verificacion("exp.gana_integral", "∫ λ_i e^(−Σλ t) dt coincide con λ_i/Σλ")
    return {"tasa_min": total, "media_min": 1 / total, "gana": gana}


def lmmse(media_x, media_y: list, cov_xy: list, cov_yy: list, var_x,
          trace: Trace | None = None) -> dict:
    """Estimador lineal óptimo X̂ = μ_X + hᵀ(Y − μ_Y) con Σ_YY·h = Σ_YX.

    ECM = σ²_X − hᵀΣ_YX. Segundo camino: principio de ortogonalidad,
    Cov(X − X̂, Y_j) = Σ_XY_j − (Σ_YY·h)_j = 0 exactamente, y ECM ≥ 0.
    """
    from academic_core.domain.circuits.mathlab import gram_schmidt_proyectores

    trace = trace if trace is not None else Trace()
    my = [probabilidad_base.fraccion(v, "μ_Y") for v in media_y]
    cxy = [probabilidad_base.fraccion(v, "Σ_XY") for v in cov_xy]
    Cyy = [[probabilidad_base.fraccion(v, "Σ_YY") for v in f] for f in cov_yy]
    mx_, vx = probabilidad_base.fraccion(media_x, "μ_X"), probabilidad_base.fraccion(var_x, "σ²_X")
    n = len(my)
    if not (len(cxy) == n and len(Cyy) == n and all(len(f) == n for f in Cyy)):
        raise _error("BAD_INPUT", "dimensiones de μ_Y, Σ_XY y Σ_YY incoherentes")
    if any(Cyy[i][j] != Cyy[j][i] for i in range(n) for j in range(n)):
        raise _error("BAD_INPUT", "Σ_YY tiene que ser simétrica")
    try:
        h = gram_schmidt_proyectores.cramer(Cyy, cxy, trace)
    except Exception as exc:   # Σ_YY singular: Y redundante
        raise _error("BAD_INPUT", "Σ_YY singular: alguna Y es combinación de las otras") from exc
    ecm = vx - sum(a * b for a, b in zip(h, cxy))
    for j in range(n):
        if cxy[j] - sum(Cyy[j][k] * h[k] for k in range(n)) != 0:
            raise _error("INTERNAL", "no se cumple el principio de ortogonalidad")
    if ecm < 0:
        raise _error("BAD_INPUT", "ECM < 0: las covarianzas no son coherentes")
    trace.verificacion("lmmse.ortogonalidad", "Cov(X − X̂, Y) = 0 para cada Y; ECM ≥ 0")
    const = mx_ - sum(a * b for a, b in zip(h, my))
    return {"h": h, "constante": const, "ecm": ecm}


def esperanza_condicional(densidad: str, desde: str, hasta: str, y_valor=None,
                          trace: Trace | None = None) -> dict:
    """E[X | Y = y] = ∫ x·f(x, y) dx / ∫ f(x, y) dx sobre el soporte de X dado y.

    Las dos integrales se hacen exactas con el motor (los límites pueden depender
    de y). Segundo camino: en un y de prueba, el cociente de Simpson numérico.
    """
    from academic_core.domain.circuits.mathlab import contrato as C
    from academic_core.domain.circuits.mathlab import expresiones_ast
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_walk

    trace = trace if trace is not None else Trace()

    def integra(expr):
        r = C.calcular(C.Peticion("integrar", {"expr": expr, "var": "x",
                                               "desde": str(desde), "hasta": str(hasta)}))
        return mvexpr_parser.parse(str(r.exacto).replace("·", "*").replace("²", "^2").replace("³", "^3"))

    f = str(densidad)
    num = integra(f"x*({f})")
    den = integra(f)
    from academic_core.domain.circuits.mathlab import multiple_base
    from academic_core.domain.circuits.mathlab import multiple_integrando
    E = multiple_integrando._limpio(expresiones_ast.Div(num, den))
    trace.regla("condicional.cociente", f"∫x·f dx = {mvexpr_presentacion.text(num)}; f_Y(y) = ∫f dx = "
                f"{mvexpr_presentacion.text(den)}; E[X|Y=y] = {mvexpr_presentacion.text(E)}",
                why="la condicional es f(x, y)/f_Y(y); su media es el cociente")
    # segundo camino numérico en un y interior
    fx = mvexpr_parser.parse(f)
    ys = [y_valor] if y_valor is not None else ["1/2", "1/3"]
    mirados = 0
    for yv in ys:
        yf = float(Fraction(str(yv)))
        a = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(str(desde)), {"y": yf})
        b = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(str(hasta)), {"y": yf})
        if a is None or b is None or not b > a:
            if y_valor is not None:
                raise _error("BAD_INPUT", f"con y = {yv}, x no puede ir de {desde} a {hasta}")
            continue
        n = 2000
        h = (b - a) / n
        def w(k):
            return 1 if k in (0, n) else (4 if k % 2 else 2)
        pts = [a + k * h for k in range(n + 1)]
        vf = [mvexpr_evaluacion_especiales.valor_real(fx, {"x": x, "y": yf}) or 0.0 for x in pts]
        if min(vf) < 0:
            raise _error("BAD_INPUT", f"no es una densidad: con y = {yv} toma valores negativos")
        I0 = sum(w(k) * vf[k] for k in range(n + 1))
        I1 = sum(w(k) * pts[k] * vf[k] for k in range(n + 1))
        if I0 > 0:
            ev = mvexpr_evaluacion_especiales.valor_real(E, {"y": yf})
            if ev is None or abs(ev - I1 / I0) > 1e-6 * max(1.0, abs(ev)):
                raise _error("INTERNAL", "E[X|Y] no coincide con la cuadratura")
            trace.verificacion("condicional.numerico", f"y = {yv}: cuadratura {I1 / I0:.8g}")
            mirados += 1
    if not mirados:
        raise _error("UNSUPPORTED", "la esperanza condicionada no se ha podido comprobar en ningún y")
    valor = None
    if y_valor is not None:
        valor = mvexpr_presentacion.text(multiple_integrando._limpio(mvexpr_walk.substitute(E, "y", multiple_base.leer(str(y_valor)))))
    return {"E": mvexpr_presentacion.text(E), "f_Y": mvexpr_presentacion.text(den), "valor": valor}


# ---------------------------------------------------------------------------


def distribucion_trinomial(n: int, p1, p2, k: int | None = None, m: int | None = None,
                           trace: Trace | None = None) -> dict:
    """Distribución Trinomial (X, Y) con parámetros (n, p₁, p₂):

    - Marginales: X ~ Binomial(n, p₁), Y ~ Binomial(n, p₂).
    - Covarianza exacta: Cov(X, Y) = −n·p₁·p₂ (siempre negativa).
    - Condicionada: Y | X = k ~ Binomial(n − k, p₂ / (1 − p₁)).
    - Segundo camino: suma exhaustiva sobre el símplex discreto y covarianza por definición.
    """
    trace = trace if trace is not None else Trace()
    n_val = int(probabilidad_base.fraccion(n, "n"))
    p1_val = probabilidad_base.fraccion(p1, "p1")
    p2_val = probabilidad_base.fraccion(p2, "p2")
    if n_val < 1:
        raise _error("BAD_INPUT", "n ≥ 1")
    if p1_val < 0 or p2_val < 0 or p1_val + p2_val > 1:
        raise _error("BAD_INPUT", "p1 ≥ 0, p2 ≥ 0 y p1 + p2 ≤ 1")
    p3_val = 1 - p1_val - p2_val
    cov = -n_val * p1_val * p2_val
    var_x = n_val * p1_val * (1 - p1_val)
    var_y = n_val * p2_val * (1 - p2_val)
    rho = (float(cov) / math.sqrt(float(var_x * var_y))) if var_x > 0 and var_y > 0 else 0.0
    trace.metodo("trinomial.marginales", f"X ~ Binomial({n_val}, {p1_val}), Y ~ Binomial({n_val}, {p2_val})",
                 why="cada categoría individual agrupa a las demás en el complementario")
    trace.regla("trinomial.covarianza", f"Cov(X, Y) = −n·p₁·p₂ = {cov}; ρ = {rho:.6g}",
                 why="las componentes compiten por un total fijo de n ensayos: covarianza siempre negativa")
    resultado = {
        "n": n_val, "p1": p1_val, "p2": p2_val, "p3": p3_val,
        "media_x": n_val * p1_val, "media_y": n_val * p2_val,
        "var_x": var_x, "var_y": var_y,
        "cov": cov, "rho": rho,
    }
    if k is not None:
        kv = int(probabilidad_base.fraccion(k, "k"))
        if not 0 <= kv <= n_val:
            raise _error("BAD_INPUT", f"k debe estar entre 0 y n = {n_val}")
        p_cond = p2_val / (1 - p1_val) if p1_val < 1 else Fraction(0)
        n_cond = n_val - kv
        resultado["condicionada"] = {
            "dist": "binomial", "n": n_cond, "p": p_cond,
            "media": n_cond * p_cond, "varianza": n_cond * p_cond * (1 - p_cond),
        }
        trace.metodo("trinomial.condicionada", f"Y | X = {kv} ~ Binomial({n_cond}, {p_cond})",
                     why="dado que X toma k ensayos, los n − k restantes se reparten entre Y y el resto")
    if k is not None and m is not None:
        mv = int(probabilidad_base.fraccion(m, "m"))
        if mv < 0 or kv + mv > n_val:
            prob_km = Fraction(0)
        else:
            c = math.factorial(n_val) // (math.factorial(kv) * math.factorial(mv) * math.factorial(n_val - kv - mv))
            prob_km = Fraction(c) * (p1_val ** kv) * (p2_val ** mv) * (p3_val ** (n_val - kv - mv))
        resultado["prob"] = prob_km
        trace.regla("trinomial.prob", f"P(X = {kv}, Y = {mv}) = {prob_km}")
    # segundo camino: suma sobre el símplex si n ≤ 40
    if n_val <= 40:
        suma_p = Fraction(0)
        s_xy = Fraction(0)
        for i in range(n_val + 1):
            for j in range(n_val - i + 1):
                comb = math.factorial(n_val) // (math.factorial(i) * math.factorial(j) * math.factorial(n_val - i - j))
                pij = Fraction(comb) * (p1_val ** i) * (p2_val ** j) * (p3_val ** (n_val - i - j))
                suma_p += pij
                s_xy += pij * i * j
        if suma_p != 1:
            raise _error("DISCREPANT", f"la suma de probabilidades del símplex da {suma_p} ≠ 1")
        cov_directa = s_xy - (n_val * p1_val) * (n_val * p2_val)
        if cov_directa != cov:
            raise _error("DISCREPANT", f"covarianza por suma {cov_directa} ≠ {cov}")
        trace.verificacion("trinomial.simplex", f"suma sobre el símplex = {suma_p} y Cov = {cov_directa} (exacto en ℚ)")
    return resultado


# ---------------------------------------------------------------------------
# decisión de hipótesis y umbral óptimo de Bayes (MAP)
# ---------------------------------------------------------------------------


def decision_bayes_umbral(e: dict, trace: Trace | None = None) -> dict:
    """Decisión de hipótesis binaria y umbral óptimo de Bayes (MAP):

    Dos hipótesis H_A y H_B con densidades de tiempo de vida / señal continuas f_A(t) y f_B(t)
    y probabilidades a priori P(A), P(B):
    - Regla de decisión: decidir B si t > t*, decidir A si t <= t*.
    - Probabilidad de error en función de t:
      P(E(t)) = P(A) · P(t > t* | A) + P(B) · P(t <= t* | B)
              = P(A) · (1 - F_A(t)) + P(B) · F_B(t).
    - Umbral óptimo t*: anular la derivada dP(E)/dt = -P(A) f_A(t) + P(B) f_B(t) = 0
      <=> P(A) f_A(t*) = P(B) f_B(t*) (criterio MAP / razón de verosimilitud).
    - Para densidades exponenciales f_A(t) = λ_A e^(-λ_A t), f_B(t) = λ_B e^(-λ_B t):
      t* = ln( (P(A) λ_A) / (P(B) λ_B) ) / (λ_A - λ_B).
    """
    trace = trace if trace is not None else Trace()
    modelo = str(e.get("modelo", "exponencial")).lower()
    pA = float(probabilidad_base.fraccion(e.get("pA", e.get("p_a", "1/2")), "P(A)"))
    pB = float(probabilidad_base.fraccion(e.get("pB", e.get("p_b", 1 - pA)), "P(B)"))
    if abs(pA + pB - 1.0) > 1e-9:
        raise _error("BAD_INPUT", f"P(A) + P(B) = {pA + pB} != 1")
    trace.hipotesis("decision_bayes.prioris", f"probabilidades a priori P(A) = {pA:.4g}, P(B) = {pB:.4g}", "se asume")
    if "exp" in modelo:
        lam_a = float(probabilidad_distribuciones._positivo(e.get("lambda_a", e.get("lam_a", 1)), "λ_A"))
        lam_b = float(probabilidad_distribuciones._positivo(e.get("lambda_b", e.get("lam_b", 2)), "λ_B"))
        if abs(lam_a - lam_b) < 1e-9:
            raise _error("BAD_INPUT", "las tasas λ_A y λ_B deben ser distintas para determinar un umbral")
        arg_ln = (pA * lam_a) / (pB * lam_b)
        if arg_ln <= 0:
            raise _error("BAD_INPUT", "el cociente de verosimilitudes ponderadas debe ser > 0")
        t_opt = math.log(arg_ln) / (lam_a - lam_b)
        if t_opt < 0:
            trace.aviso("decision_bayes.umbral_negativo", f"el umbral analítico {t_opt:.4g} < 0: en [0, ∞) el óptimo se trunca a 0")
            t_opt_efectivo = 0.0
        else:
            t_opt_efectivo = t_opt
        trace.metodo("decision_bayes.umbral",
                     f"dP(E)/dt = 0 ⇔ P(A)·f_A(t*) = P(B)·f_B(t*) ⇒ t* = {t_opt_efectivo:.6g}",
                     why="el umbral que minimiza la probabilidad de error iguala las densidades ponderadas a priori (criterio MAP)")
        if lam_a < lam_b:
            # f_B decae más rápido (tiempos menores bajo B): decide B si t < t*, A si t >= t*
            err_a = 1.0 - math.exp(-lam_a * t_opt_efectivo)
            err_b = math.exp(-lam_b * t_opt_efectivo)
            def pe_func(t_val):
                return pA * (1.0 - math.exp(-lam_a * t_val)) + pB * math.exp(-lam_b * t_val)
        else:
            # f_A decae más rápido (tiempos menores bajo A): decide A si t < t*, B si t >= t*
            err_a = math.exp(-lam_a * t_opt_efectivo)
            err_b = 1.0 - math.exp(-lam_b * t_opt_efectivo)
            def pe_func(t_val):
                return pA * math.exp(-lam_a * t_val) + pB * (1.0 - math.exp(-lam_b * t_val))
        pe_val = pA * err_a + pB * err_b
        t_max = 10.0 / min(lam_a, lam_b)
        lo, hi = 0.0, t_max
        for _ in range(150):
            m1 = lo + (hi - lo) * 0.381966
            m2 = lo + (hi - lo) * 0.618034
            if pe_func(m1) < pe_func(m2):
                hi = m2
            else:
                lo = m1
        t_num = (lo + hi) / 2.0
        if abs(t_num - t_opt_efectivo) > 1e-4:
            raise _error("DISCREPANT", f"mínimo numérico de P(E) en t={t_num:.5g} discrepa de t*={t_opt_efectivo:.5g}")
        trace.verificacion("decision_bayes.aurea", f"mínimo numérico de P(E(t)) por sección áurea en t* ≈ {t_num:.6g} (coincide exacto)")
        trace.regla("decision_bayes.prob_error_minima", f"probabilidad de error mínima: P(E*) = {pe_val:.6g}")
        return {
            "modelo": "exponencial",
            "t_optimo": t_opt_efectivo,
            "P_error_min": pe_val,
            "lambda_A": lam_a, "lambda_B": lam_b,
            "P_A": pA, "P_B": pB,
            "P_error_dado_A": err_a,
            "P_error_dado_B": err_b,
        }
    raise _no(f"modelo continuo «{modelo}» para decisión de Bayes")
