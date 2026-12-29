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

Prérequis : Python 3.10+, PySide6 6.7+, ModernGL 5.10+ et numpy 1.26+
(`requirements.txt`).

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
| `match_pitch3d.py` | Façade du terrain 3D (`MatchPitchView`, overlay HUD) et moteur legacy de repli |
| `match_render/` | Moteur de rendu 3D moderne ModernGL (Phases 3–6) : `frame`, `camera`, `director`, `assets`, `shaders`, `characters`, `humanoid`, `humanoid_anim`, `gltf`, `ball_physics`, `replay3d`, `renderer`, `view` |
| `assets/models/humanoid.glb` | Asset glTF binaire du personnage skinné (17 os, 1 808 sommets), régénérable par `export_humanoid_glb()` |
| `ARCHITECTURE_3D.md` | Architecture du moteur 3D, performances et bilan des phases 1 à 6 |
| `squad_engine.py` | Effectifs IA, effectif minimum, fin de saison |
| `loan_engine.py` | Prêts, temps de jeu et retours |
| `ai_clubs.py`, `ai_finance.py`, `ai_scouting.py` | Comportements des clubs IA |
| `club_profiles.py` | Profils et identités des clubs |
| `wage_budget.py` | Masse salariale et budget |
| `agents.py` | Agents de joueurs : profils stables, exigences et relation |
| `academy_plus.py` | Parcours jeunes : plans de progression, tuteurs et narration des promotions |
| `staff_plus.py` | Staff & entraînement : semaines types, charge/alertes joueurs, fiches de rôle |
| `economy_plus.py` | Économie & infrastructures : tableau de bord mensuel, leviers, plan de chantiers |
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
- **Trois caméras** : `TACTIQUE` (vue haute), `TV` (bord de salle façon
  broadcast, panoramique qui accompagne l'action et zoome sous tension) et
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
  scène ; petit tableau d'affichage intégré en haut au centre (écussons des deux
  équipes, score et chrono en direct), fines particules lumineuses dans les
  faisceaux, polices du HUD mises en cache, bandeau d'actions compact pour
  laisser plus de place à la scène ; lecture seule stricte de `match_state`.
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
- Performances : scène statique en cache (~53 000 sommets), maillage
  dynamique interpolé entre les pas de simulation ; qualité adaptative si
  la machine peine (finesse et super-échantillonnage réduits par paliers),
  upload GPU réutilisé, FBO de super-échantillonnage plafonné en VRAM et
  libéré quand la 3D est masquée — fluidité 60 fps préservée sur les machines
  modestes comme sur les grosses configurations.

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
- **Direction sportive — grande tuile du complexe (2 colonnes)** : le bandeau
  d'accueil est partagé en deux colonnes ; à gauche le climat du club (4 jauges
  + forme), en dessous les 4 KPI (budget, points, bilan, effectif), et à droite
  une grande tuile cliquable sur la moitié de la page (miniature vectorielle
  250×140) avec la note en étoiles à remplissage partiel (0,5 à 5), la note
  numérique, une barre de progression, le statut coloré (EXCEPTIONNEL, TRÈS
  BON, SOLIDE, CORRECT, À DÉVELOPPER) et le rappel `Tribunes x/8 • n/7 équip.`.
  Un clic ouvre directement la page Infrastructure ; la page tient sans
  défilement en 1600×900 comme en 1360×900, libellés KPI jamais tronqués.
- Les icônes de navigation, de pages et de gestion restent dessinées en
  vectoriel (aucune dépendance à une police d'icônes externe).

## Rendu immersif, Effectif, Tactiques et optimisation

- **Fond ambiant sur toutes les pages** : dégradé sombre avec halos bleus /
  turquoise / violets, fine trame de terrain en diagonale et vignettage (cache
  pixmap par taille), pages transparentes au-dessus ; cartes, panneaux, KPI et
  en-têtes de page en dégradés plus profonds et bordures rehaussées.
- **Effectif** : puces de poste colorées (Gardien, Défenseur, Ailier, Pivot,
  Universel), fiche express en dégradé avec avatar encadré et barre d'accent,
  barres d'attributs colorées selon la valeur (vert / lime / ambre / rouge),
  tableau en dégradé avec survol et sélection mis en avant.
- **Tactiques** : terrain enrichi (dégradé de pelouse, nappe de lumière
  centrale, bandes de tonte, arcs de surface, arcs de corner, filets et poteaux
  de but), tuiles joueurs avec ombre portée, reflet et halo de note, cartes du
  banc en dégradé avec relief et pastille de note.
- **Optimisation** : cache global des icônes vectorielles (`_make_icon`),
  remplissage groupé du tableau Effectif (`setUpdatesEnabled(False)` +
  `blockSignals`), cache du thème d'arène 3D et des polices du HUD, fond de page
  en pixmap mis en cache, calcul du thème de salle évité hors célébration.

## Fiches joueurs en onglets et audit des transferts (26/12/2026)

- **Fiche joueur en 5 onglets scrollables** : `PROFIL` (identité, niveau /
  potentiel en étoiles, postes, forme récente et compétition), `ATTRIBUTS`
  (attributs + mental caché), `STATISTIQUES` (saison en cours), `CARRIÈRE`
  (totaux, clubs, saisons archivées) et `GESTION` (contrat, salaire, valeur,
  actions : prêter, mettre sur le marché, négocier, licencier). Chaque onglet
  possède son propre ascenseur vertical, aucun débordement horizontal ; la
  fenêtre compacte (1000×760 max, 920×560 minimum) reste lisible en 1360×900.
- **EXTÉRIEUR Infrastructure réagencé** : labels et équipements déplacés pour
  supprimer les chevauchements (pôle bénévoles, pôle médical, terrain
  d'entraînement, parking, académie, labo vidéo, restaurant, food truck, fan
  zone), plinthes/corniches/bandeaux de toiture et fenêtres latérales ajoutés
  aux bâtiments, cheminements entre les bâtiments et le parvis, arbres,
  buissons, lampadaires et foule réajustés. Toujours 100 % QPainter vectoriel.
- **Système de transferts audité et fiabilisé** :
  - contre-offre de vente acceptée par l'acheteur (`buyer_accepted`) : dossier
    réellement actionnable dans la messagerie et les offres, vente finalisée et
    payée au lieu d'un dossier « vendu » fantôme ;
  - achat d'un joueur listé : l'accord vendeur (`seller_accepted`) reste
    confirmable, le salaire annoncé correspond au plancher de la demande du
    joueur, l'indemnité est débitée/créditée puis l'arrivée différée est
    honorée ; les transferts déjà convenus ou pré-signés sont réservés face au
    marché IA-IA ;
  - garde-fous : impossible de signer un joueur libre déjà parti ailleurs, de
    vendre un joueur prêté chez nous, de formuler un pré-contrat sur un joueur
    prêté ou de cumuler plusieurs négociations actives pour le même joueur
    (offre / prêt / pré-contrat) ; offre close automatiquement si l'acheteur ne
    peut plus financer ou si le joueur n'est plus disponible ;
  - ventes hors mercato : affichées « DÉPART PROGRAMMÉ » et actives jusqu'à
    l'ouverture, puis exécutées au bon club avec crédit du budget ;
  - pré-contrats : messages d'offre clos après contre-offre / décision (plus de
    relance fantôme), état pré-contrat nettoyé à chaque changement de club ;
  - prêt sortant : éligibilité revérifiée à la réponse du club (âge, blessure,
    effectif minimum, offre de vente en cours) ;
  - panneau marché : une seule logique d'affichage (prix demandé, salaire
    proposé, pré-contrat) après rafraîchissement / filtre, panneau latéral
    défilable sans débordement ni chevauchement ; joueurs prêtés exclus du
    marché et des listes IA ;
  - cartes d'offres : états lisibles (`ACCORD • À CONFIRMER`, `CONTRE-OFFRE`,
    `DÉPART PROGRAMMÉ`, `OFFRE SPONTANÉE`), boutons d'action cohérents avec
    l'issue réelle du dossier.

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

## Audit final : lisibilité, match compact et fluidité (27/12/2026)

- **Centre de match sans défilement en 900p** : en-tête de match compact (score
  26 pt, badges 66 px conservés, marges/commentaire resserrés) et splitter
  `CompactMatchSplitter` (hauteur idéale bornée à 323 px, minimum respecté) :
  la page tient intégralement en 1600×900 et 1360×900, tout en gardant un
  défilement propre et des panneaux lisibles en 1360×768 et 1280×720.
- **Tuiles tactiques adaptatives** : le nom du joueur (raccourci « P. Nom » puis
  police ajustée) et la ligne `note · forme` s'adaptent à la largeur réelle de
  la tuile — plus d'ellipse « Manolis ... » ou « 17.1 · ... » en 1360×900.
- **Légende des tribunes** : la ligne `TRIBUNES • NIVEAU x/8 • …` réduit sa
  police pour rester entière en 1360×900 (plus de « 5 S… »).
- **KPI Direction sportive** : répartition 5/3/5/3 (budget, points, bilan,
  effectif) et libellés compacts : aucun texte tronqué de 1280×720 à 1920×1080.
- **Moteur de match** : style `Possession` (1,08) + tempo `Patient` (1,03)
  contrôlent réellement le ballon (≥ 52 % contre un profil équilibré), tempo
  `Rapide` plus direct ; audit de réalisme des tactiques 100 % OK.
- **Petits libellés** : bouton d'entraînement « APPLIQUER » avec infobulle,
  en-tête calendrier « CALENDRIER • SAISON », carte académie « Partenariat
  local » — aucune coupure en 1280×720.
- **Audits complémentaires passés** : audit profond (3 changements de club +
  faillite forcée), audit de jeu 6 divisions sur 120 jours, soak entraînement
  60 jours, réalisme tactique (400 matchs par preset), saison complète par
  difficulté (Facile/Normal/Difficile), simulation de carrière 9 saisons depuis
  la Ligue 6, scans connexions SQL (0 fuite), 14 pages et 25 sous-onglets sans
  troncature en 1600×900 et 1360×900.
- Nouveau test enregistré `tests/test_final_polish_audit.py` (moteur possession,
  tuile tactique, légende tribunes, KPI 1360, match sans scroll 900p / scroll
  propre 768p).

## Fiche joueur repensée, sons de salle v3 et rendu 3D enrichi (27/12/2026)

- **Fiche joueur plus belle et sans grands vides** : hauteur de fenêtre ajustée
  automatiquement au contenu de chaque onglet (≈ 360–600 px selon l’onglet) ;
  bandeau d’identité à liseré coloré selon le poste ; onglet `PROFIL` avec jauges
  animées (forme, moral, endurance, polyvalence, niveau, potentiel) et **radar de
  jeu 6 axes** dessiné en QPainter ; `ATTRIBUTS` avec barres de progression
  colorées et indices mentaux en cartes ; `STATISTIQUES` avec forme/compétition,
  tuiles détaillées et jauges de rendement ; `GESTION` avec tuiles contrat,
  actions et « Conseil du staff » contextuel.
- **Sons de salle v3 (44,1 kHz, stéréo)** : `AUDIO_VERSION = 3` régénère les WAV
  locaux. Foule vivante avec grondement, murmure, voix, claps épars et boucle
  sans à-coup ; applaudissements denses ; sifflet d’arbitre à pois (double
  tonalité, trille, souffle, écho) ; buzzer de salle saturé avec battements ;
  frappe de ballon et arrêt du gardien plus réalistes ; **son de but** =
  fanfare originale (cuivres + harmonie + basse + tambour), corne de salle,
  souffle du filet, explosion de foule et applaudissements.
- **Rendu 3D du match encore enrichi** : shader multi-éclairage avec reflets
  spéculaires sur le parquet, rehaut émissif des LED/écrans, brouillard de
  profondeur et étalonnage doux ; bordure boisée et zones teintées autour du
  terrain, emblème central étoilé ; liserés lumineux des panneaux LED,
  garde-corps, marches, charpente de toit, poteaux et bannières latérales ;
  écharpes colorées dans la foule ; liserés de maillot des joueurs ; faisceaux
  volumétriques des projecteurs, halos du porteur/ballon et éclat de but avec
  rayons animés.

## Centre de match épuré (27/12/2026)

- **Bandeau de score sobre** : phase et compétition sur une seule ligne, score,
  chrono, contexte et progression recentrés entre les deux blasons ; une ligne
  unique salle/affluence – dynamique – partenaires ; ticker de commentaire
  discret (plus de grands cadres empilés).
- **Bandeau d'action compact** : une seule ligne (temps fort coloré, détail,
  chrono et score), plus de cases vides ; l'historique reste dans l'onglet
  `FIL DU MATCH`.
- **Barre de conduite allégée** : mêmes commandes sans titres colorés ni
  séparateurs ; vitesses préréglées `1× 2× 4× 8×` (le curseur 1–8 reste
  disponible) ; consigne du coach et plan tactique sur une seconde ligne
  discrète.
- **Panneau droit lisible** : onglets `FIL DU MATCH`, `COMMENTAIRE`, `ÉQUIPES`,
  journal encadré sobre, statistiques à barres contrastées et 4 compteurs
  compacts (corners, possession, fautes, cartons) entièrement visibles en 900p.
- **Terrains sans HUD redondant** : la 2D n'affiche plus ni pastille d'action,
  ni phase de construction, ni bandeau salle/partenaires (déjà dans la page) ;
  la 3D retire la puce d'action, la phase, le rappel partenaires et le repère
  caméra. Score 3D, carte de salle, numéros, but et phases (pause/mi-temps/fin)
  sont conservés.
- **Test dédié** : `tests/test_match_center_sober.py` (121 suites au total).

## Mode « moments clés » (27/12/2026)

- Case à cocher **MOMENTS CLÉS** dans la barre de conduite du match (souvenir
  enregistré dans `game_options.json`, décochée par défaut).
- Une fois cochée, le chrono **accélère entre les temps forts** (100 ms par
  tick de 20 s) et **ralentit automatiquement 3,2 s** (900 ms par tick) dès
  qu'un temps fort survient : tir cadré ou manqué, arrêt, but (sur jeu ou sur
  10 m), carton jaune/rouge, coup franc de 10 m ou blessure.
- Le libellé de vitesse affiche `MOMENTS CLÉS • ACCÉLÉRÉ` ou
  `MOMENTS CLÉS • RALENTI` ; le coup d'envoi et la reprise de seconde période
  sont montrés en ralenti avant l'accélération.
- Les actions courantes (passe, corner, faute, perte de balle) ne déclenchent
  pas de ralenti ; le ralenti de but, la mi-temps et `FINIR` restent gérés
  normalement. Décocher restaure immédiatement les vitesses `1×…8×`.
- **Test dédié** : `tests/test_match_key_moments.py` (122 suites au total).

## Moteur de match : jeu fluide et buts construits (27/12/2026)

- **Aucun joueur figé** : chaque joueur (gardien compris) reçoit une cible
  dynamique à chaque image — bloc tactique, glissement vers le ballon, marquage
  goal-side, appels, courses d'ajustement et prise d'information. Vitesses
  recalibrées sur le terrain de futsal (≈ 6–8 m/s, pointes en transition).
- **Tactiques réellement visibles dans les deux mi-temps** : formation,
  largeur, axe, rythme, pressing, hauteur de bloc (`Bas/Médian/Haut`),
  mentalité et style (`possession`, `pressing`, `contre`, `powerplay`) pilotent
  cibles, courses, pressing et conduite de balle ; les gardiens changent bien
  de côté à la pause (gardien volant en supériorité offensive). Les consignes
  du coach et les remplacements sont répercutés immédiatement sur le terrain.
- **Attributs et consignes individuelles** : vitesse/accélération/endurance/
  condition (énergie de match avec fatigue), passe/technique/dribble
  (précision et dosage des passes, avancée en conduite), finition/composure
  (angles de tir), défense/placement (marquage, gardien), traits cachés
  (activité, agressivité) et consignes individuelles influencent le rendu.
- **Passes et circulation réalistes** : passes dosées avec arc et légère
  imprécision selon la pression, démarquage noté, ligne de passe, couloirs
  préférés, rythme de circulation selon le tempo/style, porteur qui progresse
  et crochète le défenseur, ballon collé aux pieds avec touches.
- **Buts construits, pas surgis de nulle part** : le moteur privilégie comme
  tireur/buteur le dernier receveur de la passe (alignement moteur → visuel) ;
  le tir part des pieds du tireur vers un angle choisi, le ballon entre dans
  le filet, puis seulement le grand popup « BUT ! » et la célébration
  apparaissent (délai 0,6 s, célébration lisible ≥ 2,2 s même en 8×), avant la
  remise au rond central.
- **Test dédié** : `tests/test_match_flow_realism.py` (123 suites au total).

## Vue 3D du match : rendu haute définition (27/12/2026)

- **Moins de pixelisation** : super-échantillonnage 2× (rendu dans un FBO plus
  grand puis réduction lissée par blit, 1,5× au-delà de 1,2 Mpx), format 4×
  demandé, normales lissées sur toutes les sphères, membres et cylindres
  (fini les facettes sur les têtes, bras, jambes et le ballon).
- **Joueurs plus modélisés** : morphologie par poste (pivot puissant, ailier
  vif, gardien grand avec gants, défenseur solide), torse galbé, col, manches,
  mains, oreilles, chevelure avec mèche, chaussettes à bande club, semelles,
  brassard du capitaine, crampons dorés/rouges pour les joueurs de haut niveau,
  double ombre portée, inclinaison en course, respiration à l'arrêt, gardien
  en garde et plongeon/celebrations animés.
- **Ballon** : sphère plus ronde (12×8 segments, normales lissées), motif à
  facettes qui roule avec son déplacement, traînée et halo.
- **Éclairage cinématographique** : trois sources (clé chaude, contre-jour
  froide, appoint), reflets spéculaires renforcés sur le parquet, reflet
  fresnel du plafond, brouillard exponentiel bleu nuit, étalonnage doux
  (contraste/saturation/gamma).
- **Ambiance vivante** : faisceaux de projecteurs qui pulsent, liseré LED
  périphérique animé aux couleurs des clubs, éclairs d'appareils photo dans
  les tribunes selon l'affluence et le niveau d'arène, étincelles dans le
  filet au but, confettis/foule debout après le reveal.
- **Tactiques et niveaux** : les placements/mouvements tactiques et l'énergie
  des joueurs (pas, inclinaison, fréquence de course) pilotent la 3D ; la
  salle reflète son niveau (tribunes, VIP, écran vidéo, éclairage, enseigne).
- **Test dédié** : `tests/test_pitch3d_quality.py` (124 suites au total).

## Finition visuelle : maillots, écussons et vue extérieure adoucis (27/12/2026)

- **Maillots lisses partout** (`ui_components.kit_pixmap`, `paint_kit`) : rendu
  supersamplé 2–3× puis réduction lisse, halo doux aux couleurs du club, ombre
  diffuse en trois passes, liseré lumineux dégradé (plus de trait blanc dur),
  motifs (rayures, bandes, diagonale, damier, dégradé) découpés par
  intersection vectorielle de chemins au lieu d'un clip bitmap brut — bords
  nets et sans escalier. Cache partagé, tuiles tactiques lissées au
  redimensionnement.
- **Écussons plus doux** (`paint_crest`, `draw_badge`) : anti-aliasing
  explicite, ombre portée en trois passes, dégradés peints directement dans la
  silhouette, halo doux coloré derrière les badges, supersampling 2–3× pour
  tous les blasons (en-tête, classement, fiches club, campus, match).
- **Avatars joueurs** : buste de maillot rentré, coins arrondis propres, voile
  lumineux et fondu bas doux (plus de maillot coupé net aux bords), badges de
  poste/statut conservés, rendu supersamplé.
- **Vue extérieure** : l'enseigne du nom de salle dispose d'un bandeau sombre
  élargi et d'un texte ajusté en largeur **et** en hauteur, parfaitement centré
  avec marges garanties pour tous les niveaux d'arène (1 à 8) et les noms
  longs ; l'écusson est placé dans l'espace libre entre l'enseigne et le
  vitrage, sans chevauchement.
- **Test dédié** : `tests/test_visual_smoothness.py` (133 suites au total).

## Fiche joueur modernisée : chiffres 1–20 et radar conservé (27/12/2026)

- **PROFIL** : héros repensé (avatar 96 px à liseré coloré par poste, pastilles
  N°, poste, âge, nationalité et club, ligne de naissance discrète) et bloc
  note moderne à droite avec grands chiffres **NIVEAU /20** et
  **POTENTIEL /20** (remplace les étoiles).
- **FORME & DISPONIBILITÉ** : fini les barres de progression — 4 tuiles
  numériques modernes (Forme, Moral, Endurance, Polyvalence) affichant un
  grand chiffre **1–20**, la mention `/20` et un mot de synthèse
  (Excellent / Très bon / Correct / Moyen / À travailler). Le radar 6 axes
  `PROFIL DE JEU` à droite est conservé et légèrement rehaussé d'un halo.
- **ATTRIBUTS** : plus aucune barre ; chaque attribut devient une ligne
  moderne avec son chiffre 1–20 en grand et `/20`, code couleur par niveau,
  et une pastille de moyenne par groupe (Technique, Défensif, Physique). Les
  fourchettes de scouting et le mental caché restent inchangés.
- **STATISTIQUES** : `RENDEMENT DE LA SAISON` passe aussi en 4 tuiles
  numériques (note moyenne `/20`, passes réussies `%`, tirs cadrés `%`,
  buts/match) et les tuiles détaillées gagnent un fond dégradé lisible.
- **GESTION** : tuiles contrat/salaire/valeur/saison plus lisibles (chiffres
  plus grands, libellés espacés) ; actions et Conseil du staff conservés.
- **Test mis à jour** : `tests/test_player_profile_tabs.py` vérifie l'absence
  de `QProgressBar` dans PROFIL/ATTRIBUTS/STATISTIQUES, la présence des
  chiffres 1–20 et des mentions `/20`, le radar 6 axes et l'absence de
  débordement horizontal sur les 5 onglets (133 suites au total).

## Bloc Carrière, moteur de match cohérent, portail 3D et audio v4 (27/12/2026)

- **Sidebar « CARRIÈRE • AUJOURD'HUI »** : en-tête sur une ligne (titre à
  gauche, date en pastille à droite), carte du prochain match encadrée
  (kicker `DOMICILE/EXTÉRIEUR • Jxx`, adversaire en gras, compte à rebours),
  puis deux boutons pleine largeur de 34 px espacés (`CONTINUER` vert,
  `OUVRIR LE MATCH • Jx` bleu) — plus de bloc tassé ni de date sur une ligne
  séparée. Testé en 1600×900, 1360×900 et 768p/720p (défilement propre).
- **Moteur de match cohérent** : cage 2D/3D alignée sur ±1,50 m, frappes et
  fins de buts recadrées dans le dernier tiers, ballon toujours dans la bonne
  cage entre les poteaux (fini les buts à côté ou depuis l'autre côté du
  terrain), tick moteur qui ne déplace plus la cible d'un but déjà animé,
  passes en vol à vitesse réelle, point de chute fixe, cycles de circulation
  construction → progression → remise en retrait, joueurs apaisés (plus de
  dandinements haute fréquence) et pressing du bon côté en 2e mi-temps.
- **Portail 3D** : en mode 3D, la vue 3D n'est active qu'à **1×/2×** ; à 4×/8×
  le centre de match bascule en 2D avec le libellé « 3D RÉSERVÉE À 1×/2× ».
  En mode **MOMENTS CLÉS**, la 3D s'affiche uniquement pendant les temps forts
  et sur les buts. Un **but s'affiche toujours en 3D** pendant le temps bloqué
  de la célébration (quelle que soit la vitesse), puis revient en 2D.
- **Sons de match v4** (`immersion.py`, `AUDIO_VERSION=4`) : sifflet d'arbitre
  avec trille du pois et souffle, klaxon de période grave adouci, frappe et
  arrêt plus réalistes, foule en nappe filtrée (sans sinus « orgue »), claps
  multi-impulsions, fanfare et but stéréo plus larges, anti-DC et
  réverbération de salle sur chaque effet, boucle de foule sans raccord.
- **Tests dédiés** : `tests/test_career_sidebar.py`,
  `tests/test_match_engine_coherence.py`, `tests/test_match_3d_gate.py` et
  `tests/test_audio_options.py` étendu (133 suites au total).

## Centre de formation réaliste : potentiels aléatoires, 15-16 ans, contrat 5 ans (27/12/2026)

- **Potentiels tirés au sort, superclub non garanti** : `academy_potential_draw`
  suit une loi normale saturée par la note du centre
  (`moyenne = 9,2 + 4,3 × (note/100)^0,72`, écart-type 2,35, bornes 8-20).
  Même à 100/100, un 17+ n'arrive qu'environ 1 fois sur 10 et un 19-20 est
  rare (< 2 %) ; des déçus ≤ 12 restent possibles. Un petit centre (~20)
  plafonne presque toujours à 11-12. Un tirage « année faste / creuse » par
  génération renforce l'aléatoire.
- **Jeunes bruts de 15-16 ans, contrat 5 ans** : la promotion annuelle
  (`process_academy_intake`) ne compte que **1 à 3 jeunes de 15-16 ans**, avec
  un **contrat de 5 ans** (`ACADEMY_YOUTH_CONTRACT_YEARS = 5`) pour protéger
  les petits clubs. Le vivier IA et les signatures après détection passent
  aussi à 5 ans (et 15-16 ans pour le vivier IA).
- **Prospects cohérents** : `academy_roll_prospect` applique réellement les
  archétypes (hors « Gardien de race » pour les joueurs de champ), garde des
  attributs de jeune plafonnés à 66, un niveau actuel modeste (D1 élite ~10,3,
  D6 ~5,0) et une marge de progression d'au moins 1 point sous le plafond.
- **Développement adouci** : l'avantage du centre est saturé (facteur de base
  0,625-0,94 ; bonus U18 +5,5 %/niveau ; boost jeune ×1,20) avec une variance
  hebdomadaire ±18 % : un superclub garde un avantage mesuré sans progression
  linéaire automatique.
- **Page Centre de formation** : sous-titre et héros mis à jour (15-16 ans,
  contrat 5 ans), projection honnête « potentiel 17+ ≈ 10 % • 15-16 ≈ 23 % •
  à polir ≈ 66 % » recalculée selon la note (et +8 si moyens renforcés),
  message spécifique pour les centres d'élite.
- **Tests dédiés** : `tests/test_academy_realism.py` (distributions sur 25 000
  tirages par note, profils, promotions réelles, détection, vivier IA, page) et
  `tests/test_academy_pipeline.py` mis à jour (133 suites au total).

## Page Tactiques agréable et cohérente futsal 5v5 (27/12/2026)

- **Terrain futsal authentique** (`FutsalCourt`) : 40 × 20 m, but de 3 m,
  cercle central de 3 m, surface de 6 m tracée en arcs (D futsal depuis les
  poteaux), point de 10 m, arcs de corner et zones de remplacement ; rendu
  horizontal et vertical. Badge « FUTSAL 5v5 » sur l'en-tête du terrain.
- **Systèmes et rôles futsal** : 3-1 (3 fixos + pivot), 2-2 (2 fixos + 2 alae),
  4-0 (ALA G / UNIVERSEL G / UNIVERSEL D / ALA D), 1-2-1 (losange),
  1-1-2 (fixo, universel, 2 pivots), Gardien volant (powerplay 5v4 avec
  GK VOLANT). Notation par rôle futsal (Gardien/Fixo/Ala/Pivot/Universel) et
  composition automatique par rôle (3-1 = 3 fixos + pivot, etc.).
- **Ergonomie** : sous-titre futsal, bouton « RÔLES · COUPS DE PIED » lisible,
  infobulles futsal, « Pressing haut » retiré de MENTALITÉ (doublon avec
  PRESSING), terrain à hauteur minimale 400 px pour que les RÉGLAGES avancés
  n'écrasent plus les tuiles (131 × 66 px au lieu de 96 × 47 px, défilement
  propre), retour de placement avec le libellé futsal.
- **Cohérence UI → moteur** : `_tactics_2d_payload()` transmet enfin les bons
  réglages au terrain 2D/3D (« Étroit » → « Étroite », « Axe central » →
  « Axe », mentalité texte → 0/1/2, pressing 0/1/2).
- **Tests dédiés** : `tests/test_tactics_futsal_ux.py` + captures
  `apercu_tactiques_1600.png`, `apercu_tactiques_1366.png`,
  `apercu_tactiques_avancees.png` (133 suites au total).

## Partenariats de clubs : prêts facilités et aide financière (27/12/2026)

- **Onglet PARTENARIATS (Transferts)** : jusqu'à 3 clubs partenaires, type
  `SPORTIF`, `FINANCIER` ou `COMPLET`, relation 0-100, compteurs de prêts et
  total d'aide versée. Création via « NOUVEAU PARTENARIAT », rupture possible.
- **Aide financière directe** : versements de 25 000 / 50 000 / 100 000 € au
  club partenaire (budget débité/crédité, trace dans `finance_tx` catégorie
  Partenariat), relation +6, réputation +1 (ou +2 pour financier/complet),
  cooldown de 7 jours par partenaire.
- **Prêts dans les deux sens** : les clubs partenaires sportif/complet sont
  prioritaires dans « Prêter un jeune » (capacité jusqu'à 18, acceptation
  garantie, même en promesse TITULAIRE) ; leurs jeunes (≤ 24 ans, contrat > 1 an)
  sont listés dans l'onglet et prêtés en priorité sur simple demande.
  `tests/test_loans.py` passe à 7 onglets.
- **Migration** : table `club_partnership` créée au boot et recréée
  automatiquement sur les vieux saves.
- **Tests dédiés** : `tests/test_club_partnerships.py` + captures
  `apercu_partenariats.png`, `apercu_partenariats_1360.png` (133 suites au
  total).

## Messagerie lissée : boîte webmail plus claire (27/12/2026)

- **Système webmail conservé, en plus calme** : rail des dossiers allégé
  (résumé sans encart, boutons fins, actions plates en bas), liste en cartes
  arrondies de 74 px sans barre latérale ni séparateurs lourds, défilement
  fluide au pixel et survol actif.
- **Lecture épurée** : expéditeur et date en tête, titre lisible, faits
  regroupés dans un panneau doux, plus d'adresse ni de pied de page répétés,
  pastilles de statut adoucies, états vides apaisés.
- **Responsive** : titre et compteur sur deux lignes (fini la troncature en
  1360×900), « TOUT LU » replié dans le menu ⋯ sous 1240 px, sélecteur de
  dossier et menu sans chevauchement en 1000×720, lecture élargie.
- **Fluidité d'usage** : sélection et défilement conservés après lecture ou
  « marquer non lu », boutons d'action nettoyés quand la sélection disparaît.
- **Tests dédiés** : `tests/test_messaging_smooth.py` + captures
  `apercu_messagerie.png`, `apercu_messagerie_dossier.png`,
  `apercu_messagerie_1360.png`, `apercu_messagerie_1000.png` (133 suites au
  total).

## Effectif modernisé : lisible, fluide et personnalisable (27/12/2026)

- **Synthèse unifiée** : les 7 indicateurs sont regroupés dans un seul bandeau
  à séparateurs fins (7 colonnes en grand écran, 4 × 2 en mode étroit).
- **Rôles cliquables** : les pastilles GARDIEN / DÉFENSEUR / AILIER / PIVOT /
  UNIVERSEL filtrent l'effectif d'un clic (second clic = tout l'effectif) et
  une barre de répartition colorée montre l'équilibre des postes.
- **Tableau lisible** : en-têtes avec infobulles, NIV/POT en chiffres colorés
  /20, lignes 46 px (confort) ou 36 px (compact), zéro débordement horizontal
  en 1360×900, espace excédentaire redistribué proprement en 1600.
- **Vue CARTES** : bascule TABLEAU / CARTES, cartes joueurs pastillées
  (statut, niveau/potentiel, contrat/salaire/valeur, forme/moral), clic pour
  la fiche express, double-clic pour la fiche complète, 7 tris disponibles,
  grille responsive (4 colonnes en 1600, 2 en 1000×720).
- **Personnalisation mémorisée** : bouton PERSONNALISER (affichage, densité,
  fiche express, bandeau KPI, tri des cartes, colonnes, réinitialisation) ;
  préférences sauvegardées dans `roster_columns.json` avec l'ordre et la
  visibilité des colonnes.
- **Fluidité** : recherche temporisée (110 ms), défilement au pixel près,
  sélection synchronisée tableau ↔ cartes ↔ fiche express.
- **Tests dédiés** : `tests/test_roster_ux.py` + captures `apercu_effectif.png`,
  `apercu_effectif_cartes.png`, `apercu_effectif_1360.png`,
  `apercu_effectif_1000.png`, `apercu_effectif_personnaliser.png` (133 suites
  au total).

## Rapport de test 9 carrières × 10 saisons enrichi (27/12/2026)

- **Livrables** : `rapports_tests/Rapport_tests_9_carrieres_10_saisons.xlsx`
  (25 feuilles, graphiques Excel), `.pdf` (16 pages avec graphiques),
  `README.md` et 9 sauvegardes (saison 11 prête, archives 1-10) copiées dans
  `data/saves/Test10Saisons_*.db`.
- **Statistiques approfondies** (extraites des 9 sauvegardes par
  `rapports_tests/extract_deep_stats.py`) :
  - **transferts** : volumes par saison (payants / libres / appoint /
    académie / ventes), dépenses, revenus, remboursements, net, frais moyen,
    âge et potentiel des recrues, plus gros mouvements, ledger complet
    (`Transferts_analyse`, `Transferts_flux`, `Synthese_plus`) ;
  - **centre de formation** : note et niveaux centre/médical, investissements
    (ouverture 250 000 €, moyens renforcés 50 000 €/saison, chantiers
    `youth_level`), promotions par saison, fiche de chaque promu (archétype,
    profil précoce/affirmé/tardif, âge, potentiel, niveau initial → pic,
    progression, matchs/buts, statut), produits encore au club ou
    vendus (`Academie_saisons`, `Academie_promotions`) ;
  - **staff** : embauches, améliorations scouting 1→5, rôles actifs, masse
    salariale mensuelle, part des dépenses, placements du comptable, ledger
    horodaté (`Staff_saisons`, `Staff_evenements`) ;
  - **chantiers** : ledger `facility_project` (installation, niveau cible,
    coût, durée, dates, statut) et investissements par installation
    (`Chantiers`).
- **Résultats v2** (90 saisons, 48 600 matchs de championnat, 5,14 buts/match,
  0 erreur, 0 incohérence, 0 trésorerie négative, 0 gel) : 248 transferts
  payants pour 31,18 M€, 88 promotions académie pour 24,56 M€ investis, 81
  événements staff (12,42 M€ dont 9,59 M€ de salaires), 139 chantiers pour
  108,25 M€. Formation : 96/100 de note académique finale en moyenne et 9,3
  produits académie dans l'effectif ; Stars : 19,36 M€ dépensés en transferts,
  0 académie.
- **Correctifs moteur révélés par le test** :
  - `_notify_job_offers` : date lue via la connexion SQLite en cours pendant
    la transition de saison (fini le risque `database is locked`) ;
  - `hire_scout_staff` : niveau de scouting relu depuis `meta.scout_level`
    (fini le rachat répété du niveau 1 facturé 18 000 €) ;
  - `invest_academy` : les 50 000 € de moyens renforcés créent désormais une
    écriture `Formation` dans `finance_tx` (suivi comptable complet).
  Les 9 carrières ont été relancées après ces correctifs (tirage aléatoire
  fixé par scénario) ; tests ciblés académie / finances / scouting PASS.
- **Vérifications** : `verify_saves.py` (intégrité SQLite, saison 11,
  archives 1-10, chargement réel des 9 sauvegardes dans l'application) →
  `RESULT: ALL OK` ; `data/error.log` 0 octet ; `data/active_save.txt` et les
  sauvegardes utilisateur inchangés.

## Moteur 3D très fluide, façon Football Manager (27/12/2026)

- **Interpolation temporelle** (`match_pitch2d`, lecture seule) : chaque pas
  de simulation mémorise les positions des joueurs et du ballon avant/après ;
  le rendu 3D échantillonne la pose à son instant exact entre les deux pas
  (extrapolation bornée à 30 ms, garde anti-téléportation). Fini l'effet
  saccadé entre deux ticks du modèle : les courses et la conduite du ballon
  sont continues même si les horloges modèle/vue ne sont pas en phase.
- **Caméra TV souple** : point d'intérêt = ballon pondéré avec l'acteur de
  l'action / le receveur suivi / le porteur, anticipation de la trajectoire
  du ballon, amortissement exponentiel indépendant du framerate (œil, cible
  et FOV à des constantes différentes), flottement organique léger, micro-
  secousse amortie au but, et **zoom dynamique** quand le jeu approche d'une
  cage ou qu'une frappe/plongeon se joue. Les trois caméras en profitent.
- **Qualité adaptative (frame pacing)** : le temps CPU de chaque frame est
  mesuré et lissé ; si la machine peine durablement (> 15,5 ms), la finesse
  des maillages baisse par paliers (segments/anneaux des joueurs, ballon,
  halos, confettis, éclairs photo) et le facteur de super-échantillonnage
  suit, puis remonte progressivement quand la marge revient — jamais
  d'oscillation sur une frame isolée. Sur une machine capable, le rendu
  reste en finesse maximale (17 604 sommets dynamiques).
- **Upload GPU réutilisé** : les VBO dynamiques sont réécrits en place
  (`write`) au lieu d'être réalloués à chaque frame ; conversion des sommets
  optimisée (`array('f')`).
- **HUD aligné** : les numéros/badges projetés utilisent la même pose
  interpolée que la frame 3D courante.
- **Traînée de frappe** : le ballon rapide laisse un sillage directionnel.
- **Horloges précises** : `PreciseTimer` pour le modèle et la vue 3D, des
  frames régulières sans dérive. Le rendu reste **strictement lecture
  seule** : `match_state` n'est jamais modifié, repli 2D inchangé.
- **Test dédié** : `tests/test_pitch3d_fluidity.py` (interpolation exacte,
  extrapolation bornée, garde téléportation, poses → sommets, non-mutation,
  paliers de qualité, caméra sans saut, HUD aligné) — 135 suites au total.

## Interface sobre et immersive : raffinement des menus (27/12/2026)

- **Palette adoucie** (feuille de style globale `STYLE`, tous thèmes) :
  bordures des panneaux, boutons et champs ramenées à des gris-bleu
  feutrés, dégradés de panneaux moins contrastés, rayon uniforme (8 px
  boutons/champs, 9-12 px panneaux/menus), vert des jauges et titre de
  section désaturés — même identité nuit, sans l'effet « néon ».
- **Menu latéral** : fond en dégradé vertical très doux (« profondeur »),
  survol en voile blanc à 3,5 %, page active en accent bleu transparent
  (10-16 %) plutôt qu'en aplats nets, pastilles d'icônes sombres bordées
  et, sur la page active, couleur du pictogramme mélangée à l'ardoise
  (25 %) avec dégradé raccourci — la couleur de rubrique reste identifiable
  sans crier.
- **Menus contextuels** enfin stylés comme le reste : panneau arrondi,
  survol translucide, séparateurs discrets, états désactivés lisibles.
- **Détails apaisés** : focus recherche/contrôles en bleu acier doux,
  onglets et barres de défilement feutrés, infobulles arrondies, boutons
  CONTINUER / OUVRIR LE MATCH aux survols moins électriques (leurs
  couleurs de base et leurs tests sont inchangés).
- **Vérifié** : captures hors écran avant/après, suites
  `test_ui_responsive_polish`, `test_interface_polish`,
  `test_interface_immersion`, `test_immersive_polish`,
  `test_career_sidebar`, `test_ui_start_render`, `test_beta_clean`,
  `test_match_center_sober` → PASS ; aucun `.exe` reconstruit.

## Audit page par page : textes centrés, Direction sur une page, vues de salle (27/12/2026)

- **Méthode** : les 14 pages capturées en 1600×900 avec la vraie police
  (Segoe UI chargée dans le banc de capture), relues une à une, puis
  corrigées au plus juste.
- **Direction sportive sur une page** : rythme vertical resserré (jauges,
  KPI, héros, rangées), « Joueurs en vue » fusionné dans la rangée
  Palmarès/Records (3/3/2) au lieu d'une rangée dédiée, objectifs du board
  centrés, titres Records sur une ligne éligés. Tout tient désormais sans
  défilement dès 1600×900 **et** 1360×768 (vérifié par captures).
- **Infrastructure — salle intérieure** : le bol de tribunes occupe ~20 %
  de surface en plus (échelle et réserve verticale revues), titre du club
  centré entre ses repères latéraux, légendes terrain/recette centrées
  sous le plan, rail latéral équilibré (vide réparti, services respirants).
- **Infrastructure — extérieur et 3D** : vues agrandies (640 px), boutons
  segmentés centrés, libellé de chantier sur une ligne aligné à droite,
  légende recette centrée.
- **Match 3D** : caméra tactique légèrement reculée — le terrain entier
  et ses buts tiennent dans le cadre avec marge.
- **Corrections ponctuelles** : en-tête Centre de formation aligné sur
  l'équilibrage (2 à 5 jeunes, contrat 8 ans — l'ancien texte figé disait
  encore « 1 à 3 / contrat 5 ans ») ; placeholder de lecture messagerie
  centré verticalement (mesuré : seul `<br/>` répété centre sous Qt) ;
  bouton RECRUTER d'Entraînement enfin lisible (était écrasé par son
  padding dans 26 px) ; en-têtes verticaux masqués sur les tableaux
  Finances (fini la barre noire parasite).
- **Captures finales** : `data/captures/apercu_*_sobre.png` (direction
  1600 + 1360×768, infra intérieur/extérieur/3D, match 3D, formation,
  entraînement, finances, messagerie).

## Staff rééquilibré : une vraie valeur pour chaque poste (27/12/2026)

- **Prix dégressifs par division** (comme l'académie et les structures) :
  embauches, formations, montées de niveau du recruteur et salaires
  mensuels sont multipliés par 1,00 (L1) → 0,92 (L2) → 0,84 → 0,76 →
  0,68 → **0,60 (L6)**. Un petit club ne paie plus le tarif d'un gros.
  Le plafond salarial (`wage_budget`) calcule la même échelle : paie
  réelle et plafond restent cohérents.
- **Comptable enfin rentable partout** : placements 0,22 %/niveau/mois
  (plafond 15 000 €, contre 0,15 %/12 000 €) et remise paie −5 % → −13 %.
  À 500 000 € de trésorerie, placements + remise couvrent son salaire
  dégressif dès le niveau 1 (avant : perte sèche sous ~1,5 M€).
- **Directeur sportif relevé** : connaissance de shortlist
  +4 points (+2/niveau) chaque lundi, contre +2/niveau — c'était le
  poste le plus cher pour le service le plus invisible.
- **Marketing** : +1 → +4 réputation le lundi selon le niveau
  (1, 2, 3, 3, 4), au lieu de 1, 1, 2, 2, 3.
- **Adjoint** : +2 formes/jour dès le niveau 1 (puis +1/niveau, max +6).
- **Kiné** : soin −1 à −3 jours selon le niveau (1, 2, 2, 3, 3),
  réussite de base 70 % (+4 %/niveau médical, +3 %/niveau kiné, cap 97 %),
  protocole moins cher en montant en niveau (2 100 € → 1 000 € au niv. 5).
- **Architecte** : devis −2 %/niveau (cap −10 %), délais −4 %/niveau
  (cap −20 %) ; les places de chantier simultanées restent 1 + niveau.
- **Recruteur** : auto-supervision plus rapide (2 jours au niveau 1).
- **Préparateur** inchangé : son effet était déjà au prix (×1,10 → ×1,50
  de progression, pénalité sans lui conservée).
- **Test dédié étendu** : `tests/test_staff_audit.py` section 10
  (échelle par division, rendements relevés, protocole kiné par niveau)
  + toutes les valeurs mises à jour ; capture `apercu_staff_sobre.png`.

## Entraînement : intensités cohérentes et aperçu transparent (27/12/2026)

- **Source unique de vérité** : fatigue (0/1/3), risque de blessure de
  base et points de charge des intensités, et plans d'ateliers (attributs
  travaillés) vivent désormais en constantes partagées
  (`TRAINING_FATIGUE`, `TRAINING_RISK_BASE`, `TRAINING_LOAD_POINTS`,
  `TRAINING_PLANS`) utilisées par le moteur, l'aperçu du jour et le KPI de
  charge — fini les valeurs dupliquées qui divergent.
- **Intensités enfin lisibles** : Légère = **aucune fatigue** (progression
  ×0,85, risque 0,2 %) — avant, elle coûtait la même fatigue que Normale
  pour moins de progression ; Intense = fatigue −3 mais progression
  **×1,35** (au lieu de ×1,25) pour un risque de 1,5 %. Chaque cran a un
  vrai profil : entretenir, progresser, forcer.
- **Aperçu du jour complet** : avant de programmer, le panneau affiche
  l'atelier, ses attributs travaillés, le bonus focus collectif quand il
  s'applique, la **qualité attendue du centre**, la fatigue, le risque
  par joueur, la charge ajoutée à la semaine — et l'**intensité réellement
  appliquée** (séance ± réglage global), plus de surprise à l'exécution.
- **KPI de charge codé couleur** : doré sous 11/20 (semaine légère),
  vert dans la zone conseillée 11–16, rouge au-delà.
- **Boutons FICHE** des onglets Individuel/Progression décompressés
  (28 px mini, padding réduit) : ils s'écrasaient dans les cartes.
- **Test dédié** : `tests/test_training_balance.py` (constantes, ratios de
  progression, aperçu effectif, boutons, couleur de charge) — 136 suites
  au total ; captures `apercu_entrainement_*_sobre.png` mises à jour.

## Centre de match : cohérence 2D/3D/Texte et pilotage en direct (27/12/2026)

- **Une seule annonce de but, au bon endroit** : en 2D comme en 3D, le
  popup « BUT ! » du terrain (ondes au point de but, confettis en 3D)
  annonce le but sur l'action ; le grand encadré de page ne s'affiche
  plus qu'en mode Texte (terrain masqué). Avant : les deux se
  superposaient au milieu de la barre de conduite et masquaient les
  boutons coach.
- **Barre de possession enfin affichée** : elle était calculée et
  colorée à chaque tick mais jamais ajoutée au layout. Elle trône
  désormais en tête du rail Statistiques (43 % — 57 %), aux couleurs des
  deux clubs, au-dessus des barres comparées et des tuiles.
- **Rangée coach lisible** : le bouton « OK » devient **APPLIQUER**
  (92 px), REMPLACER élargi, le statut coach respire sur une ligne.
- **Caméra 3D tactique recalibrée pour le jeu réel** : reculée en
  avant-match pour tout cadrer, elle rapprochait trop en pleine action
  (joueurs minuscules) ; compromis −29,0 m / 25,2 m — terrain entier
  visible, joueurs lisibles, badges et nom du porteur toujours affichés.
- **Cohérence des modes vérifiée en direct** (captures 2D/3D/Texte à
  04:40, but inclus) : même scoreboard, même bandeau d'action, mêmes
 stats dans les trois modes ; seul le terrain change.
- **Tests** : `test_match_center_sober` étendu (barre de possession
  visible ≤ 16 px, bouton APPLIQUER, gate de l'overlay but 2D vs Texte).

## Icônes colorées, en-têtes assortis, onglets unifiés (27/12/2026)

- **Menu latéral coloré par rubrique** : chaque pastille d'icône est
  teintée de la couleur de sa page (violet = Direction, rose =
  Messagerie, vert = Effectif…), icône assortie au repos ; sur la page
  active, dégradé plein de la rubrique et icône blanche. Avant : pastilles
  uniformes gris-bleu, seule la page active avait de la couleur.
- **Haut de chaque page assorti au menu** : le bandeau d'identité de
  chaque page est dégradé dans la teinte de sa rubrique (fond fondu dans
  le navy, liseré bas et pastille d'icône aux couleurs de la rubrique,
  icône blanche) — on reconnaît la page avant même de lire le titre, et
  la couleur du menu et celle de l'en-tête concordent toujours.
- **Tous les onglets vérifiés et unifiés** : les feuilles de style
  d'onglets locales et divergentes (Marché, Entraînement, dialogue des
  consignes tactiques) sont supprimées au profit du style global, avec
  un liseré d'accent bleu sous l'onglet actif ; l'onglet sélectionné de
  la fiche joueur (ProfileTabs) suit la même gamme. Audit exhaustif des
  tabulators : live, mercato, finances, staff, classement, formation,
  profil — un seul langage visuel partout.
- **Vérification** : captures relues (menu + héros en rose/orange/violet
  selon la page, onglets Marché/Entraînement/Finances alignés) ;
  suites `test_visual_glitches`, `test_interface_immersion`,
  `test_ui_responsive_polish`, `test_immersive_polish`,
  `test_roster_ux`, `test_player_profile_tabs`, `test_training_ui`,
  `test_interface_polish` → PASS.

## Messagerie sobre : moins de redondance, des textes qui varient (27/12/2026)

- **Rail allégé** : le bandeau de compteurs (NON LUS / À TRAITER /
  DOSSIERS) est supprimé — il répétait les compteurs déjà portés par les
  lignes de dossiers. Il ne reste que compte club, dossiers et actions.
- **Lecture dédupliquée** : l'indice en haut du panneau ne répète plus la
  date déjà affichée dans l'en-tête du message ; typographie resserrée
  (titre 13,5 pt, corps en interligne 1,62), un seul filet avant le pied.
- **Liste plus dense** : lignes de 64 px au lieu de 74 (même lisibilité,
  ~15 % de messages en plus à l'écran), délégué inchangé par ailleurs.
- **Textes des briefs variés** : chaque rubrique (buteur, gardien,
  prometteur, déclin, blessure, entraînement, recrutement, médical,
  transferts, fin de contrat) dispose de **3 formulations** choisies de
  façon déterministe (date + rubrique + joueur) — même jour = même
  texte, semaine suivante = autre tournure. Fini le copier-coller hebdo.
- **Anti-spam intelligent** : le cooldown des rubriques se fait par
  **nom + chiffres clés** (le buteur reparle quand ses stats ont bougé,
  pas quand la tournure change) et par mot-clé pour les rubriques
  collectives ; un seul brief par jour maximum (garde explicite), et la
  déduplication « fin de contrat » couvre les trois formulations.
- **Tests** : nouvelle suite `test_messaging_texts` (déterminisme,
  variation des tournures, cooldown nom+stats, pas de doublon le même
  jour) ; audits messagerie mis à jour (hauteur de ligne, compteurs de
  dossiers) — 137 suites au total.

## Bord du terrain : cinq cris pour influer sur le direct (27/12/2026)

- **Nouvelle rangée « BORD DU TERRAIN • CRIS DU COACH »** dans le rail du
  centre de match : **CALMEZ** (tête froide, défense/passes protégées),
  **ALLEZ !** (coup de fouet : attaque +4 %, moral +3, momentum +6),
  **LENT** (moins de rythme : on respire, forme +2), **VITE** (plus de
  rythme : transitions accélérées, forme −2) et **TEMPS** (perdez du
  temps : défense +4 %, ballon gardé). Libellés complets et effets dans
  les infobulles.
- **Double canal d'effet** : immédiat (moral du vestiaire, forme des
  joueurs sur le terrain, momentum) **et** temporaire — modificateurs
  attaque/défense/finition/passes pendant 3–4 minutes via
  `_tactical_profile_mods`, avec le tempo visuel (2D/3D) qui suit.
  Ils se cumulent avec les consignes tactiques de 5 minutes (pressing,
  bloc, possession…), qui gardent leur propre canal.
- **Rythme de banc réaliste** : un seul cri à la fois, puis temps de
  repos (6–10 min) pendant lequel les boutons se verrouillent ; le statut
  affiche le cri en cours ou le repos restant. « Perdez du temps » est
  **refusé quand on est menés de 2 buts** (le banc le signale au fil du
  match). Désactivés hors direct et à la mi-temps (la causerie prend
  le relais).
- **Test dédié** `test_touchline_shouts` (effets immédiats mesurés,
  modificateur ×1,04 isolé, expiration/repos, garde du temps) —
  138 suites au total.

## Conférence de presse interactive avec les médias (27/12/2026)

- **Trois questions enchaînées dans un même dialogue** : la première sur
  le résultat (réponses adaptées victoire/nul/défaite, inchangées), la
  deuxième **tirée du vrai déroulé du match** (doublé du buteur, carton
  rouge et arbitrage, cage inviolée, bascule de momentum, pression des
  supporters), la troisième le mot aux supporters. Progression affichée
  « Question 1/3, 2/3, 3/3 ».
- **Des journalistes nommés** : cinq personas (Léa Marchand — Futsal
  Hebdo, Karim Bensaïd — La Gazette du Sport, Hugo Perrin — Presse FM,
  Sofia Lambert — Le Onze du Sud, Marc Dubois — Radio Terreno) qui se
  relaient selon la date du match, chacun avec son style de réaction —
  le caustique savoure une belle phrase, l'exigeant note la tension.
- **Transcription en direct** : chaque question, votre citation et la
  réaction du journaliste s'écrivent dans le fil de la salle de presse.
- **Relation presse persistante** (0–100, mémoire entre conférences) :
  chaque réponse la fait bouger (assumer/protéger sont payantes,
  contester l'arbitrage coûte cher), affichée en temps réel dans le
  dialogue. Elle colore l'écho du lendemain.
- **Écho dans la boîte mail** : le lendemain, un message Presse raconte
  la conférence (« La presse vous défend / reste mesurée / vous cherche
  des noises ») avec vos mots marquants et la relation du jour.
- **Délégation conservée** : avec l'adjoint, la conférence est répondue
  automatiquement (choix de l'adjoint + remerciement), relation et écho
  suivent — sans ouvrir de dialogue.
- **Test dédié** `test_press_conference` (pilotage complet au clic,
  relation 55→60, moral/supporters mesurés, écho en boîte, délégation) —
  139 suites au total.

## Audit complet des pages et sous-pages (27/12/2026)

- **Méthode** : toutes les pages et sous-pages capturées avec la vraie
  police (1600×900) — onglets Marché (7), Compétitions (5), Finances (4),
  Calendrier (3), Staff, fiche joueur en 5 onglets, vues Cartes de
  l'Effectif, Gestion des infrastructures, Centre de formation ouvert,
  lecture de message — et relues une à une avec l'œil du joueur.
- **Trois défauts corrigés** : le bouton « EXPLORER LE MARCHÉ » de
  l'onglet Offres était orphelin à gauche sous son texte vide (centré) ;
  les actions Partenariats (aide, prêts, fin) semblaient actives sans
  partenaire (désactivées tant qu'il n'y en a pas, première ligne
  sélectionnée d'office quand il y en a) ; les dates suggérées d'amicaux
  étaient en anglais (« Fri 03 Jul » → « ven. 3 juil. »).
- **Le reste tient** : Effectif Cartes, fiche joueur (Profil avec radar,
  Statistiques, Gestion), Gestion des infrastructures, Formation
  ouverte, Amicaux, Sponsors, Coupe, Délégations du staff — textes
  centrés là où ils doivent l'être, aucune image mal découpée relevée
  (les vues de salle ont été le chantier de l'audit précédent).
- **Test dédié** `test_ui_audit_pages` (pastilles teintées, héros
  assorti, bouton centré, actions Partenariats désactivées, dates en
  français vérifiées par code) — captures d'audit dans
  `data/captures/apercu_*_sobre.png`.

## Direction artistique « Football Manager » (27/12/2026)

- **Fini l'effet fenêtre Windows / jeu générique** : l'interface adopte
  le langage des retransmissions sportives façon Football Manager —
  panneaux plats aux bordures feutrées (presque invisibles), coins moins
  ronds (8 px panneaux, 6 px boutons), plus aucun dégradé clinquant hors
  les héros déjà en place.
- **Onglets soulignés** : fini les pastilles encadrées façon Windows ;
  l'onglet actif est un texte blanc souligné d'un liseré d'accent bleu,
  les autres en gris bleuté — le langage des interfaces sportives.
- **Contrôles de fenêtre fantômes** : la barre minimiser/agrandir/fermer
  perd son fond et sa bordure ; icônes seules, voile au survol, rouge
  adouci pour fermer. La fenêtre sans cadre ne se remarque plus.
- **Menu latéral en bandeau plein** : la rubrique active est un fond
  uni soutenu avec liseré d'accent (au lieu du voile translucide), en
  cohérence avec les pastilles d'icônes colorées et les héros teintés
  de la rubrique (Annexe JE).
- **Tableaux broadcast** : en-têtes plats quasi noirs, filets fins,
  barres de défilement affinées (7 px). Les dégradés conservés sont ceux
  des héros et du header aux couleurs du club — la signature du jeu.
- **Vérification** : captures avant/après relues (Direction, Transferts :
  onglets soulignés, panneaux plats, fenêtre allégée) ; suites
  `test_interface_polish`, `test_immersive_polish`,
  `test_ui_responsive_polish`, `test_visual_glitches`,
  `test_career_sidebar` → PASS.

## Rapport de test v3 — après rééquilibrage académie, staff et structures (28/12/2026)

- **Re-run complet des 9 carrières × 10 saisons** (90 saisons, 1 888 matchs
  du club testé, 48 600 matchs de championnat, 5,15 buts/match, 0 erreur,
  0 incohérence de classement, 0 trésorerie négative, 0 gel) ; rapports
  régénérés : `rapports_tests/Rapport_tests_9_carrieres_10_saisons.xlsx`
  (25 feuilles), `.pdf` (16 pages), `README.md`, 9 sauvegardes vérifiées
  et copiées dans `data/saves/Test10Saisons_*.db`.
- **Effet de l'équilibrage formation, mesuré** :

  | Indicateur | v2 (avant) | v3 (après) |
  |---|---|---:|
  | Investissement académie | 24,56 M€ | **15,35 M€** |
  | Jeunes promus | 88 | **145** (+65 %) |
  | Produits académie dans l'effectif final | 55 | **135** |
  | Transferts payants | 248 | **171** |
  | Dépenses transferts | 31,18 M€ | **24,33 M€** |
  | Signatures libres/appoint | 221 | **163** |
  | Placements du comptable | 0,76 M€ | **1,43 M€** |
  | Chantiers (nombre / coût) | 139 / 108,25 M€ | **155 / 90,43 M€** |

  Autrement dit : la formation coûte moins cher (coûts dégressifs), produit
  beaucoup plus de joueurs (contrats 8 ans, promotions 2-5, plafond
  souple), et le recours au marché se réduit (moins de transferts, moins
  d'achats d'urgence). La stratégie Formation reste la plus fidèle au
  projet : 7 titres, 8 montées, 644 500 € de dépenses transferts, note
  académie moyenne 89/100 et 22 joueurs formés dans l'effectif final ;
  Stars garde l'avantage sportif (14 titres) mais dépense 20,65 M€ ;
  Équilibre reste mesuré. Le comptable rapporte désormais près du double
  de placements.
- **Points de vigilance révélés** : la progression L6 → L1 des petits clubs
  reste très rapide (5 à 7 saisons) et le scénario « gros club •
  Équilibre » s'effondre en L5 (5 relégations) : deux cibles pour un futur
  rééquilibrage du moteur de saison.

## Pépites des petits clubs : valorisées et débauchées à prix d'or (28/12/2026)

- **Prime pépite renforcée dans la valeur marchande** : un jeune de
  **21 ans ou moins à 16+ de potentiel** voit sa valeur décoller
  (`1 + (potentiel−14) × (0,10 + 0,012 × division basse) + écart de
  potentiel`). Une pépite niveau 10 / potentiel 19 en Ligue 6 passe
  ainsi à ~32 500 € contre ~14 500 € pour un joueur ordinaire du même
  âge (**×2,24**). Le potentiel paie, la division ne pénalise plus les
  wonderkids.
- **Prix demandé surcoté** : `player_ask_price` applique +31 % sur une
  pépite (×1,12 + 0,015 × marge de potentiel) — le club formateur ne
  brade pas son talent.
- **Offres de débauchage au manager** : quand le manager a une pépite
  non listée, les **clubs moyens/gros** (division ≤ 4 de préférence,
  pondérés par réputation/budget) viennent la chiper avec une offre
  « pépite » de **+45 % à +120 %** de sa valeur (min 25 000 €), plus
  souvent (tous les 8 jours au lieu de 18) ; offre « Offre pépite » dans
  la messagerie, écho dans les news.
- **Débauchage IA-IA** : le marché secondaire fait désormais aussi
  partir les pépites des clubs IA des divisions basses vers les clubs
  moyens/gros (division strictement meilleure, réputation supérieure,
  budget solide, même hors liste) avec une offre de **+60 % à +130 %**
  et la clause de revente appliquée ; journalisé « Débauchage ».
- **Test dédié** `test_wonderkid_poaching` (valorisation, prix demandé,
  offre de débauchage manager, débauchage IA-IA budgets conservés) —
  141 suites au total.

## Économie plus vivante, petits clubs qui grandissent, nouvelle génération (28/12/2026)

- **Dotations TV revalorisées et plus progressives** : 7 000 € + 8 000 €
  par division d'écart — **15 000 €/mois en L6** (contre 10 500 €) et
  55 000 € en L1 (contre 43 000 €), créditées le 1er du mois ; l'estimation
  de santé financière lit exactement la même fonction.
- **Primes de saison relevées** : prime de classement L6 **5 000 €** (au
  lieu de 2 500), montée L6→L5 **55 000 €** (au lieu de 40 000), prime de
  parachute L6 10 000 € — les petits clubs encaissent davantage chaque
  saison pour investir dans leurs structures et leur centre.
- **Recettes locales quotidiennes** un peu plus présentes (10 % de chance
  contre 8 %, base +20 %) et barème des droits TV unifié.
- **Les clubs IA des divisions basses dégagent enfin un excédent** :
  plancher de revenus mensuels relevé (38 000 € au lieu de 28 000) — un
  club de L6 type passe de ~0 à **+7 000 €/mois**, accumule et peut
  acheter les pépites des autres clubs (le marché tourne).
- **Nouvelle génération annuelle** : chaque intersaison, **2 à 4 nouveaux
  joueurs** de 15-17 ans entrent dans le monde du futsal (moitié libres,
  moitié dans un club IA). Potentiel à longue queue : ~94 % d'espoirs
  moyens (15-17) et **~7 % de très grands talents (19-20)** — rares mais
  possibles chaque année, à dénicher au scouting, signer jeune et
  revendre : la prime pépite fait le reste. Annonce « Nouvelle génération »
  dans les news, sans nommer les talents.
- **Test dédié** `test_economy_growth` (TV, primes, excédent IA L6,
  40 saisons de nouvelle génération avec superstars rares) — 144 suites
  au total.

## Partenariats repensés : liste courte, aide annuelle fixe automatique (28/12/2026)

- **Dialogue fiabilisé et allégé** : fini le combo de tous les clubs (50+) ;
  le dialogue affiche une **courte liste de 10 clubs pertinents** (sélection
  par clic, double-clic ou bouton **VALIDER LE PARTENARIAT**, club
  présélectionné, aperçu de l'aide annuelle avant de signer).
- **Gros ↔ petits** : un petit club (L4-L6) se voit proposer d'abord les
  **grands clubs** susceptibles de l'aider ; un gros club (L1-L2) se voit
  proposer d'abord des **petits clubs à parrainer** ; un club de L3 voit
  les deux. Le sens de l'aide est automatique.
- **Aide annuelle FIXE intégrée au partenariat** : plus de bouton
  « VERSER L'AIDE ». Le plus grand club verse chaque fin de saison un
  montant fixe au plus petit (barème par division du grand club : 90 k€
  L1 → 28 k€ L4, × type de partenariat : sportif ×0,75, complet ×1,0,
  financier ×1,25, +15 % par division d'écart). Exemple : L1 → L6
  financier = **180 000 €/an**. Un petit club en L6 reçoit donc
  automatiquement 108-180 k€/an d'un grand club partenaire ; un grand
  club qui parraine un petit club verse l'aide (mécénat : réputation +1/+2
  par saison). Versement idempotent (une fois par saison), colonne
  **AIDE / AN** dans le tableau (+/− montant), migration automatique des
  anciens partenariats (colonnes ajoutées, montant calculé).
- **Tests** : `test_club_partnerships` réécrit autour de l'aide annuelle
  fixe (versement dans les deux sens, idempotence, liste courte, dialogue
  validable, migration d'ancien schéma) — 144 suites au total.

## Fiches joueurs défilables, potentiel secret, Effectif épuré (28/12/2026)

- **Ascenseur des fiches joueurs réparé** : le dialogue est désormais borné
  à la hauteur utile de l'écran (marge de 56 px, recentré), y compris sur
  portable 1366×768 ou en mise à l'échelle 125-150 % où il débordait sous
  la barre des tâches. Le contenu qui dépasse défile alors normalement dans
  chaque onglet (PROFIL, ATTRIBUTS, STATISTIQUES, CARRIÈRE, GESTION) ; les
  barres de défilement des onglets et de CARRIÈRE partagent le même style
  sobre. Test : dialogue réduit à 430 px → l'ascenseur descend jusqu'au bas.
- **Potentiel réservé à notre équipe, en étoiles seules** : fini les
  « 16/20 » de potentiel. Pour les joueurs de notre effectif, le potentiel
  s'affiche uniquement en étoiles (fiche joueur, tableau Effectif, cartes,
  barre de sélection sous le tableau, centre de formation). Pour tous les
  autres clubs, le potentiel est **masqué** : plus de bloc POTENTIEL dans
  la fiche joueur, « — » dans le tableau du marché et des cibles de prêt
  des partenaires, mention « Potentiel masqué » dans le détail marché, et
  plus de valeur de potentiel dans les rapports de scouting des joueurs
  adverses.
- **Page Effectif revue** : le grand panneau « fiche express » avec ses
  six barres de statistiques au-dessus du tableau est supprimé (il faisait
  doublon avec les colonnes TEC/PAS/FIN/DÉF/G/END et encombrait l'écran).
  À la place, une **barre de sélection compacte SOUS le tableau** affiche
  l'avatar, le nom, le niveau et le potentiel en étoiles, la forme, le
  moral, le contrat et le salaire, avec le bouton **FICHE COMPLÈTE →**.
  Le tableau gagne de la hauteur, la colonne POT (étoiles) est élargie à
  72 px (y compris sur les anciennes largeurs mémorisées) et l'option
  « Personnaliser » pilote cette barre de sélection.
- **Tests** : `test_player_profile_tabs`, `test_roster_ux`,
  `test_squad_audit`, `test_immersive_polish`, `test_images_audit`,
  `test_visual_glitches` mis à jour et PASS, plus suites voisines
  (`test_loan_profiles`, `test_loan_tracking`, `test_market_sort`,
  `test_market_columns`, `test_ui_responsive_polish`,
  `test_contract_renewal`, `test_hidden_scouting`).

## Rééquilibrage v7 : montée éclair corrigée, gros club Équilibre stabilisé (28/12/2026)

- **Garde-fou d'effectif assaini** (`squad_engine.maintain_minimum_squad`) :
  quand un club passe sous 12 joueurs en fin de saison, il ne recrute plus
  les stars du marché libre (L20 à 9 000 €/mois) sans tenir compte de sa
  division ni de sa trésorerie. Les recrues sont filtrées par niveau
  (plafond lié à la division et à la réputation), salaire abordable
  (6 mois de couverture) et signées pour **2 ans minimum**. C'était la
  principale cause des montées L6 → L1 en 5-7 saisons.
- **Marché libre réparé** (`ensure_free_agents`) : il **génère de vrais
  joueurs libres** au lieu de casser arbitrairement des contrats en cours
  dans les clubs IA (« Fin de contrat — redevient libre » en pleine saison).
- **Académie viable en Ligue 1** : potentiel moyen des centres d'élite
  relevé de 13,5 à **14,4/20** (base 9,8 / span 4,6) — les centres de
  formation redeviennent un modèle compétitif au plus haut niveau.
- **Simulateur aligné sur le vrai moteur** : prolongations réellement
  validées (statut `waiting` + `process_due_manager_messages`), plafond
  salarial réel `wage_budget` (314 k€ en L1 au lieu de 95 k€), arrivées
  différées comptées dans l'effectif, prolongations sécurisées avant les
  chantiers, ventes encadrées (âge minimal, noyau protégé, marge
  d'effectif). Comparaison des itérations v3 → v4 → v5 → v6 → v7.
- **Résultats v7 (9 carrières × 10 saisons, 90 saisons, 0 erreur,
  5,14 buts/match)** :
  - Petit club : Formation **L6 → L3** (4 montées, 1 titre) ; Équilibre
    **L6 → L6** (3 montées / 3 relégations, alternance L5/L6) ; Stars
    **L6 → L3** (5 montées, 4 titres, 13,76 de niveau final). Plus aucune
    montée éclair vers la L1.
  - Club moyen : Formation **L3 → L2** (2 montées, 14,21 de niveau) ;
    Équilibre **L3 → L2** (4 montées / 4 relégations) ; Stars **L3 → L1**
    (2 montées, 1 titre, 15,00 de niveau).
  - Gros club : Formation **L1 → L1** (3 titres, rang moyen 31 %) ;
    Équilibre **L1 → L1** (0 relégation, rang moyen 53 % — l'effondrement
    en L5 a disparu) ; Stars **L1 → L1** (6 titres, 16,89 de niveau).
  - Global : 138 transferts payants (22,86 M€), 130 promotions académiques,
    13 signatures libres/appoint (contre 163 en v3), 113 produits académie
    dans les effectifs finaux, 0 trésorerie négative, 0 gel de transferts.
- **Livrables régénérés** : `rapports_tests/Rapport_tests_9_carrieres_10_saisons.xlsx`
  (25 feuilles), PDF, `rapports_tests/README.md`, 9 sauvegardes
  `*_10saisons.db` (+ copies `data/saves/Test10Saisons_*.db` vérifiées).
- **Tests** : nouvelle suite `tests/test_squad_balance.py` (garde-fou L6
  sans star + marché libre sans rupture de contrat) — **144 suites**,
  `RESULT: ALL OK`, `data/error.log` 0 octet.

## Dialogues sans cadre : ascenseurs, listes et menus déroulants réparés (28/12/2026)

- **Ascenseur des fiches joueurs / dialogues** : cliquer ou tirer la barre
  de défilement déplaçait tout le dialogue au lieu de faire défiler la page.
  Le filtre de déplacement des `GameDialog` s'installait en effet sur les
  ascenseurs, les viewports de listes/tableaux et le popup des listes
  déroulantes. Il ignore désormais tous les contrôles interactifs et leurs
  descendants (`QScrollArea`, `QScrollBar`, `QAbstractItemView`, `QComboBox`,
  etc.) ; le déplacement par le fond/les en-têtes reste disponible.
- **Menus déroulants et listes des partenariats** : on pouvait ouvrir le
  menu TYPE ou cliquer un club sans que la sélection ne se valide. Le même
  filtre interceptait les clics sur le popup et la liste ; corrigé pour tous
  les dialogues (partenariats, fiches joueurs/clubs, contrats, options…).
  Le popup `GameComboBox` n'est plus reconstruit par `setWindowFlags()`
  alors qu'il est visible (ce qui lui faisait perdre son grab souris).
- **Test dédié** `tests/test_dialog_mouse_events.py` : dialogue générique
  (ascenseur, liste, combo), vraie fiche joueur (ascenseur sans déplacement
  de fenêtre), vrai dialogue Partenariats (liste + menu TYPE + bouton
  VALIDER créent le partenariat à la souris) — **144 suites** au total.

## Chantier 1 — Audit et robustesse de l'interface (28/12/2026)

- **Audit souris/clavier de tous les dialogues réels** : Options, contrat
  (contre-proposition et confirmation), colonnes de l'effectif, fiche club,
  fiche joueur, partenariats, prêt d'un joueur, dialogue générique.
- **Navigation clavier** : boutons par défaut sur les dialogues principaux,
  **Entrée** valide depuis les champs (hors zones multilignes et popups),
  **Échap** ferme/annule partout, chaîne Tab vérifiée, focus visible renforcé
  (boutons, cases, listes, tableaux).
- **Tailles d'écran** : vérification des 14 pages en **1280×720, 1366×768,
  1600×900 et 1920×1080** — aucun débordement horizontal ni texte tronqué ;
  tous les dialogues sans cadre sont bornés à l'écran utile (petits écrans et
  mise à l'échelle Windows).
- **Infobulles et libellés** : infobulles ajoutées sur les boutons d'effacement
  des recherches, les flèches de période du calendrier d'entraînement, les
  vitesses de match et les cases de colonnes ; audit automatique des boutons
  icône/courts sur les 14 pages.
- **Tests étendus** : `test_dialog_mouse_events.py` (8 scénarios réels) et
  `test_ui_responsive_polish.py` (4 tailles + infobulles).
- **Livrable** : `AUDIT_UI.md` (périmètre, résultats, corrections).

## Chantier 2 — Centre de match et rendu 3D (28/12/2026)

- **Caméras TV / TACTIQUE / DERRIÈRE LE BUT** : la caméra `TV` remplace
  l'ancienne vue `BORD DE SALLE` (alias `bord` conservé) avec un cadrage
  broadcast plus bas que la tactique, un panoramique qui suit le ballon et
  l'action, et un zoom progressif sous tension. Les trois vues gardent leurs
  transitions douces (interpolation œil/cible/FOV, indicateur de transition
  borné) sans jamais toucher à `match_state`.
- **Replays et temps forts** : un tampon visuel circulaire borné (180 images,
  2,8 s max) enregistre en continu les poses des joueurs et du ballon.
  Chaque but, occasion (tir/arrêt) et carton déclenche une courte capture
  différée puis une **incrustation replay en ralenti ×0,55** sur le terrain
  (mini-terrain, joueurs, ballon, traînée, progression), qui s'efface seule.
  Bouton `↻ REPLAY` dans l'en-tête du terrain pour rejouer le dernier temps
  fort ; aucun replay en mode Texte ni pendant `FINIR`.
- **Rythme du direct lisible** : le ticker de commentaire utilise une file
  courte (les lignes de jeu courant ne s'écrasent plus en 4×/8× ; les temps
  forts — but, tir, carton, remplacement, consigne — passent devant), avec un
  liseré coloré par catégorie ; le journal complet reste dans l'onglet
  `COMMENTAIRE`.
- **Remplacements plus rapides** : le bouton `REMPLACER` ouvre un menu de
  **rotations conseillées** (gain de forme/qualité, un clic) et un choix
  manuel ; le dialogue trie les sortants les plus fatigués en tête,
  présélectionne le remplaçant conseillé et valide avec **Entrée**. Le joueur
  qui entre est immédiatement entouré/suivi sur le terrain (2D et 3D).
- **Consignes et cris plus directs** : choisir une consigne dans la liste
  l'applique immédiatement (5 min) sans second clic ; `APPLIQUER` reste
  disponible. Le terrain matérialise la consigne par un halo bref sur
  l'équipe concernée, en 2D comme en 3D, et le bandeau affiche `CONSIGNE`.
- **Optimisation 3D** : FBO de super-échantillonnage plafonné à 4 Mpx
  (~32 Mo max), ancien FBO libéré au redimensionnement, FBO relâché quand la
  vue 3D est masquée, ressources GPU libérées à la fermeture, signal
  `quality_changed` à chaque palier, rapport `quality_report()` (palier,
  finesse, frame pacing, FPS estimé, mémoire GPU, taille FBO, caméra).
- **Test dédié** : `tests/test_match_center_live.py` — caméras et transitions,
  replays (tampon, incrustation, lecture seule), file de commentaire,
  remplacements rapides/dialogue/feedback, consignes/cris, plafond VRAM et
  charge de **10 matchs visuels** avec tampon borné — **145 suites** au total.

## Chantier 3 — Tactiques et plan de match (28/12/2026)

- **Analyse de l'adversaire** : pour le prochain match, le plan de match lit
  l'identité tactique du club adverse (style, système, pressing, tempo), sa
  forme récente, son niveau estimé et son arme principale. Quatre familles de
  styles sont couvertes : possession patiente, pressing haut, contre-attaque
  et jeu équilibré.
- **Plan conseillé en un clic** : chaque style adverse propose un préréglage
  adapté avec un argumentaire court et deux points de vigilance :
  - contre une équipe de possession → **Pressing haut** ;
  - contre une équipe qui presse haut → **Possession** ;
  - contre une équipe de contre-attaque → **Possession** ;
  - contre un profil équilibré → **Équilibré**.
  Le bouton `PLAN DE MATCH` de la page Tactiques ouvre le dialogue : plan de
  départ, application immédiate du conseil et aperçu du plan complet.
- **Plan de match persistant** : la configuration est enregistrée dans la
  carrière (`meta.match_plan_config`) ; le bouton affiche `PLAN DE MATCH • AUTO`
  quand les ajustements automatiques sont actifs. L'avant-match rappelle le
  plan conseillé et le plan enregistré, avec accès direct au dialogue.
- **Ajustements automatiques en direct** : trois règles activables —
  `MENÉS AU SCORE` (2 buts d'écart, ou après la 25e minute),
  `EN TÊTE AU SCORE` (2 buts d'avance, ou après la 30e minute) et
  `FIN DE MATCH SERRÉE` (6 dernières minutes à égalité ou à −1). Chaque règle
  applique une consigne du direct (5 min) via la mécanique existante, une
  seule fois par scénario et par match, sans écraser une consigne manuelle en
  cours ; le terrain reçoit le halo d'équipe et le bandeau `CONSIGNE`.
- **Rapport de match** : le bloc `PLAN DE MATCH` indique aussi les ajustements
  automatiques déclenchés (minute, scénario, consigne).
- **Test dédié** : `tests/test_match_plan_tactics.py` — recommandations par
  style, normalisation/persistance, dialogue et conseil en un clic, avant-match,
  déclenchements automatiques (menés / en tête / fin serrée), non-écrasement
  d'une consigne manuelle, auto désactivé par défaut et rapport — **146 suites**
  au total.

## Retours match : bande-son v5, buts lisibles en 8× et mouvements 3D (28/12/2026)

- **Bande-son du match entièrement revue (v5, 10 sons locaux)** : foule
  d'ambiance plus chaude et moins soufflée (boucle 8 s sans raccord), but
  organique (clameur vocale, claps denses, corne de salle grave, filet) sans
  fanfare criarde, sifflet à pois adouci, klaxon de salle moins agressif,
  frappe/passe/arrêt/poteau retravaillés (touches feutrées), applaudissements
  et réaction « oh » de la salle. Mixage : gains par son, 2–3 voix simultanées
  pour les sons courts (plus de coupure), atténuation passagère de l'ambiance
  sous le but, anti-mitraillette des passes (coupées en 4×/8× et espacées).
- **But en 8× / moments clés plus lisibles** : le temps bloqué du but passe à
  **6,8 s** et la reprise en mode Moments clés utilise une fenêtre dédiée de
  **5,8 s** à **1 200 ms/tick** (au lieu de 3,2 s / 900 ms), puis reprend
  l'accélération. Le replay de but démarre à 0,95 s avec fondu d'apparition, et
  les bascules 2D ↔ 3D sont enveloppées d'un **fondu de 300 ms** (image de
  l'ancienne vue estompée) pour éviter toute coupure brutale.
- **Rendu 3D du jeu plus vivant** :
  - orientation corporelle lissée et inclinaison dans les virages
    (`face_angle`, `turn_lean`), cadence de course calée sur la vitesse réelle
    (`run_phase`, `run_intensity`) et balancement du buste ;
  - **passes** : geste latéral dédié, tracé lumineux pointillé au sol vers le
    point de chute, halo de contrôle du receveur et animation d'amortissement ;
  - **récupérations** : duel à deux joueurs (le récupérateur ET le défenseur
    adverse convergent vers le ballon), appuis fléchis, jambe tendue, anneaux
    de duel au sol et orientation progressive.
- **Test dédié** : `tests/test_match_sound_motion.py` (spectres/équilibre v5,
  boucle foule, attaque/retombée du but, anti-mitraillette, but 8×, fondu
  2D/3D, tracé de passe, contrôle et duel 3D) — **147 suites** au total.

## Chantier 4 — Messagerie et presse (28/12/2026)

- **États fiables** : les messages d'information (presse, vie du club, rapports,
  saisons, système) ne sont plus affichés « À TRAITER » ni « EN ATTENTE » et ne
  bloquent plus l'avancée de journée ; les nouveaux messages presse et briefs
  club sont enregistrés comme traités. Le tri Prioritaire place les vraies
  décisions en tête.
- **Recherche enrichie** : expéditeur, adresse, rédaction, date (ISO ou
  française), joueur, club et catégorie ; plusieurs mots et accents ignorés.
- **Presse signée** : chaque article (synthèse, rumeur, avant-match de la veille,
  écho de conférence) a un journaliste et une rédaction issus de
  `PRESS_JOURNALISTS`, affichés comme expéditeur et dans la fiche (`SIGNATURE`,
  `RÉDACTION`, `RUBRIQUE`, `RELATION PRESSE`). Un article avant-match est généré
  la veille des rencontres quand l'option Presse est active, sans doublon.
- **Relation presse et mémoire** : `media_relation` conservée et libellée
  (`Bienveillante`, `Favorable`, `Neutre`, `Fragile`, `Hostile`) ; une relation
  propre à chaque journaliste (`press_journalist_*`, départ 50) évolue à chaque
  réponse de conférence et s'affiche dans la confiance du journaliste.
- **Purge et archivage sûrs** : « Purger la boîte » ne supprime plus les offres
  fraîches ni les dossiers en attente ; l'archivage automatique laisse partir
  les informations lues (même ancien statut) et protège les vrais dossiers.
- **Historique modernisé** : lecteur sans emoji avec recherche, liste
  expéditeur/type/date et panneau de lecture détaillé (reçu/archivé).
- **Test dédié** : `tests/test_messaging_press_polish.py` — états, purge,
  recherche enrichie, article signé, avant-match dédoublonné, relation et
  libellés, mémoire des journalistes en conférence, archivage ciblé et
  historique — **148 suites** au total.

## Chantier 5 — Transferts, marché et agents (28/12/2026)

- **Agents de joueurs** (`agents.py`) : un agent stable par joueur (nom,
  agence, style exigeant / ferme / négociateur / arrangeant / opportuniste),
  des exigences salariales et de prix variables, et une **relation de
  confiance** persistante (`agent_relation_<id>`) qui évolue avec les
  négociations et s'affiche dans le panneau marché et les contrats.
- **Négociations plus riches** : paiement en **2 ou 3 échéances** (première
  part à la signature, échéances mensuelles suivies et payées par le journal),
  **clause de revente** négociée (pourcentage reversé au club vendeur lors
  d'une revente ultérieure), **échange** avec un joueur de l'effectif intégré
  à l'indemnité, et **prêt avec option d'achat** (levée manuelle depuis
  l'onglet Prêts pour un prêt entrant, exercice automatique en fin de saison
  pour un prêt sortant si le club emprunteur en a les moyens).
- **Marché plus lisible** : fenêtre de mercato avec phase, jour de fermeture
  ou d'ouverture et compte à rebours (`J-36`, `J-78`), clubs rivaux listés
  dans le dossier d'offre et affichés dans le panneau.
- **Shortlist et scouting** : alertes automatiques de variation de valeur et
  de progression de connaissance (`shortlist_alert`, sans doublon), et
  **comparatif des cibles épinglées** (club, poste, niveau estimé,
  connaissance, valeur, écart, agent, confiance).
- **Test dédié** : `tests/test_transfer_market_agents.py` — agents, fenêtre,
  échéances et clause, échange, prêts avec option (entrant et sortant),
  alertes/comparatif shortlist et concurrence — **149 suites** au total.

## Chantier 6 — Académie et formation (28/12/2026)

- **Fiche parcours du jeune** : le bouton `PARCOURS` (ou un double-clic sur un
  jeune du centre) ouvre une fiche dédiée : avatar, poste, âge, stade de
  formation (`DÉCOUVERTE`, `PROGRESSION`, `PRÉ-GROUPE`, `SENIOR`), étoiles
  niveau/potentiel et estimation du prochain point d'attribut.
- **Plan de progression et tuteur** : quatre plans (`Équilibré`,
  `Technique & passe`, `Physique & endurance`, `Mental & placement`) sont
  persistés dans `meta` (`youth_plan_<id>`) et modulent réellement les poids
  d'attributs et la vitesse de développement hebdomadaire (`academy_plus.py`,
  +2,5 à +3 %). Un **tuteur senior** (24 ans ou plus, même club, autre joueur)
  est persisté (`youth_tutor_<id>`) et ajoute +4 % par semaine au jeune suivi.
  La fiche donne aussi accès au **prêt formateur** avec les mêmes garde-fous
  que les prêts sortants (bouton désactivé et raison affichée sinon).
- **Promotions narratives** : chaque promotion enregistre un rapport
  `academy_promo_report_<saison>` (humeur de génération `Année faste`,
  `Génération équilibrée` ou `Année creuse`, note du centre, taux attendu de
  talents 17+ et joueurs réels). Le panneau des promotions compare attentes et
  observations (`x/y talent(s) 17+ attendu ≈ z %`) et affiche un statut
  (`Pépite confirmée`, `Réussite`, `En formation`, `Départ / échec`,
  `Promotion dispersée`) ; la news de promotion mentionne l'humeur et l'écart
  attendu/observé.
- **Centre de formation plus lisible** : ligne de **projection des niveaux 1 à
  8** (`academy_projection_table` : note estimée, chances 17+, facteur
  académie, facteur U18), ligne des **bonus cumulés des projets** (progression
  jeunes, détection, projets livrés avec leur niveau) et effets par niveau
  visibles sur la page.
- **Équilibre du petit club** : une **enveloppe de maintien** est versée à
  chaque club promu (`PROMOTION_STABILITY_AIDE` : 110 k€ depuis la L6, 180 k€
  depuis la L5, 260 k€ depuis la L4, 360 k€ depuis la L3, 520 k€ depuis la L2 ;
  `award_promotion_stability`) avec écriture budget, journal club 1
  (`finance_tx`) et news. Dans le simulateur de carrière, la stratégie
  Équilibre consacre la première saison après une montée au renfort de
  l'effectif (`promo_grace` : chantiers secondaires suspendus, réserve
  allégée) au lieu de repartir immédiatement dans des chantiers. Les zones de
  montée/descente restent inchangées (top 2 / bottom 2 par division).
- **Test dédié** : `tests/test_academy_pathway.py` — parcours/tuteur/plan,
  effet réel sur le développement, rapport et narratif de promotion,
  projections/bonus du centre, enveloppe de maintien et mini-simulation de
  progression sur 18 semaines — **150 suites** au total.

## Chantier 7 — Staff et entraînement (28/12/2026)

- **Semaines types** : bouton `SEMAINES TYPES` dans l'en-tête de la page
  Entraînement ; dialogue pour enregistrer la semaine sélectionnée
  (lundi→dimanche, 7 jours activité + intensité) sous un nom, l'appliquer à
  une autre semaine ou la supprimer (`staff_plus.py`, persistance
  `meta.training_week_templates`, 8 modèles maximum). L'application respecte
  les jours passés et les séances déjà terminées.
- **Charge par joueur et alertes** : chaque carte de l'onglet Individuel
  affiche une jauge `CHARGE x/20` calculée selon la charge de la semaine,
  l'âge et la forme (`player_load_index`) ; les statuts
  `BLESSÉ`, `FATIGUE`, `SURCHARGE`, `CHARGE HAUTE`, `VIGILANCE`, `JEUNE` ou
  `OK` sont affichés avec un conseil en infobulle. Une pastille
  `ALERTES : n` résume l'effectif dans l'onglet Individuel et le bandeau de
  retour de la page 2 semaines liste les joueurs concernés.
- **Fiches de rôle du staff** : panneau `FICHE DE RÔLE` dans la page Personnel
  du club (sélecteur des 8 rôles) avec missions concrètes, effets chiffrés
  actuels et au niveau suivant, salaire, coût et durée de formation continue,
  et nombre de formations suivies (`meta.staff_formations_done_<rôle>`).
- **Compte-rendu hebdomadaire des délégations** : chaque lundi, dès qu'une
  tâche est déléguée, le staff publie un message « Compte-rendu du staff »
  (adjoint, séances d'entraînement programmées, tarif de billetterie, veille
  du marché et cibles ajoutées) ; le dernier compte-rendu reste lisible dans
  l'onglet DÉLÉGATIONS.
- **Test dédié** : `tests/test_staff_training_workshop.py` — semaines types
  (validation, sauvegarde, application, jour terminé préservé, suppression),
  charge/alertes par joueur, fiches de rôle et formation continue, compte-rendu
  hebdomadaire sans doublon — **151 suites** au total.

## Chantier 8 — Économie et infrastructures (28/12/2026)

- **Tableau de bord financier** : bouton `TABLEAU DE BORD MENSUEL` dans la vue
  d'ensemble Finances ; dialogue avec **recettes/dépenses/net par mois** (6
  derniers mois), **budget prévisionnel** jusqu'à la fin de saison, synthèse du
  net mensuel estimé et **alertes** (`Trésorerie négative`, `Trésorerie
  critique`, `Déficit mensuel`, `Masse salariale élevée`, `Budget prévisionnel
  négatif`). Un badge d'alerte coloré s'affiche dans l'en-tête de la vue
  d'ensemble (`economy_plus.py`, `finance_dashboard_data`).
- **Billetterie dynamique** : bouton `PRIX DYNAMIQUE : ON/OFF` dans
  l'Exploitation ; une fois activé, le tarif conseillé s'adapte à l'affiche
  (adversaire plus fort, derby) et `apply_dynamic_ticket_price` l'applique une
  fois par rencontre à domicile avant le règlement (`meta.dynamic_ticket_pricing`,
  `dynamic_price_fixture`).
- **Abonnements saison** : carte dédiée dans `LEVIERS DE DÉVELOPPEMENT`
  (prix 40–260 €, estimation d'abonnés/recette, campagne unique par saison) ;
  `launch_season_ticket_campaign` encaisse la recette (`finance_tx` catégorie
  `Abonnements`), trace les `meta.season_ticket_*` et ajoute +5 de confiance
  des supporters.
- **Boutique en ligne** : ouverture payante (30 k€ dégressif selon la division)
  si la boutique physique existe ; `open_online_shop` enregistre
  `meta.shop_online` et `process_facility_revenue` verse chaque lundi les ventes
  web (`online_shop_weekly`, aussi intégrées à `estimate_monthly_finance`).
- **Événement de la salle** : gala ponctuel unique par saison si la salle
  d'événements est construite (`organize_events_gala`), avec participants,
  recette brute/coût/net calculés par `events_gala_offer` et écriture
  `finance_tx` catégorie `Événements`.
- **Plan des chantiers** : bouton `PLAN • n` dans Infrastructure → Gestion et
  dialogue de planification (ajout depuis un catalogue, priorités ↑/↓,
  retrait, impact **sportif** et **recettes** chiffré pour chaque chantier) ;
  persistance `meta.facility_plan`. Chaque jour, `process_facility_projects`
  lance automatiquement le premier chantier planifié faisable selon les places
  disponibles et le budget (`auto_start_planned_projects`), trace la dépense et
  la news, et retire les entrées périmées (niveau déjà atteint).
- **Test dédié** : `tests/test_economy_infrastructure_plus.py` — module pur,
  tableau de bord/alertes, prix dynamique, abonnements, boutique en ligne,
  gala, plan de chantiers priorisé et auto-lancement après livraison —
  **152 suites** au total.

## Moteur de rendu 3D réaliste — Phase 3 (29/12/2026)

- **Nouveau moteur ModernGL** (`match_render/`) dans le Centre de match :
  rendu PBR (albedo/normal/roughness procéduraux pour le parquet, panneaux LED
  texte, ballon), éclairage direct + lumières de salle, ombres portées PCF,
  cible HDR et post-traitement ACES/gamma/vignette, faisceaux de projecteurs
  additifs, public instancié, filets et buts, bancs.
- **Personnages athlétiques lisses** : joueurs et arbitres instanciés
  (capsules/sphères, ~350 instances) avec maillots aux couleurs des clubs,
  manches, chaussettes, crampons, gants du gardien, cheveux/carnations variés
  et animations procédurales (course avec phase d'appui, frappe, passe, duel,
  réception, plongeon du gardien, célébration, capitaine). La couche
  `characters.py` est isolée pour accueillir des modèles glTF squelettés en
  Phase 4.
- **Six caméras** : les trois vues de retransmission historiques (`TACTIQUE`,
  `TV`, `DERRIÈRE LE BUT`) plus `PANORAMIQUE`, `BALLON` et `CÉLÉBRATION`,
  transitions amorties, réalisateur qui suit ballon/action/tension et tremblement
  au but. Les alias (`bord`, `derriere`…) restent pris en charge.
- **Intégration sans rupture** : `MatchPitchView` utilise
  `ModernPitch3DView` par défaut et conserve toute sa façade (overlay HUD
  allégé en mode moderne car éclairage/vignette/LED/sponsors sont rendus en
  3D, portail 1×/2×, moments clés, buts, repli 2D). Le moteur legacy reste
  accessible via `FM2027_LEGACY_3D=1` ; en cas d'échec ModernGL/OpenGL, le
  repli 2D automatique est déclenché comme avant.
- **Performance et VRAM** : ~60 fps hors overlay et ~40 fps avec HUD complet
  sur Intel UHD Graphics à 1280×720 (3,6 ms CPU/image), qualité adaptative
  3 paliers (échelle de rendu et ombre), cible plafonnée à 4 Mpx, libération
  GPU à la fermeture (~38–42 Mo utilisés).
- **Documentation** : `ARCHITECTURE_3D.md` (modules, flux, performances,
  feuille de route Phases 4–6).
- **Test dédié** : `tests/test_modern_render_phase3.py` — `MatchFrame`
  immuable/lecture seule, caméras, assets PBR, personnages instanciés, API et
  rendu natif ModernGL (ou repli 2D vérifié) — **153 suites** au total.
- `requirements.txt` : ajout de `moderngl>=5.10` et `numpy>=1.26`.

## Moteur de rendu 3D — Phase 4 : personnages squelettés, glTF et physique ballon (29/12/2026)

- **Personnages humanoïdes lisses skinnés** (`match_render/humanoid.py`,
  `humanoid_anim.py`) : un maillage unique par personnage (1 808 sommets,
  2 878 triangles) profilé par sections anatomiques (torse, taille, cou,
  tête avec nez/oreilles/yeux/chevelure, bras, mains avec pouce, jambes,
  chaussettes, chaussures et semelles), normales lissées, 17 os et 4
  influences par sommet, matières par sommet (peau, cheveux, maillot, short,
  chaussettes, chaussures, finitions, gants, semelle, brassard de capitaine).
  Remplace les capsules/sphères instanciées de la Phase 3 (conservées en repli
  si le pipeline skinné échoue).
- **Rig et animations procédurales vectorisées** : squelette 17 os (hanches,
  colonne, poitrine, cou, tête, bras/avant-bras/mains, cuisses/tibias/pieds) ;
  calcul batch de toutes les matrices d'os en ~0,8 ms par image pour 12
  personnages ; animations : repos avec respiration, course/sprint avec
  foulée, bras opposés, inclinaison et rebond, passe, frappe, duel, contrôle,
  gardien en garde et plongeon latéral, célébration bras levés, arbitre en
  noir/jaune. Skinning 100 % GPU (programmes dédiés + passe d'ombre).
- **Pipeline glTF 2.0 / GLB** (`match_render/gltf.py`) : export/import du
  personnage skinné (POSITION, NORMAL, TEXCOORD_0 = matière, JOINTS_0,
  WEIGHTS_0, indices, skin 17 os avec `inverseBindMatrices`) ; l'asset
  `assets/models/humanoid.glb` (115 Ko) est chargé par le renderer et le
  maillage procédural sert de repli automatique. Aller-retour exact vérifié
  par les tests ; tout GLB invalide ou squelette incomplet est rejeté.
- **Physique visuelle du ballon** (`match_render/ball_physics.py`) :
  gravité 9,81 m/s², rebond amorti (restitution 0,52) déclenché sur les
  impacts, avance prédictive bornée (≤ 0,26 m) sur les ballons rapides, léger
  effet de courbe type Magnus, traînée de vitesse additive, écrasement au
  rebond, anneau de rebond et resynchronisation propre sur téléportation.
  Couche purement visuelle : `match_state` n'est jamais modifié, l'écart au
  ballon simulé reste borné.
- **Performance** : ~62 fps à 1280×720 avec ou sans HUD complet sur Intel UHD
  Graphics (contre ~40 fps avec HUD en Phase 3), ~41,9 Mo GPU.
- **Test dédié** : `tests/test_modern_render_phase4.py` — GLB/glTF (en-tête,
  skin 17 os, attributs, aller-retour), qualité du maillage, animations
  distinctes et budget CPU, physique du ballon, rendu natif skinné (ou repli
  2D vérifié) — **154 suites** au total.
- **Régénérer l'asset** : `python -c "from match_render.humanoid import
  export_humanoid_glb; export_humanoid_glb()"`.

## Moteur de rendu 3D — Phase 5 : réalisation TV, post-traitement et replay 3D (29/12/2026)

- **Réalisateur TV automatique** (`match_render/director.py`) : nouveau mode
  caméra `RÉALISATION TV` (alias `auto`, `réalisateur`, `director`), 4e vue du
  bouton `CAMÉRA` (le cycle historique à 3 vues de `cycle_camera()` reste
  inchangé pour la compatibilité). Le réalisateur choisit chaque plan à partir
  du `MatchFrame` : but → `DERRIÈRE LE BUT` puis `CÉLÉBRATION` rapprochée ;
  tir/plongeon ou ballon dans le dernier tiers → `DERRIÈRE LE BUT`/`BALLON` ;
  duel, passe, contrôle → `BALLON` ; plan d'ensemble `PANORAMIQUE` périodique
  (~21 s, 2,8 s) ; sinon `TV`. Durées minimales de plan (1,4 à 2,6 s) et
  priorités pour éviter les coupes frénétiques ; historique borné à 64 coupes
  et rapport `director_report()` (`shot`, `reason`, `cuts`, `history`).
- **Post-traitement avancé** : extraction des hautes lumières (seuil doux
  0,86) + flou gaussien séparable en quart de résolution (2 passes en profil
  cinéma, 1 en équilibré, coupé en performance) ajouté au HDR avant tone
  mapping ACES, lissage d'arêtes type FXAA sur l'image finale, grain
  filmique animé subtil, vignette et contraste existants. Le rapport
  `quality_report()["post_fx"]` indique `bloom`, `bloom_strength`, `fxaa`,
  `grain` et `quality`.
- **Profils graphiques** : `set_quality_profile()` — `auto` (adaptatif),
  `cinema`/`qualite` (palier 0 verrouillé : pleine résolution, bloom 0,50,
  FXAA, grain 0,012), `equilibre`/`balanced` (palier 1), `performance`
  (palier 2 : échelle 0,62, sans bloom ni FXAA). Le verrouillage est exposé
  dans `quality_report()` (`profile`, `quality_locked`).
- **Replay 3D en ralenti** : `MatchPitchView.play_replay_3d(clip)` /
  `stop_replay_3d()` (vue moderne : `play_replay`, `replay_active`,
  `replay_progress`, `replay_label`) rejoue les clips visuels
  `capture_replay()` du modèle 2D dans la scène 3D : `match_render/replay3d.py`
  reconstruit un `MatchFrame` synthétique interpolé (balle, joueurs, vitesses,
  course, traînée), caméra `CÉLÉBRATION` pour un but ou `BALLON` sinon, HUD
  live masqué et incrustation TV `● RALENTI` + libellé + barre de progression,
  fin automatique ou manuelle avec restauration de la caméra précédente.
  Le bouton `REPLAY` et les replays automatiques de l'application utilisent
  la 3D quand elle est active ; le replay 2D existant reste inchangé.
- **Performance** : ~62–63 fps à 1280×720 sur tous les paliers et avec HUD
  complet (Intel UHD Graphics), ~42 Mo GPU.
- **Test dédié** : `tests/test_modern_render_phase5.py` — règles du
  réalisateur et hystérésis, caméra/alias/cycle 4 vues, replay 3D (interpolation,
  bornes, frame intacte), profils graphiques verrouillés, vue native avec
  bloom/FXAA, réalisateur et replay 3D avec incrustation — **155 suites** au
  total.

## Moteur de rendu 3D — Phase 6 : finition et performance (29/12/2026)

- **Cache de la matrice d'ombre** : la lumière principale étant fixe, la
  matrice vue/projection orthographique est calculée une seule fois à la
  création de `MatchCamera` puis servie depuis le cache (au lieu de deux
  recalculs par image).
- **Cache des couleurs de kit** : `ModernRenderer._set_char_colors()` ne
  téléverse plus que les uniformes réellement modifiés entre deux
  personnages/images (10 écritures au premier tirage, 0 si inchangé, ~12 par
  image au lieu de 140 pour 14 personnages).
- **FX sans allocation par triangle** : `_build_fx_mesh()` construit une
  grille plate de tuples convertie une seule fois en `float32` (anneaux,
  traînée de balle, confettis) au lieu d'allouer un tableau numpy par
  triangle.
- **Gains mesurés** (sonde native Intel UHD Graphics, OpenGL 4.6, 1280×720) :
  rendu CPU total ~3,0 ms → ~2,2–2,3 ms par image ; construction d'image
  ~0,2 ms + animation des 12 personnages ~0,7–0,8 ms ; ~62–63 fps sur tous les
  paliers et avec le HUD complet. Scène et VRAM stables d'une image à l'autre
  (aucune reconstruction de scène par frame), libération GPU complète à la
  fermeture.
- **Audit visuel automatisé** : les 7 vues (`tactique`, `tv`, `but`,
  `panoramique`, `ballon`, `célébration`, `réalisation`) et les 4 profils
  graphiques (`cinema`, `equilibre`, `performance`, `auto`) produisent des
  images non nulles et variées ; personnages GLB skinnés, physique ballon,
  réalisateur et replay 3D restent actifs.
- **Test dédié** : `tests/test_modern_render_phase6.py` — cache d'ombre,
  FX plat (336 → 510 sommets avec traînée/rebond), cache de couleurs
  (10 → 0 → 2 écritures), budgets CPU (frame/anim/rendu direct), stabilité
  scène/VRAM, audit des 7 vues et 4 profils — **156 suites** au total.
- **Mission 3D Phases 1 à 6 terminée** : audit, architecture ModernGL,
  prototype PBR/caméras, personnages squelettés glTF/physique ballon,
  réalisation TV/post-traitement/replay 3D, finition et performance.

## Correctifs centre de match — score 3D à l'extérieur et ralentis (29/12/2026)

- **Score 3D orienté coach** : le mini-tableau d'affichage en haut de la vue 3D
  utilise désormais `_scoreboard_data(model)` / `Pitch2DWidget.coach_score()` :
  les slots du terrain étant orientés club du joueur (`h` = nous, `a` =
  adversaire) et `_score` restant le score moteur brut (`h` = domicile réel),
  les buts sont inversés quand le club du joueur joue à l'extérieur. Fini le
  « AF 1 — 7 AP » affiché à l'envers : on lit bien « AF 7 — 1 AP » (même
  convention que le bandeau de l'application). Le score brut du modèle reste
  inchangé.
- **Ralentis à ×0,5** : `REPLAY_SPEED = 0.5` (clips 2D `capture_replay`, buts
  et temps forts) et `DEFAULT_REPLAY_SPEED = 0.5` pour le replay 3D ; les
  anciens clips sans vitesse retombent aussi sur ×0,5. L'incrustation 3D
  affiche « RALENTI ×0,5 ».
- **Transitions douces live ↔ replay** : voile de fondu au noir court (0,32 s)
  autour du replay 3D (`replay_veil_alpha` : entrée depuis le noir, effacement
  progressif avant la fin, retour au direct en fondu), ce qui supprime la
  coupure brutale « tout → rien » au moment du but et au retour au jeu ; ajout
  d'un fondu de sortie de 0,28 s sur l'incrustation de replay 2D (en plus du
  fondu d'entrée existant).
- **Test dédié** : `tests/test_match_score_replay_fix.py` — score domicile /
  extérieur (données + vérification au pixel du mini-score 3D), vitesse ×0,5
  des clips et durées, courbe du voile de fondu, replay natif avec fondus —
  **157 suites** au total.

## Perfectionnement visuel du moteur 3D — Lots 1 à 3 (29/12/2026)

Suite à l'audit `AUDIT_VISUEL_3D.md`, les trois lots validés ont été livrés
sans refonte du moteur (mêmes façade `MatchPitchView`, repli 2D, physique
désolidarisée de `match_state` et architecture modulaire) :

- **Éclairage et matière** : environnement de salle analytique (IBL sans
  cubemap : plafond lumineux, tribunes, reflet du sol, bandes de néons),
  reflets spéculaires Fresnel sur sol/LED/peau/tissus, atténuation physique
  des lumières, rugosités retravaillées (tissu 0,72–0,78, peau 0,50, cheveux
  0,66, cuir 0,36) ; shadow map resserrée (frustum ±24/±15 m, 1536 px en
  cinéma, 1024 en équilibré, 512 en performance) ; occlusion de contact douce
  vectorisée sous les joueurs, arbitres et ballon ; étalonnage saturation
  1,07 / contraste 1,045.
- **Tenues, numéros et morphologies** : motifs de kit du club transmis à la 3D
  (vertical, horizontal, diagonal, damier, dégradé) appliqués en espace repos
  dans le shader skinné, écusson poitrine, bande latérale de short, **numéros
  de maillot** dans le dos via atlas de chiffres 0–9 avec contraste
  automatique selon la couleur du maillot, plis de tissu procéduraux discrets,
  brassard capitaine, variations morphologiques déterministes par joueur et
  par rôle (épaules, profondeur de torse, membres) via `uMorph`, gardiens en
  maillot uni.
- **Anatomie** (`humanoid.py`, GLB régénéré : 2 077 sommets, 3 316 triangles) :
  visage avec yeux blancs + pupilles, sourcils, bouche, nez, mâchoire/menton
  avancés, ligne de cheveux dégageant le front, oreilles ; mains à quatre
  doigts + pouce ; manches/épaules adoucies (fini l'effet épaulette) ;
  languette/lacets clairs sur les chaussures.
- **Comportements visuels** : regard et tête orientés vers le ballon (yaw et
  pitch limités, cou + tête), réactions des joueurs proches sur tir/ballon
  rapide, posture de disponibilité près du ballon, frustration des adversaires
  après un but encaissé (buste penché, tête basse, mains sur les hanches),
  trois variantes de célébration selon le joueur, arbitres qui suivent le
  ballon et pointent l'action.
- **Animations** : crossfades entre actions (0,15–0,24 s selon l'action),
  lissage d'orientation, inclinaison du buste selon l'accélération
  (départ/arrêt/changement de direction), **recalage automatique des pieds au
  sol** (IK analytique par matrice de pied, hors plongeon), course avec
  variations par joueur, pas latéraux et course arrière selon la vitesse
  relative au corps, frappe jambe gauche ou droite selon le joueur, gardien
  conservé.
- **Interaction ballon** : verrouillage du ballon au pied pendant l'armement
  d'une passe/frappe ou d'un contrôle (avance prédictive neutralisée), impulsion
  d'écrasement + anneau de poussière au contact, rebond/gravité/traînée
  existants ; ondulation du filet (anneaux) au moment du but.
- **Ambiance de salle** : public animé par shader (balancement permanent,
  excitation liée au jeu, sauts au but), flashs d'appareils photo dans les
  tribunes, panneaux LED 2048×128 à texte ajusté et défilant, ballon 1024×512,
  bancs vivants : **8 personnages de touche** skinnés (3 remplaçants + coach
  par équipe) qui regardent le ballon et réagissent aux actions/buts
  (`build_sideline_draws`, rendu par le renderer en plus des 12 acteurs).
- **Réalisation TV** : anticipation du ballon renforcée (±3,8 m, mélange
  ballon/acteur 58/42), **coupe franche** sur changement de plan en mode
  `RÉALISATION TV` (snap cinématique au lieu d'un glissement), durées minimales
  de plan allongées (TV 2,6 s, ballon/but 1,7 s), plan rapproché périodique
  d'entrejeu (toutes les 15 s), cadrage de célébration élargi (fini les
  joueurs coupés).
- **Replay 3D** : reconstitution des actions dans le ralenti (passe/frappe au
  contact du ballon, plongeon du gardien, célébrations en fin de but) au lieu
  d'un simple cycle course/repos ; vitesse ×0,5 et fondus conservés.
- **Performances mesurées** (Intel UHD, 1280×720, profil cinéma + HUD) :
  ~62–63 fps en palier 0, ~4,9–5,4 ms CPU/image, ~50,6 Mo GPU ; toujours
  ≥ 60 fps en usage normal.
- **Test dédié** : `tests/test_visual_realism_lots.py` (motifs, anatomie,
  regards/morphologies/célébrations/frustration, crossfade, recalage au sol,
  verrouillage ballon, staff de touche, replay enrichi, coupe franche, cache
  d'extras, vue native) — **158 suites** au total à l'issue du lot.
- **Profondeur de champ** : la cible HDR expose désormais sa profondeur en
  texture (`uDepth`, `uFocus`, `uNear/uFar`) ; le post-traitement applique un
  bokeh 7 taps sur les plans rapprochés (`BALLON` 0,55, `CÉLÉBRATION` 0,50,
  `DERRIÈRE LE BUT` 0,30, `PANORAMIQUE` 0,28) avec netteté conservée sur le
  sujet et flou progressif de l'arrière-plan ; coupée en tactique/TV et en
  profil performance (FXAA laissé actif quand pas de DOF).
- **Foule densifiée et variée** : ~16 350 triangles de public contre ~8 800
  (gradins du fond, côtés et tribune face caméra plus remplis, spectateurs
  debout avec bras levés pour les ultras, écharpes, couleurs/tailles/peaux
  variées), toujours animée par shader et réactive au but.
- Mesures complémentaires (palier 0 cinéma + HUD, 1280×720) : tactique/TV
  ~62,5 fps, ballon/célébration (DOF actif) ~62,5 fps, panoramique ~60,8 fps.
- Approfondissements possibles ultérieurs : flou de mouvement, assets 3D
  externes sous licence compatible.

## Correctifs de test — fin de match, joueurs, ballon et replay (30/12/2026)

- **Fin de match figée** : `Pitch2DWidget` possède un état gelé
  (`freeze_animation()` / `pause_for_match_end()`, `_frozen`) déclenché dès
  que `note_state` reçoit `finished` et par `finish_match()`
  (`self.match_pitch.pause_for_match_end()`) ; le timer d'animation 2D et le
  timer 3D sont arrêtés, aucun réveil (`_wake`, `set_force_animate`,
  `showEvent`, bascule 2D/3D) n'est possible tant qu'un nouveau match n'a pas
  appelé `reset_teams()`. `MatchPitchView` expose la même façade
  (`pause_for_match_end`, `_match_frozen`), et `hideEvent` 2D coupe aussi le
  timer quand la vue est masquée : plus de match 2D qui tourne en fond
  derrière les écrans de fin de match.
- **Silhouettes retravaillées** : torse/épaules/bras/jambes affinés dans
  `humanoid.py` (pivots des bras resserrés à ±0,205 m, épaules à 0,175 m,
  ceinture/torse plus fins, membres −8 à −12 %), GLB régénéré (2 077 sommets,
  3 316 triangles, 17 os) ; variations `_morph_for` contenues (0,95–1,05) et
  rôles Pivot/Ailier/Gardien adoucis — fini l'effet « joueurs gonflés ».
- **Ballon collé à l'action** : `BallPhysics` ajoute une attraction visuelle
  bornée (≤ 0,65 m) vers le pied de l'acteur en armement/contrôle (passe,
  frappe, réception, duel, `kick_pulse`) et vers le pied du porteur (avance
  prédictive réduite près du porteur, gardiens exclus), lissée
  exponentiellement et remise à zéro à la téléportation ; pose du porteur
  légèrement tournée vers le ballon pour la protection.
- **Replay de but suivi par caméra dédiée** : nouveau mode caméra `replay`
  (`MatchCamera.REPLAY_MODE`, alias `ralenti`) qui suit le ballon avec
  anticipation, cadrage cinéma large, DOF 0,42, utilisé par `play_replay`
  (tous les ralentis 3D) ; l'incrustation garde « ● RALENTI ×0,5 ». Vérifié
  par captures (ballon cadré et suivi de bout en bout).
- **Test dédié** : `tests/test_match_fixes_end_players_ball_replay.py` — gel
  fin de match (2D, 3D, bascule de vue, dégel nouveau match),
  proportions/morphologies, attraction ballon porteur/armement, caméra replay
  qui suit le ballon, vue native (rendu, replay, gel 3D/2D) — **159 suites**
  au total.

## Tests

```text
python tests\run_tests.py            # suite complète (159 suites)
python tests\run_tests.py finances   # sous-ensemble par nom
python tests\global_smoke.py fresh   # parcours complet, univers neuf
python tests\global_smoke.py save    # idem sur une copie de sauvegarde
```

Les tests s'exécutent hors écran (`QT_QPA_PLATFORM=offscreen`), sur des bases
temporaires : ils ne touchent jamais aux sauvegardes réelles. Les suites 3D
(`test_pitch3d.py`, `test_modern_render_phase3.py`) rouvrent une fenêtre native
masquée (`WA_DontShowOnScreen`) pour valider OpenGL/ModernGL, avec repli 2D
propre si le contexte est indisponible. En fin de suite : `RESULT : ALL OK` et
`data/error.log` à 0 octet.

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
