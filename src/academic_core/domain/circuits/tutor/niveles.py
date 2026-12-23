# SPDX-License-Identifier: MIT
"""CI-14 (§16.2): los cinco niveles de explicación, desde la traza y con plantillas fijas.

| nivel | qué muestra |
|---|---|
| ``frase`` | «Resolución DC: V(OUT) = 5.455 V; I(R1) = 4.545 mA» |
| ``resumen`` | resultado, método, hipótesis y sello |
| ``pasos`` | cadena de pasos: fórmula, sustitución y resultado |
| ``detallado`` | pasos + por qué cada elección y por qué no las otras |
| ``demostracion`` | detallado + la deducción de las fórmulas que usa (catálogo, con comprobación independiente; ese bloque no sale de la traza y va aparte del verificador) |

Todo el texto sale de plantillas deterministas sobre el ``Explicable`` (sin modelo de lenguaje).
Cada texto generado pasa por el verificador de cifras **contra la propia traza**: si una cifra, un
nombre o una unidad no está, el texto se descarta y se devuelve la traza cruda con el aviso
(§16.1). El sello va siempre; una explicación sin verificar lo dice con su causa (§16.6.1).
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.tutor import cifras as CF
from academic_core.domain.circuits.tutor import honestidad as HO
from academic_core.domain.circuits.tutor.explicable import Explicable, PasoE

NIVELES = ("frase", "resumen", "pasos", "detallado", "demostracion")
NIVEL_POR_DEFECTO = "pasos"
MAX_RESULTADOS_FRASE = 3


class NivelDesconocido(ValueError):
    pass


@dataclass(frozen=True)
class Explicacion:
    nivel: str
    texto: str                 # el que se enseña (verificado, o la traza cruda si no pasó)
    verificado_cifras: bool    # ¿pasó el verificador de cifras?
    motivo: str = ""           # por qué se descartó, si se descartó
    crudo: bool = False        # True: se muestra la traza cruda
    sello: str = ""            # línea del sello (§16.6.1)
    hipotesis: tuple = ()      # visibles siempre (§16.6.2)
    digest: str = ""
    pasos_referidos: tuple = ()   # n de los pasos que cita (para pintarlos en el esquema)


def explica_latex(e: Explicable, nivel: str = NIVEL_POR_DEFECTO) -> str:
    """Explicación determinista en Markdown + LaTeX sobre un ``Explicable`` (los 5 niveles).

    Conserva exactamente las cifras, hipótesis y sello de la traza del motor,
    tipografiando fórmulas, sustituciones y resultados finales en bloques LaTeX.
    """
    from academic_core.domain.circuits.circuits.latex_pasos import (
        expresion_a_latex,
        paso_a_latex,
        resumen_cajas_latex,
    )

    valida_nivel(nivel)
    lineas: list[str] = [f"# {e.titulo}", ""]
    rs = {r.nombre: r.mostrar for r in e.resultados if r.mostrar}
    if nivel == "frase":
        if rs:
            pares = ", \\; ".join(f"{expresion_a_latex(k)} = {expresion_a_latex(v)}" for k, v in list(rs.items())[:MAX_RESULTADOS_FRASE])
            lineas.append(f"$$\n\\boxed{{{pares}}}\n$$")
        else:
            lineas.append("Sin resultado numérico.")
        return "\n".join(lineas)

    lineas.append(f"**Método:** {e.metodo}")
    if e.validez:
        lineas.append(f"**Validez:** {e.validez}")
    if rs:
        lineas.extend(["", "$$", resumen_cajas_latex(rs), "$$"])

    if nivel in ("pasos", "detallado", "demostracion") and e.pasos:
        lineas.extend(["", "## Desarrollo paso a paso", ""])
        det = nivel in ("detallado", "demostracion")
        for p in e.pasos:
            lineas.append(f"### Paso {p.n} — `{p.fase}` · {p.metodo}: {p.regla}")
            tex = paso_a_latex(p)
            if tex:
                lineas.extend(["", "$$", tex, "$$"])
            if p.sustitucion:
                lineas.append(f"- **Sustitución:** ${expresion_a_latex(p.sustitucion)}$")
            if det and p.motivo:
                lineas.append(f"- **Por qué:** {p.motivo}")
            if det and p.motivo_no:
                lineas.append(f"- **Por qué no otros métodos:** {p.motivo_no}")
            if p.comprobacion:
                lineas.append(f"- **Comprobación:** {p.comprobacion}")
            lineas.append("")

    lineas.extend(["## Hipótesis", ""] + _hipotesis_lineas(e))
    if e.sello:
        lineas.extend(["", f"**Sello:** {e.sello}"])
    return "\n".join(lineas).strip()


def valida_nivel(nivel) -> str:
    if nivel not in NIVELES:
        raise NivelDesconocido(f"nivel {nivel!r}; los niveles son {', '.join(NIVELES)}")
    return nivel


def _resultados(e: Explicable, limite=None) -> str:
    rs = [r for r in e.resultados if r.mostrar]
    if limite is not None:
        rs = rs[:limite]
    return "; ".join(f"{r.nombre} = {r.mostrar}" for r in rs)


def _frase(e: Explicable) -> str:
    cuerpo = _resultados(e, MAX_RESULTADOS_FRASE) or "sin resultado numérico"
    return f"{e.titulo}: {cuerpo}."


def _hipotesis_lineas(e: Explicable) -> list:
    todas = list(e.hipotesis)
    for p in e.pasos:
        for h in p.hipotesis:
            if h not in todas:
                todas.append(h)
    if not todas:
        return ["- Sin hipótesis declaradas por el motor."]
    marca = {"CONFIRMADA": "✔", "REFUTADA": "✘", "SUPUESTA": "…"}
    return [f"- {marca.get(est, '…')} {txt} [{est}]" for txt, est in todas]


def _resumen(e: Explicable) -> str:
    out = [f"**{e.titulo}**", "", f"Resultado: {_resultados(e) or 'sin resultado numérico'}.",
           f"Método: {e.metodo}."]
    if e.validez:
        out.append(f"Válido si: {e.validez}.")
    out += ["", "Hipótesis:"] + _hipotesis_lineas(e)
    return "\n".join(out)


def _linea_paso(p: PasoE, total: int, detallado: bool) -> list:
    out = [f"{p.n}. **{p.regla}** ({p.fase} · {p.metodo})"]
    if p.antes:
        out.append(f"   - Antes: {p.antes}")
    if p.sustitucion:
        out.append(f"   - Con: {p.sustitucion}")
    if p.despues:
        out.append(f"   - Resultado: {p.despues}")
    if p.unidades:
        out.append(f"   - Unidades: {p.unidades}")
    if detallado:
        if p.motivo:
            out.append(f"   - Por qué: {p.motivo}")
        if p.motivo_no:
            out.append(f"   - Por qué no los otros: {p.motivo_no}")
        for h, est in p.hipotesis:
            out.append(f"   - Hipótesis: {h} [{est}]")
        if p.comprobacion:
            out.append(f"   - Comprobación: {p.comprobacion}")
    return out


def _pasos(e: Explicable, detallado: bool) -> str:
    out = [f"**{e.titulo}** — {len(e.pasos)} pasos", ""]
    for p in e.pasos:
        out += _linea_paso(p, len(e.pasos), detallado)
    out += ["", f"Resultado: {_resultados(e) or 'sin resultado numérico'}."]
    if detallado:
        out += ["", "Hipótesis:"] + _hipotesis_lineas(e)
        if e.validez:
            out.append(f"\nVálido si: {e.validez}.")
    return "\n".join(out)


def _bloque_demostracion(e: Explicable) -> str:
    """Las deducciones del catálogo que vienen al caso. **No sale de la traza** (son fórmulas
    generales con sus propios números), así que no pasa por el verificador de cifras: va aparte y
    se rotula como texto de catálogo, con su comprobación independiente."""
    from academic_core.domain.circuits.tutor import demostraciones as DE
    ds = DE.aplicables(e)
    if not ds:
        return ("**Demostración**: el catálogo no trae la deducción de las fórmulas de esta "
                "resolución (no se inventa una).")
    out = ["**Demostración de las fórmulas usadas** (texto de catálogo: no depende de los datos "
           "de esta resolución)"]
    for d in ds:
        out += ["", f"*{d.titulo}*"] + [f"{k}. {s}" for k, s in enumerate(d.pasos, start=1)]
        out.append(f"Comprobación independiente: {d.comprobacion_texto()}")
    return "\n".join(out)


def _traza_cruda(e: Explicable) -> str:
    """La traza tal cual, sin plantillas: lo que se enseña si el texto no pasó el verificador."""
    lineas = [f"[traza cruda] {e.titulo} ({e.metodo})"]
    for p in e.pasos:
        lineas.append(f"{p.n}. [{p.fase} · {p.metodo}] {p.regla} | antes: {p.antes} | con: "
                      f"{p.sustitucion} | después: {p.despues} | por qué: {p.motivo}")
    for r in e.resultados:
        lineas.append(f"resultado {r.nombre} = {r.valor} {r.unidad}".strip())
    return "\n".join(lineas)


def explica(e: Explicable, nivel: str = NIVEL_POR_DEFECTO, certificado: bool = False) -> Explicacion:
    """La explicación de ``e`` en ``nivel``. Siempre con sello e hipótesis; si el texto no pasa el
    verificador de cifras, devuelve la traza cruda con el motivo (nunca el texto dudoso)."""
    valida_nivel(nivel)
    if nivel == "frase":
        cuerpo = _frase(e)
    elif nivel == "resumen":
        cuerpo = _resumen(e)
    elif nivel == "pasos":
        cuerpo = _pasos(e, False)
    elif nivel == "detallado":
        cuerpo = _pasos(e, True)
    else:
        cuerpo = _pasos(e, True)          # la parte de la traza; la deducción se añade aparte
    sello = HO.sello_texto(e)
    texto = f"{cuerpo}\n\n{sello}"
    refs = tuple(p.n for p in e.pasos)
    ctx = e.contexto()
    ctx.anade_numero(len(e.pasos))        # «9 pasos»: un recuento de la propia traza
    v = CF.verifica(texto, ctx)
    prohibido = HO.afirmaciones_no_certificadas(texto, certificado, ctx.nombres)
    if not v.ok or prohibido:
        motivo = v.motivo or ""
        if prohibido:
            motivo = (motivo + "; " if motivo else "") + \
                "afirma «" + "», «".join(prohibido) + "» sin certificación"
        crudo = _traza_cruda(e)
        return Explicacion(nivel, f"⚠ Texto descartado ({motivo}).\n\n{crudo}\n\n{sello}", False,
                           motivo, True, sello, tuple(_hip_tuplas(e)), e.digest, refs)
    if nivel == "demostracion":
        texto = f"{texto}\n\n{_bloque_demostracion(e)}"
    return Explicacion(nivel, texto, True, "", False, sello, tuple(_hip_tuplas(e)), e.digest, refs)


def _hip_tuplas(e: Explicable):
    vistas = list(e.hipotesis)
    for p in e.pasos:
        for h in p.hipotesis:
            if h not in vistas:
                vistas.append(h)
    return vistas
