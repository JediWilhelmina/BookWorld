#Importer les librairies nécessaires
import sqlite3                    #pour interagir avec la base SQLite
from contextlib import closing    #pour fermer automatiquement la connexion à la base SQLite
import pandas as pd               #pour lire le CSV des ventes et manipuler les DataFrames
import requests                   #pour interroger l'API Frankfurter et récupérer le catalogue de livres
from bs4 import BeautifulSoup     #pour parser le HTML du catalogue de livres

def extraire_ventes():
    """Lire le CSV des ventes et renvoyer un DataFrame."""
    fichier_csv = "base_de_données_bookworld.csv"

    try:
        ventes = pd.read_csv(fichier_csv)
    
    #Gestion des erreurs de lecture du CSV pour fournir un message clair à l'utilisateur.
    except FileNotFoundError as erreur:
        raise FileNotFoundError(
            f"Le fichier '{fichier_csv}' est introuvable. "
            "Lance le script depuis le dossier qui contient le CSV."
        ) from erreur

    return ventes

def extraire_referentiels():
    """Charger les pays et les canaux actifs depuis SQLite."""
    try:
        # closing ferme la connexion à la fin du bloc, même en cas d'erreur.
        with closing(sqlite3.connect(
            "file:bookworld_reference.db?mode=ro", uri=True
        )) as connexion:
            pays = pd.read_sql_query("""
                SELECT country_code, country_name, is_active
                FROM countries
                ORDER BY country_code
            """, connexion)

            canaux_actifs = pd.read_sql_query("""
                SELECT channel_code, channel_name
                FROM channels
                WHERE is_active = 1
                ORDER BY channel_code
            """, connexion)

    # Gestion des erreurs SQLite et Pandas pour fournir un message clair à l'utilisateur.
    except (sqlite3.Error, pd.errors.DatabaseError) as erreur:
        raise RuntimeError(
            f"Impossible de lire le référentiel SQLite : {erreur}"
        ) from erreur

    return pays, canaux_actifs


def extraire_catalogue():
    """Extraire du site internet les titres et les prix en GBP de la première page."""
    try:
        reponse = requests.get("https://books.toscrape.com/", timeout=15)
        reponse.raise_for_status()
    except requests.exceptions.RequestException as erreur:
        raise RuntimeError(f"Impossible de charger le catalogue : {erreur}") from erreur

    soup = BeautifulSoup(reponse.content, "html.parser")
    fiches_livres = soup.select("article.product_pod")

    # Vérification qu'au moins une fiche de livre a été trouvée.
    if not fiches_livres:
        raise ValueError("Aucune fiche de livre trouvée dans le catalogue.")

    # Extraire le titre et le prix de chaque livre et les stocker dans une liste de dictionnaires.
    livres = []
    for fiche in fiches_livres:
        titre = fiche.select_one("h3 a")["title"].strip()
        prix_texte = fiche.select_one(".price_color").get_text(strip=True)
        prix_gbp = float(prix_texte.replace("£", ""))

        livres.append({"book_name": titre, "unit_price_gbp": prix_gbp})

    return pd.DataFrame(livres)

def recuperer_taux_change():
    """Récupérer depuis l'API Grankfurter le taux GBP → EUR et sa date de publication."""
    try:
        reponse = requests.get(
            "https://api.frankfurter.dev/v2/rates",
            params={"base": "GBP", "quotes": "EUR"},
            timeout=15,
        )
        reponse.raise_for_status()
        donnees = reponse.json()
    
    #Gestion des erreurs de requête HTTP pour fournir un message clair à l'utilisateur.
    except requests.exceptions.RequestException as erreur:
        raise RuntimeError(
            f"Impossible de récupérer le taux auprès de Frankfurter : {erreur}"
        ) from erreur

    # Vérifier que la liste contient un taux avant d'accéder à [0].
    if not donnees:
        raise ValueError("Frankfurter n'a renvoyé aucun taux GBP → EUR.")

    return donnees[0]["rate"], donnees[0]["date"]

def charger_pays(pays):
    """Insérer les pays du référentiel dans la base finale."""
    pays_finaux = pays[["country_code", "country_name"]].copy()

    # Ajouter NL si le référentiel source ne contient pas ce code.
    if "NL" not in pays_finaux["country_code"].values:
        pays_finaux.loc[len(pays_finaux)] = ["NL", "Netherlands"]

    lignes = list(pays_finaux.itertuples(index=False, name=None))

    with closing(sqlite3.connect("bookworld_final.db")) as connexion:
        with connexion:
            connexion.executemany("""
                INSERT INTO countries (country_code, country_name)
                VALUES (?, ?)
                ON CONFLICT(country_code) DO UPDATE
                SET country_name = excluded.country_name
            """, lignes)

        nombre_pays = connexion.execute("SELECT COUNT(*) FROM countries").fetchone()[0]

    print(f"Pays dans la base finale : {nombre_pays}")

def charger_ventes(ventes, catalogue, taux_gbp_eur):
    """Calculer les montants et charger les ventes dans SQLite."""
    ventes_finales = ventes.merge(
        catalogue,
        on="book_name",
        how="left",
        validate="many_to_one",
    )

    if ventes_finales["unit_price_gbp"].isna().any():
        raise ValueError("Au moins une vente n'a pas de prix catalogue.")

    ventes_finales["revenue_gbp"] = (
        ventes_finales["unit_price_gbp"]
        * ventes_finales["quantity"]
        * (1 - ventes_finales["discount_rate"])
    ).round(2)

    ventes_finales["revenue_eur"] = (
        ventes_finales["revenue_gbp"] * taux_gbp_eur
    ).round(2)

    # Insérer uniquement les colonnes prévues dans schema_final.sql.
    colonnes = [
        "order_id", "country_code", "order_date", "book_name", "quantity",
        "discount_rate", "unit_price_gbp", "revenue_gbp", "revenue_eur",
    ]
    lignes = list(ventes_finales[colonnes].itertuples(index=False, name=None))

    with closing(sqlite3.connect("bookworld_final.db")) as connexion:
        # Activer le contrôle des codes pays pour cette connexion.
        connexion.execute("PRAGMA foreign_keys = ON")

        with connexion:
            connexion.executemany("""
                INSERT INTO sales (
                    order_id, country_code, order_date, book_name, quantity,
                    discount_rate, unit_price_gbp, revenue_gbp, revenue_eur
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(order_id) DO UPDATE SET
                    country_code = excluded.country_code,
                    order_date = excluded.order_date,
                    book_name = excluded.book_name,
                    quantity = excluded.quantity,
                    discount_rate = excluded.discount_rate,
                    unit_price_gbp = excluded.unit_price_gbp,
                    revenue_gbp = excluded.revenue_gbp,
                    revenue_eur = excluded.revenue_eur
            """, lignes)

        nombre_ventes, total_exemplaires = connexion.execute(
            "SELECT COUNT(*), SUM(quantity) FROM sales"
        ).fetchone()

    print(f"Ventes dans la base finale : {nombre_ventes}")
    print(f"Exemplaires dans la base finale : {total_exemplaires}")

def charger_synthese_pays():
    """Calculer et enregistrer les totaux de ventes par pays."""
    with closing(sqlite3.connect("bookworld_final.db")) as connexion:
        connexion.execute("PRAGMA foreign_keys = ON")

        with connexion:
            connexion.execute("""
                INSERT INTO sales_by_country (
                    country_code,
                    total_orders,
                    total_quantity,
                    total_revenue_gbp,
                    total_revenue_eur
                )
                SELECT
                    country_code,
                    COUNT(DISTINCT order_id),
                    SUM(quantity),
                    ROUND(SUM(revenue_gbp), 2),
                    ROUND(SUM(revenue_eur), 2)
                FROM sales
                GROUP BY country_code
                ON CONFLICT(country_code) DO UPDATE SET
                    total_orders = excluded.total_orders,
                    total_quantity = excluded.total_quantity,
                    total_revenue_gbp = excluded.total_revenue_gbp,
                    total_revenue_eur = excluded.total_revenue_eur
            """)

        nombre_pays, commandes, exemplaires = connexion.execute("""
            SELECT COUNT(*), SUM(total_orders), SUM(total_quantity)
            FROM sales_by_country
        """).fetchone()

    print(f"Pays avec des ventes : {nombre_pays}")
    print(f"Commandes dans la synthèse : {commandes}")
    print(f"Exemplaires dans la synthèse : {exemplaires}")

def main():
    """Lancer l'extraction des ventes."""
    ventes = extraire_ventes()

    print(f"Lignes de vente chargées : {len(ventes)}")
    print(f"Colonnes chargées : {len(ventes.columns)}")
    
    pays, canaux_actifs = extraire_referentiels()
    print(f"Pays chargés : {len(pays)}")
    print(f"Canaux actifs chargés : {len(canaux_actifs)}")

    catalogue = extraire_catalogue()
    print(f"Livres récupérés dans le catalogue : {len(catalogue)}")

    taux_gbp_eur, date_taux = recuperer_taux_change()
    print(f"1 GBP = {taux_gbp_eur} EUR")
    print(f"Date du taux : {date_taux}")

    creer_base_finale()
    charger_pays(pays)
    charger_ventes(ventes, catalogue, taux_gbp_eur)
    charger_synthese_pays()


def creer_base_finale():
    """Créer les tables de la base finale à partir du fichier SQL."""
    with open("schema_final.sql", encoding="utf-8-sig") as fichier:
        schema_sql = fichier.read()

    with closing(sqlite3.connect("bookworld_final.db")) as connexion:
        connexion.executescript(schema_sql)

        # Vérifier les tables créées dans la base finale.
        tables = connexion.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """).fetchall()

    print("Tables de la base finale :", ", ".join(nom for (nom,) in tables))

if __name__ == "__main__":
    main()
    