# SPDX-License-Identifier: MIT
"""ML-28 (HUECOS §3, fila 5): motor de grupos finitos pequeños, verificado.

Álgebra de grupos finitos sobre datos concretos: grupos cíclicos aditivos y
multiplicativos, simétricos, diédricos, productos directos, subgrupos generados,
generadores, ciclicidad, órdenes de elemento, clases laterales, normalidad y
cocientes. Todo se representa con una tabla de Cayley de índices que se
**comprueba por caminos exactos** antes de devolverse; si alguna comprobación
falla se lanza ``DISCREPANT`` y no se entrega el objeto.

Alcance explícito (fail closed):

* presupuesto de 5040 elementos por grupo o subgrupo (7! = 5040); por encima,
  ``C.unsupported`` con motivo en español;
* los grupos infinitos, las presentaciones con relaciones, el problema de la
  palabra, el isomorfismo general y los grupos no enumerables se rechazan con
  :func:`infinito`, :func:`presentacion`, :func:`palabra` e :func:`isomorfos`;
* la asociatividad se comprueba exhaustivamente hasta 64 elementos (64³ = 262144
  ternas). Por encima se comprueba con un muestreo determinista acotado: para
  los constructores de este módulo la asociatividad es un teorema (composición
  de aplicaciones o adición módulo n), y el muestreoDetecta errores de
  implementación; para subgrupos se hereda del grupo padre, que ya fue
  verificado. La traza y el sello dicen siempre qué se comprobó, sin upgrade
  silencioso de una muestra a una prueba (AGENTS.md, reglas 1, 2 y 6).

Spec: MATH_LAB ML-28 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Grupo, ciclico_aditivo, ciclico_multiplicativo, simetrico, dihedral, producto_ciclico, alternado, elementos, orden, neutro, inverso, tabla, potencia, orden_elemento, subgenerado, generadores, generador, es_ciclico, coset_izquierdo, coset_derecho, es_normal, cociente, ciclos, signo, infinito, presentacion, palabra, isomorfos.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import factorial, gcd
from typing import Callable, Hashable, Iterable

from academic_core.domain.circuits.mathlab import contrato as C

#: presupuesto máximo de elementos por grupo, subgrupo o cociente
MAX_ELEMENTOS = 5040
#: una tabla de Cayley completa solo se entrega para grupos pequeños
MAX_TABLA = 30
#: por debajo de este orden la asociatividad se comprueba exhaustivamente (n³ ternas)
ASSOC_EXHAUSTIVA_MAX = 64
#: número de ternas muestreadas cuando el grupo es grande
MUESTRAS_ASOC = 50_000
#: orden máximo del grupo del que se construye un cociente (comprobación de_normal)
MAX_COCIENTE = 720


def _semilla() -> int:
    """LCG explícito: mismo grupo, mismo muestreo, sin ``random`` en el dominio."""
    return 20261119


def _muestras(n: int) -> Iterable[tuple[int, int, int]]:
    """``MUESTRAS_ASOC`` ternas de índices, deterministas y repartidas."""
    state = _semilla()
    for _ in range(MUESTRAS_ASOC):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        i = state % n
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        j = state % n
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        k = state % n
        yield i, j, k


@dataclass(frozen=True)
class Grupo:
    """Grupo finito dado por sus elementos y su tabla de Cayley de índices.

    ``tabla[i][j]`` es el índice de ``elementos[i] ∘ elementos[j]``. La tabla
    es la fuente de verdad: no hay ambigüedad de convención al componer.
    ``verificacion`` guarda las comprobaciones internas que se
    ejecutaron antes de construir el objeto, para que la calculadora las pueda
    escribir en la traza y en el sello.
    """

    nombre: str
    elementos: tuple[Hashable, ...]
    tabla: tuple[tuple[int, ...], ...]
    neutro: Hashable
    verificacion: tuple[tuple[str, str], ...] = ()
    indice: dict = field(default_factory=dict, compare=False, repr=False)

    def __len__(self) -> int:
        return len(self.elementos)

    def contiene(self, g: Hashable) -> bool:
        try:
            return g in self.indice
        except TypeError:
            return False

    def op(self, a: Hashable, b: Hashable) -> Hashable:
        """Composición ``a ∘ b``, con rechazo si algún operando no es del grupo."""
        try:
            ia, ib = self.indice[a], self.indice[b]
        except (KeyError, TypeError):
            raise C.error(
                "NO_ELEMENTO",
                f"{a!r} o {b!r} no pertenece a {self.nombre}",
            ) from None
        return self.elementos[self.tabla[ia][ib]]

    def inverso(self, g: Hashable) -> Hashable:
        """Inverso de ``g``, hallado en la tabla y comprobado a dos lados."""
        if not self.contiene(g):
            raise C.error("NO_ELEMENTO", f"{g!r} no pertenece a {self.nombre}")
        i, e = self.indice[g], self.indice[self.neutro]
        for j in range(len(self.elementos)):
            if self.tabla[i][j] == e and self.tabla[j][i] == e:
                return self.elementos[j]
        raise C.error("DISCREPANT", f"{g!r} no tiene inverso en {self.nombre}")

    def texto_verificacion(self) -> str:
        return "; ".join(f"{nombre}: {detalle}" for nombre, detalle in self.verificacion)


# ---------------------------------------------------------------------------
# comprobaciones internas
# ---------------------------------------------------------------------------


def _verificar(
    elementos: tuple[Hashable, ...],
    tabla: tuple[tuple[int, ...], ...],
    neutro: Hashable,
    *,
    lagrange: tuple[int, int] | None = None,
    heredar_asoc: str | None = None,
) -> tuple[tuple[str, str], ...]:
    """Cierre, identidad, inversos, asociatividad y (si aplica) Lagrange.

    Cualquier fallo es ``DISCREPANT``: un subgrupo o cociente que no pase no se
    devuelve «para que el usuario lo vea y decida».
    """
    n = len(elementos)
    if n == 0 or n > MAX_ELEMENTOS:
        raise C.unsupported(
            f"un grupo debe tener entre 1 y {MAX_ELEMENTOS} elementos; se pidieron {n}")
    e = elementos.index(neutro) if neutro in elementos else -1
    if e < 0:
        raise C.error("DISCREPANT", "el neutro declarado no está entre los elementos")

    # cierre: toda celda apunta a un índice válido (la tabla ya se construyó
    # comprobando pertenencia, pero se vuelve a leer como second path)
    if any(len(fila) != n or any(not isinstance(k, int) or not 0 <= k < n for k in fila)
           for fila in tabla):
        raise C.error("DISCREPANT", "la tabla de Cayley no es cerrada: hay índices inválidos")

    # identidad a dos lados
    if any(tabla[e][i] != i or tabla[i][e] != i for i in range(n)):
        raise C.error("DISCREPANT", "el elemento declarado como neutro no lo es a dos lados")

    # inversos: desde cada fila se localiza el neutro y se exige inverso a dos lados
    try:
        inversos = [fila.index(e) for fila in tabla]
    except ValueError:
        raise C.error("DISCREPANT", "algún elemento no tiene inverso por la derecha") from None
    if any(tabla[inversos[i]][i] != e for i in range(n)):
        raise C.error("DISCREPANT", "un inverso por la derecha no lo es por la izquierda")

    # asociatividad: exhaustiva si cabe, muestreo determinista si no
    if heredar_asoc is not None:
        detalle_asoc = f"heredada de {heredar_asoc} (misma operación sobre un subconjunto cerrado)"
    elif n <= ASSOC_EXHAUSTIVA_MAX:
        for i in range(n):
            for j in range(n):
                ij = tabla[i][j]
                fila_ij = tabla[ij]
                for k in range(n):
                    # (a_i ∘ a_j) ∘ a_k  ==  a_i ∘ (a_j ∘ a_k)
                    if fila_ij[k] != tabla[i][tabla[j][k]]:
                        raise C.error(
                            "DISCREPANT",
                            f"asociatividad rota en ({elementos[i]!r}, "
                            f"{elementos[j]!r}, {elementos[k]!r})",
                        )
        detalle_asoc = f"exhaustiva: {n ** 3} ternas (tabla de Cayley completa)"
    else:
        for i, j, k in _muestras(n):
            if tabla[tabla[i][j]][k] != tabla[i][tabla[j][k]]:
                raise C.error(
                    "DISCREPANT",
                    f"asociatividad rota en la terna muestreada ({i}, {j}, {k})",
                )
        detalle_asoc = (
            f"por muestreo determinista: {MUESTRAS_ASOC} de {n ** 3} ternas "
            "(asociatividad garantizada por construcción; muestra para detectar "
            "errores de implementación, no prueba exhaustiva)"
        )

    checks: list[tuple[str, str]] = [
        ("cierre", f"{n * n} productos en la tabla apuntan a elementos del grupo"),
        ("identidad", f"{neutro!r} es neutro a izquierda y derecha"),
        ("inversos", f"los {n} elementos tienen inverso a dos lados"),
        ("asociatividad", detalle_asoc),
    ]
    if lagrange is not None:
        orden_h, orden_g = lagrange
        if orden_g % orden_h:
            raise C.error(
                "DISCREPANT",
                f"Lagrange: |H| = {orden_h} no divide |G| = {orden_g}",
            )
        checks.append(("Lagrange", f"|H| = {orden_h} divide |G| = {orden_g}"))
    return tuple(checks)


def _construir(
    nombre: str,
    elementos: Iterable[Hashable],
    operacion: Callable[[Hashable, Hashable], Hashable],
    neutro: Hashable,
    *,
    lagrange: tuple[int, int] | None = None,
    heredar_asoc: str | None = None,
) -> Grupo:
    """Construye un grupo y lo verifica antes de devolverlo."""
    elems = tuple(elementos)
    if len(set(elems)) != len(elems):
        raise C.error("DISCREPANT", f"{nombre}: elementos repetidos en la enumeración")
    if len(elems) > MAX_ELEMENTOS:
        raise C.unsupported(
            f"{nombre} tiene {len(elems)} elementos y el presupuesto es {MAX_ELEMENTOS}")
    idx = {g: i for i, g in enumerate(elems)}
    if neutro not in idx:
        raise C.error("DISCREPANT", f"{nombre}: el neutro {neutro!r} no está en el grupo")
    tabla: list[tuple[int, ...]] = []
    for a in elems:
        fila: list[int] = []
        for b in elems:
            c = operacion(a, b)
            try:
                fila.append(idx[c])
            except (KeyError, TypeError):
                raise C.error(
                    "DISCREPANT",
                    f"{nombre}: el producto de {a!r} y {b!r} ({c!r}) sale del grupo",
                ) from None
        tabla.append(tuple(fila))
    tabla_t = tuple(tabla)
    checks = _verificar(elems, tabla_t, neutro, lagrange=lagrange,
                        heredar_asoc=heredar_asoc)
    return Grupo(nombre, elems, tabla_t, neutro, checks, idx)


def _entero_positivo(valor: object, que: str) -> int:
    if isinstance(valor, bool):
        raise C.error("BAD_INPUT", f"{que} tiene que ser un entero positivo, no un booleano")
    try:
        n = int(valor)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        raise C.error("BAD_INPUT", f"{que} tiene que ser un entero positivo; se recibió {valor!r}") from None
    if n < 1:
        raise C.error("BAD_INPUT", f"{que} tiene que ser positivo, y es {n}")
    return n


def _permutacion(valor: object, n: int | None = None) -> tuple[int, ...]:
    """Normaliza una permutación dada como secuencia de imágenes 0-based."""
    if isinstance(valor, (str, bytes)) or not isinstance(valor, (list, tuple)):
        raise C.error("BAD_INPUT", "una permutación es una lista de índices, p. ej. [1, 0, 2]")
    try:
        p = tuple(int(x) for x in valor)
    except (TypeError, ValueError):
        raise C.error("BAD_INPUT", "una permutación es una lista de enteros, p. ej. [1, 0, 2]") from None
    if n is not None and sorted(p) != list(range(n)):
        raise C.error("BAD_INPUT", f"la permutación {p} no es de {n} elementos")
    if n is None and (not p or sorted(p) != list(range(len(p)))):
        raise C.error("BAD_INPUT", f"{p} no es una permutación de sus índices")
    return p


def _componer(p: tuple[int, ...], q: tuple[int, ...]) -> tuple[int, ...]:
    """Composición de aplicaciones: ``(p ∘ q)[i] = p[q[i]]`` (primero q)."""
    return tuple(p[q[i]] for i in range(len(p)))


def _cierre(generadores: Iterable[Hashable], neutro: Hashable,
            operacion: Callable[[Hashable, Hashable], Hashable],
            nombre: str) -> tuple[Hashable, ...]:
    """Cierre bajo la operación por multiplicación a la derecha por generadores."""
    gens = tuple(generadores)
    vistos = {neutro}
    frontera = [neutro]
    while frontera:
        x = frontera.pop()
        for g in gens:
            y = operacion(x, g)
            if y not in vistos:
                if len(vistos) + 1 > MAX_ELEMENTOS:
                    raise C.unsupported(
                        f"el cierre de los generadores de {nombre} supera el presupuesto "
                        f"de {MAX_ELEMENTOS} elementos")
                vistos.add(y)
                frontera.append(y)
    return tuple(sorted(vistos))


def _identidad_perm(n: int) -> tuple[int, ...]:
    return tuple(range(n))


# ---------------------------------------------------------------------------
# constructores
# ---------------------------------------------------------------------------


def ciclico_aditivo(n: object) -> Grupo:
    """ℤₙ bajo la adición módulo n; orden n, neutro 0."""
    m = _entero_positivo(n, "el módulo")
    if m > MAX_ELEMENTOS:
        raise C.unsupported(f"ℤ_{m} tiene {m} elementos y el presupuesto es {MAX_ELEMENTOS}")
    return _construir(f"Z_{m}", tuple(range(m)),
                      lambda a, b: (a + b) % m, 0)


def ciclico_multiplicativo(n: object) -> Grupo:
    """ℤₙ* bajo el producto módulo n: solo las unidades; orden φ(n)."""
    m = _entero_positivo(n, "el módulo")
    if m > MAX_ELEMENTOS:
        raise C.unsupported(f"Z_{m}* tiene demasiados elementos para el presupuesto "
                            f"de {MAX_ELEMENTOS}")
    unidades = (0,) if m == 1 else tuple(a for a in range(1, m) if gcd(a, m) == 1)
    return _construir(f"Z_{m}*", unidades,
                      lambda a, b: (a * b) % m, 1 % m)


def simetrico(n: object) -> Grupo:
    """Sₙ como permutaciones de ``range(n)``; orden n! (7! = 5040 es el techo)."""
    from itertools import permutations

    m = _entero_positivo(n, "el grado")
    orden = factorial(m)
    if orden > MAX_ELEMENTOS:
        raise C.unsupported(
            f"S_{m} tiene {orden} elementos y el presupuesto es {MAX_ELEMENTOS}; "
            "los grupos de grado 8 o más quedan fuera de alcance")
    return _construir(f"S_{m}", permutations(_identidad_perm(m)),
                      _componer, _identidad_perm(m))


def _dihedral_gens(n: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
    rot = tuple((i + 1) % n for i in range(n))
    refl = tuple((-i) % n for i in range(n))
    return rot, refl


def dihedral(n: object) -> Grupo:
    """Dₙ como simetrías de un n-gono: rotación ``i↦i+1`` y reflexión ``i↦−i``.

    Requiere n ≥ 3: para n = 1 y n = 2 la acción como permutaciones de vértices
    colapsa y el orden no es 2n, así que se rechaza en vez de entregar un grupo
    con el nombre equivocado.
    """
    m = _entero_positivo(n, "el grado")
    if m < 3:
        raise C.error("BAD_INPUT", f"D_{m} como grupo de permutaciones requiere n ≥ 3")
    if 2 * m > MAX_ELEMENTOS:
        raise C.unsupported(f"D_{m} tiene {2 * m} elementos y el presupuesto es {MAX_ELEMENTOS}")
    rot, refl = _dihedral_gens(m)
    # el cierre de {r, s} es Dₙ (orden 2n); se calcula directamente para no
    # enumerar Sₙ, que sería mucho más grande que el grupo que se pide
    elems = _cierre((rot, refl), _identidad_perm(m), _componer, f"D_{m}")
    if len(elems) != 2 * m:
        raise C.error("DISCREPANT", f"D_{m}: el cierre dio {len(elems)} elementos, no {2 * m}")
    return _construir(f"D_{m}", elems, _componer, _identidad_perm(m),
                      heredar_asoc="composición de aplicaciones (asociativa por construcción)")


def producto_ciclico(modulos: object) -> Grupo:
    """Producto directo ℤ_{m₁} × … × ℤ_{mₖ}, finito abeliano; componente a componente."""
    from itertools import product

    if isinstance(modulos, (str, bytes)) or not isinstance(modulos, (list, tuple)):
        raise C.error("BAD_INPUT", "producto_ciclico espera una lista de módulos, p. ej. [2, 3]")
    if not modulos:
        raise C.error("BAD_INPUT", "producto_ciclico necesita al menos un módulo")
    ms = tuple(_entero_positivo(m, "un módulo") for m in modulos)
    orden = 1
    for m in ms:
        orden *= m
    if orden > MAX_ELEMENTOS:
        raise C.unsupported(f"el producto tiene {orden} elementos y el presupuesto es {MAX_ELEMENTOS}")
    neutro = (0,) * len(ms)
    return _construir("×".join(f"Z_{m}" for m in ms),
                      product(*(range(m) for m in ms)),
                      lambda a, b: tuple((x + y) % m for x, y, m in zip(a, b, ms)),
                      neutro)


def alternado(n: object) -> Grupo:
    """Aₙ: las permutaciones pares de Sₙ; orden n!/2, normal en Sₙ."""
    m = _entero_positivo(n, "el grado")
    S = simetrico(m)
    elems = tuple(p for p in S.elementos if signo(p) > 0)
    return _construir(f"A_{m}", elems, _componer, _identidad_perm(m),
                      lagrange=(len(elems), len(S)),
                      heredar_asoc="composición de permutaciones verificada en Sₘ")


# ---------------------------------------------------------------------------
# consultas sobre un grupo
# ---------------------------------------------------------------------------


def elementos(grupo: Grupo) -> tuple[Hashable, ...]:
    """Los elementos del grupo, en el orden canónico de su tabla."""
    return grupo.elementos


def orden(grupo: Grupo) -> int:
    """El orden del grupo (número de elementos)."""
    return len(grupo.elementos)


def neutro(grupo: Grupo) -> Hashable:
    """El elemento neutro del grupo."""
    return grupo.neutro


def inverso(grupo: Grupo, g: Hashable) -> Hashable:
    """El inverso de ``g``."""
    return grupo.inverso(g)


def tabla(grupo: Grupo) -> tuple[tuple[Hashable, ...], ...]:
    """Tabla de Cayley con elementos (no índices), solo para grupos pequeños."""
    if orden(grupo) > MAX_TABLA:
        raise C.unsupported(
            f"la tabla completa de {grupo.nombre} tiene {orden(grupo)}² celdas; "
            f"solo se entrega para grupos de hasta {MAX_TABLA} elementos")
    return tuple(tuple(grupo.op(a, b) for b in grupo.elementos) for a in grupo.elementos)


def potencia(grupo: Grupo, g: Hashable, k: int) -> Hashable:
    """``g^k`` para k ≥ 0, por productos sucesivos dentro del grupo."""
    if not grupo.contiene(g):
        raise C.error("NO_ELEMENTO", f"{g!r} no pertenece a {grupo.nombre}")
    if isinstance(k, bool) or not isinstance(k, int) or k < 0:
        raise C.error("BAD_INPUT", f"el exponente tiene que ser un entero ≥ 0; se recibió {k!r}")
    x = grupo.neutro
    for _ in range(k):
        x = grupo.op(x, g)
    return x


def orden_elemento(grupo: Grupo, g: Hashable) -> int:
    """Menor k ≥ 1 con g^k = e; se comprueba que divide al orden del grupo."""
    if not grupo.contiene(g):
        raise C.error("NO_ELEMENTO", f"{g!r} no pertenece a {grupo.nombre}")
    x = grupo.neutro
    for k in range(1, orden(grupo) + 1):
        x = grupo.op(x, g)
        if x == grupo.neutro:
            if orden(grupo) % k:
                raise C.error(
                    "DISCREPANT",
                    f"el orden de {g!r} es {k}, que no divide |{grupo.nombre}| = {orden(grupo)}",
                )
            return k
    raise C.error("DISCREPANT", f"ninguna potencia de {g!r} hasta {orden(grupo)} da el neutro")


def subgenerado(grupo: Grupo, gens: Iterable[Hashable]) -> Grupo:
    """Cierre de un conjunto de generadores, verificado como subgrupo de ``grupo``."""
    generadores = tuple(gens)
    for g in generadores:
        if not grupo.contiene(g):
            raise C.error("BAD_INPUT", f"{g!r} no es un elemento de {grupo.nombre}")
    elems = _cierre(generadores, grupo.neutro, grupo.op, grupo.nombre)
    return _construir(
        f"<{', '.join(repr(g) for g in generadores) or 'e'}>",
        elems, grupo.op, grupo.neutro,
        lagrange=(len(elems), orden(grupo)),
        heredar_asoc=grupo.nombre,
    )


def generadores(grupo: Grupo) -> tuple[Hashable, ...]:
    """Conjunto generador pequeño, hallado con avidez y verificado por cierre."""
    gens: list[Hashable] = []
    cerrado = {grupo.neutro}
    for g in grupo.elementos:
        if g in cerrado:
            continue
        gens.append(g)
        cerrado = set(elementos(subgenerado(grupo, gens)))
        if len(cerrado) == orden(grupo):
            break
    if set(cerrado) != set(grupo.elementos):
        raise C.error("DISCREPANT", "el conjunto generador no recubre el grupo")
    return tuple(gens)


def generador(grupo: Grupo) -> Hashable | None:
    """Un generador del grupo si es cíclico; ``None`` si no lo es."""
    for g in grupo.elementos:
        if orden_elemento(grupo, g) == orden(grupo):
            return g
    return None


def es_ciclico(grupo: Grupo) -> bool:
    """¿Es el grupo cíclico? (existe un elemento cuyo orden es |G|)."""
    return generador(grupo) is not None


def _en_subgrupo(grupo: Grupo, H: Grupo) -> bool:
    return all(grupo.contiene(h) for h in H.elementos)


def coset_izquierdo(grupo: Grupo, H: Grupo, g: Hashable) -> tuple[Hashable, ...]:
    """Clase lateral izquierda ``gH = {g∘h : h ∈ H}``."""
    if not _en_subgrupo(grupo, H):
        raise C.error("NO_ELEMENTO", f"{H.nombre} no es un subgrupo de {grupo.nombre}")
    if not grupo.contiene(g):
        raise C.error("NO_ELEMENTO", f"{g!r} no pertenece a {grupo.nombre}")
    return tuple(sorted({grupo.op(g, h) for h in H.elementos}))


def coset_derecho(grupo: Grupo, H: Grupo, g: Hashable) -> tuple[Hashable, ...]:
    """Clase lateral derecha ``Hg = {h∘g : h ∈ H}``."""
    if not _en_subgrupo(grupo, H):
        raise C.error("NO_ELEMENTO", f"{H.nombre} no es un subgrupo de {grupo.nombre}")
    if not grupo.contiene(g):
        raise C.error("NO_ELEMENTO", f"{g!r} no pertenece a {grupo.nombre}")
    return tuple(sorted({grupo.op(h, g) for h in H.elementos}))


def es_normal(grupo: Grupo, H: Grupo) -> bool:
    """¿Es H normal en G? (gH = Hg para todo g, comprobado sin excepciones)."""
    if not _en_subgrupo(grupo, H):
        raise C.error("NO_ELEMENTO", f"{H.nombre} no es un subgrupo de {grupo.nombre}")
    if orden(grupo) % orden(H):
        raise C.error("DISCREPANT", "Lagrange: el orden del subgrupo no divide al del grupo")
    for g in grupo.elementos:
        if set(coset_izquierdo(grupo, H, g)) != set(coset_derecho(grupo, H, g)):
            return False
    return True


def cociente(grupo: Grupo, H: Grupo) -> Grupo:
    """Cociente G/H cuando H es normal; elementos = clases laterales.

    Se comprueba primero la normalidad (que implica que el producto de clases
    está bien definido) y después se contrastan productos de representantes.
    Si H no es normal se lanza ``BAD_INPUT``: no hay operación de grupo en el
    conjunto de clases y entregarla sería un error silencioso.
    """
    if not es_normal(grupo, H):
        raise C.error(
            "BAD_INPUT",
            f"{H.nombre} no es normal en {grupo.nombre}: las clases laterales "
            "no admiten producto bien definido, así que no hay grupo cociente",
        )
    if orden(grupo) > MAX_COCIENTE:
        raise C.unsupported(
            f"el cociente de un grupo de orden {orden(grupo)} supera el presupuesto "
            f"de {MAX_COCIENTE} para la comprobación de bien definición")

    pertenencia: dict[Hashable, tuple[Hashable, ...]] = {}
    clases: list[tuple[Hashable, ...]] = []
    for g in grupo.elementos:
        if g in pertenencia:
            continue
        clase = coset_izquierdo(grupo, H, g)
        clases.append(clase)
        for x in clase:
            pertenencia[x] = clase
    idx = {clase: i for i, clase in enumerate(clases)}
    H_clase = tuple(sorted(H.elementos))

    def op_clase(A: tuple[Hashable, ...], B: tuple[Hashable, ...]) -> tuple[Hashable, ...]:
        return pertenencia[grupo.op(A[0], B[0])]

    # segundo camino: producto de varios representantes por clase (bien definición)
    pares = 0
    rep_por_clase = 3 if orden(grupo) > 120 else None
    for A in clases:
        for B in clases:
            esperado = idx[op_clase(A, B)]
            reps_a = A if rep_por_clase is None else A[:rep_por_clase]
            reps_b = B if rep_por_clase is None else B[:rep_por_clase]
            for a in reps_a:
                for b in reps_b:
                    pares += 1
                    if idx[pertenencia[grupo.op(a, b)]] != esperado:
                        raise C.error(
                            "DISCREPANT",
                            "el producto de clases no está bien definido: "
                            f"{a!r}·{b!r} cae en otra clase",
                        )

    Gcoc = _construir(
        f"{grupo.nombre}/{H.nombre}", tuple(clases), op_clase, H_clase,
        lagrange=(len(clases), orden(grupo)),
        heredar_asoc="asociatividad de G vía bien definición del producto de clases",
    )
    extra = (("bien_definicion", f"{pares} productos de representantes caen en la clase prevista"),)
    return Grupo(Gcoc.nombre, Gcoc.elementos, Gcoc.tabla, Gcoc.neutro,
                 Gcoc.verificacion + extra, Gcoc.indice)


# ---------------------------------------------------------------------------
# permutaciones: ciclos y signo
# ---------------------------------------------------------------------------


def ciclos(perm: object) -> tuple[tuple[int, ...], ...]:
    """Descomposición en ciclos disjuntos de longitud ≥ 2 (puntos fijos omitidos)."""
    p = _permutacion(perm)
    n = len(p)
    visto = [False] * n
    salida: list[tuple[int, ...]] = []
    for i in range(n):
        if visto[i]:
            continue
        ciclo: list[int] = []
        x = i
        while not visto[x]:
            visto[x] = True
            ciclo.append(x)
            x = p[x]
        if len(ciclo) > 1:
            salida.append(tuple(ciclo))
    return tuple(salida)


def signo(perm: object) -> int:
    """Paridad de una permutación: +1 si es par, −1 si es impar."""
    p = _permutacion(perm)
    n = len(p)
    # camino 1: desde la descomposición en ciclos, signo = (−1)^(n − #ciclos)
    descomposicion = ciclos(p)
    movidos = sum(len(c) - 1 for c in descomposicion)
    s1 = -1 if movidos % 2 else 1
    # camino 2 (independiente): número de inversiones
    inversiones = sum(1 for i in range(n) for j in range(i + 1, n) if p[i] > p[j])
    s2 = -1 if inversiones % 2 else 1
    if s1 != s2:
        raise C.error("DISCREPANT", f"el signo de {p} discrepa entre ciclos e inversiones")
    return s1


# ---------------------------------------------------------------------------
# rechazos explícitos de lo que NO está implementado
# ---------------------------------------------------------------------------


def infinito(*args: object, **kwargs: object) -> None:
    """Rechazo explícito: este motor solo trabaja con grupos finitos enumerables."""
    raise C.unsupported(
        "los grupos infinitos están fuera de alcance: este motor enumera los "
        "elementos y construye su tabla de Cayley")


def presentacion(generadores: object = None, relaciones: object = None) -> None:
    """Rechazo explícito: no se admiten presentaciones ⟨S | R⟩ con relaciones."""
    raise C.unsupported(
        "las presentaciones con relaciones y el problema de la palabra no están "
        "implementados: hay que dar los elementos y su operación, o un conjunto "
        "de generadores dentro de un grupo finito ya construido")


def palabra(grupo: object = None, palabra_: object = None) -> None:
    """Rechazo explícito: no se resuelve el problema de la palabra."""
    raise C.unsupported(
        "el problema de la palabra (decidir si dos palabras representan el mismo "
        "elemento) no está implementado para presentaciones arbitrarias")


def isomorfos(G: object = None, H: object = None) -> None:
    """Rechazo explícito: no se decide el isomorfismo general de grupos finitos."""
    raise C.unsupported(
        "el isomorfismo general entre grupos finitos no está implementado; sí se "
        "pueden comparar tablas de Cayley de grupos pequeños con la misma "
        "enumeración, pero eso no decide el isomorfismo entre dos grupos distintos")
