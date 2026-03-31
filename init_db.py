import sqlite3

conn = sqlite3.connect("database.db")

# ====================================================
#              TABLE MEDICAMENTS
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS medicaments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    dosage TEXT,
    forme TEXT,
    categorie TEXT DEFAULT 'Autre',
    quantite INTEGER NOT NULL,
    seuil INTEGER DEFAULT 10,
    date_expiration TEXT,
    prix REAL DEFAULT 0,
    fournisseur_id INTEGER,
    FOREIGN KEY (fournisseur_id) REFERENCES fournisseurs(id)
)
""")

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
#              TABLE FOURNISSEURS
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS fournisseurs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT NOT NULL,
    telephone TEXT,
    email TEXT
)
""")

# ====================================================
#              TABLE UTILISATEURS
# ====================================================
conn.execute("DROP TABLE IF EXISTS users")
conn.execute("""
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT,
    role TEXT DEFAULT 'pharmacien'
)
""")
conn.execute("INSERT INTO users (username, password, role) VALUES ('admin', 'admin', 'admin')")
conn.execute("INSERT INTO users (username, password, role) VALUES ('pharmacien', 'pharmacien', 'pharmacien')")

# ====================================================
#              TABLE VENTES
# ====================================================
conn.execute("""
CREATE TABLE IF NOT EXISTS ventes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    medicament_id INTEGER,
    quantite INTEGER,
    prix_unitaire REAL,
    total REAL,
    date TEXT,
    FOREIGN KEY (medicament_id) REFERENCES medicaments(id)
)
""")

# ====================================================
#              DONNÉES DE TEST — FOURNISSEURS
# ====================================================
conn.execute("DELETE FROM fournisseurs")
fournisseurs = [
    ("PharmaDist", "034 00 000 00", "contact@pharmadist.mg"),
    ("MediSupply", "033 11 111 11", "info@medisupply.mg"),
    ("SantéImport", "032 22 222 22", "sante@import.mg"),
]
conn.executemany("INSERT INTO fournisseurs (nom, telephone, email) VALUES (?, ?, ?)", fournisseurs)

# ====================================================
#              DONNÉES DE TEST — MÉDICAMENTS
# ====================================================
conn.execute("DELETE FROM medicaments")
medicaments = [
    ("Paracétamol",         "500 mg",  "Comprimé",  "Antidouleur",  120, 20, "2026-02-15", 500.0,  1),
    ("Ibuprofène",          "200 mg",  "Comprimé",  "Antidouleur",   45, 15, "2025-09-10", 800.0,  1),
    ("Amoxicilline",        "500 mg",  "Gélule",    "Antibiotique",  60, 20, "2025-12-01", 1200.0, 2),
    ("Vitamine C",          "1000 mg", "Comprimé",  "Vitamines",     80, 25, "2027-04-20", 300.0,  2),
    ("Sirop Toux Enfant",   "125 ml",  "Sirop",     "Sirop",         15, 10, "2025-05-12", 950.0,  3),
    ("Sirop Paracétamol",   "250 ml",  "Sirop",     "Sirop",         25,  8, "2025-03-01", 750.0,  3),
    ("Insuline",            "10 ml",   "Injection", "Injection",      8, 10, "2025-01-10", 5000.0, 2),
    ("Cétirizine",          "10 mg",   "Comprimé",  "Antidouleur",  100, 20, "2026-07-20", 600.0,  1),
    ("Biseptine",           "100 ml",  "Solution",  "Solution",      30, 10, "2027-01-01", 1800.0, 3),
    ("Pommade Antibiotique","30 g",    "Pommade",   "Pommade",       12,  5, "2025-08-15", 1500.0, 2),
]
conn.executemany("""
INSERT INTO medicaments (nom, dosage, forme, categorie, quantite, seuil, date_expiration, prix, fournisseur_id)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
""", medicaments)

conn.commit()
conn.close()

print("✅ Base de données recréée avec toutes les nouvelles fonctionnalités !")
print("   - Comptes : admin/admin (rôle admin) et pharmacien/pharmacien (rôle pharmacien)")
print("   - 3 fournisseurs de test ajoutés")
print("   - 10 médicaments de test avec catégories et prix ajoutés")
