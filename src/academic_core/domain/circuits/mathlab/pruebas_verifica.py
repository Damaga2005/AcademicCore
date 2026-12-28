# SPDX-License-Identifier: MIT
"""Cadena de restricciones y verificador de certificados, en el bloque escindido de ``pruebas.py``.

Spec: MATH_LAB ML-29 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``pruebas_verifica.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: verifica, clasifica_traza.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.pruebas_base import (
    _RELOP_TOKEN,
    _RELOPS_ORDEN,
    _SELLOS_RECHAZADOS,
    LIMITE_ABSURDO,
    LIMITE_CADENA,
    LIMITE_CASOS,
    REGLAS,
    CongStmt,
    ParaTodoStmt,
    PertStmt,
    _Absurdo,
    _Booleano,
    _cumple_rel,
    _Desigualdad,
    _Division,
    _exactos,
    _Induccion,
    _induccion_rederivada,
    _parse_cong,
    _parse_desigualdad,
    _racional_literal,
    _racional_python,
    _Raiz,
    _rechazar,
    _Recurrencia,
    _term,
    _texto_desig,
)
from academic_core.domain.circuits.mathlab.pruebas_canon_recurrencia import (
    _recurrencia_rederivada,
)
from academic_core.domain.circuits.mathlab.pruebas_induccion import (
    _division_rederivada,
    _induccion_producto_rederivada,
    _induccion_suma_rederivada,
    _InduccionProducto,
    _InduccionSuma,
)
from academic_core.domain.circuits.mathlab.pruebas_raiz import _raiz_rederivada
from academic_core.domain.circuits.mathlab.pruebas_reglas_generales import (
    contrarreciproco_rederivada,
    desigualdad_intervalo_rederivada,
    desigualdad_sos_rederivada,
    divisibilidad_entera_rederivada,
    equivalencia_racional_rederivada,
    identidad_trigonometrica_rederivada,
    reduccion_al_absurdo_rederivada,
)


def _cadena_a_restricciones(texto, *, que: str):
    """Lee una cadena como HIPÓTESIS: eslabones exactos, sin exigir que se cumplan.

    Reutiliza el mismo partidor de relaciones y el mismo lector de racionales que
    ``desigualdad_cadena`` (no duplica la lógica ``Fraction``), pero NO valida
    cada eslabón ni la monotonía: aquí la cadena es una hipótesis, no un hecho
    ya verificado. Devuelve ``(a, '<'|'<=|'=', b)`` con a, b ``Fraction`` exactos.
    """
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: cada cadena debe ser texto no vacío")
    partes = _RELOP_TOKEN.split(texto.strip())
    terminos, rels = partes[0::2], partes[1::2]
    if len(terminos) < 2:
        _rechazar(f"{que}: la cadena necesita al menos 2 términos (llegaron {len(terminos)})")
    if len(terminos) > LIMITE_CADENA:
        _rechazar(f"{que}: cadena de {len(terminos)} términos supera el tope de "
                  f"{LIMITE_CADENA}")
    if len(rels) != len(terminos) - 1 or any(r not in _RELOPS_ORDEN for r in rels):
        _rechazar(f"{que}: la cadena de relaciones está mal formada")
    valores = tuple(_racional_literal(t, que=que) for t in terminos)
    salida = []
    for a, b, rel in zip(valores, valores[1:], rels):
        if rel == ">":
            a, b, rel = b, a, "<"
        elif rel == ">=":
            a, b, rel = b, a, "<="
        salida.append((a, rel, b))
    return salida


def _contradiccion_racional(restricciones) -> bool:
    """Inconsistencia de ORDEN sobre racionales exactos (no refutación general).

    Construye clases de igualdad (unión por aristas ``=``) y el cierre transitivo
    de las relaciones ``<``/``<=``; cada relación implicada se compara con el
    valor ``Fraction`` exacto de sus extremos. Si alguna falla, el conjunto es
    inconsistente (ciclo estricto, ``a=b`` con ``a<b``, extremos invertidos, ...).
    """
    nodos = sorted({x for a, _, b in restricciones for x in (a, b)})
    idx = {valor: i for i, valor in enumerate(nodos)}
    n = len(nodos)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    # «a = b» con valores exactos distintos contradice ya el orden de ℚ.
    for a, rel, b in restricciones:
        if rel == "=":
            if a != b:
                return True
            union(idx[a], idx[b])
    raices = sorted({find(i) for i in range(n)})
    rpos = {raiz: i for i, raiz in enumerate(raices)}
    vals = [nodos[raiz] for raiz in raices]
    m = len(raices)
    NONE, LE, LT = 0, 1, 2

    def compose(x: int, y: int) -> int:
        if x == NONE or y == NONE:
            return NONE
        return LT if x == LT or y == LT else LE

    R = [[LE if i == j else NONE for j in range(m)] for i in range(m)]
    for a, rel, b in restricciones:
        if rel == "=":
            continue
        i, j = rpos[find(idx[a])], rpos[find(idx[b])]
        if i == j and rel == "<":
            return True  # a < a: ciclo estricto de longitud 1
        R[i][j] = max(R[i][j], LT if rel == "<" else LE)
    for k in range(m):
        for i in range(m):
            for j in range(m):
                R[i][j] = max(R[i][j], compose(R[i][k], R[k][j]))
    for i in range(m):
        for j in range(m):
            if R[i][j] == NONE:
                continue
            # MISMA comparación exacta de Fraction que desigualdad_cadena.
            relacion = "<" if R[i][j] == LT else "<="
            if not _cumple_rel(vals[i], vals[j], relacion):
                return True
    return False


def _misma_conclusion(obtenida, esperada, motivo: str) -> None:
    """Compara una conclusión previa con la declarada, por ruta exacta."""
    if isinstance(esperada, _Booleano):
        if not isinstance(obtenida, _Booleano) or obtenida.valor != esperada.valor:
            _rechazar(f"{motivo}: la conclusión lógica no coincide con la declarada")
        # Un «verdadero»/«falso» literal declara sólo el valor: no exige el mismo
        # enunciado (pueden ser Pert/ParaTodo distintos, todos ya verificados).
        if esperada.enunciado is not None and obtenida.enunciado != esperada.enunciado:
            _rechazar(f"{motivo}: el enunciado re-derivado no coincide con el declarado")
        return
    if isinstance(esperada, tuple):
        if not isinstance(obtenida, tuple):
            _rechazar(f"{motivo}: formas de conclusión distintas")
        _exactos(obtenida[0], esperada[0], motivo + " (lado izquierdo)")
        _exactos(obtenida[1], esperada[1], motivo + " (lado derecho)")
        return
    _rechazar(f"{motivo}: conclusión inutilizable")








def _equiv(a: mx.Expr, b: mx.Expr) -> bool:
    """Igualdad exacta sin lanzar (para probar varias hipótesis candidatas)."""
    try:
        igual, metodo, _ = V.check_equivalence(a, b)
        if not igual or any(k in metodo for k in ("numér", "puntos", "muestre")):
            return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _mismo_termino(obtenido, esperado, motivo: str) -> None:
    """Compara un término re-derivado con el declarado, componente a componente."""
    if isinstance(esperado, tuple) and isinstance(obtenido, tuple):
        _exactos(obtenido[0], esperado[0], motivo + " (lado izquierdo)")
        _exactos(obtenido[1], esperado[1], motivo + " (lado derecho)")
        return
    if isinstance(esperado, mx.Expr) and isinstance(obtenido, mx.Expr):
        _exactos(obtenido, esperado, motivo)
        return
    _rechazar(f"{motivo}: formas distintas (igualdad frente a expresión)")


def _conclusion_de_paso(antes, despues, motivo: str) -> tuple[mx.Expr, mx.Expr]:
    """Conclusión de un paso que transforma ``antes`` en ``despues``.

    Con expresiones sueltas la conclusión es la igualdad ``antes = despues``
    (no un par reflexivo); con igualdades, es la igualdad declarada en
    ``despues``, ya re-derivada por la regla correspondiente.
    """
    if isinstance(antes, mx.Expr) and isinstance(despues, mx.Expr):
        return antes, despues
    return _conclusion(despues, motivo=motivo)


def _conclusion(termino, *, motivo: str) -> tuple[mx.Expr, mx.Expr]:
    """Conclusión ``(lhs, rhs)`` atribuida a un enunciado."""
    if isinstance(termino, tuple):
        return termino
    if isinstance(termino, mx.Expr):
        return termino, termino
    _rechazar(f"{motivo}: enunciado inutilizable")


def _no_es_repeticion(antes, despues, motivo: str) -> None:
    """Anti-tautología: rechaza el paso que sólo repite su punto de partida."""
    if isinstance(antes, tuple) and isinstance(despues, tuple):
        repetido = mx.text(antes[0]) == mx.text(despues[0]) and \
            mx.text(antes[1]) == mx.text(despues[1])
    elif isinstance(antes, mx.Expr) and isinstance(despues, mx.Expr):
        repetido = mx.text(antes) == mx.text(despues)
    else:
        repetido = False
    if repetido:
        _rechazar(f"{motivo}: el paso repite «antes» como «despues» (tautología)")


def _sello_de(teorema) -> str:
    """Lee el sello de un ResultadoTeorema (dataclass o dict comprobado)."""
    if isinstance(teorema, dict):
        return str(teorema.get("sello", ""))
    return str(getattr(teorema, "sello", ""))


def _tesis_de(teorema) -> object:
    if isinstance(teorema, dict):
        return teorema.get("tesis")
    return getattr(teorema, "tesis", None)


def verifica(certificado: object) -> dict:
    """Re-deriva cada paso del certificado y comprueba que alcance la tesis.

    Devuelve ``{"verdict": "probada", "pasos_verificados": n, "detalle": str}``.
    Cualquier fallo lanza ``C.error("DISCREPANT", "paso k: motivo")``.
    """
    if not isinstance(certificado, dict):
        _rechazar("el certificado debe ser un diccionario")
    tesis_texto = certificado.get("tesis")
    tesis = _term(tesis_texto, que="la tesis")
    hip_textos = certificado.get("hipotesis", [])
    if not isinstance(hip_textos, (list, tuple)):
        _rechazar("«hipotesis» debe ser una lista de enunciados")
    hipotesis = [_term(h, que=f"la hipótesis {i + 1}")
                 for i, h in enumerate(hip_textos)]
    pasos = certificado.get("pasos")
    if not isinstance(pasos, (list, tuple)):
        _rechazar("«pasos» debe ser una lista")
    if not pasos:
        _rechazar("el certificado no tiene pasos: no hay nada que verificar")
    teoremas = certificado.get("teoremas") or {}

    conclusiones: list[tuple[mx.Expr, mx.Expr]] = []
    for k, paso in enumerate(pasos, start=1):
        if not isinstance(paso, dict):
            _rechazar(f"paso {k}: no es un diccionario")
        regla = paso.get("regla")
        if regla not in REGLAS:
            _rechazar(f"paso {k}: regla desconocida o ausente {regla!r}")
        antes = paso.get("antes")
        despues = paso.get("despues")
        if despues is None:
            _rechazar(f"paso {k}: falta «despues»")

        if regla == "identidad":
            if antes is None:
                _rechazar(f"paso {k}: falta «antes»")
            a, d = _term(antes, que=f"el «antes» del paso {k}"), \
                _term(despues, que=f"el «despues» del paso {k}")
            _no_es_repeticion(a, d, f"paso {k} (identidad)")
            if isinstance(a, tuple) or isinstance(d, tuple):
                if not (isinstance(a, tuple) and isinstance(d, tuple)):
                    _rechazar(f"paso {k}: «antes» y «despues» deben tener la misma forma")
            _mismo_termino(a, d, f"paso {k} (identidad)")
            conclusiones.append(_conclusion_de_paso(a, d, f"paso {k}"))

        elif regla == "sustitucion":
            if antes is None:
                _rechazar(f"paso {k}: falta «antes»")
            var, valor = paso.get("var"), paso.get("valor")
            if not isinstance(var, str) or not var.strip():
                _rechazar(f"paso {k}: la sustitución necesita «var»")
            if valor is None:
                _rechazar(f"paso {k}: la sustitución necesita «valor»")
            a = _term(antes, que=f"el «antes» del paso {k}")
            d = _term(despues, que=f"el «despues» del paso {k}")
            valor_expr = mx.parse(valor) if isinstance(valor, str) else valor
            if not isinstance(valor_expr, mx.Expr):
                _rechazar(f"paso {k}: «valor» no es una expresión")
            if isinstance(a, tuple):
                derivado = (mx.substitute(a[0], var, valor_expr),
                            mx.substitute(a[1], var, valor_expr))
            else:
                derivado = mx.substitute(a, var, valor_expr)
            _no_es_repeticion(a, d, f"paso {k} (sustitución)")
            _mismo_termino(derivado, d, f"paso {k} (sustitución)")
            if isinstance(a, tuple):
                conclusiones.append(_conclusion(d, motivo=f"paso {k}"))
            else:
                conclusiones.append((derivado, d))

        elif regla == "transitividad":
            refs = antes
            if not isinstance(refs, (list, tuple)) or len(refs) != 2 or \
                    any(not isinstance(i, int) for i in refs):
                _rechazar(f"paso {k}: «antes» debe ser [i, j] con dos índices de pasos")
            i, j = refs
            if i < 0 or j < 0 or i >= k - 1 or j >= k - 1:
                _rechazar(f"paso {k}: los índices {refs} no son pasos anteriores")
            a_concl, b_concl = conclusiones[i], conclusiones[j]
            _exactos(a_concl[1], b_concl[0],
                     f"paso {k} (transitividad): el término medio no coincide")
            derivado = (a_concl[0], b_concl[1])
            d = _term(despues, que=f"el «despues» del paso {k}")
            _mismo_termino(derivado, d, f"paso {k} (transitividad)")
            conclusiones.append(derivado)

        elif regla == "hipotesis":
            if not hipotesis:
                _rechazar(f"paso {k}: no hay hipótesis declaradas")
            d = _term(despues, que=f"el «despues» del paso {k}")
            encontro = False
            for h in hipotesis:
                if isinstance(h, tuple) and isinstance(d, tuple):
                    if _equiv(h[0], d[0]) and _equiv(h[1], d[1]):
                        encontro = True
                        break
                elif isinstance(h, mx.Expr) and isinstance(d, mx.Expr):
                    if _equiv(h, d):
                        encontro = True
                        break
            if not encontro:
                _rechazar(f"paso {k}: «{despues}» no es una hipótesis declarada")
            conclusiones.append(_conclusion(d, motivo=f"paso {k}"))

        elif regla == "pertenencia_finita":
            if antes is None:
                _rechazar(f"paso {k}: pertenencia_finita necesita un «antes» Pert(...)")
            stmt = _term(antes, que=f"el «antes» del paso {k}")
            if not isinstance(stmt, PertStmt):
                _rechazar(f"paso {k}: pertenencia_finita necesita un enunciado "
                          f"Pert(x, [v1, ...]) en «antes»")
            derivado = stmt.x in stmt.valores
            d = _term(despues, que=f"el «despues» del paso {k}")
            if not isinstance(d, _Booleano):
                _rechazar(f"paso {k}: el «despues» de pertenencia_finita debe ser "
                          f"«verdadero», «falso» o True/False")
            if d.valor != derivado:
                _rechazar(f"paso {k}: pertenencia re-derivada {derivado}, declarada "
                          f"{d.valor}; el «despues» no se acepta como prueba")
            conclusiones.append(_Booleano(derivado, stmt))

        elif regla == "cuantificador_finito":
            if antes is None:
                _rechazar(f"paso {k}: cuantificador_finito necesita un «antes» ParaTodo(...)")
            stmt = _term(antes, que=f"el «antes» del paso {k}")
            if not isinstance(stmt, ParaTodoStmt):
                _rechazar(f"paso {k}: cuantificador_finito necesita un enunciado "
                          f"ParaTodo(var, [v1, ...], L, R) en «antes»")
            # Instancia a instancia: se sustituye y se re-comprueba con la misma
            # ruta exacta que cualquier otra igualdad del kernel. Nunca se
            # acepta un muestreo ni el «despues» declarado como atajo.
            for idx, valor in enumerate(stmt.valores, start=1):
                literal = mx.Num(valor)
                li = mx.substitute(stmt.L, stmt.var, literal)
                ri = mx.substitute(stmt.R, stmt.var, literal)
                try:
                    igual, metodo, detalle = V.check_equivalence(li, ri)
                except Exception as exc:  # noqa: BLE001
                    _rechazar(f"paso {k}: instancia {idx} ({stmt.var} = {valor}): "
                              f"el comparador exacto falló ({exc})")
                if not igual:
                    _rechazar(f"paso {k}: instancia {idx} ({stmt.var} = {valor}) no "
                              f"satisface L = R ({detalle})")
                if any(m in metodo for m in ("numér", "puntos", "muestre")):
                    _rechazar(f"paso {k}: instancia {idx} ({stmt.var} = {valor}) sólo "
                              f"comprobada por muestreo ({metodo}); no es prueba")
            d = _term(despues, que=f"el «despues» del paso {k}")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de un cuantificador finito "
                          f"verificado debe ser «verdadero»")
            conclusiones.append(_Booleano(True, stmt))

        elif regla == "desigualdad_cadena":
            if antes is None:
                _rechazar(f"paso {k}: desigualdad_cadena necesita una cadena en «antes»")
            # La cadena se re-derivaba completa en _parse_desigualdad: cada eslabón
            # se compara con Fraction y la relación final se calcula, nunca se lee
            # del certificado. El «despues» se re-deriva como cadena de 2 términos.
            derivada = _parse_desigualdad(antes, que=f"paso {k} (antes)")
            declarada = _parse_desigualdad(despues, que=f"paso {k} (despues)")
            if derivada != declarada:
                _rechazar(f"paso {k}: la relación declarada «{_texto_desig(declarada)}» no "
                          f"coincide con la re-derivada «{_texto_desig(derivada)}»")
            conclusiones.append(derivada)

        elif regla == "congruencia":
            if antes is None:
                _rechazar(f"paso {k}: congruencia necesita un enunciado en «antes»")
            if isinstance(antes, (list, tuple)):
                if len(antes) > LIMITE_CADENA:
                    _rechazar(f"paso {k}: cadena de {len(antes)} congruencias supera el "
                              f"tope de {LIMITE_CADENA}")
                if len(antes) not in (1, 2):
                    _rechazar(f"paso {k}: sólo se admiten una o dos congruencias; no hay "
                              f"álgebra de anillos cociente más allá de esas dos formas")
                stmts = [_parse_cong(x, que=f"paso {k} (antes[{i}])")
                         for i, x in enumerate(antes)]
            else:
                stmts = [_parse_cong(antes, que=f"paso {k} (antes)")]
            d = _term(despues, que=f"paso {k} (despues)")
            if len(stmts) == 1:
                stmt = stmts[0]
                cumple = (stmt.a - stmt.b) % stmt.n == 0
                if isinstance(d, _Booleano):
                    if d.valor != cumple:
                        _rechazar(f"paso {k}: congruencia re-derivada {cumple}, declarada "
                                  f"{d.valor}; el «despues» no se acepta como prueba")
                    conclusiones.append(_Booleano(cumple, stmt))
                elif isinstance(d, CongStmt):
                    if not cumple or d != stmt:
                        _rechazar(f"paso {k}: la congruencia declarada no coincide con la "
                                  f"re-derivada (o ésta no se cumple)")
                    conclusiones.append(stmt)
                else:
                    _rechazar(f"paso {k}: el «despues» de congruencia debe ser un enunciado "
                              f"CongStmt o un booleano")
            else:
                s1, s2 = stmts
                if s1.n != s2.n:
                    _rechazar(f"paso {k}: los módulos no coinciden ({s1.n} frente a {s2.n})")
                if s1.b != s2.a:
                    _rechazar(f"paso {k}: las congruencias no encadenan ({s1.b} frente a "
                              f"{s2.a}); falta el término medio")
                if (s1.a - s1.b) % s1.n or (s2.a - s2.b) % s2.n:
                    _rechazar(f"paso {k}: alguna congruencia premisa no se cumple")
                derivada = CongStmt(s1.a, s2.b, s1.n)
                if (derivada.a - derivada.b) % derivada.n:
                    _rechazar(f"paso {k}: la conclusión por transitividad no se cumple")
                if not isinstance(d, CongStmt) or d != derivada:
                    _rechazar(f"paso {k}: la congruencia declarada no coincide con la "
                              f"derivada por transitividad")
                conclusiones.append(derivada)

        elif regla == "por_casos":
            if not isinstance(antes, dict):
                _rechazar(f"paso {k}: «antes» de por_casos debe ser un diccionario "
                          f"{{var, valores, referencias, dominio}}")
            var = antes.get("var")
            if not isinstance(var, str) or not re.fullmatch(
                    r"[A-Za-z_][A-Za-z0-9_]*", var.strip()):
                _rechazar(f"paso {k}: por_casos necesita «var» con un nombre válido")
            crudos, refs = antes.get("valores"), antes.get("referencias")
            dominio = antes.get("dominio", paso.get("dominio"))
            if not isinstance(crudos, (list, tuple)) or not isinstance(refs, (list, tuple)):
                _rechazar(f"paso {k}: «valores» y «referencias» deben ser listas")
            if not (1 <= len(crudos) <= LIMITE_CASOS):
                _rechazar(f"paso {k}: el número de casos debe estar entre 1 y {LIMITE_CASOS}")
            if len(refs) < 1 or len(refs) != len(crudos):
                _rechazar(f"paso {k}: hace falta una referencia por caso (al menos 1)")
            if dominio is None:
                _rechazar(f"paso {k}: falta declarar «dominio»: una partición finita no "
                          f"afirma exhaustividad sobre ℝ")
            if not isinstance(dominio, (list, tuple)) or len(dominio) != len(crudos):
                _rechazar(f"paso {k}: «dominio» no coincide en longitud con «valores»")
            valores = tuple(_racional_python(v, que=f"paso {k} (valores)") for v in crudos)
            dominio_vals = tuple(_racional_python(v, que=f"paso {k} (dominio)")
                                 for v in dominio)
            if dominio_vals != valores:
                _rechazar(f"paso {k}: el «dominio» declarado no es exactamente «valores»")
            if len(set(valores)) != len(valores):
                _rechazar(f"paso {k}: hay valores duplicados en la partición de casos")
            d = _term(despues, que=f"paso {k} (despues)")
            objetivo = d if isinstance(d, _Booleano) else _conclusion(
                d, motivo=f"paso {k} (despues)")
            representante = None
            for idx, (valor, ref) in enumerate(zip(valores, refs)):
                if isinstance(ref, bool) or not isinstance(ref, int) or \
                        ref < 0 or ref >= k - 1:
                    _rechazar(f"paso {k}: la referencia {ref!r} está fuera de rango "
                              f"(pasos anteriores: 0..{k - 2})")
                previa = conclusiones[ref]
                _misma_conclusion(previa, objetivo,
                                  f"paso {k}: caso {idx + 1} (x = {valor})")
                if representante is None and isinstance(previa, _Booleano):
                    representante = previa
            # Para una conclusión lógica se conserva el enunciado re-derivado de
            # uno de los casos: la tesis booleana no se acepta sin él.
            conclusiones.append(representante if isinstance(objetivo, _Booleano)
                                and representante is not None else objetivo)

        elif regla == "induccion_polinomica":
            # Todo se re-deriva en _induccion_rederivada: ni el «despues» ni la
            # tesis se creen. Sólo se acepta «verdadero» o la propia igualdad.
            induccion = _induccion_rederivada(
                antes, que=f"paso {k} (induccion_polinomica)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor is not True:
                    _rechazar(f"paso {k}: la inducción re-derivada es verdadera; el "
                              f"«despues» declarado no coincide y no se acepta como prueba")
            elif isinstance(d, tuple):
                _exactos(d[0], induccion.L, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], induccion.R, f"paso {k} (despues, lado derecho)")
            else:
                _rechazar(f"paso {k}: el «despues» de induccion_polinomica debe ser "
                          f"«verdadero»/True o la igualdad L = R re-derivada")
            conclusiones.append(induccion)

        elif regla == "absurdo":
            if not isinstance(antes, (list, tuple)):
                _rechazar(f"paso {k}: absurdo necesita una lista de 2.."
                          f"{LIMITE_ABSURDO} cadenas en «antes»")
            if not 2 <= len(antes) <= LIMITE_ABSURDO:
                _rechazar(f"paso {k}: absurdo necesita entre 2 y {LIMITE_ABSURDO} "
                          f"cadenas (llegaron {len(antes)})")
            restricciones = []
            for idx, cadena in enumerate(antes):
                restricciones.extend(_cadena_a_restricciones(
                    cadena, que=f"paso {k} (absurdo, cadena {idx + 1})"))
            if not _contradiccion_racional(restricciones):
                _rechazar(f"paso {k}: el conjunto de cadenas es consistente; no se "
                          f"deriva «falso» (sólo orden racional cerrado)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not False:
                _rechazar(f"paso {k}: el «despues» de absurdo debe ser «falso»/False; "
                          f"el «despues» no se acepta como prueba")
            # ex falso acotado: la tesis puede ser «falso» o una igualdad ya
            # declarada como hipótesis, nunca una igualdad cualquiera.
            hip_igualdades = tuple(h for h in hipotesis if isinstance(h, tuple))
            conclusiones.append(_Absurdo(tuple(restricciones), hip_igualdades))

        elif regla == "recurrencia_lineal":
            # Todo se re-deriva en _recurrencia_rederivada: ni el «despues» ni
            # la tesis se creen. Sólo se acepta «verdadero» o la igualdad cerrada.
            rec = _recurrencia_rederivada(
                antes, que=f"paso {k} (recurrencia_lineal)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor is not True:
                    _rechazar(f"paso {k}: la recurrencia re-derivada satisface la "
                              f"condición inicial y el paso; el «despues» declarado no "
                              f"coincide y no se acepta como prueba")
            elif isinstance(d, tuple):
                _exactos(d[0], rec.cerrada_izq, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], rec.F, f"paso {k} (despues, forma cerrada)")
            else:
                _rechazar(f"paso {k}: el «despues» de recurrencia_lineal debe ser "
                          f"«verdadero»/True o la igualdad a(n) = F re-derivada")
            conclusiones.append(rec)

        elif regla == "raiz_exacta":
            rz = _raiz_rederivada(antes, que=f"paso {k} (raiz_exacta)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor != rz.valor:
                    _rechazar(f"paso {k}: el valor de la raíz re-derivado es {rz.valor}, "
                              f"declarado {d.valor}; el «despues» no se acepta como prueba")
            elif isinstance(d, tuple):
                if rz.valor is not True:
                    _rechazar(f"paso {k}: la igualdad de la raíz re-derivada es falsa; "
                              f"no se puede declarar como conclusión")
                _exactos(d[0], rz.lhs, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], rz.R, f"paso {k} (despues, lado derecho)")
            else:
                _rechazar(f"paso {k}: el «despues» de raiz_exacta debe ser "
                          f"«verdadero»/«falso», un booleano o la igualdad re-derivada")
            conclusiones.append(rz)

        elif regla == "division_polinomica":
            # Todo se re-deriva en _division_rederivada: ni el «despues» ni el
            # cociente/resto declarados se creen. Sólo se acepta «verdadero» o
            # la propia identidad A = B·Q + R re-derivada.
            div = _division_rederivada(
                antes, que=f"paso {k} (division_polinomica)")
            d = _term(despues, que=f"paso {k} (despues)")
            if isinstance(d, _Booleano):
                if d.valor is not True:
                    _rechazar(f"paso {k}: la división re-derivada es verdadera; el "
                              f"«despues» declarado no coincide y no se acepta como prueba")
            elif isinstance(d, tuple):
                _exactos(d[0], div.A, f"paso {k} (despues, lado izquierdo)")
                _exactos(d[1], div.identidad, f"paso {k} (despues, lado derecho)")
            else:
                _rechazar(f"paso {k}: el «despues» de division_polinomica debe ser "
                          f"«verdadero»/True o la igualdad A = B·Q + R re-derivada")
            conclusiones.append(div)

        elif regla == "induccion_suma":
            # Todo se re-deriva en _induccion_suma_rederivada; sólo se acepta
            # «verdadero» como «despues» (la suma no es una expresión del motor).
            suma = _induccion_suma_rederivada(antes, que=f"paso {k} (induccion_suma)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de induccion_suma debe ser "
                          f"«verdadero»/True")
            conclusiones.append(suma)

        elif regla == "induccion_producto":
            prod = _induccion_producto_rederivada(antes, que=f"paso {k} (induccion_producto)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de induccion_producto debe ser "
                          f"«verdadero»/True")
            conclusiones.append(prod)

        elif regla == "divisibilidad_entera":
            res_bool = divisibilidad_entera_rederivada(antes, que=f"paso {k} (divisibilidad_entera)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de divisibilidad_entera debe ser «verdadero»/True")
            conclusiones.append(res_bool)

        elif regla == "desigualdad_sos":
            res_bool = desigualdad_sos_rederivada(antes, que=f"paso {k} (desigualdad_sos)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de desigualdad_sos debe ser «verdadero»/True")
            conclusiones.append(res_bool)

        elif regla == "equivalencia_racional":
            res_bool = equivalencia_racional_rederivada(antes, que=f"paso {k} (equivalencia_racional)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de equivalencia_racional debe ser «verdadero»/True")
            conclusiones.append(res_bool)

        elif regla == "contrarreciproco":
            res_bool = contrarreciproco_rederivada(antes, que=f"paso {k} (contrarreciproco)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de contrarreciproco debe ser «verdadero»/True")
            conclusiones.append(res_bool)

        elif regla == "desigualdad_intervalo":
            res_bool = desigualdad_intervalo_rederivada(antes, que=f"paso {k} (desigualdad_intervalo)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de desigualdad_intervalo debe ser «verdadero»/True")
            conclusiones.append(res_bool)

        elif regla == "identidad_trigonometrica":
            res_bool = identidad_trigonometrica_rederivada(antes, que=f"paso {k} (identidad_trigonometrica)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de identidad_trigonometrica debe ser «verdadero»/True")
            conclusiones.append(res_bool)

        elif regla == "reduccion_al_absurdo":
            res_bool = reduccion_al_absurdo_rederivada(antes, que=f"paso {k} (reduccion_al_absurdo)")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de reduccion_al_absurdo debe ser «verdadero»/True")
            conclusiones.append(res_bool)

        elif regla == "deduccion_proposicional":
            import itertools
            from academic_core.domain.circuits.mathlab import logica_proposicional as LP
            if not isinstance(antes, dict) or "premisas" not in antes or "conclusion" not in antes:
                _rechazar(f"paso {k}: deduccion_proposicional requiere dict con 'premisas' y 'conclusion'")
            premisas_raw = antes["premisas"]
            concl_raw = antes["conclusion"]
            if not isinstance(premisas_raw, (list, tuple)) or not (1 <= len(premisas_raw) <= 16):
                _rechazar(f"paso {k}: deduccion_proposicional requiere 1..16 premisas")
            if not isinstance(concl_raw, str) or not concl_raw.strip():
                _rechazar(f"paso {k}: deduccion_proposicional requiere conclusión no vacía")
            try:
                premisas_ast = [LP._parse_logica(str(p)) for p in premisas_raw]
                concl_ast = LP._parse_logica(concl_raw)
            except Exception as exc:  # noqa: BLE001
                _rechazar(f"paso {k}: fórmula proposicional inválida: {exc}")
            variables = sorted({v for f in (*premisas_ast, concl_ast) for v in LP._vars_logica(f)})
            if len(variables) > 8:
                _rechazar(f"paso {k}: deduccion_proposicional admite como máximo 8 variables (llegaron {len(variables)})")
            for vals in itertools.product((False, True), repeat=len(variables)):
                env = dict(zip(variables, vals))
                if all(LP._eval_logica(p, env) for p in premisas_ast) and not LP._eval_logica(concl_ast, env):
                    ce = ", ".join(f"{v}={'V' if val else 'F'}" for v, val in env.items())
                    _rechazar(f"paso {k}: la conclusión no se deduce de las premisas (contraejemplo: {ce})")
            d = _term(despues, que=f"paso {k} (despues)")
            if not isinstance(d, _Booleano) or d.valor is not True:
                _rechazar(f"paso {k}: el «despues» de deduccion_proposicional debe ser «verdadero»/True")
            conclusiones.append(_Booleano(True, enunciado=("deduccion_proposicional", tuple(str(p) for p in premisas_raw), concl_raw)))

        else:  # regla == "teorema": el llamador suministra el dato comprobado
            ref = paso.get("referencia", paso.get("teorema"))
            if not isinstance(ref, str) or ref not in teoremas:
                _rechazar(f"paso {k}: no se suministró el resultado del teorema «{ref}»")
            res = teoremas[ref]
            sello = _sello_de(res)
            if sello in _SELLOS_RECHAZADOS or sello != "verificado":
                _rechazar(f"paso {k}: el sello del teorema es {sello!r}: no sirve "
                          f"como justificación de una prueba")
            tesis_t = _term(_tesis_de(res), que=f"la tesis del teorema «{ref}»")
            d = _term(despues, que=f"el «despues» del paso {k}")
            _mismo_termino(tesis_t, d, f"paso {k} (teorema)")
            conclusiones.append(_conclusion(d, motivo=f"paso {k}"))

    # La cadena debe terminar EN la tesis. No basta con que un paso cualquiera
    # la haya mencionado: el último eslabón es el que cuenta.
    final = conclusiones[-1]
    if isinstance(final, _Booleano):
        if isinstance(tesis, _Booleano):
            if final.enunciado is None or final.valor != tesis.valor:
                _rechazar("la cadena no alcanza la tesis (valor lógico)")
        elif isinstance(tesis, (PertStmt, ParaTodoStmt, CongStmt)):
            if final.valor is not True or final.enunciado != tesis:
                _rechazar("la cadena no alcanza la tesis (enunciado finito)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Desigualdad):
        if isinstance(tesis, _Desigualdad):
            if final != tesis:
                _rechazar("la cadena no alcanza la tesis (relación de desigualdad)")
        elif isinstance(tesis, tuple) and final.relacion == "=":
            # conclusión «=» de una cadena toda de igualdades frente a una tesis
            # escrita como igualdad suelta: se comparan los racionales exactos.
            _exactos(mx.Num(final.lhs), tesis[0],
                     "la cadena no alcanza la tesis (lado izquierdo)")
            _exactos(mx.Num(final.rhs), tesis[1],
                     "la cadena no alcanza la tesis (lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, CongStmt):
        if not isinstance(tesis, CongStmt) or final != tesis:
            _rechazar("la cadena no alcanza la tesis (congruencia)")
    elif isinstance(final, _Induccion):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not True:
                _rechazar("la cadena no alcanza la tesis (inducción: se esperaba «verdadero»)")
        elif isinstance(tesis, tuple):
            _exactos(final.L, tesis[0], "la cadena no alcanza la tesis (L, lado izquierdo)")
            _exactos(final.R, tesis[1], "la cadena no alcanza la tesis (R, lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _InduccionProducto):
        if not isinstance(tesis, _Booleano) or tesis.valor is not True:
            _rechazar("la cadena no alcanza la tesis (producto por inducción: se esperaba "
                      "«verdadero»)")
    elif isinstance(final, _InduccionSuma):
        if not isinstance(tesis, _Booleano) or tesis.valor is not True:
            _rechazar("la cadena no alcanza la tesis (suma por inducción: se esperaba "
                      "«verdadero»)")
    elif isinstance(final, _Absurdo):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not False:
                _rechazar("la cadena no alcanza la tesis (absurdo: se esperaba «falso»)")
        elif isinstance(tesis, tuple):
            if not any(_equiv(h[0], tesis[0]) and _equiv(h[1], tesis[1])
                       for h in final.hip_igualdades):
                _rechazar("la cadena no alcanza la tesis "
                          "(la igualdad no es una hipótesis declarada)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Recurrencia):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not True:
                _rechazar("la cadena no alcanza la tesis "
                          "(recurrencia: se esperaba «verdadero»)")
        elif isinstance(tesis, tuple):
            _exactos(final.cerrada_izq, tesis[0],
                     "la cadena no alcanza la tesis (recurrencia, lado izquierdo)")
            _exactos(final.F, tesis[1],
                     "la cadena no alcanza la tesis (recurrencia, forma cerrada)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Raiz):
        if isinstance(tesis, _Booleano):
            if tesis.valor != final.valor:
                _rechazar("la cadena no alcanza la tesis (raíz: valor lógico distinto)")
        elif isinstance(tesis, tuple):
            if final.valor is not True:
                _rechazar("la cadena no alcanza la tesis "
                          "(raíz: la igualdad re-derivada es falsa)")
            _exactos(final.lhs, tesis[0], "la cadena no alcanza la tesis (raíz, lado izquierdo)")
            _exactos(final.R, tesis[1], "la cadena no alcanza la tesis (raíz, lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(final, _Division):
        if isinstance(tesis, _Booleano):
            if tesis.valor is not True:
                _rechazar("la cadena no alcanza la tesis "
                          "(división: se esperaba «verdadero»)")
        elif isinstance(tesis, tuple):
            _exactos(final.A, tesis[0],
                     "la cadena no alcanza la tesis (división, lado izquierdo)")
            _exactos(final.identidad, tesis[1],
                     "la cadena no alcanza la tesis (división, lado derecho)")
        else:
            _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")
    elif isinstance(tesis, tuple):
        _exactos(final[0], tesis[0], "la cadena no alcanza la tesis (lado izquierdo)")
        _exactos(final[1], tesis[1], "la cadena no alcanza la tesis (lado derecho)")
    elif isinstance(tesis, mx.Expr):
        _exactos(final[0], tesis, "la cadena no alcanza la tesis")
        _exactos(final[1], tesis, "la cadena no alcanza la tesis")
    else:
        _rechazar("la cadena no alcanza la tesis (forma de enunciado distinta)")

    n = len(conclusiones)
    return {
        "verdict": "probada",
        "pasos_verificados": n,
        "detalle": (f"{n} paso(s) re-derivados por el kernel; la conclusión final "
                    f"coincide con la tesis por ruta exacta"),
    }


def clasifica_traza(obj: object) -> dict:
    """Clasifica una traza axiomática citada con honestidad.

    Las 6 trazas de ``teoremas_calculo.py`` son texto de manual: el motor no
    comprueba sus pasos. Nunca se etiqueta como verificada mecánicamente.
    """
    comun = {
        "tipo": "traza_citada",
        "verificada_mecanicamente": False,
        "motivo": "texto de manual; el motor no comprueba los pasos",
        "veredicto": "NO VERIFICADO",
        "sello": V.NUMERIC_ONLY,
    }
    if obj is None:
        return dict(comun, id_teorema="", nombre="", referencia="", num_pasos=0,
                    conclusion="")
    return dict(
        comun,
        id_teorema=str(getattr(obj, "id_teorema", "")),
        nombre=str(getattr(obj, "nombre", "")),
        referencia=str(getattr(obj, "referencia", "")),
        num_pasos=len(getattr(obj, "pasos", ()) or ()),
        conclusion=str(getattr(obj, "conclusion", "")),
    )
