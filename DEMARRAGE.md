# Démarrage sous Windows

Ce dossier est un kit de départ. Le script de vérification est exécutable. Le moteur, les cinq modèles et le tableau de bord sont à construire par Codex selon AGENTS.md. Aucun dépôt distant n'est configuré dans l'archive.

## 1. Préparer le poste une seule fois

Installer les éléments manquants. Utiliser Python 3.12 64 bits, Git pour Windows, GitHub CLI et l'application Codex ou son extension dans VS Code. Un compte GitHub est nécessaire pour les envois. VS Code avec son extension Python est pratique pour inspecter les fichiers. Jupyter, Anaconda, Docker, GPU et clé API FRED sont facultatifs. Ne pas installer les bibliothèques Python globalement.

- Python sous Windows : https://www.python.org/downloads/windows/ — avec Python Install Manager, exécuter `py install 3.12` si nécessaire.
- Git : https://git-scm.com/download/win
- GitHub CLI : https://cli.github.com/
- VS Code : https://code.visualstudio.com/
- Codex : https://developers.openai.com/codex/

Si WinGet est disponible, les deux commandes suivantes installent Git et GitHub CLI. Ne lancer que les commandes utiles.

~~~powershell
winget install --id Git.Git --exact --source winget
winget install --id GitHub.cli --exact --source winget
~~~

Rouvrir PowerShell. Vérifier les versions.

~~~powershell
py -3.12 --version
git --version
gh --version
~~~

Si le lanceur py est absent mais que python --version affiche bien Python 3.12, remplacer py -3.12 par python. Si l'installation de XGBoost réussit mais que son import mentionne une DLL Visual C++ manquante, vérifier le redistribuable Microsoft Visual C++ x64.

## 2. Ouvrir le bon dossier

Extraire l'archive, puis ouvrir le dossier sp500-volatility-risk contenant AGENTS.md dans VS Code ou Codex. Utiliser le terminal PowerShell de ce dossier. Ne pas extraire dans un autre dépôt Git. Copier le fichier SP500(1).csv dans data/raw/ et renommer la copie SP500.csv. Vérifier les extensions dans l'Explorateur pour éviter SP500.csv.csv.

~~~powershell
Get-Location
Get-ChildItem -Force
Test-Path .\data\raw\SP500.csv
py -3.12 scripts/check_data.py
~~~

Le dernier contrôle fonctionne sans dépendances. Les 95 lignes vides de l'instantané fourni sont exclues avant les rendements. Le contrôle doit retrouver 2 496 prix et 2 495 rendements. Le fichier du 1er décembre 2026 est un instantané de près de dix ans. Un téléchargement ultérieur de FRED peut donner des chiffres différents. Si la dernière date change, conserver les deux fichiers localement et renseigner celui utilisé.

## 3. Installer l'environnement isolé

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import numpy, pandas, scipy, statsmodels, arch, sklearn, xgboost, plotly, streamlit, pytest; print('Imports OK')"
.\.venv\Scripts\python.exe -m ruff --version
~~~

Les commandes appellent directement Python du projet, sans modifier la politique PowerShell. Dans VS Code, choisir Python: Select Interpreter puis .venv. requirements.txt liste les dépendances directes. Demander à Codex de figer les versions uniquement après un test concluant dans l'environnement propre.

| Outil | Fonction |
|---|---|
| pandas, numpy | Série de cours, rendements, variables et fenêtres |
| scipy, statsmodels | Quantiles, couverture de la VaR, tests statistiques |
| arch | GARCH(1,1) et prévisions multi-horizon |
| scikit-learn, xgboost | Modèles ML, validation temporelle et erreurs |
| plotly, streamlit | Graphiques et application locale |
| pytest, ruff | Tests, détection d'erreurs simples et formatage |

## 4. Relier une seule fois le projet à GitHub

Se connecter dans le navigateur, vérifier le compte actif, puis configurer Git pour utiliser la connexion GitHub CLI. Ne jamais coller mot de passe, token ou clé dans le prompt.

~~~powershell
gh auth login --hostname github.com --git-protocol https --web
gh auth status
gh auth setup-git
git rev-parse --show-toplevel
~~~

Dans un nouveau dossier, le dernier contrôle doit dire que le dossier n'est pas encore un dépôt. Si un chemin apparaît, ne pas initialiser de dépôt imbriqué. Pour un dépôt déjà existant, utiliser la variante plus bas.

### Option recommandée pour un projet neuf

Le premier bloc prépare un dépôt local. Contrôler le nom et l'adresse de l'auteur avant le premier commit. Pour garder son adresse privée, utiliser l'adresse noreply exacte de GitHub, Settings > Emails.

~~~powershell
git init -b main
git config --get user.name
git config --get user.email
~~~

Si ces valeurs sont absentes ou incorrectes, adapter les deux commandes suivantes avant de les lancer. Elles ne s'appliquent qu'à ce dépôt.

~~~powershell
git config user.name "TON NOM"
git config user.email "TON ADRESSE GITHUB VERIFIEE OU NOREPLY"
~~~

Vérifier que le CSV est ignoré et inspecter la liste des fichiers préparés. Le premier contrôle doit afficher une règle d'exclusion. La liste préparée doit contenir seulement les six fichiers du kit, sans CSV ni environnement.

~~~powershell
git check-ignore -v data/raw/SP500.csv
git add -- .gitignore AGENTS.md DEMARRAGE.md requirements.txt scripts/check_data.py data/raw/.gitkeep
git diff --cached --name-only
git diff --cached --check
~~~

Si la liste est correcte, créer le dépôt privé et la branche de développement. Ces commandes envoient le premier commit sur le compte affiché par gh auth status. Si le nom est déjà pris, arrêter et vérifier le dépôt existant.

~~~powershell
git commit -m "chore: define volatility study and add independent data check"
gh repo create sp500-volatility-risk --private --source=. --remote=origin --push
git remote -v
git switch -c feature/volatility-engine
git branch --show-current
gh repo view --json url,visibility
~~~

### Variante si un dépôt existe déjà

Ne pas exécuter la création précédente. Cloner le dépôt voulu depuis GitHub et ouvrir sa racine. Y intégrer les fichiers du kit en préservant les instructions et exclusions existantes, puis refaire les étapes 2 et 3 dans ce clone. Vérifier git remote -v et git status. Créer la branche avec git switch -c feature/volatility-engine ou basculer dessus si elle existe. Faire contrôler les fichiers par Codex avant le premier envoi. Si le dépôt est public, vérifier également les droits de publication et le contenu du premier commit.

## 5. Donner cette mission à Codex

Ouvrir dans Codex le dossier contenant AGENTS.md, le dossier .git et la copie locale du CSV. Remplacer URL_VERIFIEE par l'URL de git remote get-url origin. Utiliser une session locale ayant accès au dossier et à GitHub. Un agent distant ne verra pas automatiquement le CSV exclu de Git.

~~~text
Lis AGENTS.md intégralement et applique-le. Travaille dans ce dossier avec .venv et data/raw/SP500.csv. Le dépôt GitHub autorisé est URL_VERIFIEE et la branche de travail est feature/volatility-engine. Vérifie le dépôt et la branche avant tout envoi. Je t'autorise à créer les commits et à les pousser sur cette branche après chaque jalon testé. Ne change pas la visibilité et ne fusionne pas dans main.

Commence par exécuter scripts/check_data.py et vérifier l'environnement. Réalise les neuf jalons dans l'ordre, écris les fichiers, exécute les tests et le calcul complet sur mes données. Explique-moi en français les choix, les risques de fuite temporelle et les chiffres obtenus à chaque étape. Continue sans attendre ma validation entre les jalons. En cas d'échec de push, garde les commits locaux et poursuis les travaux indépendants. Termine par une synthèse chiffrée, les limites, les commandes de reproduction et trois puces de CV défendables en entretien.
~~~

Pour apprendre étape par étape, remplacer la phrase sur la poursuite automatique par « Arrête-toi après chaque jalon et attends mon message suivant. »

## 6. Vérifier le résultat

Une fois le moteur construit, depuis le dossier du projet :

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m volatility.run --data data/raw/SP500.csv --mode full
.\.venv\Scripts\python.exe -m streamlit run app.py
~~~

Arrêter Streamlit avec Ctrl+C. Vérifier la branche et les envois.

~~~powershell
git status -sb
git log --oneline -12
git rev-parse HEAD
git ls-remote origin refs/heads/feature/volatility-engine
~~~

Les deux derniers identifiants doivent correspondre. Après revue, ouvrir une pull request de la branche vers main sur GitHub. Garder les commits si l'objectif est de montrer la progression. Ne rendre le dépôt public qu'après vérification de l'historique, des droits et du README.

## 7. Ce que tu dois pouvoir défendre

- À la clôture du vendredi, quelles sont les cinq prochaines séances si le lundi est férié ?
- Pourquoi une observation d'entraînement dont la cible se termine demain est-elle interdite aujourd'hui ?
- Pourquoi distinguer variance quotidienne, volatilité annualisée et risque cumulé ?
- Quel modèle gagne face à GARCH, selon quel critère et avec quelle incertitude ?
- Pourquoi une VaR à 99 % est-elle difficile à valider avec environ 347 périodes non chevauchantes ?
- Les résultats changent-ils entre la période complète, le choc de 2020 et 2022 ?

Indiquer sur le CV les dates réelles du travail. Pour une première version commencée en décembre 2026, préférer « Déc. 2026 – en cours ». N'annoncer un gain qu'en donnant la référence, la métrique et l'échantillon. Décrire le résultat même si GARCH ou EWMA gagne.

## Références de mise en œuvre

- https://fred.stlouisfed.org/series/SP500
- https://docs.python.org/3.12/library/venv.html
- https://cli.github.com/manual/gh_auth_login
- https://cli.github.com/manual/gh_repo_create
- https://arch.readthedocs.io/en/latest/univariate/forecasting.html
- https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html
