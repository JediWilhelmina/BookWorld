-- Requête d'enrichissement : récupérer le nom et le taux de TVA de chaque pays.
-- Tous les pays du référentiel sont conservés pour couvrir les ventes historiques.
-- v1.1 : ajout de vat_rate.
SELECT country_code, country_name, vat_rate, is_active
FROM countries
ORDER BY country_code;

-- Requête avec filtre : récupérer uniquement les canaux actifs.
SELECT channel_code, channel_name
FROM channels
WHERE is_active = 1
ORDER BY channel_code;

-- v1.1 : contrôles sur la base finale (bookworld_final.db).
-- Chaque vente doit trouver le taux de change de sa date : résultat attendu 0.
SELECT COUNT(*) AS ventes_sans_taux
FROM sales AS s
LEFT JOIN dim_date AS d ON d.calendar_date = s.order_date
WHERE d.calendar_date IS NULL;

-- Sur chaque ligne, TTC = HT + TVA au centime près : résultat attendu 0.
SELECT COUNT(*) AS lignes_incoherentes
FROM sales
WHERE ABS(revenue_eur - revenue_ht_eur - vat_eur) > 0.005;