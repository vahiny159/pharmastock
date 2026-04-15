from flask import Flask, render_template, request, redirect, session, send_file, jsonify
import sqlite3
import os
from datetime import datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

# Imports depuis exports.py
from exports import (
    export_medicaments_excel,
    export_medicaments_pdf,
    export_alertes_excel,
    export_alertes_pdf
)

app = Flask(__name__)
# Bug #14 fix : charger depuis variable d'environnement en production
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "ma_cle_ultra_secrete_123_dev_only")

CATEGORIES = [
    "Antibiotique", "Antidouleur", "Vitamines",
    "Sirop", "Injection", "Pommade", "Solution", "Autre"
]

STATUTS_MEDICAMENT = [
    "En Stock", "Stock Faible", "Rupture de Stock",
    "Commandé", "Réapprovisionné", "Proche Peremption", "Périmé", "Retiré"
]

STATUTS_COMMANDE = [
    "Créée", "Validée", "Envoyée", "EnLivraison", "Recue", "Clôturée"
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
        # Bug #6 fix : vérification avec check_password_hash (mots de passe hachés)
        found = conn.execute(
            "SELECT * FROM users WHERE username=?",
            (user,)
        ).fetchone()
        conn.close()

        if found and check_password_hash(found["password"], pwd):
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
        "SELECT SUM(montant_total) as total_jour FROM ventes WHERE date LIKE ?",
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
        description = request.form.get("description", "")
        dosage = request.form["dosage"]
        forme = request.form["forme"]
        categorie = request.form["categorie"]
        quantite = int(request.form["quantite"])
        seuil = int(request.form["seuil"])
        expiration = request.form["expiration"]
        prix = float(request.form.get("prix", 0) or 0)
        fournisseur_id = request.form.get("fournisseur_id") or None

        # Calcul automatique du statut
        if quantite == 0:
            statut = "Rupture de Stock"
        elif quantite <= seuil:
            statut = "Stock Faible"
        else:
            statut = "En Stock"

        cur = conn.execute("""
            INSERT INTO medicaments (nom, description, dosage, forme, categorie, quantite, seuil, date_expiration, prix, statut, fournisseur_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (nom, description, dosage, forme, categorie, quantite, seuil, expiration, prix, statut, fournisseur_id))
        
        new_id = cur.lastrowid
        
        # Enregistrer le mouvement initial comme "Entrée" si le stock n'est pas vide
        if quantite > 0:
            date_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute("""
                INSERT INTO mouvements (medicament_id, type, quantite, date)
                VALUES (?, 'entree', ?, ?)
            """, (new_id, quantite, date_now))
            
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
        description = request.form.get("description", "")
        dosage = request.form["dosage"]
        forme = request.form["forme"]
        categorie = request.form["categorie"]
        quantite = int(request.form["quantite"])
        seuil = int(request.form["seuil"])
        expiration = request.form["expiration"]
        prix = float(request.form.get("prix", 0) or 0)
        fournisseur_id = request.form.get("fournisseur_id") or None

        # Calcul automatique du statut
        if quantite == 0:
            statut = "Rupture de Stock"
        elif quantite <= seuil:
            statut = "Stock Faible"
        else:
            statut = "En Stock"

        conn.execute("""
            UPDATE medicaments
            SET nom=?, description=?, dosage=?, forme=?, categorie=?, quantite=?, seuil=?, date_expiration=?, prix=?, statut=?, fournisseur_id=?
            WHERE id=?
        """, (nom, description, dosage, forme, categorie, quantite, seuil, expiration, prix, statut, fournisseur_id, id))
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
    # Bug #7 fix : supprimer aussi les lignes_vente orphelines
    conn.execute("DELETE FROM lignes_vente WHERE medicament_id=?", (id,))
    conn.execute("DELETE FROM mouvements WHERE medicament_id=?", (id,))
    conn.execute("DELETE FROM lignes_commande WHERE medicament_id=?", (id,))
    conn.execute("DELETE FROM medicaments WHERE id=?", (id,))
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

        # Mise à jour statut
        seuil = medicament["seuil"]
        if nouvelle == 0:
            statut = "Rupture de Stock"
        elif nouvelle <= seuil:
            statut = "Stock Faible"
        else:
            statut = "En Stock"

        conn.execute("UPDATE medicaments SET quantite=?, statut=? WHERE id=?", (nouvelle, statut, id))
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
        adresse = request.form.get("adresse", "")
        telephone = request.form["telephone"]
        email = request.form["email"]
        conn = get_db()
        conn.execute("INSERT INTO fournisseurs (nom, adresse, telephone, email) VALUES (?, ?, ?, ?)",
                     (nom, adresse, telephone, email))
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
        adresse = request.form.get("adresse", "")
        telephone = request.form["telephone"]
        email = request.form["email"]
        conn.execute("UPDATE fournisseurs SET nom=?, adresse=?, telephone=?, email=? WHERE id=?",
                     (nom, adresse, telephone, email, id))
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
    # Bug #8 fix : vérifier les commandes liées (non supprimables)
    commande_liee = conn.execute(
        "SELECT id FROM commandes WHERE fournisseur_id=? LIMIT 1", (id,)
    ).fetchone()
    if commande_liee:
        conn.close()
        # Ne pas supprimer si des commandes existent
        return redirect("/fournisseurs")
    # Délier les médicaments (mettre fournisseur_id à NULL)
    conn.execute("UPDATE medicaments SET fournisseur_id=NULL WHERE fournisseur_id=?", (id,))
    conn.execute("DELETE FROM fournisseurs WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/fournisseurs")


# =====================================================================
#                           VENTES (multi-lignes)
# =====================================================================
@app.route("/vente", methods=["GET", "POST"])
@login_required
def vente():
    conn = get_db()
    medicaments = conn.execute(
        "SELECT * FROM medicaments WHERE quantite > 0 ORDER BY nom"
    ).fetchall()

    if request.method == "POST":
        client = request.form.get("client", "").strip()
        medicament_ids = request.form.getlist("medicament_id[]")
        quantites = request.form.getlist("quantite[]")

        if not medicament_ids:
            conn.close()
            return render_template("vente.html", medicaments=medicaments,
                                   erreur="Veuillez ajouter au moins un médicament.")

        montant_total = 0
        lignes_valides = []

        for mid, qte_str in zip(medicament_ids, quantites):
            if not mid:
                continue
            med = conn.execute("SELECT * FROM medicaments WHERE id=?", (int(mid),)).fetchone()
            qte = int(qte_str) if qte_str else 1
            if med and qte <= med["quantite"]:
                sous_total = med["prix"] * qte
                montant_total += sous_total
                lignes_valides.append((int(mid), qte, med["prix"], sous_total, med["quantite"], med["seuil"]))
            else:
                conn.close()
                return render_template("vente.html", medicaments=medicaments,
                                       erreur=f"Stock insuffisant pour un médicament sélectionné !")

        # Créer la vente principale
        date_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = conn.execute("""
            INSERT INTO ventes (client, date, montant_total)
            VALUES (?, ?, ?)
        """, (client or None, date_now, montant_total))
        vente_id = cur.lastrowid

        # Insérer les lignes et mettre à jour le stock
        for mid, qte, prix_u, sous_total, ancienne_qte, seuil in lignes_valides:
            conn.execute("""
                INSERT INTO lignes_vente (vente_id, medicament_id, quantite_vendue, prix_unitaire, sous_total)
                VALUES (?, ?, ?, ?, ?)
            """, (vente_id, mid, qte, prix_u, sous_total))

            nouvelle_qte = ancienne_qte - qte
            if nouvelle_qte == 0:
                statut = "Rupture de Stock"
            elif nouvelle_qte <= seuil:
                statut = "Stock Faible"
            else:
                statut = "En Stock"

            conn.execute("UPDATE medicaments SET quantite=?, statut=? WHERE id=?",
                         (nouvelle_qte, statut, mid))
            conn.execute("""
                INSERT INTO mouvements (medicament_id, type, quantite, date)
                VALUES (?, 'sortie', ?, ?)
            """, (mid, qte, date_now))

        conn.commit()
        conn.close()
        return redirect(f"/vente?success={vente_id}")

    # Affichage du message de succès si présent dans l'URL
    success_id = request.args.get("success")

    conn.close()
    return render_template("vente.html", medicaments=medicaments, success=success_id)


@app.route("/historique-ventes")
@login_required
def historique_ventes():
    conn = get_db()
    ventes = conn.execute("""
        SELECT v.*,
               COUNT(lv.id) as nb_lignes
        FROM ventes v
        LEFT JOIN lignes_vente lv ON lv.vente_id = v.id
        GROUP BY v.id
        ORDER BY v.date DESC
    """).fetchall()
    conn.close()
    return render_template("historique_ventes.html", ventes=ventes)


@app.route("/vente/recu/<int:id>")
@login_required
def recu_vente(id):
    conn = get_db()
    vente = conn.execute("SELECT * FROM ventes WHERE id=?", (id,)).fetchone()
    lignes = conn.execute("""
        SELECT lv.*, m.nom as medicament_nom
        FROM lignes_vente lv
        JOIN medicaments m ON m.id = lv.medicament_id
        WHERE lv.vente_id=?
    """, (id,)).fetchall()
    conn.close()
    if not vente:
        return redirect("/historique-ventes")
    return render_template("recu_vente.html", vente=vente, lignes=lignes)


# =====================================================================
#                         COMMANDES FOURNISSEURS
# =====================================================================
@app.route("/commandes")
@login_required
def commandes_page():
    conn = get_db()
    commandes = conn.execute("""
        SELECT c.*, f.nom as fournisseur_nom
        FROM commandes c
        JOIN fournisseurs f ON f.id = c.fournisseur_id
        ORDER BY c.date_commande DESC
    """).fetchall()
    conn.close()
    return render_template("commandes.html", commandes=commandes)


@app.route("/commande/ajouter", methods=["GET", "POST"])
@admin_required
def commande_ajouter():
    conn = get_db()
    fournisseurs = conn.execute("SELECT * FROM fournisseurs ORDER BY nom").fetchall()
    medicaments = conn.execute("SELECT * FROM medicaments ORDER BY nom").fetchall()
    erreur = None

    if request.method == "POST":
        fournisseur_id = request.form.get("fournisseur_id")
        statut = request.form.get("statut", "Créée")
        date_commande = request.form.get("date_commande")
        date_livraison = request.form.get("date_livraison") or None

        medicament_ids = request.form.getlist("medicament_id[]")
        quantites = request.form.getlist("quantite_commandee[]")
        prix_list = request.form.getlist("prix_unitaire_cmd[]")

        if not fournisseur_id or not date_commande:
            erreur = "Fournisseur et date de commande sont obligatoires."
        else:
            montant_total = 0
            lignes = []
            for mid, qte_s, prix_s in zip(medicament_ids, quantites, prix_list):
                if not mid:
                    continue
                qte = int(qte_s) if qte_s else 0
                prix = float(prix_s) if prix_s else 0
                montant = prix * qte
                montant_total += montant
                lignes.append((int(mid), qte, prix, montant))

            cur = conn.execute("""
                INSERT INTO commandes (fournisseur_id, date_commande, date_livraison, statut, montant_total)
                VALUES (?, ?, ?, ?, ?)
            """, (fournisseur_id, date_commande, date_livraison, statut, montant_total))
            commande_id = cur.lastrowid

            for mid, qte, prix, montant in lignes:
                conn.execute("""
                    INSERT INTO lignes_commande (commande_id, medicament_id, quantite_commandee, prix_unitaire, montant)
                    VALUES (?, ?, ?, ?, ?)
                """, (commande_id, mid, qte, prix, montant))

            conn.commit()
            conn.close()
            return redirect("/commandes")

    today = datetime.now().strftime("%Y-%m-%d")
    conn.close()
    return render_template("commande_form.html",
                           titre="Nouvelle commande",
                           fournisseurs=fournisseurs,
                           medicaments=medicaments,
                           statuts=STATUTS_COMMANDE,
                           commande=None,
                           lignes=None,
                           today=today,
                           erreur=erreur)


@app.route("/commande/modifier/<int:id>", methods=["GET", "POST"])
@admin_required
def commande_modifier(id):
    conn = get_db()
    fournisseurs = conn.execute("SELECT * FROM fournisseurs ORDER BY nom").fetchall()
    medicaments = conn.execute("SELECT * FROM medicaments ORDER BY nom").fetchall()
    erreur = None

    if request.method == "POST":
        fournisseur_id = request.form.get("fournisseur_id")
        statut = request.form.get("statut", "Créée")
        date_commande = request.form.get("date_commande")
        date_livraison = request.form.get("date_livraison") or None

        medicament_ids = request.form.getlist("medicament_id[]")
        quantites = request.form.getlist("quantite_commandee[]")
        prix_list = request.form.getlist("prix_unitaire_cmd[]")

        montant_total = 0
        lignes = []
        for mid, qte_s, prix_s in zip(medicament_ids, quantites, prix_list):
            if not mid:
                continue
            qte = int(qte_s) if qte_s else 0
            prix = float(prix_s) if prix_s else 0
            montant = prix * qte
            montant_total += montant
            lignes.append((int(mid), qte, prix, montant))

        conn.execute("""
            UPDATE commandes SET fournisseur_id=?, date_commande=?, date_livraison=?, statut=?, montant_total=?
            WHERE id=?
        """, (fournisseur_id, date_commande, date_livraison, statut, montant_total, id))

        conn.execute("DELETE FROM lignes_commande WHERE commande_id=?", (id,))
        for mid, qte, prix, montant in lignes:
            conn.execute("""
                INSERT INTO lignes_commande (commande_id, medicament_id, quantite_commandee, prix_unitaire, montant)
                VALUES (?, ?, ?, ?, ?)
            """, (id, mid, qte, prix, montant))

        conn.commit()
        conn.close()
        return redirect(f"/commande/{id}")

    commande = conn.execute("SELECT * FROM commandes WHERE id=?", (id,)).fetchone()
    lignes = conn.execute("""
        SELECT lc.*, m.nom as medicament_nom
        FROM lignes_commande lc
        JOIN medicaments m ON m.id = lc.medicament_id
        WHERE lc.commande_id=?
    """, (id,)).fetchall()
    today = datetime.now().strftime("%Y-%m-%d")
    conn.close()
    return render_template("commande_form.html",
                           titre="Modifier la commande",
                           fournisseurs=fournisseurs,
                           medicaments=medicaments,
                           statuts=STATUTS_COMMANDE,
                           commande=commande,
                           lignes=lignes,
                           today=today,
                           erreur=erreur)


@app.route("/commande/<int:id>")
@login_required
def commande_detail(id):
    conn = get_db()
    commande = conn.execute("""
        SELECT c.*, f.nom as fournisseur_nom
        FROM commandes c
        JOIN fournisseurs f ON f.id = c.fournisseur_id
        WHERE c.id=?
    """, (id,)).fetchone()
    lignes = conn.execute("""
        SELECT lc.*, m.nom as medicament_nom
        FROM lignes_commande lc
        JOIN medicaments m ON m.id = lc.medicament_id
        WHERE lc.commande_id=?
    """, (id,)).fetchall()
    conn.close()
    if not commande:
        return redirect("/commandes")
    return render_template("commande_detail.html", commande=commande, lignes=lignes)


@app.route("/commande/valider/<int:id>", methods=["POST"])
@admin_required
def commande_valider(id):
    conn = get_db()
    conn.execute("UPDATE commandes SET statut='Validée' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect(f"/commande/{id}")


@app.route("/commande/receptionner/<int:id>", methods=["POST"])
@login_required
def commande_receptionner(id):
    """Réceptionner une livraison : met à jour le stock des médicaments commandés."""
    conn = get_db()
    # Bug #9 fix : empêcher la double réception (stock doublé)
    commande_statut = conn.execute(
        "SELECT statut FROM commandes WHERE id=?", (id,)
    ).fetchone()
    if commande_statut and commande_statut["statut"] == "Recue":
        conn.close()
        return redirect(f"/commande/{id}")

    lignes = conn.execute("""
        SELECT lc.*, m.quantite as qte_actuelle, m.seuil
        FROM lignes_commande lc
        JOIN medicaments m ON m.id = lc.medicament_id
        WHERE lc.commande_id=?
    """, (id,)).fetchall()

    date_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for l in lignes:
        nouvelle_qte = l["qte_actuelle"] + l["quantite_commandee"]
        seuil = l["seuil"]
        if nouvelle_qte == 0:
            statut = "Rupture de Stock"
        elif nouvelle_qte <= seuil:
            statut = "Stock Faible"
        else:
            statut = "En Stock"

        conn.execute("UPDATE medicaments SET quantite=?, statut=? WHERE id=?",
                     (nouvelle_qte, statut, l["medicament_id"]))
        conn.execute("""
            INSERT INTO mouvements (medicament_id, type, quantite, date)
            VALUES (?, 'entree', ?, ?)
        """, (l["medicament_id"], l["quantite_commandee"], date_now))

    conn.execute("UPDATE commandes SET statut='Recue', date_livraison=? WHERE id=?",
                 (date_now[:10], id))
    conn.commit()
    conn.close()
    return redirect(f"/commande/{id}")


@app.route("/commande/annuler/<int:id>", methods=["POST"])
@admin_required
def commande_annuler(id):
    conn = get_db()
    conn.execute("UPDATE commandes SET statut='Clôturée' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect("/commandes")


# =====================================================================
#                         RAPPORTS
# =====================================================================
@app.route("/rapports")
@admin_required
def rapports():
    conn = get_db()
    today = datetime.now().strftime("%Y-%m-%d")
    date_debut = request.args.get("date_debut", today[:7] + "-01")  # 1er du mois
    date_fin = request.args.get("date_fin", today)

    ventes = conn.execute("""
        SELECT v.*, COUNT(lv.id) as nb_lignes
        FROM ventes v
        LEFT JOIN lignes_vente lv ON lv.vente_id = v.id
        WHERE v.date BETWEEN ? AND ?
        GROUP BY v.id
        ORDER BY v.date DESC
    """, (date_debut, date_fin + " 23:59:59")).fetchall()

    total_periode = sum(v["montant_total"] or 0 for v in ventes)

    top_medicaments = conn.execute("""
        SELECT m.nom, SUM(lv.quantite_vendue) as total_qte
        FROM lignes_vente lv
        JOIN medicaments m ON m.id = lv.medicament_id
        GROUP BY lv.medicament_id
        ORDER BY total_qte DESC
        LIMIT 5
    """).fetchall()

    commandes_en_cours = conn.execute("""
        SELECT c.statut, f.nom as fournisseur_nom
        FROM commandes c
        JOIN fournisseurs f ON f.id = c.fournisseur_id
        WHERE c.statut NOT IN ('Clôturée', 'Recue')
        ORDER BY c.date_commande DESC
    """).fetchall()

    conn.close()
    return render_template("rapports.html",
                           ventes=ventes,
                           total_periode=total_periode,
                           top_medicaments=top_medicaments,
                           commandes_en_cours=commandes_en_cours,
                           date_debut=date_debut,
                           date_fin=date_fin)


# =====================================================================
#                         UTILISATEURS (admin seulement)
# =====================================================================
@app.route("/utilisateurs")
@admin_required
def utilisateurs():
    conn = get_db()
    users = conn.execute("SELECT id, nom, prenom, username, role FROM users ORDER BY role, username").fetchall()
    conn.close()
    return render_template("utilisateurs.html", users=users)


@app.route("/utilisateur/ajouter", methods=["GET", "POST"])
@admin_required
def utilisateur_ajouter():
    erreur = None
    if request.method == "POST":
        nom = request.form.get("nom", "").strip()
        prenom = request.form.get("prenom", "").strip()
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        role = request.form["role"]
        if not username or not password:
            erreur = "Le nom d'utilisateur et le mot de passe sont obligatoires."
        else:
            conn = get_db()
            existing = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
            if existing:
                erreur = f"L'utilisateur '{username}' existe déjà."
                conn.close()
            else:
                # Bug #6 fix : hacher le mot de passe avant de le stocker
                conn.execute("INSERT INTO users (nom, prenom, username, password, role) VALUES (?, ?, ?, ?, ?)",
                             (nom, prenom, username, generate_password_hash(password), role))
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
        nom = request.form.get("nom", "").strip()
        prenom = request.form.get("prenom", "").strip()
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
                erreur = f"Le nom '{username}' est déjà utilisé."
            else:
                if password:
                    # Bug #6 fix : hacher le nouveau mot de passe
                    conn.execute("UPDATE users SET nom=?, prenom=?, username=?, password=?, role=? WHERE id=?",
                                 (nom, prenom, username, generate_password_hash(password), role, id))
                else:
                    # Garder l'ancien mot de passe si champ vide
                    conn.execute("UPDATE users SET nom=?, prenom=?, username=?, role=? WHERE id=?",
                                 (nom, prenom, username, role, id))
                conn.commit()
                conn.close()
                return redirect("/utilisateurs")
    user = conn.execute("SELECT * FROM users WHERE id=?", (id,)).fetchone()
    conn.close()
    return render_template("utilisateur_form.html", user=user, titre="Modifier l'utilisateur", erreur=erreur)


@app.route("/utilisateur/supprimer/<int:id>", methods=["POST"])
@admin_required
def utilisateur_supprimer(id):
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
    # Pour un fonctionnement basique en réseau local (serveur de développement) :
    # app.run(host="0.0.0.0", port=5000, debug=True)

    # Pour un fonctionnement "Production" en réseau local (Recommandé)
    # avec plusieurs PC connectés en même temps sans plantage.
    try:
        from waitress import serve
        print("Démarrage du serveur de production Waitress sur le port 5000...")
        print("Accessibles par les autres PC sur l'adresse IP de cette machine.")
        # L'application écoutera sur toutes les interfaces réseau (0.0.0.0) sur le port 5000
        serve(app, host="0.0.0.0", port=5000)
    except ImportError:
        print("ATTENTION: Waitress n'est pas installé. Lancement avec le serveur de développement par défaut.")
        print("Depuis le terminal, tapez : pip install waitress")
        app.run(host="0.0.0.0", port=5000, debug=True)
