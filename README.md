# Futsal Manager 2027 — FM2027V2

Jeu de gestion de club de futsal en Python + PySide6. Interface 100 % Qt,
sauvegardes SQLite locales (aucun serveur, aucun compte).

## Lancer le jeu

```text
LANCER.bat
```

`LANCER.bat` installe les dépendances si besoin (`PySide6`) puis lance
`pythonw main.py` : **aucune console** ne reste ouverte. Pour voir les messages
techniques, lancer à la place :

```text
python main.py
```

Prérequis : Python 3.10+ et PySide6 6.7+ (`requirements.txt`).

## Où sont mes données

| Élément | Emplacement |
| --- | --- |
| Sauvegardes | `data/saves/*.db` |
| Carrière active | `data/active_save.txt` |
| Options du jeu | `data/game_options.json` |
| Largeurs de colonnes | `data/roster_columns.json` |
| Journal d'erreurs | `data/error.log` |
| Dernier crash Python | `data/fault.log` |
| Trace UI (diagnostic) | `data/ui_trace.log` — **désactivée par défaut** |

- `data/error.log` doit rester **vide**. S'il contient une trace, c'est un bug :
  la joindre au rapport.
- La trace UI s'active uniquement pour un diagnostic :
  `set FM2027_TRACE=1` (Windows) avant de lancer. Elle est plafonnée à 2 Mo.

## Architecture

| Fichier | Rôle |
| --- | --- |
| `main.py` | Point d'entrée minimal → `app.main()` |
| `app.py` | Fenêtre principale, pages, vues et orchestration (module central) |
| `ui_components.py` | Composants Qt réutilisables (dialogue de club, plateau tactique, maillots…) |
| `logo_data.py` | Logo officiel et ressources vectorielles |
| `help_content.py` | Contenu de l'aide interactive |
| `db.py` | Schéma SQLite, migrations idempotentes, `init_db()` |
| `match_engine.py` | Simulation des matchs IA |
| `match_pitch2d.py` | Rendu 2D du match live |
| `squad_engine.py` | Effectifs IA, effectif minimum, fin de saison |
| `loan_engine.py` | Prêts, temps de jeu et retours |
| `ai_clubs.py`, `ai_finance.py`, `ai_scouting.py` | Comportements des clubs IA |
| `club_profiles.py` | Profils et identités des clubs |
| `wage_budget.py` | Masse salariale et budget |
| `game_utils.py` | Dates, notes, formats monétaires |
| `legacy_import.py` | Import d'anciennes sauvegardes SQL |

Les sauvegardes sont écrites **en continu** dans la base de la carrière ; le
bouton de sauvegarde crée un point de reprise compacté.

## Immersion (match day)

- **Avant-match** : arrivée au gymnase, affluence estimée, ambiance du vestiaire,
  forme de l'adversaire et enjeu du board, puis vérification du cinq et causerie.
- **Direct** : bandeau de commentaire live + onglet COMMENTAIRE, sons de salle
  synthétisés (sifflet, buzzer, but, arrêt, foule) et bouton **SON : ON/MUET**.
- **Après-match** : scène de vestiaire (héros, gardien, capitaine), puis
  conférence de presse en deux questions (réaction au résultat, mot aux supporters).
- **PREMIERS PAS** : guide des 3 premiers jours (cinq, causerie, premier match,
  mercato), affiché une fois et accessible depuis la Direction sportive.
- **Signaler un bug** : bouton dans les options, crée un ZIP avec logs, version
  et copie optionnelle de la sauvegarde active.
- Les sons sont générés dans `data/audio` ; `FM2027_NO_AUDIO=1` les coupe.

## Terrain 3D OpenGL du direct

- **Vue 3D QOpenGLWidget** : salle de futsal en perspective avec terrain 40×20,
  lignes et zones, buts et filets, panneaux LED, gradins avec allées, foule
  détaillée, drapeaux et bannières de club, bancs avec remplaçants et entraîneur,
  éclairage et ambiance.
- **Joueurs articulés low-poly** : maillots galbés aux couleurs des clubs (et des
  kits), bande de poitrine, shorts, manches et avant-bras, jambes avec genoux,
  chaussettes, crampons, têtes avec chevelure et carnations variées ; gardiens
  dorés avec gants ; course, frappe, célébration et plongeon du gardien animés.
- **Public lié à l'affluence attendue** : la densité de spectateurs visibles
  suit le remplissage annoncé avant-match (salle presque vide ou comble), avec
  ~200 silhouettes assises ou debout (ultras), tailles, tenues, peaux et
  coiffures variées ; les supporters lèvent les bras et des confettis tombent
  pendant la célébration d'un but.
- **Salle du club hôte (notre arène ou celle de l'adversaire)** : le rendu 3D
  prend l'identité de la salle où se joue le match — à domicile notre arène
  (`arena_name`, couleurs, `arena_level`, `lighting_level`, loge VIP, écran
  vidéo, nos équipements) et à l'extérieur celle du club adverse (profil estimé
  et couleurs du club hôte). Coque diamantée lumineuse autour des tribunes,
  enseigne du nom de la salle et écusson sur la façade, écrans latéraux
  `INITIALES • DIRECT` si vidéo, loge VIP dorée, éclairage renforcé, sièges et
  drapeaux aux couleurs de la salle, bannière HUD avec écusson, niveau `NIV. x/8`,
  note en étoiles et affluence.
- **Sponsors dans la salle** : panneaux LED et bannières murales aux couleurs
  des marques (contrat signé + partenaires du club et de l'adversaire), textes
  projetés dans la perspective de la scène, ruban `PARTENAIRES` dans le HUD.
- **Arbitres et parquet** : deux arbitres en noir et jaune suivent le ballon le
  long des lignes de touche ; parquet à lames nuancées, emblème central peint
  aux couleurs du club, éclairage avec reflets et ombres portées.
- **Trois caméras** : `TACTIQUE` (vue haute), `BORD DE SALLE` (immersion) et
  `DERRIÈRE LE BUT`, avec bascule dans l'en-tête du terrain. Les transitions
  sont interpolées en douceur et la caméra suit légèrement le ballon.
- **Arène enrichie** : pool de lumière sur le parquet, arcs de corner réalistes,
  tribune côté caméra, murs d'enceinte, coins sombres, ruban de club, drapeaux.
- **Repère du porteur** : le nom du joueur au ballon ou de l'acteur de l'action
  s'affiche au-dessus de son numéro.
- **Coup d'envoi immédiat** : dès le lancement, le terrain passe en direct avec
  les joueurs déployés dans leur camp (plus de message d'attente pendant les
  20 premières secondes).
- **But : temps bloqué et rond central** : chaque but gèle chrono et simulation
  pendant la célébration (reprise automatique ou clic sur le bouton pause) ;
  l'équipe qui encaisse revient au rond central pour la remise en jeu.
- **Actions plus fluides** : passes dosées selon la distance et en avance sur un
  receveur lancé, frappes avec élan du tireur, plongeon du gardien sur la
  trajectoire puis déviation vers un partenaire, duel de récupération où le
  récupérateur sprinte sur le ballon.
- **Barre de match lisible** : commandes sur deux rangées compactes (flux +
  vitesse, puis coach), sélecteur Texte/2D/3D et caméra déplacés dans l'en-tête
  du terrain ; aucun texte tronqué en 1360×900 comme en 1600×1000.
- **HUD 3D** : phase de construction, action en cours, popup de but, remise en
  jeu, pause, salle/affluence et partenaires restent lisibles par-dessus la
  scène ; lecture seule stricte de `match_state`.
- **Tableau de bord de match** : ligne d'ambiance (salle, affluence attendue en
  spectateurs et %, jauge de dynamique, partenaires), plan tactique live
  (système, pressing, rythme), barres comparées (tirs, tirs cadrés, passes
  réussies, interceptions) et compteurs compacts (corners, possession, fautes,
  cartons) ; repère `PAUSE • temps arrêté` sur le terrain.
- **Choix Texte / 2D / 3D** : dans **Options → Apparence → Affichage du match**
  et via le sélecteur rapide du centre de match. Le mode **Texte uniquement**
  masque le terrain et laisse toute la place au fil, commentaire et statistiques.
- **Repli automatique 2D** : si OpenGL est indisponible, échoue ou en mode hors
  écran, la vue bascule silencieusement sur le terrain 2D avec un repère discret.
- Performances : scène statique en cache (~42 000 à 50 000 sommets selon
  l'affluence, ~0,05 s de construction), maillage dynamique léger (~9 200
  sommets, ~8 ms/frame) pour rester fluide à 60 fps.

## Terrain 2D du direct

- Boucle de rendu **~60 fps** avec pas physique temporel : les joueurs courent,
  accélèrent, freinent et changent de direction sans téléportation.
- Positionnement vivant : bloc qui glisse avec le ballon, pressing selon la
  tactique, courses de soutien, gardien qui suit le ballon, écartement des pions.
- Le terrain suit réellement le texte : passeur → receveur, tireur, gardien qui
  arrête, fautif, corner, buteur et célébration.
- Passes en avance sur le receveur, ballon qui s'élève et retombe, plongeon du
  gardien et déviation, duel de récupération, remise en jeu au rond central.
- **Phases de construction** lisibles : construction basse, construction,
  progression, dernier tiers, transition, phase arrêtée, coup d'envoi, bloc défensif.
- **Ambiance** : salle, affluence attendue et partenaires affichés sur le
  terrain ; repère `PAUSE` quand le direct est arrêté.
- Les **systèmes** (2-2, 3-1, 4-0, 1-2-1, 1-1-2), la largeur, l'axe de jeu, le
  bloc, le pressing, le tempo et la mentalité modifient réellement les placements
  et la circulation du ballon.
- Les **attributs des joueurs** comptent dans le 2D : vitesse, accélération,
  passe, dribble, placement et traits cachés influencent courses et choix de passe.
- Un **changement de système** ne téléporte pas les joueurs : ils courent vers
  leur nouveau slot. Les consignes de coach s'appliquent immédiatement.
- Le ballon a une **hauteur** (frappes, corners, passes) avec ombre décalée.
- **1× = temps réel strict** (20 s réelles par tranche de 20 s simulées, match
  complet en ~40 min) ; 2× à 8× accélèrent jusqu'au mode express pour les tests
  et les matchs rapides.
- Horloge **fluide** entre les ticks du moteur ; les évènements et le score
  restent décidés par le moteur, le rendu est strictement en lecture seule.
- Entre deux actions, une circulation de balle visuelle garde le match vivant.
- Les niveaux et potentiels sont affichés par des **étoiles vectorielles**
  (demi-étoiles réelles), jamais par des caractères `★`/`☆`/`½`.

## Scouting, étoiles et attributs cachés

- Le **niveau** et le **potentiel** ne s'affichent plus en chiffres : uniquement
  en étoiles (demi-étoiles incluses).
- Les **attributs cachés** (sang-froid, régularité, matchs à enjeu, activité,
  agressivité, leadership, professionnalisme, fragilité, polyvalence) pèsent
  sur le moteur : conversion, fautes, fatigue, blessures, forme et grands matchs.
- Les **recruteurs** estiment le niveau et le potentiel avec une erreur qui
  dépend de leur niveau, du nombre de rapports et de la connaissance du joueur.
  Un faible recruteur peut surestimer ou sous-estimer un joueur.
- Les fiches affichent des **statistiques détaillées** : tirs, tirs cadrés,
  passes réussies, tacles, interceptions, fautes, minutes, arrêts, clean sheets,
  pourcentages et note moyenne.

## Interface, logos et vue 3D

- **Blasons de clubs uniques** : chaque club reçoit un emblème vectoriel distinct
  (ballon, étoile, tour, éclair, couronne, montagne, aile ou losange), des
  étoiles d'honneur, un motif de fond et un anneau métallique, en plus de ses
  couleurs et initiales.
- **Vues Infrastructure enrichies** (100 % QPainter vectoriel, aucune image
  externe) :
  - **INTÉRIEUR (vue de dessus)** : parquet de futsal à lames nuancées, emblème
    central, tracés réglementaires, buts avec filets, tribunes à gradins avec
    sièges, escaliers, vomitoires et spectateurs détaillés, loge VIP dorée
    intégrée, tableau d'affichage (affluence + taux de remplissage), tunnel et
    éclairage réactif au niveau de `lighting_level`.
  - **EXTÉRIEUR (illustration architecturale 3/4, jour / crépuscule)** :
    arène emblématique à coque diamantée lumineuse aux couleurs du club (toit
    annulaire, verrière de tribune, enseigne « ARENA », écusson, entrée vitrée
    et auvent, écran géant si construit), skyline urbaine, collines, nuages,
    soleil/lune et faisceaux de recherche ; autour : terrain d'entraînement
    éclairé, pôle médical, académie, labo vidéo, restaurant avec terrasse et
    food truck, pôle bénévoles, kiosques bar / boutique / VIP, fan zone,
    parking à voitures, parvis pavé avec écusson incrusté, guirlandes de
    fanions, confettis, halos au sol des lampadaires, foule de supporters, bus
    et voitures sur la route. Chaque bâtiment ou équipement n'apparaît que
    s'il est construit (sinon emplacement pointillé « à construire ») et réagit
    à son niveau, à l'éclairage (`lighting_level`) et à l'affluence.
  - **VUE 3D (vraie caméra perspective)** : bol de tribunes continu ceinturant
    le terrain (côtés, fond et coins parfaitement raccordés en perspective),
    gradins, escaliers et foule dense liée au remplissage, charpente et
    projecteurs avec halos/faisceaux, loge VIP dorée, écran géant suspendu
    lisible, panneaux LED périphériques en perspective aux couleurs du club,
    bancs de touche avec remplaçants, parquet, tracés, buts avec filets et
    joueurs ; HUD sobre et chips des services construits.
- **Direction sportive — miniature du complexe et note en étoiles** : dans le
  bandeau CLIMAT DU CLUB, un cartouche coloré (miniature vectorielle agrandie
  148×85, liseré à la couleur du statut) affiche une vue vivante du complexe
  (arène diamantée, terrain, bâtiments construits, éclairage jour/nuit, foule
  liée à l'affluence) et une note en étoiles à remplissage partiel (0,5 à 5)
  avec statut (EXCEPTIONNEL, TRÈS BON, SOLIDE, CORRECT, À DÉVELOPPER) et rappel
  `Tribunes x/8 • n/7 équip.`. La carte est cliquable et ouvre directement la
  page Infrastructure.
- Les icônes de navigation, de pages et de gestion restent dessinées en
  vectoriel (aucune dépendance à une police d'icônes externe).

## Immersion totale (fenêtre, listes, logos, couleurs)

- **Fenêtre sans cadre Windows** : la barre de titre et les bordures natives
  disparaissent au profit de contrôles vectoriels flottants (réduire /
  agrandir / fermer), d'un glisser-déposer par l'en-tête ou l'accueil, d'un
  double-clic pour agrandir et de 8 poignées de redimensionnement.
- **Listes déroulantes maison** (`GameComboBox`) : popup arrondi sans cadre ni
  ombre Windows, fond et survol cohérents, molette neutralisée pour éviter de
  changer une tactique par accident en faisant défiler la page.
- **Dialogues sans cadre** : tous les dialogues du jeu sont déplaçables en
  glissant leur contenu non interactif ; le nuancier intègre désormais teinte,
  saturation et lumière (plus de sélecteur de couleur Windows).
- **Blasons encore plus distincts** : 16 emblèmes, 8 motifs de fond, 4 cadres,
  4 médaillons, 4 accents, rubans et silhouettes variées ; les clubs par défaut
  « shield » reçoivent aussi des formes rondes, losanges ou modernes.
- **Menus et boutons** : contrôles de fenêtre dessinés au trait, états hover /
  pressed cohérents et repères colorés discrets.

## Ergonomie, menus et affichage multi-résolutions

- **Menu latéral fluide** : les entrées défilent dans une zone dédiée (molette
  adoucie) sans jamais se comprimer ; l'entrée active est automatiquement
  ramenée dans la zone visible. États hover, pressed, checked et disabled
  homogènes, icônes vectorielles calibrées (28 px), badge de page actif sobre.
- **Chrome compact et homogène** : en-tête club 88 px, bandeau de page 50 px,
  marges et espacements resserrés, sous-titres de page sur une ligne ; le même
  rythme visuel s'applique à toutes les pages.
- **Dimensionnement par affichage** : en **1600×900**, les 14 pages tiennent
  sans défilement vertical ni horizontal et sans texte tronqué ; en
  **1360×768**, le défilement reste propre et fluide avec le menu latéral
  accessible par molette. Paliers KPI (Infrastructure, Effectif, Finances)
  recalibrés pour éviter toute coupure de libellé ou de montant.
- **Onglets responsifs** : `ResponsiveTabWidget` n'impose plus la hauteur des
  onglets cachés ; la hauteur de défilement est recalculée à chaque changement
  d'onglet (Finances, Transferts, Compétitions, Entraînement, etc.).
- **Fluidité 3D** : cache de couleurs par maillage et sérialisation binaire
  `array('f')` (environ 25 % plus rapide pour la construction du maillage
  dynamique) ; le rendu reste à ~6 ms/frame pour la scène animée.

## Démarrage, création de club et sons du match

- **Ouverture immersive** : logo du studio puis image d'introduction avec
  légendes, compteur, barre de progression dorée, balayage lumineux et aide
  « CLIQUEZ / ESPACE POUR PASSER ». Échap passe directement au menu.
- **Écran d'accueil vivant** : fond de salle en perspective, projecteurs,
  poussières lumineuses, fiche de carrière, dernier bilan et bandeau de
  promesses (5v5 temps réel, mercato vivant, campus, sauvegarde automatique).
- **Création de club** : étapes lisibles, aperçu en direct avec projecteurs et
  foule stylisée, objectif du board adapté à la division et à la difficulté,
  inversion des couleurs et bouton **IDENTITÉ ALÉATOIRE**.
- **Sons du match** : ambiance des supporters en boucle pendant la rencontre,
  son de but (corne + explosion de la salle), applaudissements, sifflet,
  buzzer, tirs et arrêts. Tous les WAV sont synthétisés localement dans
  `data/audio`, sans asset externe.
- **Réglages dans Options → AUDIO** : interrupteur général, volume 0–100 %,
  activation séparée des supporters, du son de but et des effets, boutons
  d'écoute, et bouton **SON : ON/MUET** toujours synchronisé dans le match.
  `FM2027_NO_AUDIO=1` ou le mode hors écran coupent tout.

## Entraînement : simple, visuel et cohérent

- **Calendrier compact** : 14 cases lisibles avec un atelier coloré, l'intensité
  en barre, les matchs et un bandeau de charge sur la quinzaine. Les journées
  libres ne répètent plus « Aucune séance ».
- **Aperçu du jour** : activité, qualité estimée, fatigue et risque sont
  affichés avant de programmer, avec la mention du niveau du centre.
- **Centre d'entraînement visible** : niveau /8, qualité des séances et vitesse
  de base sont rappelés dans l'en-tête et sur les onglets INDIVIDUEL et
  PROGRESSION.
- **Temps pour évoluer** : chaque joueur affiche une estimation réaliste
  (`≈ X sem. pour +1 pt`, `≈ X mois pour +1 niveau`) calculée avec les mêmes
  facteurs que le moteur : âge, marge avant potentiel, moral, temps de jeu,
  centre de formation, préparateur, focus individuel et séances programmées.
- **Plafond respecté** : un joueur proche de son potentiel affiche « plafond
  atteint » et ne promet plus de progression artificielle.
- **Interface homogène** : feuille de style dédoublonnée, états hover/focus/
  pressed cohérents, transitions de page adoucies et colonnes du mercato
  lisibles même avec un ancien en-tête mémorisé.

## Tests

```text
python tests\run_tests.py            # suite complète (112 suites)
python tests\run_tests.py finances   # sous-ensemble par nom
python tests\global_smoke.py fresh   # parcours complet, univers neuf
python tests\global_smoke.py save    # idem sur une copie de sauvegarde
```

Les tests s'exécutent hors écran (`QT_QPA_PLATFORM=offscreen`), sur des bases
temporaires : ils ne touchent jamais aux sauvegardes réelles. En fin de suite :
`RESULT : ALL OK` et `data/error.log` à 0 octet.

## Bêta — checklist avant envoi

1. `python tests\run_tests.py` → **ALL OK**, `data/error.log` vide.
2. Lancer une carrière neuve : création du club, premier match, sauvegarde,
   rechargement.
3. Vérifier l'affichage en 1280×720, 1366×768 et 1920×1080.
4. En cas de bug, transmettre : action effectuée, capture, `data/error.log`
   et éventuellement `data/fault.log`. Ne jamais envoyer `data/saves/` sans
   accord (données de carrière).

## Nettoyage / archives

- `code_backups/` : copies horodatées du code (12 dernières) et archives de
  nettoyage (modules legacy, anciennes sauvegardes de test, anciens logs).
- `data/captures/` : captures d'écran d'audit (hors données de jeu).
