"""Parking intelligent - interface Tkinter (Monitoring / Gestion du parking).

Lancer :  python main.py
"""
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, simpledialog, ttk

import cv2
from PIL import Image, ImageTk

from database import Database, formater_duree
from detector import DetecteurVoiture
from plate_reader import lire_plaque

FOND, SOMBRE, BLEU, BLEU_F = "#eef3fb", "#1e2633", "#0b62f0", "#0a3d8f"
VERT, ROUGE, VIOLET = "#1e9e3a", "#d62b2b", "#5b2bc4"
POLICE = "Segoe UI"


def bouton(parent, texte, couleur, commande, **options):
    return tk.Button(parent, text=texte, bg=couleur, fg="white", activebackground=couleur,
                     activeforeground="white", relief="flat", font=(POLICE, 10, "bold"),
                     padx=12, pady=6, cursor="hand2", command=commande, **options)


class PanneauCamera(tk.Frame):
    """Un bloc vidéo (entrée ou sortie)."""

    def __init__(self, app, parent, titre):
        super().__init__(parent, bg="white")
        self.app = app
        self.image = None      # dernière image BGR
        self.numero = None     # dernière plaque lue
        self.boites = []

        barre = tk.Frame(self, bg=BLEU_F)
        barre.pack(fill="x")
        tk.Label(barre, text=titre, bg=BLEU_F, fg="white",
                 font=(POLICE, 11, "bold"), pady=6, padx=10).pack(side="left")
        self.etat = tk.Label(barre, text="● Arrêtée", bg=BLEU_F, fg="#bbbbbb", padx=10)
        self.etat.pack(side="right")

        self.zone = tk.Canvas(self, bg="black", width=360, height=220, highlightthickness=0)
        self.zone.pack(fill="both", expand=True)
        self.zone.bind("<Configure>", lambda e: self.afficher())

        self.boutons = tk.Frame(self, bg="white")
        self.boutons.pack(pady=8)

    def afficher(self):
        self.zone.delete("all")
        if self.image is None:
            return
        largeur, hauteur = max(self.zone.winfo_width(), 2), max(self.zone.winfo_height(), 2)
        image = self.app.detecteur.dessiner(self.image.copy(), self.boites)
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        self.photo = ImageTk.PhotoImage(Image.fromarray(rgb).resize((largeur, hauteur)))
        self.zone.create_image(0, 0, image=self.photo, anchor="nw")
        if self.numero:
            texte = self.zone.create_text(largeur // 2, hauteur - 20, fill="white",
                                          text=f"✔ Plaque détectée : {self.numero}",
                                          font=(POLICE, 11, "bold"))
            x1, y1, x2, y2 = self.zone.bbox(texte)
            fond = self.zone.create_rectangle(x1 - 8, y1 - 4, x2 + 8, y2 + 4,
                                              fill="#0f3d20", outline="")
            self.zone.tag_lower(fond, texte)


class ParkingApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Parking Intelligent")
        self.geometry("1360x740")
        self.minsize(1150, 650)
        self.configure(bg=FOND)

        self.db = Database()
        self.detecteur = DetecteurVoiture()
        self.capacite = 30
        self.camera = None
        self.panneau_actif = None
        self.compteur = 0

        self._menu()
        corps = tk.Frame(self, bg=FOND)
        corps.pack(side="left", fill="both", expand=True)
        self._entete(corps)
        self._cameras_et_resume(corps)
        self._historique(corps)
        self.actualiser()
        self._horloge()

    # ---------------------------------------------------------------- interface
    def _menu(self):
        menu = tk.Frame(self, bg=SOMBRE, width=210)
        menu.pack(side="left", fill="y")
        menu.pack_propagate(False)
        tk.Label(menu, text="🚘 Parking Intelligent\nSmart Parking", bg=SOMBRE, fg="white",
                 font=(POLICE, 11, "bold"), justify="left", pady=18).pack()
        entrees = [
            ("🏠  Tableau de bord", self.reinitialiser),
            ("🎥  Caméras", lambda: self.demarrer(self.entree)),
            ("🕘  Historique", lambda: self.tableau.focus_set()),
            ("📊  Pointages", self.reinitialiser),
            ("📈  Rapports", self.rapport),
            ("⚙  Paramètres", self.parametres),
            ("ℹ  À propos", lambda: messagebox.showinfo(
                "À propos", "Parking intelligent\nPython, Tkinter, OpenCV, YOLOv8, Tesseract")),
        ]
        for texte, commande in entrees:
            couleur = BLEU if "Pointages" in texte else SOMBRE
            bouton(menu, texte, couleur, commande, anchor="w").pack(fill="x", padx=10, pady=2)
        bouton(menu, "⏻  Se déconnecter", "#2b3445", self.destroy).pack(
            side="bottom", fill="x", padx=10, pady=10)
        self.lbl_heure = tk.Label(menu, bg=SOMBRE, fg="#55dd77", font=(POLICE, 10))
        self.lbl_heure.pack(side="bottom", pady=5)

    def _entete(self, parent):
        entete = tk.Frame(parent, bg="white")
        entete.pack(fill="x")
        tk.Label(entete, text=" P ", bg=BLEU, fg="white",
                 font=(POLICE, 18, "bold")).pack(side="left", padx=15, pady=10)
        tk.Label(entete, text="Monitoring / Gestion du Parking", bg="white", fg="#0d1b45",
                 font=(POLICE, 17, "bold")).pack(side="left")
        tk.Label(entete, text="👤 Admin", bg="white", font=(POLICE, 11)).pack(side="right", padx=20)

    def _cameras_et_resume(self, parent):
        haut = tk.Frame(parent, bg=FOND)
        haut.pack(fill="both", expand=True, padx=12, pady=10)
        haut.columnconfigure((0, 1), weight=1, uniform="cam")
        haut.rowconfigure(0, weight=1)

        self.entree = PanneauCamera(self, haut, "🎥 Caméra Entrée")
        self.entree.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.sortie = PanneauCamera(self, haut, "🎥 Caméra Sortie")
        self.sortie.grid(row=0, column=1, sticky="nsew", padx=(0, 8))

        for panneau, texte, couleur, action in (
            (self.entree, "➜ Pointer Entrée", VERT, self.pointer_entree),
            (self.sortie, "⇦ Pointer Sortie", ROUGE, self.pointer_sortie),
        ):
            for i, (t, c, cmd) in enumerate((
                ("▶ Caméra", BLEU, lambda p=panneau: self.demarrer(p)),
                ("📷 Capturer", "#555e6e", lambda p=panneau: self.capturer(p)),
                ("🖼 Image", VIOLET, lambda p=panneau: self.charger(p)),
                (texte, couleur, action),
            )):
                bouton(panneau.boutons, t, c, cmd).grid(row=0, column=i, padx=3)

        resume = tk.Frame(haut, bg="white", width=210)
        resume.grid(row=0, column=2, sticky="ns")
        tk.Label(resume, text="📊 Résumé du Parking", bg="white", fg="#0d1b45",
                 font=(POLICE, 12, "bold"), padx=12, pady=10).pack()
        self.var_entrees, self.var_sorties, self.var_places = (tk.StringVar() for _ in range(3))
        for titre, variable, couleur in (
            ("Entrées aujourd'hui", self.var_entrees, VERT),
            ("Sorties aujourd'hui", self.var_sorties, BLEU),
            ("Places disponibles", self.var_places, VIOLET),
        ):
            carte = tk.Frame(resume, bg=FOND)
            carte.pack(fill="x", padx=10, pady=5)
            tk.Label(carte, text=titre, bg=FOND, font=(POLICE, 10)).pack(pady=(8, 0))
            tk.Label(carte, textvariable=variable, bg=FOND, fg=couleur,
                     font=(POLICE, 20, "bold")).pack(pady=(0, 8))
        self.jauge = ttk.Progressbar(resume, length=170)
        self.jauge.pack(pady=4)

    def _historique(self, parent):
        cadre = tk.Frame(parent, bg="white")
        cadre.pack(fill="both", padx=12, pady=(0, 10))
        barre = tk.Frame(cadre, bg="white")
        barre.pack(fill="x", padx=8, pady=6)
        tk.Label(barre, text="☰ Historique des Pointages", bg="white", fg="#0d1b45",
                 font=(POLICE, 13, "bold")).pack(side="left")
        self.var_date, self.var_recherche = tk.StringVar(), tk.StringVar()
        for texte, variable in (("Date (jj/mm/aaaa) :", self.var_date),
                                ("🔍 Plaque :", self.var_recherche)):
            ttk.Entry(barre, textvariable=variable, width=18).pack(side="right", padx=4)
            tk.Label(barre, text=texte, bg="white").pack(side="right")
            variable.trace_add("write", lambda *a: self.actualiser())

        colonnes = ("id", "date", "plaque", "entree", "sortie", "duree", "statut", "action")
        titres = ("#", "Date", "Immatriculation", "Entrée", "Sortie", "Durée", "Statut", "Actions")
        self.tableau = ttk.Treeview(cadre, columns=colonnes, show="headings", height=6)
        for c, t in zip(colonnes, titres):
            self.tableau.heading(c, text=t)
            self.tableau.column(c, width=50 if c == "id" else 110, anchor="center")
        self.tableau.tag_configure("encours", background="#fff3c4")
        self.tableau.tag_configure("termine", background="#d9f2dd")
        self.tableau.pack(fill="both", padx=8, pady=(0, 8))
        self.tableau.bind("<Double-1>", self.voir)

    # ------------------------------------------------------------------ caméra
    def arreter(self):
        if self.camera is not None:
            self.camera.release()
            self.camera = None
        if self.panneau_actif is not None:
            self.panneau_actif.etat.config(text="● Arrêtée", fg="#bbbbbb")
            self.panneau_actif = None

    def demarrer(self, panneau):
        """Une seule webcam : elle est affectée au panneau choisi."""
        self.arreter()
        camera = cv2.VideoCapture(0)
        if not camera.isOpened():
            messagebox.showerror("Caméra", "Impossible d'ouvrir la caméra.\nUtilisez « Image ».")
            return
        self.camera, self.panneau_actif = camera, panneau
        panneau.numero, panneau.boites = None, []
        panneau.etat.config(text="● En direct", fg="#33ee55")
        self._boucle(camera)

    def _boucle(self, camera):
        if camera is not self.camera:        # caméra arrêtée ou remplacée
            return
        ok, image = camera.read()
        if ok:
            panneau = self.panneau_actif
            self.compteur += 1
            if self.compteur % 5 == 1:       # YOLO est lent : 1 image sur 5
                panneau.boites = self.detecteur.detecter(image)
            panneau.image = image
            panneau.afficher()
        self.after(30, self._boucle, camera)

    def charger(self, panneau):
        chemin = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png *.bmp")])
        if not chemin:
            return
        image = cv2.imread(chemin)
        if image is None:
            messagebox.showerror("Image", "Impossible de lire cette image.")
            return
        if self.panneau_actif is panneau:
            self.arreter()
        panneau.image = image
        self.capturer(panneau)

    def capturer(self, panneau):
        """Fige l'image, détecte la voiture et lit la plaque."""
        if panneau.image is None:
            messagebox.showwarning("Capture", "Démarrez la caméra ou choisissez une image.")
            return
        if self.panneau_actif is panneau:
            self.arreter()
        panneau.numero = None
        panneau.boites = self.detecteur.detecter(panneau.image)
        boite = self.detecteur.plus_grande(panneau.boites)
        if boite is not None:
            x1, y1, x2, y2 = boite
            try:
                panneau.numero, _ = lire_plaque(panneau.image[y1:y2, x1:x2])
            except Exception as erreur:      # ex. Tesseract non installé
                messagebox.showerror("OCR", str(erreur))
        panneau.afficher()

    # ---------------------------------------------------------------- pointage
    def _confirmer(self, panneau):
        """L'utilisateur valide ou corrige le numéro lu."""
        numero = simpledialog.askstring("Immatriculation", "Numéro (corrigez si besoin) :",
                                        initialvalue=panneau.numero or "", parent=self)
        return numero.strip() if numero else None

    def pointer_entree(self):
        numero = self._confirmer(self.entree)
        if not numero:
            return
        if not self.db.vehicule_present(numero) and self._presents() >= self.capacite:
            messagebox.showwarning("Entrée", "Parking complet.")
            return
        ok, message = self.db.enregistrer_entree(numero)
        (messagebox.showinfo if ok else messagebox.showwarning)("Entrée", f"{numero}\n{message}")
        self.entree.numero = None
        self.entree.afficher()
        self.actualiser()

    def pointer_sortie(self):
        numero = self._confirmer(self.sortie)
        if not numero:
            return
        ok, message, duree = self.db.enregistrer_sortie(numero)
        if ok:
            message += f"\nDurée : {formater_duree(duree)}"
        (messagebox.showinfo if ok else messagebox.showwarning)("Sortie", f"{numero}\n{message}")
        self.sortie.numero = None
        self.sortie.afficher()
        self.actualiser()

    # ------------------------------------------------------------- historique
    def _presents(self):
        return sum(1 for r in self.db.historique() if r["sortie"] is None)

    def actualiser(self):
        lignes = self.db.historique()
        aujourdhui = datetime.now().strftime("%Y-%m-%d")
        self.var_entrees.set(sum(r["entree"].startswith(aujourdhui) for r in lignes))
        self.var_sorties.set(sum((r["sortie"] or "").startswith(aujourdhui) for r in lignes))
        presents = sum(r["sortie"] is None for r in lignes)
        self.var_places.set(f"{max(self.capacite - presents, 0)} / {self.capacite}")
        self.jauge.config(maximum=self.capacite, value=max(self.capacite - presents, 0))

        self.tableau.delete(*self.tableau.get_children())
        for r in lignes:
            date = datetime.strptime(r["entree"][:10], "%Y-%m-%d").strftime("%d/%m/%Y")
            if self.var_recherche.get().strip() not in r["plaque"]:
                continue
            if self.var_date.get().strip() not in date:
                continue
            fini = r["sortie"] is not None
            self.tableau.insert("", "end", tags=("termine" if fini else "encours",), values=(
                r["id"], date, r["plaque"], r["entree"][11:],
                r["sortie"][11:] if fini else "—", formater_duree(r["duree_min"]),
                "Terminé" if fini else "En cours", "👁 double-clic"))

    def voir(self, evenement):
        ligne = self.tableau.identify_row(evenement.y)
        if ligne:
            v = self.tableau.item(ligne, "values")
            messagebox.showinfo("Détail", f"{v[2]}\nDate : {v[1]}\nEntrée : {v[3]}\n"
                                          f"Sortie : {v[4]}\nDurée : {v[5] or '—'}")

    def reinitialiser(self):
        self.var_date.set("")
        self.var_recherche.set("")
        self.actualiser()

    def rapport(self):
        messagebox.showinfo("Rapport", f"Pointages au total : {len(self.db.historique())}\n"
                                       f"Véhicules présents : {self._presents()}")

    def parametres(self):
        n = simpledialog.askinteger("Paramètres", "Nombre total de places :",
                                    initialvalue=self.capacite, minvalue=1, parent=self)
        if n:
            self.capacite = n
            self.actualiser()

    def _horloge(self):
        self.lbl_heure.config(text="● En ligne\n" + datetime.now().strftime("%d/%m/%Y  %H:%M:%S"))
        self.after(1000, self._horloge)

    def destroy(self):
        self.arreter()
        super().destroy()


if __name__ == "__main__":
    ParkingApp().mainloop()
