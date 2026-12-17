# BookWorld

Le pipeline rassemble les ventes, le catalogue, les référentiels SQLite et le taux de change GBP/EUR. Il crée une base SQLite finale et une synthèse des ventes par pays, consultable via une API Flask.

## Prérequis et installation

Les commandes `python` du README supposent que Python est reconnu dans PowerShell. Avec Anaconda, utiliser le terminal **Anaconda PowerShell Prompt** (menu Démarrer). Vérification :

```powershell
python --version
```

Le projet nécessite d'avoir installé python 3.13 avec les bibliothèques suivantes : pandas, requests, beautifulsoup4 et flask. 

Il faut également avoir une connexion internet pour récupérer le catalogue et le taux GBP vers EUR.

Accès à GitHub via une clé SSH associée à son compte ou alternative HTTPS (voir plus bas)

## Récupérer le projet avec une clé SSH
Étape 0 : Si vous avez un compte GitHub passez à l'étape 1 sinon créez votre compte GitHub sur https://github.com/

Une des méthodes d'authentification sur GitHub passe par une clé SSH. Elle sert à prouver son identité à GitHub sans utiliser de mot de passe. 

Elle se compose de deux fichiers : une clé privée, qui ne se partage jamais, et une clé publique (`.pub`), que l'on donne à GitHub.

**Étape 1 : vérifier si une clé SSH existe déjà :**
```powershell
Get-ChildItem $HOME\.ssh
```
Si un fichier id_ed25519.pub (ou un autre fichier id_….pub) s'affiche, une clé existe déjà : passez à l'étape 3. Sinon, passez à l'étape 2.

**Étape 2 : Créer une clé SSH**
```powershell
ssh-keygen -t ed25519 -C "votre-email@exemple.com"
```
Appuyez sur Entrée pour accepter l'emplacement proposé.

**Étape 3 : ajouter une clé publique à GitHub**
```powershell
Get-Content $HOME\.ssh\id_ed25519.pub | Set-Clipboard
```
Sur GitHub : Settings > SSH and GPG keys > New SSH key, puis collez votre clé

**Étape 4 : tester la connexion**
```powershell
ssh -T git@github.com
```
Attendu : `Hi <votre-identifiant>! You've successfully authenticated...`

**Étape 5 : cloner le projet**
```powershell
git clone git@github.com:JediWilhelmina/BookWorld.git
cd BookWorld
```

**Alternative sans clé SSH**

Le projet peut aussi être cloné par le protocole HTTPS, sans configurer de clé car le dépôt est public et donc il n'est pas nécessaire de s'identifier

```powershell
git clone https://github.com/JediWilhelmina/BookWorld.git
cd BookWorld
```

## Ajouter les fichiers sources 
Le projet utilise deux fichiers sources : 
- base_de_données_bookworld.csv 
- bookworld_reference.db 

Ces deux fichiers sources doivent être placés dans le dossier du projet.

Même si les données sont fictives, une bonne pratique consiste à ne pas publier de données personnelles comme les noms et prénoms. Les fichiers sources ne sont donc pas présents sur GitHub, pour être conforme à la RGPD.

## Installer les dépendances

Depuis le dossier du projet, dans Anaconda PowerShell Prompt :

```powershell
python -m pip install -r requirements.txt
```

Attendu : les 4 bibliothèques (pandas, requests, beautifulsoup4, flask) sont installées, ou `Requirement already satisfied` si elles l'étaient déjà.

## Exécuter le pipeline sous un environnement Windows

Depuis le dossier du projet, dans PowerShell :

```Anaconda PowerShell Prompt
python .\pipeline.py
```

Le pipeline reconstruit `bookworld_final.db` à chaque exécution. Il récupère les taux GBP → EUR publiés par la BCE sur la période des ventes, crée la table des dates `dim_date` (le dernier taux publié est repris les week-ends et jours fériés) et calcule pour chaque vente les montants TTC, HT et TVA en £ et en €. Les prix du catalogue sont considérés comme TTC.

Résultat attendu en fin d'exécution (contrôles de cohérence) :

```
Erreurs de clés étrangères : 0
Ventes sans taux de change : 0
Lignes où TTC ≠ HT + TVA : 0
```

## Lancer l'API

La clé de l'API n'est pas écrite dans le code : elle est lue dans la variable d'environnement `BOOKWORLD_API_KEY`. Dans PowerShell :

```Anaconda PowerShell Prompt
$env:BOOKWORLD_API_KEY = "test-final-bookworld"
python .\api.py
```

La valeur `test-final-bookworld` est une clé fictive de démonstration. Sans cette variable, l'API refuse de démarrer. L'API occupe ce terminal : ouvrez-en un second pour les tests.

## Utiliser l'authentification par token

La clé se transmet dans l'en-tête HTTP `X-API-Key`. Une clé passée dans l'URL est refusée.

```powershell
Invoke-RestMethod http://127.0.0.1:5000/sales-by-country -Headers @{"X-API-Key"="test-final-bookworld"}
```

## Tester l'API en local et documentation des endpoints

| Requête | Résultat attendu | Ce que le test vérifie |
|---|---|---|
| `GET /health` | `200` et `{"status":"ok","database":"ok"}` | Le serveur répond et la base est lisible (`503` sinon). |
| `GET /sales-by-country` sans en-tête | `401` | Refus sans clé. |
| `GET /sales-by-country` avec `X-API-Key: mauvaise-cle` | `401` | Refus d'une clé incorrecte. |
| `GET /sales-by-country?key=test-final-bookworld` | `401` | La clé dans l'URL n'est plus acceptée. |
| `GET /sales-by-country` avec `X-API-Key: test-final-bookworld` | `200` et 8 pays | La clé donne accès à la synthèse. |

Champs renvoyés : `country_code`, `country_name`, `total_orders`, `total_quantity`, `total_revenue_gbp`, `total_revenue_eur` (TTC), `vat_rate`, `total_revenue_ht_gbp`, `total_vat_gbp`, `total_revenue_ht_eur`, `total_vat_eur`.

### Lancer les tests

L'API doit tourner dans un premier terminal (voir « Lancer l'API »). Dans un **second terminal PowerShell** (l'invite commence par `PS`) :

```powershell
# 1. Santé de l'API : attendu status ok, database ok
Invoke-RestMethod http://127.0.0.1:5000/health

# 2. Sans clé : attendu 401
try { Invoke-RestMethod http://127.0.0.1:5000/sales-by-country } catch { $_.Exception.Response.StatusCode.value__ }

# 3. Mauvaise clé : attendu 401
try { Invoke-RestMethod http://127.0.0.1:5000/sales-by-country -Headers @{"X-API-Key"="mauvaise-cle"} } catch { $_.Exception.Response.StatusCode.value__ }

# 4. Clé dans l'URL : attendu 401
try { Invoke-RestMethod "http://127.0.0.1:5000/sales-by-country?key=test-final-bookworld" } catch { $_.Exception.Response.StatusCode.value__ }

# 5. Bonne clé dans l'en-tête : attendu 8 pays sous format tableau
Invoke-RestMethod http://127.0.0.1:5000/sales-by-country -Headers @{"X-API-Key"="test-final-bookworld"} | Format-Table country_code, total_revenue_eur, total_revenue_ht_eur, total_vat_eur
```

`try { … } catch { … }` affiche seulement le code d'erreur HTTP (401) au lieu d'un long message rouge.

## Fichiers du projet

Fichiers sources (non publiés sur GitHub, à placer dans le dossier du projet avant de lancer le pipeline) :
- `base_de_données_bookworld.csv` : les ventes BookWorld (contient des noms et prénoms des clients).
- `bookworld_reference.db` : référentiel SQLite des pays (avec le taux de TVA) et des canaux de vente.

Fichiers du projet :
- `pipeline.py` : extrait les ventes, les référentiels, le catalogue et les taux BCE, calcule les montants TTC, HT et TVA, puis alimente la base finale (ETL).
- `api.py` : API Flask qui expose la synthèse des ventes par pays, protégée par la clé `X-API-Key`.
- `schema_final.sql` : création des tables de la base finale (`countries`, `dim_date`, `sales`, `sales_by_country`).
- `queries.sql` : requêtes d'extraction sur le référentiel et requêtes de contrôle de la base finale.
- `requirements.txt` : bibliothèques Python et leurs versions.
- `Bookworld.ipynb` : exploration des données, contrôles et tests (sorties effacées).
- `star_schema.png` et `schema` : schéma en étoile de la base finale (image et fichier XML de sql.toad.cz).

Fichier généré (non publié) :
- `bookworld_final.db` : base finale créée par `pipeline.py` et lue par `api.py`.

## Versions

- **v1.0** : pipeline, base finale, API avec la clé dans l'URL, conversion GBP → EUR au taux du jour d'exécution.
- **v1.1** : conversion au taux BCE du jour de chaque commande (table `dim_date`), montants TTC, HT et TVA en £ et en €, base reconstruite à chaque exécution, contrôles de cohérence en fin de pipeline.
- **v1.2** : clé transmise dans l'en-tête `X-API-Key` et lue depuis la variable d'environnement `BOOKWORLD_API_KEY`, `/health` qui vérifie que la base est lisible.

## Limites

- Le référentiel donne les taux de TVA normaux. Les livres bénéficient souvent d'un taux réduit (par exemple 5,5 % en France). Les montants HT et TVA sont donc des estimations.
- Les Pays-Bas sont absents du référentiel : leur nom et leur TVA (21 %) sont ajoutés dans `pipeline.py`, en attendant la mise à jour du référentiel.
- Le prix des livres est celui du catalogue le jour de l'exécution, pas le prix payé par le client en 2025.
- L'API tourne en local avec le serveur de développement de Flask, et une seule clé donne accès aux données. Un déploiement en production demanderait un vrai serveur et une clé par utilisateur.