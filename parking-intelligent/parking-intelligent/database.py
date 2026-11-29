"""Base de données SQLite : enregistre les entrées et les sorties du parking."""
import sqlite3
from datetime import datetime

FORMAT_DATE = "%Y-%m-%d %H:%M:%S"


class Database:
    def __init__(self, chemin="parking.db"):
        self.conn = sqlite3.connect(chemin)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pointages (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                plaque    TEXT NOT NULL,
                entree    TEXT NOT NULL,
                sortie    TEXT,
                duree_min INTEGER
            )
            """
        )
        self.conn.commit()

    def vehicule_present(self, plaque):
        """Retourne le dernier pointage d'entrée sans sortie de cette plaque, sinon None."""
        cur = self.conn.execute(
            "SELECT * FROM pointages WHERE plaque = ? AND sortie IS NULL "
            "ORDER BY id DESC LIMIT 1",
            (plaque,),
        )
        return cur.fetchone()

    def enregistrer_entree(self, plaque):
        """Retourne (ok, message)."""
        if self.vehicule_present(plaque):
            return False, "Ce véhicule est déjà dans le parking."
        maintenant = datetime.now().strftime(FORMAT_DATE)
        self.conn.execute(
            "INSERT INTO pointages (plaque, entree) VALUES (?, ?)", (plaque, maintenant)
        )
        self.conn.commit()
        return True, "Entrée enregistrée."

    def enregistrer_sortie(self, plaque):
        """Retourne (ok, message, durée en minutes)."""
        ligne = self.vehicule_present(plaque)
        if not ligne:
            return False, "Aucune entrée trouvée pour cette plaque.", None
        entree = datetime.strptime(ligne["entree"], FORMAT_DATE)
        maintenant = datetime.now()
        duree = int((maintenant - entree).total_seconds() // 60)
        self.conn.execute(
            "UPDATE pointages SET sortie = ?, duree_min = ? WHERE id = ?",
            (maintenant.strftime(FORMAT_DATE), duree, ligne["id"]),
        )
        self.conn.commit()
        return True, "Sortie enregistrée.", duree

    def historique(self):
        return self.conn.execute("SELECT * FROM pointages ORDER BY id DESC").fetchall()


def formater_duree(minutes):
    """123 -> '2h 03min'."""
    if minutes is None:
        return ""
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}min" if h else f"{m} min"
