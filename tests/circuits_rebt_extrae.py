# SPDX-License-Identifier: MIT
"""Extractor de las tablas del REBT (ITC-BT-07, 14, 15 y 19) del texto consolidado del BOE.

No es una prueba: es la herramienta con la que se generó
`src/academic_core/domain/circuits/circuits/rebt_datos.py` (L15, decimonovena
tanda, 2026-11-10) y con la que la prueba `external` lo vuelve a comprobar contra
el BOE. Los valores salen **del HTML por programa**, no de memoria ni a ojo:

    curl -sSL -o rebt.html "https://www.boe.es/buscar/act.php?id=BOE-A-2002-18099"
    python tests/circuits_rebt_extrae.py rebt.html > .../rebt_datos.py

Solo entra lo que el BOE publica como tabla HTML o como texto. La Tabla 1 de la
ITC-BT-19 (intensidades admisibles al aire a 40 ºC) es una **imagen** en el texto
consolidado y no se extrae; las de la ITC-BT-06 no se han incorporado.
"""

from __future__ import annotations

import hashlib
import html
import re
import sys

URL = "https://www.boe.es/buscar/act.php?id=BOE-A-2002-18099"

#: clave → trozo del pie que precede a la tabla (único en el documento)
TABLAS = {
    "itc07_t2": "Tabla 2. Cables aislados con aislamiento seco; temperatura máxima",
    "itc07_t4": "conductores de aluminio en instalación enterrada (servicio permanente)",
    "itc07_t5": "conductores de cobre en instalación enterrada (servicio permanente)",
    "itc07_t6": "Tabla 6. Factor de corrección F, para temperatura del terreno distinto de 25",
    "itc07_t7": "Tabla 7. Factor de corrección para resistividad térmica del terreno distinta de 1",
    "itc07_t8": "Tabla 8. Factor de corrección para agrupaciones de cables trifásicos o ternas",
    "itc07_t9": "Tabla 9. Factores de corrección para diferentes profundidades de instalación",
    "itc07_t11": "conductores de aluminio en instalación al aire en galerías ventiladas (temperatura",
    "itc07_t12": "conductores de cobre en instalación al aire en galerías ventiladas (temperatura",
    "itc07_t13": "Tabla 13. Coeficiente de corrección F para temperatura ambiente distinta de 40",
    "itc07_t16": "Tabla 16. Densidad de corriente de cortocircuito, en A/mm",
    "itc07_t17": "Tabla 17. Densidad de corriente de cortocircuito, en A/mm",
}

#: clave → (inicio de la cita, expresión de los números que se sacan de ella)
CITAS = {
    "itc19_caida": ("La sección de los conductores a utilizar se determinará de forma que la "
                    "caída de tensión", "utilización susceptibles de funcionar simultáneamente."),
    "itc14_caida": ("La caída de tensión máxima permitida será:", "1 por 100."),
    "itc15_caida": ("b) La caída de tensión máxima admisible será:", "1,5%."),
    "itc07_condiciones": ("directamente enterrados en toda su longitud en una zanja de",
                          "de 25 ºC."),
}


def texto(x: str) -> str:
    return html.unescape(re.sub(r"[ \t\r\n]+", " ", re.sub(r"<[^>]+>", "", x))).strip()


def _tabla_tras(doc: str, aguja: str) -> list:
    """Las filas (listas de celdas; cada celda, la lista de sus párrafos) de la
    primera tabla que sigue al pie `aguja`. El pie tiene que aparecer una vez."""
    plano = html.unescape(doc)
    posiciones = [m.start() for m in re.finditer(re.escape(aguja), plano)]
    # la aguja puede salir también en el índice de la ITC: vale la que tiene una
    # tabla a menos de 600 caracteres
    cerca = [p for p in posiciones if 0 <= plano.find("<table", p) - p < 600]
    if len(cerca) != 1:
        raise ValueError(f"el pie {aguja!r} sitúa {len(cerca)} tablas (tiene que ser 1)")
    ini = plano.find("<table", cerca[0])
    fin = plano.find("</table>", ini)
    filas = []
    for tr in re.findall(r"<tr.*?</tr>", plano[ini:fin], flags=re.S):
        fila = []
        for _attrs, cuerpo in re.findall(r"<t[dh]([^>]*)>(.*?)</t[dh]>", tr, flags=re.S):
            fila.append([texto(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", cuerpo, flags=re.S)])
        filas.append(fila)
    return filas


def _num(s: str):
    s = s.strip().replace(",", ".")
    if s in ("–", "-", "—", ""):
        return None
    if not re.fullmatch(r"\d+(\.\d+)?", s):
        raise ValueError(f"no es un número: {s!r}")
    return s


def _una(celda: list) -> str:
    if len(celda) != 1:
        raise ValueError(f"celda con {len(celda)} párrafos: {celda!r}")
    return celda[0]


def _intensidades(filas: list) -> dict:
    """Tablas 4, 5, 11 y 12: sección → 6 intensidades (unipolares XLPE, EPR, PVC y
    tripolar XLPE, EPR, PVC)."""
    cab = [_una(c) for c in filas[3]]
    if cab != ["XLPE", "EPR", "PVC", "XLPE", "EPR", "PVC"]:
        raise ValueError(f"cabecera inesperada: {cab}")
    out = {}
    for fila in filas[4:]:
        vals = [_num(_una(c)) for c in fila]
        if len(vals) != 7 or vals[0] is None:
            raise ValueError(f"fila inesperada: {fila}")
        out[vals[0]] = vals[1:]
    return out


def _factores(filas: list, fila_cab: int) -> dict:
    """Cabecera numérica en `fila_cab` y filas `etiqueta ; valores`."""
    cab = [_num(_una(c)) for c in filas[fila_cab]]
    out = {"columnas": cab, "filas": {}}
    for fila in filas[fila_cab + 1:]:
        etiqueta = _una(fila[0])
        vals = [_num(_una(c)) for c in fila[1:]]
        if len(vals) != len(cab):
            raise ValueError(f"fila de {len(vals)} valores para {len(cab)} columnas: {fila}")
        out["filas"][etiqueta] = vals
    return out


def _profundidad(filas: list) -> dict:
    cab = [_num(_una(c)) for c in filas[0][1:]]
    vals = [_num(_una(c)) for c in filas[1][1:]]
    return {"columnas": cab, "filas": {_una(filas[1][0]): vals}}


def _cortocircuito(filas: list) -> dict:
    cab = [_num(_una(c)) for c in filas[1]]
    out = {"columnas": cab, "filas": {}}
    for fila in filas[2:]:
        etiqueta = _una(fila[0])
        vals = [_num(_una(c)) if c else None for c in fila[1:]]
        if all(v is None for v in vals):
            continue                       # la fila «PVC», que solo titula las dos siguientes
        out["filas"][etiqueta] = vals
    return out


def _temperaturas(filas: list) -> dict:
    """Tabla 2: aislamiento → (servicio permanente, cortocircuito), en ºC."""
    out = {}
    pvc = filas[2]
    if pvc[0][0] != "Policloruro de vinilo (PVC)":
        raise ValueError(f"fila PVC inesperada: {pvc}")
    out["PVC S ≤ 300 mm2"] = [_num(pvc[1][1]), _num(pvc[2][1])]
    out["PVC S > 300 mm2"] = [_num(pvc[1][2]), _num(pvc[2][2])]
    for fila in filas[3:]:
        out[_una(fila[0])] = [_num(_una(fila[1])), _num(_una(fila[2]))]
    return out


def _cita(doc: str, ini: str, fin: str) -> str:
    plano = texto(doc)
    a = plano.find(ini)
    if a < 0 or plano.find(ini, a + 1) >= 0:
        raise ValueError(f"la cita {ini!r} no aparece una sola vez")
    b = plano.find(fin, a)
    if b < 0 or b - a > 1500:
        raise ValueError(f"la cita {ini!r} no acaba en {fin!r}")
    return plano[a:b + len(fin)]


def extrae(doc: str) -> dict:
    datos = {}
    for clave, aguja in TABLAS.items():
        if clave in ("itc07_t16", "itc07_t17"):
            metal = "aluminio" if clave.endswith("16") else "cobre"
            plano = html.unescape(doc)
            pos = [m.start() for m in re.finditer(re.escape(aguja), plano)
                   if metal in texto(plano[m.start():m.start() + 200])
                   and 0 <= plano.find("<table", m.start()) - m.start() < 600]
            if len(pos) != 1:
                raise ValueError(f"{clave}: {len(pos)} tablas")
            ini = plano.find("<table", pos[0])
            fin = plano.find("</table>", ini)
            filas = []
            for tr in re.findall(r"<tr.*?</tr>", plano[ini:fin], flags=re.S):
                filas.append([[texto(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", c, flags=re.S)]
                              for _a, c in re.findall(r"<t[dh]([^>]*)>(.*?)</t[dh]>", tr,
                                                      flags=re.S)])
            datos[clave] = _cortocircuito(filas)
            continue
        filas = _tabla_tras(doc, aguja)
        if clave in ("itc07_t4", "itc07_t5", "itc07_t11", "itc07_t12"):
            datos[clave] = _intensidades(filas)
        elif clave == "itc07_t2":
            datos[clave] = _temperaturas(filas)
        elif clave == "itc07_t9":
            datos[clave] = _profundidad(filas)
        elif clave == "itc07_t8":
            datos[clave] = _factores(filas, 2)
        else:
            datos[clave] = _factores(filas, 1)
    for clave, (ini, fin) in CITAS.items():
        datos[clave] = _cita(doc, ini, fin)
    return datos


def huella(datos: dict) -> str:
    """SHA-256 de los datos extraídos en forma canónica (no del HTML, que el BOE
    puede volver a maquetar sin cambiar una cifra)."""
    import json
    canon = json.dumps(datos, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def modulo(datos: dict, sha_html: str, fecha: str) -> str:
    import pprint
    cuerpo = pprint.pformat(datos, width=100, sort_dicts=True)
    return (
        "# SPDX-License-Identifier: MIT\n"
        '"""Datos del REBT (RD 842/2002) extraídos del texto consolidado del BOE.\n\n'
        "GENERADO por `tests/circuits_rebt_extrae.py`: no se edita a mano.\n"
        "Los números van como texto, tal como se publican (coma o punto decimal\n"
        'normalizados a punto; «–» como None)."""\n\n'
        f"URL = {URL!r}\n"
        f"FECHA_DESCARGA = {fecha!r}\n"
        f"SHA256_HTML = {sha_html!r}\n"
        f"HUELLA = {huella(datos)!r}\n\n"
        f"DATOS = {cuerpo}\n"
    )


if __name__ == "__main__":  # pragma: no cover - herramienta
    ruta, fecha = sys.argv[1], sys.argv[2]
    crudo = open(ruta, "rb").read()
    doc = crudo.decode("utf-8", errors="replace")
    sys.stdout.write(modulo(extrae(doc), hashlib.sha256(crudo).hexdigest(), fecha))
