# SPDX-License-Identifier: MIT
"""Matrices con nombre, como en un examen: «A = […], B = […]. Halla X tal que AX + X = B», «|(2C)^100|», «¿para qué a es A·Aᵗ diagonal?»."""

from __future__ import annotations

import re

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess

_NAMED = re.compile(r"([A-Z])\s*=\s*(\[\s*\[.*?\]\s*\]|\[[^\[\]]*\]|\\begin\{[bpv]?matrix\}.*?\\end\{[bpv]?matrix\})", re.DOTALL)
#: palabras que acompañan a las matrices o a la petición sin cambiarla
_AROUND = (r"\b(?:dad[oa]s?|sean?|siendo|donde|con|si|consider(?:a|amos|ese|e|en)|en|siguientes|las?|los|el|del?|matri(?:z|ces)|calcul(?:a|ar|e|en)|hall(?:a|ar|e|en)|obten(?:er|ga|gan)?|determin(?:a|ar|e|en)|encuentr(?:a|e|en)|efectua|haz|resuelve|resolver|resuelva|despeja(?:r)?|ecuacion(?:es)?|matricial(?:es)?|"
           r"valor(?:es)?|para|que|cual(?:es)?|se|cumpla|cumple|verifica|verifique|satisfac[ea]|satisfaga|tal(?:es)?|una?|sea|es|son|parametro|real(?:es)?|numero|y|identidad|tenga|tiene|sabiendo|siguiente|igualdad)\b")
_KINDS = ((r"\bdiagonal\b", "diagonal"), (r"\bantisimetrica\b", "antisimetrica"), (r"\bsimetrica\b", "simetrica"), (r"\bno\s+(?:\w+\s+)?(?:invers(?:a|ible)|invertible|regular)\b|\bsingular\b", "singular"),
          (r"\binvers(?:a|ible)\b|\binvertible\b|\bregular\b", "invertible"), (r"\bortogonal\b", "ortogonal"), (r"\bnula\b", "nula"))
_FORMULA = r"[-+*/·×()|\[\]\sA-Zλμ\dᵗᵀ²³⁻¹^'′.−=a-z]+"


def _rows(text: str) -> str:
    """La matriz como «[1, 2; 3, 4]», venga con corchetes dobles, espacios o en LaTeX."""
    if text.startswith("\\"):
        inside = re.sub(r"\\(?:begin|end)\{\w+\}", "", text)
        rows = [f.split("&") for f in re.split(r"\\\\", inside) if f.strip()]
    elif re.match(r"\[\s*\[", text):
        rows = [r.split(",") for r in re.findall(r"\[([^\[\]]+)\]", text[1:])]
    else:
        rows = [r.split(",") if "," in r else r.split() for r in re.split(r"[;\n]", text[1:-1]) if r.strip()]
    return "[" + "; ".join(", ".join(c.strip() for c in r) for r in rows) + "]"


def named_matrices(text: str) -> list[Guess]:
    if m := re.fullmatch(r"\s*(?:(?i:resuelve|halla|calcula) (?:X (?:en |si )?)?)?(?:(\[[^=]+\])\s*[*·]?\s*X|X\s*[*·]?\s*(\[[^=]+\]))\s*=\s*(\[[^=]+\])\s*\.?\s*", text):       # [2 1; 1 3]·X = [3; 5]
        text = f"{'A*X' if m[1] else 'X*A'} = B, A = {m[1] or m[2]}, B = {m[3]}"
    named = list(_NAMED.finditer(text))
    if not named:
        return []
    matrices = "; ".join(f"{m[1]} = {_rows(m[2])}" for m in named)
    names = {m[1] for m in named}
    rest = _NAMED.sub(" ", text)
    for m in re.finditer(r"\b(?:siendo|donde|con|y|sea)\s+(?P<n>[A-HJ-SU-WYZ])\s*=\s*(?P<f>(?=[^\s=,.;]*[A-Z])[-+*/·()\dA-Zᵗᵀ²³⁻¹^'′\s]+?)\s*(?=[,.;?]|$|\s[a-zñ]{2,})", rest):      # «siendo C = 2(A⁻¹)ᵗ»: se pone en su sitio
        if m["n"] not in names and set(re.findall(r"[A-Z]", re.sub(r"\^\(?T\)?", "", m["f"]))) <= names | {"I"} and m["n"] not in m["f"]:
            out = rest[:m.start()] + " " + rest[m.end():]
            return named_matrices(re.sub(rf"(?<![A-Za-z]){m['n']}(?![a-z])", f"({m['f'].strip()})", out) + " " + " ".join(q[0] for q in named)) if re.search(rf"(?<![A-Za-z]){m['n']}(?![a-z])", out) else []
    low = plain(rest)
    if len(low) != len(rest):
        rest = low = plain(rest)
    kind = ""
    for pattern, name in _KINDS:
        if m := re.search(pattern, low):
            kind, rest, low = name, rest[:m.start()] + " " + rest[m.end():], low[:m.start()] + " " + low[m.end():]
            break
    wanted = re.search(r"valor(?:es)? (?:reales )?(?:del parametro (?:real )?)?(?:de |del )?([a-zλμ])\b(?=\s+(?:para|tal|que|se|la|es|tiene|hace)|\s*,)|(?:halla|calcula|determina|encuentra)\s+([a-zλμ])\s+(?:para|tal|de)|para (?:que|cuales)\s+([a-zλμ])\s", low)
    letter = next((v for v in wanted.groups() if v), "") if wanted else ""
    if wanted:
        i = next(k for k in (1, 2, 3) if wanted[k])
        rest, low = rest[:wanted.start(i)] + " " + rest[wanted.end(i):], low[:wanted.start(i)] + " " + low[wanted.end(i):]
    det = bool(re.search(r"\bdeterminante\b", low))
    for m in reversed(list(re.finditer(_AROUND + (r"|\bdeterminante\b" if det else ""), low))):
        if re.fullmatch(r"X", rest[m.start():m.end()]):
            continue
        rest = rest[:m.start()] + " " * (m.end() - m.start()) + rest[m.end():]
    formula = re.sub(r"\s+", " ", re.sub(r"[¿?,;:]|\.(?!\d)", " ", rest)).strip()
    formula = re.sub(r"^X (?=.*=)|(?<=\S) X$(?<!. X)", "", formula)
    if not formula or not re.fullmatch(_FORMULA, formula) or re.search(r"[a-z]{2,}", re.sub(r"\bdet\b|\btr\b", "", formula)) or set(re.findall(r"[A-Z]", formula)) - names - {"X", "I", "T"}:
        return []
    if "X" in formula and "X" not in names:
        return [Guess("lineal", {"calculo": "ecuacion", "ecuacion": formula, "matrices": matrices}, "Una ecuación con matrices")] if formula.count("=") == 1 else []
    letters = sorted(set(re.findall(r"(?<![a-z])[a-zλμ](?![a-z])", re.sub(r"[A-Z]\s*=|\bsqrt\b", "", matrices))))
    letter = letter or (letters[0] if len(letters) == 1 else "")
    if letter and (kind or "=" in formula):
        return [Guess("lineal", {"calculo": "para_que", "expr": formula, "propiedad": kind, "letra": letter, "matrices": matrices} if kind else {"calculo": "para_que", "expr": formula, "letra": letter, "matrices": matrices},
                      f"Los valores de {letter} que lo cumplen")]
    if (kind or "=" in formula) and not letters:
        return [Guess("lineal", {"calculo": "para_que", "expr": formula, **({"propiedad": kind} if kind else {}), "matrices": matrices}, "Si lo cumple o no")]
    if kind or "=" in formula:
        return []
    if det and not re.fullmatch(r"\|[^|]*\||det\(.*\)", formula):
        formula = f"det({formula})"
    if m := re.fullmatch(r"(?:e\s*\^\s*\(?|exp\s*\()\s*([A-Z])?\s*\*?\s*(t)?\s*\*?\s*([A-Z])?\s*\)?", formula):
        rows = re.search(rf"{m[1] or m[3]}\s*=\s*\[([^\]]*)\]", matrices) if bool(m[1]) != bool(m[3]) else None
        return [Guess("lineal", {"calculo": "exponencial", "matriz": [[c.strip() for c in r.split(",")] for r in rows[1].split(";")], "t": m[2] or "1"}, "La exponencial de una matriz")] if rows else []
    if (m := re.fullmatch(r"([A-Z])\s*\^\s*\(?([knm])\)?", formula)) and not letters:      # Aⁿ, con el exponente en letra
        rows = re.search(rf"{m[1]}\s*=\s*\[([^\]]*)\]", matrices)
        return [Guess("lineal", {"calculo": "potencia", "matriz": [[int(c) if re.fullmatch(r"-?\d+", c.strip()) else c.strip() for c in r.split(",")] for r in rows[1].split(";")], "k": m[2]}, "La potencia de una matriz con el exponente en letra")] if rows else []
    return [Guess("lineal", {"calculo": "cuenta", "expr": formula, "matrices": matrices}, "Una cuenta con matrices")]


__all__ = ["named_matrices"]
