import sqlite3
from datetime import datetime, timedelta
import random

conn = sqlite3.connect("database.db")

noms = [
    "Paracétamol", "Ibuprofène", "Amoxicilline", "Azithromycine",
    "Vitamine C", "Oméprazole", "Cetirizine", "Doxycycline",
    "Metformine", "Aspirine", "Diclofénac", "Nurofen",
    "Doliprane", "Efferalgan", "Gaviscon", "Smecta",
    "Fervex", "Actifed", "Clarithromycine", "Pénicilline",
    "Loratadine", "Prednisone", "Spasfon", "Flagyl",
    "Augmentin", "Ranitidine", "Salbutamol", "Ventoline",
    "Insuline", "Bactrim", "Furosémide", "Amlodipine",
    "Losartan", "Atorvastatine", "Simvastatine", "Naproxène",
    "Kétoprofène", "Maalox", "Imodium", "Domperidone",
    "Metoclopramide", "Sucralfate", "Xanax", "Diazepam",
    "Tramadol", "Codeine", "Morphine", "Hydroxychloroquine"
]

formes = ["Comprimé", "Gélule", "Sirop", "Pommade", "Injection", "Solution", "Sachet", "Spray"]

dosages = ["100 mg", "200 mg", "250 mg", "300 mg", "400 mg", "500 mg", "1 g", "5 ml", "10 ml"]

for i in range(100):
    nom = random.choice(noms)
    dosage = random.choice(dosages)
    forme = random.choice(formes)
    quantite = random.randint(0, 200)
    seuil = random.randint(5, 20)

    # Date d’expiration aléatoire dans +/- 365 jours
    exp_date = datetime.now() + timedelta(days=random.randint(-200, 365))
    exp_str = exp_date.strftime("%Y-%m-%d")

    conn.execute("""
        INSERT INTO medicaments (nom, dosage, forme, quantite, seuil, date_expiration)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (nom, dosage, forme, quantite, seuil, exp_str))

conn.commit()
conn.close()

print("✔ 100 médicaments ont été ajoutés avec succès !")
