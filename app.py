from flask import Flask, render_template, request, redirect, session, send_file, jsonify
import sqlite3
from datetime import datetime
from functools import wraps

# Imports depuis exports.py
from exports import (
    export_medicaments_excel,
    export_medicaments_pdf,
    export_alertes_excel,
    export_alertes_pdf
)

app = Flask(__name__)
app.secret_key = "ma_cle_ultra_secrete_123"

CATEGORIES = [
    "Antibiotique", "Antidouleur", "Vitamines",
    "Sirop", "Injection", "Pommade", "Solution", "Autre"
]


# =====================================================================
#                           DATABASE ACCESS
# =====================================================================
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


# =====================================================================
#                     DÉCORATEURS DE PROTECTION
# =====================================================================
def login_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            return redirect("/login")
        return f(*args, **kwargs)
    return wrapped


def admin_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if "user" not in session:
            return redirect("/login")
        if session.get("role") != "admin":
            return redirect("/")
        return f(*args, **kwargs)
    return wrapped


# =====================================================================
#                                 LOGIN
# =====================================================================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = request.form["username"]
        pwd = request.form["password"]

        conn = get_db()
        found = conn.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (user, pwd)
        ).fetchone()
        conn.close()

        if found:
            session["user"] = user
            session["role"] = found["role"]
            return redirect("/")
        else:
            return render_template("login.html", erreur="Identifiants incorrects")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user", None)
    session.pop("role", None)
    return redirect("/login")


# =====================================================================
#                               DASHBOARD
# =====================================================================
@app.route("/")
@login_required
def index():
    conn = get_db()
    medicaments = conn.execute("SELECT * FROM medicaments").fetchall()

    # Ventes du jour
    today = datetime.now().strftime("%Y-%m-%d")
    ventes_jour = conn.execute(
        "SELECT SUM(total) as total_jour FROM ventes WHERE date LIKE ?",
        (today + "%",)
    ).fetchone()
    conn.close()

    now = datetime.now()
    formes = {}
    stocks_faibles = []
    expiration_labels = []
    expiration_values = []

    for m in medicaments:
        forme = m["forme"] or "Inconnue"
        formes[forme] = formes.get(forme, 0) + 1

        if m["quantite"] <= m["seuil"]:
            stocks_faibles.append({"nom": m["nom"], "quantite": m["quantite"]})

        if m["date_expiration"]:
            try:
                exp = datetime.strptime(m["date_expiration"], "%Y-%m-%d")
                jours = (exp - now).days
                if 0 <= jours <= 60:
                    expiration_labels.append(m["nom"])
                    expiration_values.append(jours)
            except:
                pass

    total_ventes_jour = ventes_jour["total_jour"] or 0

    return render_template(
        "index.html",
        medicaments=medicaments,
        formes_labels=list(formes.keys()),
        formes_values=list(formes.values()),
        stock_labels=[i["nom"] for i in stocks_faibles],
        stock_values=[i["quantite"] for i in stocks_faibles],
        expiration_labels=expiration_labels,
        expiration_values=expiration_values,
        total_ventes_jour=total_ventes_jour
    )


# =====================================================================
#                               ALERTES
# =====================================================================
@app.route("/alertes")
@login_required
def alertes_page():
    conn = get_db()
    medicaments = conn.execute("SELECT * FROM medicaments").fetchall()
    conn.close()

    now = datetime.now()
    perimes = []
    expiration_proche = []
    stock_faible = []

    for m in medicaments:
        if m["date_expiration"]:
            try:
                exp = datetime.strptime(m["date_expiration"], "%Y-%m-%d")
                jours = (exp - now).days
                if jours < 0:
                    perimes.append({"id": m["id"], "nom": m["nom"], "jours": abs(jours)})
                elif 0 <= jours <= 30:
                    expiration_proche.append({"id": m["id"], "nom": m["nom"], "jours": jours})
            except:
                pass

        if m["quantite"] <= m["seuil"]:
            stock_faible.append({
                "id": m["id"],
                "nom": m["nom"],
                "quantite": m["quantite"],
                "seuil": m["seuil"]
            })

    return render_template(
        "alertes.html",
        perimes=perimes,
        expiration_proche=expiration_proche,
        stock_faible=stock_faible
    )


# =====================================================================
#                               PRODUITS
# =====================================================================
@app.route("/produits")
@login_required
def produits_page():
    conn = get_db()
    medicaments = conn.execute("""
        SELECT m.*, f.nom as fournisseur_nom
        FROM medicaments m
        LEFT JOIN fournisseurs f ON f.id = m.fournisseur_id
    """).fetchall()
    conn.close()
    return render_template("produits.html", medicaments=medicaments, categories=CATEGORIES)


# =====================================================================
#                    AJOUT / MODIFICATION / SUPPRESSION
# =====================================================================
@app.route("/ajouter", methods=["GET", "POST"])
@login_required
def ajouter():
    conn = get_db()
    fournisseurs = conn.execute("SELECT * FROM fournisseurs ORDER BY nom").fetchall()

    if request.method == "POST":
        nom = request.form["nom"]
        dosage = request.form["dosage"]
        forme = request.form["forme"]
        categorie = request.form["categorie"]
        quantite = int(request.form["quantite"])
        seuil = int(request.form["seuil"])
        expiration = request.form["expiration"]
        prix = float(request.form.get("prix", 0) or 0)
        fournisseur_id = request.form.get("fournisseur_id") or None

        conn.execute("""
            INSERT INTO medicaments (nom, dosage, forme, categorie, quantite, seuil, date_expiration, prix, fournisseur_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (nom, dosage, forme, categorie, quantite, seuil, expiration, prix, fournisseur_id))
        conn.commit()
        conn.close()
        return redirect("/produits")

    conn.close()
    return render_template("ajouter.html", categories=CATEGORIES, fournisseurs=fournisseurs)


@app.route("/modifier/<int:id>", methods=["GET", "POST"])
@login_required
def modifier(id):
    conn = get_db()
    fournisseurs = conn.execute("SELECT * FROM fournisseurs ORDER BY nom").fetchall()

    if request.method == "POST":
        nom = request.form["nom"]
        dosage = request.form["dosage"]
        forme = request.form["forme"]
        categorie = request.form["categorie"]
        quantite = int(request.form["quantite"])
        seuil = int(request.form["seuil"])
        expiration = request.form["expiration"]
        prix = float(request.form.get("prix", 0) or 0)
        fournisseur_id = request.form.get("fournisseur_id") or None

        conn.execute("""
            UPDATE medicaments
            SET nom=?, dosage=?, forme=?, categorie=?, quantite=?, seuil=?, date_expiration=?, prix=?, fournisseur_id=?
            WHERE id=?
        """, (nom, dosage, forme, categorie, quantite, seuil, expiration, prix, fournisseur_id, id))
        conn.commit()
        conn.close()
        return redirect("/produits")

    medicament = conn.execute("SELECT * FROM medicaments WHERE id=?", (id,)).fetchone()
    conn.close()
    return render_template("modifier.html", medicament=medicament, categories=CATEGORIES, fournisseurs=fournisseurs)


@app.route("/supprimer/<int:id>", methods=["POST"])
@admin_required
def supprimer(id):
    conn = get_db()
    conn.execute("DELETE FROM medicaments WHERE id=?", (id,))
    conn.execute("DELETE FROM mouvements WHERE medicament_id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/produits")


# =====================================================================
#                          MOUVEMENTS
# =====================================================================
@app.route("/mouvement/<int:id>", methods=["GET", "POST"])
@login_required
def mouvement(id):
    conn = get_db()
    medicament = conn.execute("SELECT * FROM medicaments WHERE id=?", (id,)).fetchone()

    if request.method == "POST":
        type_mvt = request.form["type"]
        quantite = int(request.form["quantite"])
        nouvelle = medicament["quantite"] + quantite if type_mvt == "entree" else medicament["quantite"] - quantite
        nouvelle = max(0, nouvelle)

        conn.execute("UPDATE medicaments SET quantite=? WHERE id=?", (nouvelle, id))
        conn.execute("""
            INSERT INTO mouvements (medicament_id, type, quantite, date)
            VALUES (?, ?, ?, ?)
        """, (id, type_mvt, quantite, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        conn.close()
        return redirect("/produits")

    conn.close()
    return render_template("mouvement.html", medicament=medicament)


# =====================================================================
#                           HISTORIQUE MOUVEMENTS
# =====================================================================
@app.route("/mouvements")
@login_required
def mouvements():
    conn = get_db()
    mouvements = conn.execute("""
        SELECT mvt.*, med.nom
        FROM mouvements mvt
        JOIN medicaments med ON med.id = mvt.medicament_id
        ORDER BY date DESC
    """).fetchall()
    conn.close()
    return render_template("mouvements.html", mouvements=mouvements)


# =====================================================================
#                         FOURNISSEURS
# =====================================================================
@app.route("/fournisseurs")
@login_required
def fournisseurs_page():
    conn = get_db()
    fournisseurs = conn.execute("SELECT * FROM fournisseurs ORDER BY nom").fetchall()
    conn.close()
    return render_template("fournisseurs.html", fournisseurs=fournisseurs)


@app.route("/fournisseur/ajouter", methods=["GET", "POST"])
@admin_required
def fournisseur_ajouter():
    if request.method == "POST":
        nom = request.form["nom"]
        telephone = request.form["telephone"]
        email = request.form["email"]
        conn = get_db()
        conn.execute("INSERT INTO fournisseurs (nom, telephone, email) VALUES (?, ?, ?)",
                     (nom, telephone, email))
        conn.commit()
        conn.close()
        return redirect("/fournisseurs")
    return render_template("fournisseur_form.html", fournisseur=None, titre="Ajouter un fournisseur")


@app.route("/fournisseur/modifier/<int:id>", methods=["GET", "POST"])
@admin_required
def fournisseur_modifier(id):
    conn = get_db()
    if request.method == "POST":
        nom = request.form["nom"]
        telephone = request.form["telephone"]
        email = request.form["email"]
        conn.execute("UPDATE fournisseurs SET nom=?, telephone=?, email=? WHERE id=?",
                     (nom, telephone, email, id))
        conn.commit()
        conn.close()
        return redirect("/fournisseurs")
    fournisseur = conn.execute("SELECT * FROM fournisseurs WHERE id=?", (id,)).fetchone()
    conn.close()
    return render_template("fournisseur_form.html", fournisseur=fournisseur, titre="Modifier un fournisseur")


@app.route("/fournisseur/supprimer/<int:id>", methods=["POST"])
@admin_required
def fournisseur_supprimer(id):
    conn = get_db()
    conn.execute("DELETE FROM fournisseurs WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/fournisseurs")


# =====================================================================
#                           VENTES
# =====================================================================
@app.route("/vente", methods=["GET", "POST"])
@login_required
def vente():
    conn = get_db()
    medicaments = conn.execute(
        "SELECT * FROM medicaments WHERE quantite > 0 ORDER BY nom"
    ).fetchall()

    if request.method == "POST":
        medicament_id = int(request.form["medicament_id"])
        quantite = int(request.form["quantite"])

        med = conn.execute("SELECT * FROM medicaments WHERE id=?", (medicament_id,)).fetchone()

        if med and quantite <= med["quantite"]:
            prix_unitaire = med["prix"]
            total = prix_unitaire * quantite
            nouvelle_quantite = med["quantite"] - quantite

            conn.execute("UPDATE medicaments SET quantite=? WHERE id=?",
                         (nouvelle_quantite, medicament_id))
            conn.execute("""
                INSERT INTO ventes (medicament_id, quantite, prix_unitaire, total, date)
                VALUES (?, ?, ?, ?, ?)
            """, (medicament_id, quantite, prix_unitaire, total,
                  datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

            # Enregistrer aussi comme mouvement de sortie
            conn.execute("""
                INSERT INTO mouvements (medicament_id, type, quantite, date)
                VALUES (?, 'sortie', ?, ?)
            """, (medicament_id, quantite, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

            conn.commit()
            conn.close()
            return redirect("/historique-ventes")

        conn.close()
        return render_template("vente.html", medicaments=medicaments,
                               erreur="Quantité insuffisante en stock !")

    conn.close()
    return render_template("vente.html", medicaments=medicaments)


@app.route("/historique-ventes")
@login_required
def historique_ventes():
    conn = get_db()
    ventes = conn.execute("""
        SELECT v.*, m.nom as medicament_nom
        FROM ventes v
        JOIN medicaments m ON m.id = v.medicament_id
        ORDER BY v.date DESC
    """).fetchall()
    conn.close()
    return render_template("historique_ventes.html", ventes=ventes)


# =====================================================================
#                         UTILISATEURS (admin seulement)
# =====================================================================
@app.route("/utilisateurs")
@admin_required
def utilisateurs():
    conn = get_db()
    users = conn.execute("SELECT id, username, role FROM users ORDER BY role, username").fetchall()
    conn.close()
    return render_template("utilisateurs.html", users=users)


@app.route("/utilisateur/ajouter", methods=["GET", "POST"])
@admin_required
def utilisateur_ajouter():
    erreur = None
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        role = request.form["role"]
        if not username or not password:
            erreur = "Le nom d'utilisateur et le mot de passe sont obligatoires."
        else:
            conn = get_db()
            existing = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
            if existing:
                erreur = f"L'utilisateur '{username}' existe deja."
                conn.close()
            else:
                conn.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                             (username, password, role))
                conn.commit()
                conn.close()
                return redirect("/utilisateurs")
    return render_template("utilisateur_form.html", user=None, titre="Ajouter un utilisateur", erreur=erreur)


@app.route("/utilisateur/modifier/<int:id>", methods=["GET", "POST"])
@admin_required
def utilisateur_modifier(id):
    conn = get_db()
    erreur = None
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        role = request.form["role"]
        if not username:
            erreur = "Le nom d'utilisateur est obligatoire."
        else:
            existing = conn.execute(
                "SELECT id FROM users WHERE username=? AND id!=?", (username, id)
            ).fetchone()
            if existing:
                erreur = f"Le nom '{username}' est deja utilise."
            else:
                if password:
                    conn.execute("UPDATE users SET username=?, password=?, role=? WHERE id=?",
                                 (username, password, role, id))
                else:
                    conn.execute("UPDATE users SET username=?, role=? WHERE id=?",
                                 (username, role, id))
                conn.commit()
                conn.close()
                return redirect("/utilisateurs")
    user = conn.execute("SELECT * FROM users WHERE id=?", (id,)).fetchone()
    conn.close()
    return render_template("utilisateur_form.html", user=user, titre="Modifier l'utilisateur", erreur=erreur)


@app.route("/utilisateur/supprimer/<int:id>", methods=["POST"])
@admin_required
def utilisateur_supprimer(id):
    # Empecher de supprimer son propre compte
    conn = get_db()
    user = conn.execute("SELECT username FROM users WHERE id=?", (id,)).fetchone()
    if user and user["username"] != session.get("user"):
        conn.execute("DELETE FROM users WHERE id=?", (id,))
        conn.commit()
    conn.close()
    return redirect("/utilisateurs")


# =====================================================================
#                       EXPORT FICHIERS PRODUITS
# =====================================================================
@app.route("/export/excel")
@login_required
def export_excel():
    conn = get_db()
    data = conn.execute("SELECT * FROM medicaments").fetchall()
    conn.close()
    return export_medicaments_excel(data)


@app.route("/export/pdf")
@login_required
def export_pdf():
    conn = get_db()
    data = conn.execute("SELECT * FROM medicaments").fetchall()
    conn.close()
    return export_medicaments_pdf(data)


# =====================================================================
#                       EXPORT FICHIERS ALERTES
# =====================================================================
@app.route("/export/alertes/excel")
@login_required
def export_alertes_excel_route():
    conn = get_db()
    medicaments = conn.execute("SELECT * FROM medicaments").fetchall()
    conn.close()

    now = datetime.now()
    perimes, expiration_proche, stock_faible = [], [], []

    for m in medicaments:
        if m["date_expiration"]:
            try:
                exp = datetime.strptime(m["date_expiration"], "%Y-%m-%d")
                jours = (exp - now).days
                if jours < 0:
                    perimes.append({"nom": m["nom"], "jours": abs(jours)})
                elif 0 <= jours <= 30:
                    expiration_proche.append({"nom": m["nom"], "jours": jours})
            except:
                pass
        if m["quantite"] <= m["seuil"]:
            stock_faible.append({"nom": m["nom"], "quantite": m["quantite"], "seuil": m["seuil"]})

    return export_alertes_excel(perimes, expiration_proche, stock_faible)


@app.route("/export/alertes/pdf")
@login_required
def export_alertes_pdf_route():
    conn = get_db()
    medicaments = conn.execute("SELECT * FROM medicaments").fetchall()
    conn.close()

    now = datetime.now()
    perimes, expiration_proche, stock_faible = [], [], []

    for m in medicaments:
        if m["date_expiration"]:
            try:
                exp = datetime.strptime(m["date_expiration"], "%Y-%m-%d")
                jours = (exp - now).days
                if jours < 0:
                    perimes.append({"nom": m["nom"], "jours": abs(jours)})
                elif 0 <= jours <= 30:
                    expiration_proche.append({"nom": m["nom"], "jours": jours})
            except:
                pass
        if m["quantite"] <= m["seuil"]:
            stock_faible.append({"nom": m["nom"], "quantite": m["quantite"], "seuil": m["seuil"]})

    return export_alertes_pdf(perimes, expiration_proche, stock_faible)


# =====================================================================
#                 EXPORT FILTRÉ (POST JSON depuis DataTables)
# =====================================================================
@app.route("/export/excel/filtered", methods=["POST"])
@login_required
def export_excel_filtered():
    data = request.get_json()
    medicaments = []
    for row in data:
        medicaments.append({
            "nom": row[0],
            "dosage": row[1],
            "forme": row[2],
            "categorie": row[3] if len(row) > 5 else "",
            "quantite": row[4] if len(row) > 5 else row[3],
            "seuil": row[5] if len(row) > 5 else row[4],
            "date_expiration": row[6] if len(row) > 6 else row[5],
        })
    return export_medicaments_excel(medicaments)


@app.route("/export/pdf/filtered", methods=["POST"])
@login_required
def export_pdf_filtered():
    data = request.get_json()
    medicaments = []
    for row in data:
        medicaments.append({
            "nom": row[0],
            "dosage": row[1],
            "forme": row[2],
            "categorie": row[3] if len(row) > 5 else "",
            "quantite": row[4] if len(row) > 5 else row[3],
            "seuil": row[5] if len(row) > 5 else row[4],
            "date_expiration": row[6] if len(row) > 6 else row[5],
        })
    return export_medicaments_pdf(medicaments)


# =====================================================================
#                        A PROPOS
# =====================================================================
@app.route("/a-propos")
@login_required
def a_propos():
    return render_template("a_propos.html")


# =====================================================================
#                                 RUN
# =====================================================================
if __name__ == "__main__":
    app.run(debug=True)
