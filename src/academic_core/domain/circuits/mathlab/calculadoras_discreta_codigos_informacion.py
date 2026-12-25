# SPDX-License-Identifier: MIT
"""ML-17: discreta, modular, códigos e información (§8.2 J–M).

Operaciones ``discreta`` (bloque 8), ``codigos`` (bloques 9–10) e
``informacion`` (bloque 11). El cifrado clásico (E) y ℤₙ van primero;
GF(2ᵐ) al final (§10). Aviso fijo: material pedagógico, nunca real.

Spec: MATH_LAB ML-17 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: discreta, codigos, informacion.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    binomio,
    campos_gf2m,
    cifrado_clasico,
    codigos_base,
    codigos_correccion,
    complejidad_asintotica,
    conjuntos,
    criptografia_claves,
    hash_modular,
    logica_proposicional,
    optimizacion_discreta,
    polinomios_gfp,
    privacidad_datos,
    recurrencias,
)
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import informacion as N
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _finalizar,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _dict(peticion: C.Peticion, que: str) -> dict:
    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", f"se espera un diccionario para «{que}»")
    return e


def _ok(peticion, trace, exacto, metodo, detalle="", aproximado=None, grafica=None,
        avisos=()):
    return _finalizar(peticion, trace, exacto, aproximado=aproximado,
                      sello=V.Seal(V.VERIFIED, metodo, detalle), grafica=grafica,
                      avisos=tuple(avisos))


_con_discrepancia = con_discrepancia


def _serie(nombre, xs, ys) -> C.Serie:
    return C.Serie(nombre, tuple(xs), tuple(ys), ())


def _grafica(series, xl, yl, desc):
    series = tuple(s for s in series if s.ys)
    return C.Graph(series=series, x_label=xl, y_label=yl, description=desc) if series else None


@_con_discrepancia
def _discreta(peticion: C.Peticion) -> C.Resultado:
    e = _dict(peticion, "discreta")
    calculo = str(e.get("calculo", "logica"))
    trace = Trace()

    if calculo == "logica":
        r = logica_proposicional.tabla_verdad(e.get("formula", "p -> q"), trace)
        n1 = sum(1 for _, v in r["filas"] if v)
        total = len(r["filas"])
        tabla = {"Es": "una tautología: siempre verdadera" if n1 == total else "una contradicción: siempre falsa" if not n1 else "una contingencia: a veces verdadera y a veces falsa", "Verdadera en": f"{n1} de {total} casos"}
        if total <= 32:                                     # empieza por todo verdadero, como se escribe a mano
            orden = sorted(r["filas"], key=lambda fila: [not fila[0][v] for v in r["vars"]])
            tabla |= {", ".join(f"{v} = {'V' if env[v] else 'F'}" for v in r["vars"]): "verdadera" if valor else "falsa" for env, valor in orden}
        return _ok(peticion, trace, tabla,
                   "todos los casos, uno a uno", f"{n1} de {len(r['filas'])}")
    if calculo == "equivalencia":
        r = logica_proposicional.equivalencia(e.get("f", "p -> q"), e.get("g", "no p o q"), trace)
        return _ok(peticion, trace,
                   "equivalentes" if r["equivalentes"] else "NO equivalentes",
                   "equivalencia por tablas", "")
    if calculo in ("forma_normal", "negacion"):
        # {"calculo": "forma_normal", "formula": "p -> (q y r)", "forma": "conjuntiva"} · {"calculo": "negacion", "formula": "p -> q"}
        from academic_core.domain.circuits.mathlab import formas_normales_logica as FN

        f = str(e.get("formula") or "")
        valor = {"Negación": FN.negar(f, trace)} if calculo == "negacion" else FN.forma_normal(f, str(e.get("forma", "conjuntiva")), trace)
        return _ok(peticion, trace, valor, "misma tabla de verdad, caso a caso", "")
    if calculo == "cuantificador" and e.get("cuantificadores"):
        # {"calculo": "cuantificador", "cuantificadores": [["∀", "x"], ["∃", "y"]], "matriz": "x < y"}
        from academic_core.domain.circuits.mathlab import formas_normales_logica as FN

        return _ok(peticion, trace, FN.niega_cuantificadores(list(e["cuantificadores"]), str(e.get("matriz") or ""), trace), "cada comparación verdadera o falsa, caso a caso", "")
    if calculo == "relacion":
        # {"calculo": "relacion", "parejas": [[1, 1], [2, 2], [1, 2], [2, 1]], "conjunto": [1, 2]}
        from academic_core.domain.circuits.mathlab import relaciones_binarias

        valor = relaciones_binarias.estudia(list(e.get("parejas") or []), e.get("conjunto"), trace)
        if e.get("pide") in valor:                          # «¿es transitiva?»: eso, lo primero
            valor = {e["pide"]: valor[e["pide"]]} | valor
        return _ok(peticion, trace, valor, "pareja a pareja y con la tabla de ceros y unos", "")
    if calculo == "cuantificador":
        r = logica_proposicional.negar_cuantificador(e.get("cuant", "forall"), e.get("var", "x"),
                                  e.get("matriz", "P(x)"), trace)
        return _ok(peticion, trace, r["negacion"], "negación de cuantificadores",
                   r["negacion"])
    if calculo == "conjuntos" and e.get("cuentas"):
        # {"calculo": "conjuntos", "cuentas": ["A ∪ B", "A'"], "conjuntos": {"A": "{1, 2}", "B": "{2, 3}"}, "universal": "{1, 2, 3, 4}"}
        from academic_core.domain.circuits.mathlab import expresiones_de_conjuntos

        return _ok(peticion, trace, expresiones_de_conjuntos.calcula(list(e["cuentas"]), dict(e.get("conjuntos") or {}), e.get("universal"), trace), "elemento a elemento", "coincide")
    if calculo == "conjuntos":
        r = conjuntos.operacion_conjuntos(e.get("a", []), e.get("b", []),
                                  e.get("op", "union"), trace)
        return _ok(peticion, trace,
                   {"Resultado": ("{" + ", ".join(f"({x[0]}, {x[1]})" if isinstance(x, tuple) else str(x) for x in r["elementos"]) + "}") if r["elementos"] else "∅", "Elementos": r["cardinal"]},
                   "conjuntos por enumeración", f"cardinal {r['cardinal']}")
    if calculo == "potencia":
        r = conjuntos.potencia_n(e.get("n", 3), trace)
        nombres = list(dict.fromkeys(e.get("elementos") or []))
        if nombres and len(nombres) == int(e.get("n", 3)) and len(nombres) <= 6:
            from itertools import combinations

            lista = ["{" + ", ".join(map(str, c)) + "}" if c else "∅" for k in range(len(nombres) + 1) for c in combinations(nombres, k)]
            if len(lista) == r["cardinal"]:
                return _ok(peticion, trace, {"Cuántos": f"2^{len(nombres)} = {len(lista)}", "Subconjuntos": ", ".join(lista)}, "todos, uno a uno", f"{len(lista)} subconjuntos")
        return _ok(peticion, trace, f"2^{e.get('n', 3)} = {r['cardinal']}",
                   "conjunto potencia", f"{r['cardinal']} subconjuntos")
    if calculo == "binomio":
        r = binomio.binomio_termino(e.get("n", 5), e.get("k", 2), trace)
        return _ok(peticion, trace, f"C = {r['C']}", "binomio exacto",
                   f"C = {r['C']}")
    if calculo == "recuento":
        # {"calculo": "recuento", "grupos": "inglés; francés", "datos": "total = 30; inglés = 18; francés = 15; inglés y francés = 8", "pide": "ninguno"}
        from academic_core.domain.circuits.mathlab import grupos_solapados

        grupos, datos, pide = ([str(x) for x in v] if isinstance(v, (list, tuple)) else [x.strip() for x in str(v or "").split(";") if x.strip()] for v in (e.get("grupos"), e.get("datos"), e.get("pide")))
        return _ok(peticion, trace, grupos_solapados.calcula(grupos, datos, pide, trace), "cada dato se vuelve a sumar con los trozos hallados")
    if calculo == "vandermonde":
        r = binomio.vandermonde(e.get("r", 3), e.get("s", 4), e.get("n", 2), trace)
        return _ok(peticion, trace, f"Σ = {r['suma']}", "Vandermonde sumando",
                   f"Σ = {r['suma']}")
    if calculo == "progresion":
        # {"calculo": "progresion", "tipo": "aritmetica", "a1": 2, "d": 3, "n": 10}, o dos términos: "lugar": 3, "termino": 8, "lugar2": 7, "termino2": 20
        from academic_core.domain.circuits.mathlab import progresiones

        tipo = str(e.get("tipo", "aritmetica"))
        if tipo not in ("aritmetica", "geometrica"):
            raise C.error("BAD_INPUT", "tipo: aritmetica o geometrica")
        filas = progresiones.cuenta(tipo, e, trace)
        if isinstance(filas, dict) and (pide := str(e.get("pide") or "")):          # «suma de los 10 primeros»: eso, lo primero
            filas = dict(sorted(filas.items(), key=lambda kv: not kv[0].startswith(pide)))
        return _ok(peticion, trace, filas, "la fórmula de la suma contra sumar los términos, y los datos sustituidos", "coinciden")
    if calculo == "termino_general":
        from academic_core.domain.circuits.mathlab import progresiones

        r = progresiones.termino_general(list(e.get("terminos") or []), trace)
        return _finalizar(peticion, trace, r, aproximado=None, sello=V.Seal(V.VERIFIED, "la fórmula da todos los términos dados", ""),
                          avisos=("con unos cuantos términos caben infinitas leyes: esta es la más sencilla que los cumple",))
    if calculo == "recurrencia_general":
        # {"calculo": "recurrencia_general", "coeficientes": [1, 1], "constante": 0, "iniciales": [0, 1], "desde": 0}
        from academic_core.domain.circuits.mathlab import mvexpr_presentacion, recurrencia_general

        trace.metodo("recurrencia.lineal", "Se resuelve su ecuación característica", why="las soluciones de una recurrencia lineal son sumas de potencias rⁿ de esas raíces")
        f_, lista = recurrencia_general.formula(list(e.get("coeficientes") or []), e.get("constante") or 0, list(e.get("iniciales") or []), int(e.get("desde") or 0), trace)
        return _ok(peticion, trace, {"aₙ": mvexpr_presentacion.pretty(f_), "Los primeros": ", ".join(map(str, lista[:10])) + "…"}, "la fórmula contra los primeros términos, uno a uno", "cuenta exacta, con raíces")
    if calculo == "recurrencia":
        r = recurrencias.recurrencia_lineal(e.get("a", 1), e.get("b", 1), e.get("c", 0),
                                 e.get("f0", 0), e.get("f1", 1),
                                 e.get("n", 10), trace)
        txt = f"f = {r['f_n']}"
        if r["raices"] is not None:
            txt += f" (r = {r['raices'][0]:.6g}, {r['raices'][1]:.6g})"
        return _ok(peticion, trace, txt, "recurrencia lineal",
                   f"f = {r['f_n']}")
    if calculo == "maestro":
        r = recurrencias.teorema_maestro(e.get("a", 2), e.get("b", 2), e.get("f", "n"),
                              trace)
        return _ok(peticion, trace, r["caso"], "teorema maestro", r["caso"])
    if calculo == "ruina":
        r = recurrencias.ruina(e.get("p", "1/2"), e.get("N", 10), trace)
        return _ok(peticion, trace,
                   {f"Empezando con {k}": f"{v}" + ("" if v in (0, 1) else f" ≈ {float(v):.6g}") for k, v in enumerate(r["p_k"])} if len(r["p_k"]) <= 40 and all(len(str(v)) <= 40 for v in r["p_k"]) else f"p = {[f'{float(v):.6g}' for v in r['p_k']]}",
                   "ruina del jugador", "recurrencia comprobada")
    if calculo == "sumatorio":
        kw = {k: v for k, v in e.items() if k in ("a1", "d", "r")}
        r = optimizacion_discreta.cerrar_sumatorio(e.get("tipo", "aritmetica"), e.get("n", 10),
                               trace, **kw)
        return _ok(peticion, trace, f"Σ = {r['suma']} ({r['dominante']})",
                   "sumatorio cerrado", f"Σ = {r['suma']}")
    if calculo == "mochila":
        r = optimizacion_discreta.mochila(e.get("pesos", []), e.get("valores", []),
                      e.get("cap", 0), trace)
        return _ok(peticion, trace, f"óptimo = {r['optimo']}",
                   "mochila por PD", f"PD = fuerza bruta = {r['optimo']}")
    if calculo == "cambio":
        r = optimizacion_discreta.cambio_monedas(e.get("cantidad", 0), e.get("sistema", [1]),
                             trace)
        if r["optimo_pd"] is None:
            return _ok(peticion, trace, "Con esas monedas no se puede dar la cantidad justa", "todas las cantidades más pequeñas, una a una", "")
        if r["voraz"] is None:
            return _ok(peticion, trace, {"Con menos monedas": " + ".join(map(str, r["monedas"])), "Monedas": r["optimo_pd"], "Cogiendo siempre la mayor": "no se llega a la cantidad justa"}, "todas las cantidades más pequeñas, una a una", "")
        vero = "óptimo" if len(r["voraz"]) == r["optimo_pd"] else "NO óptimo"
        return _ok(peticion, trace,
                   {"Con menos monedas": " + ".join(map(str, r["monedas"])) or "ninguna", "Monedas": r["optimo_pd"], "Cogiendo siempre la mayor": f"{len(r['voraz'])} ({' + '.join(map(str, r['voraz'])) or 'ninguna'}): " + ("igual de bueno" if vero == "óptimo" else "no es lo mejor")},
                   "cambio voraz frente a PD", vero)
    if calculo == "tiempo_real":
        r = complejidad_asintotica.tiempo_real(e.get("tareas", []), trace)
        g = None
        if r["gantt"]:
            # una fila por tarea (altura i + 1) ocupada en sus tramos de ejecución
            series = []
            for i in sorted({t for t, _, _ in r["gantt"]}):
                xs, ys, cortes = [], [], []
                for t, a, b in r["gantt"]:
                    if t == i:
                        cortes.append(len(xs))     # cada tramo, un trazo aparte
                        xs += [float(a), float(b)]
                        ys += [float(i + 1)] * 2
                series.append(C.Serie(f"τ{i + 1}", tuple(xs), tuple(ys), tuple(cortes[1:])))
            g = _grafica(series, "t", "tarea", "diagrama de Gantt sobre el hiperperiodo")
        exacto = f"U = {r['U']:.4g}; planificable: {r['planificable']}"
        if r["gantt"]:
            exacto += "; Gantt: " + ", ".join(f"τ{i + 1} [{a}, {b})" for i, a, b in r["gantt"])
        return _ok(peticion, trace, exacto, "tiempo real", f"RTA = {r['rta']}", grafica=g)
    if calculo == "complejidad":
        # {"calculo": "complejidad", "f": "n*ln(n)", "g": "n^2"} o {"funciones": [...]}
        if "funciones" in e:
            cls = complejidad_asintotica.ordena_crecimiento([str(f) for f in e["funciones"]], str(e.get("var", "n")),
                                       trace)
            return _ok(peticion, trace, " ≺ ".join(" ~ ".join(c) for c in cls),
                       "orden por límites de cocientes", "comprobado numéricamente")
        r = complejidad_asintotica.compara_crecimiento(str(e["f"]), str(e["g"]), str(e.get("var", "n")), trace)
        return _ok(peticion, trace, r["relacion"], "límite del cociente", f"L = {r['limite']}")
    raise C.error("BAD_INPUT", f"cálculo desconocido: {calculo}")


@_con_discrepancia
def _codigos(peticion: C.Peticion) -> C.Resultado:
    e = _dict(peticion, "codigos")
    calculo = str(e.get("calculo", "cesar"))
    trace = Trace()

    if calculo == "cesar":
        r = cifrado_clasico.cesar(e.get("texto", "HOLA"), e.get("k", 3), trace)
        return _ok(peticion, trace, r["cifrado"], "César",
                   f"k = {r['k']}; descifrar(cifrar(x)) = x")
    if calculo == "afin":
        r = cifrado_clasico.afin(e.get("texto", "HOLA"), e.get("a", 5), e.get("b", 8),
                   trace)
        return _ok(peticion, trace, r["cifrado"], "afín",
                   f"a⁻¹ = {r['a_inv']}")
    if calculo == "vigenere":
        clave = str(e.get("clave", "CLAVE"))
        if e.get("descifrar"):                              # descifrar es cifrar con la clave contraria
            clave = "".join(chr((26 - (ord(c) - 65)) % 26 + 65) for c in clave.upper() if "A" <= c <= "Z")
        r = cifrado_clasico.vigenere(e.get("texto", "HOLA"), clave, trace)
        return _ok(peticion, trace, r["cifrado"], "Vigenère",
                   "clave repetida; ida y vuelta")
    if calculo == "hill":
        r = cifrado_clasico.hill(e.get("texto", "HOLA"), e.get("matriz", [[3, 3], [2, 5]]),
                   trace)
        return _ok(peticion, trace, r["cifrado"], "Hill",
                   "A·A⁻¹ = I (mod 26)")
    if calculo == "tabla_zn":
        r = hash_modular.tabla_zn(e.get("n", 5), trace)
        return _ok(peticion, trace,
                   f"ℤ_{e.get('n', 5)} {'cuerpo' if r['cuerpo'] else 'no cuerpo'}",
                   "tablas de ℤₙ", "")
    if calculo == "hash":
        r = hash_modular.hash_cumple(e.get("m", 365), e.get("claves", list(range(23))),
                          trace)
        return _ok(peticion, trace,
                   f"colisiones = {r['colisiones']}; P = {r['P']:.4g}",
                   "hash y cumpleaños", f"Monte Carlo {r['montecarlo']:.4g}")
    if calculo == "gf2m":
        r = campos_gf2m.gf2m_tabla(e.get("m", 3), e.get("poli"), trace)
        return _ok(peticion, trace,
                   f"orden {r['orden']}" +
                   (" (primitivo)" if r["primitivo"] else ""),
                   "tabla de GF(2ᵐ)", "u·u⁻¹ = 1 comprobado")
    if calculo == "poli_gfp":
        r = polinomios_gfp.poli_gfp(e.get("coefs", [1, 1, 1]), e.get("p", 2), trace)
        escrito = {"Polinomio": polinomios_gfp.escribe(r["coefs"]), "Es": "irreducible" if r["irreducible"] else "reducible"}
        if r["factores"] and not r["irreducible"]:
            lider, fs = r["factores"]
            escrito["Factores"] = ("" if lider == 1 else str(lider)) + "".join(f"({polinomios_gfp.escribe(g)})" + (str(k).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")) if k > 1 else "") for g, k in fs.items())
        return _ok(peticion, trace, escrito,
                   "Rabin sobre GF(p)", "")
    if calculo == "codigo":
        r = codigos_correccion.codigo_lineal(e.get("G", [[1, 0, 0, 1, 1, 0, 1]]), trace)
        return _ok(peticion, trace,
                   f"[{r['n']},{r['k']},{r['d']}] detecta {r['detecta']} "
                   f"corrige {r['corrige']}; Singleton d ≤ {r['singleton']}"
                   f"{' (MDS)' if r['mds'] else ''}"
                   f"{'; perfecto (Hamming)' if r['perfecto'] else ''}",
                   "código lineal", f"G·Hᵀ = 0; {2 ** r['k']} palabras")
    if calculo == "cotas":
        r = codigos_correccion.cotas_codigo(e.get("n", 7), e.get("k", 4), e.get("d", 3), trace)
        return _ok(peticion, trace,
                   f"Singleton d ≤ {r['singleton']}{' (MDS)' if r['mds'] else ''}; "
                   f"Hamming {'perfecto' if r['perfecto'] else 'no perfecto'}",
                   "cotas de Singleton y Hamming", f"esfera de radio t: {r['esfera']}")
    if calculo == "sindrome":
        r = codigos_correccion.sindrome(e.get("H", []), e.get("r", []), trace)
        if r["corrige"] is None:
            return _ok(peticion, trace, "s = 0: sin errores",
                       "síndrome", "s = 0")
        return _ok(peticion, trace, {"Bit equivocado": f"el {r['corrige'] + 1}.º por la izquierda", "Palabra corregida": "".join(map(str, r["palabra"])), "Síndrome": "".join(map(str, r["sindrome"]))},
                   "síndrome", f"s = {r['sindrome']}")
    if calculo == "distancia":
        r = codigos_correccion.distancia_hamming(e.get("a", ""), e.get("b", ""), trace)
        return _ok(peticion, trace, {"Distancia": len(r), "Se diferencian en": ("los bits " + ", ".join(f"{i}.º" for i in r) if len(r) > 1 else f"el bit {r[0]}.º") if r else "nada"}, "contar unos en la suma sin llevadas", "coincide")
    if calculo == "crc":
        r = codigos_correccion.crc(e.get("mensaje", [1, 1, 0, 1]), e.get("generador", [1, 0, 1, 1]),
                  trace)
        return _ok(peticion, trace, {"CRC": str(r["crc"]), "Se envía": "".join(str(int(b) & 1) for b in [*e.get("mensaje", [1, 1, 0, 1]), *r["crc"]])},
                   "CRC por división", f"CRC = {r['crc']}")
    if calculo == "paridad":
        r = codigos_correccion.paridad(e.get("bits", [1, 0, 1]), trace)
        return _ok(peticion, trace, f"palabra {r['palabra']}",
                   "bit de paridad", "")
    if calculo == "checksum":
        r = codigos_correccion.checksum16(e.get("palabras", [0x4500]), trace)
        return _ok(peticion, trace, f"checksum = {r['checksum']:#06x}",
                   "checksum Internet", "")
    if calculo == "shamir_reparto":
        r = criptografia_claves.shamir_reparto(e.get("t", 2), e.get("n", 3), e.get("p", 11),
                             e.get("secreto", 5), int(e.get("semilla", 7)),
                             trace)
        return _ok(peticion, trace, f"partes = {r['partes']}",
                   "Shamir reparte", f"grado {e.get('t', 2) - 1}",
                   avisos=(codigos_base.AVISO_PEDAGOGICO,))
    if calculo == "shamir_reconstruye":
        r = criptografia_claves.shamir_reconstruye(e.get("partes", []), e.get("p", 11),
                                 e.get("t", 2), trace)
        return _ok(peticion, trace, f"secreto = {r['secreto']}",
                   "Shamir reconstruye", f"secreto = {r['secreto']}",
                   avisos=(codigos_base.AVISO_PEDAGOGICO,))
    if calculo == "rsa":
        r = criptografia_claves.rsa(e.get("p", 61), e.get("q", 53), e.get("e", 17),
                  e.get("m", 65), trace)
        return _ok(peticion, trace, f"c = {r['c']}; m = {r['m2']}",
                   "RSA pedagógico", f"d = {r['d']}",
                   avisos=(r["aviso"],))
    if calculo == "dh":
        r = criptografia_claves.diffie_hellman(e.get("p", 23), e.get("g", 5), e.get("a", 6),
                             e.get("b", 15), trace)
        return _ok(peticion, trace, f"secreto = {r['s']}",
                   "Diffie-Hellman", f"A = {r['A']}, B = {r['B']}",
                   avisos=(r["aviso"],))
    if calculo == "k_anonimato":
        r = privacidad_datos.k_anonimato(e.get("registros", []), e.get("quasis", []), trace)
        return _ok(peticion, trace, f"k = {r['k']} ({r['clases']} clases)",
                   "k-anonimato", f"k = {r['k']}",
                   avisos=(codigos_base.AVISO_PEDAGOGICO,))
    if calculo == "microagregacion":
        r = privacidad_datos.microagregacion(e.get("registros", []), e.get("k", 3), trace)
        return _ok(peticion, trace,
                   f"{len(r['grupos'])} grupos {r['grupos']}; pérdida SSE/SST = {r['perdida']}",
                   "microagregación MDAV", "≥ k por grupo; media global intacta",
                   avisos=(r["aviso"], "Los registros se numeran desde 0. Con sus valores, los grupos son: " + "; ".join("{" + ", ".join(str(e["registros"][i]) for i in g) + "}" for g in r["grupos"])))
    if calculo == "dp":
        r = privacidad_datos.dp_laplace(e.get("datos", [1, 2, 3]), e.get("sensibilidad", 1),
                         e.get("epsilon", 1), int(e.get("semilla", 1)), trace)
        return _ok(peticion, trace, f"b = {r['b']:.4g}",
                   "privacidad diferencial", f"error esperado {r['b']:.4g}",
                   avisos=(r["aviso"],))
    raise C.error("BAD_INPUT", f"cálculo desconocido: {calculo}")


@_con_discrepancia
def _informacion(peticion: C.Peticion) -> C.Resultado:
    e = _dict(peticion, "informacion")
    calculo = str(e.get("calculo", "entropia"))
    trace = Trace()

    if calculo == "entropia":
        r = N.entropia(e.get("probs", ["1/2", "1/2"]), trace)
        ps = e.get("probs", ["1/2", "1/2"])
        g = _grafica([_serie("p", list(range(len(ps))),
                             [float(Fraction(str(v))) for v in ps])],
                     "símbolo", "p", "distribución de la fuente")
        return _ok(peticion, trace, f"H = {r['H']:.6g} bits",
                   "entropía", f"H = {r['H']:.6g} bits", grafica=g)
    if calculo == "conjunta":
        r = N.conjunta(e.get("tabla", [["1/2", "0"], ["0", "1/2"]]), trace)
        return _ok(peticion, trace,
                   f"H(X,Y) = {r['Hxy']:.6g} bits; I = {r['I']:.6g} bits",
                   "entropía conjunta", "I ≥ 0 y cadena comprobadas")
    if calculo == "divergencia":
        r = N.divergencia(e.get("p", ["1/2", "1/2"]),
                          e.get("q", ["1/4", "3/4"]), trace)
        return _ok(peticion, trace, f"D = {r['D']:.6g} bits",
                   "divergencia KL", f"H(p,q) = {r['H_cruz']:.6g}")
    if calculo == "kraft":
        r = N.kraft(e.get("longitudes", [2, 2, 2, 2]), trace)
        return _ok(peticion, trace,
                   f"K = Σ2^(−lᵢ) = {r['K']}: "
                   + ("hay código prefijo" + (" (completo)" if r["K"] == 1 else "")
                      if r["prefijo_posible"] else "NO hay código prefijo (K > 1)"),
                   "desigualdad de Kraft", f"K = {float(r['K']):.6g}")
    if calculo == "capacidad":
        r = N.capacidad(e.get("tipo", "BSC"), e.get("param", "0.1"), trace)
        return _ok(peticion, trace, f"C = {r['C']:.6g}" + (" bits/s" if e.get("tipo") == "hartley" else ""),
                   "capacidad de canal", f"C = {r['C']:.6g}")
    if calculo == "huffman_check":
        from academic_core.domain.circuits.mathlab import grafos as G

        probs = e.get("probs", {"a": "1/2", "b": "1/4", "c": "1/4"})
        h = G.huffman(probs, trace)
        H = N.entropia(list(probs.values()), Trace())["H"]
        L = float(h.longitud_media)
        det = f"H = {H:.6g}; L̄ = {L:.6g}"
        if not H - 1e-9 <= L < H + 1 + 1e-9:
            raise C.error("DISCREPANT", "H ≤ L̄ < H+1 falla")
        return _ok(peticion, trace, det, "Huffman frente a entropía", det)
    if calculo == "clave":
        r = N.coste_clave(e.get("bits", 128), e.get("tasa", "1e9"), trace)
        return _ok(peticion, trace,
                   f"2^{e.get('bits', 128)} claves; ~{r['tiempo_medio_s']:.3g} s",
                   "coste en bits", f"cumpleaños 2^{r['cumpleanos_bits']}")
    raise C.error("BAD_INPUT", f"cálculo desconocido: {calculo}")


C.registrar("discreta", _discreta)
C.registrar("codigos", _codigos)
C.registrar("informacion", _informacion)
