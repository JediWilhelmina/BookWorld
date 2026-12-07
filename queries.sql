-- Requête d'enrichissement : récupérer le nom associé à chaque code pays.
-- Tous les pays du référentiel sont conservés pour couvrir les ventes historiques.
SELECT country_code, country_name, is_active
FROM countries
ORDER BY country_code;

-- Requête avec filtre : récupérer uniquement les canaux actifs.
SELECT channel_code, channel_name
FROM channels
WHERE is_active = 1
ORDER BY channel_code;