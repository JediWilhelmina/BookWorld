#Initialiser les librairies nécessaires
import sqlite3                             # librairie SQLite pour interagir avec la base de données 
from contextlib import closing             # pour fermer automatiquement la connexion à la base SQLite
from flask import Flask, jsonify, request  # librairie Flask pour créer l'API REST (flask créé un serveur web, jsonify transforme les donnnées python en JSON, request lit la requête reçue par le serveur)


#Création de l'application Flask et définition des routes de l'API REST.
app = Flask(__name__)

# Défintion d'une clé fictive utilisée pour l'exercice en local.
CLE_TEST = "test-final-bookworld"


@app.route("/health", methods=["GET"])
def health():
    """Vérifier que le serveur Flask répond."""
    return jsonify({"status": "ok"})

#L'application Flask expose une route /sales-by-country qui renvoie le récapitulatif des ventes par pays.
@app.route("/sales-by-country", methods=["GET"])
def sales_by_country():
    """Renvoyer le récapitulatif des ventes par pays."""

    # Lire la valeur de key dans l'URL, après ?key=. (si aucun paramètre n'est fourni, cle_recue vaut None)
    cle_recue = request.args.get("key")

    # Intégrer le cas où la clé est absente ou incorrecte, pour renoyer un code d'erreur 401
    if cle_recue != CLE_TEST:
        return jsonify({"error": "Clé API manquante ou incorrecte."}), 401

    # sinon on ouvre la base de données en lecture seule et on ferme la connexion après usage, même en cas d'erreur.
    with closing(sqlite3.connect("file:bookworld_final.db?mode=ro", uri=True)) as connexion:
        # Chaque ligne du résultat donne accès aux valeurs par nom de colonne.
        connexion.row_factory = sqlite3.Row

        # Ajouter le nom du pays aux totaux déjà calculés dans la base.
        lignes = connexion.execute("""
            SELECT s.country_code, c.country_name, s.total_orders,
                   s.total_quantity, s.total_revenue_gbp, s.total_revenue_eur
            FROM sales_by_country AS s
            JOIN countries AS c ON c.country_code = s.country_code
            ORDER BY s.country_code
        """).fetchall()                                                          #Récupère toutes les lignes du résultat de la requête SQL.

    # Transformer chaque ligne SQLite en dictionnaire Python.
    donnees = [dict(ligne) for ligne in lignes]

    # Renvoyer la liste en JSON. Flask renvoie le statut HTTP 200 par défaut.
    return jsonify(donnees)


# Démarrer Flask quand on lance directement api.py depuis PowerShell.
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)