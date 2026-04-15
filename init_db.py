import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect("database.db")

# ====================================================
#              TABLE FOURNISSEURS (en premier car FK)
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS fournisseurs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    adresse TEXT,
    telephone TEXT,
    email TEXT
)
""")

# ====================================================
#              TABLE MEDICAMENTS
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS medicaments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    description TEXT,
    dosage TEXT,
    forme TEXT,
    categorie TEXT DEFAULT 'Autre',
    quantite INTEGER NOT NULL,
    seuil INTEGER DEFAULT 10,
    date_expiration TEXT,
    prix REAL DEFAULT 0,
    statut TEXT DEFAULT 'En Stock',
    fournisseur_id INTEGER,
    FOREIGN KEY (fournisseur_id) REFERENCES fournisseurs(id)
)
""")

# ====================================================
#              TABLE UTILISATEURS
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT,
    prenom TEXT,
    username TEXT UNIQUE,
    password TEXT,
    role TEXT DEFAULT 'pharmacien'
)
""")
conn.execute("INSERT OR IGNORE INTO users (nom, prenom, username, password, role) VALUES ('Admin', 'Système', 'admin', ?, 'admin')",
             (generate_password_hash('admin'),))
conn.execute("INSERT OR IGNORE INTO users (nom, prenom, username, password, role) VALUES ('Pharmacien', 'Défaut', 'pharmacien', ?, 'pharmacien')",
             (generate_password_hash('pharmacien'),))

# ====================================================
#              TABLE MOUVEMENTS
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS mouvements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicament_id INTEGER,
    type TEXT,
    quantite INTEGER,
    date TEXT,
    FOREIGN KEY (medicament_id) REFERENCES medicaments(id)
)
""")

# ====================================================
#              TABLE VENTES
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS ventes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    client TEXT,
    date TEXT,
    montant_total REAL DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id)
)
""")

# ====================================================
#              TABLE LIGNES_VENTE
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS lignes_vente (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vente_id INTEGER NOT NULL,
    medicament_id INTEGER NOT NULL,
    quantite_vendue INTEGER NOT NULL,
    prix_unitaire REAL NOT NULL,
    remise REAL DEFAULT 0,
    sous_total REAL NOT NULL,
    FOREIGN KEY (vente_id) REFERENCES ventes(id),
    FOREIGN KEY (medicament_id) REFERENCES medicaments(id)
)
""")

# ====================================================
#              TABLE COMMANDES
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS commandes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fournisseur_id INTEGER NOT NULL,
    date_commande TEXT NOT NULL,
    date_livraison TEXT,
    statut TEXT DEFAULT 'Créée',
    montant_total REAL DEFAULT 0,
    FOREIGN KEY (fournisseur_id) REFERENCES fournisseurs(id)
)
""")

# ====================================================
#              TABLE LIGNES_COMMANDE
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS lignes_commande (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    commande_id INTEGER NOT NULL,
    medicament_id INTEGER NOT NULL,
    quantite_commandee INTEGER NOT NULL,
    prix_unitaire REAL DEFAULT 0,
    montant REAL DEFAULT 0,
    FOREIGN KEY (commande_id) REFERENCES commandes(id),
    FOREIGN KEY (medicament_id) REFERENCES medicaments(id)
)
""")

# ====================================================
#              TABLE ALERTES
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS alertes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,
    message TEXT NOT NULL,
    medicament_id INTEGER,
    date_alerte TEXT NOT NULL,
    statut TEXT DEFAULT 'Active',
    FOREIGN KEY (medicament_id) REFERENCES medicaments(id)
)
""")

# ====================================================
#              DONNÉES DE TEST — FOURNISSEURS
# ====================================================
conn.execute("DELETE FROM fournisseurs")
fournisseurs = [
    ("PharmaDist",  "Lot II A 23, Antananarivo", "034 00 000 00", "contact@pharmadist.mg"),
    ("MediSupply",  "Zone Industrielle, Antsirabe", "033 11 111 11", "info@medisupply.mg"),
    ("SantéImport", "Avenue de l'Indépendance, Tana", "032 22 222 22", "sante@import.mg"),
]
conn.executemany("INSERT INTO fournisseurs (nom, adresse, telephone, email) VALUES (?, ?, ?, ?)", fournisseurs)

# ====================================================
#              DONNÉES DE TEST — MÉDICAMENTS
# ====================================================
conn.execute("DELETE FROM medicaments")
medicaments = [
    ("Paracétamol",          "Antidouleur classique 500mg",   "500 mg",  "Comprimé",  "Antidouleur",  120, 20, "2026-02-15", 500.0,  "En Stock",   1),
    ("Ibuprofène",           "Anti-inflammatoire non stéroïdien","200 mg","Comprimé",  "Antidouleur",   45, 15, "2025-09-10", 800.0,  "En Stock",   1),
    ("Amoxicilline",         "Antibiotique à large spectre",  "500 mg",  "Gélule",    "Antibiotique",  60, 20, "2025-12-01", 1200.0, "En Stock",   2),
    ("Vitamine C",           "Complément vitaminique",        "1000 mg", "Comprimé",  "Vitamines",     80, 25, "2027-04-20", 300.0,  "En Stock",   2),
    ("Sirop Toux Enfant",    "Sirop pour toux pédiatrique",   "125 ml",  "Sirop",     "Sirop",         15, 10, "2025-05-12", 950.0,  "Stock Faible", 3),
    ("Sirop Paracétamol",    "Paracétamol forme sirop",       "250 ml",  "Sirop",     "Sirop",         25,  8, "2025-03-01", 750.0,  "Proche Peremption", 3),
    ("Insuline",             "Hormone hypoglycémiante",       "10 ml",   "Injection", "Injection",      8, 10, "2025-01-10", 5000.0, "Rupture de Stock", 2),
    ("Cétirizine",           "Antihistaminique anti-allergie", "10 mg",  "Comprimé",  "Antidouleur",  100, 20, "2026-07-20", 600.0,  "En Stock",   1),
    ("Biseptine",            "Antiseptique cutané",           "100 ml",  "Solution",  "Solution",      30, 10, "2027-01-01", 1800.0, "En Stock",   3),
    ("Pommade Antibiotique", "Pommade à la bacitracine",      "30 g",    "Pommade",   "Pommade",       12,  5, "2025-08-15", 1500.0, "En Stock",   2),
]
conn.executemany("""
INSERT INTO medicaments (nom, description, dosage, forme, categorie, quantite, seuil, date_expiration, prix, statut, fournisseur_id)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", medicaments)

conn.commit()
conn.close()

print("OK - Base de donnees recreee avec toutes les nouvelles fonctionnalites !")
print("   - Comptes : admin/admin (admin) et pharmacien/pharmacien (pharmacien)")
print("   - Tables : medicaments, users, fournisseurs, ventes, lignes_vente, commandes, lignes_commande, alertes")
print("   - Nouveaux champs : description + statut (medicaments), adresse (fournisseurs), nom + prenom (users)")
