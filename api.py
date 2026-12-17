# Initialiser les librairies nécessaires
import hmac                                # v1.2 : comparaison de clés sans fuite d'information
import os                                  # v1.2 : lecture de la clé dans une variable d'environnement
import sqlite3                             # librairie SQLite pour interagir avec la base de données
from contextlib import closing             # pour fermer automatiquement la connexion à la base SQLite
from flask import Flask, jsonify, request  # Flask crée le serveur, jsonify renvoie du JSON, request lit la requête reçue

# Création de l'application Flask.
app = Flask(__name__)

# v1.2 : la clé n'est plus écrite dans le code. Elle est lue dans la variable
# d'environnement BOOKWORLD_API_KEY, définie avant de lancer l'API.
NOM_VARIABLE_CLE = "BOOKWORLD_API_KEY"
BASE = "file:bookworld_final.db?mode=ro"   # base ouverte en lecture seule


def cle_valide(cle_recue):
    """v1.2 : vérifier la clé reçue dans l'en-tête X-API-Key."""
    cle_attendue = os.environ.get(NOM_VARIABLE_CLE)
    if not cle_attendue or not cle_recue:
        return False
    # compare_digest compare en temps constant : on ne peut pas deviner la clé
    # caractère par caractère en mesurant le temps de réponse.
    return hmac.compare_digest(cle_recue, cle_attendue)


@app.route("/health", methods=["GET"])
def health():
    """v1.2 : vérifier que le serveur répond ET que la base est lisible."""
    try:
        with closing(sqlite3.connect(BASE, uri=True)) as connexion:
            connexion.execute("SELECT 1 FROM sales_by_country LIMIT 1").fetchone()
    except sqlite3.Error:
        # 503 : le service est indisponible (base absente ou illisible).
        return jsonify({"status": "error", "database": "indisponible"}), 503
    return jsonify({"status": "ok", "database": "ok"})


@app.route("/sales-by-country", methods=["GET"])
def sales_by_country():
    """Renvoyer le récapitulatif des ventes par pays."""
    # v1.2 : la clé est lue dans l'en-tête HTTP, plus dans l'URL (?key=).
    # Une clé passée dans l'URL est ignorée, donc refusée.
    if not cle_valide(request.headers.get("X-API-Key")):
        return jsonify({
            "error": "Clé API manquante ou incorrecte. Transmettre la clé dans l'en-tête X-API-Key."
        }), 401

    with closing(sqlite3.connect(BASE, uri=True)) as connexion:
        # Chaque ligne du résultat donne accès aux valeurs par nom de colonne.
        connexion.row_factory = sqlite3.Row

        # Les 6 champs de la v1.0 sont conservés (montants TTC) ;
        # v1.1 : ajout du taux de TVA et des montants HT et TVA.
        lignes = connexion.execute("""
            SELECT s.country_code, c.country_name, s.total_orders,
                   s.total_quantity, s.total_revenue_gbp, s.total_revenue_eur,
                   c.vat_rate,
                   s.total_revenue_ht_gbp, s.total_vat_gbp,
                   s.total_revenue_ht_eur, s.total_vat_eur
            FROM sales_by_country AS s
            JOIN countries AS c ON c.country_code = s.country_code
            ORDER BY s.country_code
        """).fetchall()

    # Transformer chaque ligne SQLite en dictionnaire Python, puis en JSON (statut 200).
    return jsonify([dict(ligne) for ligne in lignes])


# Démarrer Flask quand on lance directement api.py depuis PowerShell.
if __name__ == "__main__":
    # v1.2 : refuser de démarrer sans clé configurée, avec un message clair.
    if not os.environ.get(NOM_VARIABLE_CLE):
        raise SystemExit(
            f"Définir la variable d'environnement {NOM_VARIABLE_CLE} avant de lancer l'API, "
            f'par exemple : $env:{NOM_VARIABLE_CLE} = "test-final-bookworld"'
        )
    app.run(host="127.0.0.1", port=5000)