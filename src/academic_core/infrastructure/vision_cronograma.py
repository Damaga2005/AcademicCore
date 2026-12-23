# SPDX-License-Identifier: MIT
"""DL-11 §13.6: visión local (OpenCV + Tesseract) para **cronogramas / formas de onda**.

Detecta pistas horizontales de señales, separa la columna izquierda de nombres de la zona de
trazas digitales, lee los nombres por OCR local, estima los pasos de tiempo a partir de los
flancos verticales o de la rejilla temporal y clasifica cada intervalo en ``0``, ``1``, ``Z``
o ``X``. Todo local, sin red y cancelable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.digital.lectura_cronograma import PistaImg
from academic_core.infrastructure import vision as V


@dataclass(frozen=True)
class DibujoCronograma:
    pistas: tuple[PistaImg, ...]
    n_pasos: int = 0


def _intervalos_activos(proy, min_ancho: int = 3, hueco_max: int = 4) -> list[tuple[int, int]]:
    """Extrae intervalos ``(inicio, fin)`` donde la proyección booleana es verdadera."""
    out: list[tuple[int, int]] = []
    ini: int | None = None
    for i, v in enumerate(proy):
        if v and ini is None:
            ini = i
        elif not v and ini is not None:
            if out and ini - out[-1][1] <= hueco_max:
                out[-1] = (out[-1][0], i)
            elif i - ini >= min_ancho:
                out.append((ini, i))
            ini = None
    if ini is not None:
        n = len(proy)
        if out and ini - out[-1][1] <= hueco_max:
            out[-1] = (out[-1][0], n)
        elif n - ini >= min_ancho:
            out.append((ini, n))
    return out


def _ocr_nombre(gris, cancelacion: V.Cancelacion | None) -> tuple[str, int]:
    cv2, np = V._cv()
    if gris.size == 0 or (gris < 180).sum() < 4:
        return "", 0
    ys, xs = np.where(gris < 180)
    rec = gris[int(ys.min()):int(ys.max()) + 1, int(xs.min()):int(xs.max()) + 1]
    h = rec.shape[0]
    escala = max(1.0, 38.0 / max(1, h))
    if escala > 1.05:
        rec = cv2.resize(rec, None, fx=escala, fy=escala, interpolation=cv2.INTER_CUBIC)
    borde = max(12, rec.shape[0] // 2)
    rec = cv2.copyMakeBorder(rec, borde, borde, borde, borde, cv2.BORDER_CONSTANT, value=255)
    pals = V.palabras(
        rec, psm=7,
        lista_blanca="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_'-",
        cancelacion=cancelacion,
    )
    if not pals:
        return "", 0
    txt = "".join(p.texto for p in pals).strip()
    conf = min(100, max(0, math.floor(min(p.confianza for p in pals))))
    return txt, conf


def _estimar_paso(flancos: list[int], ancho_traza: int) -> int:
    """Estima el ancho de un paso de tiempo a partir de las posiciones X de los flancos."""
    if len(flancos) < 2:
        return max(16, ancho_traza // 4)
    # Fusionar flancos muy próximos (< 6 px, p. ej. grosor del trazo o ligero desfase)
    # usando el centro del grupo para no sesgar las diferencias por el grosor del trazo
    grupos: list[list[int]] = [[flancos[0]]]
    for x in flancos[1:]:
        if x - grupos[-1][-1] < 6:
            grupos[-1].append(x)
        else:
            grupos.append([x])
    limpios = [round(sum(g) / len(g)) for g in grupos]
    if len(limpios) < 2:
        return max(16, ancho_traza // 4)
    diffs = [b - a for a, b in zip(limpios, limpios[1:]) if b - a >= 10]
    if not diffs:
        return max(16, ancho_traza // 4)
    # Considerar tanto el paso mínimo como el paso dominante (mediana): un único flanco
    # asíncrono (p. ej. nrst) no debe subdividir artificialmente toda la rejilla temporal.
    d_min = min(diffs)
    d_orden = sorted(diffs)
    d_med_glob = d_orden[len(d_orden) // 2]
    refs = (d_med_glob,) if d_min < int(0.55 * d_med_glob) else (d_min, d_med_glob)
    semillas: set[int] = set()
    for ref in refs:
        cerca = sorted(d for d in diffs if int(0.75 * ref) <= d <= int(1.35 * ref))
        base_r = cerca[len(cerca) // 2] if cerca else ref
        for cand in range(max(10, base_r - 4), base_r + 5):
            semillas.add(cand)
    mejor = d_med_glob
    mejor_clave = (-1, -10**9, 0)
    for cand in sorted(semillas):
        score = 0
        err_tot = 0
        for d in diffs:
            if d < int(0.65 * cand):
                continue                     # flanco asíncrono aislado mucho menor que el paso
            k = max(1, round(d / cand))
            err = abs(d - k * cand)
            if err <= max(3, int(0.18 * cand)):
                score += 1
            err_tot += err
        k_tot = max(1, round(ancho_traza / cand))
        err_tot += abs(ancho_traza - k_tot * cand)
        clave = (score, -err_tot, cand)
        if clave > mejor_clave:
            mejor_clave = clave
            mejor = cand
    return max(10, mejor)


def cronograma(gris, *, cancelacion: V.Cancelacion | None = None) -> DibujoCronograma:
    """Extrae señales y niveles digitales por paso de tiempo desde una imagen en grises."""
    cv2, np = V._cv()
    if cancelacion is not None:
        cancelacion.comprobar()
        cancelacion.tramo(0, 20)
    b = (gris < 140).astype(np.uint8)
    h_img, w_img = b.shape
    if not b.any() or h_img < 20 or w_img < 40:
        return DibujoCronograma(pistas=(), n_pasos=0)

    # 1. Separar bandas horizontales (una por señal) mediante proyección horizontal
    # Ignorar líneas verticales de rejilla completas al buscar las bandas
    col_llena = b.mean(axis=0) > 0.60
    b_sin_rej = b.copy()
    if col_llena.any():
        b_sin_rej[:, col_llena] = 0
    proy_y = b_sin_rej.sum(axis=1) > 0
    bandas = _intervalos_activos(proy_y, min_ancho=8, hueco_max=max(3, h_img // 100))
    if not bandas:
        return DibujoCronograma(pistas=(), n_pasos=0)

    # 2. Separar columna de nombres (izquierda) y zona de trazas (derecha)
    # Buscar la mayor columna vacía entre el primer bloque de tinta (nombres) y las trazas
    proy_x = b_sin_rej.sum(axis=0) > 0
    huecos_x = _intervalos_activos(~proy_x, min_ancho=max(6, w_img // 80), hueco_max=0)
    # Elegir el hueco en el tercio izquierdo que deja nombres a su izquierda y trazas largas a la derecha
    x_sep = None
    for hx0, hx1 in huecos_x:
        if 8 <= hx0 <= int(0.40 * w_img) and proy_x[:hx0].any() and proy_x[hx1:].sum() >= int(0.25 * w_img):
            x_sep = (hx0 + hx1) // 2
            break
    if x_sep is None:
        # Si hay una línea vertical separadora en el tercio izquierdo, usarla
        ejes = [x for x in range(8, int(0.40 * w_img)) if col_llena[x]]
        x_sep = ejes[0] if ejes else int(0.15 * w_img)

    # Filtrar bandas que realmente tengan traza a la derecha de x_sep
    bandas = [(y0, y1) for y0, y1 in bandas if b_sin_rej[y0:y1, x_sep:].sum() >= 10]
    if not bandas:
        return DibujoCronograma(pistas=(), n_pasos=0)

    # Rango X real de las trazas
    xs_traza = np.where(b_sin_rej[:, x_sep:].sum(axis=0) > 0)[0]
    if xs_traza.size == 0:
        return DibujoCronograma(pistas=(), n_pasos=0)
    tx0 = x_sep + int(xs_traza.min())
    tx1 = x_sep + int(xs_traza.max()) + 1
    ancho_traza = tx1 - tx0
    if ancho_traza < 16:
        return DibujoCronograma(pistas=(), n_pasos=0)

    # 3. Encontrar flancos verticales en todas las bandas para inferir la rejilla temporal
    if cancelacion is not None:
        cancelacion.tramo(20, 55)
    flancos: list[int] = [tx0, tx1]
    # Si había líneas verticales de rejilla dentro de [tx0, tx1], usarlas directamente
    rej_cols = [x for x in range(tx0, tx1) if col_llena[x]]
    if len(rej_cols) >= 2:
        flancos.extend(rej_cols)
    for y0, y1 in bandas:
        bh = y1 - y0
        if bh < 6:
            continue
        sub = b_sin_rej[y0:y1, tx0:tx1]
        col_alt = sub.sum(axis=0)
        # Un flanco vertical cubre casi toda la altura de la pista (>= 55 %)
        for dx in np.where(col_alt >= max(4, int(0.55 * bh)))[0]:
            flancos.append(tx0 + int(dx))
    flancos.sort()
    paso = _estimar_paso(flancos, ancho_traza)
    n_pasos = max(1, round(ancho_traza / paso))

    # 4. Leer nombre (OCR) y muestrear niveles (0 / 1 / Z / X) por paso en cada banda
    if cancelacion is not None:
        cancelacion.tramo(55, 95)
    pistas: list[PistaImg] = []
    for k, (y0, y1) in enumerate(bandas):
        if cancelacion is not None:
            cancelacion.comprobar()
            cancelacion.parte(k, len(bandas))
        nom_rec = gris[max(0, y0 - 4):min(h_img, y1 + 4), 0:max(1, x_sep - 2)]
        nom, conf = _ocr_nombre(nom_rec, cancelacion)
        if nom and not nom[0].isalpha():
            # Un nombre de señal empieza por letra («zB» leído «23»): si no, marcar dudoso
            nom, conf = f"S{k}", 0
        if not nom:
            nom = f"S{k}"
            conf = 0
        # Caja real del nombre
        nys, nxs = np.where(nom_rec < 180)
        if nxs.size:
            caja_nom = (int(nxs.min()), max(0, y0 - 4) + int(nys.min()),
                        int(nxs.max()) + 1, max(0, y0 - 4) + int(nys.max()) + 1)
        else:
            caja_nom = (0, y0, x_sep, y1)

        bh = y1 - y0
        # Terciles verticales de la banda (arriba = 1, medio = Z, abajo = 0)
        t_top = y0 + max(1, bh // 3)
        t_bot = y1 - max(1, bh // 3)
        niveles: list[str] = []
        for s_idx in range(n_pasos):
            sx0 = tx0 + round(s_idx * ancho_traza / n_pasos)
            sx1 = tx0 + round((s_idx + 1) * ancho_traza / n_pasos)
            # Evitar los bordes exactos donde viven los flancos verticales (20% margen)
            marg = max(1, (sx1 - sx0) // 5)
            mx0 = min(sx1 - 1, sx0 + marg)
            mx1 = max(mx0 + 1, sx1 - marg)
            sub_top = b_sin_rej[y0:t_top, mx0:mx1]
            sub_mid = b_sin_rej[t_top:t_bot, mx0:mx1]
            sub_bot = b_sin_rej[t_bot:y1, mx0:mx1]
            hay_top = bool(sub_top.size and (sub_top.any(axis=0).mean() >= 0.45))
            hay_bot = bool(sub_bot.size and (sub_bot.any(axis=0).mean() >= 0.45))
            hay_mid = bool(sub_mid.size and (sub_mid.any(axis=0).mean() >= 0.45))
            if hay_top and not hay_bot:
                niveles.append("1")
            elif hay_bot and not hay_top:
                niveles.append("0")
            elif hay_mid and not hay_top and not hay_bot:
                niveles.append("Z")
            else:
                niveles.append("X")
        pistas.append(PistaImg(
            nombre=nom,
            niveles=tuple(niveles),
            confianza=conf,
            caja_nombre=caja_nom,
            caja_traza=(tx0, y0, tx1, y1),
        ))

    if cancelacion is not None:
        cancelacion.tramo(95, 100)
    return DibujoCronograma(pistas=tuple(pistas), n_pasos=n_pasos)


__all__ = ["DibujoCronograma", "cronograma"]
