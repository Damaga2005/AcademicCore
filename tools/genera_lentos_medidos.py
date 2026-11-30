"""Regenera tests/lentos_medidos.txt a partir de logs de pytest --durations=0.

Uso: python tools/genera_lentos_medidos.py <dir con p_*.log> tests/lentos_medidos.txt
Los logs salen de ``pytest -n 4 --durations=0 --durations-min=0.05 <ficheros>``
(guardados como p_*.log). Las líneas de fichero sin tiempo del fichero actual
(los ya conocidos que no se volvieron a medir) se conservan.
"""
import re, sys, collections, pathlib
S, salida = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
UMBRAL_PRUEBA, UMBRAL_FICHERO = 20.0, 150.0
por_f, llamadas = collections.Counter(), {}
for log in sorted(S.glob("p_*.log")):
    for m in re.finditer(r"^([\d.]+)s (setup|call|teardown)\s+(tests/[^:\s]+)(::.+?)\s*$",
                         log.read_text(errors="replace"), re.M):
        t, fase, f, resto = float(m.group(1)), m.group(2), m.group(3), m.group(4)
        por_f[f] += t
        if fase == "call":
            llamadas[f + resto] = t
pruebas = {n: t for n, t in llamadas.items() if t >= UMBRAL_PRUEBA}
ficheros = {}
for f, tot in por_f.items():
    resto = tot - sum(t for n, t in pruebas.items() if n.startswith(f + "::"))
    if resto > UMBRAL_FICHERO:
        ficheros[f] = (tot, f"resto {resto:.0f} s sin las pruebas >= 20 s")
if salida.exists():
    for linea in salida.read_text(encoding="utf-8").splitlines():
        partes = linea.split("\t")
        if not linea.startswith("#") and len(partes) >= 3 and not partes[0] and "::" not in partes[1]:
            ficheros.setdefault(partes[1], (None, partes[2]))
pruebas = {n: t for n, t in pruebas.items() if n.split("::")[0] not in ficheros}
lin = [
    "# Pruebas lentas medidas: conftest.py les añade @pytest.mark.slow.",
    "# Medido el 2026-11-30 en Linux (contenedor), pytest -n 4 --durations=0, QT_QPA_PLATFORM=offscreen.",
    f"# Criterio: fase call >= {UMBRAL_PRUEBA:.0f} s (línea de prueba), o fichero que sin esas pruebas",
    f"# sigue sumando > {UMBRAL_FICHERO:.0f} s (línea de fichero). Los tiempos dependen de la máquina.",
    "# Formato: <segundos>\\t<nodeid o fichero>\\t<nota>. Un nodeid que ya no exista se ignora.",
]
for f, (tot, nota) in sorted(ficheros.items()):
    lin.append(f"{'' if tot is None else f'{tot:.1f}'}\t{f}\t{nota}")
for n, t in sorted(pruebas.items()):
    lin.append(f"{t:.1f}\t{n}\tcall")
salida.write_text("\n".join(lin) + "\n", encoding="utf-8")
print(len(ficheros), "ficheros,", len(pruebas), "pruebas")
