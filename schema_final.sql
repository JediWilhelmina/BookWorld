-- v1.1 : la base finale est reconstruite à chaque exécution du pipeline.
-- Elle est entièrement dérivée des sources : supprimer puis recréer les tables
-- évite d'écrire des scripts de migration quand des colonnes sont ajoutées.
-- On supprime d'abord les tables qui pointent vers les autres (clés étrangères).
DROP TABLE IF EXISTS sales_by_country;
DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS countries;

-- Référentiel des pays. Une ligne par code pays.
-- v1.1 : ajout du taux de TVA en %, lu dans le référentiel SQLite.
CREATE TABLE countries (
    country_code TEXT NOT NULL PRIMARY KEY,
    country_name TEXT NOT NULL,
    vat_rate REAL NOT NULL CHECK (vat_rate >= 0)
);

-- v1.1 : table des dates. Une ligne par jour de la période des ventes.
-- gbp_eur_rate : taux BCE du jour, ou dernier taux publié (week-end, jour férié).
-- rate_date : date à laquelle ce taux a réellement été publié (traçabilité).
CREATE TABLE dim_date (
    calendar_date TEXT NOT NULL PRIMARY KEY,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,              -- 1 = lundi ... 7 = dimanche
    is_weekend INTEGER NOT NULL CHECK (is_weekend IN (0, 1)),
    gbp_eur_rate REAL NOT NULL CHECK (gbp_eur_rate > 0),
    rate_date TEXT NOT NULL,
    rate_source TEXT NOT NULL
);

-- Ventes détaillées. Une ligne par commande dans le CSV BookWorld.
-- Les noms et prénoms des clients ne sont toujours pas stockés (RGPD).
CREATE TABLE sales (
    order_id TEXT NOT NULL PRIMARY KEY,
    country_code TEXT NOT NULL,
    order_date TEXT NOT NULL,
    book_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    discount_rate REAL NOT NULL CHECK (discount_rate BETWEEN 0 AND 1),
    unit_price_gbp REAL NOT NULL,
    gbp_eur_rate REAL NOT NULL,                -- v1.1 : taux du jour de la commande
    vat_rate REAL NOT NULL,                    -- v1.1 : TVA du pays, en %
    revenue_gbp REAL NOT NULL,                 -- TTC, même calcul qu'en v1.0
    revenue_ht_gbp REAL NOT NULL,              -- v1.1
    vat_gbp REAL NOT NULL,                     -- v1.1
    revenue_eur REAL NOT NULL,                 -- TTC, désormais au taux historique
    revenue_ht_eur REAL NOT NULL,              -- v1.1
    vat_eur REAL NOT NULL,                     -- v1.1
    FOREIGN KEY (country_code) REFERENCES countries (country_code),
    FOREIGN KEY (order_date) REFERENCES dim_date (calendar_date)
);

-- Synthèse. Une ligne par code pays.
-- Les 5 colonnes de la v1.0 gardent leur nom et leur sens (montants TTC) :
-- l'API reste compatible. Les colonnes HT et TVA sont ajoutées.
CREATE TABLE sales_by_country (
    country_code TEXT NOT NULL PRIMARY KEY,
    total_orders INTEGER NOT NULL,
    total_quantity INTEGER NOT NULL,
    total_revenue_gbp REAL NOT NULL,           -- TTC
    total_revenue_eur REAL NOT NULL,           -- TTC
    total_revenue_ht_gbp REAL NOT NULL,        -- v1.1
    total_vat_gbp REAL NOT NULL,               -- v1.1
    total_revenue_ht_eur REAL NOT NULL,        -- v1.1
    total_vat_eur REAL NOT NULL,               -- v1.1
    FOREIGN KEY (country_code) REFERENCES countries (country_code)
);