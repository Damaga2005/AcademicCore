# SPDX-License-Identifier: MIT
"""DL-11: mutantes a mano sobre ``domain/digital/lectura.py``.

Cada mutante cambia una regla de la lectura; ``tests/test_dl11_lectura.py`` tiene que fallar
con él. Se restaura el fichero al terminar (también si se interrumpe). Uso::

    python tools/dl11_mutacion.py

Resultado registrado (2026-12-08, corte 3): 30/31 detectados (corte 1: 22/23). El que sobrevive, «no seguidos
permitidos», es **equivalente**: con las posiciones tomadas de las columnas de tinta
(ordenadas en x) una barra no puede cubrir glifos no seguidos; la comprobación queda de
defensa. Un mutante más («orden dentro-afuera») resultó equivalente y se quitó la
ordenación que mutaba (no hacía nada).
"""
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
P = RAIZ / "src" / "academic_core" / "domain" / "digital" / "lectura.py"
ORIG = P.read_text()
M = [
 ("barra: ancho 3x → 1x", "c.ancho >= 3 * max(c.alto, 1)", "c.ancho >= 1 * max(c.alto, 1)"),
 ("barra: sin límite de grosor", "and 4 * c.alto <= alto_max", ""),
 ("cubre parcial no falla", "if _CUARTO < f < _TRES_CUARTOS:", "if False:"),
 ("cubre 3/4 → 1/4", "if f >= _TRES_CUARTOS:", "if f >= _CUARTO:"),
 ("no seguidos permitidos", "if cubiertos != list(range(cubiertos[0], cubiertos[-1] + 1)):", "if False:"),
 ("cruce permitido", "if not (separados or anidados):", "if False:"),
 ("umbral confianza ignorado", "for g in gs if g.confianza < umbral]", "for g in gs if False]"),
 ("asterisco: sin cambio", '                    textos[i] = "*"\n                else:', '                    pass\n                else:'),
 ("asterisco: 3/4 → 3/10", "4 * (g.y1 - g.y0) >= 3 * alto", "10 * (g.y1 - g.y0) >= 3 * alto"),
 ("asterisco: cifras no", "if not (t.isupper() or t.isdigit())", "if not t.isupper()"),
 ("trazo enorme sin aviso", "if any(y1 - y0 > 2 * alto_ocr", "if False and any(y1 - y0 > 2 * alto_ocr"),
 ("línea base ignorada", "if 4 * (base - g.y1) > alto:", "if False:"),
 ("minúscula alta ignorada", "elif t in _MINUSCULA_BAJA and", "elif False and"),
 ("glifo que falla sin ámbar", "        marcados.update(donde)\n", "        pass\n"),
 ("«'» a media altura sin tocar", "if (t == \"'\" and 2 * (g.y1 - g.y0) < alto", "if (False and 2 * (g.y1 - g.y0) < alto"),
 ("«'» a media altura no pasa a «*»", "                        textos[i] = \"*\"\n                    dudosos.append(\"«'»", "                        pass\n                    dudosos.append(\"«'»"),
 ("tabla: marcadas sin la celda", "m = [*marcadas, donde] if", "m = marcadas if False and"),
 ("sin tinta lee", "if componentes is not None and not componentes:", "if False:"),
 ("aviso de columnas fuera", "if componentes and len(columnas) != len(gs):", "if False:"),
 ("elegir: sin aviso si difieren", "    if otras:\n", "    if False:\n"),
 ("elegir: sin aviso si una falla", "    elif fallidas:", "    elif False:"),
 ("elegir: mejor = primera", "mejor = lecturas[min(range(len(lecturas)), key=coste)]", "mejor = lecturas[0]"),
 ("tabla: topología ignorada", "c.agujeros != forma:", "c.agujeros != forma and False:"),
 ("tabla: celda con tinta sin leer pasa", "if v is None and not c.texto.strip() and c.confianza == 0:", "if False:"),
 ("tabla: repetidas permitidas", "if len(set(indices)) != n:", "if False:"),
 ("tabla: cabecera repetida", "if len(set(cab)) != len(cab):", "if False:"),
 ("tabla texto: separadores no", "if not resto:\n            continue", "if False:\n            continue"),
 ("tabla texto: lejos permitido", "if abs(centros[k] - cx) > hueco / 2:", "if False:"),
 ("tabla texto: dos en una columna", "if celdas[k] is not None:", "if False:"),
 ("cadenas: no equivalentes sin aviso", "avisos.append(f\"el tramo {k + 1} no es igual al 1 \"", "(f\"el tramo {k + 1} no es igual al 1 \""),
 ("variables no declaradas sin aviso", "        if sobran:\n", "        if False:\n"),
]
vivos = []
try:
    for nombre, a, b in M:
        assert ORIG.count(a) == 1, nombre
        P.write_text(ORIG.replace(a, b))
        r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                            str(RAIZ / "tests" / "test_dl11_lectura.py")],
                           capture_output=True, text=True, cwd=RAIZ, check=False)
        muerto = r.returncode != 0
        print(("MUERTO " if muerto else "VIVO   ") + nombre, flush=True)
        if not muerto:
            vivos.append(nombre)
finally:
    P.write_text(ORIG)
print(f"{len(M) - len(vivos)}/{len(M)} muertos; vivos: {vivos}")
sys.exit(0 if vivos == ["no seguidos permitidos"] else 1)
