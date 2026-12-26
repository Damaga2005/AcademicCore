# SPDX-License-Identifier: MIT
"""Fórmulas de los niveles de vibración y rotación de una molécula diatómica (ver ``desarrollo.py``).

Todas las operaciones comparten la misma energía; cada una añade términos. La tabla se arma con las constantes que trae
la operación, así que se ve de qué orden es.
"""

from __future__ import annotations

from .desarrollo import Ley

#: constante → (símbolo, letra, signo, potencia de v + 1/2)
_VIBRA = (("constante_anarmonicidad_xe", "x_{e}", "x", "-", 2), ("constante_y_e", "y_{e}", "y", "+", 3), ("constante_z_e", "z_{e}", "z", "+", 4), ("constante_f_e", "f_{e}", "f", "+", 5), ("constante_g_e", "g_{e}", "g", "+", 6), ("constante_h_e_vib", "h_{e}", "i", "+", 7))
#: constante → (símbolo, letra, potencia de J·(J + 1)); D resta y las demás suman
_ROTA = (("constante_distorsion_centrifuga_Hz", "D_{e}", "D", 2), ("constante_H_e_Hz", "H_{e}", "H", 3), ("constante_L_e_Hz", "L_{e}", "L", 4), ("constante_M_e_Hz", "M_{e}", "M", 5), ("constante_N_e_Hz", "N_{e}", "N", 6), ("constante_O_e_Hz", "O_{e}", "O", 7))
#: término que el motor da aparte → letra de su constante
_SUELTO = {"y": "termino_y_e_J", "z": "termino_z_e_J", "f": "termino_f_e_J", "g": "termino_g_e_J", "i": "termino_h_e_vib_J", "D": "termino_distorsion_centrifuga_J", "H": "termino_H_e_J", "L": "termino_L_e_J", "M": "termino_M_e_J", "N": "termino_N_e_J", "O": "termino_O_e_J"}

_FOTON = {"h": "h|=h|J\\cdot s", "c": "c|=c|m/s", "e": "e|=e|C", "E": r"\Delta E|delta_E_J|J", "V": r"\Delta E|delta_E_eV|eV", "l": r"\lambda|lambda_m|m"}


def _signo(potencia: int) -> str:
    return "-" if potencia == 2 else "+"


def _niveles(d):
    # los dos sumandos grandes solo los da el motor en las operaciones de menor orden
    vibra = [x for x in _VIBRA if x[0] in d]
    rota = [x for x in _ROTA if x[0] in d]
    s = _FOTON | {
        "n": r"\nu|frecuencia_vibracion_Hz|Hz", "B": "B|constante_rotacional_Hz|Hz", "a": r"\alpha|constante_acoplamiento_Hz|Hz", "v": "v|v_inicial|", "J": "J|J_inicial|", "K": "J'|J_final|",
        "p": "w||", "q": "w'||", "r": "j||", "s": "j'||", "G": r"\Delta E_{vib}|" + ("termino_vibracional_J" if vibra and not rota else "") + "|J", "R": r"\Delta E_{rot}||J", "A": r"\Delta E_{acop}|" + ("" if rota else "termino_acoplamiento_J") + "|J",
    }
    dados = {x[2] for x in vibra[1:][-2:]} | {x[2] for x in (rota[1:][-2:] or rota)}          # los que el motor da por separado
    s |= {letra: f"{simbolo}|{clave}|" for clave, simbolo, letra, _signo, _n in vibra} | {letra: f"{simbolo}|{clave}|Hz" for clave, simbolo, letra, _n in rota}
    s |= {f"t{letra}": f"\\Delta E_{{{s[letra].partition('_')[0]}}}|{ruta}|J" for letra, ruta in _SUELTO.items() if letra in dados}
    ley = r"\frac{E(v,J)}{h}\;=\;\nu\left(w" + "".join(f" {g} {t}w^{{{n}}}" for _c, t, _l, g, n in vibra) + r"\right) + B\,j - \alpha\,w\,j" + "".join(f" {_signo(n)} {t}j^{{{n}}}" for _c, t, _l, n in rota) + r",\quad w = v + \frac{1}{2},\quad j = J\left(J + 1\right)"
    dv = r"\left(«q» - «p»" + "".join(rf" {g} «{x}»·\left(«q»^{{{n}}} - «p»^{{{n}}}\right)" for _c, _t, x, g, n in vibra) + r"\right)"
    dr = r"\left(«B»·\left(«s» - «r»\right)" + "".join(rf" {_signo(n)} «{x}»·\left(«s»^{{{n}}} - «r»^{{{n}}}\right)" for _c, _t, x, n in rota) + r"\right)"
    sueltos = [("", f"t{x}", ("-" if g == "-" else "") + rf"«h»·«n»·«{x}»·\left(«q»^{{{n}}} - «p»^{{{n}}}\right)") for _c, _t, x, g, n in vibra if f"t{x}" in s]
    sueltos += [("", f"t{x}", ("-" if n == 2 else "") + rf"«h»·«{x}»·\left(«s»^{{{n}}} - «r»^{{{n}}}\right)") for _c, _t, x, n in rota if f"t{x}" in s]
    if sueltos:
        sueltos[0] = ("Lo que aportan los últimos términos", *sueltos[0][1:])
    return s, [
        ("Energía de cada nivel", "", ley), ("La molécula sube un nivel de vibración y cambia uno de rotación", "K", f"«J» {'+' if d['rama'] == 'R' else '-'} 1"),
        ("", "p", r"«v» + \frac{1}{2}"), ("", "q", r"«v» + 1 + \frac{1}{2}"), ("", "r", r"«J»·\left(«J» + 1\right)"), ("", "s", r"«K»·\left(«K» + 1\right)"),
        ("Diferencia entre los dos niveles", "G", f"«h»·«n»·{dv}"), ("", "R", f"«h»·{dr}"), ("", "A", r"-«h»·«a»·\left(«q»·«s» - «p»·«r»\right)"), *sueltos, *_foton("«G» + «R» + «A»"),
    ]


def _foton(energia: str = ""):
    return [*([("Energía del fotón", "E", energia), ("", "V", r"\frac{«E»}{«e»}")] if energia else [("Energía del fotón", "V", r"\frac{«E»}{«e»}")]), ("", "l", r"\frac{«h»·«c»}{«E»}")]


def _dunham(d):
    s = _FOTON | {"k": r"\tilde{\nu}|numero_onda_cm1|cm^{-1}", "J": "J|J_inicial|", "K": "J'|J_final|"}
    return s, [
        ("Serie de Dunham: 44 coeficientes", "", r"\frac{E(v,J)}{h}\;=\;\sum_{l,j} Y_{lj}\left(v + \frac{1}{2}\right)^{l}\left[J\left(J + 1\right)\right]^{j}"), ("", "K", f"«J» {'+' if d['rama'] == 'R' else '-'} 1"),
        *_foton(), ("", "k", r"\frac{1}{100·«l»}"),
    ]


LEYES: list[Ley] = [
    *(Ley(f"niveles_moleculares_{x}", {}, (), segun=_niveles) for x in ("acoplados", "anarmonicos", "distorsion_centrifuga", "orden_superior", "tercer_orden", "cuarto_orden", "quinto_orden", "sexto_orden")),
    Ley("niveles_moleculares_dunham_completo", {}, (), segun=_dunham),
]

__all__ = ["LEYES"]
