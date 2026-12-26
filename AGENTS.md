# Financial Volatility Forecasting & Market Risk Engine

## Mandat

Construis un projet Python de portfolio quantitatif, exécutable localement sous Windows et testable sous Linux. Travaille directement dans le dépôt. Utilise le français pour expliquer les décisions à l'étudiant et l'anglais pour le code, les commits, le tableau de bord et le README. Livre du code exécuté, des tests, une analyse et les commandes de reproduction. Garde des fonctions courtes, annotées et documentées. Évite les architectures et dépendances superflues.

Question primaire fixée avant la comparaison : sur les mêmes prévisions glissantes à cinq séances, Random Forest ou XGBoost obtiennent-ils un QLIKE moyen inférieur à GARCH(1,1) ? Comparer aussi à HV20 et EWMA. Une absence de gain est un résultat valide. Ne jamais ajuster la méthode pour obtenir un chiffre de CV.

## Mode de travail et Git

1. Lire ce fichier, inspecter le dossier, git status, la racine Git, la branche et git remote -v. Utiliser uniquement le dépôt désigné par l'utilisateur. Conserver les changements existants. Vérifier l'interpréteur .venv et la disponibilité des dépendances. Utiliser les chemins relatifs et pathlib.
2. Travailler dans l'ordre des jalons ci-dessous. Avant chaque jalon, expliquer en quelques phrases la notion, sa formule si utile et le piège principal. Après, montrer le résultat mesuré, une commande pour le reproduire et une question d'entretien avec réponse. Continuer jusqu'au bout sauf si l'utilisateur demande un arrêt pédagogique.
3. Quand l'utilisateur autorise les envois, faire un vrai commit par jalon validé sur la branche de travail autorisée, puis git push -u origin HEAD au premier envoi et git push ensuite. Vérifier le SHA distant de la branche avec git ls-remote et le comparer à HEAD. Indiquer séparément commit local et push confirmé. Si GitHub est inaccessible, continuer en local, conserver les commits et expliquer le blocage. Sans dépôt cible vérifié, aucun envoi. Ne jamais forcer un push, réécrire l'historique, antidater, modifier la visibilité, fusionner dans main ou supprimer des changements utilisateur.
4. Avant chaque commit, exécuter les contrôles pertinents, puis la suite de tests existante et le lint. Corriger les échecs. Ajouter les fichiers explicitement, examiner git diff --cached --stat et git diff --cached --check. Vérifier les fichiers suivis et les exclusions. Aucune clé, donnée source, série de cours, prédiction quotidienne, cache, environnement ou modèle binaire dans Git. Publier uniquement du code, des tests synthétiques, des graphiques et résultats agrégés autorisés. Éviter les sorties de notebooks contenant des données. Ne jamais demander de secret dans le chat.
5. Conserver un court journal des décisions et des mesures dans docs/experiment.md. Ne prétendre avoir effectué aucune opération non vérifiée.

## Contrat scientifique

### Données et diagnostics

- Source locale immuable data/raw/SP500.csv téléchargée sur https://fred.stlouisfed.org/series/SP500, S&P Dow Jones Indices LLC via FRED. Indice de prix sans dividendes. Indiquer source, plage, empreinte SHA-256 et date de téléchargement si connue. FRED propose une fenêtre glissante. Ne jamais écraser l'instantané. Permettre un autre chemin explicite via --data. Pas de connexion nécessaire pour le calcul.
- Colonnes observation_date et SP500. Convertir les dates, contrôler tri, unicité et valeurs finies strictement positives. Documenter les jours sans valeur (vide ou point), les exclure avant les rendements, inspecter les trous suspects. Aucune interpolation, aucun remplissage par le cours précédent, aucun retrait automatique des extrêmes. Signaler les différences avec l'instantané de référence sans imposer ses comptes à un nouveau CSV.
- Le script scripts/check_data.py est un contrôle indépendant en bibliothèque standard. Ne pas l'importer dans le moteur ni coder ses résultats en dur. Sur l'instantané fourni, 2 591 lignes, dont 95 sans cours, 2 496 clôtures du 2016-12-27 au 2026-12-01 et 2 495 rendements.
- Calculer r_t = ln(P_t / P_{t-1}) en décimales. Décrire les rendements, asymétrie, excès de kurtosis et extrêmes. Effectuer ADF et KPSS sur log-prix et rendements, préciser hypothèse nulle, tendance ou constante, choix des retards, avertissements et limites. ACF et Ljung-Box sur r, |r| et r² aux retards 5, 10 et 20. Expliquer le regroupement de la volatilité. Séparer exploration sur le développement et graphiques rétrospectifs sur la période complète. Ne pas utiliser les diagnostics sur le test pour régler les modèles.

### Prévision après la clôture t

- Prévoir la moyenne quotidienne des carrés des cinq prochains rendements, proxy de la variance réalisée sous l'hypothèse de moyenne nulle. Cible v_t = (r²_{t+1} + ... + r²_{t+5}) / 5. Avec pandas : r.pow(2).rolling(5, min_periods=5).mean().shift(-5). Stocker date d'origine, début et fin de cible. Les cinq dernières origines n'ont pas de cible complète. Les exclure des scores en conservant les variables pour la dernière prévision disponible.
- Montrer la volatilité annualisée en % par 100 * sqrt(252 * v_t). L'écart-type cumulé sur cinq séances pour le risque est sqrt(5 * v_hat_t) en décimales sous hypothèses explicites. Garder les trois unités distinctes. Les clôtures seules donnent une mesure bruitée de la volatilité.
- Variables disponibles au plus tard à la clôture t : r_t, |r_t|, r_t², partie négative du rendement, retards de 1, 2, 5, 10, 20 séances de r, |r| et r². Sur 5, 10, 20 et 60 séances jusqu'à t inclus, moyenne des r², moyenne des |r|, somme des rendements et volatilité baissière. Définir les formules et l'échauffement. Aucun décalage négatif dans X. Ne pas utiliser le niveau de l'indice, les dates de crise a posteriori ou la cible comme variables. Imputation ou mise à l'échelle éventuelle apprise sur l'entraînement seul.

### Validation chronologique

- Réserver les origines à partir du 2020-01-02 pour une évaluation séquentielle hors échantillon, jusqu'à la dernière cible complète. Les années 2020 et 2022 sont ainsi réellement évaluées. Pour le développement, utiliser l'historique précédent et trois fenêtres de validation successives en 2019 avec entraînement croissant. Toutes les cibles de développement doivent finir avant 2020. Montrer les dates exactes et les effectifs. Aucun mélange aléatoire.
- Au premier jour observé de chaque mois de test, réestimer les paramètres sur fenêtre croissante. En ML, inclure uniquement les origines s dont la dernière séance cible s+5 est déjà observée à la date de réestimation t. Vérifier explicitement max(label_end_train) <= t. Même purge pour chaque pli de validation. Un écart de cinq observations dans TimeSeriesSplit est une option conservatrice, contrôler quand même les dates. À chaque clôture du mois, actualiser les variables et les états de volatilité avec les rendements observés. Conserver les paramètres jusqu'au prochain réajustement. Les nouvelles observations de test peuvent entrer dans les entraînements ultérieurs une fois disponibles. Aucun nouveau choix de paramètres sur le test.
- Utiliser des grilles modestes et annoncées avant test, par exemple 4 configurations par modèle ML. RF : 300 arbres, profondeur 4 ou 8, min_samples_leaf 5 ou 20. XGB : 200 arbres, learning_rate 0.03, profondeur 2 ou 3, min_child_weight 5 ou 15, objective reg:squarederror. Graine 42, CPU, nombre de threads limité. Sélection sur QLIKE de validation. Enregistrer grilles, plis, paramètres retenus, durée, graine et versions. Rappeler la faible taille de l'échantillon de validation. Aucun early stopping sur le test.

### Cinq modèles sur la même échelle

1. HV20 : moyenne des 20 derniers r², t inclus, sans recentrage.
2. EWMA : lambda 0.94 fixé, initialiser avec les 20 premiers carrés moyens, puis h_{t+1} = 0.94 h_t + 0.06 r_t². La prévision de variance quotidienne est constante aux horizons 1 à 5 sous ce modèle.
3. GARCH(1,1) : arch, moyenne nulle, innovations normales, ajustement sur 100*r. Calculer à chaque origine la moyenne des cinq variances prévues aux horizons 1 à 5, puis diviser par 10 000. Entre réestimations, filtrer les nouveaux rendements à paramètres fixés sans données futures. Tester la récurrence contre arch.forecast ou la méthode forecast du résultat ajusté. Vérifier convergence, positivité et persistance. Journaliser les échecs et les reprises, sans remplacement silencieux par une autre méthode.
4. RandomForestRegressor et 5. XGBRegressor : même X et cible de variance pour les deux. Assurer la positivité des prévisions, documenter toute correction et son effectif. Utiliser un plancher de 1e-12 en variance décimale pour les divisions et logarithmes. Contrôler les valeurs non finies.

### Scores et stress

- Aligner les cinq modèles sur exactement les mêmes dates. Vérifier et publier le nombre d'origines prévues, absentes et communes, avec les raisons. Ne jamais supprimer discrètement les jours difficiles. Sur le fichier initial, si couverture complète, attendre 1 733 origines du 2020-01-02 au 2026-11-23. Contrôle HV20 indépendant sur toutes ces dates : MAE 6.419217, RMSE 10.778553, QLIKE 0.546037 à 1e-6 près.
- Critère principal QLIKE = moyenne de u - log(u) - 1, avec u = max(v_t, 1e-12) / max(v_hat_t, 1e-12). MAE et RMSE sur volatilités annualisées, en points de pourcentage. Plus petit est meilleur. Gain relatif en % = 100 * (score_reference - score_modele) / score_reference si le dénominateur est positif. Distinguer les références HV20 et GARCH.
- Comparer le QLIKE apparié de chaque ML à GARCH avec intervalle à 95 % par bootstrap circulaire de blocs de 20 séances, graine fixe et 2 000 réplications. Rééchantillonner les écarts de pertes par blocs consécutifs, jamais les modèles séparément. Vérifier la sensibilité aux blocs de 5 et 60. Les fenêtres de cinq jours se chevauchent. Intervalles descriptifs, ne pas annoncer un gain robuste si l'incertitude est grande. Rapporter aussi les scores sur une origine sur cinq.
- Sous-périodes descriptives fixées par date d'origine : 2020-02-19 au 2020-04-30 et année 2022, chacune séparément. Compléter par un régime de stress disponible à t : HV20 au-dessus du quantile 90 % de ses valeurs antérieures, avec au moins 252 observations passées. Donner effectifs, erreurs et sous-estimations par régime. Ne pas confondre sélection rétrospective et détection en temps réel.

### Risque et drawdown

- Pour une exposition longue à l'indice, utiliser la perte logarithmique L_t = -somme(r_{t+1:t+5}). Pour chaque modèle, aux niveaux c = 95 % et 99 %, poser s = sqrt(5 * v_hat_t), z = scipy.stats.norm.ppf(c), VaR = s*z et ES = s*norm.pdf(z)/(1-c). Présenter les pertes en % logarithmiques, convention positive, espérance nulle et approximation normale conditionnelle. Expliquer les limites en cas de queues épaisses et de dépendance.
- Backtest principal sur origines non chevauchantes, de la première origine prévue puis toutes les cinq séances, avant exclusions. Une violation si L > VaR. Rapporter N, nombre attendu et observé, fréquence, intervalle binomial exact et test de couverture de Kupiec avec limites numériques pour zéro ou N violations. Test d'indépendance de Christoffersen si transitions suffisantes, sinon indiquer que le test est peu informatif ou non calculable. Montrer la sensibilité aux quatre autres décalages sans additionner leurs effectifs. Distinguer du suivi quotidien descriptif. À 99 %, très peu de violations attendues, une absence de rejet ne valide pas le modèle.
- Pour l'ES, comparer sur les mêmes violations perte moyenne et ES moyenne prévue, avec effectif et NA si aucune. Ajouter le diagnostic moyen ES - VaR - max(L - VaR, 0)/(1-c), attendu proche de zéro si les deux prévisions sont calibrées. Ne pas présenter ces diagnostics comme un test formel concluant.
- Drawdown_t = P_t / max(P_0 ... P_t) - 1. Donner minimum signé, pic, creux, première récupération ou mention non récupéré à la fin de l'échantillon. Calcul descriptif sur tout l'indice, puis sur la période de test avec sommet réinitialisé. Ce n'est pas le rendement d'une stratégie.

## Livraisons et jalons de commit

Utiliser un paquet Python volatility/ à la racine, tests/, scripts/, docs/, app.py, README.md, .github/workflows/ci.yml, requirements.txt et un verrou de versions généré après installation réussie dans un environnement propre. Ne pas écraser le contrôle indépendant. Centraliser la configuration dans un fichier TOML lu avec tomllib. Conserver artifacts/ local uniquement.

1. feat: validate FRED data and compute log returns — import, contrôles, tests unitaires hors ligne, instructions de départ et CI minimale.
2. feat: diagnose stationarity and volatility clustering — statistiques, graphiques et interprétation.
3. feat: build causal features and five-session targets — variables, cible, calendrier des plis et tests anti-fuite.
4. feat: implement historical EWMA and GARCH forecasts — modèles et vérifications numériques.
5. feat: add walk-forward random forest and XGBoost — validation, réentraînements, prévisions et paramètres figés.
6. feat: evaluate forecasts across stress periods — scores, incertitude, comparaison et tableaux par régime.
7. feat: backtest five-session market risk — VaR, ES, couverture, indépendance et drawdowns.
8. feat: build Streamlit dashboard — graphiques Plotly, filtres, unités et effectifs. Lire les résultats locaux sans réentraîner à chaque interaction. Si absents, afficher la commande pour les créer. Prévision à la dernière clôture clairement datée, séparée des scores. Ne pas déployer sur Internet.
9. docs: publish reproducible findings and limitations — vérifier la reproduction complète, la CI, les résultats et le README. Rédiger docs/interview_fr.md avec trois puces de CV françaises factuelles et dix questions techniques avec réponses. N'indiquer ni durée fictive ni chiffre non mesuré.

### Critères d'acceptation

- Commandes depuis la racine : python -m volatility.run --data data/raw/SP500.csv --mode full, variante --mode smoke sur données synthétiques, python -m pytest -q, python -m ruff check ., python -m ruff format --check . et python -m streamlit run app.py. Documenter les commandes Windows avec .venv. Le mode smoke ne doit jamais alimenter les conclusions réelles.
- Tests sur petites séries calculables à la main : jours sans clôture, dates dupliquées, log-rendements, cible exacte, cinq dernières cibles manquantes, décalages, dates de purge, EWMA, échelle GARCH, QLIKE nul en prévision parfaite, ES >= VaR, zéro violation, drawdown et récupération. Modifier tous les prix après une origine t et vérifier que X_t et les prévisions à t restent identiques. Tester une exécution de bout en bout synthétique sans réseau. GitHub Actions utilise uniquement des données synthétiques. Ne pas dépendre du CSV privé dans la CI.
- Écrire localement les prévisions par origine et modèle, les mesures, les diagnostics de risque et les métadonnées. Générer les tableaux publiables à partir des sorties réelles. Indiquer dans le README les données nécessaires, la méthodologie, les observations disponibles à la clôture, les limites, les résultats par modèle et une réponse nuancée à la question primaire.
- À la fin, fournir les commandes lancées, tests et résultats vérifiés, ce qui reste bloqué, les SHA locaux et distants, et le lien de la branche si confirmé. Distinguer clairement mesures réelles, exemples synthétiques et prévisions non encore évaluables.
