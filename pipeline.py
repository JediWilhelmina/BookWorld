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
            #V1.1 on lit aussi la colonne vat_rate pour calculer le HT et la TVA
            pays = pd.read_sql_query(""" 
                SELECT country_code, country_name, vat_rate, is_active --ajout de la colonne vat_rate pour récupérer le taux de TVA  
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

# replacement de la fonction recuperer_taux_change() par les 3 fonctions suivantes pour récupérer les taux historiques GBP → EUR sur la période des ventes.
def calculer_periode(ventes):
    """v1.1 : période couverte par les ventes, en mois complets."""
    dates = pd.to_datetime(ventes["order_date"], format="%Y-%m-%d")
    # Du premier jour du premier mois au dernier jour du dernier mois.
    date_debut = dates.min().replace(day=1).strftime("%Y-%m-%d")
    date_fin = (dates.max() + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d")
    return date_debut, date_fin


def recuperer_taux_historiques(date_debut, date_fin):
    """v1.1 : récupérer les taux GBP → EUR publiés par la BCE sur la période.

    Remplace recuperer_taux_change (v1.0), qui ne donnait que le taux du jour
    d'exécution. On interroge la source BCE de Frankfurter : ce sont des taux
    de référence officiels qui ne changent plus, donc les montants en euros
    sont reproductibles d'une exécution à l'autre.
    """
    try:
        reponse = requests.get(
            "https://api.frankfurter.dev/v2/providers/ecb/rates",
            params={"from": date_debut, "to": date_fin, "base": "GBP", "quotes": "EUR"},
            timeout=15,
        )
        reponse.raise_for_status()
        donnees = reponse.json()

    # Gestion des erreurs de requête HTTP pour fournir un message clair à l'utilisateur.
    except requests.exceptions.RequestException as erreur:
        raise RuntimeError(
            f"Impossible de récupérer les taux historiques auprès de Frankfurter : {erreur}"
        ) from erreur

    taux = pd.DataFrame(donnees)
    if taux.empty:
        raise ValueError("Frankfurter n'a renvoyé aucun taux historique GBP → EUR.")

    # Une ligne par jour de publication : date réelle de publication et taux.
    taux = taux.loc[taux["quote"] == "EUR", ["date", "rate"]]
    return taux.rename(columns={"date": "rate_date", "rate": "gbp_eur_rate"})


def construire_dim_date(taux, date_debut, date_fin):
    """v1.1 : construire la table dimensionnelledes dates, avec un taux pour chaque jour.

    La BCE ne publie pas le week-end ni les jours fériés. Pour ces jours,
    on reprend le dernier taux publié (merge_asof, direction "backward"),
    et rate_date garde la date de publication réelle (traçabilité).
    """
    calendrier = pd.DataFrame({"date": pd.date_range(date_debut, date_fin, freq="D")})

    taux = taux.assign(date_publication=pd.to_datetime(taux["rate_date"]))
    taux = taux.sort_values("date_publication")

    dim_date = pd.merge_asof(
        calendrier, taux,
        left_on="date", right_on="date_publication",
        direction="backward",
    )

    # Contrôle : chaque jour doit avoir un taux.
    if dim_date["gbp_eur_rate"].isna().any():
        raise ValueError("Au moins un jour de la période n'a pas de taux de change.")

    # Attributs de calendrier, utiles pour analyser les ventes par mois ou trimestre.
    dim_date["calendar_date"] = dim_date["date"].dt.strftime("%Y-%m-%d")
    dim_date["year"] = dim_date["date"].dt.year
    dim_date["quarter"] = dim_date["date"].dt.quarter
    dim_date["month"] = dim_date["date"].dt.month
    dim_date["day_of_week"] = dim_date["date"].dt.dayofweek + 1   # 1 = lundi
    dim_date["is_weekend"] = (dim_date["date"].dt.dayofweek >= 5).astype(int)
    dim_date["rate_source"] = "ECB"

    return dim_date[[
        "calendar_date", "year", "quarter", "month", "day_of_week",
        "is_weekend", "gbp_eur_rate", "rate_date", "rate_source",
    ]]

def charger_pays(pays):
    """Insérer les pays du référentiel dans la base finale et les renvoyer."""
    # v1.1 : on garde aussi le taux de TVA.
    pays_finaux = pays[["country_code", "country_name", "vat_rate"]].copy()

    # Ajouter NL si le référentiel source ne contient pas ce code.
    # v1.1 : TVA à 21 % (taux normal néerlandais), ajoutée ici comme le nom du pays.
    # À retirer quand NL sera ajouté au référentiel par son propriétaire.
    if "NL" not in pays_finaux["country_code"].values:
        pays_finaux.loc[len(pays_finaux)] = ["NL", "Netherlands", 21.0]

    lignes = list(pays_finaux.itertuples(index=False, name=None))

    with closing(sqlite3.connect("bookworld_final.db")) as connexion:
        with connexion:
            connexion.executemany("""
                INSERT INTO countries (country_code, country_name, vat_rate)
                VALUES (?, ?, ?)
            """, lignes)

        nombre_pays = connexion.execute("SELECT COUNT(*) FROM countries").fetchone()[0]

    print(f"Pays dans la base finale : {nombre_pays}")

    # v1.1 : on renvoie les pays pour rattacher la TVA à chaque vente.
    return pays_finaux

def charger_dim_date(dim_date):
    """v1.1 : insérer la table des dates dans la base finale."""
    lignes = list(dim_date.itertuples(index=False, name=None))

    with closing(sqlite3.connect("bookworld_final.db")) as connexion:
        with connexion:
            connexion.executemany("""
                INSERT INTO dim_date (
                    calendar_date, year, quarter, month, day_of_week,
                    is_weekend, gbp_eur_rate, rate_date, rate_source
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, lignes)

        nombre_jours = connexion.execute("SELECT COUNT(*) FROM dim_date").fetchone()[0]

    print(f"Jours dans la table des dates : {nombre_jours}")
    
def charger_ventes(ventes, catalogue, dim_date, pays_finaux):
    """Calculer les montants TTC, HT et TVA en £ et en €, puis charger les ventes."""
    ventes_finales = ventes.merge(
        catalogue,
        on="book_name",
        how="left",
        validate="many_to_one",
    )

    if ventes_finales["unit_price_gbp"].isna().any():
        raise ValueError("Au moins une vente n'a pas de prix catalogue.")

    # v1.1 : rattacher à chaque vente le taux de change du jour de sa commande.
    ventes_finales = ventes_finales.merge(
        dim_date[["calendar_date", "gbp_eur_rate"]],
        left_on="order_date",
        right_on="calendar_date",
        how="left",
        validate="many_to_one",
    )
    if ventes_finales["gbp_eur_rate"].isna().any():
        raise ValueError("Au moins une vente n'a pas de taux de change pour sa date.")

    # v1.1 : rattacher le taux de TVA du pays de la vente.
    ventes_finales = ventes_finales.merge(
        pays_finaux[["country_code", "vat_rate"]],
        on="country_code",
        how="left",
        validate="many_to_one",
    )
    if ventes_finales["vat_rate"].isna().any():
        raise ValueError("Au moins une vente n'a pas de taux de TVA pour son pays.")

    # Montant payé par le client, remise déduite : TTC, même calcul qu'en v1.0.
    ventes_finales["revenue_gbp"] = (
        ventes_finales["unit_price_gbp"]
        * ventes_finales["quantity"]
        * (1 - ventes_finales["discount_rate"])
    ).round(2)

    # v1.1 : les prix du catalogue sont TTC, donc HT = TTC / (1 + TVA).
    ventes_finales["revenue_ht_gbp"] = (
        ventes_finales["revenue_gbp"] / (1 + ventes_finales["vat_rate"] / 100)
    ).round(2)
    # TVA = TTC - HT : garantit TTC = HT + TVA au centime près.
    ventes_finales["vat_gbp"] = (
        ventes_finales["revenue_gbp"] - ventes_finales["revenue_ht_gbp"]
    ).round(2)

    # v1.1 : conversion au taux du jour de la commande (et non plus au taux du jour d'exécution).
    ventes_finales["revenue_eur"] = (
        ventes_finales["revenue_gbp"] * ventes_finales["gbp_eur_rate"]
    ).round(2)
    ventes_finales["revenue_ht_eur"] = (
        ventes_finales["revenue_ht_gbp"] * ventes_finales["gbp_eur_rate"]
    ).round(2)
    ventes_finales["vat_eur"] = (
        ventes_finales["revenue_eur"] - ventes_finales["revenue_ht_eur"]
    ).round(2)

    # Insérer uniquement les colonnes prévues dans schema_final.sql.
    # Les noms et prénoms ne font toujours pas partie de la liste (RGPD).
    colonnes = [
        "order_id", "country_code", "order_date", "book_name", "quantity",
        "discount_rate", "unit_price_gbp", "gbp_eur_rate", "vat_rate",
        "revenue_gbp", "revenue_ht_gbp", "vat_gbp",
        "revenue_eur", "revenue_ht_eur", "vat_eur",
    ]
    lignes = list(ventes_finales[colonnes].itertuples(index=False, name=None))

    with closing(sqlite3.connect("bookworld_final.db")) as connexion:
        # Activer le contrôle des clés étrangères (pays et date) pour cette connexion.
        connexion.execute("PRAGMA foreign_keys = ON")

        with connexion:
            connexion.executemany(f"""
                INSERT INTO sales ({", ".join(colonnes)})
                VALUES ({", ".join("?" for _ in colonnes)})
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
            # v1.1 : on ajoute les totaux HT et TVA. Les 5 premières colonnes
            # gardent leur nom et leur sens (TTC) : l'API reste compatible.
            connexion.execute("""
                INSERT INTO sales_by_country (
                    country_code, total_orders, total_quantity,
                    total_revenue_gbp, total_revenue_eur,
                    total_revenue_ht_gbp, total_vat_gbp,
                    total_revenue_ht_eur, total_vat_eur
                )
                SELECT
                    country_code,
                    COUNT(DISTINCT order_id),
                    SUM(quantity),
                    ROUND(SUM(revenue_gbp), 2),
                    ROUND(SUM(revenue_eur), 2),
                    ROUND(SUM(revenue_ht_gbp), 2),
                    ROUND(SUM(vat_gbp), 2),
                    ROUND(SUM(revenue_ht_eur), 2),
                    ROUND(SUM(vat_eur), 2)
                FROM sales
                GROUP BY country_code
            """)

        nombre_pays, commandes, exemplaires = connexion.execute("""
            SELECT COUNT(*), SUM(total_orders), SUM(total_quantity)
            FROM sales_by_country
        """).fetchone()

    print(f"Pays avec des ventes : {nombre_pays}")
    print(f"Commandes dans la synthèse : {commandes}")
    print(f"Exemplaires dans la synthèse : {exemplaires}")

def controler_base_finale():
    """v1.1 : contrôles de cohérence après chargement (résultats attendus : 0)."""
    with closing(sqlite3.connect("file:bookworld_final.db?mode=ro", uri=True)) as connexion:
        erreurs_cles = len(connexion.execute("PRAGMA foreign_key_check").fetchall())
        ventes_sans_taux = connexion.execute("""
            SELECT COUNT(*) FROM sales AS s
            LEFT JOIN dim_date AS d ON d.calendar_date = s.order_date
            WHERE d.calendar_date IS NULL
        """).fetchone()[0]
        lignes_incoherentes = connexion.execute("""
            SELECT COUNT(*) FROM sales
            WHERE ABS(revenue_eur - revenue_ht_eur - vat_eur) > 0.005
        """).fetchone()[0]

    print(f"Erreurs de clés étrangères : {erreurs_cles}")
    print(f"Ventes sans taux de change : {ventes_sans_taux}")
    print(f"Lignes où TTC ≠ HT + TVA : {lignes_incoherentes}")

def main():
    """Lancer le pipeline complet : extraction, base finale, chargement, contrôles."""
    ventes = extraire_ventes()
    print(f"Lignes de vente chargées : {len(ventes)}")
    print(f"Colonnes chargées : {len(ventes.columns)}")

    pays, canaux_actifs = extraire_referentiels()
    print(f"Pays chargés : {len(pays)}")
    print(f"Canaux actifs chargés : {len(canaux_actifs)}")

    catalogue = extraire_catalogue()
    print(f"Livres récupérés dans le catalogue : {len(catalogue)}")

    # v1.1 : un taux par jour de la période des ventes, au lieu d'un taux unique
    # pris le jour de l'exécution (fonction recuperer_taux_change de la v1.0).
    date_debut, date_fin = calculer_periode(ventes)
    print(f"Période des ventes : {date_debut} → {date_fin}")
    taux = recuperer_taux_historiques(date_debut, date_fin)
    print(f"Taux BCE publiés récupérés : {len(taux)}")
    dim_date = construire_dim_date(taux, date_debut, date_fin)

    # Ordre de chargement : les tables référencées par une clé étrangère d'abord.
    creer_base_finale()
    pays_finaux = charger_pays(pays)
    charger_dim_date(dim_date)
    charger_ventes(ventes, catalogue, dim_date, pays_finaux)
    charger_synthese_pays()
    controler_base_finale()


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
    