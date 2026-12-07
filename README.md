# BookWorld

Le pipeline rassemble les ventes, le catalogue, les référentiels SQLite et le taux de change GBP/EUR. Il crée une base SQLite finale et une synthèse des ventes par pays, consultable via une API Flask.

## Prérequis et installation

Le projet nécessite d'avoir installer python et les librairies suivantes : pandas, requests, beautifulsoup4 et flask ainsi qu'une connexion internet pour récupérer le catalogue et le taux GBP vers EUR.

Si besoin, installer les librairies manquantes via le terminal powershell avec la commande suivante dans le dossier du projet :

```powershell
python -m pip install pandas requests beautifulsoup4 flask
```

## Lancer le projet sous Windows

Depuis le dossier du projet, exécuter les commandes suivantes dans PowerShell
avec l'interpréteur Python utilisé pour le projet.

```powershell
python .\pipeline.py
python .\api.py
```

## Tester l'API en local et documentation des endpoints

| Requête | Résultat attendu | Ce que le test vérifie |
|---|---|---|
| `GET /health` | `200` et `{"status":"ok"}` | Le serveur Flask répond. |
| `GET /sales-by-country` | `401` et un message d’erreur | La route refuse une requête sans clé. |
| `GET /sales-by-country?key=mauvaise-cle` | `401` et un message d’erreur | La route refuse une clé incorrecte. |
| `GET /sales-by-country?key=test-final-bookworld` | `200` et 8 pays dans le JSON | La clé de démonstration donne accès à la synthèse. |

L'API est accessible sur `http://127.0.0.1:5000`.
La valeur `test-final-bookworld` est une clé fictive de démonstration.

## Fichiers du projet
CSV des ventes et bookworld_reference.db => Fichiers sources à placer dans le dossier du projet avant de lancer le pipelin
pipeline.py => Extrait les données, calcule les ventes par pays et alimente la base de données finale
queries.sql et schema_final.sql => Requêtes SQL d'extraction et instructions de création de tables
bookworld_final.db => Base de données comportant plusieurs tables, généré par le pipeline et lue par l'API