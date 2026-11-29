"""Détection de voiture avec YOLOv8 (ultralytics)."""
import cv2

# Classes COCO : 2 = voiture, 5 = bus, 7 = camion
CLASSES_VEHICULES = {2, 5, 7}


class DetecteurVoiture:
    def __init__(self, modele="yolov8n.pt", confiance=0.4):
        # Le modèle yolov8n.pt est téléchargé automatiquement au premier lancement
        from ultralytics import YOLO

        self.modele = YOLO(modele)
        self.confiance = confiance

    def detecter(self, image):
        """Retourne la liste des boîtes (x1, y1, x2, y2) des véhicules détectés."""
        resultats = self.modele(image, verbose=False, conf=self.confiance)[0]
        boites = []
        for b in resultats.boxes:
            if int(b.cls[0]) in CLASSES_VEHICULES:
                x1, y1, x2, y2 = map(int, b.xyxy[0].tolist())
                boites.append((x1, y1, x2, y2))
        return boites

    @staticmethod
    def dessiner(image, boites, couleur=(0, 200, 0)):
        """Dessine un rectangle vert autour de chaque voiture."""
        for (x1, y1, x2, y2) in boites:
            cv2.rectangle(image, (x1, y1), (x2, y2), couleur, 3)
        return image

    @staticmethod
    def plus_grande(boites):
        """Garde la voiture la plus grande (la plus proche de la caméra)."""
        if not boites:
            return None
        return max(boites, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
