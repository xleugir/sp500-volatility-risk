# Démarrage sous Windows

Ouvre PowerShell à la racine du dépôt, dans le dossier contenant `app.py` et `config.toml`. Il faut Python 3.12. Si l’environnement est déjà prêt, passe directement aux vérifications.

## Installation initiale

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe -m pip check
```

## Vérifier l’installation sans données privées

```powershell
.\.venv\Scripts\python.exe -m volatility.run --mode smoke
.\.venv\Scripts\python.exe -m pytest -q
```

Les résultats de démonstration restent sous `artifacts/smoke/`. Le tableau de bord utilise les calculs sur données réelles.

## Reproduire les résultats

Conserve le fichier [SP500 de FRED](https://fred.stlouisfed.org/series/SP500) dans `data/raw/SP500.csv`. Les deux colonnes attendues sont `observation_date` et `SP500`. Pour une autre extraction, utilise un nouveau nom et adapte `--data`. Les dates et les résultats peuvent changer avec la fenêtre disponible.

```powershell
.\.venv\Scripts\python.exe scripts/check_data.py
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --mode full
```

Le calcul complet réentraîne les modèles. Pour reproduire également l’expérience exploratoire Gamma, ajoute `--gamma` à la commande complète ou exécute ce seul indicateur après un calcul réussi.

## Consulter les résultats existants

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Ouvre [le tableau de bord local](http://127.0.0.1:8501). Pour arrêter le serveur, utilise Ctrl+C dans le terminal. Garde les données et le contenu du dossier `artifacts/` en local.

Le [README](README.md) détaille les hypothèses, les limites et les contrôles de reproduction.
