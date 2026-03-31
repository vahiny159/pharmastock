# PharmaStock - Gestion de Stock pour Pharmacie 💊

PharmaStock est une application web développée en Python (Flask) pour faciliter et numériser la gestion complète d'une pharmacie. Ce projet a été réalisé par **Vahiny Nirina Razafimahandry** dans le cadre d'un projet de licence.

## 🚀 Fonctionnalités
- **Tableau de bord interactif** : Suivi visuel de l'état du stock avec indicateurs (Chart.js).
- **Gestion des produits** : Ajout, modification, suppression de médicaments avec catégorisation et seuils d'alerte.
- **Alertes automatiques** : Détection des stocks faibles et des médicaments proches de la date de péremption.
- **Module de vente** : Enregistrement des ventes avec calcul dynamique des totaux, mise à jour instantanée des stocks, et historique complet.
- **Gestion des fournisseurs** : Suivi des fournisseurs par médicament.
- **Gestion des rôles (Comptes)** :
  - *Admin* : Accès complet (ajout/suppression/gestion de la base et des utilisateurs)
  - *Pharmacien* : Consultation, ventes et alertes.
- **Exports professionnels** : Génération de rapports en format **Excel** et **PDF**.

## 🛠️ Stack Technique
- **Backend** : Python 3, Flask, SQLite3, Pandas, FPDF
- **Frontend** : HTML5, CSS3 (Bootstrap 4), JavaScript (jQuery), AdminLTE 3 (Interface), DataTables (Tri/Recherche avancés), Select2 (Listes dynamiques).

## 📥 Installation & Lancement en local

1. **Cloner le dépôt** :
   ```bash
   git clone https://github.com/VOTRE_NOM_UTILISATEUR/pharmastock.git
   cd pharmastock
   ```

2. **Créer et activer un environnement virtuel** (recommandé) :
   ```bash
   # Windows
   python -m venv venv
   venv\Scripts\activate
   # Linux/Mac
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Installer les dépendances** :
   *(Assurez-vous d'avoir créé au préalable un fichier `requirements.txt` via `pip freeze > requirements.txt`)*
   ```bash
   pip install -r requirements.txt
   ```
   **Alternative (installation manuelle) :**
   ```bash
   pip install Flask pandas openpyxl fpdf
   ```

4. **Initialiser la base de données** :
   Cette commande va créer le fichier `database.db` avec des fausses données (médicaments, fournisseurs, etc.) et les comptes administrateurs :
   ```bash
   python init_db.py
   ```

5. **Lancer le serveur** :
   ```bash
   python app.py
   ```
   L'application sera accessible sur : **http://127.0.0.1:5000**

## 🔐 Identifiants par défaut
- **Administrateur** : `admin` / `admin`
- **Pharmacien** : `pharmacien` / `pharmacien`

---
*Ce projet a été conçu à des fins éducatives.*
