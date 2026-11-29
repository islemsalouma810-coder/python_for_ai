"""Localisation de la plaque, amélioration de l'image et lecture OCR.

Plaque tunisienne : "123 تونس 4567"  ->  (1 à 3 chiffres) + تونس + (1 à 4 chiffres)
"""
import re

import cv2
import numpy as np

try:
    import pytesseract
except ImportError:  # permet de tester le reste sans OCR
    pytesseract = None

# Windows : décommenter et adapter le chemin si Tesseract n'est pas dans le PATH
# pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def localiser_plaque(image_voiture):
    """Cherche un rectangle de forme 'plaque' (largeur ~ 2 à 6 fois la hauteur).

    Retourne (x, y, w, h) ou None.
    """
    gris = cv2.cvtColor(image_voiture, cv2.COLOR_BGR2GRAY)
    gris = cv2.bilateralFilter(gris, 11, 17, 17)       # enlève le bruit, garde les bords
    contours_img = cv2.Canny(gris, 30, 200)             # détection des bords
    contours, _ = cv2.findContours(
        contours_img, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE
    )
    contours = sorted(contours, key=cv2.contourArea, reverse=True)[:30]

    h_img, w_img = gris.shape
    meilleur = None
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if h == 0:
            continue
        ratio = w / h
        aire = w * h
        # critères : forme allongée, taille raisonnable, plutôt dans la moitié basse
        if 2.0 <= ratio <= 6.5 and 0.01 * w_img * h_img <= aire <= 0.25 * w_img * h_img:
            if y > h_img * 0.35:
                meilleur = (x, y, w, h)
                break
    return meilleur


def ameliorer_plaque(image_plaque):
    """Agrandit, met en niveaux de gris, améliore le contraste et binarise."""
    gris = cv2.cvtColor(image_plaque, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(gris, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    gris = cv2.GaussianBlur(gris, (3, 3), 0)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    gris = clahe.apply(gris)
    _, binaire = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # le texte doit être noir sur fond blanc
    if np.mean(binaire) < 127:
        binaire = cv2.bitwise_not(binaire)
    # enlever le cadre de la plaque (bords) puis ajouter une marge blanche
    h, w = binaire.shape
    mx, my = int(w * 0.04), int(h * 0.12)
    binaire = binaire[my : h - my, mx : w - mx]
    binaire = cv2.copyMakeBorder(binaire, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    return binaire


def lire_texte(image_binaire):
    """OCR avec Tesseract (arabe + anglais)."""
    if pytesseract is None:
        raise RuntimeError("pytesseract n'est pas installé (pip install pytesseract).")
    config = "--oem 3 --psm 7"
    try:
        return pytesseract.image_to_string(image_binaire, lang="ara+eng", config=config)
    except pytesseract.TesseractError:
        # si le pack arabe n'est pas installé, on lit seulement les chiffres
        return pytesseract.image_to_string(image_binaire, lang="eng", config=config)


def formater_plaque(texte):
    """Nettoie le texte OCR et retourne 'NNN تونس NNNN' ou None.

    On cherche deux groupes de chiffres : 1-3 chiffres à gauche, 1-4 à droite.
    """
    chiffres_arabes = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    texte = texte.translate(chiffres_arabes)
    groupes = re.findall(r"\d+", texte)
    if len(groupes) >= 2:
        gauche, droite = groupes[0], groupes[-1]
        if 1 <= len(gauche) <= 3 and 1 <= len(droite) <= 4:
            return f"{gauche} تونس {droite}"
    # cas où l'OCR a collé les chiffres : "1234567"
    if len(groupes) == 1 and 4 <= len(groupes[0]) <= 7:
        tout = groupes[0]
        return f"{tout[:-4]} تونس {tout[-4:]}"
    return None


def _binariser_encre(image_plaque):
    """Plaque -> image où l'encre (caractères) est blanche sur fond noir, sans le cadre."""
    gris = cv2.cvtColor(image_plaque, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(gris, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    gris = cv2.GaussianBlur(gris, (3, 3), 0)
    _, binaire = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.mean(binaire) < 127:           # fond sombre -> on inverse pour avoir fond blanc
        binaire = cv2.bitwise_not(binaire)
    return cv2.bitwise_not(binaire)      # encre = blanc


def _lire_groupe(encre, x1, x2):
    """OCR (chiffres seulement) sur une zone verticale de l'image."""
    zone = cv2.bitwise_not(encre[:, max(x1 - 6, 0): x2 + 6])
    zone = cv2.copyMakeBorder(zone, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    config = "--oem 3 --psm 7 -c tessedit_char_whitelist=0123456789"
    return re.sub(r"\D", "", pytesseract.image_to_string(zone, lang="eng", config=config))


def lire_par_groupes(image_plaque):
    """Découpe la plaque en 3 zones : chiffres gauche | mot تونس | chiffres droite.

    On repère les caractères (composantes connexes), on les regroupe selon les
    espaces entre eux, puis on lit seulement le premier et le dernier groupe.
    Retourne le texte 'gauche droite' ou None si le découpage échoue.
    """
    if pytesseract is None:
        raise RuntimeError("pytesseract n'est pas installé (pip install pytesseract).")
    encre = _binariser_encre(image_plaque)
    h, w = encre.shape
    # on ignore le cadre : 6 % sur les côtés, 12 % en haut et en bas
    cadre = np.zeros_like(encre)
    cadre[int(h * 0.12): int(h * 0.88), int(w * 0.04): int(w * 0.96)] = 255
    encre = cv2.bitwise_and(encre, cadre)

    n, _, stats, _ = cv2.connectedComponentsWithStats(encre)
    boites = [(s[0], s[0] + s[2]) for s in stats[1:]
              if s[3] >= 0.30 * h and s[2] < 0.35 * w]       # caractères assez hauts
    if len(boites) < 3:
        return None
    boites.sort()
    largeur_moy = np.mean([b - a for a, b in boites])
    groupes = [[boites[0]]]
    for b in boites[1:]:
        if b[0] - groupes[-1][-1][1] > 1.2 * largeur_moy:    # grand espace = nouveau groupe
            groupes.append([b])
        else:
            groupes[-1].append(b)
    if len(groupes) < 3:
        return None
    g, d = groupes[0], groupes[-1]
    gauche = _lire_groupe(encre, g[0][0], g[-1][1])
    droite = _lire_groupe(encre, d[0][0], d[-1][1])
    return f"{gauche} {droite}"


def _variantes(image_plaque):
    """Plusieurs prétraitements : on garde le meilleur résultat de l'OCR."""
    gris = cv2.cvtColor(image_plaque, cv2.COLOR_BGR2GRAY)
    gris = cv2.resize(gris, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    h, w = gris.shape
    mx, my = int(w * 0.04), int(h * 0.12)
    rogne = gris[my : h - my, mx : w - mx]
    adaptatif = cv2.adaptiveThreshold(
        rogne, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15
    )
    marge = lambda im: cv2.copyMakeBorder(im, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    return [ameliorer_plaque(image_plaque), marge(rogne), marge(adaptatif)]


def _score(numero):
    """Plus la plaque ressemble à 'NNN تونس NNNN', plus le score est haut."""
    if numero is None:
        return 0
    gauche, droite = numero.split(" تونس ")
    return len(gauche) + len(droite)


def lire_plaque(image_voiture):
    """Pipeline complet. Retourne (numero ou None, image_plaque_traitee ou None)."""
    boite = localiser_plaque(image_voiture)
    if boite is None:
        return None, None
    x, y, w, h = boite
    plaque = image_voiture[y : y + h, x : x + w]
    # 1) méthode principale : lecture séparée des deux groupes de chiffres
    numero = formater_plaque(lire_par_groupes(plaque) or "")
    if numero is not None:
        return numero, _variantes(plaque)[0]
    # 2) méthode de secours : OCR sur toute la plaque, plusieurs prétraitements
    meilleur, meilleure_image = None, None
    for variante in _variantes(plaque):
        numero = formater_plaque(lire_texte(variante))
        if _score(numero) > _score(meilleur):
            meilleur, meilleure_image = numero, variante
    return meilleur, meilleure_image
