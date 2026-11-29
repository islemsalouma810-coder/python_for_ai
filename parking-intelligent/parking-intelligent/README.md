# Parking intelligent – reconnaissance des plaques tunisiennes

Application Python (Tkinter) qui détecte une voiture, lit sa plaque d'immatriculation
tunisienne et enregistre automatiquement son entrée et sa sortie.

## Fonctionnalités

1. **Détection de la voiture** : ouvrir la caméra, capturer une image, détecter la voiture (YOLOv8) et dessiner un rectangle.
2. **Lecture de la plaque** : localiser la plaque, extraire la zone, améliorer l'image, lire avec l'OCR (Tesseract) et afficher le numéro.
3. **Pointage automatique** :
   - entrée : lire la plaque, vérifier que le véhicule n'est pas déjà dans le parking, enregistrer date et heure ;
   - sortie : lire la plaque, retrouver la dernière entrée, enregistrer date et heure, calculer la durée.

## Fichiers

| Fichier | Rôle |
|---|---|
| `main.py` | Interface Tkinter |
| `detector.py` | Détection de la voiture |
| `plate_reader.py` | Localisation, amélioration et lecture de la plaque |
| `database.py` | Base SQLite (entrées, sorties, durée) |

## Installation

1. Installer Python 3 et [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki).
2. `pip install -r requirements.txt`
3. `python main.py`

Sans caméra, utiliser le bouton « Charger une image ».
