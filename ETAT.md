# ÉTAT PROJET FM2027V2 — fichier de session (compact)

## Outils de session — TOUS DANS `C:\FM2027V2\tests\`
- **`tests\run_tests.py`** = point d'entrée unique des tests courts :
  `python tests\run_tests.py` (toutes suites, ~8 s) ou filtre par nom partiel.
  Tronque `data/error.log` au départ, exige 0 octet à la fin, résumé PASS/FAIL.
- Suites : `test_banqueroute.py` (4 s, chaîne banqueroute moteur),
  `test_prepaid_discard.py` (2 s, paie/verrous), `test_daily_loop.py` (2 s, boucle
  quotidienne + batch marché), `test_messagerie.py` (2 s, brief + filtres
  messagerie), `test_ui_start_render.py` (2 s, captures UI → `tests\captures\`).
  Scanners statiques : `scan_conn_leak.py`, `scan_nplusone.py`.
- Audits (hors suite courte) : `tests\audit_gameplay.py` (6 divisions × N matchs,
  invariants monde/classements/coupe/prêts) et `tests\audit_scenarios.py`
  (forfaits, club décimé, changement de club — ce dernier est aussi dans la suite).
  Audit profond : `tests\audit_deep.py` (3 changements de club, faillite forcée,
  saturation du fil d'actualité).
- Pilote saison (si, et seulement si, demande explicite de sim long) :
  `tests\sim_career10.py`. `SIM_SEASONS=N`=N−1 saisons ; `RICH=1 RICH_X=n` =
  mode "je me crois riche" (injection capital (n−1)×budget, paie complète sans
  exemption) ; `SCENARIO`, `GEM_POLICY`, `DIAG`, `MEMPROBE` contrôlent le pilote.
- Sondes PS : `ps_probe.py`, `ps_check.py`, `ps_oc.py`, `ps_shells.py`, `ps_who.py`.
- Rollback historique : `tests\archive\futsal_manager_*.zip` (2 états du 10-16).
- Sims au **premier plan** (les shells arrière-plan meurent au restart OpenCode).
- **NE PAS lancer de sims saison-complète** hors demande explicite : tests courts
  suffisent pour valider les correctifs.

## Politique de session (A RESPECTER)
- **PAS de recompilation .exe** ; tout via `C:\FM2027V2\LANCER.bat`. Compiler seulement sur demande.
- Headless : `QT_QPA_PLATFORM=offscreen`, DB via app.DB_PATH sur TEMP ; `$env:PYTHONIOENCODING='utf-8'` obligatoire.
- `data/error.log` : indicateur global — **toujours présent, 0 octet ; tronquer, jamais supprimer**.
- Ne jamais écrire `data/active_save.txt` ni toucher aux saves utilisateur (`dsddsdds_*.db`,
  `data/futsal_manager.db` = DB courante). **Purges** : uniquement artifacts de test/logs, jamais les écrans.
- Éviter `python -c` avec quotes/parenthèses imbriquées : écrire un .py temporaire, l'exécuter, puis le supprimer.
- `db()` : autocommit OFF → commit/fermeture explicites ; `current_date` mot-clé SQLite ; utiliser une **connexion
  partagée** dans les tests (les connexions multiples voient des snapshots périmés).

## État du moteur (app.py)
- **Banqueroute (2026-10-24)** : `process_board_financial_watch` (branché chaque jour, après `process_player_payroll`
  ~L11520, méthode ~L11742) : J1 rouge → news « Trésorerie négative » + embargo ; 60 j puis +60 j → « Plan de
  redressement » (vente forcée du joueur le plus dispendieux, noyau min 8 joueurs) ; retour au vert → reset+news.
  Embargo : `submit_market_offer` (~L9556) refuse si budget<0 ; `take_loan` refuse. Compteur méta `club1_red_days`.
  Clôture : réputation pénalisée (process_reputation_update). ✅ test_banqueroute ALL OK.
- Paie mensuelle joueurs le 1er du mois (après staff) ; à la signature : indemnité seule + contrôle indemnité+1 an
  salaires ; migration anti-double-paie méta `payroll_reform_season` + `prepaid_wage_ids`.
  `_prepaid_wage_discard(player_id, conn=None)` — toujours passer la conn du flux (bug « database is locked » corrigé).
- Faille salaire plombée (plancher `player_salary_demand`), fiche joueur → offre, négociation 2 temps messagerie.
- Académie verrouillée (`academy_unlocked`, 250 000 €), verrous dans `start_facility_project` ET `upgrade_facility`.
- Économie par division : RANK_BASE, PROMO_PRIZE 40k→600k, PARA_PRIZE, prime/victoire, TV `4000+6500*(7-div)`.
- Doctrine pilote validée : EFFECTIF D'ABORD (moyenne ≥ norme div +0,6 avant tout chantier ≥100k en L4-L6).

## UI (2026-10-24)
- **Page de démarrage verticale** : logo au-dessus du menu (logo = `data/logo2.png` prioritaire via `start_logo_pixmap`
  ~L3520), « ÉDITION CARRIÈRE 2027 » sous le logo, menu centré dessous.
- **Aperçu création club** (`ui_components.py` ClubIdentityPreview) : zone à ratio fixe 300×175 centrée ; widget
  sizeHint explicite (sinon largeur 0) ; 380-420 px max dans le dialogue. ✅ captures test_ui_start_render.
- `data/logo2.png` = logo officiel fourni par l'utilisateur (source : Desktop\IMGFUTSAL\logo2.png).

## Messagerie (2026-10-24)
- **Brief du club réglable** : `brief_cadence` « Hebdomadaire » (défaut, publié lundi) ou « Quotidien » ; appel de
  `generate_live_club_messages` sorti du filtre lundi de la boucle quotidienne ; titre honnête selon la cadence.
- **Filtres par catégorie** dans Options → panneau MESSAGERIE (`ui_components.py` GameOptionsDialog, `values()`
  retourne now toutes les clés) : `msg_anniversaire` (OFF par défaut — vieillissement moteur inchangé, seuls les
  messages näs), `msg_perf`, `msg_blessure`, `msg_staff` (inclut la news « Préparateur physique » du lundi),
  `msg_transfert`, `msg_contrat`. Persistance : `data/game_options.json` (load_game_options defaults complétés) ;
  `open_game_options` fait `self.game_options.update(values)` complet.
- ✅ test_messagerie (brief hebdo lundi seulement, quotidien, tout OFF → silence, anniversaires age sans message).

## Constats
- L'économie est très solvable : même en mode riche (×5, paie complète), jamais rouge en 2 saisons L6 — le moteur
  refuse toute indemnité > budget et les recettes couvrent ~30 k€/mois de paie. La banqueroute est prête et testée.
- Fuite mémoire Qt observée sur run long (14,7 Go/40 min) : purge widgets à prévoir côté pilote.

## Fluidité (2026-10-24)
- **Boucle quotidienne** : `update_player_market_values` batché en 2 `executemany` (marché + salaires IA,
  `_converge_ai_salary` devient pur) au lieu de ~1 UPDATE/joueur/jour ; `UPDATE player SET condition` filtré
  `WHERE condition<100` (600 joueurs traités en 0,07 s).
- **Index de fluidité** créés à la fin d'`ensure_schema` (TOLÉRANCE obligatoire : beaucoup de colonnes —
  is_free_agent, transfer_listed, market_value, contract_years, division, planned_date… — n'existent que via
  migration ALTER, donc PAS de CREATE INDEX dans le schema de base) : player(club_id, marché, contrats),
  fixture(date/season/club), manager_message(status/due, kind/status), finance_tx(date, category), news,
  club(division), training_session, loan, facility_project, player_attr_archive.
- 0 fuite de connexion détectée (scanner `tests\scan_conn_leak.py`) ; le scan N+1 (`tests\scan_nplusone.py`)
  liste les boucles SQL le plus souvent légitimes (batchs saisonniers, réparations une fois).

## En attente de feu vert
1. Renouvellements plafonnés (~85 % du plafond de masse) ; recalibrer WAGE_CAP L6 (20k intenable avec renouvellements
   +20 %/an — pilote `sim_career10.py` WAGE_CAP, moteur non touché) ; bradage listés (−30 %) ; purge widgets.
2. Axes de fond : retraites IA + intake indexé ; clubs <12 signent libres ; renégociation 0-an.
3. Compaction légère : lire CE FICHIER en priorité ; historique conversation = minimisé.

## Terrain 2D Match Day — niveau 1 (2026-10-24)
- **Nouveau module `match_pitch2d.py`** : `Pitch2DWidget` (terrain 40x20 ratio fixe,
  paintEvent pur, AUCUNE modification moteur — mouchard lecture-seule de
  `match_state` a chaque tick via `app._pitch_sync`), `LiveMatchBanner` =
  MatchActionBanner retransmettant chaque action (kickoff/pass/build/shot/goal/
  save/foul/corner/turnover/substitution) au terrain via `note_event`.
- **Iter. 2 (retour utilisateur : decalage texte/2D, buts invisibles, boutons)** :
  - VERROUS d'evenement hierarchises `_ball_lock_until` (but 2.2 s > tir 1.4 s >
    arrêt 1.0 s > corner 0.9 s > reprise 0.6 s > passe 0.45 s) : le tick suivant
    n'ecrase plus la cible du ballon posee par l'evenement — le texte et le 2D
    racontent la même histoire.
  - BUT visible franchement : flash fort + 3 ondes concentriques au point de but
    + libelle « BUT ! » + NOM du buteur (detail passe au banner), et
    **celebration** : le cinq qui marque accourse au coin de la zone adverse
    pendant la duree du flash (cibles protegees du re-aim : `_celebrate`).
  - Chip d'action du terrain enrichi du detail (passeur→recepteur…).
  - deplacement reduit (push 0.065 att / 0.035 def, sway 0.045) : plus de
    chevauchement au rond central.
- **Iter. 3 (retour utilisateur : trop statique, boutons + immersifs)** :
  - MOUVEMENT CONTINU a 33 fps (_step refondu) : vitesse de course plafonnee
    (MAX_STEP 0.010/frame, BALL_STEP 0.034) — plus de teleports, des courses
    visibles ; wander sinusoidal perpetuel (WANDER_A 0.014) : jamais statique.
  - PHASES DE JEU : ballon colle au porteur hors verrou ; le defenseur adverse
    le plus proche PRESSE le ballon en continu ; repli defensif proportionnel
    a la profondeur du ballon ; courses de soutien de l'attaquant en largeur ;
    attirance douce des milieux vers le ballon.
  - `MatchPlayButton` : play/pause grand + code couleur AUTOMATIQUE sur le
    libelle (▶ vert = lancer/reprendre, II ambre = pause, sinon neutre) via
    setText surcharge — zero appel moteur modifie.
  - Segment de vitesse tactile 1x..5x (QToolButton checkables, slider garde
    cache pour compatibilite moteur : ralenti-but et restaurations intacts).
  - Titres de groupes accents (FLUX vert / VITESSE violet / COACH violet).
  - `tests/test_motion_step.py` (dans run_tests) : _step sans effectif OK,
    5/5 joueurs bougent, ballon colle au porteur, cap de vitesse, verrou tir,
    grab avec flash but.
- **Iter. 4 (retour utilisateur : camp statique, vitesse 1x, menus)** :
  - FLUIDE en propre camp : wander 0.014 -> 0.024 ; BLOC GLISSANT (chaque
    ligne suit lateralement le ballon : def y-lean 0.15, att 0.11) ;
    attirance en x elargie au champ complet (0.45 de portee, coef 0.05/0.07) ;
    montee/respiration du bloc en construction (sin 0.45 Hz, 0.03) ;
    poussée continue des attaquants (sin 0.5 Hz, 0.02).
  - Vitesse par defaut 1x (slider + segment + libelle "1x - LENT").
  - MENUS VERROUILLES pendant le direct : `_match_is_live` +
    `_set_career_nav_locked(True)` au lancement (sidebar, CONTINUER,
    JOUER LE MATCH desactives) ; `show_page` refuse tout autre onglet
    (retour force au centre de match + libelle "MENUS VERROUILLES") ;
    deverouillage a la finalisation du rapport + garde-fous (reset carriere).
  - Interface : chip pill pour la phase (AVANT-MATCH/EN DIRECT...),
    barre de possession live `PossessionBar` (deux couleurs club, % centre,
    maj a chaque minute) sous le titre du terrain.
  - Tests 3b etendus : verrou au lancement, show_page(0) refuse, deverrouille
    apres finalisation.
- **Iter. 5 (bugfixes retour utilisateur)** :
  - ARENA Infrastructure : proportions FIXES — la salle garde un ratio 8:5
    quel que soit l'ecran (plus de hall/tribunes etires sur grand ecran) ;
    terrain toujours 2:1 garanti (futsal_court_geometry) ; prouve sur grabs
    1900x600 et 700x800.
  - GESTION DES SAUVEGARDES : selection multiple (ExtendedSelection,
    Ctrl/Maj+clic) ; bouton SUPPRIMER affiche le nombre ("SUPPRIMER  N
    SAUVEGARDES") ; suppression grouped en double-clic de confirmation ;
    la partie ACTIVE reste protegee (exclue de la selection suppressible).
  - `tests/test_infra_save_ui.py` (dans run_tests) : arena sans distorsion,
    suppression multi-sauvegardes via dialog (2 ZZTEST creees puis supprimees,
    nie toucher aux fichiers utilisateur).
- **Panneau « CONDUITE DU MATCH » unique** (remplace les 2 barres) : 3 groupes
  titres — FLUX DU MATCH (valider cinq, reprendre/pause/reprise 2e MT, +20 s,
  finir, rapport) | VITESSE (slider 1x-5x + libelle) | COACH (consigne, appliquer,
  remplacement, statut) — separe par traits verticaux.
- Page Match Day remise : fixture en tete, bandeau, **terrain + colonne droite**
  (onglets FIL DU MATCH / EQUIPES + stats). _pitch_sync = 1 hook,
  no-op en fast-forward, try/except log_error.
- GARANTIE testee (`test_match_pitch2d.py`, dans run_tests) : le MEME match
  (DB copiee bit-a-bit, meme seed) joue 2 fois SANS puis AVEC terrain ->
  digest de 22 cles de stats STRICTEMENT identique : le visuel ne touche rien.
  Et captures offscreen (tests\captures\matchday_2d_*.png).
- **RETOUR ARRIERE** : `code_backups\backup_20261024_100326_avant_matchday2d\`
  (app.py d'origine + RESTORER.txt : restaurer app.py + supprimer
  match_pitch2d.py ; UI/RM et moteur sont utres autresposts).
- Pieges connus : offscreen rend sans polices (carres normaux) et l'ecran
  offscreen virtuel = 800x800 —tester les pages via
  app_stack.setCurrentWidget(game_shell)+resize (entrées carriere reelle),
  sinon la page reste a 362x591 (game_shell jamais etires).
- Attention: `Pitch2DWidget.paintEvent` a un catch-тout trace stderr TEMPORAIRE
  toujours actif (viser a le garder : tres utile).

## Purge finale arborescence (2026-10-24)
- **151,7 Mo supprimés** : `dist\` (120 Mo, exé compilé obsolète), `installer\` (35 Mo, Setup obsolète), `__pycache__`,
  `tests\archive\` (zips du 10-16), 10 anciens `code_backups\backup_2026*` (le plus récent conservé :
  `backup_20261024_094556_known_good_startup`), `data\fault.log`, `data\ui_trace.log` (recréés à la demande).
- **Aides compilation supprimées aussi (choix utilisateur)** : `FM2027V2.spec`, `FM2027V2_setup.iss`,
  `build_icon.ico` — à recréer le jour d'une recompilation demandée.
- Dossier = **3,0 Mo** : moteur (`app.py`, `main.py`, `ui_components.py`, `db.py`, `model.py`, `theme.py`,
  `logo_data.py`, `league_table.py`, `calendar_service.py`, `legacy_import.py`), `LANCER.bat`, `data\`
  (sauvegarde active `arbot_futsal_*.db` non touchée, `error.log` 0 o, `game_options.json`, `logo2.png`),
  `tests\` (outillage), `README.md`, `requirements.txt`, `ETAT.md`.
- Note test : l'univers généré est aléatoire (noms/contrats) → `test_messagerie` force des noms de joueurs uniques
  (Bruno/Calixte) pour neutraliser le dédoublonnage par nom du brief.

## Fichiers clés
- `C:\FM2027V2\app.py` moteur complet · `ui_components.py` widgets · `logo_data.py` logo embarqué
- `data\logo2.png` = logo officiel fourni par l'utilisateur (source : Desktop\IMGFUTSAL\logo2.png)
- Sauvegarde active de l'utilisateur : `data\saves\arbot_futsal_*.db` (NE JAMAIS toucher ; `active_save.txt` y pointe).

## Lot << 6 demandes utilisateur >> (2026-10-24)
1. **TRICHE dans Options** : panneau dedie dans GameOptionsDialog (`cheat_cb`
   passe par `open_game_options`) : +50 000 EUR / +250 000 EUR / +1 000 000 EUR,
   CONDITION 100 %, MORAL MAXIMUM. `MainWindow.apply_cheat` agit immediatement
   sur la carriere ouverte (trace comptable "Coup de main du board (triche)"
   pour l'argent) - volontaire, sans sanction du board.
2. **Difficulte a la creation** : choix FACILE / NORMAL / DIFFICILE dans le
   ClubSetupDialog (carte descriptive + recapitulatif budget estime). Effets
   moteur dans `seed_new_career_universe` via `DIFFICULTY_MODIFIERS` (constant
   a cote de LEAGUE_DEFINITIONS) : budget x1.25 / x1.0 / x0.72, reputation
   +10 / 0 / -8, infrastructure +/-1 etage, effectif +/-6 de niveau - SEUL le
   club 1 est colore, le monde adverse reste identique. `meta('difficulty')`
   enregistre + rapport de bienvenue mentionne le contexte.
   Signature etendue : `generate_player_roster(..., quality_delta)`.
3. **Messages medias** : `generate_media_messages(conn, date)` appele chaque
   jour dans la boucle calendrier : lundi = revue des resultats des autres
   (plus gros ecarts de la semaine), rumeurs de transfert 22 % des jours
   (marche cible : joueurs d'un club <= 2 ans de contrat, acheteur d'une
   division superieure ou egale... acheteur = club de reputation haute de
   division <= club d'origine), rumeur sur NOS stars 11 % des jours.
   Deterministe par date (rng graine "media-<date>"), dedoublonnage (date,
   body). kind='media' + filtre PRESSE ajoute dans la messagerie.
4. **Finances futsal** : panneau "CLUB FUTSAL - L'EQUILIBRE DU MOIS" dans la
   vue d'ensemble (4 KPI : paie du mois [Salaire+Staff], recettes, charges,
   solde du mois) calcules sur finance_tx du mois courant via
   `_refresh_futsal_finance_panel` (appele au refresh des finances).
5. **Direction sportive = dashboard** : bandeau d'accueil HeroPanel (ligne
   dynamique "a la une : <prochain match>" + 4 KPI + jauges climat 2x2),
   rangee ACCES RAPIDE = 6 tuiles colorees (Centre de match / Effectif /
   Transferts / Centre de formation / Finances / Messagerie). Les widgets de
   refresh (stat_*, *_gauge) gardent leurs noms : aucune regression.
6. **Centre de formation sobre** : hero compacte (jauge bleu acier #8fa8e8),
   barres de note harmonisees (2 teintes), campus reduit a 250 px, accents
   violet remplaces par bleu acier.
- **Test** : `tests/test_new_features.py` (9e suite de run_tests) :
  difficulte (budget/reputation/ecart effectif-monde, tirages random ALIGNE
  par random.seed avant chaque init_db), triche (budget+trace, condition,
  moral), medias (15 messages/60 j, re-generation dedoublonnee), pages
  refaites construites. ALL OK ; run_tests complet 9 suites ALL OK,
  error.log 0 octet.
- Pieges corriges a l'ecriture du generateur : Row sqlite : utiliser les
  ALIAS SQL (ag, mv) et pas les noms de colonnes ; l'univers est ALEATOIRE
  par init_db -> comparer deux carrieres exige un tirage random aligne.

## Lot << retours joueur #2 >> (2026-10-24)
1. **Vue INTERIEURE Infrastructure** : salle BEAUCOUP plus remplie
   (`scale = min(.92, .70 + (arena-1)*.028)` au lieu de .49+... ; cadre
   .96x.82w au lieu de .94x.84h) ; toutes les polices des libelles (nom club,
   TRIBUNES..., TERRAIN 40x20, ligue, chantier) plafonnees en pt
   (13/11/17/10/12) : plus de textes geants qui debordent ni de grand vide
   noir autour du hall. Captures `tests\captures\_lot8_infra_interieur.png`.
2. **Centre de formation conditionnel** : page MASQUEE tant que le campus n'est
   pas ouvert (meta `academy_unlocked` != 1) : hero, chips KPI, corps
   (campus/composantes) et promotions caches ; panneau verrou dedie
   (`academy_locked_panel` : cadenas + explication + bouton OUVRIR LE CENTRE =
   `invest_academy`). `_refresh_academy_page` bascule la visibilite a chaque
   refresh. Teste visible/masque dans test_new_features (section 5).
3. **Options en onglets** : GameOptionsDialog = 4 onglets APPARENCE /
   MESSAGERIE / TRICHE / AIDE (QTabWidget style CenterTabs), dialogue minimum
   680x470 : plus de page interminable. `values()` inchange.
4. **Finances** : MOUVEMENTS RÉCENTS + PAR CATÉGORIE remontes juste sous les
   KPI (stretch 1, "tables ennemi des graphiques") ; graphiques ensuite ; le
   recap `CLUB FUTSAL - équilibre du mois` RÉDUIT en bas (maxHeight 104, titre
   et hint supprimes, 4 KPI seuls). Capture `_lot8_finances.png`.
5. **Palmares du club** (dashboard) : entete avec medaille (icone cadree),
   sous-titre, gros compteur + mini-stats (n promos / n relegations en
   couleur), une LIGNE D'OR par titre triee du plus recent ("SAISON X -
   CHAMPION DE LIGUE Y" chip borde or), mentions de dynastie >= 3 titres.
6. **Entrainement recalibre (retour joueur)** :
   - fatigue par seance : Faible 1 / Normale 2 / Elevee 4 (au lieu de 1/3/5)
     => une semaine chargee ne vide plus la forme ;
   - progression : +1 par seance reussie (au lieu de +2, conforme au
     docstring "1 a 2 niveaux/20 par saison") ; player_training_log delta=1 ;
     plus de "+2" en 2-3 semaines.
- run_tests 9 suites ALL OK, error.log 0 octet. NOTE offscreen : captures avec
  carres = polices manquantes, normal.

## Iter 6 — lot retour joueur #3 (2026-10-24)
- **Effectif** : boutons d'action BRIEF/RÉCUP/KINÉ/TACTIQUES retirés de l'en-tête
  (widgets conservés créés MASQUÉS pour la compatibilité refresh/attributs) ;
  page = en-tête + filtres + KPI + table. roster_match_btn inchangé (matchday).
- **Vue EXTÉRIEURE refaite d'après modelext.png** (copie de référence dans
  `data/modelext.png`) : FacilityCampusView entièrement réécrite, VUE DE JOUR
  SEULEMENT — la vue nocturne est RETIRÉE (bouton NOCTURNE supprimé, toggle +
  refresh nocturne supprimés, set_night_mode = no-op). Composition : pelouse
  unie, hall central ardoise avec TERRAIN aux couleurs du club (buts, ronds,
  demi-lunes, médiane), 2 terrains pointillés, hall grossit avec arena_level,
  bâtiment d'entrée avec porche + marches, kiosques BAR/VIP/BOUTIQUE droits,
  PÔLE MÉDICAL (plot gauche) et FORMATION (plot droit) avec barrettes de
  niveau, terrain d'entraînement TRACÉ quand youth>=2, drapeaux marketing à
  gauche, projecteurs si lighting>=2 (skylights clairs si >=3), parking avec
  places/voitures + allée + voirie, rivière bord droit, arbres, contour
  chantier orange + grue + pastille. Captures : `tests/captures/ext_view_*.png`.
- **Historique des transferts** : chargement LAZY — refresh_transfer_history(force=False)
  hors onglet courant marque juste `_transfer_history_dirty` (0.1 ms) ; la
  reconstruction a lieu à l'ouverture de l'onglet (mercato_tabs.currentChanged
  -> _mercato_tab_changed) ou via le filtre. Nouveau filtre PÉRIODE :
  VOIR TOUT (défaut) / SAISON n (reconstruit dynamiquement). LIMIT 400->250,
  hauteur de ligne 40->36 fixée par defaultSectionSize. Reconstruction
  complète ~4 ms. Suite `test_transfer_history.py` (10e suite, ALL OK).
- Tests : 10 suites ALL OK (~26 s), error.log 0 octet. Artefact de greffe
  `_splice_campus.py` purgé.

## Iter 6b — retours vue exterieure #2 (2026-10-24)
- Etiquettes annexe non coupees : pastille arrondie sombre centree SOUS le
  batiment (elidee), barrette de niveau DANS le batiment ; PÔLE MÉDICAL et
  FORMATION propres a toute langue de fontes.
- REGLE "a batir" : marketing et formation n'apparaissent QUE a partir du
  niveau 2 — au niveau 1 (depart) les plots restent VIDES (composition
  modelext.png exacte) ; drapeaux = min(4, marketing) si >= 2.
- Le hall porte le NOM DE L'ARENE (club.arena_name, fallback SALLE
  PRINCIPALE) ; le nom du club reste dans le bandeau d'entete.
- Terrain d'entrainement trace compacte dans la moitie HAUTE du plot gauche
  (fini le chevauchement avec le bloc medical, label raccourci ENTRAINEMENT).
- Rayures de tonte sur la pelouse ; caption parking raccourcie
  (VÉHICULES au lieu de VÉHICULES LE JOUR DE MATCH) et police plus petite.
- Captures par etapes de construction : `tests/captures/ext_etape0_depart.png`,
  `ext_etape1_medical.png`, `ext_etape2_formation.png`, `ext_etape3_complet.png`
  (script rejouable `tests/_capture_ext.py` conserve).
- Tests : 10 suites ALL OK, error.log 0 octet.

## Iter 6c — retours vue exterieure #3 (2026-10-25)
- Infrastructure : marketing_level / youth_level au niveau 1 = NON CONSTRUIT
  — bouton CONSTRUIRE (au lieu d'AMÉLIORER), status « Construction : X € • n
  jours », pill « NIV. 0 / 8 » + barre de niveau VIDE ; les 4 autres infras
  gardent AMÉLIORER. Refait moi-meme (point 1 dejà en place via sous-agent
  interrompu, points suivants execute en direct).
- Vue extérieure : polices des bâtiments ENCORE réduites (pastilles annexes
  bhei*.16 min 4.2, chip_h *.20 ; kiosques *.22 min 4.2).
- Caption parking : « PARKING • {places} PLACES » (mention VÉHICULES retiree ;
  cars sert toujours au dessin des voitures).
- Polish rendu : vignette sombre sur les bords du site, liseré du court
  (ombre fine + blanc plus net), vaguelettes rivière décalées en 2 rangées,
  mats de drapeaux épais avec pommeau.
- Preuve UI : tests/captures/infra_a_batir.png + probe _probe_infra.py purgé
  (2 CONSTRUIRE / NIV. 0/8, 4 AMÉLIORER). Captures 4 étapes regénérées
  (ext_etape0..3) — pastilles plus petites, parking sans véhicules.
- Tests : 10 suites ALL OK, error.log 0 octet. Sous-agents externes
  (glm-5.3 interrompu, deepseek solde 0, gemini quota 0, step-5 resté en
  fond) : reprise manuelle complète.

## Iter 7 — Centre de formation sobre et clair (2026-10-25)
- Bandeau : titre « ÉTAT DU CENTRE DE FORMATION » (+72 px, jauge NOTE en
  violet), plus de slogan litteraire.
- Compteurs raccourcis : JEUNES FORMÉS / POTENTIEL 17-20 FORMÉS /
  INVESTI CETTE SAISON.
- Doublon INVESTIR supprime : le CTA unique vit dans « FAIRE PROGRESSER LE
  CENTRE » (academy_step_invest) ; academy_page_invest_btn/hint restent
  crees mais HIDDEN (le miroir refresh_academy_panel continue sans casser).
- Textes des leviers raccourcis (un etage = +8 pts, medical +1,5 pt/niveau,
  preparateur +8 a +15 pts, recruteur +6 pts) ; titre du panneau
  « FAIRE PROGRESSER LE CENTRE » ; promos « PROMOTIONS DU CENTRE • SUIVI
  DANS LA DUREE ».
- Tous les attributs refresh conserves (academy_bar_* / _val_*, steps,
  chips, next_line, tables) — refaite sans casses.
- Preuves : tests/captures/academy_fermee.png (panneau verrou seul) et
  academy_ouverte.png (bandeau + KPI + campus + note + leviers + promos).
- Tests : 10 suites ALL OK, error.log 0 octet.

## Iter 8 — Homogeneisation globale des pages (2026-10-25)
- Audit visuel 14/14 pages via tests/_capture_pages.py (captures offscreen
  1500x880 dans tests/captures/audit/) : le theme global est bien pose partout
  (les premieres captures « blanches » etaient un ARTEFACT DE SONDE : les
  probes ne font pas app_stack.setCurrentWidget(game_shell) ; corrige dans la
  sonde — QTabWidget jamais montre = geom. internes perimees au grab).
- Sous-titres de pages normalises « DOMAINE • courte finale », 100% FR,
  separateur « • » uniforme (plus de « / », d'anglais ou de slogans) :
  Recherche, Direction sportive, Effectif, Tactiques, Calendrier (titre
  « Match Center » renomme Calendrier pour aligner nav/titre), Classement,
  Entrainement, Centre de formation, Infrastructure (« ARENA MANAGEMENT »
  retire), Messagerie, Transferts, Finances. Staff/Matchday deja conformes.
- Aucun sous-titre n'est reecrit au runtime (page_subtitle jamais setText) :
  modifications statiques sans risque.
- Balayage doublons : pas de doublon d'action reel hors variantes de
  dialogues ; unique doublon INVESTIR deja supprime en iter 7.
- Captures/audit : page 05 Infrastructure verifiee apres correction sonde
  (onglets VUE D'ENSEMBLE / GESTION / EXPLOITATION + vue interieure ok).
- Tests : 10 suites ALL OK, error.log 0 octet.
- _capture_pages.py CONSERVE volontairement (sas audit rejouable) ;
  _probe_facility(.py/_dbg.py) purges.

## Correctif urgent — NameError 'to_build' au refresh infrastructure (2026-10-25)
- Symptome remonte en jeu : toast « ERREUR UI : Une erreur est survenue
  pendant l'actualisation : name 'to_build' is not defined » (ecran d'accueil,
  carriere Ligue 6 J-1).
- Cause : `_add_facility_investment_card` (app.py ~L15373) utilisait la
  variable locale `to_build` du BOUCLE appelante (refresh_facility_page,
  ~L15200) — restant du refactor iter 6c. NameError a chaque refresh des
  cartes.Infrastructure.
- Fix : parametre explicite `to_build=False` dans la signature + passage
  `to_build=to_build` depuis la boucle upgrades (~L15211). Semantique
  conservee : pilule « A BATIR » + barre vide pour marketing/jeunes niv.1 ;
  les cartes services/divers passent to_build=False (parylle OUVERT/A BATIR
  inchangee).
- Regression verifiee : probe refresh_all (carriere neuve) → 0 exception,
  error.log 0 octet ; pilules batiments = 4 « NIV. 1/8 » + 2 exactement
  « A BATIR » ; niveaux forces 2 → « NIV. 2/8 » partout ; onglet GESTION ok.
- Tests : 10 suites ALL OK, error.log 0 octet.
- DECISION utilisateur : STOP des sous-agents (aucun nouveau lancement ;
  la relique d'arriere-plan du pas-avant est abandonnee — son travail non
  rendu ne sera PAS fusionne ; reprise manuelle uniquement).
- Probes purges : _probe_tobuild.py, _probe_errlog.py.

## Iter 9 — Tresorerie du dashboard + refonte Entrainement (2026-10-25)
- BUG Direction sportive : sous-titre « Flux recents » de la carte Budget
  (refresh ~L11293) en montants bruts -> >1 M€ repliait sur plusieurs lignes
  devant la carte a hauteur fixe. Fix double : (1) montants compacts
  « +1,76 M€ / -980 k€ » (helper _flux_eur inline, la precision reste sur
  Finances) ; (2) carte Budget elargie (stretch 2 de la bandeau hero,
  L5386). Verifie probe : budget 1 350 000 € affiche point, pas de
  debordement (label <= 48 car.), capture tests/captures/audit/
  dashboard_budget_1m.png.
- BUG transversal : _facility_kpi_chip en QSizePolicy.Ignored -> les chips
  (infra strip, progression entrainement) s'ecrasaient a 0 px de large.
  Fix : MinimumExpanding + min 96 / max 168 px.
- BUG mise en page : fit_training_layout plafonnait le panneau PLAN a
  viewport-28 -> colonne lumineuse vs panneau PROGRESSION (mode grande
  largeur). Plafonne desormais a la largeur reelle du viewport.
- REFONTE Entrainement (attributs refresh conserves) :
  * Clic sur un atelier = posed sur le PROCHAIN jour libre (alternative
    drag&drop) — _training_quick_fill.
  * Double-clic sur un jour = le vide ; status « Jour vide... ».
  * En-tete du panneau PLAN renomme ; « GLISSER OU CLIC → » ; feedback
    raccourci en une ligne.
  * Panneau progression : titre « PROGRESSION DES JOUEURS • 30 DERNIERS
    JOURS », hint « +1 point par attribut • plafonne au potentiel » ; les 3
    compteurs passent INTLIGNE a droite de l'en-tete (1 ligne verticale
    gagnee).
- Captures : tests/captures/audit/page_04_training.png (largeur reelle du
  viewport), dashboard_budget_1m.png.
- Tests : 10 suites ALL OK, error.log 0 octet. Probes purges :
  _probe_train, _probe_chips, _probe_width.


## Iter 10 (25/10/2026) — Endurance recalibree + steppers + chantiers simultanes
- ENDURANCE (retour « la condition fond tres vite ») : le vrai coupable etait le moteur match
  (apply_fatigue_and_rotation appele ~39x/rencontre, perte ~45-65 de condition/match). Recalibrage tri-palier :
  1) moteur match : perte/minute 0.6-1.6 -> 0.15-0.45 (x tempo, +0.10 pressing-haut, +0.12/+0.04 pressing) ;
     adversaire idem (0.45-1.25 -> 0.15-0.45, pressing adverse 0.35/0.12 -> 0.12/0.04).
     Resultat mesure : rentrée complete neutre 13,7 (ex ~49) / tout-effort 23,4.
  2) reglement IA (_simulate_other_fixtures) : base 5-10 -> 3-6, pressing 1.35 -> 1.25 ; banc IA +3
     (miroir du +4 du club 1, titulaires exclus via ...) ; rechargé quotidien +1 -> +2.
  Perte neutral = %s
- STEPPERS +/- LISIBLES : QSS global QSpinBox — boutons 30 px fond #1f2b3a (hover #2c3d52, presse #6b5ab5),
  padding a droite 58 px, min-height 34 ; fleches = PNG triangles genérés par l'app dans data/icons/spin_up|down.png
  (les triangles CSS ne rendent pas dans Qt) ; fallback natif si PNG impossible. Preuve : tests/captures/audit/stepper_pro.png.
- CHANTIERS SIMULTANES (nouvelle architecture) : slots = 1 + arena_level//2 (arene niv 2 -> 2 chantiers,
  niv 4 -> 3, niv 8 -> 5). facility_project_capacity() ; start_facility_project : refus cle en doublon (même
  batiment) + refusal « Places de chantier saturees (n/slots) » ; refresh_facility_panel fetch TOUS les actifs,
  statut par cle (En cours J-x par batiment, OCCUPE seulement si 0 place libre), bandeau « TRAVAUX x3/3 »,
  vue interieure prefer le chantier arena_level ; hint « Un chantier par batiment + +1 place tous les 2 niveaux de tribunes ».
- Sonde _probe_mpsim : toute validee (3 chantiers, 4e et doublon refusés, livraison x3, fatigue) — purgeb.
- Tests : 10 suites ALL OK, error.log 0 octet. ETAT.md appendé par script, UTF-8.


## Iter 11 (26/10/2026) — Pipeline transferts : lisibilite des contre-propositions + arrivee differée
- CONTRE-PROPOSITIONS (retour « on ne voit pas le salaire demandé et ça atteint des grosses sommes ») :
  1) counter_terms_dialog : param info qui affiche EN CLAIR l'exigence (SALAIRE RÉCLAMÉ PAR LE JOUEUR : X €/mois,
     PRIX DEMANDÉ PAR LE CLUB : X €, ta dernière proposition, moyens de l'acheteur) sur les 4 variantes
     (agent, joueur, indemnité club, vente).
  2) player_salary_demand : PLAFONDS de la taxe « surqualification » (ecart capé à 3 niveaux) et du déficit de
     réputation (cap 40 pts) — multiplicateur max ~1,58x la base (avant : jusqu'à ~2,5x pour une star en Ligue 6).
- JOUEUR LISTÉ = PRIX DEMANDÉ : bid >= ask d'un joueur transfer_listed accepte la vente ENTIÈRE en un seul tour
  (indemnité + contrat planché sur le salaire actuel), PAS de négociation salariale supplémentaire. Les joueurs
  non listés gardent les tours (indemnité puis le joueur négocie son salaire).
- ARRIVÉE DIFFÉRÉE : à la validation (ACCEPTER), l'indémnité est débitée et finance_tx posée, mais le joueur
  rejoint l'effectif 2-3 jours plus tard (le joueur « n'arrive pas du jour au lendemain »). Nouveau kind
  transfer_arrival (waiting → ready au jour J : maillot, contrat, historique, prepaid discard ; remboursement
  intégral si le joueur a disparu de la base). Le mercato bloque une 2e offre tant que l'arrivée est en attente.
- SUPPRESSION PROTECTRICE : delete_all_messages ne détruit plus les dossiers status='waiting' (réponses du club/
  agent/arrivée) — le retour « supprimé = plus d'offre/contre-offre » est corrigé ; message annonce le nombre de
  dossiers conservés. Icônes/labels/couleurs transfer_arrival ajoutés dans les 3 vues messagerie + catégorie DOSSIERS.
- Sonde _probe_transfer : chaîne complète validée (A plafonds, B listé direct, C jour d'arrivée, D vs non-listé
  3 tours + arrivée, E suppression protectrice) — purgée. Tests : 10 suites ALL OK, error.log 0 octet, ETAT.md UTF-8.

## Iter 12 (retouches UI transversales — demande utilisateur du 20/02)

### Effectif
- Tableau AFFINE : 21 colonnes (suppr. NAT., POTENTIELcol, ARRÊTS, ENCAISSÉS ; breve J/S) ; JOUEUR en stretch reprend la largeur -> les noms redeviennent lisibles (bug : les colonnes fixes mangeaient tout).
- Colonne ETAT = POINT DE COULEUR : vert OK / orange fatigue (<60) / rouge indisponible (blesse ou suspendu) ; violet si le joueur est sur la liste des transferts. Details (forme, duree, cartons) en tooltip.
- NIVEAU/POTENTIEL fusionnes (potentiel en tooltip), MORAL "x/20" colore, largeurs fixes serrees (somme ~876px + stretch).

### Infrastructure
-FacilityArenaView / FacilityCampusView : minimumHeight 300 / maximumHeight 520 (avant 340+Expanding debordant la page, salle enorme). Plus de debordement ni de scroll force a 1500x880 ; le vide bas est du fond de page.
- Salle et exterieur a echelle contenue ; l'exterieur modelext.png inchange (jour).

### Centre de formation (epure)
- Bande de 3 compteurs (academy_chips) MASQUEE en permanence (widgets gardes, refs saines) ; retiree du tuple de visibilite du refresh.
- Panneau "COMPOSITION DE LA NOTE" masque (academy_comp_panel, widgets conserves). A la place : UNE ligne formule dans le panneau des leviers (academy_note_formula) : "NOTE x/100 = centre +x . medical +x . prepa +x . recruteur +6".
- Remplit "CENTRE FERME : aucune promotion..." si campus construit.

### Page de demarrage
- NOUVEAU bouton OPTIONS (open_start_options) : GameOptionsDialog des l'ecran d'accueil (theme, taille texte, mode fenetre, messagerie) ; applique immediatement (setFont/stylesheet/fenetre) + refresh_save_catalog SANS refresh_all (pas de carrière chargée).
- Layout homogene, 2 boutons par rangee : [REPRENDRE|NOUVELLE CARRIÉRE] 88px (gradients), [CHARGER|SAUVEGARDES] 70px, [OPTIONS|CRÉDITS] 70px, QUITTER bandeau plein largeur 54px.

### Tactiques (clarte)
- "⚙ FINS +" -> "⚙ RÉGLAGES AVANCÉS  +" (min-height 28, tooltip).
- Infobulles explicatives sur les 9 combos (formation, mentality, tempo, press_intensity, block_height, attack_width, attack_focus, rotation_style, goalkeeper_distribution) + sur les 5 boutons de presets (preset_tips, cles equilibre/possession/contre/pressing/powerplay).

### Staff (couts trompeurs)
- Carte staff engage : affiche "Formation niv. N+1 : X EUR" (STAFF_FORMATION_COST, 2600-5800) + salaire au lieu de re-montrer le prix d'embauche deja paye. "Niveau max ~" + salaire si niv.5.

### Verifications
- py_compile OK ; 10 suites ALL OK ; error.log 0 octet ; _capture_pages ALL OK (page_01 noms visibles + dots, page_05 salle contenue, page_13 epuree, page_10 staff) ; sonde _probe_fac_h purgee.

## Iter 13 (moteur 2D + retouches match/messagerie — retour utilisateur)

### Terrain 2D (match_pitch2d.py, mouchard)
- ANCIEN MATCH au lancement : reset_teams() des start_match (avant le dialogue
  avant-match) — le pitch ne montre plus le match precedent pendant la prep.
- CONVENTION « h = CLUB DU JOUEUR » corrigee COTE APPELANT (app.py) : banner,
  match_pitch et poss_bar recoivent noms/couleurs du JOUEUR d'abord. Avant, a
  l'exterieur, les pions du club etaient peints aux couleurs de l'adversaire :
  carton rouge / remplacements semblaient toucher les deux equipes.
  set_clock passe egalement le score oriente coach (user — opp), et
  _update_live_match_widgets fournit les noms dans le meme sens.
- DOUBLE MASQUAGE EXCLUSION supprime : le moteur retire deja l'expulse de son
  lineup ; l'ancien calcul _sent_off_slot re-masquait un second slot (index
  d'avant-pop, decorre de l'ordre gardien-d'abord) -> une equipe passait a
  3 pions visibles. Sonde : rouge cote h -> h=4, a=5 (exact).
- MOUVEMENT AMPLIFIE : shift possession 0.065/0.035 -> 0.115/0.065, appel
  profond +0.55*deep_atk, largeur d'une course 0.10 -> 0.17, bloc glissant
  0.11-0.15 -> 0.17-0.22 (+0.5 rayon de suivi horizontal), repli 0.09 -> 0.13,
  wander 0.024 -> 0.030, MAX_STEP 0.010 -> 0.012. Sonde : deviation attaquants
  0.30-0.34 depuis le slot (avant ~0.12), defenseurs ~0.10.
- LIBELLE « BUT ! » borne au terrain + elichte (avant : partait hors zone).

### Popup BUT (app.py)
- goal_overlay : largeur MESUREE (QFontMetrics pixel 30) + clamp sur la page
  (+72 padding), never setFixedSize(720,150) ; setWordWrap(True) + min 420.
  Plus de texte qui depasse sur les longs noms club+buteur.

### Messagerie « Tournée des vestiaires »
- Coherence rechargee : vainqueur/perdant calcules du SCORE reel (avant : la
  ligne « a encaisse sans reagir » designait l'equipe qui MARQUAIT 5 buts) ;
  « choc serre » desormais |diff|<=1 ; phrase de chute variece.

### Ecrans
- BADGES : monogramme releve (centre optique 45% au lieu de 50% dans
  draw_badge ; drawText preview ui_components cy-0.23*s) — lettres bien dans
  les ecussons partout.
- SIDEBAR COMPLÈTE : minimumWidth 236 -> 306 (max 342), icônes 36 -> 32,
  font 10.5 -> 9.5pt, paddings serres — « Centre de formation » entier
  (228px <= 231 dispo). Captures window_sidebar.png / window_badges.png.

### Verifications
- py_compile OK ; 10 suites ALL OK (determinisme match OFF/ON strict conservé) ;
  error.log 0 octet ; sondes _probe_pitch2d / _probe_sidebar / _probe_navwidth purgees.

## Iter 14 (mi-temps 2D + équilibrage niveaux + retouches UI — retour utilisateur)

### Terrain 2D : CHANGEMENT DE COTES a la mi-temps
- _second_half = elapsed >= 1200 (note_state) ; reset a prematch.
- _side_attacks_right pivote : h attaque a droite en 1RE, a GAUCHE en 2E ;
  buts, corners et celebrations suivent automatiquement le pivot.
- _integrate_lineups : les slots PIVOTENT (h a droite, a a gauche en 2E).
- _paint_power_play : la moitie orange suit la moitie d'attaque reelle.

### Popup BUT : nom du joueur sur SA LIGNE (\n), largeur mesuree sur la
  ligne la plus longue, wrap actif.

### EQUILIBRAGE : l'ecart de niveau redevient dominant
- Analyse : le profil match_team_profile calcule attaque/defense comme moyennes
  d'attributs 0-100 ; l'ecart (attaque adv - defense) entrait dans
  attack_qualityscaled x0.0012, puis x0.40 : un ecart de 45 points ne pesait
  que ~+0.022 sur la probabilite de tir (17% -> 18.4%) — les reglages
  tactiques (+/-0.045) pesaient PLUS que la qualite sportive.
- CORRECTIFS simulate_event :
  * boost concave _gap_boost : au-dela de 15 pts d'ecart, +0.0022/pt jusqu'a
    +0.055 (40 pts) sur l'attaque ; symetrique pour l'adversaire.
  * possession_edge x0.002 -> x0.003 (maitrise du ballon plus liee a la passe).
  * shot_probability bornes [0.12;0.43] -> [0.10;0.52].
  * conversion : pente finishing-keeper 0.0015 -> 0.0022, attack_quality
    x0.24 -> x0.30, bornes [0.15;0.50] -> [0.13;0.58] — les gardiens faibles
    encaissent nettement davantage contre un attaquant solide.
  Effet : une enorme equipe domine enfin une petite (la superiorite sportive
  > la tactique) ; le sens est symetrique (un club faible subit aussi).
  Determinisme match OFF/ON conserve (10 suites ALL OK).

### UI
- SIDEBAR : le duo puce+libelle est CENTRE dans le rail (stretch de part et
  d'autre, bouton collet).
- PAGE DE DEMARRAGE : REPRENDre (96px) puis NOUVELLE CARRIÈRE (88px) en
  pleine largeur sur deux lignes distinctes (retour du "gros bouton").
- EFFECTIF : avatars 40 -> 26px, lignes 52 -> 42px, POINT D'ÉTAT 11 -> 16 pt
  gras (bien visible), colonne JOUEUR moins encombrante par les têtes.
- CLASSEMENT : lignes 72 -> 56px (compact 52 -> 40), crest 44 -> 32x34,
  rang 38 -> 28x34, points 15 -> 13.5pt — les 10 lignes + legende tiennent
  dans la page (preuve page_11_standings.png, plus de 10e ligne rognee).

### Verifications
- py_compile OK ; 10 suites ALL OK ; error.log 0 octet.


---

## ITER 16 — Menus options « jolis » + RAM tenue en DB (2026-10-25)

### A. Menus options relookés (retour « rendre plus joli les menus options »)
- **Menu carrière (`open_game_menu`, app.py ~L5170)** : coque refondue — héro avec pastille 💾
  (44 px, biseau 13 px), titre 15 pt letter-spacing, sous-titre club • date, bouton × stylé.
  Corps en **cartes de groupe** (QFrame#MenuCard, coins 14 px) : « PARTIE • SAUVEGARDE »,
  « RÉGLAGES • SESSION », « SORTIR DE LA SESSION ». Boutons pleine largeur en dégradé
  sombre (hover #203052, pressed #101a2c), CONTINUER en dégradé vert néon 48 px,
  ENREGISTRER / ENREGISTRER SOUS… côte à côte, OPTIONS pleine largeur,
  MENU PRINCIPAL + QUITTER (déclinaison rouge) côte à côte. Ligne d'info conservée.
- **Options du jeu (`GameOptionsDialog`, ui_components.py)** : héro avec pastille ⚙ 44 px,
  titre 15 pt, étiquettes de champs en petites capitales 8.5 pt (#8fa2c0),
  combo/spinbox à 34 px de haut, colonne étirée, bas de page : ANNULER fantôme
  (130 px) + ENREGISTRER LES OPTIONS (230 px, Primary) à 42 px.

### B. Historique en DB plutôt qu'en RAM (retour « montée RAM pendant la saison »)
- **Diagnostic** : la RAM grimpait car le jeu rechargait des tables entières dans des listes
  Python à CHAQUE tour : `SELECT * FROM manager_message` (tous les messages historiques),
  `SELECT * FROM match_record` (tous les rapports, textes lourds) et régénérait les
  QPixmap de blasons/avatars des dizaines de fois par refresh.
- **Nouvelle table `manager_message_archive`** (init_db + schema) : id, kind, title, body,
  created_date, due_date, status, action_data, is_read, archived_date.
- **Balayage `archive_old_history(conn, date)`** (app.py, avant init_db) : à CHAQUE avance
  de jour (hook dans advance_calendar_days avant commit), les messages **lus et résolus**
  plus vieux que 21 jours migrent vers l'archive **par lots de 400** (jamais les status
  `waiting`/`ready` — protection offre en attente de l'iter 11 intacte). Enveloppe
  try/except : une sauvegarde ancienne sans la table archive ne bloque jamais la journée.
- **Lecture sur demande** : bouton **📖 HISTORIQUE** dans la barre de recherche de la
  messagerie → `open_message_archive()` : lecteur 640 px (héro 📖, compteur, liste des 200
  derniers messages archivés avec icône par type, corps tronqué à 150 car., date
  d'archivage). La partie vivante ne charge jamais l'archive autrement.
- **Charges bornées** :
  - cache messagerie `_manager_messages` : `ORDER BY id DESC LIMIT 400` (résolution,
    refus, suppression, coursier) au lieu de la table entière ;
  - `refresh_all` : `match_record` LIMIT 400 récents ; `own_matches` fenêtre des 400
    derniers matchs du club en sous-requête (DESC puis re-tri ASC → les records/
    séries de la page Palmarès restent chronologiques).
- **Antichambre QPixmap** (le vrai creur RAM de l'UI) :
  - `draw_badge` : cache `_badge_cache` clé (initiales, taille, couleurs, motif),
    purge à 600 entrées ;
  - `draw_player_avatar` : cache `_avatar_cache` clé (id joueur, taille, numéro, poste,
    couleurs club + kit, glyphe statut blessure/suspension) — le rendu est déplacé dans
    `_render_player_avatar` ; mêmes purges. Un QLabel ne régénère plus jamais un
    portrait identique.

### C. Vérifications iter 16
- py_compile app.py / ui_components.py / sim_career10.py OK.
- Suites run_tests.py : voir ligne RESULT de la course du jour (attendu ALL OK, 10 suites).
- Journal de contrôle RAM : `journal_career_membase.txt` (SCENARIO=membase, SIM_SEASONS=4,
  MEMPROBE=1, sonde IT%150 : RSS + gc + widgets + compteurs QPixmap).
- Bogue fixé en route : sous-requête own_matches sans `id` projeté → sqlite3.OperationalError
  « no such column: id » (2242 octets d'error.log sur la première course de tests).
- Fil pilote `tests/sim_career10.py` : MEMPROBE enrichi (QLabel/QPixmap/QListWidgetItem/
  QTableWidgetItem/QTimer… compteurs Qt par type via gc.get_objects()), intervalle 150 IT.

### D. Doctrine durée de vie / performance (à retenir)
1. Les tables journalières vivantes restent en RAM **bornées** (LIMIT) ; l'historique
   consultable vit en DB et se lit à la demande (fenêtre dédiée).
2. Tout pixmap décoratif est mis en cache clé-état, jamais re-rendu à l'identique.
3. Un refresh qui aspire une table entière = bug potentiel de RAM : borné par défaut.


### E. CORRECTIF STRUCTURAL ANTI-FUITE (suite iter 16, retour « ca grimpe toujours fort »)
La sonde enrichie a montré que memes après purges + charges bornées, QLabel s'entassait
(~++80/k quart de saison : 81 927 a IT 150 = fin de saison 1 partielle). La cause réelle :
refresh_all DESTRUIT/RECONSTRUIT les listes à setItemWidget (calendrier ~30 cartes,
classement ~20 cartes, stats) à CHAQUE avance de jour — et PySide6 ne libère pas les
widgets d'items au .clear() (l'event-loop du sim/saison poussa pas les deferred delete).
**Doctrine posee : REBUILD SUR VISIBILITE.**
- Les listes très chères ne se remplissent QUE si leur page est affichée :
  - `calendar_fixture_list` + `calendar_friendly_list` : gardes `isVisible()` sur les
    boucles de cartes (division et club) ;
  - `_fill_standalone_standings` / `_fill_stats_page` : retour immediate si invisible
    (stats_leaders est un DICT -> garde par hasattr(isVisible)) ;
  - show_page provoque déjà le remplissage a l'ouverture (singleShot) → rien ne manque
    à l'utilisateur (les KPIs et labels courts restent maj a chaque jour).
- `_flush_deleted_widgets()` (SendPostedEvents None/DeferredDelete) appelé EN FIN de
  refresh_all : les deleteLater des purges sont commis immédiatement, meme pendant un
  match/sim sans tour de boucle d'event.
- `_purge_list_item_widgets(list)` : detach + deleteLater de chaque widget d'item avant
  clear().
- Requete morte supprimee : `SELECT * FROM match_record` entier dans
  _fill_standalone_standings (borne a 400).
**Preuve (sonde, meme point IT 150)** : QLabel 81 927 -> 2 182, QFrame 10 896 -> 609,
QPushButton 6 714 -> 246, objets_py 209 895 -> 46 257. QPixmap/QTableWidgetItem/QWidget
plates dans les deux runs. La mesure RSS precise (psapi/K32) renvoie -1 dans le pilote
offscreen — l'implement grippe l'appel API Windows ; la pente d'objets Qt est le
critere decideur (et le jeu reel gère ses delete differes naturellement).
Bugs attrapes en route : stats_leaders etait un dict (AttributeError isVisible) —
avant tout test : garde en hasattr(isVisible). Course final : ALL OK 10 suites,
error.log 0 octet. Sonde courte SCENARIO=memchk (2 points max, doctrine : ne plus
mesurer loin, l'utilisateur teste via LANCER.bat).


---

## ITER 17 — Effectif (nom etroit + etoiles), DayPanel texte, topbar, moteur 2D tactique (2026-10-25)

### A. Page Effectif (retour « colonne nom toujours trop grand, manque etoile du niveau et potentiel »)
- **NIV passe en etoiles** (`stars5(level)`, largeur 44 -> 70 px, trie sur le niveau).
- **Nouvelle colonne POT en etoiles** juste apres NIV (largeur 70 px, trie sur le
  potentiel, couleur d'etage vert/jaune/gris comme NIV, tooltip « potentiel estime »).
- Toutes les colonnes droites sont RENUMEROTEES (MORAL 14 ... J/S 21) avec leurs
  couleurs/tooltip conservées ; les deux colonnes etoiles prennent ~128 px qui
  n'encombrent plus la colonne JOUEUR (8 pt gras, avatar 26 px).

### B. Topbar (retour « bouton option trop decale sur la droite »)
- Marge droite du header 16 -> 34 px : l'engrenage n'est plus arrache au bord.

### C. DayPanel (retour « plus sobre sans l'ecusson, juste texte, encore moins grand »)
- Ecusson du prochain adversaire SUPPRIME (`side_opponent_badge=None`, mises a jour
  setPixmap retirees des deux branches), puce J-N retiree : le decompte s'integre au
  texte (« J-3  ·  3 jour(s) avant le coup d'envoi », « ● LIVE », « ● AUJOURD'HUI »).
- Venue affiché AVANT la journee dans la ligne texte (« EXTÉRIEUR · J4
NomAdversaire »).
- Panneau 252-300 -> **198-232 px** ; titre 7.5 pt ; date 12 -> 10.5 pt ; adversaire
  10 -> 8.5 pt ; CONTINUER 38 -> 33 px ; JOUER LE MATCH 48 -> 42 px (font 9.5 pt,
  pulse tick syncronise 9.5 pt) ; paddings/marges reduits.

### D. Moteur 2D — TACTIQUE DANS LE MOUVEMENT (retour « plus fluide, plus de deplacement
en fonction de la tactique et des options de jeu »)
- **Photo tactique** `match_state["tactics_2d"]["h"/"a"]` au start_match : pressing
  (combo), mentalite, preset (equilibre/possession/contre/pressing/powerplay) du club
  du jour ; l'adversaire donne sont `style` et `pressing` depuis son
  `opponent_tactical_identity` (Bas 0 / Médian 1 / Haut 2).
- **`match_pitch2d.note_state`** : lit la photo dans `self._tactics` ; `reset_teams`
  remet a zero par match.
- **`_aim_slot`** — la hauteur du bloc suit les consignes : preset_gain
  possession 0.100 / powerplay 0.110 / pressing 0.085 / equilibre 0.065 / contre 0.040,
  multiplie par la mentalite (prudente x0.66 / equilibree x1.0 / offensive x1.28) ;
  pressing Haut garde le bloc haut SANS ballon (+0.040), Bas l'assoit (-0.020) ;
  **CORRECTIF DE SIGNE** : l'ancien shift etait toujours +x (l'equipe « a » poussait
  vers son PROPRE but !) — desormais le push va vers l'attaque de chaque cote.
- **`_step`** — pressing quantifie : Haut = **2 presseurs** en continue, Médian = 1,
  Bas = 0 jusqu'a ce que le ballon envahisse (deep>0.10) puis 2 — repli defensif
  module (0.17 haut / 0.13 médian / 0.085 bas) ; appels d'attaque amplifies selon la
  mentalite (+28 % offensive / -30 % prudente), profondeur 0.55 -> 0.60, largeur 0.17 -> 0.19.
- Mouchard toujours lecture-seule (aucune ecriture dans match_state).

### E. Verifications iter 17
- py_compile app.py + match_pitch2d.py + sim_career10.py OK.
- Suites : **ALL OK 10 suites**, error.log 0 octet.
- **SIM ELITE5 lancee** (SCENARIO=elite5, SIM_SEASONS=6 => 5 saisons jouees, mode
  joueur assidu : matchs + mercato a chaque session, l'objectif est la montee vers
  l'elite) avec **check memoire a CHAQUE cloture de saison** (`MEMPROBE FIN SAISON X`)
  + sonde IT 150 — juge la pente de RSS sur la duree (retour « verifie la montee en
  RAM entre les saisons et regarde pourquoi »).
- Doctrine : plus de mesure longue gratuite ; les checks saisonniers du pilote font
  foi a chaque iteration engine.


### F. ITER 17b — LA VRAIE FUITE RESIDUELLE : les boites modales recurrentes (2026-10-25)
Apres elite5 (5 saisons, L6->L4, 0 erreur), le check par saison montrait RSS
178->863 Mo (+~130 Mo/saison) — plus de fuite par les listes, mais ~950 widgets
vivants en PLUS chaque saison sous des parents persistes.

**Diagnostic par le census par parent (MEMPROBE enrichi : QApplication.allWidgets
+ compte par parent + top-levels par type)** :
- top-levels constants (15) : les QDialog ne s'entassent PAS comme fenetres ;
- `QFrame#MatchPlayerCard` 912 -> 1 356 (+444/saison) : les 14 cartes de notes
  du RAPPORT DE MATCH restaient VIVANTES en C++ apres fermeture du dialogue
  (wrapper Python ressuscite via parent/compos) — ~30 matchs x 14 cartes/saison ;
- QFrame#KPI / Panel / QDialog-children montent en surmesure : les memes dialogues
  de rapport/avant-match logent aussi des tuiles KPI et des metres.

**Correctif** : `_tr_after_modal(dialog)` — setParent(None) + deleteLater +
_flush_deleted_widgets() APPLIQUE aux dialogues recurrents :
- show_match_report (rapport complet, 14329) ;
- avant-coup d'envoi (13985) ;
- show_game_message (message de jeu standard, 3896).

**Preuve (1 saison, memdiag3)** : MatchPlayerCard = ZERO au census, RSS
109 -> 109 Mo **(+0 sur la saison)**, ALLW 2149 -> 1985, QLabel shells 787 -> 637.
La pente de RAM saisonniere est coupee a la source. Les tr fermes remontent
RSS aujourd'hui a ~109 Mo de base (avant : 178 -> 863 sur 5 saisons).

Sondefonctions : pixel exacte avec `_wt.HANDLE(h)` + argtypes (restype BOOL)
dans le pilote, rss_mb retourne enfin une valeur reelle ; MEMPROBE enrichi :
ALLW, TOP par type, census par parent (diagnostic poteau puissant,
a garder pour les iters a venir).


### G. ELITE5B — VERDICT RAM SUR 5 SAISONS (post correctif F) (2026-10-25)
Carriere assidue 5 saisons (SCENARIO=elite5b, SIM_SEASONS=6, checks MEMPROBE a
chaque cloture) :
- RSS a chaque fin de saison : 108 -> 115 -> 113 -> 114 -> 121 Mo — **courbe
  PLATE sur toutes les saisons** (les micros montees +5/+7 avant matchday
  sont transitoires et se retournent a la cloture suivante) ;
- contres preuves permanentes : QLabel 642 stable, QFrame 161, ALLW
  1 996-2 265, TOP-levels 15 ; ClubStandingRow ne s'entasse plus (en
  remontee de saison puis purge) ; QPixmap +15/saison seulement (nouvelles
  couleurs L5 en cache, purge a 600) ; msgs_cache 40 (borne) ;
- comparaison AVEC la fuite : l'elite5 d'origine atteignait 863 Mo a 5
  saisons (+130/saison) ; desormais ~121 Mo (+7 max sur tout le run) ;
- gameplay : montee L6 -> L5 (promotion s4, s5 : champion 'promotion'
  plafonne au stade L5), budget 197 530 E, effectif 13 joueurs moy. 9.7,
  centre de formation achete 50 000 E en s5, sponsors signes, 0 erreur
  moteur (error.log 0 octet). Le rythme de montee depend du budget du
  pilote (masse salariale caperee par division) — parametrage du pilot,
  pas une regression.
**Doctrine retained for the next iterations: every modal recurring box must call
_tr_after_modal() after exec()** ; descendants Qt (listes remplis par setItemWidget)
remain subject to rebuild-on-visibility + purge.

---

## ITER 18 - RETOURS UTILISATEUR : BUT 2D + JOUEURS VIVANTS + EFFECTIF
CONFIGURABLE + ENGRENAGE CENTRE + CAMPUS EPURE (annexe H)

Retours juges apres essai LANCER.bat des iters 16/17 ; aucune recompilation,
tests run_tests.py 10/10 ALL OK, sonde offscreen probe_iter18.py ALL OK,
error.log 0 octet.

### Popup but 2D - agrandie et sur deux lignes
- match_pitch2d.py::_paint_overlays : le libelle une ligne "BUT ! Nom" est
  remplace par un bloc deux lignes : LIGNE 1 = club du buteur pris dans
  _names[0/1] (pixel height /8.5, environ 2x plus gros qu'avant), LIGNE 2 =
  buteur (pixel height /13). Elidage propre sur chaque ligne (plus de nom
  coupe hors zone). La ligne buteur reste invisible si le detail est vide.

### Joueurs 2D encore trop statiques - amplification douce
- WANDER_A 0.030 -> 0.039 (+30 % de balancement naturel, les joueurs vivent
  meme sur leurs slots) ; MAX_STEP 0.012 -> 0.0135 (course ~3 s /
  demi-terrain) ;
- appels en largeur 0.035 -> 0.048 et freq 0.9 -> 0.95 ; construction en
  respiration 0.05 -> 0.068 ; bloc glissant lateral 0.17/0.22 -> 0.20/0.26,
  recentrage longitudinal 0.08/0.12 -> 0.09/0.13. Le correctif de signe de
  l'iter 17 est garde (l'equipe "a" attaque toujours vers x=0).

### Page de demarrage - boutons calibres
- QUITTER 54 -> 70 px : tous les boutons secondaires (CHARGER, SAUVEGARDES,
  OPTIONS, CREDITS, QUITTER) ont maintenant la MEME taille ; seuls
  REPRENDRE (94 px) et NOUVELLE CARRIERE restent du binome plus grand
  (choix volontaire).

### Engrenage top-right - icone vectorielle centree
- le glyphe CIRCONFLEGE de police a une metrique decalee : remplace par un
  pixmap dessine par QPainter (8 dents + anneau + trou central en
  CompositionMode_Clear) - mathematiquement centre. Nouvelle methode
  MainWindow._gear_icon_pixmap(size,color) ; bouton 38x38, icone 24x24,
  styles hover inchanges.

### Effectif - choix et deplacement des colonnes
- Bouton "COLONNES" dans l'entete de la table ; dialogue de 22 lignes :
  case a cocher = visibilite, fleches HAUT/BAS = ordre, REINITIALISER,
  FERMER.
- Persistance data/roster_columns.json : ordre visuel (sequence de colonnes
  logiques) + set des colonnes cachees ; chargement tolerant (filtre
  0..21, complete si ordre incomplet) ; save relit l'ordre REEL du header
  (logicalIndex par position visuelle) donc ce qui est affiche est sauve.
- CORRECTION GEOMETRIE (retour "colonne joueur cache NIV/POT") : JOUEUR
  n'est plus en Stretch permanent - elle passe en Fixed 246 px et la
  DERNIERE colonne VISIBLE absorbe le reste (setSectionResizeMode Stretch,
  re-applique a chaque changement du dialogue). Masquer/deplacer
  redistribue l'espace sans jamais ecraser la fin du tableau.
- BUG VU AUX TESTS : visualIndex appartient a QHeaderView, pas a
  QTableWidget (AttributeError dans _apply_roster_columns qui jetait
  error.log > 0 dans 5 suites) - corrige hc.visualIndex aux deux endroits
  (apply initiale + deplacement du dialogue).
- Le toggle visibilite du dialogue met a jour _roster_col_hidden AVANT
  apply (sinon l'apply re-montre la colonne masquee) ; le deplacement
  re-synchronise _roster_col_order depuis le header avant apply+save.
- Le remplissage par index logique et le tri par cellule restent
  inchanges : la configuration n'agit QUE sur la position visuelle et la
  visibilite.

### Centre de formation - un seul terrain + page epuree
- AcademyCampusView : les DEUX terrains d'entrainement (retour "pourquoi
  2 terrains ?") sont remplaces par UNE grande pelouse unique avec la
  promotion des jeunes (points = 3 + niveau du centre), legende "TERRAIN
  D'ENTRAINEMENT DES JEUNES" ; la legende du bas (BATIMENT / AILE
  MEDICALE / TERRAINS) est supprimee.
- Les deux lignes STAFF (preparateur / recruteur, jumelles) fusionnent en
  UNE ligne "Staff dedie : preparateur (+8/+15) et recruteur (+6)" -
  bouton STAFF vers la page Staff. academy_step_prep et
  academy_step_scout pointent le MEME bouton (refs conservees pour le
  refresh) ; le chip affiche FAIT / PARTIEL / A EMBAUCHER selon les deux
  embauches ; le refresh garde le bloc scout inactif quand il designe le
  meme bouton (garde `is`).
- Rappels d'epure iter 17g toujours actifs : bande de compteurs masquee,
  panneau COMPOSITION masque.

### Tests
- run_tests.py : 10/10 ALL OK (~26 s).
- Sonde probe_iter18.py : engrenage 24x24 non-null, 22 colonnes par defaut
 visibles, masquage des colonnes operationnel, JOUEUR Fixed, derniere
 visible Stretch, re-ordre (colonne 16 en tete) OK avec coherence
 visualIndex/logicalIndex, roundtrip json OK, campus peint, popup but
 peinte, error.log 0 octet.

---

## ITER 19 - BANNIERE + COLONNES REPARÉES + VITESSE + PHASES + ENTRAINEMENT (annexe I)

Retours joueurs apres essai iter 18 : run_tests 10/10 ALL OK, sonde
probe_iter19.py ALL OK (8 blocs), error.log 0 octet, aucune recompilation.

### EFFECTIF - LE vrai bug du dialogue COLONNES trouvé et tué
- NameError QCheckBox -- la classe n'etait PAS importée dans app.py : le
  dialogue mourait a la construction de la premiere ligne (le bouton
  sem ne faisait rien). Import ajouté.
- Deuxieme couche du même bug : chk.toggled connectait _vis(chk=chk,c=c) ;
  le signal passe l'etat bool en arg POSITIONNEL qui remplait chk ->
  crash a chaque case (caché par le try/except du dialogue). Fix :
  _vis(state, chk=chk, c=c).
- Regression verifiée en sonde : decocher POT masque la colonne 13
  (interaction réelle) + persiste dans roster_columns.json ; chemin réel
  json intact (le probe a dû relire app.ROSTER_COLS_FILE, pas TMP).

### VITESSE qui retombe a 1 toute seule - cause et fix
- Deux actions rapprochées (deux buts, but + relance) : le DEUXIEME
  _slow_for_goal re-captait la vitesse courante (deja ralentie a 1x)
  comme vitesse de conservation -> le ralenti resta figé en 1x. Fix :
  si un ralentissement EST en cours (timer actif + sauvegarde non nulle),
  on conserve la vitesse d'origine et on PROLONGE le ralenti.

### VRAIE PHASE DE JEU - plus de but surprise
- simulate_event : une possession doit CONSTRUIRE avant de frapper : au
  moins 2 passes nettes (1 seulement si le pressing haut fabrique
  l'occasion), excepté sur phase arretée (corner / coup franc / 10 m
  / penalti). Pendant la construction : ni tir, ni faute, ni temps mort
  (chance forcee a 1.0 -> branche passe). La marche
  passe-passe-passe-tir devient visible en 2D.
- Meme garde dans le chrono simplifié des autres matchs (min_build si
  pressing haut).
- centrale santee : _gap_boost ecart de niveau (iter precedente) conserve.

### MOTEUR 2D - fluide + conforme aux tactiques
- MAX_STEP 0.0135 -> 0.0150, BALL_STEP 0.034 -> 0.038.
- Slots élargis (retour « ecart entre joueurs ») : defenseurs (0.27 ,
  0.24/0.76), attaquants (0.52 , 0.30/0.70) — couloirs plus larges.
- TRANSITION BURST : chaque changement de possession lance 1,7 s de
  sprint pour les pressivés + attaquants en possession (x1.5 ; preset
  « contre » x1.65) — les contre-attaques se VOIENT.

### ENTRAINEMENT vide a la reprise - filet de sécurité
- Nouveau _autofill_missing_week() : si la semaine courante n'a AUCUNE
  seance planifiable et que le preparateur physique est engagé, le staff
  compose le plan equilibre (Technique/Defense/Tactique/Repos/Finition/
  Recuperation/Repos) pour les jours restants + applique la seance du
  jour. Idempotent (per-day exists check), appele depuis
  refresh_training_schedule quand planned==0 ; le plan manuel du coach
  n'est jamais écrasé.

### BANNIERE au-dessus de la barre de recherche
- Nouveau Label top_banner dans la sidebar, AVANT la barre de recherche ;
  _load_top_banner() cherche data/ban2.png puis ban2.png racine, charge
  avec ratio conserve (286 px de large) ; absent -> invisible ; re-check
  léger dans refresh_all (le fichier peut apparaitre en cours de partie).
- PROCÉDURE COACH : copier ban2.png dans C:FM2027V2data (a cote des
  sauvegardes) puis relancer — ou a la racine C:FM2027V2.

### OPTIONS améliorées
- Combo Relance gardien : ajout "Rapide" (le preset pressing haut la
  proposait SANS que l'option existe — bug préexistant fermé) + tooltip
  explicite.
- Boutons OPTIONS (écran d'accueil + menu carrière) : le glyphe monnaie
  de police (metrique decalée) est remplacé par l'icône RENDUE (pixmap
  8 dents) via setIcon ; le carré du topbar gagne aussi padding:0 pour
  centrer l'icône dans ses 38 px (le QSS global injectait un padding
  qui decalait l'engrenage).

### Tests
- run_tests.py 10/10 ALL OK (~26 s) ; sonde iter19 : banniere chargee,
  gear pixmap, dialogue colonnes (toggle rejoué en vraie interaction),
  vitesse double-action, plan auto 7 seances, slots 2D, gardes de phase.


---

## Annexe J — Iteration 20 (retours buts / medias / amicaux / Match Day)

### CALIBRATION BUTS (retour « 0-0 et 1-0 : ne pas empecher trop les buts »)
- Le garde de phase iter 19 (min_build 2, base .17, per_build .035, build +1)-
  etouffait la production : banc Markov 60 000 matchs -> 0.60 but/match en
  live (vs 1.43 baseline). Constat confirme par les matchs reels 0-0/1-0.
- CONFIG RETENUE (appliquee aux DEUX boucles, live simulate_event ET chrono
  _simulate_other_fixtures) : min_build 2 (2 passes) + build_step 2 (une
  passe = 2 crans de build) + base .21 + per_build .055.
- Thermometres : live ~1.29 but/match (~90 % de la baseline 1.43, banc),
  chrono ~3.90 (~91 % de la baseline 4.30). Le pressing haut garde son
  court-circuit (min_build 1) : presser est toujours rentable.

### POPUP BUT 2D CLIGNOTANTE (retour « couleur clignotant sur 2 lignes »)
- _paint_overlays : les DEUX lignes de la popup alternent blanc <> couleur
  du club a ~3 Hz pendant tout le flash (blink_on = int(now*3)%2), alpha
  fonde 200 -> 145 vers la fin. Ligne 1 « BUT ! + club », ligne 2 le nom du
  buteur. Purge au reset (voir Match Day) : _goal_info/_celebrate remis a
  None dans reset_teams.

### MESSAGERIE SANS PRESSE (retour « enlever les medias des messages »)
- Option MESSAGERIE « PRESSE ET RUMEURS » (media_gate_box) : OFF par DEFAUT
  dans GameOptionsDialog -> values()["msg_media"] -> data/game_options.json.
- generate_media_messages : court-circuit TOTAUX quand l'option est coupee
  (aucun nouveau message genere, determinisme preserve si ON).
- Affichage protege aux DEUX points de lecture : _refresh_messages_ui
  (requete WHERE kind<>'media') et refresh_manager_message_queue (filtre en
  memoire via _msg_kind tolérant Row/dict) via le helper unique
  _media_messages_hidden() = not msg_media. Les anciens messages presse deja
  en boite sont masques, et revenus si l'option est rallumée.

### AMICAUX : FILTRE PAR NIVEAU (retour « liste trop longue »)
- Nouveau combo friendly_filter_combo (9 options) : TOUTES, L1..L6,
  MA LIGUE +/- 1, NIVEAU PROCHE (reputation +/- 15).
- _fill_friendly_opponents() filtre en SQL, present par ligue puis
  reputation, label « nom - Lx - rep n » ; conserve la selection courante si
  elle survit au filtre ; refresh_all passe par ce helper (plus de
  remplissage brut alphabétique tronque a 100).

### MATCH DAY : FENETRE CLEAN (retour « l'ancien match encore affiche »)
- _reset_matchday_view() : match_state=None, timer stoppé, banniere stoppee
  + clear + cachee, terrain 2D reset_all (phase prematch, possession None,
  popup/celebration purgées), journal vide, score « 0 - 0 », chrono 00:00,
  barre de progression 0, phase AVANT-MATCH. Le rapport du dernier match
  reste consultable via son bouton (last_match_report conserve).
- Appel dans show_page(3) des qu'il n'y a PAS de match en direct : ouvrir le
  centre de match part toujours d'un ecran vierge.

### Tests & sonde
- test_new_features.py aligne sur le nouveau defaut : 3a) 0 message presse
  avec l'option coupee ; 3b) option ON -> presse generee + dedoublonnage.
- run_tests.py 10/10 ALL OK ; sonde probe_iter20.py 6 blocs ALL OK
  (constantes des 2 boucles + Markov dans les bandes, popup peinte 6 frames,
  medias OFF/ON + masquage queue, filtres L1 = 10 clubs div 1 et
  MA LIGUE +/-1 = 29 clubs div 2..4, reset Match Day complet, error.log 0o).


---

## Annexe K — Iteration 21 (centre des transferts / EN VUE / couleurs ext)

### VRAI CENTRE DES TRANSFERTS (retour « voir nos offres et les offres reçues »)
- Nouveau onglet « 🤝 OFFRES • ENVOYÉES & REÇUES » EN TETE du mercato
  (tabBar().moveTab → index 0). Deux tableaux :
  • NOS OFFRES ENVOYÉES (ACHATS) : status (EN ATTENTE / ACCEPTÉ•CONFIRMER /
    CONTRE-PROPOSITION / CLOS), joueur, club visé, montant (bid), salaire
    offert, durée, tour Rn, échec/date — alimenté depuis manager_message
    kinds market_offer / free_agent_contract / transfer_arrival ;
  • OFFRES REÇUES (VENTES) : offre (fee/counter_fee/limit), club acheteur,
    dossier — kinds transfer_sale / transfer_sale_counter.
- _refresh_offers_tab() : UN SELECT borne (LIMIT 300), doctrine memoire ;
  rebuild a l'ouverture de l'onglet (dirty sinon) via _mercato_tab_changed
  et refresh_market_only (rebuild immediat si l'onglet est a l'ecran).
- Double-clic sur une ligne : fiche du joueur (_open_offer_row_in_market).
- COMPTES D'INDEX decalles (+1) : history tab devient index 4, scouting 2,
  shortlist 3, MARCHÉ 1 — _mercato_tab_changed, open_shortlist_row,
  shortlist_batch_remove, open_scouting_row_in_market, message scouting.

### DIRECTION SPORTIVE : JOUEURS EN VUE (retours 3 en 1)
- DIVISION : la requete des meilleurs buteur/gardien lit la division
  ACTUELLE du club (club["division"]) — plus jamais la vue filtre du
  calendrier (le "gardien figée"), et suit automatiquement une promotion.
- NOM TOUJOURS VISIBLE : le voile « Non observé » est supprimé — le nom + club
  s'affichent ; seule la VALEUR reste cachee ("•••") tant que knowledge<50.
- JOUEURS CLIQUABLES : player_id pose en property sur valeur et nom
  (cursor main) ; eventFilter central (MouseButtonRelease) ouvre la fiche
  via open_player_profile.

### COULEURS EXTÉRIEUR (retour « moteur 2d inverse buteur/couleur, souvent à l'extérieur »)
- CAUSE : le moteur raconte le match en cotes REELLES (h = DOMICILE), le
  bandeau/le terrain 2D en cotes COACH (h = CLUB DU JOUEUR). À domicile les
  deux coïncident ; à l'extérieur les actions/buts/possessions ADVERSES
  s'affichaient au nom et aux couleurs du club du joueur.
- FIX : helper MainWindow._bside(side) (moteur -> coach) ; goal_flash et
  goal_celebration passes par le helper ; LiveMatchBanner apprend son cote
  coach (_engine_user_side, pose au coup d'envoi, reset a l'ouverture Match
  Day) et remappe TOUTE action dans animate_action (banner + relais note_event).
- Mutin 2D (note_state) : but (hg/ag montent), possession et compteurs de
  passes/players_on sont remappes abs-> coach (fonction locale _co), donc
  celebrations, flash et porteurs apparaissent sur le bon cing.
- Barre de possession : part lue en cotes coach (100-poss a l'extérieure).

### Tests & sonde
- test_transfer_history.py aligné (5 onglets, HISTORIQUE index 4).
- run_tests.py 10/10 ALL OK ; sonde probe_iter21.py 4 blocs ALL OK
  (onglet offres rempli, tuiles EN VUE testées COMPLETES avec clic,
  banner/mutin ext. vérifiés en cotes croisées, error.log 0o).


---

## Annexe L — Iteration 22 (chantiers : simple court / lourd long ; exploitation компакт)

### TEMPS DE CONSTRUCTION REÉALISTES (retour « réduire le simple, allonger le gros »)
- Aménagements SIMPLES raccourcis : parking 45→30 j (et +5 j/niveau au lieu
  de +7), marketing 55→40 j (+6/niv), bar 70→14 j, boutique 85→18 j,
  fan zone 55→24 j, VIP 130→60 j.
- Chantiers LOURDS (structurants) allongés : tribunes 160→210 j (+28/niv),
  centre de formation 90→120 j (+18/niv), pôle médical 70→90 j (+14/niv),
  éclairage 65→80 j (+12/niv), terrains locatifs 95→130 j,
  salle d'événements 115→170 j.
- Les DEUX sources de durée sont alignées (cartes de la GESTION ↔
  buy_facility_extra) — l'affichage du délai sur une carte est fidele au
  chantier réellement lancé. Coûts inchangés ; l'architecte s'applique
  toujours (rabais coût/délai).

### EXPLOITATION : page plus compacte (retour « enlever le scenario, réduire le graphique »)
- Bloc « SCÉNARIOS DE TARIF » (4 lignes TESTER + étiquettes) SUPPRIMÉ, ainsi
  que son remplissage dans update_ticket_forecast (ticket_scenario_labels
  retiré de partout).
- Courbe des prix (TicketDemandView) bornée : min 88 / max 140 px — la page
  ne déborde plus ; prévision d'affluence/recettes inchangée.

### Tests & sonde
- run_tests.py 10/10 ALL OK ; sonde probe_iter22.py 3 blocs ALL OK
  (durées simples/lourdes aux bornes, specs extras fideles, page sans
  scenarios + graphe compact + prévision vivante, error.log 0o).


---

## Annexe M — Iteration 23 (chantiers/staff/saison étalée/Coupe nationale)

### CHANTIERS : plus de places, +1 PAR NIVEAU D'ARCHITECTE
- facility_project_capacity : 1 place de base + le NIVEAU de l'architecte
  engage (0 → 1 chantier, niveau 3 → 4, niveau 5 → 6 simultanés). L'ancienne
  règle « +1 tous les 2 niveaux de tribunes » est retirée.
- Textes de la page (hint GESTION + feedbacks) alignés.
- GROS CHANTIERS RAFFINÉS (retour « réduire tout de même ») : tribunes
  210→175 j (+22/niv), formation 120→100 j (+15), médical 90→76 j (+12),
  éclairage 80→66 j (+10), terrains locatifs 130→110 j, salle d'événements
  170→140 j. Les aménagements simples restent courts (bar 14, boutique 18,
  VIP 60, fan zone 24, parking 30, marketing 40).

### STAFF : EFFETS RÉELS VÉRIFIÉS/BRANCHES (retour « vérifier l'utilité »)
- Recruteur (scout) : missions de scouting — déjà réel (gain/accr富士 au niveau).
- Kiné : protocole quotidien 2 100 € — déjà réel.
- Préparateur physique : plan d'entraînement auto + note du centre — réel.
- NOUVEAUX EFFETS pour les 4 staffs purement cosmétiques :
  • COMPTABLE : -12 % de la paie mensuelle du staff (process_staff_payroll) ;
  • ADJOINT : +3 points de condition RÉCUPÉRÉ en plus chaque jour (club 1) ;
  • RESPONSABLE MARKETING : +1 point de réputation chaque lundi (cap 100) ;
  • DIRECTEUR SPORTIF : chaque lundi, +8 de connaissance sur la cible de la
    shortlist la moins observée (_director_scout_bump, upsert scout_report).
- Cartes de la page Staff : descriptions « EFFET RÉEL » exactes.

### SAISON ÉTALÉE (retour « étaler les matchs + trêves + saison sept→mars »)
- NOËL : trêve 21/12→4/01 conservée ; ÉTÉ : trêve naturelle (journée 1
  ONLY premier samedi de septembre, rien en juillet-août).
- Rythme par tranches de calendrier : sept-oct +7 j, nov-déc +12 j,
  janv-avril +14 j → 18 journées finissent début mars (2026-09-05 →
  2027-03-02). Sauvegardes existantes : le nouveau rythme s'applique aux
  PROCHAINES saisons (fixtures déjà écrites préservées).

### COUPE NATIONALE (retour « coupe en confrontation directe, élimination,
tirage au sort entre TOUTES les équipes de TOUTES les divisions »)
- fixture_type='cup' ; matchday = 100+tour (jamais de collision avec les
  journées de championnat nor l'index unique).
- Tirage INITIAL (ensure_cup_fixtures) fait par saison : TOUS les clubs (6
  divisions, 60 adverses + le manager) mélangés AU SORT ; 30 confrontations
  directes + 1 exempté si effectif impair ; un match aller simple.
- AVANCEMENT (ensure_cup_progress, appelé chaque jour ET après un match du
  club) : quand un tour est entièrement joué, des VAINQUEURS avance le
  tableau ; nouveau tirage date d'un mercredi ~3 semaines après, trêve sautée
  ; l'égalité de confrontation IA se règle en simulation de séance de 10 m
  (poids réputation) gravée dans le fixture/répartement.
- MATCH DU CLUB : officielle mais HORS championnat : pas d'avancement de
  journée de carrière ni de classement ; match_record matchday=0 ; si score
  égal → 10 m au coup de sifflet, vainqueur gravé et « qualifications /
  élimination » en news. La FINALE publie le vainqueur national (une fois,
  meta cup_winner_season par saison) ; si c'est NOUUS ; « LA COUPE EST À
  NOUS ! ».
- ÉTIQUETTES : helper fixture_tag(matchday,type) — AMICAL / Jxx / COUPE Rn —
  branché sur cartes calend trái, refresh_all (matchday_meta_label,
  next_tag, nav MATCHDAY), news quotidiennes et libellé du match.
- La simulation des autres (match IA) lit désormais DU : le championnat de
  la journée ET les tours de coupe arrivés à échéance (fixture_date<=aujour
  d'hui), matchday=-1 pour les tours sans championnat.

### Maintenance
- Rattrapage d'un double encodage induit par une rériture PowerShell du
  fichier (transform inverse appliqué ; accents restitués) — le reste du
  fichier est inchangé fonctionnellement.
- run_tests.py 10/10 ALL OK ; sonde probe_iter23.py 6 blocs ALL OK
  (places architecte, comptable/adjoint/marketing/directeur, calendrier
  trêves + fin début mars, tirage coupe 30 confrontations + tour 2 15
  confrontations + vainqueur final publié, error.log 0o).


---

## Annexe N — Iteration 24 (affichage repair / page COMPÉTITIONS + onglet COUPE)

### AFFICHAGE RATTRAPÉ (retour « plein de bugs d'affichage »)
- Nettoyage COMPLET des caracteres cassee (U+FFFD + octets 0x80-0x9f orphelins,
  heres des réecritures PowerShell de l'iter 23) : 260 FFFD → 0. Trois passes :
  suppression des debris d'emoji (pres/suffixes de labels), reparation des
  mots accents par table exacte (élimination, journée, égalité, réputation,
  trêve, séance, échéance, comptable/adjoint/directeur, qualification aux 10 m,
  news de coupe...) puis idem sur les 2 residus.
- Au total : PLUS AUCUN caractere remplace dans app.py ; compile + tests 10/10.

### PAGE CLASSMENT → COMPÉTITIONS (retour « changer classement »)
- Titre de page + libellé de navigation Compétitions + bouton Tableeau de bord
  « COMPÉTITIONS -> ».
- Onglets : CHAMPIONNAT / COUPE / STATISTIQUES / HISTORIQUE (routing de
  _refresh_classement_tab décalé ; le championnat garde KPI/classes/formes).

### ONGLET COUPE (retour « il faut voir la coupe »)
- _cup_page + refresh_cup_page :
  • TOUS les tours de la coupe (fixture_type='cup') affichés : R1, R2… avec
    club/vainqueurs, scores ou « à jouer », date ; la ligne du CLUB DU JOUEUR
    s Januar en surbrillance ; bandeau d'etat (tirage à venir en fin saison /
    tableau omitted à élimination directe).
  • PALMARÈS : meta JSON 'cup_palmares' ({season, club, date}) écrite quand la
    finale housse — gravée saison après saison.
- Doctrine visibilité : remplissage a l'ouverture de l'onglet et quand la
  ligne est visible, jamais gratois (RAM bornée).
- Clic sur une confrontation : fiche du joueur le plus cher du club adverse.

### Tests & sonde
- run_tests.py 10/10 ALL OK ; sonde probe_iter24.py ALL OK (4 onglets
  attendus sans 'CLASSEMENT', onglet COUPE rempli du tirage 30 confrontations,
  meta palmares opérée par la finale, error.log 0o).


---

## Annexe O — Iteration 25 (icônes de menu restaurées / hamburger)

- INCIDENT : le fichier restaure de l'iter 24 avait gardé des glyphes VIDES
  dans la navigation latérale (les icônes enlevées en même temps que les
  débris de mojiibake) — un premier correctif mal cibré a écrasé la
  construction de la barre latérale, détecté immédiatement par relecture ;
  le fichier a été restauré depuis la copie app.pre-clean.py, les 3 passes
  de nettoyage rejouées (0 FFFD re-vérifié), puis les corrections réalisées
  avec des ancres précises uniquement.
- ICÔNES RESTAUÉES et bien CENTRÉES dans leur puce 32x32 (alignement
  central + padding/margin 0 + police 12.5pt) : Direction sportive = 📋,
  Entraînement = 🏃, Infrastructure = 🏟, Transferts = 🔁 (nav ET tuile
  rapide), Compétitions = 🏆 (+ onglets CHAMPIONNAT/COUPE ré iconName).
- ROUE CRANTÉE → 3 BARRES HORIZONTALES (_gear_icon_pixmap, même appel) :
  dessin QPainter, 3 barres équidistantes, centrage parfait par construction
  (aucune métrique de police) — utilisée par le topbar et les boutons
  OPTIONS de l'écran d'accueil et du menu (18/20/22/24 px).
- Icône recherche vidée remplacée par label invisible ( placeholder la
  marge gauche existante du champ).
- run_tests.py 10/10 ALL OK ; sondes iter23/24 re-passées ALL OK ;
  error.log 0 octet.


---


---

## Annexe P — Iteration 26 (cohérence visuelle / coupe refondue)

- Navigation et titres de pages audit́s : les puces latérales et les bandeaux
  de page utilisent désormais le même moteur `_make_icon()` QPainter (pas de
  dépendance emoji/police). Le bandeau commun `page_shell()` garde une vraie
  structure QWidget compatible avec les pages Infrastructure/Formation, avec
  bloc 38x38, couleur et centrage identiques.
- Toutes les pages principales ont une icône vectorielle cohérente :
  dashboard, messages, effectif, tactiques, match, entraînement,
  infrastructure, formation, transferts, calendrier, compétitions, finances,
  staff. Le menu supérieur conserve les trois barres horizontales.
- Page COUPE refondue sur le langage du CHAMPIONNAT : hero doré avec trophée,
  KPI Tour/Confrontations/Statut, panneau TABLEAU avec aide de lecture,
  panneau PALMARÈS séparé. Les confrontations du club restent mises en avant.
- run_tests.py 10/10 ALL OK ; sonde iter24 ALL OK ; error.log 0o.


---

## Annexe Q — Iteration 27 (notifications chantiers / bilan annuel / nouvelle saison)

- FIN DE CHANTIER : `process_facility_projects()` écrit désormais une news ET
  un message de messagerie `facility_complete` non lu avec le bâtiment, la
  date de livraison et le statut opérationnel.
- FIN DE SAISON : juste après la dernière journée et avant la remise à zéro,
  `process_season_transition()` capture un bilan complet : bilan du club
  (V/N/D, buts pour/contre, division, meilleur buteur), champions des six
  divisions et les derniers faits marquants du monde (news). Le bilan est
  envoyé dans la messagerie (`season_summary`) et dans les news.
- NOUVELLE SAISON : après clôture, calendrier et compteurs repartent au
  01/07 de l'année suivante ; le bouton latéral CONTINUER devient
  `NOUVELLE SAISON` et affiche la date de reprise au 01/07. Le calendrier
  sportif est ensuite généré sur la reprise de septembre.
- run_tests.py : 10/10 ALL OK ; error.log 0 octet.


---

## Annexe R — Iteration 28 (match 2D / mercato IA / forme)

- MATCH 2D : `display_team_colors()` écarte automatiquement deux couleurs
  trop proches (distance RGB/luminosité) ; le second maillot reçoit une teinte
  contrastée. Les joueurs du côté adverse sont dessinés en losange, ceux du
  club en cercle ; le gardien reste agrandi. Le bandeau et la popup utilisent
  les mêmes couleurs corrigées.
- OFFRE DE TRANSFERT : après envoi confirmé, retour automatique à la page
  Transferts (index 7), au lieu de la Messagerie.
- SCOUTING : une ligne hors de la page marché est rechargée depuis la DB avant
  d'afficher « joueur indisponible » ; filtres/pagination ne rendent plus les
  rapports cliquables à tort.
- MOUVEMENTS IA : maximum 3 recrutements par club et 2 mouvements par joueur
  et par saison, urgence contrôlée également ; les cascades de 4/5 clubs sont
  bloquées.
- FORME : les rapports de match convertissent désormais la condition stockée
  0..100 en rating 0..20 avant affichage ; plus de `forme 100/20`.
- run_tests.py : 10/10 ALL OK ; error.log 0 octet.


---

## Annexe S — Iteration 29 (formation vendue / contrats / mercato page)

- CENTRE DE FORMATION : une promotion vendue reste visible dans l'historique
  du centre mais son statut est désormais explicite `FORMATION • VENDU •
  AILLEURS (Lx)` ; aucune action de formation ne reste disponible sur ce
  joueur sorti du club.
- TRANSFERTS : ouvrir la page force l'onglet MARCHÉ (index 1), donc ne
  reconstruit plus l'historique lourd laissé par la visite précédente.
- CONTRATS : les messages de fin de contrat alertent et proposent explicitement
  de prolonger avant le départ. Les joueurs en dernière année peuvent refuser
  si leur temps de jeu est faible ou si leur ambition dépasse le projet du
  club. À expiration réelle, un joueur manager passe immédiatement libre,
  reçoit une news et un message `contract_expired`, avec historique gravé.
- run_tests.py : 10/10 ALL OK ; error.log 0 octet.


---

## Annexe T — Iteration 30 (messagerie éditoriale / blessures entraînement)

- BRIEFS : cooldown du mode quotidien (un brief tous les 2 jours maximum),
  cadence hebdomadaire conservée le lundi, et filtre éditorial par rubrique
  sur les derniers briefs (performances 7 j, formation 7 j, médical 10 j,
  transfert 5 j). Les messages restent regroupés mais le corps reçoit un
  ton `À retenir` quand il y a blessure/contrat/offre, sinon `La vie du club`.
  Le titre stable conserve l'historique et facilite la lecture.
- BLESSURES À L'ENTRAÎNEMENT : `apply_training_schedule()` collecte les noms,
  jours d'indisponibilité et IDs ; il écrit une news et un message non lu
  `training_injury` avec le protocole médical suggéré/action_data.
- run_tests.py : 10/10 ALL OK ; test_messagerie a validé cadence, déduplication,
  quotidien, extinction complète et anniversaires ; error.log 0 octet.


---

## Annexe U — Iteration 31 (glyphes hérités / icônes oubliées)

- MESSAGES : ajout de `clean_message_text()` au rendu des détails inbox et
  dialogues : les anciens glyphes corrompus (U+FFFD, séquences `�\x81`,
  contrôles) sont remplacés visuellement sans modifier les sauvegardes.
- DIRECTION SPORTIVE : le bloc PALMARÈS reçoit désormais une vraie icône
  trophée vectorielle, centrée dans son badge.
- RECHERCHE : la loupe est redessinée QPainter (badge global + recherche
  messagerie), sans emoji ni police dépendante.
- INFRASTRUCTURE/COMPLEXE : toutes les cartes de bâtiments et services
  utilisent `_make_icon()` vectoriel (tribunes, éclairage, parking, médical,
  formation, marketing, bar, boutique, terrains, événements, fan zone).
- run_tests.py : 10/10 ALL OK ; error.log 0 octet.


---

## Annexe V — Coupe refondue (tableau 64 places + affichage lisible)

### BUG CORRIGÉ : « R4 avec 3 gagnants »
- Le club exempté était retiré du tirage mais JAMAIS réinjecté dans les
  qualifiés : à chaque tour impair un club disparaissait. Constat : 61 clubs
  -> 30 matchs (R1), 15 (R2), 7 (R3), 3 (R4)… la coupe s'arrêtait avant la
  finale et certains clubs ne jouaient jamais.
- Nouveau modèle : tableau à la PUISSANCE DE 2 supérieure (61 clubs -> 64
  places, 60 -> 64 aussi). Les places libres deviennent des EXEMPTÉS attribués
  aux clubs les plus réputés (têtes de série), enregistrés dans
  meta `cup_byes_<season>` et RÉINJECTÉS dans les qualifiés au tour suivant.
- Vérifié : 32 -> 16 -> 8 -> 4 -> 2 -> 1, six tours, un seul champion, aucun
  club perdu, palmarès écrit.

### TIRAGE PLUS RÉALISTE ET VARIÉ
- Tirage par POTS : les clubs sont classés par réputation, puis les gros sont
  appariés aux petits pour le 1er tour (pas de choc entre cadors d'entrée).
- Graine de tirage composée saison + tour + empreinte des qualifiés + date :
  deux saisons donnent des tableaux DIFFÉRENTS (vérifié en sonde).
- Exemptés annoncés dans la news du tirage.

### AFFICHAGE COUPE (fini les « R1 / R2 / R3 » bruts)
- Noms de tours explicites : 32es DE FINALE, 16es, 8es, QUARTS,
  DEMI-FINALES, FINALE.
- Filtres de tour : boutons TOUS LES TOURS + un bouton par tour.
- Chaque confrontation est une CARTE : nom du tour + date à gauche, les deux
  clubs l'un au-dessus de l'autre, score central, mention « 10 m » en cas
  d'égalité ; le club du joueur est surligné.
- Bandeau PARCOURS : nombre de tours joués, dernier résultat et adversaire, ou
  prochaine confrontation ; KPI tour en cours / matchs au tableau / statut.
- Palmarès conservé en bas de page.
- Tests : run_tests.py 10/10 ALL OK ; sondes coupe (tableau complet, tirages
  différents, affichage 28 cartes) ALL OK ; error.log 0 octet.


---

## Annexe W — Coupe : clic sur une confrontation = fiche CLUB

- `open_cup_row()` n'ouvre plus la fiche d'un joueur : un menu propose les
  DEUX clubs de la confrontation (DOMICILE / EXTÉRIEUR), et le choix ouvre
  `show_club_profile()` (effectif, classement, réputation, couleurs).
- Curseur main sur le tableau et libellé d'aide mis à jour.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe X — Effectif / popup de but / tableaux de coupe

### EFFECTIF : colonnes équilibrées
- Nouvelle méthode `_fit_roster_columns()` : chaque colonne reçoit la largeur
  de son EN-TÊTE ou de son texte le plus long (+ marge), puis l'espace
  excédentaire est réparti AU PRORATA. La dernière colonne n'absorbe plus tout
  le reste. Largeur bornée 44–250 px, recalculée après chaque remplissage et
  après un changement d'ordre/visibilité.

### POPUP DE BUT (match 2D)
- Carte agrandie et lisible : fond sombre translucide + liseré à la couleur du
  club, centrée sur le terrain.
- Le CLUB s'affiche en grand avec retour à la ligne automatique (2 lignes si
  nécessaire, texte jamais coupé en plein mot), le buteur en dessous.
- Clignotement conservé : encre blanche <> couleur du club, ~3 Hz.

### VUE COUPE : tableaux plus compacts
- Cartes de confrontation réduites (hauteur 44 px) : pastille courte
  (`32es · 12/03`), clubs en 8,5 pt sur deux lignes serrées, score 56 px.
- Libellés courts des tours (32es/16es/8es/1/4/1/2/FINALE) en plus des noms
  complets dans le titre du panneau.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe Y — Effectif lisible + emblèmes vectoriels partout

### EFFECTIF : l'ÉTAT est revenu, les notes remplacent les étoiles
- La colonne ÉTAT affichait une simple espace colorée : elle était donc
  INVISIBLE. Elle reçoit désormais une pastille DESSINÉE (`_status_dot_pixmap`) :
  verte = apte, orange = fatigué, rouge = blessé/suspendu, violet = sur la liste.
  Le tooltip garde le détail (jours de blessure, suspension, cartons).
- NIV et POT n'affichent plus d'étoiles mais une NOTE sèche (/20), ce qui
  libère de la place : colonnes réduites (42 px) et colonne JOUEUR agrandie
  (police 9 pt, largeur calculée jusqu'à 340 px).
- L'équilibrage `_fit_roster_columns()` tient compte de ces nouvelles largeurs.

### EMBLÈMES DE PAGES
- 15 emojis d'emblèmes remplacés par des icônes QPainter (aucune dépendance à
  la police emoji) : calendrier, statistiques, centre de match, centre de
  formation, messagerie, historique des transferts, staff, archives, sauvegarde,
  cadenas du campus fermé, cartes de match, complexe.
- Nouvelles formes ajoutées : disquette, livre/archives, cadenas, cartes.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe Z — Icônes réécrites et centrées au pixel

### DESSIN
- `_make_icon()` réécrit en REPÈRE CENTRÉ : translation au centre exact du
  pixmap, plus aucune conversion en entiers (fin du décalage d'un demi-pixel).
- Compensation du demi-pixel sur les tailles PAIRES (le centre géométrique
  tombe entre deux pixels) : rendu parfaitement symétrique de 14 à 48 px.
- Épaisseur de trait PROPORTIONNELLE à la taille (1,25 px mini, 7,5 % de la
  largeur), extrémités rondes, marge de sécurité ~16 % de chaque côté.
- 20 formes vectorielles distinctes : grille, effectif, tactiques, terrain,
  chrono, bâtiment, enveloppe, transferts, calendrier, finances, staff,
  trophée, loupe, disquette, livre, cadenas, cartes, menu, engrenage, retour.
- Formes 1/5/10 recentrées verticalement (elles étaient 1 à 2,5 px trop haut).

### BLOCS
- Taille du pictogramme normalisée à ~60 % du bloc pour tous les badges.
- Icône du Centre de match : le `setText("⚽")` du rafraîchissement écrasait le
  pixmap (puce vide) — remplacé par un `setPixmap` (couleur atténuée quand
  aucun match n'est jouable).

### VALIDATION
- Sonde de centrage : boîte englobante non transparente comparée au centre du
  pixmap pour les 13 puces du menu et les 20 formes → décalage maximal 1 px,
  aucune icône vide.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AA — Vraie évolution des joueurs + endurance allégée

### POURQUOI LA FICHE SEMBLAIT STATIQUE
- Le niveau /20 est la moyenne de 5 attributs (0-100) ramenée sur 20 : +1 sur
  UN attribut ne déplace la note que d'un dixième de point. Les gains de séance
  (probabilité ~4 %) étaient donc invisibles, et les points « perdus » quand
  l'attribut de prédilection était au plafond.

### NOUVEAU MOTEUR : `process_player_development()` (chaque lundi)
- Table `player_dev_progress` : POINTS fractionnaires accumulés par joueur.
  Dès qu'un point est complet, un attribut adapté au poste gagne +1 : la fiche
  bouge régulièrement, plus seulement au hasard d'une séance.
- Facteurs : courbe d'âge (1,45 jusqu'à 18 ans → 0 après 31), écart au
  potentiel, temps de jeu, assiduité (séances des 21 derniers jours), moral,
  niveau du centre de formation du club (ou division pour les clubs IA).
- BONUS JEUNE À FORT POTENTIEL (≤20 ans, écart ≥4) : ×1,3 pour que les pépites
  décollent vraiment.
- REPLI : si les attributs de prédilection sont au plafond, les points vont vers
  un autre attribut perfectible au lieu d'être perdus.
- RÉGRESSION : dès 29 ans, points de déclin vers endurance/vitesse/placement ;
  accentué à 31, 32 et 34 ans. Journalisée 'Vieillissement'.
- Journal : chaque point écrit dans `player_training_log`
  ('Développement' / 'Vieillissement') donc la fenêtre Évolution l'affiche.
- News automatique quand un joueur change de NOTE /20.

### ENDURANCE
- Ateliers : fatigue Normale 2 → 1, Élevée 4 → 3.
- Récupération quotidienne : +2 → +3 (adjoint +2 en plus, soit +5/jour).
- Matchs IA : fatigue 3-6 → 2-4.

### CALIBRATION VÉRIFIÉE (sonde : 12 semaines)
- 8 joueurs sur 9 progressent d'un point de note, endurance +2 à +6.
- Vétéran 33 ans : 10 → 9 avec endurance 60 → 54.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AB — Bouton menu, écran de démarrage, aperçu club, écussons

### BOUTON MENU DU HAUT
- Remplacé par un **QToolButton** (conçu pour les boutons icône seule) : Qt
  centre alors réellement le pictogramme, contrairement au QPushButton vide qui
  laissait un décalage. Style conservé (fond, liseré, survol, arrondi 12).

### ÉCRAN DE DÉMARRAGE
- Panneau à largeur stable (500-560 px), marges 34/20/34/16, interligne 12.
- Hauteurs harmonisées : REPRENDRE 86 px, NOUVELLE CARRIÈRE 78 px, boutons
  secondaires 62 px, QUITTER 56 px.
- Icônes vectorielles ajoutées sur CHARGER (cartes), SAUVEGARDES (disquette),
  OPTIONS (menu), CRÉDITS (équipe), QUITTER (retour) — textes sans glyphes
  décoratifs qui se décalaient.

### APERÇU DE CRÉATION D'ÉQUIPE
- `ClubIdentityPreview` réécrit : **ratio 300x175 verrouillé**, taille fixe
  400x233, plus d'étirement ni de zone vide.
- Fond en dégradé aux couleurs du club, blason et maillot recalculés sur la
  hauteur réelle, plaque de nom lisible en bas de carte.

### ÉCUSSONS DES CLUBS IA
- `draw_badge()` valide désormais `color1/color2` : couleur invalide, vide ou
  transparente → teinte dérivée de façon stable de l'identité du club, et
  seconde couleur assombrie automatiquement. Plus aucun blason sans couleur.

### VALIDATION
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AC — Aperçu de création d'équipe refait

### ÉCUSSON
- Forme HÉRALDIQUE dessinée en QPainterPath (épaules, flancs, pointe basse),
  dégradé principal → secondaire, double liseré (extérieur clair + intérieur),
  initiales centrées avec ombre portée. Plus de simple carré arrondi.

### MAILLOT
- Proportions réelles (corps large, manches courtes, encolure en V, ourlet),
  construit en un seul chemin vectoriel.
- RAYURES CLIPPÉES dans le vêtement (setClipPath) : vertical, bandes,
  écharpe, damier, dégradé — plus de rayures qui dépassent ou se déforment.
- Ombre portée douce sous le maillot, col en couleur secondaire, numéro au
  torse (9).

### CARTE D'APERÇU
- Fond « stade » : dégradé aux couleurs du club, halo radial, cercle de
  terrain et ligne médiane très discrets.
- Plaque de nom en bas avec pastilles des deux couleurs et nom du club.
- Ratio 16:9 verrouillé (320x180) : l'aperçu ne se déforme plus.

### PAGE DE CRÉATION
- Aperçu agrandi (s'étire avec la fenêtre), résumé collé dessous.
- Nouveaux boutons de MOTIF DU MAILLOT (Rayures / Bandes / Écharpe / Damier /
  Dégradé) qui mettent l'aperçu à jour en direct.
- Colonne de formulaire en zone défilante : plus de contenu coupé sur petits
  écrans ; libellés à retour à la ligne pour éviter le débordement horizontal
  (fenêtre 1180x790, minimum 900x600).

### VALIDATION
- Rendus de contrôle hors écran (4 motifs + dialogue complet) : aucun
  débordement, aucune icône vide.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AD — Page de création : tout tient sans défilement

- FENÊTRE : 1140 x 700 (minimum 900 x 540). Le contenu occupe ~585 px de haut,
  donc plus de barre de défilement sur un écran 768p ou plus.
- DESCRIPTIONS : les cartes « Ligue » et « Difficulté » (une soixantaine de
  pixels chacune) deviennent de simples lignes colorées avec liseré gauche.
- COULEURS : principale et secondaire passent en DEUX COLONNES, hauteur des
  boutons 40 → 32 px.
- CHAMPS : 38 → 32 px ; espacements du formulaire 12 → 7 px, marges 18 → 12 px.
- EN-TÊTE : titre sur une seule ligne (13 pt au lieu de 16 pt sur deux lignes).
- APERÇU : hauteur plafonnée à 230 px (le ratio 16:9 est conservé par le
  dessin, qui se centre au lieu de s'étirer).
- Le panneau reste défilant en dernier recours (petits écrans), mais le
  contenu standard s'affiche entièrement d'un coup.
- run_tests.py 10/10 ALL OK ; rendu de contrôle 1140x700 : aucun défilement,
  error.log 0 octet.


---

## Annexe AE — Création : hauteur maîtrisée et ratio du maillot

- HAUTEUR : le contenu utile passe de 585 à ~544 px.
  · MOTIF DU MAILLOT est désormais sur la MÊME LIGNE que son libellé
    (boutons de 26 px) ;
  · l'aide couleurs tient sur une seule ligne ;
  · espacements du formulaire 7 → 6 px et marges 14/12 → 14/10.
- FENÊTRE : dimensionnée à l'écran disponible (max 1180 x 720, marge 30/40 px),
  minimum 900 x 520. Sur un écran 768p, plus de barre de défilement.
- APERÇU : hauteur portée à 262 px (au lieu de 230) pour occuper la colonne.
- RATIO DU MAILLOT : largeur 0,44 → 0,52 de la hauteur (ratio ~0,84) : le
  maillot n'est plus étiré en longueur ; l'écusson garde ses proportions
  (0,36 de hauteur, ratio 1,20).
- run_tests.py 10/10 ALL OK ; rendu de contrôle 1180x720 sans scroll ;
  error.log 0 octet.


---

## Annexe AF — Écran de démarrage et fenêtre OPTIONS

### ÉCRAN DE DÉMARRAGE
- Nouvelle icône PLAY (triangle dessinée) sur REPRENDRE et PLUS sur NOUVELLE
  CARRIÈRE : les deux gros boutons ont la même hauteur (80 px) et un vrai
  pictogramme, plus de glyphes décoratifs instables.
- Libellé de section « MENU PRINCIPAL » au-dessus de la carte carrière.
- Séparateur fin avant la rangée des boutons secondaires ; icônes vectorielles
  sur CHARGER, SAUVEGARDES, OPTIONS, CRÉDITS et QUITTER (20/18 px).
- Nouvelles formes d'icônes : 17 = plus, 18 = lecture.

### FENÊTRE OPTIONS
- Feuille de style PROPRE au dialogue (thème sombre complet) : fond dégradé,
  champs sombres, listes déroulantes, cases à cocher vertes, barre de
  défilement discrète. Elle ne dépend plus du style hérité de la fenêtre
  principale (qui laissait des zones blanches).
- En-tête : icône menu dessinée localement (aucune police), titre et
  sous-titre explicites.
- Onglets en pastilles : APPARENCE / MESSAGERIE / TRICHE / AIDE (sans emoji).
- APPARENCE : chaque réglage sur une ligne « titre + description » à gauche et
  contrôle à droite, alignés en haut du panneau.
- MESSAGERIE : chaque case tient sur UNE ligne avec son explication à droite
  (gain de hauteur) ; bloc presse compacté.
- Boutons : style unifié + bouton principal violet (ENREGISTRER).
- Fenêtre 780 x 600 (minimum 740 x 520).
- run_tests.py 10/10 ALL OK ; captures de contrôle vérifiées ; error.log 0o.


---

## Annexe AG — Accueil agrandi et THÈME CLAIR

### ACCUEIL
- Panneau élargi (560-640 px) et marges 38/24 : les boutons respirent.
- REPRENDRE / NOUVELLE CARRIÈRE : 96 px de haut (au lieu de 80), libellés
  15-15,5 pt, icônes lecture + (dessinées).
- Ligne secondaire : 64 px, QUITTER 58 px ; logo 200-262 px.
- Carte carrière 104 px ; libellé « MENU PRINCIPAL » et séparateur.

### THÈME CLAIR (nouvelle option)
- OPTIONS > APPARENCE > THÈME : choix « Clair » en plus de Nuit violette,
  Vert futsal et Noir & or.
- `light_stylesheet()` transforme la feuille sombre : les SURFACES très
  sombres deviennent claires, les textes clairs sont assombris, les BORDURES
  s'éclaircissent. Les dégradés d'ACCENT (vert, bleu, violet) sont préservés.
- `apply_theme_to_tree()` applique la même conversion aux styles INLINE des
  cartes et tableaux (stockés dans `_dark_qss` pour un retour au sombre sans
  perte). Réappliqué après navigation quand le thème clair est actif.
- L'écran d'accueil a un fond clair dédié (StartBackdrop.light).
- Les couleurs de boutons restent celles du jeu : vert (reprendre), bleu
  (nouvelle carrière), violet (actions principales), ce qui donne un thème
  clair coloré plutôt qu'un gris uniforme.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AH — Thème clair gris-blanc et listes déroulantes

### THÈME CLAIR MOINS BLANC
- Les surfaces passent d'un blanc pur à un **gris-blanc** : luminosité cible
  0.84 à 0.915 selon la profondeur (au lieu de 0.885 à 0.965).
- Textes encore plus foncés (0.14 de luminosité) et bordures plus présentes
  (0.70) : la hiérarchie des cartes redevient lisible.
- Fond d'accueil clair :
  #eef1f5 → #e3e8ef → #d4dce7 (au lieu de #f7fafd → #dde9f7).

### LISTES DÉROULANTES
- Chevron DESSINÉ (PNG généré une fois dans data/icons) à la place de la
  flèche native : `QComboBox::down-arrow`.
- Bouton de liste séparé par un liseré vertical de 30 px, zone de texte avec
  padding droit adapté (plus de texte sous la flèche).
- Liste déroulante aérée : fond dédié, bordure arrondie, marge interne 6 px,
  items de 28-30 px, sélection bleu profond.
- Appliqué à la feuille GLOBALE (chevron clair en thème sombre, foncé en
  thème clair) ET à la fenêtre OPTIONS (chevron #8fa3bd, items 30 px).
- run_tests.py 10/10 ALL OK ; captures vérifiées ; error.log 0 octet.


---

## Annexe AI — Noms, nationalités, base élargie, fiche club, libres

### NOMS ET NATIONALITÉS (22 pays)
- Nouvelle banque `NAME_BANK` : prénoms ET noms issus du MÊME pays, pour
  22 nationalités (France, Espagne, Portugal, Brésil, Argentine, Italie,
  Allemagne, Belgique, Maroc, Algérie, Tunisie, Sénégal, Côte d'Ivoire,
  Cameroun, Nigeria, Turquie, Serbie, Croatie, Pologne, Pays-Bas, Angleterre,
  Japon, Suède).
- `NATIONALITY_WEIGHTS` : majorité locale pour un championnat français (44 %)
  puis forte présence futsal/immigration (Portugal, Brésil, Maroc, Algérie…).
- `random_player_name()` garantit la cohérence prénom/nom/nationalité ; il
  remplace l'ancien tirage croisé (Lucas Okonkwo n'existe plus).
- Utilisé pour les effectifs de départ, les joueurs libres, les jeunes du
  centre et les pépites. Les anciens joueurs gardent leur nationalité.

### BASE DE DONNÉES PLUS LARGE
- Effectifs : 10 → 12 joueurs par club (720 joueurs dans le monde).
- Vivier de libres : petite base 50 → **140**, moyenne 100 → **280**,
  grande 200 → **520**.
- Vérifié : 720 joueurs, 18 nationalités représentées, 140 libres en « petite ».

### FICHE CLUB
- L'onglet **EFFECTIF & JOUEURS** s'ouvre PAR DÉFAUT.
- Nouvel onglet **🏆 PALMARÈS** : champions, promotions, relégations gravés
  (club_honours) + victoires en Coupe nationale (palmarès de la coupe), avec
  compteur de titres. État vide explicite pour un club sans trophée.

### RECRUTEMENT DES JOUEURS LIBRES
- Suppression des plafonds ajoutés précédemment : plus de limite de
  recrutements pour les LIBRES (clubs IA) ni de plafond de mouvements par
  joueur libre, ni de blocage dans les signatures d'urgence.
- Les transferts payants conservent leurs garde-fous (réalisme des mouvements).

### VALIDATION
- Sonde noms : 720 joueurs, 18 nationalités, 140 libres.
- Sonde fiche club : index par défaut = EFFECTIF, onglet PALMARÈS présent.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AJ — Maillots générés et réutilisés

### GÉNÉRATEUR PARTAGÉ (`ui_components.kit_pixmap`)
- Même dessin que l'aperçu de création (manches, encolure, ourlet, col,
  rayures CLIPPÉES), exporté en pixmap avec CACHE (identité + taille + motif).
- `kit_pattern_for(club_id, nom, motif_du_club)` : motif STABLE par club —
  le club du joueur garde son motif enregistré, les clubs IA reçoivent un
  motif déterministe dérivé de leur identité (jamais deux fois différent).

### AFFICHAGE
- DIRECTION SPORTIVE : maillot du club dans le bandeau d'accueil, à côté du
  message de bienvenue, rafraîchi avec les couleurs du club.
- FICHE CLUB : maillot à côté de l'écusson dans l'en-tête.
- FICHE JOUEUR : maillot du club du joueur dans l'en-tête (à droite du
  portrait), avec info-bulle du nom du club.
- MATCH 2D : les écussons de l'en-tête de match sont remplacés par les
  MAILLOTS des deux équipes (motif stable, couleurs réelles).
- `set_fixture_visual` continue de gérer les écussons du tableau de bord :
  seuls les en-têtes de match passent au maillot.

### VALIDATION
- Sonde : pixmaps générés pour les 5 motifs (96 px) et maillot présent sur la
  page Direction sportive (58x58 non nul).
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AK — Maillot : motif respecté et avatar-maillot

### BUG : LE MOTIF CHOISI ÉTAIT PERDU
- `ClubSetupDialog.values()` renvoyait `"kit_pattern":"vertical"` en dur :
  Damier, Écharpe, Bandes ou Dégradé étaient ignorés à la création.
- Correction : le dialogue renvoie maintenant le motif réellement sélectionné
  (`self.kit_state`). Vérifié : création avec Damier -> `club.kit_pattern='checker'`.

### MOTIF DES CLUBS IA
- `kit_pattern_for()` dérive un motif STABLE de l'identité du club quand aucun
  motif n'est enregistré : les clubs IA ont désormais rayures, bandes, damier,
  écharpe ou dégradé — plus de « tout en rayures ».
- Le motif du club du joueur reste celui de la création (ou du sélecteur).

### AVATAR = MAILLOT DU CLUB
- `draw_player_avatar()` dessine le maillot du CLUB DU JOUEUR (couleurs et
  motif réels, lus en base avec cache) en FOND, avec le numéro par-dessus.
- Le maillot séparé à côté du portrait dans la fiche joueur est supprimé :
  l'identité visuelle est dans l'avatar.
- Les avatars du club et des clubs IA suivent donc leur vrai maillot.

### OPTIONS : SÉLECTEUR DE MAILLOT
- Nouvelle ligne « MAILLOT DU CLUB » dans OPTIONS > APPARENCE :
  Rayures / Bandes / Écharpe / Damier / Dégradé.
- Le choix met à jour `club.kit_pattern`, vide le cache d'avatars et rafraîchit
  l'interface : utile pour corriger une carrière existante.
- run_tests.py 10/10 ALL OK ; sondes motif/avatar OK ; error.log 0 octet.


---

## Annexe AL — Couleurs du match 2D et vraie fin de saison

### MATCH 2D : COULEURS ET LOGOS
- `set_fixture_visual()` utilisait une couleur NEUTRE pour l'adversaire
  (`neutral`) : son écusson perdait ses couleurs. Il lit désormais la fiche
  du club par son nom et applique ses VRAIES couleurs.
- `display_team_colors()` (terrain 2D) renforce le contraste : déclenchement
  dès 150 de distance RGB, 46 de luminosité, 48° d'écart de teinte, ou si les
  DEUX équipes sont dans la plage verte — l'extérieur est alors décalé de
  120-170° avec une saturation/valeur lisibles. Fini les deux équipes vertes.

### FIN DE SAISON EN DEUX TEMPS
- Après le DERNIER match : plus de bascule immédiate. `check_season_end()`
  ouvre une FENÊTRE DE 18 JOURS (meta `season_end_date` / `season_deadline`),
  publie une news et un message `season_break` avec la date limite : contrats,
  prolongations, préparation.
- Pendant la fenêtre, le bouton reste **CONTINUER** et le calendrier avance
  normalement.
- À l'échéance, `maybe_open_new_season()` publie un message `season_ready` et
  le bouton devient **NOUVELLE SAISON**.
- Le clic appelle `start_new_season()` : clôture complète (primes, montées,
  descentes, archives, contrats, nouveaux effectifs), date au 1er juillet,
  nouveau calendrier généré, metas de saison nettoyées et bouton remis à
  CONTINUER. Le libellé est resynchronisé à chaque rafraîchissement
  (`sync_season_button`).
- Bug corrigé au passage : le contrôle « refuse de prolonger » lisait des
  colonnes absentes (KeyError 'technique') et cassait la clôture.

### VALIDATION
- Sonde : fenêtre ouverte à la fin des matchs, bouton CONTINUER puis
  NOUVELLE SAISON à l'échéance, clic -> 2027-07-01, 568 matchs créés, metas
  nettoyées.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AM — Mercato : cible signée ailleurs et concurrence

### « IL A SIGNÉ AILLEURS » — AVEC LE CLUB
- Nouveau `notify_rival_signing()` : toutes les offres en attente d'un joueur
  qui rejoint un autre club passent en statut `rival`, avec un message
  explicite : « X a signé à [CLUB] (détail). Ton offre est annulée — le
  dossier est clos. » + news.
- Les messages d'échéance ne disent plus « joueur indisponible » : si le
  joueur a un nouveau club (transfert) ou est parti libre, le NOM du club de
  destination est affiché. Sinon seulement, le dossier est « annulé ».
- Onglet OFFRES : statut « SIGNÉ À [CLUB] » pour ces dossiers.
- Les clubs IA qui signent un joueur LIBRE appellent aussi
  `notify_rival_signing()` (salaire indiqué) : si le manager avait une offre
  en cours, il est prévenu immédiatement.

### CONCURRENCE RÉALISTE
- Une offre SOUS le prix demandé peut être DOUBLÉE par un club rival
  (18 % de chance) : un club de réputation supérieure avec le budget suffisant
  enlève le joueur au prix demandé, l'historique du joueur est gravé et le
  manager reçoit le message « signature manquée » nommant l'acheteur.
- Conséquence : payer le prix demandé SÉCURISE la cible ; négocier à la baisse
  comporte un vrai risque sportif.

### VALIDATION
- Sonde : offre 50 000 € sur une cible vendue à un autre club -> titre
  « Mercato • signature manquée », corps nommant le club, outcome `rival`,
  onglet OFFRES « SIGNÉ À AVENIR DE LONDRES ».
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AN — Centre des transferts actionnable

### ACTIONS DIRECTES DANS L'ONGLET OFFRES
- Barre d'actions sous les deux tableaux : OUVRIR LE DOSSIER, ACCEPTER,
  REFUSER, CONTRE-OFFRE.
- Elle s'active uniquement sur un dossier **prêt** (statut `ready`) et de type
  décidable (market_offer, transfer_sale, transfer_sale_counter,
  contract_offer, free_agent_contract). Sinon les boutons restent grisés.
- L'identifiant du message est stocké dans la première cellule (Qt.UserRole) :
  le tri des colonnes ne casse plus la sélection.
- ACCEPTER/REFUSER/CONTRE-OFFRE passent par le même dispatcher que la
  messagerie (`_resolve_message`), puis rafraîchissent l'onglet.
- OUVRIR LE DOSSIER bascule sur la messagerie et sélectionne le message
  correspondant (`_open_message_by_id`).

### BADGE SUR LE MENU TRANSFERTS
- Nouvelle pastille orange sur l'entrée **Transferts** du menu latéral :
  compte les dossiers `ready` (offres reçues/envoyées, contrats) à traiter.
- Mise à jour à chaque rafraîchissement, masquée quand tout est réglé.

### VALIDATION
- Sonde : sélection d'une offre reçue -> trois boutons actifs ; badge visible
  et compteur = 1 ; clic REFUSER -> message `handled` et onglet rafraîchi.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AO — Coupe Inter-Ligue

### RENOMMAGE
- « Coupe nationale » → **Coupe Inter-Ligue** partout (news, messages, fiches,
  palmarès, onglet, libellés de match).

### EXEMPTÉS ALÉATOIRES
- Les places libres du tableau (61 clubs → 64) sont attribuées par **tirage au
  sort**, plus par réputation : `rng_byes` mélange tous les clubs et sort les
  exemptés. Vérifié : exemptés avec réputations 79 / 45 / 64 / 28.

### PRIMES
- Barème par tour franchi (versé au club du manager, catégorie « Coupe » dans
  les finances + news) :
  32es 15 000 €, 16es 30 000 €, 8es 55 000 €, quarts 100 000 €,
  demies 200 000 €, finale 300 000 €, **vainqueur 1 000 000 €**.

### ESPACEMENT
- `_cup_round_date()` vérifie désormais les matchs du CLUB DU JOUEUR : un tour
  n'est programmé que s'il est à **4 jours ou plus** de tout autre match.
  Avec le calendrier hebdomadaire d'automne, la coupe démarre donc en novembre
  (semaines libres), puis tous les ~4 semaines (trêve hivernale sautée).
  Plus de rafales « tous les 3 jours ».

### RAPPORTS
- Les matchs de coupe du manager écrivent un rapport `ai_match_report` : le
  clic dans le calendrier affiche les buteurs (plus de « pas de rapport »).
- Libellés corrigés : plus de « JOURNÉE 03 » pour un tour de coupe —
  `fixture_tag()` affiche **COUPE R1/R2…** dans l'en-tête, le sous-titre, la
  news du match et le rapport simplifié. La news de résultat utilise aussi
  l'étiquette de coupe.
- run_tests.py 10/10 ALL OK ; sonde coupe 5 (exemptés, primes, écart ≥ 4 j,
  6 tours, palmarès) OK ; error.log 0 octet.


---

## Annexe AP — Coupe : exemptés vérifiés et visibles

### CALCUL (60 équipes)
- Tableau à la puissance de 2 supérieure : **64 places**.
- Exemptés = 64 − 60 = **4** ; matchs du 1er tour = (60 − 4) / 2 = **28**.
- Qualifiés au tour 2 = 28 vainqueurs + 4 exemptés = **32** (tableau parfait :
  32 → 16 → 8 → 4 → 2 → 1).
- Contrôlé pour 58 à 64 équipes : `matchs + exemptés = places/2` à chaque fois.

### AFFICHAGE
- Nouveau bandeau « **EXEMPTÉS DU 1ER TOUR (4) : club A • club B • …** »
  sous le parcours du club.
- Dans le tableau, chaque exempté apparaît comme une ligne dédiée
  « 32es · EXEMPTÉ · Nom du club » (liseré pointillé violet), donc le premier
  tour affiche bien **28 matchs + 4 exemptés = 32 lignes**.
- Sonde : 60 clubs → 4 exemptés, 28 matchs, 32 lignes, libellé correct.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AQ — Page Coupe immersive

### IDENTITÉ DU TOURNOI
- Héros dédié (dégradé violet/bleu nuit, trophée vectoriel 36 px) avec le nom
  **COUPE INTER-LIGUE** en 15 pt, une ligne d'édition
  « ÉDITION n • SAISON n • 60 CLUBS • 6 DIVISIONS • 4 EXEMPTÉ(S) » (chiffres
  calculés en base) et le rappel des règles.
- Encart « EN JEU » à droite : prime du prochain tour du club
  (« 16es DE FINALE : 30 000 € »), « ÉLIMINÉ • 1 000 000 € au vainqueur » si
  le club est sorti, ou la cagnotte finale.

### DIVISIONS VISIBLES
- Chaque club des cartes de match porte une **pastille de division**
  (`L1` or, `L2` argent, `L3` vert, `L4+` orange) en texte riche.
- Légende dans l'en-tête du tableau : « Lx = division du club (L1 = élite) ».

### PETITS POUCETS
- Bandeau « **PETIT POUCET • L6 • AS Avignon (+5 autres en L6) · encore en
  lice au 16es** » (club de la plus petite division encore en course).
- Sous-ligne « Survivants par division : L1 ×7 · L2 ×5 · … · L6 ×6 — 25
  club(s) hors L1 encore en course ».
- **Badge EXPLOIT** (bordure or + étiquette) sur toute confrontation où un club
  sort un adversaire situé **au moins deux divisions au-dessus**.
- Les exemptés restent listés par leur nom dans le bandeau et en lignes
  « 32es · EXEMPTÉ · club » (hauteur réduite à 32 px pour gagner de la place).

### VALIDATION
- Sonde rendu : éditions/divisions/exemptés corrects (60 clubs, 6 divisions,
  4 exemptés), prime en jeu 15 000 € puis 30 000 € après qualification,
  petit poucet qui suit les survivants (10 → 6 clubs de L6), 3 cartes EXPLOIT
  au 1er tour simulé.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AR — Champion de Ligue 1, classement et fin de saison

### CAUSE RACINE (sauvegarde réelle analysée en lecture seule)
- `user_season_aggregate()` comptait les matchs de **coupe** (seuls les amicaux
  étaient filtrés) : la ligne de classement du club affichait 22 matchs au lieu
  de 18 et `reconcile_user_results()` en déduisait un `career.matchday` faux
  (J23 au lieu de J19).
- `finish_match()` simulait les autres matchs avec ce compteur de carrière au
  lieu de la **journée du match** : après une journée de coupe, la simulation
  visait une journée inexistante. Résultat : les 29 matchs IA de la dernière
  journée (2032-03-01) n'ont jamais été joués.
- `check_season_end()` exigeant **zéro match non joué**, la saison ne pouvait
  plus se clôturer : ni titre, ni prime, ni fenêtre de fin de saison, ni bouton
  NOUVELLE SAISON.

### CORRECTIFS
- `user_season_aggregate()` : filtre strict
  `fixture_type='championship'` + `matchday < 100`. Le classement, les points et
  le compteur de journée ne comptent plus que le championnat.
- `finish_match()` : la simulation des matchs IA utilise la `matchday` du
  **fixture joué** (repli sur le compteur carrière) — plus de dérive.
- Nouveau `simulate_overdue_championship()` : rattrape chaque jour les journées
  de championnat passées mais non simulées. Les sauvegardes déjà bloquées
  s'auto-réparent au premier CONTINUER.
- `check_season_end()` et `process_season_transition()` filtrent la saison en
  cours et lancent le rattrapage avant de compter.

### TITRE ET PRIME
- Nouveau `crown_season_champion()` : dès que le **championnat** est terminé
  (même si la coupe continue), le leader de la division du club est couronné.
  Idempotent via `meta season_crowned_<saison>`.
- Si c'est le club du joueur : news « **CHAMPION DE LIGUE n** », message
  « Champion de Ligue n ! » dans la messagerie et **prime de titre** :
  L1 1 500 000 €, L2 500 000 €, L3 250 000 €, L4 150 000 €, L5 80 000 €,
  L6 40 000 € (catégorie Performance dans les finances).
- La clôture de saison grave ensuite le palmarès (`club_honours`) sans repayer
  la prime.

### TEST BOUT EN BOUT (copie de la sauvegarde bloquée)
- Classement club 1 : 22 matchs → **18** (10V 6N 2D, 36 pts) ; J23 → **J19**.
- Rattrapage : **29** matchs IA rejoués, 0 restant.
- Titre : +**1 500 000 €**, news CHAMPION, message « Champion de Ligue 1 ! ».
- Fenêtre : `season_end_date=2032-04-13`, `season_deadline=2032-05-01`, bouton
  qui passe à **NOUVELLE SAISON**.
- Transition : saison **7**, **568** fixtures générées, palmarès saison 6
  enregistré, prime payée **une seule fois**.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AS — Page Staff immersive et effets progressifs

### ICÔNES
- Les emojis des 8 postes sont remplacés par des **icônes vectorielles**
  dessinées dans `_make_icon` : loupe (recruteur), croix médicale (kiné),
  haltère (préparateur), calculatrice (comptable), presse-papiers (directeur
  sportif), sifflet (adjoint), mégaphone (marketing), équerre (architecte).
  Rendu identique quelle que soit la police Windows.

### IMMERSION
- Héros « PERSONNEL DU CLUB » en dégradé avec trophée vectoriel, masse
  salariale en grand et compteur « n/8 postes · niveau moyen x.x ».
- Bandeau **EFFETS ACTIFS** : une chip par employé présent, mise à jour en
  direct (`SCOUTING ×3`, `PAIE −8 %`, `FORME +3/j`, `RÉPUTATION +2/sem`…).
- Chaque employé reçoit un **nom et une nationalité** cohérents (générés une
  fois, stockés en meta `staff_name_<poste>` / `staff_nat_<poste>`), affiché
  avec son rang : DÉBUTANT, CONFIRMÉ, EXPERT, ÉLITE, LÉGENDE.
- Liseré de carte coloré selon le niveau (gris/vert/bleu/violet/or).
- Chaque carte montre l'effet **ACTUEL** (vert) et l'effet au **NIVEAU
  SUIVANT** (ambre), pour rendre la progression lisible.
- Bouton de formation dynamique : « FORMER • 3 600 € » avec coût et durée
  croissants ; bandeau de formation avec jours restants.

### EFFETS PROGRESSIFS (petit au début, fort au niveau 5)
| Poste | Niveau 1 | Niveau 5 |
|---|---|---|
| Recruteur | 1 mission parallèle | 5 missions |
| Kiné | −1 j soigné, +0 % | −3 j, +12 % |
| Préparateur | +10 % progression | +50 % |
| Comptable | −4 % paie staff | −12 % |
| Directeur sportif | +2 connaissance/lundi | +10 |
| Adjoint | +1 forme/jour | +5 |
| Marketing | +1 réputation/lundi | +3 |
| Architecte | −1 % devis, −3 % délais, 1 chantier | −7 %, −15 %, 5 chantiers |

- Formation : coût `base × (1 + 40 % par niveau)`, durée
  `14 j + 3 j par niveau` (3 600 € / 14 j au niveau 1, 5 000 € / 17 j au
  niveau 2…), un seul staff formé à la fois.
- Les effets sont réellement appliqués dans la simulation : paie du staff,
  récupération quotidienne, réputation hebdomadaire, connaissance shortlist,
  protocoles du kiné (jours + chance), progression à l'entraînement,
  chantiers de l'architecte, slots de scouting.

### VALIDATION
- Sonde : 8 cartes, noms générés, effets N1/N5 corrects, 6 embauches,
  masse salariale 16 000 €/mois, 7 chips actives, formation préparateur
  3 600 €/14 j → niveau 2 (+20 %), coût suivant 5 000 €/17 j, paie comptable
  progressive.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AT — Maillots et avatars corrigés partout

### CAUSES TROUVÉES
- La colonne `club.kit_pattern` vaut **« vertical » par défaut** : comme elle
  était toujours passée en « explicite », **tous les clubs IA portaient le même
  maillot à rayures**, quel que soit leur écusson.
- L'en-tête du match calculait le motif avec `kit_pattern_for(0, nom)` alors que
  la fiche club utilisait `(id, nom, motif)` : un club pouvait donc changer de
  maillot entre la fiche et le match.
- Le cache d'avatars ne contenait **pas le club** : un joueur transféré gardait
  les couleurs de son ancien club (d'où des maillots « pas les bons »).
- Le changement de motif dans OPTIONS ne purgeait ni le cache des clubs ni
  celui des avatars.

### CORRECTIFS
- `kit_pattern_for()` : pour un club IA, « vertical » (valeur par défaut) est
  traité comme **automatique** ; le motif est tiré d'un hash stable de l'ID du
  club. Le club du joueur conserve son choix. Répartition constatée sur 60
  clubs : 13 checker, 12 diagonal, 11 horizontal, 12 gradient, 12 vertical.
- Fiche club, en-tête de match et avatars utilisent désormais **le même motif**
  (vérifié club par club).
- Cache d'avatars : clé = joueur + taille + numéro + poste + **club + couleurs
  + motif + statut**. Un transfert rafraîchit immédiatement le maillot.
- `set_club_kit()` purge les deux caches.

### NOUVEAU RENDU
- Moteur unique `paint_kit()` dans `ui_components` : silhouette de maillot avec
  épaules courbes, manches, col, poignets, dégradé de tissu, reflet d'épaule,
  ombres latérales et de bas, contour net.
- Motifs **remplis** (rayures verticales/horizontales, sash, damier, dégradé)
  au lieu de simples traits.
- Vignettes `kit_pixmap` : mêmes couleurs, lisibles de 26 à 96 px.
- Avatars joueurs : **buste** de maillot aux couleurs du club, col rond,
  numéro contrasté (blanc ou marine selon la luminosité du maillot), halo aux
  couleurs du club, badges poste et blessure/suspension.
- L'aperçu de création de club utilise le même moteur que le jeu (plus de
  divergence entre l'aperçu et la fiche).

### VALIDATION
- Sonde cohérence : fiche = avatar pour les 12 premiers clubs, motif d'en-tête
  identique, 60 clubs bien répartis sur les 5 motifs.
- Planche sur copie de la sauvegarde : Arbot (orange/noir damier), Paris
  (rayé diagonal), Londres (rayures), Madrid (dégradé)… et avatars assortis.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AU — Écussons en relief et numéros lisibles

### ÉCUSSONS (moteur unique `paint_crest`)
- Formes nettes : **bouclier** à coins arrondis et pointe, cercle, losange,
  carré moderne, monogramme (cercle + bande diagonale).
- Rendu en couches : **ombre portée**, émail en dégradé vertical, bande basse
  plus dense, **reflet diagonal**, double liseré (interne + anneau extérieur).
- Monogramme **contrasté** : lettres sombres sur écusson clair, blanches sur
  écusson sombre, avec ombre et liseré opposé — plus de sigle illisible sur un
  blason blanc.
- Utilisé par `draw_badge()` (classements, fiche club, en-têtes, sauvegardes,
  rapports) **et** par l'aperçu de création de club : plus de divergence entre
  l'aperçu et le jeu.

### NUMÉROS DE MAILLOT
- Le numéro est désormais dessiné en **chemin vectoriel** avec :
  - une **ombre portée** décalée ;
  - un **contour contrasté** épais (sombre sur numéro clair, clair sur numéro
    sombre) ;
  - une couleur de base calculée sur la luminosité du maillot.
- Résultat : lisible sur les damiers, rayures et dégradés, y compris
  blanc sur blanc.

### VALIDATION
- Planche de contrôle : 5 formes d'écussons × 6 paires de couleurs, lisibles de
  24 à 108 px ; numéros testés sur damier blanc, rayures, dégradé clair et
  maillot sombre.
- Planche finale sur copie de la sauvegarde : écussons, maillots et avatars
  cohérents pour 8 clubs.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AV — Joueurs libres : maillot uni

### PROBLÈME
- Dans les sauvegardes, un joueur libre conserve souvent un `club_id` non nul
  (dernier club) avec `is_free_agent=1`. L'avatar affichait donc le maillot de
  son **ancien club**, ce qui le rendait indistinguable d'un joueur sous
  contrat.

### CORRECTIF
- `_club_jersey_identity()` teste désormais **`is_free_agent` en priorité** :
  tout joueur libre (ou sans club) reçoit une identité neutre
  `(0, #565f6d, #232831, "solid")` → **maillot uni graphite**, col et poignets
  sombres, sans motif ni couleurs de club.
- Le numéro reste dessiné avec son contour contrasté (lisible sur le gris).
- Le cache d'avatars inclut cette identité : un joueur qui signe dans un club
  reprend immédiatement les couleurs de ce club, et inversement s'il est libéré.

### VALIDATION
- Comparatif sur copie de sauvegarde : 4 joueurs de clubs (damier orange,
  sash bleu, rayures, dégradé) puis 4 libres en gris uni — distinction
  immédiate.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AW — Transferts : dossiers clos, page OFFRES et offres spontanées

### BUG « L'ACTION RESTE BLOQUÉE »
- Une contre-offre acceptée était bien traitée en base (message `handled`,
  indemnité débitée, arrivée programmée) mais l'onglet OFFRES continuait à
  afficher **« CONTRE-OFFRE REÇUE »** : le libellé des dossiers fermés était
  déduit de `outcome`, pas du statut.
- Correctifs :
  - les dossiers fermés affichent **« ACCORD • CLOS »** (achat) ou
    **« VENDU • ACCEPTÉ »** (vente) ;
  - l'issue `accepted` + `final_fee` est désormais **écrite dans
    `action_data`** à l'acceptation ;
  - une case **« AFFICHER LES DOSSIERS CLOS »** (décochée par défaut) masque
    les dossiers traités : plus de faux « en attente » à l'écran ;
  - `_offers_dirty` est posé à chaque résolution pour forcer le rebuild.
- L'acceptation d'une contre-offre paie exactement le **prix demandé**
  (`counter_fee`) et respecte le **salaire réclamé** (`counter_salary`).

### PAGE OFFRES IMMERSIVE
- Héros « CENTRE DES TRANSFERTS » (dégradé, icône vectorielle) avec **budget
  transferts** en grand et **prochaine échéance**.
- Bandeau de synthèse : achats actifs, offres reçues à traiter, dossiers clos
  (masqués ou non).
- Statuts **colorés** : attente (ambre), contre-offre (violet), décision
  attendue (vert), dossier clos (gris), signé ailleurs (rouge).
- **Avatar du joueur** dans chaque ligne, dossiers actifs triés avant les clos,
  arrivées annoncées libellées « ARRIVÉE PROGRAMMÉE ».

### OFFRES SPONTANÉES (hors liste)
- `generate_transfer_interest()` peut désormais viser un joueur **non listé** :
  - environ 5 % par jour, limité à **une offre tous les 18 jours** ;
  - cible parmi les joueurs de valeur du club (effectif > 9) ;
  - prix **au-dessus de la valeur** (`max(prix demandé ×1,05 ; valeur ×1,22
    à ×1,85)`), acheteur solvable uniquement ;
  - message « **Offre spontanée • Club** », prime affichée en %, news Mercato.
- Les offres reçues restent négociables (accepter / refuser / contre-offre) et
  se terminent proprement dans l'onglet OFFRES.

### VALIDATION
- Sonde achat : contre-offre acceptée → message `handled`, budget −150 000 €
  (prix demandé), arrivée programmée, ligne « ACCORD • CLOS ».
- Sonde vente : offre spontanée acceptée → budget +300 000 €, joueur transféré,
  ligne « VENDU • ACCEPTÉ ».
- Sonde génération : 3 à 5 offres spontanées sur 120 jours, toutes sur des
  joueurs **non listés**, primes de +56 % à +119 %.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AX — Fins de contrat, durées et prétentions salariales

### 1) LES JOUEURS À 0 AN RESTAIENT AU CLUB
- La « réparation » d'anciennes sauvegardes remettait `contract_years=2` aux
  contrats à 0 an : les joueurs expirés restaient donc dans l'effectif.
- Correctifs :
  - la réparation **libère** désormais le joueur (`is_free_agent=1`,
    `contract_years=0`, retiré de la liste des transferts) ;
  - nouvelle migration `free_agents_clean_v1` pour les sauvegardes existantes ;
  - nouveau **contrôle quotidien** `process_contract_expiries()` : tout joueur à
    0 an part libre immédiatement, avec news + message s'il appartient au club
    du manager.

### 2) LES LIBRES APPARAISSAIENT SUR LES FICHES DE CLUB
- Un joueur libre conserve souvent son ancien `club_id` : les requêtes
  d'effectif le listaient encore.
- Filtre `COALESCE(is_free_agent,0)=0` ajouté à : fiche club, page Effectif,
  compteurs d'effectif, disponibilités (6 requêtes), paie des joueurs,
  développement hebdomadaire. Un libre n'est plus ni listé, ni payé, ni entraîné.

### 3) « LES JOUEURS N'ACCEPTENT QUE 2 ANS »
- La durée exigée valait `max(2, contract_years)` : un libre (0 an) demandait
  donc toujours 2 ans, un joueur sous contrat pouvait exiger 4-5 ans.
- Nouveau `contract_demand_years()` : **3-4 ans** pour les 21 ans et moins,
  **3 ans** jusqu'à 24 ans, **2 ans** jusqu'à 30 ans, **1 an** au-delà.
  Une offre plus longue que la durée demandée est acceptée.

### 4) PRÉTENTIONS SALARIALES TROP ÉLEVÉES
- La demande partait du **salaire actuel** (`salaire × 1,06 + bonus`) : un
  salaire déjà surpayé faisait boule de neige à chaque renouvellement.
- La demande est désormais **ancrée sur le salaire juste** :
  `base = max(salaire juste × 1,02 ; salaire actuel × 0,85)` puis
  **plafond `salaire juste × 1,35`**, avant les ajustements de surqualification
  et de réputation.
- Exemple mesuré sur la sauvegarde : un niveau 19 de Ligue 1 passait de
  **110 000 €/mois** de demande à **18 000 €/mois**.
- Les exigences des joueurs libres suivent : médiane à 2 000 €, maximum 12 000 €
  au lieu de 14 000 € + fourchette haute.

### VALIDATION
- Sonde effectifs : club 1 → 33 joueurs en base mais **32 listés** (1 libre
  exclu) ; club 3 → 12 listés / 1 libre exclu ; paie filtrée < paie brute.
- Sonde expiration : 2 joueurs à 0 an (club 1 et club 2) → libres immédiatement.
- Sonde durées : 3 ans accepté pour un jeune libre, 1 an refusé avec
  contre-proposition à 3 ans, 4 ans accepté.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AY — Terrain 2D, popup de but et rapport de match

### COULEURS DES PIONS
- `display_team_colors()` changeait la TEINTE du club adverse dès que les deux
  maillots étaient un peu proches : Arbot (orange) contre Metz (rouge) donnait
  des pions adverses **verts**. La fonction conserve désormais les couleurs
  réelles ; si les maillots sont vraiment identiques, elle se contente
  d'éclaircir/assombrir l'extérieur.

### MAILLOTS SUR LE TERRAIN
- Nouveau `Pitch2DWidget.set_team_kits(home_pix, away_pix)` : les pions sont
  dessinés avec le **maillot du club** (couleurs + motif, via `kit_pixmap`),
  numéro de dossard contrasté sur la poitrine, anneau discret et **anneau doré
  pour le gardien**.
- `start_match()` transmet les maillots des deux clubs (motif compris) ;
  la fenêtre propre du centre de match les efface (`set_team_kits(None,None)`).
- Repli automatique sur les formes cercle/losange si aucun maillot n'est fourni.

### POPUP DE BUT
- La popup plein écran mesurait la largeur sur le nombre de caractères et
  restait bloquée à 420 px : « ARBOT FUTSAL » passait sur deux lignes.
- Largeur calculée sur la **métrique réelle** de la ligne « BUT ! CLUB »
  (lettrage + padding), hauteur fixe 138 px, police réduite si nécessaire :
  le nom du club reste sur une seule ligne.
- La popup 2D du terrain réduit aussi sa police au lieu de couper le nom
  (`TextSingleLine`).

### RAPPORT DE MATCH
- Les écussons étaient dessinés avec des couleurs codées en dur (violet/bleu).
- Le rapport lit désormais `club.color1/color2/logo_pattern` : **écusson réel**
  de chaque club, accompagné de son **maillot** (couleurs + motif) de part et
  d'autre du score.

### VALIDATION
- Sonde couleurs : Arbot (#c47220) / Metz (#c0392b) restent orange et rouge.
- Rendu terrain : 10 maillots miniatures (damier orange/noir contre rayures
  rouges/blanches), gardiens cerclés d'or, numéros lisibles.
- Popup : largeur 592 px, texte « BUT !   ARBOT FUTSAL » sur une ligne.
- Rapport : écusson + maillot réels pour les deux clubs.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe AZ — Exploitation, onglet Coupe et suivi des jeunes

### INFRASTRUCTURE • EXPLOITATION
- Le bouton **APPLIQUER LE TARIF** était poussé tout en bas du panneau (le
  graphique prenait tout l'espace disponible) : il est désormais **juste sous
  le prix**, pleine largeur, toujours visible.
- Nouveau **héros** « EXPLOITATION DU MATCH » (dégradé, icône finances) avec
  tarif, affluence attendue et recette estimée du prochain match.
- Les onglets Infrastructure portent des **icônes vectorielles**
  (complexe / gestion / exploitation) et le contenu du panneau tarif est
  regroupé en haut (plus de grand vide au milieu).

### CALENDRIER • ONGLET COUPE
- Nouvel onglet **COUPE** dans le calendrier, distinct du championnat et des
  amicaux :
  - héros trophée + résumé (« n tour(s) • n qualification(s) • statut ») ;
  - liste des tours du club (COUPE R1/R2…, date, DOM/EXT, adversaire, score),
    lignes colorées (vert = qualifié, rouge = éliminé, ambre = à jouer) ;
  - clic sur un tour : **rapport** du match (score + buteurs) ou prochaine
    rencontre si le match n'est pas joué ;
  - liste dimensionnée au nombre de tours, le rapport occupe le reste.

### CENTRE DE FORMATION • SUIVI ET BONUS
- Nouveau panneau **SUIVI DES JEUNES • MOINS DE 18 ANS AU CLUB** : tableau
  (joueur, âge, poste, niveau, potentiel, forme, bonus académie). Les joueurs
  de 18 ans et plus n'y figurent pas.
- **Bonus académie** : à l'entraînement, les -18 ans utilisent le meilleur
  facteur entre le préparateur physique et le centre de formation
  (`+10 % par niveau au-dessus du 1`) ; au développement hebdomadaire, leur
  progression est encore multipliée par `1 + 10 % × (niveau − 1)`.
  → dès le **niveau 6**, le centre dépasse l'entraînement d'équipe ; au
  niveau 8, le bonus atteint **+70 %** (affiché dans le panneau).
- Le panneau est masqué tant que le centre n'est pas ouvert, comme le reste
  de la page.

### VALIDATION
- Exploitation : bouton visible à y=72, héros « Tarif 12 € • 1 223
  spectateurs • recette 16 987 € ».
- Calendrier : 3 onglets (SAISON, AMICAUX, COUPE), 1 tour listé et cliquable.
- Jeunes : 2 joueurs de -18 ans suivis, le joueur de 19 ans exclu,
  bonus affiché « +70 % » au niveau 8.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BA — Finance : refonte, santé mensuelle et viabilité

### PRÊT BANCAIRE
- Héros dédié (icône, dégradé bleu nuit) avec la **dette restante** en grand.
- Simulateur restructuré : montant / durée / bouton, 5 KPI (taux, échéance,
  coût total, frais, capacité) et une **phrase de synthèse** :
  « Tu rembourseras X € au total : Y € d'intérêts + Z € de frais • sur N semaines ».
- Panneau « PRÊT EN COURS » avec jauge de remboursement et remboursement
  anticipé ; tableau d'historique restylé (en-têtes, lignes, alignements).

### SPONSORS
- Héros compact (mégaphone vectoriel) : accord en cours ou invitation à
  négocier, bouton d'action à droite.
- Cartes d'offres refaites : **monogramme du partenaire**, liseré coloré par
  profil (stable / performance / prestige), versement hebdomadaire en grand,
  prime par victoire, prime à la signature et bouton « SIGNER CE CONTRAT ».

### SANTÉ FINANCIÈRE MENSUELLE
- Nouvelle estimation `estimate_monthly_finance()` : billetterie (2 matchs),
  TV, sponsors, installations locatives vs salaires joueurs, staff et prêts.
- Le bandeau de la page affiche désormais :
  - **SANTÉ FINANCIÈRE • SAINE / TENDU / DÉFICIT • ±X €/mois** ;
  - le détail revenus/charges et la **réserve en mois** en cas de déficit.

### VIABILITÉ GLOBALE (test)
Ratios revenus mensuels / masse salariale sur des clubs neufs, sponsor
« stable » signé, sans staff ni installation de revenus :

| Division | Revenus/mois | Salaires/mois | Ratio |
|---|---|---|---|
| L1 | 188 587 € | 65 200 € | 2,89 |
| L2 | 147 323 € | 38 000 € | 3,88 |
| L3 | 112 903 € | 25 400 € | 4,45 |
| L4 | 85 956 € | 20 900 € | 4,11 |
| L5 | 62 238 € | 14 600 € | 4,26 |
| L6 | 41 830 € | 14 400 € | 2,90 |

- Tous les clubs sont **bénéficiaires** : le système est viable dans les six
  divisions, avec une marge plus confortable en bas de pyramide (elle finance
  les chantiers et la montée).
- **Plancher salarial** relevé de 400 € à **1 200 €/mois** : les masses
  salariales de L5/L6 redeviennent réalistes (ratio ramené de ~7,2 à ~2,9).

### RÉÉQUILIBRAGE DES SAUVEGARDES EXISTANTES
- Migration `salary_balance_v1` : tout contrat payé **plus de 1,7× sa valeur
  sportive** est ramené à **1,6×**. Sur la sauvegarde de test :
  masse salariale **670 672 € → 324 872 €**, solde mensuel
  **−271 707 € → +75 517 €** (santé « SAINE »).
- Les nouvelles demandes restent plafonnées (annexe AX), donc la dérive ne
  peut plus se reproduire.

### VALIDATION
- Onglets Finance : santé « SAINE +66 338 €/mois », 3 offres sponsors,
  résumé de prêt cohérent, dette affichée.
- Sauvegarde réelle : santé « SAINE +75 517 €/mois » après migration.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BB — Retraites, offres périmées et fin de carrière

### PLUS D'OFFRE SUR UN JOUEUR PARTI
- Une offre reçue pour un joueur **libéré** (ou retraité) restait active dans
  l'onglet OFFRES et pouvait encore être acceptée.
- Correctifs :
  - `process_contract_expiries()` et les retraites appellent
    **`cancel_player_offers()`** : toute offre en cours sur le joueur passe en
    `handled` / `unavailable` ;
  - l'acceptation d'une vente vérifie que le joueur est **toujours au club,
    sous contrat et non retraité** ;
  - l'onglet OFFRES affiche « **JOUEUR PARTI • DOSSIER CLOS** » pour ces
    dossiers et ne les compte plus comme actifs ;
  - `generate_transfer_interest()` ne cible plus que les joueurs **listés,
    sous contrat et actifs**.

### RETRAITES
- Nouvelles colonnes `retired` / `retired_date` (migration automatique).
- `process_retirements()` à chaque clôture de saison : à partir de **31 ans**,
  probabilité croissante (31-32 : 4-6 %, 33-34 : 12-16 %, 35-36 : 30-38 %,
  37-38 : 55-62 %, 39+ : 85 %, **40 ans : retraite automatique**).
- Le retraité quitte l'effectif (`club_id=0`, salaire 0, contrat 0), entre dans
  l'historique (`retraite — Fin de carrière`) et disparaît du marché.
- News + message « Retraites au club » pour les joueurs du manager.

### FICHE JOUEUR
- Le nom affiche « **• RETRAITÉ** » et la fiche présente un bandeau doré
  « JOUEUR RETRAITÉ • aucun contrat ni transfert possible » — les boutons de
  contrat, de mise sur le marché et de licenciement sont remplacés.
- Le club affiché devient « RETRAITÉ ».

### VÉTÉRANS : PRÉTENTIONS PLUS DOUCES
- `compute_fair_salary()` accentue la décote d'âge : ×1,00 jusqu'à 30 ans,
  ×0,85 (31-32), ×0,70 (33-34), ×0,58 (35-36), ×0,45 au-delà.
- Exemple (niveau 15, Ligue 3) : **3 500 €/mois à 28 ans → 2 000 € à 36 ans
  → 1 700 € à 38 ans**. Les petits clubs peuvent les recruter pour finir leur
  carrière, avec un contrat d'un an (durée demandée selon l'âge).

### VALIDATION
- Retraite forcée (40 ans) : `retired=1`, club 0, hors effectif.
- Offre sur un joueur libéré : message `handled/unavailable`, ligne
  « JOUEUR PARTI • DOSSIER CLOS ».
- Fiche retraité : bandeau doré, aucun bouton de contrat.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BC — Maillot dans l'en-tête et écussons premium

### MAILLOT À CÔTÉ DE L'ÉCUSSON (EN HAUT)
- L'en-tête global affiche désormais l'**écusson ET le maillot du club**
  côte à côte (62 px chacun), dans le cadre lumineux du club.
- Le maillot suit les couleurs et le motif du club (`kit_pixmap` +
  `kit_pattern_for`) et se met à jour avec l'écusson à chaque `refresh_all`.

### ÉCUSSONS PLUS BEAUX, PARTOUT
- `paint_crest()` enrichi :
  - **médaillon central** derrière les initiales, avec contraste automatique
    (plaque claire + lettres sombres sur écusson clair, plaque sombre +
    lettres blanches sur écusson sombre) ;
  - **anneau extérieur métallique** en dégradé argent + liseré sombre intérieur ;
  - halo bombé en haut, reflet diagonal, bande basse plus dense, liseré
    intérieur ;
  - ombre portée renforcée.
- Comme `draw_badge()` et l'aperçu de création passent tous par ce moteur, la
  mise à niveau est **globale** : en-tête, classements, fiches club, rapports,
  sélection de sauvegarde, messagerie, etc., pour **tous les clubs**.
- Lisible de 24 à 108 px (médaillon et anneau adaptés à la taille).

### VALIDATION
- Capture de l'en-tête : écusson orange/medaillon + maillot orange/noir côte
  à côte, pixmap non nul, hauteur 100 px conservée.
- Planche d'écussons : 5 formes × 6 couleurs, contraste correct sur les
  écussons clairs comme sombres.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BD — Infrastructure immersive

### VUE INTÉRIEURE (`FacilityArenaView`)
- Tribunes aux **couleurs du club**, sièges occupés/vides, escaliers, vomitoires
  et sections lettrées (déjà en place), désormais éclairées par :
  - **quatre halos de projecteurs** aux coins du terrain (mode additif) ;
  - une **vignette** douce qui donne du relief à la salle ;
  - un **tableau de score suspendu** au-dessus de la tribune haute, aux couleurs
    du club, affichant `affluence / capacité` ;
  - une étiquette **TUNNEL** au centre de la tribune basse.
- Bandes LED périphériques, loge VIP, bancs, table de marque et éclairage de
  plafond conservés.

### VUE EXTÉRIEURE (`FacilityCampusView`)
- **Parquet de futsal** (dégradé bois + bandes + liseré club) à la place du
  rectangle aux couleurs du club.
- **Allée d'entrée** reliant le hall à la voirie, avec passages piétons.
- **Arbres** le long du site et **parking avec voitures** dès le niveau 2.
- **Projecteurs** aux quatre coins du hall (halos + points lumineux).
- **Auvent d'entrée** aux couleurs du club.
- Terrain d'entraînement, pôle médical, services et rivière conservés.

### GESTION (évolutions)
- Cartes redessinées : fond en dégradé, **badge d'icône radial** à la couleur de
  la catégorie, **pastilles de niveau** (8 points, remplis selon le niveau),
  pastille « NIV. x / 8 » / « À BÂTIR », statut détaillé et **bouton bordé**
  de la couleur de la catégorie, avec survol éclairci.
- Les garde-fous existants (chantier en cours, budget, centre fermé) restent
  inchangés.

### VALIDATION
- Captures : intérieur (scoreboard, projecteurs, vignette), extérieur (parquet,
  allée, arbres, parking, projecteurs, auvent), gestion (cartes).
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BE — Gestion de l'infrastructure réorganisée

### HÉROS « PLAN DE DÉVELOPPEMENT »
- Bandeau dédié en haut de l'onglet GESTION : icône complexe, titre, sous-titre
  **dynamique** (« n améliorations possibles • x/y chantiers • niveau moyen
  z/8 ») et deux compteurs : **BUDGET** et **CHANTIERS** (en cours / places).

### SECTIONS CLAIRES
Trois bandeaux de section colorés, avec icône et description :
- **BÂTIMENTS DU COMPLEXE** (vert) — tribunes, médical, formation, éclairage,
  parking, marketing ;
- **SERVICES SUPPORTERS** (cyan) — bar, loge VIP, boutique ;
- **REVENUS HORS MATCH** (or) — terrains locatifs, salle d'événements,
  fan zone.
- Le panneau du centre de formation reste au-dessus des cartes bâtiments.

### CARTES EN DEUX COLONNES
- Les cartes passent en **grille 2 colonnes** (au lieu d'une longue liste) :
  page plus courte, lecture par blocs.
- Chaque carte conserve son badge d'icône radial, ses **8 pastilles de niveau**,
  sa pastille « NIV. x / 8 » / « À BÂTIR », son statut détaillé et son bouton
  bordé à la couleur de la catégorie, avec survol éclairci.

### VALIDATION
- Capture : héros + 3 sections + cartes sur 2 colonnes, compteurs budget et
  chantiers renseignés.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BF — Icônes et vues d'infrastructure

### NOUVELLES ICÔNES DÉDIÉES (vectorielles)
- Tribunes (gradins), projecteur (éclairage), parking (P), chapeau de formation,
  verre (bar), étoile (loge VIP), sac (boutique), drapeau (fan zone),
  calendrier (événements), croix médicale, mégaphone (marketing), terrain.
- Mappées sur les cartes de GESTION **et** sur les bandeaux de section
  (bâtiments = gradins, services = verre, revenus = drapeau).
- Plus aucune icône générique ou emoji dans la page.

### VUE INTÉRIEURE PLUS RÉELLE
- **Ombre portée sous le terrain** pour le détacher du sol.
- **Poutres de toit** légères et **luminaires suspendus** avec halo (7 points
  lumineux au-dessus du terrain).
- **Chantier** : ruban de sécurité jaune pointillé autour de la salle et
  **barre de progression** (pourcentage + jours restants) sous le titre ;
  l'ancien texte central redondant est supprimé.
- Écusson, scoreboard, LEDs, loge VIP, bancs et tunnel conservés.

### VUE EXTÉRIEURE PLUS RÉELLE
- **Verrières et caissons de ventilation** sur le toit du hall.
- **Clôture** pointillée autour du site.
- **Chantier** : **grue** (mât, flèche, contrepoids, câble) contenue dans le
  site, **échafaudage** le long de la façade et **barre de progression**
  sous l'en-tête.
- Déjà en place : parquet bois, allée d'entrée, arbres, parking avec voitures,
  projecteurs d'angle, auvent aux couleurs du club.

### VALIDATION
- Captures : intérieur (scoreboard, LEDs, chantier), extérieur (toit, grue,
  échafaudage, barre), gestion (nouvelles icônes + sections + 2 colonnes).
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BG — Vue extérieure : ratio et rendu

### PROBLÈME
- La vue extérieure utilisait toute la surface du widget : sur un panneau large,
  le hall et le terrain étaient **écrasés** (hall ~2,4:1, terrain ~4:1).

### CORRECTIFS
- **Cadre de dessin à ratio fixe 2,1:1**, centré dans le widget : la scène garde
  ses proportions quelle que soit la taille de la fenêtre (fini l'écrasement).
- **Hall proportionné** : largeur/hauteur verrouillées à **1,6:1** (et réduites
  ensemble si la hauteur manque) ; le terrain intérieur passe de ~4:1 à ~2,2:1.
- En-tête aligné sur la largeur du site, marge haute réservée.
- Site : **vignette** douce, liseré, ombre du hall renforcée et **liseré club**
  sur le pourtour du bâtiment.
- Parcelles : fond vert uni arrondi au lieu d'un simple rectangle pointillé.
- Conservés : parquet bois, allée d'entrée, arbres, parking avec voitures,
  projecteurs d'angle, auvent club, verrières/ventilation, grue, échafaudage et
  barre de progression du chantier.

### VALIDATION
- Capture 1222 × 520 : site 983 × 468, hall ≈ 347 × 215, terrain ≈ 230 × 104 —
  proportions stables, plus de tassement.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BH — Gestion infrastructure : explications et teintes douces

### PANNEAU ACADÉMIE RETIRÉ
- Le bloc « CENTRE DE FORMATION • LA MACHINE À TALENTS DU CLUB » a été retiré de
  la page Infrastructure → GESTION (le centre garde sa page dédiée).
- Aucun impact sur les investissements : les cartes BÂTIMENTS conservent la
  ligne « Centre de formation ».

### COULEURS ADOUCIES
- Palette des icônes et des accents remplacée par des tons désaturés :
  vert sauge, cyan ardoise, lavande douce, ocre, or pâle, bleu gris.
- Fond des badges d'icônes moins lumineux (alpha 0x38 au lieu de 0x55) et
  bandeaux de section aux mêmes teintes feutrées.

### EXPLICATIONS ET RATIOS
- Nouveau texte sous le héros : « Comment ça marche » (coût → chantier →
  effet à la livraison, un chantier par bâtiment, +1 place par architecte).
- Chaque carte affiche désormais :
  - la **description** du bâtiment (auparavant seulement en infobulle) ;
  - une **ligne d'effet** « niveau actuel → niveau suivant » :
    - Tribunes : `Capacité 4 010 → 4 9xx places` ;
    - Éclairage : `Affluence +3,6 % → +4,8 % • diffusion dès niv. 2` ;
    - Parking : `Stationnement : n → n+1 niveaux` ;
    - Médical : `Risque de blessure −0,3 % → −0,4 % • soins +15 % → +20 %` ;
    - Formation : `Qualité d'atelier +8 → +10 • bonus jeunes +30 % → +40 %` ;
    - Marketing : `Attractivité +5,4 % → +7,2 %` ;
    - Services / revenus : recette par spectateur ou montant hebdomadaire.
  - le **statut** (coût, durée, financement) et le bouton d'action.

### VALIDATION
- Capture : académie absente, 3 sections, cartes avec description + effet + statut,
  deux colonnes, teintes douces.
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BI — Page Tactiques et restauration du code

### PAGE TACTIQUES
- **Réglages rangés** : ligne des styles (presets), puis grille propre
  `SYSTÈME / MENTALITÉ / RYTHME` sur trois colonnes, lecture
  compatibilité/risque/contrôle en dessous, bouton « RÉGLAGES AVANCÉS »
  à droite et message de retour en bas. Fini l'empilement de widgets sur une
  seule ligne.
- **Terrain plus petit** : hauteur plafonnée à 390 px (min 280), marges
  réduites ; le splitter passe en 2:1 (terrain / banc).
- **Lecture du plan sous le terrain** : les trois phases (avec ballon,
  transition, sans ballon) sont désormais juste sous le terrain.
- **Zones de joueurs redessinées** : tuile avec **maillot du club**, numéro,
  poste, nom (élidé), note /20 et forme ; bordure colorée selon la note/le
  statut ; état vide en pointillés « + DÉPOSER ». Le clic ouvre la fiche,
  le glisser-déposer reste actif.
- **Banc** : tous les joueurs disponibles ont maintenant leur **avatar**
  (maillot + numéro), lignes de 64 px, en plus des blessés/suspendus grisés.

### INCIDENT ET RESTAURATION
- Un remplacement de bloc destiné aux réglages tactiques a matché un
  `row2` situé dans `_search_page` et supprimé ~2 249 lignes
  (`page_shell`, `_dashboard`, `_roster`, `show_club_profile`,
  `add_club_standing_card`, helpers et début de `_tactics`).
- **Restauration** depuis la sauvegarde `app.pre-clean.py` du 27/10 :
  méthodes réinjectées, puis réapplication des correctifs du jour
  (filtre `is_free_agent` sur la fiche club, `_fit_roster_columns`, nouvelle
  page Tactiques).
- Le fichier corrompu est conservé (`app.py.corrupt.bak`) et une sauvegarde
  saine a été créée dans `code_backups/backup_*_known_good_tactics/`.
- Vérifications : démarrage, Direction sportive, Effectif, Fiche club,
  Tactiques se construisent et s'affichent.

### VALIDATION
- Captures : dashboard, effectif, fiche club, tactiques (kit sur les zones,
  avatars sur le banc, réglages en grille, terrain réduit).
- run_tests.py 10/10 ALL OK ; error.log 0 octet.


---

## Annexe BJ — Page Transferts : historique, contrats internes et badge

### HISTORIQUE DES TRANSFERTS (performance)
- **Reconstruction LAZY fiable** : hors onglet HISTORIQUE, un rafraîchissement
  ne pose plus que le drapeau `_transfer_history_dirty` ; la construction se
  déclenche à l'ouverture de l'onglet, via `QTimer.singleShot(0, ...)`, donc
  la bascule d'onglet rend la main immédiatement.
- **Plus de reconstruction inutile** : si le tableau est déjà construit et
  propre, l'appel est ignoré.
- **Build allégé** : `setUpdatesEnabled(False)` pendant le remplissage,
  `fee_map` (label + date) au lieu d'une double boucle sur `finance_tx`,
  suppression des `setRowHeight` ligne par ligne (hauteur par défaut posée à
  la création).
- **Index SQL ajoutés** : `idx_history_kind` sur `player_history(kind, club_id,
  season)` et `idx_history_date` sur `player_history(created_at)`.
- **Robustesse** : les drapeaux ne sont validés qu'après un build réussi ; en
  cas d'exception, l'historique reste marqué à reconstruire.
- Mesure de contrôle : reconstruction complète 250 lignes ≈ **35 ms**,
  rappel immédiat ≈ 0 ms, bascule d'onglet ≈ 45 ms (Qt + build).

### BANDEAU DE SYNTHÈSE (immersion)
- Sous le filtre de période : nombre d'**arrivées**, de **départs**,
  **dépenses**, **recettes** et **solde** coloré (vert / rouge), calculés sur
  la période affichée. Message dédié quand aucun mouvement n'existe.

### CONTRATS INTERNES DANS L'ONGLET OFFRES
- Nouveau bloc **« CONTRATS INTERNES : n DOSSIER(S) EN COURS »** entre les
  achats et les ventes, avec compteur, phrase d'aide et tableau dédié :
  `STATUT / JOUEUR / POSTE / SALAIRE PROPOSÉ / DURÉE / ÉCHÉANCE`.
- Statuts explicites : *EN ATTENTE DE RÉPONSE*, *CONTRE-PROPOSITION DE
  L'AGENT*, *ACCORD • À CONFIRMER*, *REFUS • DOSSIER MORT*, *DOSSIER CLOS*.
- **Décision prise depuis la page** : sélection d'une ligne puis ACCEPTER /
  REFUSER / CONTRE-OFFRE (les contrats internes étaient auparavant renvoyés
  vers la messagerie). Le bouton principal devient **« SIGNER LE CONTRAT »**
  (ou « SIGNER LE JOUEUR » pour un joueur libre).
- **Redirection après une offre** : `open_contract_offers_tab()` ouvre la page
  Transferts sur OFFRES, rafraîchit et sélectionne la ligne du joueur concerné
  (y compris quand une négociation est déjà en cours).
- Le tableau s'ajuste au nombre de lignes (42 à 190 px) et disparaît au profit
  d'un message d'aide quand aucun dossier n'est en cours.

### ÉTATS VIDES ET LISIBILITÉ
- Achats et ventes ont désormais leurs messages d'état vide ; les tableaux
  vides sont masqués pour laisser la place aux sections actives.
- Échéances affichées au format français (`jj/mm/aaaa`) dans les trois
  tableaux, au lieu de la date ISO.
- Confirmation de signature dédiée : « Contrat signé — X an(s) à Y €/mois ».
  L'issue (`outcome`, salaire et durée finaux) est persistée dans
  `action_data` pour que le dossier reste correctement classé.

### BADGE TRANSFERTS
- Le badge de navigation ne compte plus les `contract_offer` (renouvellements
  internes) : plus d'alerte déclenchée par une simple offre de contrat à un
  joueur de son propre club. Il conserve `market_offer`, `transfer_sale`,
  `transfer_sale_counter` et `free_agent_contract`.
- Le suivi des renouvellements se fait désormais dans l'onglet OFFRES et dans
  le sous-titre du bandeau (`n prolongation(s)`).

### VALIDATION
- Sonde dédiée : 4 contrats internes (accord, attente, contre-proposition),
  badge à 0, acceptation depuis la page (salaire et durée mis à jour, message
  classé, ligne retirée), historique 250 lignes en ~35 ms.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_transfers/`.


---

## Annexe BK — Offres reçues actionnables et durée de contrat

### OFFRES REÇUES / SPONTANÉES : DÉCISION IMMÉDIATE
- **Cause** : les offres d'achat (`transfer_sale`) étaient créées au statut
  `waiting` (« le club prépare une offre ») pendant 1 à 3 jours. Dans l'onglet
  OFFRES, un dossier `waiting` désactivait ACCEPTER / REFUSER / CONTRE-OFFRE :
  le manager voyait l'offre sans pouvoir agir.
- `queue_manager_message()` accepte désormais un paramètre `ready=True`.
- Les offres reçues (joueur listé) et les **offres spontanées** sont créées
  **directement prêtes**, avec une **échéance de décision de 2 à 4 jours** ;
  titre explicite (« Offre reçue • <club> », « Offre spontanée • <club> »).
- Le statut affiché devient **« DÉCISION ATTENDUE • À TOI DE JOUER »** (fini le
  renvoi systématique vers la messagerie).

### REFUS SUR UN DOSSIER ENCORE EN PRÉPARATION
- Les anciens dossiers `waiting` (sauvegardes existantes) restent refusables :
  REFUSER est actif dès qu'un dossier existe, même sans réponse formelle.
- `_offer_action("reject")` court-circuite la messagerie pour ces dossiers :
  classement immédiat, message « Dossier écarté ».
- ACCEPTER / CONTRE-OFFRE restent réservés aux dossiers `ready`.

### SÉLECTION ET ACTIONS
- `_current_offer_id()` retrouve le dossier sélectionné même si le refresh a
  nettoyé l'identifiant interne (sélection conservée par le modèle Qt) : plus de
  « Sélectionne un dossier » alors qu'une ligne est visiblement sélectionnée.
- `_fill()` vide la sélection avant de remplir : l'état des boutons ne reste
  plus bloqué sur un dossier traité.
- Les trois tableaux (achats, contrats internes, ventes) partagent la même
  logique d'action directe ; états vides compacts.

### DURÉE DE CONTRAT : ELLE REMPLACE, ELLE NE S'AJOUTE PAS
- **Cause** : pour une prolongation, l'agent imposait sa durée de sécurité
  (`contract_demand_years` : 2 ans pour un joueur de 25-30 ans). Proposer 1 an
  à un joueur ayant 1 an restant déclenchait donc une contre-offre à 2 ans,
  puis la signature appliquait 2 ans : le contrat semblait s'ajouter.
- Désormais, pour un **renouvellement interne** (`contract_offer`), la durée
  proposée par le manager **fait foi** : l'agent ne négocie plus que le salaire.
  La durée minimale exigée ne subsiste que pour les **joueurs libres**.
- Le nouveau contrat **remplace** l'ancien (`contract_years = durée proposée`).
- Le tableau CONTRATS INTERNES affiche les termes qui seront réellement signés :
  salaire et durée de la contre-proposition de l'agent, ou termes définitifs
  d'un accord, au lieu de toujours montrer l'offre initiale.
- Le dialogue de renouvellement affiche une phrase dynamique :
  « Nouveau contrat : 1 an(s). Il REMPLACE le contrat actuel (1 an(s)
  restant(s)) : la durée ne s'y ajoute pas. »
- Enchaînement vérifié : joueur à 1 an, offre 1 an → contre-proposition
  salariale uniquement → signature à **1 an**, pas 2.

### VALIDATION
- Sondes : offre reçue créée prête (échéance 2-4 jours), refus/contre-offre
  depuis la page, acceptation réelle (joueur transféré, budget crédité),
  refus d'un dossier `waiting`, renouvellement 1 an → 1 an signé.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_offers/`.


---

## Annexe BL — Sélection persistante dans l'onglet OFFRES

- **Symptôme corrigé** : après un rafraîchissement (ou l'ouverture de la page
  depuis une négociation), une ligne pouvait rester visuellement sélectionnée
  alors que l'identifiant interne était perdu : REFUSER / ACCEPTER /
  CONTRE-OFFRE semblaient morts, ou répondaient « Sélectionne un dossier ».
- `_fill()` remet explicitement la cellule courante à `(-1, -1)` : la sélection
  suivante émet toujours un vrai signal.
- `_offer_selection_changed()` accepte un tableau explicite, ce qui permet de
  l'appliquer hors signal (ouverture automatique d'un dossier).
- `_refresh_offers_tab()` mémorise le dossier sélectionné (`_current_offer_id`),
  remet les boutons à neutre puis **restaure la ligne** par identifiant si elle
  est toujours à l'écran ; les `QTimer.singleShot` de rafraîchissement ne
  cassent donc plus une sélection en cours.
- Validation : ouverture d'un contrat interne depuis une négociation →
  ligne sélectionnée, bouton « SIGNER LE CONTRAT » actif, signature effective
  en une action ; 10/10 tests OK ; error.log 0 octet.


---

## Annexe BM — Page Tactiques : terrain 2:1, banc riche et trié

### TERRAIN : PLUS DÉFORMÉ NI ÉCRASÉ
- **Cause** : le terrain (`FutsalCourt`) était étiré par un `QGridLayout`
  occupant tout le widget ; dès que le panneau changeait de proportions, les
  lignes du terrain et les tuiles se déformaient, et les cinq zones (3 lignes
  × 5 colonnes, largeur minimale 136 px) débordaient du panneau.
- **Nouveau moteur** : `TacticalBoard` (dans `ui_components.py`) peint le
  terrain dans un **rectangle 2:1 centré** (`court_rect()`), quelle que soit la
  taille du widget.
- Les **zones sont des enfants positionnés en coordonnées relatives** au
  terrain (`COL_X` / `ROW_Y`), redimensionnées à chaque `resizeEvent` : elles
  restent toujours à l'intérieur du tracé (vérifié : ratio 2,00 et zones
  contenues à 1600×1000 comme à 1280×820).
- Les formations (`3-1`, `4-0`, `2-2`, `1-2-1`, `1-1-2`, gardien volant)
  réordonnent les zones par `set_positions()` ; plus de `removeWidget` /
  `addWidget` sur une grille.
- `heightForWidth()` donne au terrain une hauteur cohérente avec sa largeur,
  plafonnée à 430 px : moins de bandes vertes inutiles.

### BANC : PLUS D'INFOS, TRI ET RECHERCHE
- Chaque joueur disponible affiche deux lignes :
  `#numéro  Prénom Nom  •  note/20`, puis
  `Poste · âge · forme · contrat` (+ `FIN DE CONTRAT` / `LISTÉ` si applicable).
- Couleur du nom selon le niveau (vert ≥ 15, jaune ≥ 12, neutre sinon).
- **Infobulle complète** : poste, âge, note + étoiles, forme, moral, contrat,
  salaire mensuel, rappel glisser-déposer / double-clic.
- **Tri** : NOTE (défaut), POSTE, NOM, FORME, ÂGE, CONTRAT, SALAIRE — le tri
  s'applique aux disponibles puis aux indisponibles.
- **Recherche** par nom ou poste, avec bouton d'effacement.
- Les blessés/suspendus restent visibles, grisés, en fin de liste.
- Aperçu bas de panneau enrichi (poste, âge, note, étoiles, contrat, technique,
  défense, finition, salaire) et libellés **élidés** : l'aperçu ne mange plus la
  moitié du banc.

### FIN DES TEXTES QUI DÉBORDENT
- Nouveau `ElidedLabel` (ui_components) : coupe le texte avec « … », garde le
  texte complet en infobulle, se réévalue au redimensionnement.
- Utilisé pour la description du préréglage, les trois cartes de phase
  (avec/sans ballon, transition) et l'aperçu du banc.
- Le message de retour tactique passe en multi-lignes.
- Libellé de direction corrigé (`◀ DÉFENSE • ATTAQUE ▶`, l'ancien caractère
  était corrompu) ; largeur du banc garantie (340 px mini) et splitter 3:2.

### VALIDATION
- Sondes : ratio du terrain 2,00 à toutes les tailles, zones dans le tracé,
  repositionnement sur changement de formation, drop sur une zone, tri POSTE et
  recherche « gard » (1 résultat), compteurs terrain/banc cohérents.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactics2/`.


---

## Annexe BN — Tuiles de terrain lisibles et banc en cartes

### TUILES DU TERRAIN (textes incomplets / superposés)
- `PitchZone.paintEvent` entièrement réécrit avec des **zones de texte
  mesurées** (`QFontMetrics`) : plus de coordonnées devinées.
- Colonne gauche : maillot (30-40 px) + numéro ; colonne droite : poste
  (8 px, élidé), nom (10 px gras, élidé), puis **note en évidence** (`19.1`),
  `/20` discret et forme (`F17`) sur la même ligne.
- Chaque texte est **élidé à la largeur réellement disponible** ; la forme est
  masquée si la place manque (plus jamais de texte coupé net).
- Liseré coloré à gauche selon la note / le statut, fond en dégradé, bordure
  éclaircie au survol, état vide en pointillés « + DÉPOSER ».
- Tuiles légèrement agrandies (116-190 × 58-82) et colonnes recalées
  (`COL_X` 0,155 → 0,845) pour ne plus mordre sur la ligne de touche.

### BANC : CARTES PREMIUM ET TRI VISIBLE
- Nouveau `BenchItemDelegate` (ui_components) : chaque joueur est une **carte**
  avec avatar 38 px, numéro superposé, nom, ligne d'infos
  (`Poste · âge · contrat`), **pastille de note** colorée à droite (vert ≥ 15,
  jaune ≥ 12, neutre sinon) et forme juste en dessous.
- Drapeaux `FIN DE CONTRAT` / `LISTÉ` / blessure sur une 3e ligne colorée.
- Fonds, bordures et liseré violet sur la carte sélectionnée ; survol éclairci.
- Sélecteur de tri renommé et explicite : `TRI` puis `NOTE ↓`, `POSTE`,
  `NOM A→Z`, `FORME ↓`, `ÂGE ↑`, `CONTRAT ↑`, `SALAIRE ↓`.
- Compteur raccourci en `5/5 TITULAIRES` (il était tronqué à côté de
  « ENREGISTRER ») et largeur autorisée portée à 150 px.

### VALIDATION
- Sondes : ratio du terrain 2,00, 5 tuiles dans le tracé (180×77), formations
  repositionnées, drop, tri/recherche ; captures à 1600 et 1280 px.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactics3/`.


---

## Annexe BO — Tuiles du terrain compactes (plus de chevauchement)

- **Cause** : les colonnes du terrain étaient espacées de 0,17 à 0,18 de la
  largeur du terrain, alors que les tuiles mesuraient jusqu'à 190 px
  (0,25 de la largeur). Le gardien et le défenseur se recouvraient donc de
  ~30 px sur un terrain large.
- **Colonnes rééquilibrées** : `COL_X = 0.115 / 0.305 / 0.500 / 0.695 / 0.885`
  (écart minimal 0,19 de la largeur).
- **Tuile dimensionnée sur l'écart** : largeur
  `min(146, max(84, 16 % de la largeur du terrain))`, hauteur
  `min(70, max(50, 18,5 % de la hauteur))`. Sur un terrain de 720 px :
  115×66 px au lieu de 190×82.
- **Contenu resserré** : maillot 26-32 px, marges réduites, poste 7 px,
  nom 9 px, note 9 px — tous les textes restent élidés.
- **Vérification automatique** : les 6 formations × 3 tailles de fenêtre
  (1600, 1280, 1100) ne présentent **aucun chevauchement** ; l'écart
  gardien → défenseur est de 22 px sur un grand écran, 16 px en 1280, 3 px au
  minimum. Les tuiles restent entièrement dans le tracé 2:1.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactics4/`.


---

## Annexe BP — Performance, audit UI, découpage et tests moteur

### PERFORMANCE (mesures hors écran, 1600×1000)
| Page | Avant | Après |
|---|---|---|
| Effectif | 712 ms | **66-88 ms** |
| Transferts | 578 ms | **97-126 ms** |
| Recherche | 527 ms | **270-313 ms** |
| Classement | 260 ms | **106-109 ms** |
| `refresh_all` | 152-160 ms | **62-70 ms** |

- **Effectif** : `_fit_roster_columns` passait les 21 colonnes en
  `ResizeToContents`, donc Qt recalculait toutes les largeurs à **chaque
  repeint**. Largeurs fixes + colonne joueur étirée : plus de recalcul.
- **Mercato** : même piège (12 colonnes `ResizeToContents`) + `setRowHeight`
  par ligne. Colonnes fixes, hauteur de ligne globale.
- **Rafraîchissements lourds conditionnés à la page visible** : centre
  d'entraînement, infrastructure, académie, classement autonome, scouting et
  shortlist ne se reconstruisent plus quand leur page est hors écran. Fin des
  doubles constructions (show_page + refresh_all).
- **Recherche** : 60 résultats affichés au lieu de 80 (moins de widgets).
- Libellés serrés raccourcis (barre d'actions OFFRES, compteurs achats/ventes/
  contrats) pour éviter les textes coupés.

### AUDIT UI
- **10 icônes/emojis corrompus** (caractères de remplacement dans les titres
  Recherche, Direction sportive, trophées, records, salle) remplacés par des
  symboles valides ; la quote cassée « TOUT LE FOOTBALL » est corrigée.
- Scan automatique des 14 pages : **0 texte « None » / « nan » / caractère
  cassé** dans les libellés, tableaux, listes et boutons.
- Les faux positifs restants du scan de débordement concernent des onglets non
  affichés (géométrie non calculée), pas des textes visibles.

### DÉCOUPAGE
- Nouveau module **`game_utils.py`** : helpers purs partagés (`parse_iso`,
  `fmt_date_fr`, `fmt_match_time`, `iso_today`, `rating20`, `stars5`,
  `round_money`, `format_euros`). Aucun accès base/UI, testables seuls.
- `app.py` les importe : les 37 000 lignes restantes peuvent être découpées
  progressivement sans casser les tests (`import app` expose toujours les
  mêmes noms).

### TESTS MOTEUR / DURÉE DE VIE (`soak_test.py`)
- Carrière simulée **420 jours** (plus d'une saison complète + début de la
  suivante) : **0 erreur**, passage en **saison 2** réussi.
- 30 matchs du club joués, 270 matchs au total : **4,4 buts/match** ;
  budget 1,95 M€ → 3,20 M€ ; 28 retraites traitées ; 59 messages actifs.
- 120 jours : 8 matchs joués, 240 matchs simulés, 4,3 buts/match, 0 erreur.
- Coût moyen : **~210 ms par jour simulé** (dont matchs), stable.
- Le moteur de match en direct (`start_match`/`step_match_minute`) dépend des
  interactions d'écran (mi-temps, reprise) ; la simulation complète
  (`finish_match_now`) sert de test d'endurance du moteur de résultat.

### VALIDATION
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_perf/`.


---

## Annexe BQ — Moteur de match en direct : test de bout en bout

- Match joué **minute par minute** via `start_match()` / `step_match_minute()`,
  avec reprise de la seconde période (`resume_second_half()`).
- Résultat du test : **121 pas de simulation**, chrono jusqu'à **40:00**, coup
  de sifflet final automatique (`finished=True`, phase « COUP DE SIFFLET
  FINAL »).
- Score **3–1**, 4 buts détaillés (minute, seconde, équipe, buteur, type),
  `player_goals` cohérent, mi-temps gérée (1–0 à la pause).
- Aucun crash ni exception ; le rapport de match se construit correctement
  (`build_match_report` : mi-temps, tirs, issue).
- À noter pour les futurs tests headless : la mi-temps **bloque volontairement**
  le chrono tant que `resume_second_half()` n'est pas appelé, et le match se
  termine au pas suivant 40:00.

### BILAN MOTEUR / DURÉE DE VIE
- 420 jours simulés : 0 erreur, passage en saison 2, 270 matchs, 4,4 buts/match.
- Match en direct : 40 minutes, buteurs et rapport complets.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.


---

## Annexe BR — Découpage des widgets tactiques et audit visuel

### DÉCOUPAGE
- **`PitchZone`** et **`DraggableBench`** (195 lignes) quittent `app.py` pour
  `ui_components.py`, où vivent déjà `TacticalBoard`, `ElidedLabel` et
  `BenchItemDelegate`.
- `ui_components` importe désormais `Signal` et `QMimeData` (QtCore) ; `app.py`
  les réimporte (`from ui_components import ... PitchZone, DraggableBench`) :
  tous les usages existants et les tests restent compatibles.
- `app.py` : ~1 526 000 octets (contre ~1 535 000), sans changement de
  comportement. Les modules déjà séparés (`db`, `theme`, `model`,
  `calendar_service`, `league_table`, `logo_data`, `game_utils`) forment
  désormais un socle clair ; la suite du découpage peut se poursuivre
  composant par composant.

### AUDIT VISUEL (14 pages, 1584×862)
- Captures enregistrées pour chaque page : Direction, Effectif, Tactiques,
  Match, Entraînement, Infrastructure, Messages, Transferts, Calendrier,
  Finances, Staff, Classement, Recherche, Académie.
- **0 bouton coupé** (aucun dépassement du parent), **0 débordement
  horizontal** dans les zones défilantes, **0 texte « None » / « nan » /
  caractère cassé**.
- Les seuls artefacts des captures sont les glyphes manquants du rendu
  hors écran (police absente), pas des défauts de l'application.

### PERFORMANCES (contrôle après découpage)
- `refresh_all` : **76 ms** ; Effectif **88-95 ms** ; Transferts **124-176 ms** ;
  la majorité des pages reste sous **150 ms**.
- La Recherche reste la plus lourde (305-359 ms) à cause de ses 60 cartes
  joueurs construites à la volée ; piste suivante : réutiliser les widgets ou
  passer en tableau.

### VALIDATION
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_split/`.


---

## Annexe BS — Accueil Effectif, fiche club immersive et palmarès

### ACCUEIL PAR DÉFAUT : EFFECTIF
- `_build_ui`, reprise de carrière et création de carrière atterrissent désormais
  sur la page **Effectif** (index 1) au lieu du tableau de bord.
- Le retour après un rapport de match reste sur la Direction sportive.

### FICHE CLUB PLUS IMMERSIVE
- En-tête enrichi : écusson **+ maillot du club** (motif cohérent avec les
  autres vues), nom, ligue, réputation, saison et **salle** (`arena_name`) avec
  le nombre de joueurs sous contrat.
- Les couleurs du club restent le fond du bandeau, avec le rang et les points
  dans une pastille à droite.

### PALMARÈS DANS LA FICHE CLUB (onglet rétabli)
- Nouvel onglet **« 🏆 PALMARÈS »** (4 onglets maintenant : SAISON, EFFECTIF,
  SALLE, PALMARÈS) avec des libellés raccourcis pour que les 4 tiennent à
  l'écran.
- KPI : **titres**, **montées**, **descentes**, **Coupe Inter-Ligue**.
- Liste des titres gravés (`club_honours`) : saison, détail, ligue, plus les
  victoires en Coupe (`cup_palmares`).
- Tableau des **saisons archivées** : saison, division, rang, points,
  différence de buts, issue (CHAMPION / MONTÉE / DESCENTE / MAINTIEN) colorée.

### PALMARÈS DANS LE CLASSEMENT (onglet ajouté)
- La page Classement possède désormais un onglet **« 🏆 PALMARÈS »** :
  sélecteur de ligue (1-6), tableau saison / champion / montées / descentes,
  et rappel du nombre de titres du club.
- Rafraîchissement à l'ouverture de l'onglet (`_refresh_palmares_page`).

### RECHERCHE : CACHE DE PAGE
- `_refresh_search_page` mémorise une signature (texte + filtres + tri + ids) :
  revenir sur la page avec les mêmes critères **ne reconstruit plus les 60
  cartes**.
- Mesure : 2e ouverture **~80 ms** au lieu de ~305 ms ; la première construction
  reste à ~345 ms.

### MOTEUR DE RÉSULTAT DÉPLACÉ (`match_engine.py`)
- `_simulate_other_fixtures` (441 lignes) est extrait dans
  **`match_engine.py`** sous la forme `simulate_other_fixtures(host, conn, …)` ;
  `MainWindow` ne garde qu'une délégation de 4 lignes.
- Le module n'importe `career_timestamp` qu'à l'exécution (pas de cycle
  d'import) et n'a aucune dépendance UI : il est testable en headless.
- Validation immédiate : un match se finalise correctement, puis **soak de
  180 jours, 434 matchs, 4,5 buts/match, 0 erreur**.

### VALIDATION
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_club_palmares/`.


---

## Annexe BT — Dossiers fantômes et page Entraînement

### PLUS DE « RÉPONSE À CONSULTER » APRÈS UN RECRUTEMENT
- **Cause** : un joueur pouvait être recruté (offre d'achat acceptée ou signature
  libre) alors qu'une autre négociation pour le MÊME joueur restait au statut
  `ready` (contre-proposition, autre offre). L'onglet OFFRES affichait donc
  « RÉPONSE À CONSULTER » pour un joueur déjà arrivé.
- Nouveau `close_player_dossiers(conn, player_id, keep_id)` : à chaque arrivée
  effective, tous les autres dossiers ouverts du joueur sont classés
  (`status='handled'`, `outcome='joined'`) — offres d'achat, contre-offres,
  prolongations, signatures libres.
- Appelé à la **signature d'un joueur libre**, à l'**accord d'achat** (le joueur
  est engagé même si son arrivée est annoncée à J+2/3) et à l'**arrivée
  officielle** (`transfer_arrival`). Le message d'arrivée lui-même reste actif.

### PAGE ENTRAÎNEMENT : STAFF, OPTIONS ET STATS
- **Niveau du préparateur corrigé** : le moteur lisait
  `preparateur_physique_level` alors que le Staff écrit
  `preparateur_physique_hired_level` — le niveau restait donc bloqué à 1. Les
  deux clés sont désormais lues (avec repli).
- **Effets réels du préparateur** : progression `+10 % × niveau`, risque de
  blessure réduit de `0,09 % × (niveau-1)`, fatigue et qualité de séance
  inchangées par ailleurs. Le panneau affiche le niveau et les bonus exacts.
- **Nouvelles options globales** (enregistrées dans `meta`) :
  - **Intensité globale** : Légère / Normale / Intense — décale chaque séance
    d'un cran (fatigue, risque, progression).
  - **Focus collectif** : Équilibré / Technique / Finition / Défense / Physique
    / Tactique — pondère à la hausse les attributs travaillés (+45 % de poids).
  - **Récupération automatique après un match** (option conservée pour
    l'auto-composition).
- **KPI en direct** : charge hebdomadaire (%), forme moyenne de l'effectif,
  risque de blessure (Faible/Moyen/Élevé + %), points d'attributs gagnés sur
  30 jours.
- **Auto-composition** : le plan automatique utilise le focus et l'intensité
  choisis (deux repos conservés).
- L'ancien bouton caché « PRÉPARATEUR » est désormais visible et mène au Staff
  (ou propose le recrutement à 30 000 €).

### VALIDATION
- Sonde dossiers : offre d'achat acceptée + contre-proposition en attente →
  la contre-proposition passe à `handled/joined`, l'arrivée reste planifiée.
- Sonde entraînement : préparateur niveau 4/5 → « +40 % / risque -27 % » ;
  intensité Intense + focus Physique appliqués aux séances ; application réelle
  d'une séance sans erreur (gains d'attributs, fatigue dosée).
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_training/`.


---

## Annexe BU — Fenêtre « Python » fantôme (bouton préparateur)

- **Symptôme** : une petite fenêtre intitulée « python » apparaissait en plus du
  jeu, en lien avec le préparateur physique / le Staff.
- **Cause exacte** : le bouton `training_trainer_btn` (« PRÉPARATEUR PHYSIQUE •
  STAFF ») était créé **sans parent** et n'était ajouté à aucun layout. Il était
  masqué jusqu'ici ; en le rendant visible pour la nouvelle page Entraînement,
  Qt en a fait une **fenêtre de premier niveau** (d'où l'icône/titre Python).
- **Correctif** : le bouton est désormais ajouté au panneau du préparateur
  (`pb.addWidget`), donc enfant de la carte : plus aucune fenêtre séparée.
- **Contrôle automatisé** : après ouverture des pages Entraînement et Staff,
  `QApplication.topLevelWidgets()` ne renvoie **aucune fenêtre supplémentaire** ;
  `training_trainer_btn.isWindow()` est `False` et son parent est le cadre du
  préparateur.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_ghost/`.


---

## Annexe BV — Vague 1 / étape 1 : fenêtres de transfert

### RÈGLE
- **Mercato d'été** : 1er juillet → 15 septembre.
- **Mercato d'hiver** : 1er → 31 janvier.
- Hors fenêtre : les **transferts** et les **signatures de joueurs libres**
  sont refusés ; les **prolongations** de tes propres joueurs restent ouvertes
  toute l'année.

### AFFICHAGE
- Page **Transferts → MARCHÉ** : ligne de statut sous le titre
  (« MERCATO D'ÉTÉ • ferme le 15/09/2026 » en vert, ou
  « MERCATO FERMÉ • réouverture le 01/01/2027 » en rouge).
- Page **Transferts → OFFRES** : le statut est rappelé dans le sous-titre du
  bandeau, avec les compteurs de dossiers.

### APPLICATION
- `submit_market_offer` vérifie la fenêtre avant toute offre (achat ou joueur
  libre) et affiche un message clair avec la date de réouverture.
- Les offres déjà envoyées continuent leur cours (elles ne sont pas annulées
  par la fermeture) ; les dossiers fantômes restent fermés à l'arrivée du
  joueur (annexe BT).

### VALIDATION
- Tests de dates : 01/07 et 15/09 ouverts, 16/09 et 20/12 fermés (réouverture
  01/01), 10/01 ouvert, 01/02 et 30/06 fermés (réouverture 01/07).
- Offre hors fenêtre → refusée avec message ; offre en fenêtre → dossier créé.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_windows/`.

### SUITE DE LA VAGUE 1 (à venir)
1. Prêts de joueurs (salaire partagé, option d'achat, retour en fin de saison).
2. Pré-contrats pour les joueurs en fin de contrat.
3. Entraînement individuel par joueur (attribut ciblé, charge).
4. Objectifs du board + confiance détaillée.
5. Tactique avancée (rôles individuels, coups de pied arrêtés, momentum).


---

## Annexe BW — Entraînement individuel et refonte de la page

### PAGE ENTRAÎNEMENT EN TROIS ONGLETS
- **📅 SEMAINE** : plan des sept jours, palette d'ateliers, options globales
  (intensité, focus collectif, récupération auto), statut et retour.
- **🎯 INDIVIDUEL** : nouveau tableau du plan individuel.
- **📈 PROGRESSION** : évolution des 30 derniers jours (tableau existant).
- Le bandeau supérieur reste commun : préparateur (niveau/effets), KPI (charge,
  forme, risque, points 30 j), auto-composition et enregistrement.
- Passage d'onglet → rafraîchissement ciblé du tableau individuel.

### PLAN INDIVIDUEL
- Nouvelle colonne `player.training_focus` (migration automatique).
- Tableau par joueur : **nom, poste, âge, niveau, potentiel, FOCUS (liste
  déroulante), progression +30 j, forme**.
- Focus disponibles : Automatique, Technique, Passe, Finition, Défense,
  Physique (endurance), Vitesse, Dribble, Placement, Gardien.
- **Double-clic** sur une ligne → fiche du joueur.
- Actions groupées : **FOCUS AUTO PAR POSTE** (gardien → arrêts, défenseur →
  défense, ailier → technique, pivot → finition, universel → passe) et
  **TOUT EN AUTO**.

### EFFET SUR LE MOTEUR
- **Développement hebdomadaire** : le focus individuel pèse **×2,4** dans le
  choix de l'attribut, s'ajoute au plan du poste s'il n'y figure pas, et donne
  **+4 %** de progression globale.
- **Séance d'entraînement** : le focus pèse **×2,2** sur les attributs de
  l'atelier et peut ajouter l'attribut ciblé (poids 0,40) même hors atelier.
- Validation : gardien avec focus Finition, 8 points de développement →
  **+6 en finition** (contre +1 en passe/endurance), sans erreur.
- Soak 90 jours après refonte : **0 erreur**, 120 matchs, 4,5 buts/match.

### VALIDATION
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_indiv/`.


---

## Annexe BX — Stats de match, notes et homme du match

### NOUVELLES STATS DANS LE RAPPORT
- **TIRS** (total), **TIRS CADRÉS**, **ARRÊTS** (déduits des tirs cadrés
  adverses moins les buts), **PASSES RÉUSSIES** avec pourcentage par équipe,
  en plus de la possession, des fautes, corners, interceptions, cartons,
  changements et blessures.
- Les arrêts sont exposés dans `build_match_report` (`report["saves"]`).

### NOTES INDIVIDUELLES ENRICHIES
- Formule revue : base 11,4 + **buts ×2,3**, **passes ×0,07** (plafonné à
  +1,2), **arrêts ×0,30**, bonus/malus de résultat (+0,5 victoire / −0,4
  défaite), évolution de forme, **cartons** (−0,4 jaune, −2,0 rouge) et
  blessure (−1,2). Note bornée 4-20.
- Seuls les joueurs **ayant réellement participé** sont notés (titulaires et
  entrés en jeu avec contribution) : les remplaçants non utilisés ne
  polluent plus le classement.
- Chaque note embarque désormais buts, passes, arrêts et cartons, réutilisés
  par la carte homme du match et le journal `player_match_log`.

### HOMME DU MATCH MIS EN AVANT
- Nouvelle **carte dorée** en tête des notes : avatar du joueur, nom, note
  /20 avec étoiles, et contributions (« 1 but • 8 arrêts • 2 passes »).
- Le classement des notes reste trié (note, buts, passes, arrêts) et
  double-cliquable vers la fiche du joueur.

### VALIDATION
- Rapport testé : 3–1, tirs 16-13, cadrés 12-5, arrêts 4-9 ; homme du match
  buteur 13,2 ; gardien 8 arrêts noté 13,0 ; aucun remplaçant non entré dans
  les notes.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_matchstats/`.


---

## Annexe BY — Prêts de joueurs et pré-contrats (vague 1, étape 2)

### PRÊTS DE JOUEURS
- Nouvelles colonnes joueur : `loan_from_club`, `loan_until_season`.
- Bouton **« DEMANDER UN PRÊT »** sur la fiche d'un joueur d'un autre club,
  pendant une fenêtre de transfert.
- Conditions : joueur non libre, sous contrat ≥ 2 ans, pas déjà prêté.
- Le club propriétaire **refuse de prêter un cadre** (joueur dans le top 2 de
  valeur du club) sauf effectif large (14+) ; sinon il accepte.
- Le joueur rejoint l'effectif immédiatement (salaire conservé, pris en charge
  par le club), est utilisable en match, et **retourne automatiquement à son
  club en fin de saison** (transition), numéro libéré.
- Garde-fous : pas de prolongation, pas de mise sur la liste des transferts,
  pas de licenciement ; la fiche affiche **« PRÊT »** au lieu de la durée.

### PRÉ-CONTRATS
- Nouvelles colonnes : `precontract_club`, `precontract_from`,
  `precontract_salary`, `precontract_years`.
- Bouton **« PRÉ-CONTRAT (FIN DE SAISON) »** sur la fiche d'un joueur dont le
  contrat se termine (`contract_years <= 1`), pendant une fenêtre.
- Boîte de négociation : salaire + durée (demande du joueur en plancher),
  rappel de son contrat actuel et de sa valeur.
- Stockage du pré-contrat, news + message, puis **arrivée officielle à la
  transition de saison** avec le salaire et la durée convenus.
- Sécurité : annulation si le joueur a changé de club ou prolongé entre-temps ;
  la durée signée reste exacte malgré la décrémentation annuelle des contrats.

### VALIDATION
- Sonde complète : prêt accepté → `club_id=1`, retour au club en fin de saison ;
  pré-contrat signé → arrivée au club avec 2 ans et 3 500 €/mois après
  transition ; `process_season_transition` exécuté sans erreur.
- Soak 400 jours (transition de saison incluse) : **0 erreur**, 210 matchs,
  4,3 buts/match.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_loans/`.

### OBSERVATION D'ÉQUILIBRAGE
- Le soak montre un effectif qui descend à **9 joueurs** après une saison.
  Prochaine priorité d'équilibrage : garde-fou d'effectif minimum (promotion
  de jeune / recrutement d'appoint encadré + alerte du board).


---

## Annexe BZ — Prêts avec analyse, visibilité et garde-fou d'effectif

### DEMANDE DE PRÊT PUIS VALIDATION DU CLUB
- **Plus de prêt immédiat** : « DEMANDER UN PRÊT » envoie désormais une
  **demande** au club propriétaire (message `loan_request`, réponse sous 1 à
  3 jours de carrière).
- À l'échéance, le club **analyse le dossier** (`_loan_analysis`) :
  - effectif trop court + joueur indispensable → **refus** ;
  - jeune (≤ 22 ans) peu utilisé → **accord** (« jeune à faire jouer ») ;
  - temps de jeu < 35 % → **accord** ;
  - prêt vers une division inférieure pour un joueur de rotation → **accord** ;
  - temps de jeu < 60 % → **accord** ;
  - sinon → refus (« le club compte sur lui »).
- En cas d'accord, le joueur rejoint l'effectif immédiatement et un message
  « Prêt accepté » explique la décision ; en cas de refus, « Prêt refusé » avec
  le motif.
- La réponse est informative (pas d'action à valider) et n'ajoute pas de badge
  permanent ; elle reste dans la messagerie et dans les news.

### PRÊTS VISIBLES DANS L'EFFECTIF
- Colonne **CONTRAT** : affiche **« PRÊT »** en violet pour un joueur prêté,
  avec infobulle « Prêté par <club> — retour en fin de saison ».
- La fiche joueur affiche déjà **« PRÊT »** à la place de la durée.
- Retour automatique au club propriétaire à la transition, numéro libéré.

### GARDE-FOU D'EFFECTIF MINIMUM
- `maintain_minimum_squad(conn, 12)` s'exécute à la clôture de saison.
- Sous 12 joueurs sous contrat, le club **recrute automatiquement des joueurs
  libres** (les meilleurs disponibles), puis, si le vivier ne suffit pas,
  **promeut de jeunes joueurs formés** (17-20 ans, attributs calibrés sur la
  division, date de naissance et salaire corrects).
- News + message « Effectif complété » listent les arrivées.
- Vérifié : effectif 9 → **12** (3 recrues), et après un soak de 400 jours
  l'effectif reste à **12** (contre 9 auparavant).

### VALIDATION
- Sonde : demande → message « waiting » → réponse « Prêt accepté » → joueur au
  club, colonne PRÊT et infobulle correctes.
- Soak 400 jours, transition incluse : **0 erreur**, effectif 12, 210 matchs,
  4,5 buts/match.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_loanflow/`.


---

## Annexe CA — Fin de prêt (retour au club propriétaire)

### BOUTON DE FICHE
- Pour un joueur **prêté**, le bouton « LICENCIER » devient
  **« METTRE FIN AU PRÊT »** (teinte ambre, infobulle explicite).
- Les actions incompatibles sont **masquées** : mise sur le marché et
  négociation de contrat (un joueur prêté appartient à un autre club).

### ACTION
- Confirmation claire : « Il retournera immédiatement à <club> et ne sera pas
  libre. »
- `terminate_loan(player_id)` :
  - remet le joueur dans son **club propriétaire** (`club_id` d'origine), avec
    `is_free_agent=0`, `loan_from_club=0`, `loan_until_season=0` ;
  - **libère le numéro** et relance `repair_shirt_numbers` pour éviter les
    doublons au club d'origine ;
  - enregistre l'historique « Fin de prêt — retour au club » et une news ;
  - ferme les dossiers en cours du joueur (`close_player_dossiers`) ;
  - le retire du terrain et de la sélection, puis rafraîchit l'effectif.
- Si le club d'origine n'existe plus (cas extrême), le joueur est placé
  **proprement** en joueur libre (`club_id=0`, `is_free_agent=1`, champs de prêt
  effacés) — jamais un fantôme rattaché au club.

### FIN DE CONTRAT PENDANT UN PRÊT
- `process_contract_expiries` traite désormais les joueurs prêtés à part :
  le prêt est clôturé, les champs `loan_*` remis à zéro et le joueur devient un
  **vrai joueur libre** (`club_id=0`) au lieu de rester attaché au club avec un
  contrat nul.
- Vérifié : prêt + contrat 0 → `club_id=0`, `is_free_agent=1`, `loan_from_club=0`.

### VALIDATION
- Sonde : fin de prêt → joueur au club parent (id 42/55), non libre, numéro
  réattribué, historique correct.
- Fiche : bouton « METTRE FIN AU PRÊT », actions de vente/contrat masquées.
- Soak 150 jours : **0 erreur**, effectif 12, 4,4 buts/match.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Sauvegarde saine : `code_backups/backup_*_known_good_loanend/`.


---

## Annexe CB — Enjeux de carrière (vague 2, étape 1)

### OBJECTIFS DU BOARD
- Nouveau panneau **« OBJECTIFS DU BOARD »** sur le tableau de bord :
  - **CLASSEMENT** : objectif de place calculé selon la division et la
    réputation (top 8 en L1-2, top 6 en L3-4, top 3 en L5-6, ajusté à la hausse
    pour les clubs réputés) ;
  - **FINANCES** : terminer avec une trésorerie positive ;
  - **JEUNES** : au moins 2 joueurs de 21 ans ou moins avec du temps de jeu.
- Chaque objectif est affiché en pastille verte (atteint), jaune (limite) ou
  rouge (en danger), avec la **confiance du board en %**.
- Les objectifs sont générés au début de chaque saison (`board_objective_*`
  dans `meta`) et conservés tant que la saison ne change pas.

### CONFIANCE ET CONSÉQUENCES
- Confiance calculée à partir du classement, de la trésorerie, des jeunes
  utilisés et du bilan récent (`board_confidence`).
- **Avertissement** : sous 30 %, un message du board + une news sont envoyés
  une seule fois par saison.
- **Gel des transferts** : sous 22 %, les achats sont bloqués
  (« Le board gèle les transferts ») ; les signatures de joueurs libres restent
  autorisées pour ne pas bloquer le garde-fou d'effectif.
- **Licenciement** : à la clôture de saison, si la confiance est sous 15 %,
  `manager_sacked=1` est gravé ; le board met fin à la mission et l'interface
  revient à l'accueil avec un message explicite.

### CONFIANCE DES SUPPORTERS
- `fan_confidence` est recalculé (résultats, points, réputation, position) et
  remplace l'ancien calcul dans la jauge **SUPPORTERS**.
- L'**affluence** dépend désormais de cette confiance : la demande de places est
  modulée de ×0,85 à ×1,15 dans `projected_attendance`, ce qui fait varier la
  billetterie et l'ambiance des matchs à domicile.

### VALIDATION
- Tableau de bord : objectif top 7, classement 1er (vert), finances positives
  (vert), jeunes 0/2 (jaune), confiance 73 %.
- Gel : achat payant refusé, joueur libre accepté.
- Licenciement : confiance 10 % à la clôture → `manager_sacked=1` + message.
- `tests/run_tests.py` : **10/10 ALL OK** ; `data/error.log` : 0 octet.
- Soak 150 jours : **0 erreur**, effectif 12, 4,6 buts/match.
- Sauvegarde saine : `code_backups/backup_*_known_good_board/`.

### RESTE DE LA VAGUE 2
- **Offres d'autres clubs en fin de saison** : l'acceptation implique un
  changement de club complet (échange d'identité et de références en base) ;
  à traiter comme une opération dédiée et testée à part pour ne pas risquer la
  sauvegarde.
- Derbies et ambiance de stade (affluence déjà liée à la confiance).


---

## Annexe CC — Changement de club (offres de carrière)

### OFFRES DE CLUBS
- Après la clôture de saison, `generate_job_offers` analyse le parcours :
  place finale, titre/montée, confiance du board. Un bon parcours
  (top quart, champion, promotion ou confiance ≥ 68 %) attire **1 à 2 offres**
  de clubs de la même division (plus réputés) ou de la division supérieure.
- Les offres sont stockées dans `meta.job_offers` et affichées sur le tableau
  de bord dans un panneau **« OFFRES DE CLUBS • CARRIÈRE »**, avec
  **ACCEPTER LE POSTE** / **REFUSER**.
- Refuser retire l'offre ; accepter demande confirmation puis bascule le club.

### BASCULE COMPLÈTE (`change_manager_club`)
- Les **prêts en cours** retournent immédiatement à leurs clubs d'origine.
- Les **dossiers en attente** (transferts, contrats, prêts) sont classés et les
  **pré-contrats** annulés : rien ne reste promis au club quitté.
- Échange d'identité des deux clubs (id 1 ↔ club cible) puis permutation de
  **toutes les références** : joueurs, calendrier (`home/away`), classements,
  palmarès, archives de saison, historique des joueurs, mouvements financiers.
- Le club quitté redevient un club IA avec **son effectif et son palmarès** ;
  le manager récupère l'effectif et l'histoire du nouveau club.
- **Installations** : le manager ne conserve pas l'infrastructure du club
  quitté — le profil du nouveau club (estimation division/réputation) est
  appliqué à la base `facility`.
- Le **board repart de zéro** : objectifs, confiance, gel des transferts,
  supporter et offres sont purgés puis recalculés pour le nouveau club.
- Le terrain est vidé et la tactique rechargée pour éviter de garder des
  joueurs de l'ancien club dans le cinq.

### UI ET SÉCURITÉ
- Panneau visible uniquement quand des offres existent ; boutons par offre.
- Confirmation explicite : « Tu emmènes ton staff et tes méthodes, mais tu
  laisses l'effectif et l'infrastructure derrière toi. »
- En cas d'exception, rollback complet : la sauvegarde n'est pas modifiée.

### VALIDATION
- Nouvelle suite **`tests/test_club_swap.py`** : génère une offre, accepte la
  bascule, vérifie noms/divisions, effectifs échangés, calendrier, absence de
  doublons d'identifiants, palmarès conservé par le club quitté et offres
  purgées.
- `tests/run_tests.py` : **11/11 ALL OK** ; `data/error.log` : 0 octet.
- Soak 400 jours (transition + offres) : **0 erreur**, effectif 12, 4,5 buts/match.
- Sauvegarde saine : `code_backups/backup_*_known_good_joboffers/`.


---

## Annexe CD — Profondeur tactique (vague 3)

### CONSIGNES INDIVIDUELLES
- Nouveau bouton **« CONSIGNES & COUPS DE PIED »** sur la page Tactiques.
- Onglet **RÔLES & CONSIGNES** : tableau de l'effectif avec, par joueur,
  **RÔLE** (Gardien / Fixo / Ala / Pivot / Universel), **PRESSING**
  (Bas / Normal / Haut) et **DÉFENSE** (Relâché / Normal / Agressif).
- Bouton **RÔLES AUTOMATIQUES PAR POSTE** pour tout réinitialiser.
- Stockage dans `tactical_instruction` ; les consignes des cinq titulaires
  sont agrégées (moyenne géométrique) dans le profil de l'équipe :
  - rôle conforme au poste : +1,2 % défense (fixo/gardien), +1 % attaque (ala),
    +1,5 % finition (pivot) ; rôle inadapté : −1,5 % attaque/défense ;
  - pressing haut : +2 % défense ; pressing bas : −1 % attaque ;
  - défense agressive : +1,5 % défense / −0,5 % attaque ; relâchée : +1,5 %
    attaque / −1 % défense.

### COUPS DE PIED ARRÊTÉS ET POWERPLAY
- Onglet **COUPS DE PIED** : CORNERS (Poteau / Court / Retrait), COUPS FRANCS
  (Direct / Combiné), SORTIE DE PRESSING (Court / Long), POWERPLAY
  (Automatique / Toujours / Jamais).
- Effets dans le moteur : corner au poteau +1 % attaque, corner court +1 %
  passe, coup franc direct +2 % finition, sortie courte +1,2 % passe, sortie
  longue +0,6 % attaque.
- **Powerplay** : dans les 5 dernières minutes, si l'équipe est menée, attaque
  +10 % et défense −10 % (sauf réglage « Jamais »).

### FAMILIARITÉ TACTIQUE
- `tactics_familiarity` (0-100) et `tactics_signature` en base.
- Un plan identique d'un match à l'autre : **+8 points** ; un plan modifié
  (formation, consignes, coups de pied…) : **−35** (plancher 30). Première
  évaluation : 60.
- Effet : multiplicateur de 0,93 à 1,03 sur attaque/passe/finition et 0,92 à
  1,02 sur la défense.
- Affichage **« FAMILIARITÉ xx % »** dans la ligne de lecture de la page
  Tactiques (vert ≥ 80, jaune ≥ 55, rouge sinon) + infobulle.
- Mise à jour automatique au coup d'envoi (`start_match`).

### MOMENTUM ET CAUSERIE
- `momentum` dans l'état du match : +12 pour un but marqué, −12 encaissé,
  décroissance de 1,5 % par minute, borné ±20 ; effet ±8 % sur l'attaque.
- À la mi-temps, une **causerie non bloquante** propose trois choix :
  - **CALME** : défense +2 %, forme +2, momentum remis à 0 ;
  - **MOTIVANT** : attaque +4 %, moral +3, momentum +8 ;
  - **TACTIQUE** : défense +4 %, attaque −2 %, momentum remis à 0 ;
  - bouton **PASSER** pour ne rien changer.
- L'effet est appliqué à la seconde période et journalisé dans les temps forts.

### PERFORMANCE
- Les facteurs statiques (familiarité, consignes, coups de pied) sont calculés
  **une seule fois par match** et mis en cache dans l'état ; seuls le momentum,
  le powerplay et la causerie sont recalculés par minute.

### VALIDATION
- Sonde : consignes enregistrées, familiarité 60 → 68 après un match avec le
  même plan, modificateurs cohérents, causerie motivante appliquée.
- `tests/run_tests.py` : **11/11 ALL OK** ; `data/error.log` : 0 octet.
- Soak 150 jours : **0 erreur**, 358 matchs, 4,4 buts/match.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactical/`.


---

## Annexe CE — Immersion (vague 4)

### CAUSERIE D'AVANT-MATCH
- Au lancement du match, une boîte propose trois tons (+ PASSER) :
  - **CONFIANCE** : moral +2, attaque +2 % en première période ;
  - **SOLIDARITÉ** : forme +3, défense +2 % en première période ;
  - **PRESSION** : moral +1, attaque +3 % / défense −2 % en première période.
- Effet stocké pour la première période uniquement (remis à zéro à la mi-temps)
  et journalisé dans les news (« Vestiaire »).

### INTERVIEW D'APRÈS-MATCH
- Après le coup de sifflet, trois réponses selon le résultat :
  - **FÉLICITER LE GROUPE** : moral +2, supporters +2 ;
  - **RESTER HUMBLE** : moral +1, image du club renforcée ;
  - **POINTER LES ERREURS** : moral −1, exigence saluée par le board.
- News « Presse » + message d'information ; bouton PASSER disponible.

### DERBIES
- Un **rival** est choisi automatiquement dans la même division (réputation la
  plus proche) et stocké dans `meta.rival_club_id`.
- Le prochain match contre ce club affiche **DERBY** sur le tableau de bord et
  dans l'en-tête du match ; la causerie d'avant-match ajoute un bonus de moral.
- **Affluence +15 %** à domicile pour un derby (billetterie et ambiance).
- Après le match : moral +3 (victoire), +1 (nul), −2 (défaite) et news dédiée.

### CENTRE DE NOTIFICATIONS
- Nouveau panneau sur le tableau de bord : messages `ready` regroupés par
  famille — **Transferts / Contrats / Matchs / Board / Presse / Système** —
  avec compteurs colorés, total et bouton **OUVRIR LA MESSAGERIE**.
- Masqué quand il n'y a rien à consulter.

### AUTRES
- Les records, nominations et palmarès restent couverts par l'héritage du club
  et le fil d'actualité existant ; les nouvelles causeries/derbies ajoutent
  leurs propres lignes.

### VALIDATION
- Sonde : rival attribué (Racing Club de Copenhague), centre de notifications
  5 messages regroupés, derby détecté au lancement, affluence et morale
  appliquées, interview sans blocage.
- `tests/run_tests.py` : **11/11 ALL OK** ; `data/error.log` : 0 octet.
- Soak 150 jours : **0 erreur**, 358 matchs, 4,5 buts/match.
- Sauvegarde saine : `code_backups/backup_*_known_good_immersion/`.


---

## Annexe CF — Équilibrage et durée de vie (vague 5)

### MODE DIFFICILE
- Nouveau choix **DIFFICULTÉ : Normale / Difficile** dans les options du jeu
  (onglet Apparence). Le choix est enregistré dans les options et appliqué en
  base au démarrage (`difficulty_mode`).
- En **Difficile** :
  - objectif de classement **une place plus haut** et **3 jeunes** à faire jouer
    (au lieu de 2) ;
  - confiance du board **−6 points** ;
  - **sponsors et recettes de match −10 %** ;
  - IA plus agressive : recrutement 30 % → 40 %, offres reçues 14 % → 20 %,
    offres spontanées 5 % → 8 %.

### EFFECTIF : GARDE-FOU HEBDOMADAIRE
- En plus de la clôture de saison, `process_player_development` vérifie chaque
  semaine l'effectif : sous 12 joueurs, `maintain_minimum_squad` recrute des
  libres puis promeut des jeunes, avec news/message.
- Vérifié : effectif 9 → 12 en une passe.

### MARCHÉ IA
- Nouveau `process_ai_squad_rebuild` (le lundi) : les clubs IA sous 11 joueurs
  signent jusqu'à 2 joueurs libres (budget vérifié), et le vivier de libres est
  réapprovisionné (`ensure_free_agents`).
- Limité à 4 signatures par semaine pour éviter de vider le marché et de
  déstabiliser les effectifs.

### PROGRESSION DES JEUNES
- Les générations du club profitent du **centre de formation** :
  `base × (1 + 0,02 × (niveau-1))`.
- **Mentorat** : un jeune (≤ 21 ans) du club dont l'effectif compte un vétéran
  (≥ 30 ans, moyenne technique/passe/défense/finition ≥ 65) progresse
  **+6 %**.
- Les prêts sortants de jeunes restent à implémenter (nécessite un club IA
  demandeur et un retour automatique).

### VALIDATION
- Sonde : `hard_mode` vrai, objectif top 6 + 3 jeunes, sponsor 10 000 → 9 000,
  effectif 9 → 12, IA reconstruit, vivier de libres maintenu.
- `tests/run_tests.py` : **11/11 ALL OK** ; `data/error.log` : 0 octet.
- Soak 90 jours : **0 erreur**, 120 matchs, 4,6 buts/match.
- Sauvegarde saine : `code_backups/backup_*_known_good_balance/`.


---

## Annexe CG — Technique (vague 7)

### DÉCOUPAGE : squad_engine.py
- `maintain_minimum_squad` et `process_ai_squad_rebuild` sont sortis de
  `app.py` vers **`squad_engine.py`** (6 Ko). `app.py` ne garde que des
  méthodes de délégation d'une ligne, comme pour `match_engine.py`.
- Bilan des modules extraits :
  - `game_utils.py` : helpers purs (dates, notes, montants) ;
  - `match_engine.py` : simulation des matchs IA ;
  - `squad_engine.py` : garde-fou d'effectif et reconstruction IA ;
  - `ui_components.py` : widgets (dont `TacticalBoard`, `GameOptionsDialog`).
- `app.py` reste le point d'entrée et le cœur UI/marché/finances ; la suite du
  découpage (UI, marché, finances) reste ouverte.

### TEST DE SOAK AUTOMATISÉ
- Nouveau `tests/test_balance_soak.py`, ajouté à `SUITES` dans
  `tests/run_tests.py` (**12 suites**).
- Il joue **300 jours** (deux étés, une intersaison) avec dialogue patché,
  puis vérifie :
  - `matchs_simulés ≥ 120` ;
  - `buts/match` entre **2,0 et 7,5** ;
  - `effectif` du club entre **11 et 22** ;
  - `budget` entre **−5 M et 15 M** ;
  - **0 erreur** pendant la boucle.
- Les matchs sont comptés par **delta successif** de `fixture`, car l'historique
  est remis à zéro au changement de saison.
- Mesure actuelle : **300 jours, 22 matchs joués, 599 matchs simulés,
  4,40 buts/match, effectif 12, budget 2,61 M, 0 erreur** (~76 s).

### RAPPORT DE CRASH
- Nouvelle fonction `install_crash_reporter()` appelée dans `main()` juste
  après `init_db()` :
  - `faulthandler` alimente `data/crashes/fault.log` (crash natif Qt/Python) ;
  - `sys.excepthook` écrit `data/crashes/crash_AAAAMMJJ_HHMMSS.txt` avec date,
    **club et date de carrière**, puis la trace complète ;
  - le même contenu est ajouté à `data/error.log` (journal lisible existant) ;
  - l'ancien comportement (affichage console) est conservé via
    `sys.__excepthook__`.
- Vérifié par sonde : dossier créé, hook installé, rapport lisible contenant
  `ZeroDivisionError` et la fonction fautive, `error.log` alimenté.

### VALIDATION
- `tests/run_tests.py` : **12/12 ALL OK** ; `data/error.log` : **0 octet**.
- Sauvegarde saine :
  `code_backups/backup_*_known_good_technical/` (app, ui_components,
  match_engine, squad_engine, game_utils, tests).


---

## Annexe CH — Prêts sortants (jeunes)

### PRINCIPE
- Un jeune du club (**23 ans ou moins**) peut être prêté à un club IA de la même
  division ou d'une division inférieure, jusqu'à la fin de la saison.
- Le joueur quitte l'effectif (`club_id` = club d'accueil, `loan_from_club = 1`,
  `loan_until_season` = saison en cours) et son salaire sort des charges.
- **Trois prêts sortants maximum** ; il faut conserver au moins 11 joueurs
  (le garde-fou hebdomadaire reconstruit ensuite un effectif de 12).
- Fenêtre de transfert obligatoire, joueur ni blessé ni déjà prêté.

### DÉCISION DU CLUB IA
- Trois clubs candidats sont proposés (effectif de 8 à 15 joueurs, niveau
  compatible).
- Le club compare le niveau du joueur à la moyenne de son groupe :
  - écart < −4 : refus ;
  - promesse TITULAIRE et écart < −0,8 : refus ;
  - 12 % de refus aléatoire (« autre piste »).
- La réponse arrive **1 à 3 jours** plus tard dans la messagerie
  (`loan_out_request`) ; le dossier est aussi suivi dans l'onglet PRÊTS.

### TEMPS DE JEU ET PROGRESSION
- Chaque lundi (`process_outgoing_loans`) :
  - 88 % de chance de jouer avec la promesse TITULAIRE, 55 % en ROTATION
    (+8 % si le joueur domine le groupe) ;
  - note calculée sur l'écart de niveau, buts/passes selon le poste, forme et
    moral ajustés ;
  - progression : +1 dans un attribut avec 55 % (titulaire) / 38 % (rotation),
    plafonnée au potentiel.
- Le club IA continue par ailleurs son entraînement normal.

### RAPPEL ET RETOUR
- Bouton **RAPPELER LE JOUEUR** dans l'onglet PRÊTS : retour immédiat,
  confirmation demandée, numéro de maillot réattribué, place tactique purgée.
- **Fin de saison** : retour automatique AVANT la remise à zéro des statistiques,
  avec bilan gravé dans l'historique
  (« Retour de prêt (N match(s), X but(s), Y passe(s), note Z) »).
- Un prêt sortant est cassé proprement si le manager change de club.
- Impossible d'acheter un joueur actuellement prêté (garde-fou du marché).

### INTERFACE
- Nouvel onglet **PRÊTS • ENTRANTS & SORTANTS** dans le mercato :
  - tableau des sortants (club, division, promesse, matchs, note, statut) avec
    rappel ;
  - tableau des entrants (club propriétaire, matchs, note) avec fin de prêt ;
  - bouton **PRÊTER UN JEUNE** (choix du joueur, du club, de la promesse).
- Bouton **PRÊTER** dans la fiche d'un joueur de 23 ans ou moins.
- Rafraîchissement à l'ouverture de l'onglet et pendant `refresh_all`.

### TECHNIQUE
- Nouveau module **`loan_engine.py`** (10 fonctions) : éligibilité, candidats,
  demande, décision, temps de jeu, retour, rappel. `app.py` ne garde que des
  délégations (`_resolve_loan_out`, `process_outgoing_loans`,
  `return_outgoing_loans`).
- Colonne `player.loan_promise` ajoutée par migration douce.
- Nouveau test `tests/test_loans.py` : éligibilité, candidats, demande,
  acceptation, temps de jeu, onglet, rappel, retour, dialogue.

### VALIDATION
- `tests/run_tests.py` : **13/13 ALL OK** ; `data/error.log` : **0 octet**.
- Sonde saison complète (320 jours, prêt actif) : **0 erreur**, retour
  automatique au club à la clôture, sauvegarde saine.
- Changement de club avec prêt en cours : prêt cassé proprement, joueur laissé
  au club quitté.
- Sauvegarde saine : `code_backups/backup_*_known_good_loans/`.


---

## Annexe CI — Phase de debug et de test (audit complet)

### DEMARCHE
- Audit **statique** : compilation des 8 modules, detection des fonctions et
  methodes definies deux fois, recherche des `except` nus. Resultat : aucun
  doublon, aucun `except` nu (117 `except Exception: pass` historiques, sans
  impact fonctionnel identifie).
- Audit **d'integrite de base** (script dedie) : `PRAGMA integrity_check`,
  references de clubs, coherence libre/contrat/pret, ages, attributs, notes,
  moral, forme, contrats, numeros de maillot, classements (V+N+D et points),
  matchs, messages, finances, historique, effectifs.
- **Soaks chaos** : navigation dans les 14 pages et les 10 QTabWidget, ouverture
  des dialogues (options, fiches, prets, colonnes, consignes, credits, archives,
  sauvegardes), matchs joues, saisons enchainees, prets sortants/entrants,
  sauvegardes regulieres, audit de la base apres chaque run.
- Scenarios cibles : mercato (achat + libre), pre-contrat, fenetres ete/hiver,
  paie (nouvelle carriere et migration), changement de club, licenciement du
  board, migration d'une ancienne sauvegarde, effectifs IA de cloture.

### CAMPAGNE DE SOAKS
| Jours | Seed | Mode | Division | Erreurs | Audit | Effectif min | Buts/match |
|-------|------|------|----------|---------|-------|--------------|------------|
| 90    | 1    | Normale | 3 | 0 | OK | 12 | 4,55 |
| 300   | 2    | Normale | 6 | 0 | OK | 12 | 4,60 |
| 300   | 3    | Difficile | 1 | 0 | OK | 12 | 4,60 |
| 300   | 7    | Normale | 6 | 0 | OK | 11 | 4,55 |
| 500   | 11   | Difficile | 1 | 0 | OK | 11 | — (fin d'intersaison) |
| 600   | 9    | Normale | 3 | 0 | OK | 12 | 4,41 |
| 900   | 5    | Normale | 2 | 0 | OK | 12 | 4,75 |

- Tous les soaks : **0 exception**, `error.log` 0 octet, base saine.
- Sauvegardes de 2 a 3 Mo apres plusieurs saisons ; aucun emballement memoire.
- Economie apres correction de la paie : budget club 0,27 M en Ligue 6,
  1,88 M en Ligue 3, 2,17 M en Ligue 2 ; aucun club IA en negatif.

### BUGS TROUVES ET CORRIGES
1. **Marche libre qui vidait les clubs** : `ensure_free_agents` liberait
   140 joueurs deja sous contrat (tri par valeur croissante), laissant des
   clubs de Ligue 6 a 1-4 joueurs. Desormais `generate_free_agents` cree de
   vrais libres : **60 clubs x 12 joueurs + 140 libres**.
2. **Libres rattaches au club du manager** : le generateur pouvait choisir
   club_id=1 ; ces joueurs apparaissaient dans les briefs (test messagerie
   casse) et faussaient les comptages. Invariant + reparation au chargement.
3. **Fins de contrat** : un joueur du club 1 libere gardait club_id=1 ; un
   joueur prete libere passait a club_id=0 (invisible du marche). Les deux
   chemins lui donnent maintenant un club d'affichage IA valide.
4. **Notes de match sur deux echelles** : matchs IA notes 4,0-9,8, matchs du
   manager 4,0-20. Les notes IA sont alignees sur 20 (base 11,4, buts/passes,
   arrets, resultat) ; les classements et valeurs marchandes melangent enfin
   des notes comparables.
5. **Numeros de maillot en double** : les recrutements IA (hebdo, urgence,
   rival) changeaient de club sans nouveau numero. 5 chemins corriges +
   `repair_shirt_numbers` chaque lundi + filet a la cloture.
6. **Aucune masse salariale en nouvelle carriere** : la migration "prepaid"
   (pensee pour les anciennes sauvegardes) exemptait tous les contrats
   initiaux, et la premiere paie marquait tout le monde comme prepaye. Une
   nouvelle carriere paie des le premier mois ; la migration legacy exclut
   correctement la premiere paie des contrats deja pre-escomptes.
7. **Clubs IA a 9-10 joueurs apres la cloture** : les vagues de fins de
   contrat n'etaient compensees qu'au lundi suivant. `ensure_ai_squads`
   recomplete immediatement a 11 des la fin de saison, et **au chargement de
   toute sauvegarde** dont un club IA serait incomplet.
8. **Pret sortant hors fenetre** : le dialogue bloquait, mais l'API
   `request_loan_out` ne verifiait pas la fenetre. Controle ajoute au moteur.
9. **Tests fragiles** : `test_messagerie` (joueur deja cite dans le brief) et
   `test_club_swap` (libres complets dans les effectifs) rendaient des echecs
   aleatoires. Les tests fixent maintenant les contrats et comptent les joueurs
   sous contrat.

### COUVERTURE AJOUTEE
- Nouveau `tests/test_world_integrity.py` : 60 clubs complets, vivier de
  140 libres, libres hors club 1 et avec club valide, paie mensuelle deux mois
  de suite, unicite des maillots, comblement IA a la cloture.
- `tests/run_tests.py` : **14 suites**, toutes vertes deux fois de suite.
- `data/error.log` : **0 octet** apres chaque campagne.

### VALIDATION FINALE
- `python tests/run_tests.py` : **14/14 ALL OK**.
- Audit statique : **aucun probleme**.
- Audit de base fraiche : **0 probleme** (860 joueurs, 60 clubs de 12,
  140 libres).
- Sauvegarde saine : `code_backups/backup_*_known_good_debug/`.


---

## Annexe CJ — Perception IA et libres non désirés

### MARCHÉ LIBRE : DATE D'ENTRÉE ET RETRAITE
- Nouvelle colonne `player.free_agent_since` : date à laquelle le joueur est
  arrivé sur le marché libre.
- Elle est renseignée à la génération, aux fins de contrat (quotidiennes et de
  clôture), aux libérations d'effectifs IA et par la réconciliation du lundi
  (filet de sécurité pour les anciennes sauvegardes).
- Elle est effacée à chaque signature (manager, IA, urgence).
- À la **clôture de saison**, `retire_unwanted_free_agents` fait raccrocher
  tout libre présent depuis **330 jours ou plus**, **sans condition d'âge** :
  un jeune de 18 ans que personne n'a signé met fin à sa carrière.
- Bilan dans les news et la messagerie ; le joueur sort du marché
  (`retired=1`, `is_free_agent=0`, salaire et numéro remis à zéro).
- Le vivier est ensuite réapprovisionné par `generate_free_agents` (pas en
  vidant les clubs).

### PERCEPTION DES CLUBS IA
- Nouvelle table `ai_scout_knowledge(club_id, player_id, knowledge, updated_date)`.
- Chaque club **supervise** les joueurs : la connaissance progresse de
  9 + réputation/10 (+ bonus divisions hautes) à chaque observation, plafond 100.
- Le niveau perçu = vrai niveau + erreur gaussienne dont l'écart type passe de
  **4,9 niveaux** (connaissance nulle) à **0,35** (connaissance 100). Un club
  peut donc surestimer un joueur, passer à côté d'une pépite ou recruter un
  joueur moins fort que prévu.
- `rank_free_agents` supervise un **échantillon aléatoire de 14 libres** plus
  jusqu'à 5 joueurs déjà connus, puis classe selon la perception.
- Appliqué au recrutement du week-end (`process_ai_recruitment`), au
  réapprovisionnement hebdomadaire (`rebuild_ai_squads`) et au comblement de
  clôture (`ensure_ai_squads`). L'IA ne trie donc plus le marché par valeur
  réelle : elle prend ce qu'elle **croit** être le meilleur pour elle.
- Le recrutement d'urgence sur match reste basé sur le niveau réel (il faut un
  joueur valide immédiatement), mais il reste rare.

### BUG TROUVÉ PENDANT L'INTÉGRATION
- Les joueurs **retraités** étaient remis sur le marché par les fins de contrat
  (`contract_years<=0`, `is_free_agent=0`) et par `ensure_free_agents` : ils
  réapparaissaient comme libres, avec une nouvelle date. Tous les chemins
  d'expiration et de réapprovisionnement excluent désormais `retired=1`.
- Les retraités conservent `club_id=0`, `is_free_agent=0`, sans date de libre.
- Au chargement d'une ancienne sauvegarde, les retraités encore marqués libres
  sont nettoyés automatiquement.

### VALIDATION
- Nouveau `tests/test_ai_scouting.py` : perception initiale imparfaite,
  convergence après 9 observations, recrutements IA réels sur 6 week-ends,
  purge des dates, retraite d'un libre de 19 ans, non-retour sur le marché.
- `tests/run_tests.py` : **15/15 ALL OK** ; `data/error.log` : **0 octet**.
- Soak 400 jours : 0 erreur, audit sain, 4,35 buts/match.
- Soak 600 jours : 0 erreur, audit sain, 982 joueurs, vivier 79 libres,
  **183 retraites dont 114 libres non signés (âges 18 à 37)**, 4,77 buts/match,
  effectif minimum 12.
- Sauvegarde saine : `code_backups/backup_*_known_good_ai_scouting/`.


---

## Annexe CK — Budgets réels et identités des clubs IA

### FINANCES MENSUELLES
- Nouveau module **`ai_finance.py`**.
- Le 1er de chaque mois (`process_ai_monthly_finances`) :
  - **revenus** = base division / 36 (plancher 28 000 €) × facteur de
    réputation × multiplicateur du profil ;
  - **salaires** = somme réelle des salaires de l'effectif ;
  - **entretien** = base mensuelle × coefficient du profil ;
  - le solde est crédité/débité du budget.
- Un garde `ai_finance_month` empêche de payer deux fois le même mois (saut de
  date de la clôture).
- L'ancienne dotation annuelle (`process_ai_season_finance`) est désactivée :
  elle aurait fait double emploi.
- Les primes de classement/compétition restent versées séparément.

### PRESSION FINANCIÈRE
- Budget négatif ou masse salariale > 95 % des revenus : le club place son
  plus gros salaire sur le marché (news).
- Effectif > 13 : un joueur peut être placé sur le marché pour dégraisser.
- Un club ne descend jamais sous 11 joueurs via une mise sur la liste.
- Un club sous 11 se renforce en priorité (le ratio salarial ne bloque pas la
  survie sportive).

### MARCHÉ SECONDAIRE IA-IA
- Le mercredi (`process_ai_transfer_market`), des clubs achètent les joueurs
  listés par d'autres clubs IA (jamais ceux du manager, qui passent par la
  messagerie).
- Prix = valeur marchande ; l'acheteur paie, le vendeur encaisse ; le joueur
  reçoit un numéro, un contrat de 2 ans minimum, et l'historique est gravé.
- Contrôles : budget, ratio de transfert du profil, salaire, effectif du
  vendeur > 11, effectif de l'acheteur < 15, joueur toujours listé (anti
  double vente).

### TRANSFERTS AVEC LE MANAGER
- Achat d'un joueur IA : le club vendeur encaisse désormais l'indemnité.
- Vente d'un joueur du manager : le club acheteur est débité et doit pouvoir
  financer l'opération.
- Les offres reçues vérifient la solvabilité de l'acheteur (budget + salaire).

### PROFILS DE CLUB (7 IDENTITÉS)
| Profil | Idée | Recrutement | Style | Finances |
|--------|------|-------------|-------|----------|
| **Formateur** | jeunes et centre | ≤25 ans, potentiel, salaires bas | possession, patient | revenus 0,95 ; entretien 0,13 ; ratio salarial 0,82 |
| **Riche** | stars, résultats | tous âges, notes élevées | possession, pressing haut | revenus 1,22 ; transferts 0,35 |
| **Spectacle** | jeu et public | attaquants, spectacle | pressing haut, rapide | revenus 1,10 ; transferts 0,20 |
| **Économe** | chaque euro compte | joueurs bon marché, vétérans | contre, bloc bas | revenus 0,90 ; entretien 0,07 ; transferts 0,06 |
| **Bâtisseur** | patience et équilibre | profils équilibrés | équilibré | revenus 1,00 ; transferts 0,16 |
| **Opportuniste** | acheter bas, revendre haut | coups de marché | contre, rapide | revenus 0,95 ; transferts 0,20 |
| **Guerrier** | intensité et mental | profils défensifs | pressing haut | revenus 0,90 ; entretien 0,09 |

- Les profils sont **stables par club** (déterminés par l'identifiant) et
  assignés à la création ou au chargement (`club_profiles.ensure_profiles`).
- Le club du manager est **Manager** : ses choix restent libres.
- En cas de changement de club, le nouveau club devient Manager et l'ancien
  reçoit un profil IA.
- Effets : score de recrutement (âge, niveau perçu, poste, salaire), plafond de
  salaires, ratio de transfert, revenus, entretien, qualité des jeunes
  (`youth_mult` 0,92 à 1,30), style tactique du moteur de match.

### INTERFACE
- Fiche club : nom du profil, devise, budget, masse salariale, solde mensuel.
- Le style de l'adversaire suit son profil (possession, contre, pressing…).

### BUGS CORRIGÉS PENDANT L'INTÉGRATION
- `ensure_free_agents` pouvait retirer 10 joueurs au même club pour remplir le
  vivier (club à 3 joueurs). Plafond : jamais sous 13, au plus `taille-13`.
- Marché IA : relecture du joueur avant exécution pour empêcher une double
  vente.
- Transferts : l'indemnité n'était ni encaissée par le vendeur IA ni débitée
  par l'acheteur IA.
- Ancienne dotation annuelle IA + nouvelles finances mensuelles = double
  revenu ; l'ancienne est désactivée.
- Offres de vente : l'acheteur doit être solvable (budget, salaire, ratio).

### VALIDATION
- Nouveau `tests/test_ai_profiles.py` : 7 profils, finances cohérentes, impact
  mensuel réel, mise sur la liste en cas de découvert, style tactique,
  préférences Formateur/Riche/Guerrier.
- `tests/run_tests.py` : **16/16 ALL OK** ; `data/error.log` : **0 octet**.
- Soak 600 jours difficile L1 : 0 erreur, audit sain, effectif min 11,
  **253 transferts IA-IA**, 27 joueurs listés, budgets de 0,32 M à 7,61 M,
  aucune trésorerie négative, 5,04 buts/match.
- Soak 600 jours normal L2 : 0 erreur, audit sain, effectif min 11.
- Sauvegarde saine : `code_backups/backup_*_known_good_ai_finance/`.


---

## Annexe CL — Plafond de masse salariale (joueurs + staff)

### CALCUL
- Nouveau module **`wage_budget.py`**.
- Plafond mensuel :
  `base_division / 55 + 18 000 €`, ajusté par la réputation
  (`× 0,90 à × 1,10`), puis par la santé de la trésorerie
  (`× 0,85` si budget négatif, `× 1,05` si budget > 1,5× base).
- Arrondi à 50 €. Exemples sur une carrière neuve :
  - Ligue 1 : ~95 500 €/mois ;
  - Ligue 2 : ~64 750 €/mois ;
  - Ligue 3 : ~47 550 €/mois ;
  - Ligue 6 : ~24 200 €/mois.
- La masse salariale compte **joueurs sous contrat + staff** (remise du
  comptable incluse, comme la paie réelle).

### REGLES APPLIQUEES
- **Recrue** : `masse actuelle + nouveau salaire ≤ plafond`.
- **Prolongation interne** : `masse actuelle − ancien salaire + nouveau salaire
  ≤ plafond`. Le salaire actuel est **remplacé**, jamais cumulé ; seule la
  différence consomme la marge. Une **baisse** de salaire reste autorisée même
  si le club est au-dessus du plafond : c'est le seul moyen de revenir dans les
  clous sans vendre.
- **Prêt entrant** : contrôle à la demande et à l'acceptation.
- **Pré-contrat** : contrôle avant signature.
- **Transfert** : contrôle à l'offre et à la finalisation (salaire ajusté).
- **Staff** : embauche et formation vérifient le salaire projeté (niveau
  suivant) avant paiement. La formation terminée reste honorée.
- Si un dossier est bloqué, le message reste « à traiter » : on peut réduire
  le salaire, vendre un joueur ou refuser.

### INTERFACE
- Page Finances : ligne « PLAFOND MASSE SALARIALE • total / plafond • marge ou
  dépassement • joueurs / staff », colorée.
- Page Staff : sous-titre avec staff, total/plafond et marge.
- Fiche joueur (offre) et dialogue de prolongation : rappel de la marge et du
  remplacement de salaire.
- Les clubs IA gardent leur plafond de profil (`income × wage_ratio`) ; leur
  encadrement est inclus dans l'entretien mensuel.

### VALIDATION
- Nouveau `tests/test_wage_budget.py` : plafond, total joueurs+staff, delta de
  prolongation, refus au-delà du plafond, blocage d'une embauche staff, affichage
  finances.
- Sonde des flux réels : offre hors plafond refusée, offre normale acceptée,
  prolongation hors plafond refusée, embauche comptable acceptée dans la marge.
- `tests/run_tests.py` : **17 suites** ; les **16 suites ciblées** (hors soak
  d'équilibrage, non relancé sur consigne) passent ; `data/error.log` 0 octet.
- Soak court 45 jours : 0 erreur, audit sain, min effectif 11.
- Sauvegarde saine : `code_backups/backup_*_known_good_wage_cap/`.


---

## Annexe CM — Correction du drag du banc (QDrag)

- Erreur observée : `NameError: name 'QDrag' is not defined` dans
  `ui_components.py`, méthode `DraggableBench.startDrag`, à chaque tentative de
  glisser un joueur du banc vers le terrain.
- Cause : `QDrag` vit dans `PySide6.QtGui` et n'était plus importé après
  l'extraction des widgets ; `QMimeData` (QtCore) l'était déjà.
- Correction : `QDrag` ajouté à l'import `PySide6.QtGui` de `ui_components.py`.
- Le comportement « joueur blessé/suspendu non glissable » est conservé.
- Nouveau test `tests/test_bench_drag.py` : vérifie la présence de `QDrag`,
  simule `startDrag` (sans boucle de drag) et confirme qu'un joueur indisponible
  ne déclenche aucun drag.
- Validation ciblée : test drag OK, `test_ui_start_render`, `test_new_features`,
  smoke UI des 14 pages et 10 onglets : 0 erreur, `data/error.log` 0 octet.


---

## Annexe CN — Infrastructure lisible + centre de formation resserré

### INFRASTRUCTURE / GESTION
- L'onglet **GESTION** est désormais dans une **zone défilante** : plus de
  cartes coupées en bas de fenêtre.
- Les cartes de chantier s'adaptent à la largeur :
  - **1 colonne** sous 1080 px (petite fenêtre, lecture confortable) ;
  - **2 colonnes** au-dessus.
- Les gros boutons du panneau « FAIRE PROGRESSER LE CENTRE » ont été réduits
  (100 px au lieu de 112, pastille 68 au lieu de 78) et le texte dispose d'une
  hauteur minimale pour ne plus être écrasé sur petit écran.
- Les onglets VUE D'ENSEMBLE (déjà défilant) et GESTION restent cohérents.

### CENTRE DE FORMATION
- La page ne suit plus que les **jeunes du club, 18 ans ou moins** :
  - table « SUIVI DES JEUNES • 18 ANS OU MOINS AU CLUB » ;
  - KPI « jeunes formés au club » et « potentiels 17-20 chez les jeunes »
    limités aux jeunes actuels ;
  - tableau et compteurs rafraîchis à l'ouverture de la page.
- Le panneau **PROMOTIONS DU CENTRE • SUIVI DANS LA DURÉE** (anciens, joueurs
  vendus, plus de 18 ans) est retiré de la page et n'est plus jamais rendu
  visible.
- Le panneau du tableau de bord parle désormais de **JEUNES ACTUELS** et ne
  liste que les jeunes du club de 18 ans ou moins.
- Les anciens restent consultables via leur fiche/historique, mais plus dans le
  centre de formation.

### VALIDATION
- Nouveau `tests/test_academy_facility.py` : 17/18 ans affichés, 19 ans exclu,
  panneau des anciens absent, GESTION défilante, une seule colonne en petite
  fenêtre.
- `test_new_features.py` mis à jour : vérifie le suivi des jeunes à la place du
  panneau des anciens.
- Smoke UI des 14 pages / 10 onglets + tests ciblés : 0 erreur,
  `data/error.log` 0 octet. Le soak d'équilibrage n'a pas été relancé.
- Sauvegarde saine : `code_backups/backup_*_known_good_facility_academy/`.


---

## Annexe CO — Écran de démarrage immersif

### CE QUI CHANGE (UNIQUEMENT L'ACCUEIL)
- **Composition en deux colonnes** : identité + carrière à gauche, menu à droite.
- **Grand logo** Futsal Manager 2027 avec halo qui respire, titre
  « LA CARRIÈRE FUTSAL COMMENCE ICI ».
- **Fiche de carrière** : écusson aux couleurs du club, nom, division, saison,
  journée, date, **budget compact**, **bilan V/N/D**, dernière sauvegarde.
- **Dernières sauvegardes** : liste des 3 plus récentes, double-clic pour
  reprendre.
- **Fond immersif** : complexe du club en filigrane, projecteurs, balayage
  lumineux animé, cour de futsal en perspective et vignettage.
- **Bandeau bas** : statut (sauvegardes locales, build), **conseil tournant**
  (profil des clubs IA, prêts, plafond salarial, libre sans club, etc.) et
  crédits.
- **Menu plein panneau** : reprendre, nouvelle carrière, charger, sauvegardes,
  options, crédits, quitter.
- **Petite fenêtre** : la colonne gauche devient défilante ; plus de
  chevauchement logo/titre à 960×620.
- Aucune page du jeu, tactique, budget ou match n'est modifiée par cette étape.

### TECHNIQUE
- `StartBackdrop` : image `modelext.png` mise en cache, projecteurs et balayage
  animés à basse fréquence.
- `save_catalog` enrichi (budget, V/N/D) pour la fiche.
- `_start_screen_tick` : animation + conseil tournant, uniquement quand
  l'accueil est affiché.
- `_start_recent_open` : reprise directe d'une sauvegarde récente.
- Aucun nouvel asset requis : `logo2.png` et `modelext.png` existants.

### VALIDATION
- Nouveau `tests/test_start_screen.py` : fiche, budget, sauvegardes récentes,
  ticker, animation.
- Scénario sans sauvegarde : placeholder, liste masquée, reprise désactivée.
- `test_ui_start_render.py` : capture de l'accueil OK, logo chargé.
- `data/error.log` : 0 octet. Pas de soak long relancé.
- Sauvegarde saine : `code_backups/backup_*_known_good_start_screen/`.


---

## Annexe CP — Direction sportive par défaut et fiche club IA

### PAGE DE DÉMARRAGE DANS LE JEU
- Le jeu s'ouvre désormais sur **Direction sportive** (page 0), et non plus sur
  l'Effectif :
  - au lancement de la fenêtre ;
  - à la reprise d'une carrière ;
  - à la création d'une nouvelle carrière.
- Le titre interne du tableau de bord est aligné sur « DIRECTION SPORTIVE ».

### FICHE CLUB IA
- La fiche d'un club IA s'ouvre directement sur **EFFECTIF**, qui devient le
  premier onglet.
- L'onglet **SAISON / CLASSEMENT** n'est plus ajouté pour les clubs IA.
- Le rang/points de la fiche est masqué pour les clubs IA (plus de classement
  dans la fiche).
- Onglets restants : **EFFECTIF**, **SALLE**, **PALMARÈS**.

### EFFECTIF PLUS LISIBLE
- Bandeau de synthèse : effectif, niveau moyen, âge moyen, masse salariale,
  valeur totale, fin de contrat.
- Cartes joueurs enrichies :
  - liseré coloré par poste ;
  - nom complet, poste, âge, niveau ;
  - buts/arrêts et statut ;
  - **valeur, contrat, moral, forme** sur une seconde ligne ;
  - pastille de niveau à droite.
- Les noms de joueurs disposent de toute la largeur utile.

### DERNIERS MATCHS
- Nouveau tableau **DERNIERS MATCHS • NOMS COMPLETS** dans la fiche IA :
  - date, compétition, **club domicile complet**, score, **club extérieur
    complet** ;
  - couleurs de score selon le résultat ;
  - hauteur adaptée au nombre de matchs (plus de grande zone vide).
- Fini l'affichage à l'ancienne qui ne montrait que l'adversaire tronqué.

### VALIDATION
- Nouveau `tests/test_club_sheet_ai.py` : accueil Direction sportive, onglets IA
  sans SAISON, Effectif en premier, synthèse, tableau des derniers matchs avec
  noms complets.
- Tests ciblés : club sheet, start screen, new features, club swap, UI start :
  **OK**, `data/error.log` 0 octet. Pas de soak long relancé.
- Sauvegarde saine : `code_backups/backup_*_known_good_club_sheet/`.


---

## Annexe CQ — Palette sobre (identité club, infrastructure, navigation)

### PRINCIPE
- Nouveau helper `_mix_color(color, base="#0b1220", ratio=0.35)` : mélange
  toute couleur de club avec une base sombre avant de l'utiliser en fond ou
  en bordure. Les couleurs d'identité restent reconnaissables, sans saturation.
- Les accents violets historiques de l'interface (boutons principaux, survols,
  focus, onglets, sélections) sont remplacés par des tons ardoise.

### FICHE CLUB IA
- En-tête : dégradé de l'identité mélangé à une base sombre (`ratio` 0,24 /
  0,26), bordure atténuée et liseré gauche discret.
- Bandeau de synthèse : couleurs KPI adoucies (mauve, bleu-gris, sable, rose
  poudré, vert sauge, ocre).
- Liserés de poste : tons désaturés.
- Pied de fiche : bouton « FERMER » en ardoise (plus de violet vif).

### INFRASTRUCTURE
- Héros Gestion / Exploitation : fonds sombres, bordures et icônes atténuées.
- Accents des sections (bâtiments, services, revenus) et des cartes
  d'investissement : teintes désaturées.
- Grille de cartes : en une seule colonne, les cartes occupent désormais toute
  la largeur (plus de moitié droite vide).
- Vue d'ensemble : sièges et bandeaux LED utilisent l'identité du club
  mélangée au fond sombre ; tableau de score et lignes du terrain adoucis.

### EN-TÊTE GLOBAL ET NAVIGATION
- Bandeau supérieur : dégradé d'identité beaucoup plus sombre, liseré bas de
  2 px atténué, halo d'écusson réduit.
- Boutons `Primary`, `ContinueMain`, survols, focus, sélections de listes,
  onglets sélectionnés et steppers : ardoise au lieu du violet.
- Pastilles de navigation (messages, transferts) et tuiles d'accès rapide du
  tableau de bord : couleurs désaturées.

### VALIDATION
- Tests ciblés : fiche club IA, accueil, nouvelles fonctions, changement de
  club, rendu accueil, académie/infrastructure : **OK**.
- `data/error.log` : **0 octet**.
- Pas de soak long relancé.
- Sauvegarde saine : `code_backups/backup_*_known_good_sober/`.


---

## Annexe CR — Clubs IA crédibles : tous les socles

### NOUVEAU MODULE `ai_clubs.py`
Deux tables ajoutées automatiquement (`ensure_schema`) :
- `ai_club_plan` : projet d'un club IA pour la saison ;
- `ai_manager_history` : entraîneurs remerciés et raison.

Chaque club IA reçoit un projet stable mais recalculé à chaque saison :
- **ambition** : Titre, Montée, Haut de tableau, Milieu de tableau, Maintien ;
- **objectif de rang** cohérent avec la division, la réputation et l'identité ;
- **patience du board** (24–95) ;
- **entraîneur** (nom + style) conservé tant que le projet tient ;
- **dynamique** : Animé / Équilibré / Prudent ;
- **besoins** par poste, âge, niveau et fins de contrat.

L'identité du club nuance le projet :
- Riche / Spectacle visent un cran plus haut et recrutent plus ;
- Économe / Formateur / Guerrier sécurisent leur saison ;
- les profils « bâtisseurs » renouvellent davantage leurs contrats.

### MIXTE ANIMÉ / PRUDENT
La dynamique combine :
- la base du profil de club (`club_profiles.py`) ;
- l'ambition de la saison ;
- la santé financière (trésorerie, marge salariale).

Exemple de monde généré : environ 1/3 Animé, 1/3 Équilibré, 1/3 Prudent,
avec des clubs riches actifs et des clubs économes attentistes.

Effets concrets :
- **marché IA-IA** : nombre de clubs candidats, probabilité d'agir, plafond de
  transfert et effectif maximal dépendent du projet ;
- **recrutement de libres** : probabilité et priorité de poste dépendent des
  besoins réels ;
- **renouvellements de contrats** : plus fréquents dans les clubs prudents ;
- **pression du board** : mise à jour mensuelle selon le rang réel.

### ENTRAÎNEURS
- Nom et style générés de façon déterministe par club et saison.
- En fin de saison, un club qui rate nettement son objectif (ou descend) peut
  changer d'entraîneur ; l'ancien est archivé dans `ai_manager_history`.
- Le nouvel entraîneur est immédiatement visible dans la fiche club.

### FICHE CLUB IA
Nouveau bandeau compact **PROJET** :
- ambition et objectif de rang, état de la saison ;
- entraîneur et style ;
- dynamique et patience du board ;
- besoins prioritaires.

### VISIBILITÉ
- Une brève « Ambitions de la saison » est publiée à la création des projets.
- Les changements d'entraîneur et les pertes de patience produisent des news.
- Aucun spam : un entrefilet par saison, et des news seulement sur événement.

### ROBUSTESSE
- `save_catalog` tolère désormais les anciennes sauvegardes sans colonnes
  `color1`, `color2`, `budget` ou `season` (catalogue au lieu d'un abandon).
- Les projets manquants sont créés sans casser une sauvegarde existante.
- `test_ai_clubs.py` ajouté à `run_tests.py`.

### VALIDATION
- Tests courts (hors soak) : **toutes les suites OK**.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_ai_clubs/`.


---

## Annexe CS — Les projets IA parlent au joueur

### OFFRES CIBLÉES
`generate_transfer_interest` ne tire plus un acheteur au hasard :
- chaque club candidat est pondéré par son **projet** (`interest_weight`) ;
- un besoin de poste **Haute** pèse beaucoup plus qu'une simple envie ;
- les clubs **Animés** se penchent plus vite sur les dossiers ;
- Titre / Montée ajoutent un supplément d'intérêt.

Les offres (liste et spontanées) transportent désormais `interest_reason` :
« Maintien • objectif top 8 • entraîneur Diego Rossi ».
Le manager comprend pourquoi le club veut recruter.

### RUMEURS
- Une rumeur ciblée peut apparaître tous les 10 jours minimum.
- Elle oppose un club qui a un **besoin Haute** à un joueur du manager du bon
  poste : « X (projet) surveille Y pour son poste de pivot ».
- Aucune offre n'est créée : c'est de l'ambiance et de l'information.

### BOARD DU CLUB DU JOUEUR
`ensure_board_objectives` utilise maintenant le même barème que les clubs IA :
- rang de réputation dans la division ;
- ambition : Titre, Montée, Haut de tableau, Milieu de tableau, Maintien ;
- objectif de rang cohérent.

Nouveau meta `board_objective_label`, affiché :
- dans la pastille du tableau de bord (`MAINTIEN • 7e / top 8`) ;
- dans le sous-titre du board ;
- dans les messages d'avertissement du board.

Les objectifs sont recalculés à chaque nouvelle saison ; les anciennes
sauvegardes reçoivent le libellé au premier passage.

### VALIDATION
- `test_ai_clubs.py` vérifie : projets, besoins, dynamiques, changement
  d'entraîneur, objectif board aligné, offres motivées par le projet.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_ai_links/`.


---

## Annexe CT — Logo logo1 et rendu des Options

### ECRAN DE DEMARRAGE
- `data/logo1.png` devient le logo prioritaire (`logo1.png`, puis `logo2.png`,
  `assets/logo.png`, dessin vectoriel, image embarquée).
- Logo affiché **grand** (340 px de haut), **centré horizontalement sur la
  colonne de gauche**, sans déformation (AspectLogo).
- Halo bleu discret adapté au logo ; la colonne gauche reste défilante sur les
  petites hauteurs d'écran.
- Le test de rendu indique désormais `data/logo1.png`.

### FENETRE OPTIONS
Refonte complète de `GameOptionsDialog` :
- format 900 × 680 (minimum 820 × 600), en-tête avec icône, titre et bouton
  **FERMER** ;
- palette sobre : ardoise au lieu du violet, accents discrets ;
- onglets **APPARENCE / MESSAGERIE / TRICHE / AIDE** ;
- chaque réglage est une carte lisible : titre, explication, contrôle à droite ;
- sections séparées (affichage, identité du club, brief, messages reçus) ;
- maillots présentés en boutons compacts ;
- messages expliqués sous chaque case à cocher (plus de textes écrasés) ;
- ascenseur vertical propre sur les onglets longs ;
- aide réécrite avec titres, listes et rappel des projets de clubs IA ;
- coups de pouce en grille, tons dorés atténués ;
- pied de page avec note d'enregistrement et boutons **ANNULER /
  ENREGISTRER**.

### VALIDATION
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Captures vérifiées en 1280 × 800 et 960 × 620.
- Sauvegarde saine : `code_backups/backup_*_known_good_logo_options/`.


---

## Annexe CU — Aide interactive complete

### CONTENU
Nouveau module `help_content.py` :
- **9 thèmes** : Démarrage, Direction sportive, Effectif, Tactiques & match,
  Entraînement & staff, Transferts, Finances & complexe, Compétitions,
  Interface & aide ;
- **26 sujets** détaillés couvrant tous les menus, écrans et actions :
  boucle de jeu, création/reprise de carrière, sauvegardes, board, messagerie,
  effectif, fiche joueur, contrats, tactiques, consignes, match en direct,
  entraînement, staff, formation, marché, négociation, prêts, clubs IA,
  finances, infrastructure, calendrier, compétitions, options, navigation,
  dépannage et glossaire.

Chaque article contient des listes d'actions, des conseils, des avertissements
et des liens vers les sujets liés.

### PANNEAU AIDE INTERACTIF
Nouveau `HelpPanel` dans `ui_components.py` :
- **sommaire par thème** dans une arborescence à gauche ;
- **recherche instantanée** multi-mots, insensible aux accents et à la casse
  (ex. « offre transfert », « salaire », « coupe ») ;
- compteur de résultats et message clair si aucun sujet ne correspond ;
- **navigation interne** : les liens « Voir aussi » ouvrent directement le
  sujet concerné, sans quitter la fenêtre ;
- bouton **TOUT** pour revenir au sommaire ;
- article d'accueil « boucle de jeu » ;
- rendu sobre : panneau sombre, sélection ardoise, conseils bleu-gris,
  avertissements ocre.

### INTEGRATION
- L'onglet **AIDE** des Options utilise désormais ce panneau complet à la place
  du texte statique.
- Le nouveau test `test_help_panel.py` vérifie le nombre de sujets, la
  recherche simple et multi-mots, le cas « aucun résultat », la navigation
  interne et l'intégration dans les Options.

### VALIDATION
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_help_panel/`.


---

## Annexe CV — Messagerie immersive et options enrichies

### THÈME CLAIR RETIRÉ
- Le thème « Clair » n'est plus proposé dans Options.
- Un ancien fichier d'options contenant `Clair` est automatiquement ramené
  sur « Nuit violette » au chargement.
- Les trois thèmes restants : Nuit violette, Vert futsal, Noir & or.

### OPTIONS DE MESSAGERIE
Nouvelles familles visibles / masquables :
- dossiers (transferts, contrats, prêts) ;
- rapports de scouting ;
- rapports de match ;
- vie du club et alertes ;
- bilans et transitions de saison ;
- informations système.

Nouvelle option de lecture :
- **Marquer comme lu à l'ouverture** (activée par défaut). Décochée, un message
  reste non lu jusqu'à action manuelle.
Les anciennes options restent : cadence du brief, anniversaires, performances,
blessures, staff, rappels d'offres, fins de contrat, presse.

### PAGE MESSAGERIE REFONDUE
- Hero « Centre de courrier » : messages, non lus, à traiter, dossiers.
- Barre de recherche + tri (récents, anciens, prioritaires) + historique.
- Pastilles de familles avec compteurs : Tout, Non lus, À traiter, Dossiers,
  Scouting, Matchs, Club, Saison, Presse, Système.
- Liste dessinée par un delegate dédié : carte, pastille de type, titre,
  aperçu, date, état (à traiter / attente / rapport / lu), liseré non-lu.
- Panneau de lecture enrichi : badge de type, état, titre, dates, tableau
  d'informations (joueur, club, montant, salaire, durée, projet), corps.
- Actions contextuelles : accepter, refuser, signer, voir le rapport ;
  les actions secondaires (contre-offre, fiche joueur, marquer non lu,
  supprimer) sont regroupées dans le menu **PLUS** pour éviter les boutons
  coupés.
- Marquage lu/non lu, suppression unitaire protégée pour les dossiers en
  attente, purge et « tout lu » conservés.
- Synchronisation des compteurs et des badges après chaque action.

### VALIDATION
- Nouveau `tests/test_messaging_ui.py` : compteurs, filtres, recherche, tri,
  détail, actions, marquer non lu, option de lecture, familles masquées,
  thème Clair retiré et repli des anciennes options.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_messaging/`.


---

## Annexe CW — Audit visuel 1360/1000 et corrections

### MÉTHODE
- Campagne de captures hors-ligne sur base temporaire : écran de démarrage,
  **14 pages** en 1360 × 900 et 1000 × 700, Options (4 onglets), fiche club IA
  et fiche joueur.
- Aucun avancement de saison, aucun soak : uniquement rendu, navigation,
  états vides et densité d'interface.
- Mesure des temps de bascule et des rafraîchissements lourds.

### GLITCHS REPÉRÉS ET CORRIGÉS
1. **Centre de match sans rencontre** : le clic ne faisait rien (retour
   silencieux) et laissait l'écran Tactiques. Un message explicite indique
   désormais l'absence de match et la date du prochain rendez-vous.
2. **Filtres du mercato** : la rangée recherche + 6 filtres débordait à droite
   en 1000 px (et frôlait la limite en 1360). Passage sur **deux rangées**
   (recherche + grille 3 × 2 de filtres).
3. **Régression attrapée pendant l'audit** : les listes « Atout recherché » et
   « Statistiques » du mercato avaient perdu leurs valeurs lors du passage en
   grille. Restaurées : le tableau affiche de nouveau les 20 premiers joueurs
   sur 848 candidats.
4. **Accès rapides du tableau de bord** : 6 tuiles sur une seule ligne étaient
   coupées en 1000 px. Passage en **3 × 2**, icônes vectorielles au lieu des
   emojis (plus de glyphes manquants).
5. **Hero du tableau de bord** : les 4 KPI et les 4 jauges se comprimaient en
   1000 px. Le hero passe sur **deux rangées** : accueil + jauges, puis KPI.
6. **Graphe financier plat** : une série constante dessinait un énorme bloc
   vert plein. Une série plate affiche maintenant une **ligne médiane discrète**
   et la valeur, sans aplatissement.
7. **Recherche globale** : ajout d'un **debounce de 130 ms** pour éviter une
   requête à chaque frappe ; limite de scan ramenée à 800 joueurs (60 affichés).

### OPTIMISATIONS
- Tableau de bord : grille d'accès rapides, moins de widgets étirés.
- Mercato : filtres sur deux lignes, largeurs souples, valeurs restaurées.
- Finance : rendu des séries plates sans géométrie aberrante.
- Recherche : debounce + taille d'échantillon réduite.
- Messagerie : rafraîchissement mesuré à ~6 ms, marché ~29 ms,
  `refresh_all` ~78 ms.
- Bascule des pages entre ~95 et ~180 ms hors recherche (première ouverture
  de la recherche ~280 ms, contre ~290 ms avant).

### VALIDATION
- Nouveau `tests/test_visual_glitches.py` : absence de match, 6 tuiles,
  mercato alimenté, filtres complets, graphe plat, rendu des 14 pages en
  1000 × 700, debounce de recherche.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_visual_audit/`.


---

## Annexe CX — Entraînement réaliste et page allégée

### PAGE
- Hero simplifié : titre, semaine, sélecteur de **modèle de semaine** et bouton
  d'enregistrement. Les actions passent sous le titre pour tenir en 1000 px.
- Bandeau de contexte : **préparateur**, **prochain match** (adversaire, date,
  J-…, domicile/extérieur), **charge de la semaine**, **forme et risque**.
- Panneau de réglages : intensité globale, focus collectif, récupération auto,
  avec l'aide sur une ligne pleine largeur.
- Les onglets **INDIVIDUEL** et **PROGRESSION** masquent le contexte et les
  réglages pour laisser toute la place aux tableaux.
- Palette d'ateliers plus sobre, sans emojis, lisible en 1000 px.
- Chaque jour est une **ligne** claire : jour, date, séance, description,
  intensité et état. Fini les sept colonnes étroites.

### PLANIFICATION PLUS RÉELLE
- Quatre modèles : **Semaine de match**, **Développement**, **Récupération**,
  **Bloc intensif**.
- Le modèle match se cale sur la date réelle du prochain match : charge en
  début de semaine, activation la veille, repos le jour du match, récupération
  après.
- La charge hebdomadaire tient compte de l'activité et de l'intensité
  (repos = 0, récupération = 0,3, séance = 1 à 3).
- Alertes si la charge dépasse 85 %, descend sous 30 % ou si une séance élevée
  est placée à moins de deux jours du match.
- La charge affichée se met à jour dès qu'un atelier ou une intensité change.
- Le préparateur, le centre de formation, le médical et le repos restent pris
  en compte par le moteur existant.

### TESTS
- Nouveau `tests/test_training_ui.py` : 7 jours, 7 ateliers, 4 modèles,
  application et charge, masquage du contexte sur les autres onglets,
  enregistrement de la semaine, modèles récupération/intensif.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training/`.


---

## Annexe CY — Calendrier mensuel d'entraînement

### LISIBILITÉ DE L'INTENSITÉ
- Les anciennes valeurs « Faible / Normale / Élevée » sont désormais affichées
  **Légère / Normale / Intense** (les valeurs moteur restent inchangées).
- Les états des jours sont explicites : **FAIT**, **À VENIR**, aucune séance.
- Plus de libellé tronqué du type « Fail / No » : combos élargis et libellés
  complets.

### CALENDRIER MENSUEL
- L'onglet **SEMAINE** est remplacé par **CALENDRIER**.
- Grille mensuelle 7 colonnes (lundi → dimanche), navigation
  **PRÉCÉDENT / AUJOURD'HUI / SUIVANT**.
- Chaque case affiche :
  - le numéro du jour ;
  - le **match** du jour (domicile/extérieur, championnat ou amical) ;
  - la séance planifiée et son intensité ;
  - l'état (fait / à venir / repos).
- Le jour courant et le jour sélectionné sont distingués visuellement.

### ÉDITION D'UN JOUR
- Clic sur une case : le panneau d'édition affiche la date, le match et la
  séance.
- Choix de l'atelier (Technique, Finition, Défense, Physique, Tactique,
  Récupération, Repos, Aucune) et de l'intensité.
- **APPLIQUER** prépare la modification, **VIDER** efface la séance.
- **ENREGISTRER** écrit les modifications en base (les séances terminées ne
  sont jamais écrasées).
- Les jours passés sont en lecture seule.

### MODÈLES DE SEMAINE
- Les modèles **Semaine de match / Développement / Récupération / Bloc
  intensif** s'appliquent à la semaine du jour sélectionné.
- Le modèle match cherche le match dans cette semaine et cale la charge :
  activation la veille, repos le jour du match, récupération après.
- La charge de la semaine et les alertes (match trop proche, charge trop haute
  ou trop basse) restent actives.

### TESTS
- `tests/test_training_ui.py` mis à jour : calendrier mensuel, édition d'un
  jour, enregistrement, modèles de semaine, navigation de mois, match visible
  dans une case.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_month/`.


---

## Annexe CZ — Calendrier d'entraînement lisible

### CORRECTIONS VISUELLES
- Cases plus aérées : jour en 10,5 pt, séance en 8,5 pt, match en 7,5 pt,
  intensité en pastille.
- Chaque séance a un **liseré coloré** selon l'atelier (technique, finition,
  défense, physique, tactique, récupération, repos).
- Les jours de match ont un fond et un liseré dorés, avec le badge
  **MATCH / AMICAL / TERMINÉ**.
- Le jour sélectionné et le jour courant sont clairement distincts.
- Les jours sans séance affichent simplement « — » au lieu de répéter
  « Repos » partout.
- Légende dans l'en-tête du calendrier (Match / Séance / Fait).
- Boutons de navigation compacts : **‹ / AUJOURD'HUI / ›**.
- Largeur maximale du calendrier pour éviter des cases géantes sur très grand
  écran.

### INTENSITÉ
- Libellés lisibles : **Légère / Normale / Intense**.
- Les cellules affichent « FAIT » pour une séance terminée, sinon l'intensité.

### VALIDATION
- `tests/test_training_ui.py` et `tests/test_visual_glitches.py` passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_calendar/`.


---

## Annexe DA — Finitions visuelles et personnalisation

### LECTURE DES MESSAGES
- Fond du lecteur harmonisé : bleu nuit, bordure discrète, sélection ardoise.
- Le message est présenté dans une **carte** avec en-tête, badge de type, état,
  dates, tableau d'informations et corps.
- Plus de grande zone noire brute derrière le texte.

### CENTRE DE FORMATION
- Le panneau verrouillé devient un vrai **projet de club** :
  - colonne « campus à construire » avec installations, recrutement, médical
    et promotion ;
  - colonne projet avec avantages, coût et bouton d'ouverture.
- Trois cartes de synthèse sous le panneau : promotion, progression des -18,
  niveau maximum.
- Feuille de route en quatre étapes : ouvrir, structurer, former, promouvoir.
- Mise en page compacte, sans grand vide, et palette sobre.

### EFFECTIF : COLONNES PERSONNALISABLES
- Toutes les colonnes du tableau sont en mode **Interactive** : chaque largeur
  peut être agrandie ou réduite à la souris.
- Les largeurs sont mémorisées dans `meta.roster_column_widths` et restaurées
  au prochain lancement / rafraîchissement.
- Le réglage de visibilité des colonnes existant est conservé.

### OPTIONS
- Fond des onglets explicitement transparent.
- Listes déroulantes et popups en fond sombre, y compris les items et l'état
  ouvert ; plus de zones blanches sur les onglets ou les menus.

### VALIDATION
- `test_visual_glitches.py` vérifie désormais que les colonnes de l'effectif
  sont interactives et que la largeur choisie survit à un rafraîchissement.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_finishes/`.


---

## Annexe DB — Calendrier : saison, amicaux et coupe

### CORRECTION DU VIDE
- La page Calendrier se rafraîchit désormais **à l'ouverture** (page 8) et à
  chaque **changement d'onglet**.
- Les listes de saison, d'amicaux et de coupe ne restent plus vides après un
  changement d'onglet ou un retour depuis une autre page.
- Ajout d'états vides explicites : « Aucun match dans ce filtre », « Aucun
  amical programmé », « Aucune rencontre de coupe ».

### ONGLET SAISON
- Double panneau liste / rapport conservé et élargi.
- Lecteur de rapport en fond sombre, plus de grande zone blanche.
- Filtre PROCHAINS / RÉSULTATS / TOUT et sélection automatique du prochain
  match ou du dernier rapport.

### ONGLET AMICAUX
- Programmeur d'amical en haut (date, niveau, adversaire, quota, suggestions).
- En dessous : **liste des amicaux à gauche** et **rapport à droite**.
- Plus de lecture empilée sous la liste : meilleure visibilité.
- Message clair quand aucun amical n'est programmé.

### ONGLET COUPE
- En-tête de parcours conservé.
- Liste des tours à gauche, rapport à droite.
- Fond sombre homogène pour les listes et le lecteur.
- État vide explicite quand la coupe n'a pas encore commencé.

### FINITIONS
- Listes du calendrier forcées en fond bleu nuit (viewport compris), plus de
  flash blanc sur les listes vides ou les onglets.
- Correction d'une règle CSS globale qui pouvait casser les fonds des listes
  et des menus.

### VALIDATION
- `test_visual_glitches.py` vérifie que la liste de saison est remplie à
  l'ouverture, après changement d'onglet, et que les onglets amicaux/coupe
  restent fonctionnels.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_calendar/`.


---

## Annexe DC — Check visuel global et sobriété

### AUDIT
- Captures de toutes les pages en **1360×900** et **1000×700**, plus Options,
  fiches club et joueur.
- Recherche des accents trop saturés, boutons néon, zones blanches et
  incohérences de fond.

### CORRECTIONS
- **Bouton CONTINUER** de la barre latérale : vert néon remplacé par un vert
  sauge sombre, texte clair.
- **Bouton REPRENDRE** de secours : même palette.
- **Pulsation MATCHDAY** : plus de halo vert fluo ; respiration discrète en
  sauge, bordure fine.
- **Graphes financiers** : vert/rouge vifs remplacés par sauge et rose poudré,
  courbe bleu-gris.
- **Classement / compétitions** :
  - zones promotion / relégation / champion adoucies ;
  - préfixes emoji remplacés par CHAMPION / MONTÉE / DESCENTE ;
  - liseré des clubs mélangé à une base sombre hors club du joueur.
- **Emblème du calendrier** : violet saturé remplacé par ardoise.
- **Titres de section** et badges : vert menthe atténué.
- **Barres d'attributs joueur** : dégradé vert adouci.
- **Options** : onglets et listes déroulantes sur fond sombre transparent,
  sans zones blanches.

### VALIDATION
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_sober_audit/`.


---

## Annexe DD — Centre de formation clarifié et calendrier sans popups

### CENTRE DE FORMATION
- Sous-titre plus explicite : « 1 à 3 jeunes par saison • installations,
  médical et staff ».
- Suppression du grand terrain générique qui n'avait aucun rapport avec un
  centre de formation.
- Nouveau tableau de bord du centre :
  - grande carte « NOTE DU CENTRE » avec quatre barres lisibles :
    centre de formation, pôle médical, préparateur, recruteur ;
  - prochaine génération affichée clairement ;
  - panneau d'actions à droite : installations, médical, staff, investissement ;
  - tableau des jeunes conservé en bas.
- Hauteur du bloc central maîtrisée : plus de grand vide vertical entre la
  synthèse et le tableau des jeunes.
- Panneau verrouillé conservé sous forme de projet de club (campus, avantages,
  coût, feuille de route).

### CALENDRIER / FENÊTRES
- Le champ de date des amicaux n'ouvre plus de calendrier natif intempestif :
  la saisie se fait au clavier ou via les dates libres suggérées.
- Objectif : éviter les petites fenêtres qui s'ouvrent et se ferment pendant
  le chargement de la page Calendrier.
- Les listes Saison / Amicaux / Coupe restent en fond sombre et se rafraîchissent
  à l'ouverture et au changement d'onglet.

### VALIDATION
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_academy_clean/`.


---

## Annexe DE — Centre de transfert lisible et centre de formation clarifié

### CENTRE DE TRANSFERT
- Le tableau passe de **12 à 16 colonnes** :
  État, N°, Joueur, Club, Poste, Âge, Nationalité, Niveau, Potentiel, Forme,
  Contrat, Valeur, **Ligue, Salaire, Scout, Moral**.
- Colonnes redimensionnables, largeurs compactes, en-têtes plus lisibles,
  lignes sans retour à la ligne et hauteur de ligne plus aérée.
- Le tableau occupe **toute la largeur** : le panneau de détail est masqué par
  défaut et s'ouvre avec le bouton **DÉTAIL / OFFRE**.
- Styles dédiés : fond bleu nuit, alternance de lignes, sélection ardoise,
  en-têtes sombres.
- Le panneau de négociation/scouting reste accessible en un clic ; il ne
  comprime plus le tableau.
- Filtres sur deux rangées, recherche pleine largeur, pagination conservée.

### CENTRE DE FORMATION
- Sous-titre explicite : « 1 à 3 jeunes par saison • installations, médical
  et staff ».
- Suppression du terrain générique sans rapport avec le centre.
- Vue débloquée : carte **NOTE DU CENTRE** avec quatre barres
  (centre, médical, préparateur, recruteur), prochaine génération, panneau
  d'actions à droite et tableau des jeunes.
- Vue verrouillée : projet de club (campus, avantages, coût, feuille de route)
  sans grand vide.
- Hauteur du bloc central limitée pour remonter le tableau des jeunes.

### CALENDRIER
- Le sélecteur de date des amicaux n'ouvre plus de calendrier natif
  intempestif : saisie clavier ou dates suggérées.
- Objectif : supprimer les petites fenêtres qui apparaissaient/disparaissaient
  au chargement.

### VALIDATION
- `test_visual_glitches.py` vérifie les 16 colonnes du mercato et le
  repli/dépli du panneau détail.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_transfer_academy/`.


---

## Annexe DF — Optimisation du match 2D

### RENDU
- **Cache du terrain** : lignes, zones, buts et fond sont dessinés une seule
  fois dans un QPixmap, puis simplement recopiés à chaque frame. Le terrain
  n'est plus reconstruit 30 fois par seconde.
- Le cache est invalidé uniquement au redimensionnement ou au changement de
  ratio d'écran.
- `WA_OpaquePaintEvent` + `WA_NoSystemBackground` : Qt ne repeint plus le fond
  du parent derrière le terrain.
- Les maillots restent mis en cache par taille (cache déjà existant).

### ANIMATION
- L'animation s'arrête automatiquement quand le terrain n'est plus visible.
- Elle ne démarre plus si le widget n'a jamais été affiché.
- `reset_teams` coupe le timer pour éviter qu'une ancienne rencontre continue
  à animer la nouvelle.
- La boucle conserve son plafond de vitesse et son arrêt automatique quand
  tout est stabilisé.

### NETTOYAGE
- Suppression d'un doublon de `_update_training_load_ui`.
- Correction d'une règle CSS globale qui contenait des `\n` littéraux et
  pouvait casser les fonds de listes/menus.
- Vérification `compileall` sur tout le projet.

### VALIDATION
- `test_match_pitch2d.py` et `test_motion_step.py` passent.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_match_perf/`.


---

## Annexe DG — Bandeau d'identité unique sur toutes les pages

### PRINCIPE
- Un seul en-tête par page, commun à toutes les pages principales :
  icône vectorielle dans un médaillon, titre, sous-titre, fond bleu nuit
  dégradé, liseré ardoise et coins arrondis.
- Style repris du bloc « Personnel du club » : c'est désormais l'identité
  visuelle du jeu.
- Le sous-titre peut être dynamique (nombre de joueurs, résumé du courrier,
  masse salariale du staff) sans ajouter un second bandeau.

### DOUBLONS SUPPRIMÉS
- Direction sportive : titre interne « DIRECTION SPORTIVE » retiré.
- Effectif : bandeau « ÉQUIPE PREMIÈRE » retiré, son résumé passe en
  sous-titre de page.
- Entraînement : titre interne « PLAN D'ENTRAÎNEMENT » retiré, les actions
  restent dans une barre compacte.
- Infrastructure : emblème et titre « LE COMPLEXE DU CLUB » retirés, les
  jauges restent.
- Messagerie : titre « CENTRE DE COURRIER » retiré, le bandeau ne garde que
  la synthèse (non lus, à traiter, dossiers).
- Transferts : emblème, « CENTRE DE RECRUTEMENT » et son sous-titre retirés ;
  la fenêtre de mercato et le budget restent.
- Calendrier : bandeau « SAISON EN DIRECT » retiré ; le classement devient le
  sous-titre et le bouton « RAPPORT RÉCENT » rejoint la ligne des KPI.
- Finances : titre « CENTRE DE CONTRÔLE FINANCIER » retiré, l'équilibre et le
  solde restent.
- Personnel du club : le grand bloc interne devient le bandeau commun, avec
  la masse salariale à droite.
- Centre de formation : « ÉTAT DU CENTRE DE FORMATION » retiré, la note et la
  jauge restent. Le composant « Centre de formation » de la note est renommé
  « Installations » pour rester lisible.
- Compétitions : titre « COMPÉTITION • TABLEAU OFFICIEL » retiré, le
  sélecteur de division reste dans une barre compacte.

### FINITIONS
- Liserés latéraux résiduels retirés des bandeaux secondaires.
- Un seul ajout du conteneur du centre de formation (doublon de layout).
- Bouton « RAPPORT RÉCENT » dimensionné pour rester lisible en 1000 px.

### VALIDATION
- `test_visual_glitches.py` vérifie désormais, sur les 14 pages :
  présence du bandeau `PageHero`, titre attendu, et absence de tout autre
  libellé identique (pas de titre en double).
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_page_headers/`.


---

## Annexe DH — Aide des options : rendu visuel soigné

### EN-TÊTE
- Nouveau bandeau « CENTRE D'AIDE » : pastille « ? » dessinée en vectoriel,
  titre, sous-titre court et champ de recherche intégré.
- Loupe dessinée en vectoriel (aucune dépendance à une police d'icônes).
- Champ de recherche plus haut, bordure accentuée au focus, bouton d'effacement.

### SOMMAIRE
- Les thèmes portent une **puce de couleur discrète** et une ligne plus aérée.
- Un seul thème est déplié : celui du sujet consulté (ou tous les résultats
  pendant une recherche).
- Clic sur un thème : ouverture/fermeture. La sélection utilise une palette
  ardoise, plus le bleu système.
- Compteur de sujets compact dans l'en-tête du sommaire.
- Bouton « REVENIR AU SOMMAIRE » en bas du panneau, plus lisible que l'ancien
  bouton « TOUT ».

### ARTICLE
- Marges internes de lecture (18 px), interlignage plus généreux.
- Titres, sous-titres, listes, liens et encadrés `tip`/`warn` retravaillés.
- Eyebrow « AIDE • THÈME » conservé, plus lisible.
- État vide centré : grand « ? » discret, message clair et suggestions de
  mots-clés.

### INTÉGRATION
- Marges du panneau pour éviter le double cadre avec l'onglet des options.
- Le panneau reste autonome (aucune dépendance à app.py).
- Compatible avec la recherche instantanée, la navigation par liens et
  l'onglet AIDE des options.

### VALIDATION
- `test_help_panel.py` vérifie le bandeau, la loupe, les puces de thème et
  l'eyebrow de l'article.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_help_ui/`.


---

## Annexe DI — Messagerie : vraie boîte mail du club

### IDENTITÉ
- Le club possède une **fausse adresse** : `direction@<nom-du-club>.fm`,
  affichée dans le bandeau de page, dans le compte du rail et dans chaque
  message (« à … »).
- Chaque message a un **expéditeur crédible** : club acheteur, cellule de
  recrutement, staff technique, président, staff médical, ligue, presse,
  système, avec adresse fictive et initiales.

### TROIS COLONNES
- **Rail des dossiers** à gauche : compte du club, compteurs (non lus,
  à traiter, dossiers), puis sections « Courrier » et « Dossiers ».
  - Boîte de réception, Non lus, À traiter ;
  - Dossiers, Scouting, Matchs, Club & alertes, Saison, Presse, Système ;
  - Historique et Purger en bas.
- **Liste au centre** : recherche + tri, titre du dossier et compteur,
  lignes type e-mail (avatar d'initiales, expéditeur, objet, aperçu, date,
  point d'état, liseré non-lu).
- **Lecture à droite** : en-tête expéditeur/adresse/date/état, objet,
  tableau de faits, corps du message et **signature** en pied.

### RESPONSIVE
- Grand écran : rail visible.
- Fenêtre étroite (moins de 1180 px) : le rail disparaît, un **sélecteur de
  dossier** prend sa place et le tri devient un bouton-menu compact.
- Plus de barre de défilement horizontale dans la liste.

### CONSERVÉ
- Filtres par famille, recherche instantanée, tri (récent / ancien /
  prioritaire), marquage lu/non lu, actions contextuelles (accepter,
  refuser, contre-offre, fiche joueur, supprimer), historique et purge.
- Les options de messagerie (familles, lecture) restent inchangées.

### VALIDATION
- `test_messaging_ui.py` vérifie l'adresse du club, les compteurs de
  dossiers, les expéditeurs, le rail, le mode étroit et le sélecteur.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_mail_client/`.


---

## Annexe DJ — Classement : couronne de champion honnête

### RÈGLE
- Le mot « CHAMPION » n'est plus écrit devant le premier : une **couronne
  vectorielle** le remplace, et seulement quand le titre est réellement acquis.
- Titre acquis si :
  - la saison est terminée (plus aucun match à jouer), ou
  - le premier ne peut plus être rejoint : pour chaque poursuivant,
    `points + 3 × matchs restants < points du leader`.
- En cours de saison, le premier reste dans la zone de promotion (ou neutre
  en division 1) sans couronne.

### AFFICHAGE
- Couronne dessinée en vectoriel (aucune dépendance à une police d'icônes),
  placée devant le nom du club, avec l'infobulle « Champion — titre acquis ».
- Légende revue : couronne + CHAMPION, flèche haut + PROMOTION, flèche bas +
  RELÉGATION, toutes dessinées en vectoriel.

### CODE
- Nouvelle méthode `_champion_is_clinched(standings, remaining, remaining_known)`,
  testable et réutilisable.
- Les matchs restants sont comptés depuis les fixtures de championnat non
  jouées de la division affichée.

### VALIDATION
- `test_visual_glitches.py` vérifie : pas de couronne tant que le titre n'est
  pas acquis, couronne présente ensuite, et aucun texte « CHAMPION » dans la
  ligne du club.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_champion_crown/`.


---

## Annexe DK — Calendrier, centre de formation et direction sportive

### CALENDRIER — FENÊTRES FANTÔMES
- Cause : les cartes de match étaient détachées de leur liste
  (`setParent(None)`) avant d'être supprimées ; Qt les affichait alors comme
  de vraies fenêtres top-level (icône Python) le temps d'une frame.
- Correction : les widgets d'items sont **masqués**, retirés de la liste puis
  détachés avant `deleteLater` ; ils sont aussi reparentés à la vue **avant**
  d'être ajoutés.
- Résultat : plus aucune fenêtre ne s'ouvre/se ferme en parcourant le
  calendrier, le classement ou les autres listes à cartes.

### CENTRE DE FORMATION
- Vue verrouillée : le suivi des jeunes reste affiché et remplit le bas de
  page ; plus de grand vide.
- Le panneau projet ne déborde plus à 1000 px : coût et bouton tiennent dans
  la largeur, le titre ne chevauche plus l'icône.
- Vue ouverte : les leviers sont plus compacts (libellés courts, boutons
  réduits) et le corps a une hauteur stable ; le suivi des jeunes ne passe
  plus sous les panneaux.
- La page défile proprement au lieu de comprimer/chevauchement les cartes.

### DIRECTION SPORTIVE
- Le bloc dirigeants / supporters / moral / réputation passe sur **une seule
  ligne**, sous un libellé « CLIMAT DU CLUB ».
- Le texte d'accueil occupe la ligne au-dessus ; les quatre jauges prennent
  toute la largeur disponible.
- Plus de grand vide à gauche ; les cartes Budget / Points / Bilan / Effectif
  restent juste en dessous.

### MISE EN PAGE GÉNÉRALE
- La hauteur de la zone défilante tient compte du `sizeHint` de la page
  courante : les panneaux ne sont plus écrasés quand des libellés passent à
  la ligne.

### VALIDATION
- Contrôle des fenêtres top-level sur 11 pages : **0 fenêtre fantôme**.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_calendar_academy_dashboard/`.


---

## Annexe DL — Entraînement : calendrier sur 2 semaines

### AFFICHAGE
- Le calendrier mensuel (4 à 5 lignes de petites cases) est remplacé par
  **2 semaines = 14 jours**, sur 2 lignes de 7.
- Les cases s'étirent pour remplir le panneau : jours plus grands, séances et
  matchs plus lisibles.
- Libellé d'en-tête : « 2 SEMAINES • 29 JUIN → 12 JUIL. 2026 ».
- Une case sans séance affiche « Aucune séance » au lieu d'un simple tiret.

### NAVIGATION
- Précédent / Suivant déplacent la fenêtre de **14 jours**.
- « AUJOURD'HUI » revient à la semaine en cours (lundi → dimanche).
- Les données (matchs, séances, modifications en attente) sont chargées sur
  exactement la fenêtre affichée.

### COMPACITÉ
- Le bandeau du haut tient sur une seule ligne : libellé + modèle + appliquer +
  enregistrer.
- À 1360 × 900, les 2 semaines et l'éditeur du jour sont visibles sans
  défilement.

### VALIDATION
- `test_training_ui.py` vérifie 14 cases, la navigation de 14 jours, le retour
  à aujourd'hui, l'édition et l'enregistrement d'une séance.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_fortnight/`.


---

## Annexe DM — Infrastructure : intérieur et extérieur retravaillés

### PANNEAU LATÉRAL COMMUN
- Nouveau bloc à droite du stade, visible en INTÉRIEUR comme en EXTÉRIEUR :
  - « TRAVAUX EN COURS » : places occupées, une carte par chantier avec
    libellé, jours restants, barre de progression et avancement ;
  - « SERVICES DU STADE » : Loges VIP, Bar, Boutique avec statut
    OUVERT / À CONSTRUIRE ;
  - dernier chantier livré en pied de panneau.
- Fenêtre étroite (< 1180 px) : le panneau se masque pour laisser toute la
  largeur au stade ; les travaux restent dans l'onglet Gestion.

### INTÉRIEUR
- Les chantiers ne s'affichent plus avec une grande barre au-dessus du terrain :
  seul un contour doré discret reste, le détail vit dans le panneau latéral.
- Loge VIP redessinée : bloc doré avec auvent, sièges et pastille « VIP »,
  intégré à la tribune latérale.

### EXTÉRIEUR
- Suppression de la grue dessinée et de la pastille chantier flottante.
- Contour de chantier plus fin, vue plus sobre et plus aérée.
- Le plan du complexe profite de la largeur libérée.

### VALIDATION
- `test_infra_save_ui.py` vérifie le panneau latéral, les cartes de chantier
  et les statuts VIP / bar / boutique.
- Toutes les suites courtes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_facility_visual/`.


---

## Annexe DN — Relecture de code et corrections

### BUG RÉEL TROUVÉ ET CORRIGÉ
- **Entraînement** : en déplaçant le libellé de quinzaine dans le calendrier,
  le calcul de `week_rows`/`planned` avait disparu alors que le bloc KPI
  l'utilisait encore. L'erreur était avalée par le `except` et n'apparaissait
  que dans le journal. Calcul restauré ; le KPI de charge est de nouveau rempli.
- Ajout d'une assertion de test sur `training_kpi_load` pour empêcher ce type
  de régression silencieuse.

### INCOHÉRENCES NETTOYÉES
- Entraînement : `TrainingMonthCalendar` → `TrainingFortnightCalendar`,
  `_training_month_data` → `_training_window_data`,
  `_training_month_move` → `_training_window_move`.
  Suppression des attributs année/mois devenus inutiles.
- Le libellé du haut suit maintenant la navigation de quinzaine (il restait
  figé auparavant).
- Messagerie en mode étroit : « Historique » et « Purger » redeviennent
  accessibles via un menu d'actions compact (le rail étant masqué).
- Menu de la messagerie : connexions protégées contre l'argument booléen de
  `QAction.triggered`.
- En-tête Centre de formation : icône dédiée (chapeau) au lieu du bâtiment
  partagé avec Infrastructure.

### VÉRIFICATIONS
- `compileall` sur tout le projet : OK.
- Aucun doublon de définition de fonction/classe détecté (AST).
- Aucune référence aux anciens noms supprimés (`roster_title`,
  `squad_header`, `market_title`, `training_calendar_month`, etc.).
- Smoke test complet : 14 pages, onglets Infrastructure, calendrier
  d'entraînement, dossiers/recherche/tri de la messagerie, onglets
  Compétitions, Options/Aide, rendu en 1360 et 1000 px.
- Journal applicatif réel : **0 octet**, aucune exception avalée.
- Toutes les suites courtes passent.
- Sauvegarde saine : `code_backups/backup_*_known_good_code_review/`.


---

## Annexe DO — Direction sportive allégée

### SUPPRIMÉ
- Les **raccourcis rapides** vers Effectif, Transferts, Centre de formation,
  Finances, Messagerie et Centre de match.
- Le **centre de notifications** (panneau, résumé et rafraîchissement dédié).
- Le code mort associé (`quick_tile`, `_quick_buttons`,
  `refresh_notification_center`).

### CLIMAT DU CLUB
- Les quatre jauges sont regroupées dans un **panneau arrondi** avec un
  dégradé sombre, un liseré et un sous-titre explicite.
- Chaque jauge devient une **carte arrondie** avec une couleur d'accent
  propre : dirigeants (sauge), supporters (bleu), moral (ambre), réputation
  (violet).
- Barres plus épaisses, coins arrondis, meilleure respiration.

### VALIDATION
- `test_visual_glitches.py` vérifie la disparition des raccourcis et du centre
  de notifications, et la présence du panneau Climat.
- Smoke test complet : 0 exception, journal applicatif réel à 0 octet.
- Toutes les suites courtes passent.
- Sauvegarde saine : `code_backups/backup_*_known_good_dashboard_clean/`.


---

## Annexe DP — Messagerie : fond de message nettoyé

### CAUSE
- Le séparateur avant le corps du message était un `<div>` avec
  `height:1px;background:#22344c`. Le moteur de texte de Qt ignore `height`
  sur un bloc vide et peignait ce fond sur une zone bien plus haute,
  donnant l'impression que le paragraphe était sélectionné.

### CORRECTION
- Le bloc est remplacé par un filet `<hr>` fin. Le corps du message repose
  désormais sur le fond normal de la zone de lecture.
- Aucun autre changement de la messagerie.

### VALIDATION
- Contrôle pixel : le fond derrière le corps est `#0c1622` comme le panneau.
- `test_messagerie.py`, `test_messaging_ui.py`, `test_visual_glitches.py`
  et le smoke complet passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_mail_body/`.


---

## Annexe DQ — Tactiques : terrain à la verticale

### TERRAIN
- Le terrain passe en **portrait 1:2** (environ 230 × 460 px à 1360).
- Buts en haut et en bas, ligne médiane horizontale, surface et points de
  penalty adaptés à l'orientation.
- Attaque vers le haut, défense vers le bas : le libellé du bandeau suit
  (« ATTAQUE ▲ • DÉFENSE ▼ »).
- Les tuiles de joueurs sont repositionnées sur trois colonnes et cinq lignes
  de profondeur, sans chevauchement.

### BANC ET AGENCEMENT
- Le panneau du terrain est limité en largeur ; le **banc récupère l'espace**
  (environ 620 px à 1360 contre 330 px pour le terrain).
- Les lignes du banc sont plus larges et plus lisibles ; recherche, tri et
  aperçu respirent.
- Suppression du libellé redondant « GLISSER-DÉPOSER » dans l'en-tête du
  terrain.
- Le splitter est recalculé à l'ouverture et au redimensionnement pour
  conserver ce rapport terrain/banc.

### VALIDATION
- `test_visual_glitches.py` vérifie le terrain vertical et un banc plus large
  que le terrain.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactics_vertical/`.


---

## Annexe DR — Entraînement : aujourd'hui, cartes et progression visuelle

### CALENDRIER
- La fenêtre de 2 semaines démarre désormais à la **date du jour en jeu**,
  plus au lundi de la semaine : plus de séances passées affichées.
- Les en-têtes de jours sont dynamiques (ils suivent la date de départ).
- « Précédent » est désactivé quand la fenêtre commence aujourd'hui ;
  la navigation reste par quinzaine.
- La date sélectionnée est ramenée à aujourd'hui si elle était dans le passé.

### INDIVIDUEL
- Le tableau est remplacé par des **cartes joueur** :
  avatar, nom, poste, âge, niveau, potentiel, focus individuel, barre de forme,
  progression sur 30 jours et bouton FICHE.
- Cartes sur **2 colonnes** en grand écran, **1 colonne** en fenêtre étroite,
  avec réagencement au redimensionnement.

### PROGRESSION
- Le tableau est remplacé par des **cartes de progression** :
  avatar, nom, poste/âge/niveau, total de points gagnés et cinq barres
  d'attributs (TEC, PAS, FIN, DEF, ENDU) avec valeur actuelle et delta 30 jours.
- Les KPI (points gagnés, joueurs en progression, meilleure montée) restent.
- Même logique de colonnes que l'individuel et accès direct à la fiche joueur.

### VALIDATION
- `test_training_ui.py` vérifie la première date du calendrier >= aujourd'hui,
  le retour à aujourd'hui, et la présence des cartes dans les deux onglets.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_cards/`.


---

## Annexe DS — Infrastructure : VIP, travaux et extérieur

### VIP INTÉRIEUR
- La loge VIP ne couvre plus une grande partie de la tribune : petite plaque
  dorée compacte (environ 18 % de la hauteur de la tribune), liseré et texte
  « VIP » réduits.
- Les sièges et la grande pastille qui débordaient dans la zone de texte sont
  supprimés.

### TRAVAUX EN COURS
- Les cartes répétées (« Tribunes niv 2 • J-0 • 0 % • 0/5 ») venaient
  d'anciennes cartes non détruites immédiatement lors du rafraîchissement,
  pas des emplacements libres.
- Les anciennes cartes sont désormais **masquées et détachées** avant
  suppression, et les projets sont **dédoublonnés par identifiant**.
- Le panneau affiche donc une seule carte par chantier réel.
- Test ajouté : deux rafraîchissements successifs ne doivent pas empiler les
  cartes.

### EXTÉRIEUR
- Suppression de **tous** les effets de chantier sur la vue 2D : contour
  pointillé, grue, échafaudage et barre de progression.
- Le plan du complexe reste propre ; les travaux sont uniquement listés dans
  le panneau latéral.

### VALIDATION
- `test_infra_save_ui.py` vérifie le panneau latéral et l'absence d'empilement.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_facility_clean/`.


---

## Annexe DT — Centre de formation : tableau de bord campus

### NOUVELLE STRUCTURE
- **Bandeau campus** en haut : note du centre sur 100 avec jauge, statut,
  prochaine génération et bouton d'ouverture quand le campus est fermé.
- **Trois colonnes** en dessous :
  1. **Moyens du centre** : installations, pôle médical, préparateur,
     recruteur (barres + valeurs) puis les leviers d'action.
  2. **Projet du campus** : statut, carte « campus à construire » quand il est
     fermé, puis feuille de route en quatre étapes.
  3. **Jeunes au club** : tableau des moins de 18 ans, avec état vide explicite.
- **Promotions** en bas, pleine largeur, uniquement quand il y en a.

### RESPONSIVE
- 3 colonnes en grand écran (≥ 1180 px).
- 2 colonnes en fenêtre moyenne : Moyens + Projet, puis Jeunes en pleine largeur.
- 1 colonne en fenêtre étroite.
- Réagencement automatique à l'ouverture et au redimensionnement.

### ÉTATS
- Campus fermé : le bandeau et les trois colonnes restent visibles ; la carte
  projet, les avantages et le bouton d'ouverture apparaissent dans la colonne
  centrale.
- Campus ouvert : la carte projet disparaît, la feuille de route et les moyens
  restent ; le bouton d'ouverture est masqué.
- Aucun jeune : message d'attente à la place du tableau vide.

### VALIDATION
- `test_academy_facility.py` et `test_new_features.py` adaptés à la nouvelle
  visibilité (bandeau toujours visible, contenu projet masqué à l'ouverture).
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_academy_dashboard/`.


---

## Annexe DU — Transferts : offres envoyées / reçues en cartes

### OBJECTIF
Remplacer les tableaux denses de l'onglet OFFRES par deux colonnes de cartes
lisibles, avec les actions directement sur chaque dossier.

### STRUCTURE
- **Bandeau compact** : budget transferts, prochaine échéance et option
  « afficher les dossiers clos ». Plus de second grand en-tête.
- **Deux colonnes** :
  1. **NOS DÉMARCHES** : achats envoyés, puis contrats internes séparés par un
     intertitre « CONTRATS INTERNES ».
  2. **OFFRES REÇUES** : offres des clubs sur notre effectif.
- Chaque **carte** affiche : avatar, joueur, club, statut coloré, offre,
  salaire, durée, échéance, puis les actions utiles.
- Actions inline : **OUVRIR**, **CONTRE**, **REFUSER**, **ACCEPTER** selon
  l'état du dossier.
- Titres de colonnes enrichis des compteurs actifs.

### ÉTATS VIDES
- Aucun achat ni contrat : message d'attente + bouton **EXPLORER LE MARCHÉ**.
- Aucune offre reçue : message d'attente explicite.
- Les états vides sont conservés et réutilisés (pas de référence morte).

### RESPONSIVE
- Deux colonnes au-delà de 1180 px.
- Une colonne en dessous : « Nos démarches » puis « Offres reçues ».
- Barres de défilement discrètes, listes défilantes indépendantes.

### COMPATIBILITÉ
- Les anciens tableaux (`offers_out_table`, `offers_contract_table`,
  `offers_in_table`) restent remplis mais invisibles : sélection, ouverture
  et rafraîchissement continuent de fonctionner.
- Les anciens labels vides et boutons historiques restent présents et masqués.

### VALIDATION
- Nouveau test court `tests/test_offers_cards.py` : cartes, actions inline,
  refus depuis une carte, refresh répétés, bascule 2 → 1 colonne.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_offers_cards/`.


---

## Annexe DV — Direction sportive : bandeau compact

### OBJECTIF
Faire tenir toute la page Direction sportive dans la fenêtre, sans défilement,
en réduisant le bandeau d'accueil et la carte « Prochain match ».

### BANDEAU D'ACCUEIL
- Le message de bienvenue est intégré à la ligne « CLIMAT DU CLUB ».
- Les quatre jauges (dirigeants, supporters, moral, réputation) restent sur
  une seule rangée.
- Les quatre statistiques passent en cartes compactes de 54 px :
  intitulé, valeur et sous-titre resserrés.
- Le sous-titre du budget affiche un flux court : « Flux : +1,25 M€ / -980 k€ ».

### OBJECTIFS DU BOARD
- Une seule ligne : titre, trois pastilles courtes et score de confiance.
- Libellés raccourcis et compressibles, avec info-bulle pour le détail.
- Plus de largeur minimale excessive : la page ne déborde plus horizontalement.

### PROCHAIN MATCH
- Carte ramenée à 160 px maximum (au lieu de 220).
- Écussons 36 px, nom du match en 10,5 pt, textes et marges resserrés.
- Le panneau « Actualités » suit la même hauteur.

### HÉRITAGE ET RECORDS
- Records réorganisés en 3 colonnes × 2 lignes.
- Palmarès, compteur de titres et marges compactés.
- Panneaux limités à 200 px.

### JOUEURS EN VUE
- Bandeau ramené à 112 px, tuiles plus denses.

### VALIDATION
- Nouveau test court `tests/test_dashboard_fit.py` : à 1360×900, la page tient
  exactement dans la pile, sans défilement vertical ni horizontal.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_dashboard_fit/`.


---

## Annexe DW — Tactiques : terrain horizontal large et banc enrichi

### PROBLÈME
Le terrain vertical était étroit, les tuiles affichaient des noms tronqués et des
initiales, et le banc laissait un grand vide à droite de la page.

### TERRAIN
- Retour à un **terrain horizontal 2:1**, orienté défense à gauche / attaque à droite.
- Le panneau du terrain occupe désormais ~68 % de la largeur disponible.
- Tuiles joueurs agrandies (jusqu'à 208 px de large) avec :
  poste, nom, note /20, forme et **TEC · FIN · DÉF**.
- Le splitter remplit toute la largeur : plus de colonne vide à droite.
- Poignée de séparation de 10 px entre terrain et banc.

### BANC
- Cartes de joueur agrandies à **76 px**.
- Trois lignes d'informations :
  1. nom et numéro,
  2. poste, âge, contrat,
  3. **TEC · PAS · FIN · DÉF · END · MOR**.
- Pastille de note et forme conservées à droite.
- L'aperçu du joueur sélectionné affiche les mêmes statistiques + le salaire.

### RESPONSIVE
- Fenêtre large : terrain à gauche, banc à droite.
- Fenêtre étroite (< 1080 px de contenu) : terrain au-dessus, banc en dessous,
  terrain toujours horizontal et lisible.

### VALIDATION
- Nouveau test `tests/test_tactics_layout.py` : largeur du splitter, terrain
  horizontal ≥ 900 px, tuiles ≥ 150 px, statistiques sur le terrain, six
  statistiques sur le banc, bascule responsive.
- `test_visual_glitches.py` adapté au terrain horizontal.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactics_wide/`.


---

## Annexe DX — Match 2D : affichage restauré

### CAUSE
Le cache du terrain 2D (`Pitch2DWidget._paint_court`) crée un `QPixmap`, mais
`QPixmap` n'était plus importé dans `match_pitch2d.py`. Chaque `paintEvent`
levait donc un `NameError`, avalé par le `try/except` défensif : le terrain
restait noir, sans joueurs ni ballon.

### CORRECTIF
- Import de `QPixmap` ajouté à `match_pitch2d.py`.
- Le cache du terrain se remplit de nouveau : lignes, zones, buts, joueurs,
  ballon et animations réapparaissent.

### NON-RÉGRESSION
- Nouveau test `tests/test_pitch_render.py` : rend le terrain hors écran et
  vérifie que les pixels du court sont verts (et non le fond noir).
- Sauvegardes des captures de match : `matchday_2d_prematch.png`,
  `matchday_2d_live.png`, `matchday_2d_fulltime.png`.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_match2d_fix/`.


---

## Annexe DY — Plafond de masse salariale élargi

### OBJECTIF
Le plafond était trop bas (environ 109 000 €/mois en Ligue 1) et ne tenait
compte que de la division, de la réputation et du signe du budget.

### NOUVELLE FORMULE
Le plafond mensuel combine désormais :
- **90 % des revenus mensuels estimés** (billetterie, TV, sponsors, installations),
- **2,5 % du budget disponible** par mois (matelas de trésorerie),
- **l'ambition du club** liée à sa division (2 % de la base de division),
- le tout ajusté par un **facteur de réputation** de 0,95 à 1,20.

Un plancher historique par division est conservé. Un budget négatif applique
une pénalité de 12 %.

### ORDRES DE GRANDEUR (club frais, difficulté normale)
- Ligue 1 : ~302 000 €/mois (au lieu de ~95 000 €)
- Ligue 2 : ~196 000 €/mois
- Ligue 3 : ~130 000 €/mois
- Ligue 4 : ~84 000 €/mois
- Ligue 5 : ~51 000 €/mois
- Ligue 6 : ~29 000 €/mois

### TRANSPARENCE
- `wage_budget.wage_cap_details()` expose les revenus, le budget, la
  réputation, le facteur et les composantes du calcul.
- L'infobulle du libellé « PLAFOND MASSE SALARIALE » détaille ces facteurs.

### VALIDATION
- `tests/test_wage_budget.py` vérifie que le plafond augmente avec le budget
  puis avec la réputation, et que le détail est cohérent.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_wage_cap/`.


---

## Annexe DZ — Entraînement : affichage simplifié et modèles automatiques

### APPLICATION DU MODÈLE
- « APPLIQUER LE MODÈLE » couvre désormais **les 2 semaines visibles**, même si
  le jour sélectionné n'est pas un lundi.
- Chaque jour reçoit la séance correspondant à sa semaine et au match de cette
  semaine.
- Le plan est **enregistré automatiquement** : plus besoin d'un second clic sur
  ENREGISTRER. Les jours passés et les séances déjà terminées sont préservés.

### AFFICHAGE SIMPLIFIÉ
- Bandeau d'accueil avec une phrase claire sur l'application automatique.
- Cartes de contexte (préparateur, match, charge, forme/risque) resserrées.
- Réglages généraux compactés, texte d'aide sur une ligne.
- Éditeur de séance avec libellés **SÉANCE** et **INTENSITÉ**, bouton
  « PROGRAMMER CE JOUR ».

### INDIVIDUEL
- Ligne de synthèse : nombre de joueurs, focus manuels et automatiques.
- Badge **AUTO / FOCUS** sur chaque joueur.
- Cartes aérées : nom, poste, âge, niveau /20, potentiel /20, focus et forme.

### PROGRESSION
- Fini les cinq micro-barres : chaque joueur affiche deux barres lisibles,
  **NIVEAU /20** et **POTENTIEL /20**.
- Gain des 30 derniers jours mis en avant à droite.
- Le détail des attributs (TEC, PAS, FIN, DÉF, END) reste disponible en
  infobulle.
- La **charge de la semaine** est désormais notée **sur 20** (plus de %).

### VALIDATION
- `tests/test_training_ui.py` vérifie l'application sur la quinzaine, sans
  sélection d'un lundi, l'enregistrement automatique et l'affichage /20.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_simple/`.


---

## Annexe EA — Infrastructure : onglet GESTION compact

### OBJECTIF
Réduire les blocs de l'onglet GESTION pour que les chantiers tiennent dans la
page sans défilement sur grand écran.

### CARTES DE CHANTIER
- Hauteur ramenée à ~68 px (au lieu de ~100).
- Icône 36 px, textes resserrés, bouton compact 118 × 30.
- Description et effet sur une seule ligne, avec le texte complet en infobulle.
- Les huit pastilles de niveau sont supprimées : la pastille **NIV. x / 8**
  suffit et reste lisible.
- Statut (coût, durée, livraison) sur une ligne.

### MISE EN PAGE
- **3 colonnes** dès 1100 px de large : 6 bâtiments sur 2 rangées, services et
  revenus hors match sur une rangée chacun.
- **2 colonnes** entre 760 et 1100 px, **1 colonne** en dessous.
- Réorganisation automatique au redimensionnement (`_reflow_facility_grids`).
- Bandeau de gestion, ligne d'explication et en-têtes de section compactés.

### RÉSULTAT
- À 1560 px et 1920 px : **aucune barre de défilement** dans GESTION.
- À 1360 px : passage en 2 colonnes, cartes lisibles ; un léger défilement
  reste possible sur les fenêtres étroites.

### VALIDATION
- Nouveau test `tests/test_facility_gestion_fit.py` : absence de défilement à
  1560 px, 3 colonnes, cartes ≤ 80 px, bascule en 2 colonnes à 1360 px.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_infra_compact/`.


---

## Annexe EB — Centre de formation : vie du campus et recrutement de jeunes

### JOURNÉE DE DÉTECTION
- Coût : **12 000 €**, une fois tous les **14 jours**.
- Génère **3 à 5 prospects** de 15 à 17 ans, présentés dans un dialogue.
- Chaque prospect peut être **signé** (il rejoint le club et le centre) ou
  **écarté**.
- La qualité dépend de la note du centre, du recruteur, du partenariat local
  et du partenariat étranger.

### PROJETS DE CAMPUS
- **École de football** : 3 niveaux (45 k / 90 k / 160 k €), +5 % de
  progression des jeunes par niveau.
- **Partenariat clubs locaux** : 3 niveaux (30 k / 70 k / 120 k €),
  +2 détection et +3 % de progression par niveau.
- **Partenariat étranger** : 3 niveaux (90 k / 180 k / 300 k €),
  +4 détection, +3 % de progression et prospects étrangers avec potentiel
  renforcé.
- Les niveaux sont accessibles depuis la page Centre de formation via
  **TOUTES LES OPTIONS**.

### ÉDUCATEURS SPÉCIFIQUES
- **Éducateur technique** : +4 % technique et passe par niveau.
- **Éducateur mental** : +3 % progression et meilleur moral.
- **Éducateur physique** : +4 % physique et défense par niveau.
- Trois niveaux chacun, coûts progressifs.

### RECRUTEMENT DES MOINS DE 18 ANS
- Les prospects signés arrivent avec un contrat de 3 ans, un salaire de jeune,
  une date de naissance et un historique « Formation — recruté au centre ».
- Ils apparaissent immédiatement dans **JEUNES AU CLUB** et profitent des
  bonus du campus.

### NOTE DU CENTRE
- Les projets ajoutent jusqu'à **+14 points** à la note du centre.
- La formule affichée dans MOYENS DU CENTRE inclut désormais « projets +X ».

### VALIDATION
- Nouveau test `tests/test_academy_development.py` : achat de projets, note en
  hausse, prospect étranger, signature d'un jeune, coût et cooldown de la
  détection.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_academy_dev/`.


---

## Annexe EC — Calendrier : affichage homogène et simplifié

### ONGLETS
- Libellés courts et identiques : **SAISON**, **AMICAUX**, **COUPE**.
- Une icône vectorielle sobre sur chaque onglet, même taille et même couleur.
- Le bandeau de KPI (prochain match, journée, bilan, amicaux) reste commun aux
  trois onglets.

### EN-TÊTES
- L'ancien grand bandeau doré de la COUPE est remplacé par un en-tête compact
  et neutre, identique à celui des AMICAUX.
- L'en-tête AMICAUX est réduit : icône 24 px, titre 9 pt, sous-titre 7 pt,
  quota compact.
- Les titres de panneaux (calendrier, mes amicaux, tours, rapports) utilisent
  désormais la même taille, la même graisse et la même couleur.

### MISE EN PAGE
- Mêmes panneaux, mêmes séparateurs et mêmes largeurs de poignée sur les trois
  onglets.
- Listes à gauche, rapport à droite, avec des proportions proches.
- Formulaires et filtres conservés, mais resserrés.

### RÉSULTAT
- Passage d'un onglet à l'autre sans rupture visuelle.
- Aspect plus calme : plus de dégradé doré ni de héros surdimensionné.
- Les informations utiles restent toutes accessibles.

### VALIDATION
- Rendu des trois onglets en 1560 px vérifié.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_calendar_clean/`.


---

## Annexe ED — Compétitions : coupe, historique et palmarès

### COUPE
- En-tête compact : nom de la compétition, édition, prime et statut.
- Trois KPI seulement : tour en cours, matchs au tableau, statut du club.
- Le **tableau** occupe la colonne de gauche, avec les filtres de tour juste
  au-dessus.
- La colonne de droite regroupe les repères :
  - **Mon parcours**
  - **Repères** : exemptés, petit poucet, survivants par division
  - **Palmarès**
- Fini les bandeaux empilés de parcours, exemptés et petit poucet au-dessus du
  tableau.
- État vide explicite quand le tirage n'a pas encore eu lieu.

### HISTORIQUE
- En-tête compact « Archives de la carrière » avec sélecteur de saison.
- Les quatre KPI restent alignés.
- Tableaux d'archive homogènes avec le reste du jeu :
  fond sombre, en-têtes sobres, lignes alternées, police et espacements
  identiques.
- Les noms de clubs ne prennent plus la couleur criarde du club : texte neutre,
  club du joueur en doré.

### PALMARÈS
- En-tête compact avec sélecteur de ligue.
- Trois KPI : titres du club, saisons archivées, dernier champion.
- Tableau unique et lisible : saison, champion, montées, relégations.
- État vide centré et propre quand aucune saison n'est encore archivée.

### VALIDATION
- Nouveau test `tests/test_competitions_ui.py`.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_competitions_clean/`.


---

## Annexe EE — Finances : exploitation du match

### NOUVEL ONGLET EXPLOITATION
L'onglet **EXPLOITATION** remplace l'ancien onglet du même nom dans
Infrastructure. Il regroupe :
- la **billetterie** : prix par place, affluence prévue, remplissage ;
- le **bar** : prix des boissons et des snacks ;
- la **boutique** : prix du maillot, de l'écharpe et de la casquette ;
- une synthèse par match et une projection sur 19 rencontres à domicile.

### PRIX ET DEMANDE
Les recettes ne sont plus des montants fixes :
- le prix de la boisson et du snack modifie le taux d'achat des spectateurs ;
- le prix du maillot, de l'écharpe et de la casquette modifie les ventes ;
- le prix de la place modifie l'affluence et la billetterie.

Chaque ligne affiche les **unités estimées** et la **recette par match**.
Les prix sont enregistrés dans `meta` et utilisés immédiatement par le calcul
des recettes du match.

### SI LE BAR OU LA BOUTIQUE N'EXISTE PAS
- Le panneau affiche un message clair et un bouton **VOIR L'INFRASTRUCTURE**.
- Le bouton ouvre directement **Infrastructure → GESTION** pour construire le
  service manquant.

### INFRASTRUCTURE
- L'onglet EXPLOITATION d'Infrastructure est retiré de la navigation.
- La page historique reste conservée en mémoire, cachée, pour la compatibilité
  des widgets et des rafraîchissements.

### VALIDATION
- Nouveau test `tests/test_finance_exploitation.py` : onglets, prix du bar,
  prix boutique, billetterie, persistance et recalcul.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_finance_exploitation/`.


---

## Annexe EF — Staff : affichage sobre et sans répétition

### CARTES
- Passage de grandes cartes verticales à des **lignes compactes** (86–108 px).
- Une icône discrète, le poste, la personne, l'effet actuel et le coût.
- Le niveau reste visible sous forme de cinq pastilles, dans un bleu-gris
  unique.
- Les descriptions détaillées passent en **infobulle** au lieu d'occuper la
  carte.

### COULEURS
- Suppression des bordures colorées par niveau et des statuts vert/rouge vifs.
- Accent unique bleu-gris, statut **EN POSTE** en vert doux, **VACANT** en gris.
- Boutons **FORMER** / **EMBAUCHER** / **LICENCIER** en style neutre, sans
  bouton primaire agressif.

### MOINS DE RÉPÉTITION
- Le bandeau de synthèse des effets est masqué : les effets sont déjà sur les
  cartes.
- Le sous-titre ne répète plus le salaire et le plafond : il indique seulement
  les postes pourvus et le niveau moyen.
- Le salaire et la note restent dans le bandeau supérieur.

### VALIDATION
- Nouveau test `tests/test_staff_ui.py` : 8 cartes compactes, synthèse masquée,
  poste pourvu lisible.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_staff_sober/`.


---

## Annexe EG — Shortlist : les recrues en sortent automatiquement

### REGLE
Un joueur qui rejoint le club ne doit plus rester dans la shortlist : la cible
est déjà atteinte.

### MISE EN ŒUVRE
- Nouvelle méthode `purge_shortlist_owned()` : supprime toutes les lignes
  `shortlist` dont le joueur a `club_id=1`.
- La purge est exécutée :
  - au début de `refresh_all()` (après chaque transfert, signature, prêt ou
    changement de club) ;
  - à chaque lecture de `shortlist_rows()` ;
  - donc à l'ouverture de l'onglet SHORTLIST.
- Les cibles extérieures au club sont conservées.

### VALIDATION
- Nouveau test `tests/test_shortlist_cleanup.py` : une recrue est retirée, une
  cible externe reste.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_shortlist_cleanup/`.


---

## Annexe EH — Nettoyage des noms et affichages

### NOMS INTERNES SUPPRIMÉS
- L'en-tête de l'historique des transferts affichait encore
  `player_history` et une phrase trop technique.
- Remplacé par : « arrivées et départs • indemnité issue des finances •
  double-clic : fiche du joueur ».

### ONGLETS HARMONISÉS
- Transferts : `OFFRES`, `MARCHÉ`, `SCOUTING`, `SHORTLIST`, `HISTORIQUE`,
  `PRÊTS`.
- L'onglet `PRÊTS • ENTRANTS & SORTANTS` devient simplement `PRÊTS`.
- Compétitions : `CHAMPIONNAT`, `COUPE`, `STATISTIQUES`, `HISTORIQUE`,
  `PALMARÈS`.
- Calendrier : `SAISON`, `AMICAUX`, `COUPE`.
- Finances : `VUE D'ENSEMBLE`, `EXPLOITATION`, `PRÊT BANCAIRE`, `SPONSORS`.
- Infrastructure : `VUE D'ENSEMBLE`, `GESTION`.
- Classements archivés : `CLASSEMENTS FINAUX`, `MES RÉSULTATS`,
  `PALMARÈS PAR LIGUE`.
- Statistiques : `BUTEURS`, `GARDIENS • ARRÊTS`.
- Fiche club et consignes tactiques : libellés sans emoji ni espace parasite.

### GARDE-FOU
- Nouveau test `tests/test_ui_labels_clean.py` : parcourt 889 libellés
  (labels, boutons, onglets, en-têtes de tableaux, listes déroulantes) et
  refuse tout underscore ou nom interne (`player_history`, `finance_tx`,
  `ENTRANTS_SORTANTS`, etc.).
- `tests/test_transfer_history.py` aligné sur le nouvel onglet `HISTORIQUE`.

### VALIDATION
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_labels_clean/`.


---

## Annexe EI — Infrastructure : chantiers niv. 2 qui revenaient

### CAUSE
D'anciens projets `Tribunes niv. 2` étaient restés dans `facility_project`.
À chaque échéance, `process_facility_projects` appliquait aveuglément leur
`target_level` : il réécrivait `arena_level` à 2, même si le bâtiment était
déjà au niveau 8.

### CORRECTIFS
- **Réparation automatique** (`_repair_facility_levels`) :
  - relit l'historique des chantiers terminés ;
  - remonte chaque bâtiment au **niveau maximum déjà atteint** ;
  - plafonne à 8 ;
  - marque comme terminés les chantiers actifs inférieurs ou égaux au niveau
    déjà acquis.
- **Plus de downgrade** : la fin d'un chantier applique désormais
  `max(niveau actuel, niveau cible)`.
- **Garde-fou au lancement** : `upgrade_facility` tient compte du meilleur
  niveau historique, pas seulement de la valeur courante.
- La réparation tourne au chargement, à l'ouverture d'Infrastructure et lors du
  traitement quotidien des chantiers.

### EFFET SUR LA PARTIE
- Les doublons « Tribunes niv. 2 » sont neutralisés.
- L'arène remonte à son vrai niveau (8 dans la sauvegarde vérifiée).
- Aucun chantier inférieur ne peut plus faire redescendre un bâtiment.

### VALIDATION
- Nouveau test `tests/test_facility_project_repair.py`.
- Vérification sur une **copie** de la sauvegarde réelle : arène 2 → 8,
  12 chantiers actifs parasites → 0, sauvegarde source intacte.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_facility_repair/`.


---

## Annexe EJ — Nouveaux bâtiments et onglets d'investissement

### LABORATOIRE D'ANALYSE VIDÉO
- 3 niveaux, chantier dédié.
- Effet : **+2 % de familiarité tactique par niveau**.
- Ajoute un **rapport vidéo** dans le centre de match :
  adversaire, division, forme sur 5 matchs et meilleur buteur.

### CENTRE DES BÉNÉVOLES
- 3 niveaux, coût faible.
- Effet : **−8 % de frais de match par niveau** (sécurité, stewards,
  logistique).
- Réduit aussi les frais d'exploitation quotidiens de 6 % par niveau.

### RESTAURANT & FOOD TRUCK
- Démarre en **food truck**, puis évolue jusqu'au restaurant (3 niveaux).
- Effet : recette supplémentaire par spectateur à chaque match :
  - niveau 1 : +1,2 € / spectateur
  - niveau 2 : +2,4 € / spectateur
  - niveau 3 : +3,6 € / spectateur
- La recette apparaît dans le détail du match et dans la synthèse Finances.

### ONGLETS D'INVESTISSEMENT
La page GESTION est découpée en trois sous-onglets :
- **BÂTIMENTS** : tribunes, éclairage, parking, médical, formation, marketing,
  laboratoire vidéo.
- **SERVICES** : bar, loge VIP, boutique, restaurant / food truck.
- **REVENUS** : terrains locatifs, salle d'événements, fan zone, centre des
  bénévoles.

### TECHNIQUE
- Ajout automatique des colonnes `video_level`, `volunteer_level`,
  `restaurant_level` aux sauvegardes existantes.
- Chantiers intégrés au système existant : coûts, durées, architecte, places
  simultanées et réparation des niveaux.

### VALIDATION
- Nouveau test `tests/test_facility_new_buildings.py`.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_new_facilities/`.


---

## Annexe EK — Direction sportive : palmarès du club

### AVANT
Le palmarès utilisait un QLabel RichText avec une ligne dorée par titre. Plus
le club gagnait, plus le bloc grandissait : texte qui débordait, hauteur
écrasée et vitrine difficile à lire.

### APRÈS
- Le palmarès devient une **liste défilante compacte**.
- Chaque titre tient sur une ligne : saison, icône trophée, « Champion • Ligue X ».
- Les lignes utilisent un fond sombre discret et un liseré, sans gros blocs dorés.
- Le compteur de titres, les promotions et les relégations restent dans la
  colonne de gauche.
- En cas de charge importante, la liste défile proprement au lieu de déborder.
- État vide explicite : « Aucun titre pour l'instant ».

### VALIDATION
- Nouveau test `tests/test_dashboard_honours.py` : 10 titres simulés,
  compteur correct, liste défilante.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_dashboard_honours/`.


---

## Annexe EL - Messagerie : fin du spam scouting, rapport mensuel

### AVANT
Le centre de recrutement envoyait un message `scout_report` par joueur observe,
plus un message d'annonce par mission. La boite de reception se remplissait de
rapports individuels difficiles a trier.

### APRES
- Les rapports unitaires ne s'affichent plus dans la boite de reception.
  Ils restent disponibles dans Transferts -> Scouting, ou ils sont utiles.
- Un seul message par mois : **Rapport mensuel - Recrutement**.
- Ce digest resume les fiches ouvertes le mois precedent (12 maximum) sous
  forme de cartes compactes : nom, club et division, poste, age, fiabilite de
  la fiche, valeur estimee.
- Le message est généré une seule fois par mois (cle `meta.scout_digest_month`),
  le premier jour du mois suivant.
- Badge dedie `RAPPORT MENSUEL` dans le detail, categorie Scouting, et bouton
  d'acces direct a Transferts -> Scouting.
- Etat vide : aucun digest n'est cree si le staff n'a observe personne.

### VALIDATION
- `tests/test_scouting_digest.py` : rapports individuels masques de la boite,
  digest unique, cartes presentes dans le detail.
- `tests/test_messaging_ui.py` mis a jour : 9 messages visibles, 4 non lus,
  8 avec la categorie Matchs masquee.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_scouting_digest/`.


---

## Annexe EM - Tactique : tuiles du terrain compactes et lisibles

### AVANT
Les tuiles des joueurs etaient hautes. Sur les fenetres moyennes, la rangee
des defenseurs chevauchait celle du gardien : les cartes se superposaient et
le texte devenait difficile a lire.

### APRES
- Tuiles **plus basses** : hauteur bornee pour laisser un ecart franc entre
  les rangees (defense / gardien / attaque), quelle que soit la resolution.
- Largeur bornee par l'ecart entre colonnes : plus de tuiles qui se touchent
  horizontalement non plus.
- Contenu **agrandi** : maillot plus grand, nom en 11-12 px gras, note et forme
  plus lisibles, numero en haut a droite.
- Si le nom complet ne tient pas, il est raccourci en « P. Nom » avant ellipse.
- Le poste et le numero restent sur la premiere ligne, la note sur la derniere.
- Les notes TEC / FIN / DEF passent dans l'infobulle pour alleger la tuile.
- Tuiles vides : « + DEPOSER » reste centre et lisible meme en 44 px de haut.

### VALIDATION
- `tests/test_tactics_layout.py` enrichi : aucune intersection entre tuiles,
  hauteur comprise entre 44 et 78 px, verifie a 1920x900 et en fenetre etroite.
- Balayage 1920, 1600, 1360, 1200, 1000 et 940 px : **0 chevauchement**.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactics_tiles/`.


---

## Annexe EN - Entrainement : cible visible et evolution depuis le debut de saison

### INDIVIDUEL
- Chaque carte affiche desormais la **cible reellement travaillee** :
  - focus choisi : « CIBLE · TECHNIQUE 14/20 » en violet ;
  - aucun focus : « AUTO · DRIBBLE 12/20 » en vert, avec l'attribut
    prioritaire du poste (gardien : arrets, defenseur : defense,
    ailier : dribble, pivot : finition, universel : technique).
- La cible se met a jour immediatement quand on change le focus.
- Une infobulle explique le choix manuel ou automatique.

### PROGRESSION
- Le panneau compare maintenant au **debut de la saison** (1er juillet) et non
  plus aux 30 derniers jours.
- Niveau et potentiel restent affiches en barres.
- Une ligne « SAISON » liste les attributs qui ont evolue :
  - hausse en **vert** (« TEC +2 »),
  - baisse en **ambre** (« END -1 »),
  - maximum 6 pastilles, le reste regroupe avec une infobulle detaillee.
- Sans evolution : « Aucune evolution d'attribut ».
- L'infobulle de chaque pastille donne la valeur /20 avant et apres.
- Les totaux de l'en-tete et le compteur de droite sont alignes sur la saison
  (« PTS / SAISON »).

### TECHNIQUE
- Nouvelle table `player_attr_baseline` : attributs figes au debut de saison.
- Pour les sauvegardes existantes, la base est reconstruite a la premiere
  ouverture en retirant les gains journalises depuis le 1er juillet.
- Aucune ecriture dans la sauvegarde active pendant les tests.

### VALIDATION
- `tests/test_training_ui.py` enrichi : cible CIBLE/AUTO affichee, evolution
  saison presente avec la bonne couleur.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_season/`.


---

## Annexe EO - Infrastructure : refonte de GESTION et lancement des nouveaux chantiers

### DEUX BUGS QUI BLOQUAIENT LES NOUVEAUX BATIMENTS
1. `start_facility_project` filtrait les cles autorisees avec une liste qui ne
   contenait pas `video_level`, `volunteer_level` ni `restaurant_level` : le clic
   sortait en silence (`return False`), aucun message, aucun chantier.
2. `_repair_facility_levels` forcait `niveau 0 -> 1` pour ces batiments. Un
   chantier de niveau 1 etait donc considere comme deja livre et passait
   immediatement en « termine » : le batiment semblait ne jamais se construire.

### REACTION DES BOUTONS
- Les cartes ne sont plus silencieusement desactivees quand le budget manque ou
  que les places de chantier sont saturees : le bouton reste cliquable et
  affiche un message clair (« Budget insuffisant », « Places de chantier
  saturees »).
- Les boutons EN COURS / MAX / INSTALLE restent, eux, inactifs (rien a lancer).
- Le statut de la carte explique le blocage en couleur ambre.

### REFONTE VISUELLE DE GESTION
- Bandeau de pilotage compact : budget, chantiers occupes, ameliorations
  disponibles, niveau moyen.
- Sous-onglets BÂTIMENTS / SERVICES / REVENUS en pastilles sobres, sans
  deuxieme bandeau de section redondant.
- Cartes uniformes (128 px) : icone, nom, niveau, effet attendu, description,
  statut et bouton d'action aligne a droite.
- Rangees equilibrees : 3/2/2 pour les batiments, 4 en ligne pour les services
  et revenus (2x2 en fenetre moyenne). Plus de carte isolee en bas.
- Aucun defilement a 1560x900 sur l'onglet BÂTIMENTS.

### VALIDATION
- Nouveau `tests/test_facility_gestion_actions.py` : clic reel sur Restaurant ->
  chantier en cours ; places saturees -> message ; budget nul -> message.
- `tests/test_facility_new_buildings.py` : les trois nouveaux chantiers
  demarrent et restent `in_progress`.
- `tests/test_facility_gestion_fit.py` mis a jour (cartes 128 px, 3 colonnes).
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_facility_gestion_redesign/`.


---

## Annexe EP - Centre de formation : options visibles et effectifs séparés

### AVANT
- Les vraies options (école, partenariats, éducateurs) étaient cachées dans une
  fenêtre « TOUTES LES OPTIONS ».
- La page répétait les mêmes éléments : barres Installations / Pôle médical
  puis « leviers » Installations / Pôle médical, panneau « Campus à construire »
  en doublon du bouton d'ouverture, synthèse des projets en doublon des cartes.
- Elle mélangeait l'équipe première : bouton STAFF vers la page du staff
  professionnel, et tableau « jeunes au club » qui listait tous les U18 de
  l'effectif, même ceux qui n'étaient pas passés par le centre.

### APRES
- **Toutes les options sont sur la page**, dans une grille de 8 cartes :
  - Journée de détection (coût, cooldown, prospects) ;
  - École de football, partenariat local, partenariat étranger ;
  - Éducateurs technique, mental et physique ;
  - Moyens renforcés (+8 de note, une fois par saison).
- Chaque carte affiche son niveau /3, son effet, son statut et son bouton.
- Plus de doublons : les « leviers » et le panneau « Campus à construire » sont
  supprimés. Un seul bouton « GÉRER LES INSTALLATIONS » renvoie vers
  Infrastructure → GESTION au lieu de dupliquer les chantiers.
- Séparation nette :
  - plus aucun lien vers le staff de l'équipe première ;
  - le préparateur et le recruteur du club restent une ligne d'information
    « Soutien du club (compté dans la note) », sans action ;
  - le tableau « JEUNES DU CENTRE » ne liste que les joueurs formés au centre
    (promotions et signatures), pas les U18 recrutés pour l'équipe première.
- Grille responsive : 4 cartes par ligne en grand écran, 3 puis 2 en fenêtre
  moyenne.
- Tableau des jeunes élargi (2/3 de la largeur) pour éviter le défilement
  horizontal.

### VALIDATION
- Nouveau `tests/test_academy_options.py` : 8 cartes visibles, clic direct sur
  l'école, détection et moyens renforcés présents, aucun bouton STAFF, jeunes
  du centre uniquement.
- `tests/test_academy_facility.py`, `test_academy_development.py` et
  `test_new_features.py` mis à jour.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_academy_clear/`.


---

## Annexe EQ - Marché : colonnes personnalisables et tableau pleine largeur

### AVANT
Le tableau du marché laissait un vide à droite : les largeurs étaient figées
(sauf deux colonnes) et leur total était inférieur à la largeur de la page.
Impossible de masquer les colonnes inutiles ni de réordonner les en-têtes.

### APRES
- La colonne **JOUEUR** est extensible : le tableau occupe toute la largeur
  disponible, sans bande vide à droite.
- Toutes les autres colonnes sont **redimensionnables** en glissant leur
  séparation.
- Les en-têtes sont **déplaçables** pour réordonner les colonnes.
- Nouveau bouton **COLONNES** à côté de DÉTAIL / OFFRE :
  - cocher / décocher les 16 colonnes ;
  - régler chaque largeur en pixels (40 à 600) ;
  - boutons TOUT AFFICHER et LARGEURS PAR DÉFAUT ;
  - le nom du joueur reste toujours visible et s'adapte à la page.
- La disposition (ordre, largeurs, colonnes masquées) est mémorisée dans les
  options du joueur (`market_header_state`) et restaurée au lancement.
- Le panneau DÉTAIL / OFFRE reste optionnel : masqué, le tableau profite de
  toute la page.

### VALIDATION
- Nouveau `tests/test_market_columns.py` : largeur totale = largeur du tableau,
  colonne extensible, colonnes masquables/réaffichables, largeur personnalisée,
  état mémorisé.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_market_columns/`.


---

## Annexe ER - Finances : exploitation immersive et complète

### AVANT
Onglet EXPLOITATION plat : un bandeau, quatre chiffres, trois blocs de prix
et un résumé. Aucune ambiance de soirée de match, pas de visualisation de la
demande, pas de détail des autres recettes.

### APRES
- **Bandeau « Soirée de match »** dessiné sur mesure : stade de nuit aux
  couleurs du club, projecteurs, tribunes et terrain ; nom de l'arène, prochaine
  réception, recette du match, projection saison et jauge d'affluence.
- **5 indicateurs** : billetterie, bar, boutique, restauration, total / match,
  chacun avec son icône.
- **Billetterie** : courbe de demande prix → affluence avec repère du tarif
  courant, boutons − / +, application du tarif.
- **Bar & restauration** : cartes produits illustrées (boisson, snack), unités
  et recette par produit, ligne restaurant, boutons d'application.
- **Boutique** : le **maillot du club** est dessiné à côté de « Maillot »,
  l'écharpe et la casquette ont leurs icônes vectorielles ; prix, unités et
  recettes par article.
- **Autres recettes** : loges VIP, fan zone, parking, diffusion nocturne et
  restaurant, avec montant du match et statut (actif / à construire).
- **Projection saison** : total sur 19 matchs, recette par match et barres de
  répartition billetterie / bar-restaurant / boutique / autres.
- **Conseil du soir** : prix conseillé, taux de remplissage et bouton pour
  l'appliquer, plus trois rappels d'exploitation.
- Défilement propre de la page ; les panneaux restent lisibles en fenêtre
  étroite.

### VALIDATION
- `tests/test_finance_exploitation.py` enrichi : bandeau, restaurant, maillot
  dessiné, autres recettes, répartition et prix conseillé.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_exploitation_immersive/`.


---

## Annexe ES - Coaching et interviews : plus d'options

### AVANT-MATCH
Trois causeries seulement (confiance, solidarité, pression). Des choix
supplémentaires arrivent, avec un contexte de match :
- **Sang-froid** : consignes précises, attaque et défense +1,5 %, forme +1.
- **Capitaine** : les cadres parlent, moral +3, supporters +1, forme +1.
- **Coup de punch** : audace maximale, attaque +4 %, défense −3 %, moral −1.
- **Laisser faire** : aucun bonus tactique, forme +2.
- L'écran indique si le club est **favori**, **outsider** ou en match équilibré,
  et rappelle le derby.

### MI-TEMPS
Huit causeries au lieu de trois, avec le score et le momentum affichés :
- **Bloc bas** : protéger le résultat (défense +5 %, attaque −4 %, momentum −6).
- **Jeu direct** : attaque +3 %, défense +1 %, momentum +3.
- **Coup de gueule** : attaque +5 %, défense −4 %, moral −1, momentum +5.
- **Confiance** : attaque et défense +2 %, moral +1, forme +2.
- **Laisser jouer** : pas de causerie, forme +3.
Les effets sur le moral, la forme et le momentum sont réellement appliqués
(avant, certains bonus n'étaient qu'affichés).

### INTERVIEW D'APRÈS-MATCH
Les réponses dépendent du résultat :
- **Victoire** : féliciter, rester humble, remercier les supporters, saluer
  l'adversaire, pointer les erreurs.
- **Match nul** : humble, supporters, promettre du travail, protéger les
  joueurs, pointer les erreurs.
- **Défaite** : assumer, protéger les joueurs, remercier les supporters,
  promettre du travail, contester l'arbitrage, pointer les erreurs.
- Le score est affiché dans l'en-tête (du point de vue du club).
- Les effets **supporters** passent par `fan_confidence` et sont donc réels ;
  le moral de l'effectif est ajusté selon la réponse.

### VALIDATION
- Nouveau `tests/test_coaching_options.py` : 7 options avant-match, 8 à la
  mi-temps, 5 à 6 réponses par résultat, effets de moral, forme, momentum et
  supporters vérifiés.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_coaching_interviews/`.


---

## Annexe ET - Passe de propreté des textes et du classement

### CLASSEMENT
- Suppression du préfixe texte **« DESCENTE »** (et « MONTÉE ») collé au nom
  des clubs : la zone est déjà signalée par la couleur et la légende.
- Une **petite flèche** monte / descend devant le nom, avec une infobulle
  « Zone de promotion / de relégation ».
- Stats de ligne légèrement agrandies (7,5 pt), meilleur contraste.
- Légende conservée : CHAMPION / PROMOTION / RELÉGATION.

### VOCABULAIRE UNIFIÉ
- « DESCENTE(S) » remplacé par **RELÉGATION(S)** dans le palmarès, l'historique
  et les compteurs de la direction sportive.
- En-têtes du palmarès nettoyés (plus d'espace parasite, pluriels cohérents).
- Sous-titre du palmarès : « montées et relégations ».

### TAILLES ET COULEURS
- Toutes les légendes à **6 pt** passent à **6,5 pt** (lisibilité).
- Coûts et titulaires du staff : **7 pt** (au lieu de 6,2–6,8).
- Hints d'entraînement : **7 pt**.
- Texte secondaire trop sombre `#6f829c` remplacé par `#8b9cb5`.
- Stats du classement : `#a9b8cc`, captions « POINTS » à 6,5 pt.

### STAFF
- Ligne redondante « Poste à pourvoir — aucune personne en poste » remplacée
  par **« Aucun titulaire »**.
- Bouton **FORMER** masqué quand le poste est vacant (seul EMBAUCHER reste).

### VALIDATION
- Audit runtime des 12 pages : aucun doublon de mot, aucun préfixe de zone.
- `tests/test_competitions_ui.py` vérifie l'absence de DESCENTE/MONTÉE et la
  présence des infobulles de zone.
- `tests/test_ui_labels_clean.py` : 923 textes contrôlés, aucun nom interne.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_text_audit/`.


---

## Annexe EU - Centre de match : fin de l'avertissement libpyside

### SYMPTOME
À chaque rafraîchissement du centre de match :

    RuntimeWarning: libpyside: Failed to disconnect (None) from signal
    "itemClicked(QListWidgetItem*)"

Le code appelait `lst.itemClicked.disconnect()` à chaque tick, même quand le
signal n'était pas connecté. Le `try/except` évitait le crash mais pas
l'avertissement de PySide.

### CORRECTION
- Le signal est désormais connecté **une seule fois**, avec un garde
  `_instruction_handler_connected`.
- La connexion pointe vers une méthode dédiée
  `_on_live_team_item_clicked`, qui ouvre la consigne individuelle si la ligne
  correspond à un joueur.
- Plus de `disconnect()` à chaque rafraîchissement : aucun avertissement, et le
  clic fonctionne toujours sur les consignes individuelles.

### VALIDATION
- Nouveau `tests/test_live_team_signal.py` : quatre rafraîchissements du centre
  de match, connexion unique, aucun avertissement.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_live_signal/`.


---

## Annexe EV - Coupe : un match joué ne redevient plus « à jouer »

### CAUSE
Chaque match de coupe du manager reçoit un `ai_match_report` pour alimenter le
rapport consultable dans le calendrier. Or le correctif de démarrage
`repair_phantom_user_fixtures` considérait **tout** match du club avec un
`ai_match_report` comme un « fantôme » simulé par l'IA. Au redémarrage (ou lors
d'une réouverture de la sauvegarde), le dernier match de coupe était donc remis
à `played=0` : il réapparaissait comme « à jouer » sur le centre de match.

Le même correctif soustrayait aussi les scores de coupe des classements de
championnat, alors que la coupe n'alimente pas ces classements.

### CORRECTION
- Un match n'est déclaré fantôme que s'il n'a **aucun `match_record`**
  correspondant. Un match de coupe réellement joué est donc conservé.
- La réparation ne touche aux classements que pour les matchs de
  **championnat** (jamais coupe ou amical).
- Nouvelle réparation au démarrage `restore_cup_results_from_records` : si une
  sauvegarde a déjà subi l'ancien bug, un match de coupe resté « à jouer » mais
  dont le `match_record` daté existe est restauré avec son score, et un rapport
  calendrier vide est recréé.

### VALIDATION
- Nouveau `tests/test_phantom_cup_repair.py` :
  - match de coupe joué + rapport IA + match_record → conservé ;
  - vrai fantôme de coupe → remis à jouer sans modifier les classements ;
  - sauvegarde déjà touchée → score restauré, amical d'une autre date ignoré.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_cup_results_repair/`.


---

## Annexe EW - Staff : délégations de causeries et d'interview

### PAGE STAFF
- Nouvel onglet **DÉLÉGATIONS** à côté d'EFFECTIF.
- Trois tâches peuvent être confiées à l'adjoint :
  - **Causerie d'avant-match** ;
  - **Causerie de mi-temps** ;
  - **Interview d'après-match**.
- Chaque ligne propose **JE GÈRE / DÉLÉGUÉ À L'ADJOINT**, plus deux boutons
  TOUT DÉLÉGUER et TOUT REPRENDRE.
- Sans adjoint, les boutons sont verrouillés et l'écran indique
  « ADJOINT : À RECRUTER ». Les délégations se débloquent dès que l'adjoint est
  engagé dans l'onglet EFFECTIF.
- Les choix sont enregistrés dans la carrière (`delegate_*` dans meta), pas
  dans une option globale : chaque partie peut avoir sa façon de jouer.

### COMPORTEMENT EN MATCH
- **Avant-match** : l'adjoint choisit selon le contexte (derby → pression,
  moral bas → capitaine, forme basse → laisser faire, outsider → solidarité,
  sinon confiance). Le dialogue n'apparaît plus.
- **Mi-temps** : l'adjoint protège un avantage (bloc bas), réagit quand le club
  est mené (motivant ou coup de gueule) ou garde le cap (confiance/tactique).
- **Interview** : l'adjoint répond selon le résultat, le moral et la confiance
  des supporters (remercier, assumer, protéger, promettre du travail…).
- Si l'adjoint est licencié, les délégations redeviennent automatiquement
  inactives : le manager reprend la main.

### VALIDATION
- Nouveau `tests/test_staff_delegations.py` : onglet présent, verrou sans
  adjoint, activation, causeries avant-match / mi-temps sans dialogue, interview
  déléguée, reprise en main.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_staff_delegations/`.


---

## Annexe EX - Dates : format français partout

### AUDIT
Un scan runtime de toutes les pages et de leurs onglets a recherché les dates
au format ISO (`AAAA-MM-JJ`, avec ou sans heure). Trois affichages restaient
au format technique :
- le fil d'actualités du tableau de bord ;
- la colonne Date des mouvements financiers ;
- la colonne Date de l'historique des transferts.

### CORRECTION
- Nouveau helper `fmt_datetime_fr` : `2026-07-01T13:51` → `01/07/2026 13:51`.
- Fil d'actualités : date et heure françaises.
- Mouvements financiers : `JJ/MM/AAAA HH:MM`.
- Historique des transferts : `JJ/MM/AAAA`.
- Les autres écrans (calendrier, messagerie, coupes, prêts, chantiers,
  formations, rapports) passaient déjà par `fmt_date_fr`.
- Le sélecteur de date des amicaux reste en `dd/MM/yyyy`.

### VALIDATION
- Nouveau `tests/test_date_formats.py` : helper vérifié, puis scan du tableau
  de bord, des finances et de l'historique des transferts → aucune date ISO.
- Scan runtime global : 0 date ISO visible sur les pages et onglets.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_dates_fr/`.


---

## Annexe EY - Infrastructure extérieure : campus illustré 2.5D

### REFONTE
La vue EXTÉRIEURE n'est plus un plan plat de rectangles : c'est une
illustration 2.5D du campus, dessinée entièrement en vectoriel.
- Bâtiments en volume avec toiture, façade vitrée, porte, ombres et liserés.
- Arène centrale avec verrières de toiture, enseigne, blason, entrée vitrée et
  auvent.
- Parvis, allées courbes, terrain d'entraînement avec buts, parking avec voitures,
  rivière et pont, route, arbres, lampadaires, drapeaux, bancs, panneaux.
- Enseigne monumentale du club à l'entrée.

### NOUVEAUX BÂTIMENTS
Tous les équipements récents apparaissent selon leur niveau :
- **Laboratoire vidéo** (antenne + écran) ;
- **Centre des bénévoles** ;
- **Restaurant & food truck** avec terrasse et parasols ;
- **Formation**, **pôle médical**, **bar**, **boutique**, **loges VIP**,
  **fan zone**, **parking**.
- Les bâtiments non construits affichent un emplacement pointillé « À BÂTIR ».

### DETAILS
- Labels plus grands et lisibles, kiosques avec enseigne sur le toit.
- Niveaux affichés en pastilles, couleurs du club sur l'arène et les accents.
- Éclairage : projecteurs aux angles de l'arène et lampadaires allumés dès le
  niveau 2.

### VALIDATION
- Nouveau `tests/test_campus_view.py` : laboratoire vidéo, bénévoles, restaurant
  et formation modifient réellement le rendu (empreintes différentes).
- `test_infra_save_ui` et `test_visual_glitches` passent.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_campus_2_5d/`.


---

## Annexe EZ - Exploitation : palette sobre et contrastes doux

### AVANT
Trop d'accents saturés se disputaient l'écran : icônes KPI vertes, violettes et
orange, valeurs colorées, boutons bleus vifs, jauges vert/jaune très lumineuses.

### APRES
- **Une seule couleur d'icône** pour les KPI (acier #a8bccf), seul le total
  garde le sable #d8bc8a.
- **Valeurs en blanc cassé** (#e8f0f8) pour une lecture immédiate ; total en
  sable.
- En-têtes de panneaux uniformisés en acier ; projection saison en sable.
- Revenus des produits dans un **vert doux unique** (#a9c8b8).
- Montants des autres recettes en acier clair, icônes discrètes.
- Jauges d'affluence et de remplissage en dégradé **gris-vert/sable** très doux.
- Boutons secondaires neutres ; seule l'action « appliquer le tarif » reste
  légèrement teintée.
- Textes secondaires éclaircis (#91a5bb / #9fb1c4) pour rester lisibles sans
  briller.

### VALIDATION
- `tests/test_finance_exploitation.py` passe (bandeau, restaurant, maillot,
  projection et prix conseillé).
- `test_visual_glitches` : 14 pages rendues sans anomalie.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_exploitation_sober/`.


---

## Annexe FA - Ouverture du jeu : JGames, intro, menu

### SEQUENCE
1. Au lancement, une fenêtre plein écran sans bordure affiche
   `data/jgames.png` (logo du studio).
2. Au clic (ou Espace / Entrée), fondu vers `data/intro1.png`.
3. Au clic suivant, fondu final puis ouverture du **menu de démarrage** de la
   carrière, avec un léger fondu d'apparition de la fenêtre principale.
- Échap passe directement au menu.
- Des points discrets en bas indiquent l'étape courante.

### DETAILS
- Fond sombre dégradé avec vignettage, images centrées en `KeepAspectRatio`.
- Fondus de 420 ms (sortie puis entrée) sur l'opacité de l'image.
- Les visuels sont lus depuis `DATA_DIR` : `data/jgames.png` et
  `data/intro1.png`.
- Si une image manque ou est illisible, l'étape est ignorée ; si aucune n'est
  disponible, le menu s'ouvre normalement.
- Le jeu ne quitte pas quand la fenêtre d'ouverture se ferme
  (`setQuitOnLastWindowClosed(False)` jusqu'à l'affichage du menu).

### VALIDATION
- Nouveau `tests/test_splash_sequence.py` : logo, fondu vers l'intro, fondu
  final, repli si les images manquent.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_splash/`.


---

## Annexe FB - Staff : chargement rapide et délégations étendues

### CHARGEMENT
- La page Personnel ne déclenche plus le `refresh_all` global à chaque ouverture :
  seul `_staff_refresh` est exécuté.
- L'effet d'opacité de transition est désactivé sur cette page lourde.
- La synthèse masquée n'est plus reconstruite à chaque rafraîchissement.
- Salaire effectif calculé avec le niveau déjà connu (une requête de moins par
  carte).
- Mesure locale : **~240 ms → ~50 ms** pour l'ouverture de la page.

### DELÉGATIONS (7 TÂCHES)
Chaque tâche se débloque avec le membre du staff correspondant :
- **Adjoint** : causerie d'avant-match, causerie de mi-temps, interview
  d'après-match, composition du cinq.
- **Préparateur physique** : **entraînement hebdomadaire, actif par défaut dès
  son embauche**.
- **Comptable** : tarif de billetterie.
- **Recruteur** : veille du marché.

### COMPORTEMENTS
- **Entraînement** : si aucune séance n'est programmée sur les 7 prochains jours,
  le préparateur applique un plan match / développement / récupération selon le
  calendrier et la forme du groupe.
- **Composition** : l'adjoint aligne automatiquement le meilleur cinq avant le
  coup d'envoi.
- **Billetterie** : le comptable applique le tarif conseillé avant chaque
  réception.
- **Veille du marché** : le recruteur épingle une cible pertinente chaque lundi.
- Chaque délégation reste reprenable en main (JE GÈRE / DÉLÉGUÉ) et est
  enregistrée dans la carrière.

### VALIDATION
- `tests/test_staff_ui.py`, `test_staff_delegations.py` et nouveau
  `test_staff_delegations_extended.py` (7 tâches, entraînement par défaut,
  billetterie, veille du marché).
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_staff_fast/`.


---

## Annexe FC - Transferts : environnement nettoyé, scouting réparé

### ONGLETS
- Les six onglets du mercato utilisent désormais des **pastilles sobres**
  (acier/slate), au lieu des onglets bruts.
- Même hiérarchie visuelle sur MARCHÉ, OFFRES, SCOUTING, SHORTLIST, HISTORIQUE
  et PRÊTS.

### SCOUTING
- Le tableau ne passe plus le texte à la ligne : plus de cellules qui se
  chevauchent.
- Colonnes fixées : joueur et club extensibles, statut, avancement,
  connaissance, rapports, échéance.
- La jauge n'affiche plus tout le statut dans la barre (source du débordement) :
  seulement « 75 % », le statut restant dans sa colonne.
- Couleurs douces : en cours (sable), à consulter (sauge), consulté (acier).
- Tri désactivé sur cette table : les barres de progression restent alignées.
- **État vide** dédié : « Aucune mission de scouting » avec accès direct au
  marché.
- Les **joueurs libres** sont maintenant inclus dans les missions et ouvrables
  (jointure club rendue facultative).

### SHORTLIST
- Lignes sur une seule ligne, colonnes fixes, plus de texte empilé.
- Libellés sans emoji : RETIRER LA SÉLECTION / VIDER LA SHORTLIST.
- État vide dédié avec accès au marché.

### OFFRES
- Titres de colonnes adoucis (acier / sable).
- États vides centrés et explicites : aucun dossier en cours, aucune offre
  reçue.

### VALIDATION
- Nouveau `tests/test_transfer_scouting_ui.py` : missions lisibles, jauge courte,
  joueurs libres, états vides scouting et shortlist.
- `test_offers_cards`, `test_transfer_history`, `test_loans` et
  `test_ui_labels_clean` passent.
- Toutes les suites courtes passent ; smoke complet sans exception.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_transfers_clean/`.


---

## Annexe FD - Campus extérieur : plan aéré et libellés protégés

### MISE EN PAGE
- Le campus est réorganisé en trois bandes lisibles : terrain + arène + formation
  en haut, pôle médical + bénévoles + parvis au centre, parking + fan zone +
  restaurant en bas.
- Chaque bâtiment dispose désormais d'une bande de libellé réservée : plus aucun
  toit ni aucune façade ne recouvre un texte.
- Les bâtiments de la colonne droite (formation, labo vidéo, restaurant) sont
  espacés verticalement ; le food truck est décalé à droite du restaurant.
- Le parvis et les kiosques (bar, boutique, VIP) sont contenus dans une zone
  dédiée, sans déborder sur l'arène.

### LIBELLÉS
- Les libellés sont mis en file puis dessinés en dernier, au-dessus de tous les
  bâtiments : plus de texte masqué, quel que soit l'ordre de dessin.
- Chips légèrement agrandies, bordure fine et fond plus opaque pour la lisibilité.
- Étiquette « BOUTIQUE » élargie : plus de texte tronqué sur les kiosques.
- En-tête : nom du club et sous-titre sur deux lignes, sans chevauchement.

### DÉCOR
- Moins de buissons et d'arbres, placés uniquement dans les angles libres.
- Deux allées seulement (entrée principale et accès restaurant) pour un rendu
  plus calme.
- Pelouse allégée (moins de mouchetures) et enseigne monumentale recentrée à
  l'entrée.

### VALIDATION
- `test_campus_view`, `test_facility_gestion_fit`, `test_facility_project_repair`,
  `test_facility_new_buildings`, `test_facility_gestion_actions`,
  `test_ui_start_render`, `test_visual_glitches` et `test_ui_labels_clean`
  passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_campus_air/`.


---

## Annexe FE - Entraînement : bandeau collectif isolé et onglets retravaillés

### BANDEAU COLLECTIF
- Le bandeau « modèle de groupe » (choix du modèle, APPLIQUER, ENREGISTRER),
  les cartes de contexte et les réglages d'intensité/focus sont désormais
  regroupés dans un conteneur unique.
- Ce conteneur n'est visible que sur l'onglet **2 SEMAINES**. Il disparaît
  totalement sur **INDIVIDUEL** et **PROGRESSION** : plus de barre de modèle
  de groupe au-dessus des focus individuels ou des courbes de progression.
- La visibilité est réappliquée à chaque rafraîchissement de la page, donc
  elle reste correcte après un changement d'onglet ou un retour sur la page.

### ONGLETS
- Les trois onglets utilisent les pastilles sobres du reste de l'application
  (acier/slate), avec un espacement régulier.
- Sous-titre de page neutre : « PLAN COLLECTIF • FOCUS INDIVIDUELS • PROGRESSION ».

### INDIVIDUEL
- Nouvelle barre d'outils : compteurs (joueurs, focus manuels, automatiques,
  gain sur 30 jours) et actions AUTO PAR POSTE / TOUT EN AUTO.
- Cartes réorganisées : identité + poste + badge FOCUS/AUTO + fiche sur une
  ligne, focus et cible sur une ligne, forme et gain 30 jours en pied.
- La cible devient une puce lisible (CIBLE · TECHNIQUE 14/20 ou AUTO · DÉFENSE 12/20).
- Plus de colonne « — » isolée à droite : le gain est intégré au pied de carte.

### PROGRESSION
- Barre d'outils dédiée avec la date de départ de saison et trois KPI lisibles
  (points gagnés, joueurs en progression, meilleure montée), sans troncature.
- Cartes retravaillées : nom, poste, âge, gain de saison en puce, niveau,
  potentiel et évolutions d'attributs.
- Le libellé « Aucune évolution depuis le début de saison » remplace le texte
  tronqué.

### CALENDRIER
- Les styles des cases sont ciblés sur `QFrame#TrainingDayCell` : les libellés
  enfants ne reçoivent plus de bordures parasites (fini les petits carrés).
- Le libellé de séance est centré verticalement dans la case.
- Le jour de l'éditeur est affiché en français (« Mercredi » et non « Wednesday »).
- Les cartes de contexte ne coupent plus les noms ni les détails.

### VALIDATION
- `test_training_ui` vérifie que le bandeau collectif est absent sur INDIVIDUEL
  et PROGRESSION, et présent sur 2 SEMAINES.
- `test_training_ui`, `test_visual_glitches`, `test_ui_labels_clean`,
  `test_daily_loop`, `test_new_features`, `test_motion_step`,
  `test_dashboard_fit`, `test_tactics_layout`, `test_help_panel`,
  `test_ui_start_render`, `test_academy_development` et les tests de
  délégations staff passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_training_tabs/`.


---

## Annexe FF - Tactique : CONSIGNES & COUPS DE PIED, immersion futsal

### DIALOGUE
- Fenêtre 900 × 700, en-tête dédié : icône tactique, titre, sous-titre et
  jauge de familiarité du plan (72 % dans l'exemple).
- Onglets en pastilles sobres : **LE CINQ** et **COUPS DE PIED**.
- Pied de dialogue discret : « Enregistré automatiquement • Échap pour fermer ».

### LE CINQ
- Le tableau dense est remplacé par des cartes joueur sur deux colonnes :
  avatar, nom, poste, rôle naturel, puis RÔLE / PRESSING / DÉFENSE.
- Compteur « 12 JOUEURS » et bouton **RÔLES AUTOMATIQUES** dans la barre.
- Les rôles automatiques sont appliqués sans fermer la fenêtre : les combos
  se mettent à jour sur place et un message confirme la réinitialisation.
- Chaque changement reste enregistré immédiatement.

### COUPS DE PIED
- Quatre cartes de réglage : CORNERS, COUPS FRANCS, SORTIE DE PRESSING,
  POWERPLAY, avec une phrase d'explication qui s'adapte au choix.
- Nouvel aperçu vectoriel `SetPieceBoard` : demi-terrain futsal, but avec filet,
  surface, marques de penalty, pelouse rayée, joueurs et ballon.
- Le schéma s'anime selon le choix :
  - Corner Poteau / Court / Retrait (courses et retrait),
  - Coup franc Direct / Combiné (mur, une-deux, frappe).
- Légende ATTAQUE / DÉFENSE / BALLE, titre du schéma et note d'aperçu.
- Carte **REPÈRES FUTSAL** : Fixo, Ala, Pivot, Gardien.

### VALIDATION
- Nouveau `tests/test_tactical_instructions_ui.py` : deux onglets, 12 cartes de
  rôle, aperçu corner puis coup franc combiné, écriture en base du rôle et du
  schéma.
- `test_tactical_instructions_ui`, `test_tactics_layout`, `test_visual_glitches`,
  `test_ui_labels_clean` et `test_match_pitch2d` passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_tactical_setpieces/`.


---

## Annexe FG - Centre de formation : bandeau compact, campus vivant et 2 détections

### BANDEAU CAMPUS
- Le bloc « note du campus » passe de 128 px à **96 px** : note en grand,
  jauge sage courte, statut sur deux lignes.
- Trois puces de synthèse : **JEUNES**, **TALENTS**, **DÉTECTIONS**.
- Le bouton d'ouverture reste à droite quand le campus est fermé ; la jauge
  est vide et la note affiche « FERMÉ ».

### DÉVELOPPEMENT DU CENTRE
- Cartes avec icône vectorielle, pastille de niveau et bouton neutre :
  l'accent reste sur la bordure gauche et la pastille.
- Effets raccourcis sur les cartes (détail complet en infobulle) pour éviter
  les textes tronqués en 4 colonnes.
- « Journée de détection » affiche **1/2** et « 2 journées max par saison ».

### DEUX DÉTECTIONS PAR SAISON
- Nouvelle limite `ACADEMY_DETECTION_SEASON_LIMIT = 2`, compteur et saison
  stockés dans `meta`.
- Le bouton passe à « 2/2 CETTE SAISON » quand les deux journées sont utilisées.
- Le dialogue de développement et la carte de la page affichent le même état.
- Le compteur se réinitialise automatiquement au changement de saison.

### MOYENS / JEUNES
- Carte « LE MOT DU RESPONSABLE » : prochain chantier, conseil de fin de saison
  ou détections épuisées.
- Tableau des jeunes plus large (ratio 1:3), colonne « BONUS » raccourcie,
  noms complets visibles.
- Niveau et potentiel colorés discrètement (sauge / sable).

### VALIDATION
- `test_academy_development` vérifie le plafond de 2 détections par saison.
- `test_academy_facility`, `test_academy_options`, `test_academy_development`,
  `test_new_features` et `test_ui_labels_clean` passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_academy_live/`.


---

## Annexe FH - Compétitions : les matchs de coupe ne sont plus des amicaux

### CAUSE
- `match_record` ne stockait pas le type du match. Coupe et amical étaient
  tous les deux enregistrés avec `matchday = 0`.
- L'onglet HISTORIQUE > MES RÉSULTATS affichait donc « AMICAL » pour les deux.

### CORRECTION
- Ajout de `match_record.fixture_type` (`championship`, `cup`, `friendly`).
- Le type est écrit à chaque fin de match.
- Reprise automatique des sauvegardes existantes : pour chaque ancien match
  sans type, le calendrier (`fixture`) est consulté avec la saison, la date et
  les deux clubs pour retrouver s'il s'agissait d'une coupe ou d'un amical.
- L'historique affiche désormais :
  - **COUPE** en sable pour les matchs de coupe,
  - **AMICAL** en gris pour les amicaux,
  - **Jx** pour le championnat.
- La reprise tourne au chargement de la partie et ne touche plus rien une fois
  les types renseignés.

### VALIDATION
- Nouveau `tests/test_history_match_types.py` : un championnat, une coupe et un
  amical, reprise des types puis affichage J2 / COUPE / AMICAL.
- Vérification sur une **copie** de la sauvegarde utilisateur : les matchs de
  coupe de la saison 7 ressortent en COUPE, les amicaux en AMICAL.
- La sauvegarde réelle n'a pas été modifiée (empreinte MD5 identique).
- `test_history_match_types`, `test_competitions_ui`, `test_phantom_cup_repair`,
  `test_new_features`, `test_daily_loop` et `test_ui_labels_clean` passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_history_types/`.


---

## Annexe FI - Finances : exploitation compacte et sponsors incarnés

### EXPLOITATION
- Réduction verticale : bandeau de match ramené à 100 px, KPI compacts,
  billetterie/bar/boutique sur une seule rangée.
- Les panneaux « Projection saison » et « Conseil du soir » sont supprimés :
  la projection reste dans le bandeau, le prix conseillé et le bouton
  UTILISER sont intégrés à la billetterie.
- « Autres recettes » devient un bandeau horizontal de cinq mini-cartes
  (VIP, fan zone, parking, diffusion, restaurant).
- Résultat mesuré à 1360 × 900 : contenu 589 px pour un viewport de 732 px,
  **aucune barre de défilement** dans l'onglet Exploitation.

### PALETTE
- Courbe billetterie, jauge d'affluence et barres passent de vert à
  **acier / sable**.
- Revenus, prix conseillé et total utilisent le sable ; les autres libellés
  restent en acier doux.

### SPONSORS
- Générateur de **logos fictifs vectoriels** : plaque sombre, symbole unique
  par sponsor, initiales, couleur déterministe.
- Les trois cartes d'offres affichent leur logo (52 px) au lieu d'un simple
  monogramme.
- Nouveau **RÉSEAU DE PARTENAIRES** : 10 logos sur deux rangées, pour un
  onglet vivant même sans offre en cours.
- Le sponsor signé est mis en avant (bordure sable, mention OFFICIEL) et son
  logo remplace l'icône du bandeau.
- Après signature, le bouton **TROUVER DES SPONSORS** et son statut sont
  masqués ; les offres sont closes et le mur de partenaires reste consultable.

### VALIDATION
- Nouveau `tests/test_finance_sponsors_ui.py` : 10 logos de partenaires,
  3 offres avec logos, signature, bouton masqué, tuile OFFICIEL et logo dans
  le bandeau.
- `test_finance_exploitation`, `test_finance_sponsors_ui`, `test_loans`,
  `test_visual_glitches`, `test_ui_labels_clean` et `test_dashboard_fit`
  passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_finance_sponsors/`.


---

## Annexe FJ - Infrastructure : chantier « Tribunes niv. 2 » réparé définitivement

### CAUSE
- Un ancien projet `Tribunes niv. 2` restait dans `facility_project`.
- L'historique des projets supérieurs (niv. 8) et les anciens mouvements
  financiers avaient été purgés par le temps : la réparation ne pouvait plus
  retrouver le vrai niveau et l'arène retombait à 1/2.
- Le chantier niv. 2 était alors relancé, terminé, puis relancé encore.

### CORRECTIFS
- **Plafond historique persistant** : `facility_max_<bâtiment>` mémorise le plus
  haut niveau jamais atteint. Il survit aux purges de news et de finances.
- **Récupération multi-sources** de l'arène : projets terminés, mouvements
  financiers, actualités de chantier (`démarre pour X €`), puis motif de
  corruption (plusieurs « Tribunes niv. 2 » + reste du campus au niveau 6+).
- **Garde-fou** : un chantier dont la cible est inférieure ou égale au niveau
  courant / au plafond est refusé. Impossible de relancer un niv. 2 quand
  l'arène est déjà au niv. 8.
- **Fin de chantier** : `max(niveau actuel, cible, plafond)` ; aucun downgrade.
- **Pas d'anticipation** : un vrai chantier niv. 8 en cours n'est pas appliqué
  avant sa livraison ; un ancien niv. 2 obsolète est neutralisé.
- `upgrade_facility` s'appuie aussi sur le plafond : l'interface ne propose plus
  un chantier inférieur.

### PARTIE UTILISATEUR
- L'arène est restaurée à **8/8** et le chantier fantôme « Tribunes niv. 2 »
  est marqué terminé sans nouvelle actualité.
- Le plafond `facility_max_arena_level = 8` est enregistré : même si une
  ancienne version relançait le bug, le prochain lancement restaurerait 8.
- Il faut **fermer complètement le jeu puis le relancer** pour charger le
  nouveau code.

### TESTS
- Nouveau `tests/test_facility_arena_repair.py` : récupération par finances,
  par actualités, par motif de corruption, garde-fou niv. 2, absence de
  downgrade et non-anticipation d'un chantier niv. 8 en cours.
- `test_infra_save_ui` isolé : il n'active plus jamais une vraie sauvegarde
  (vérifié par empreinte MD5 inchangée).
- Suites infrastructure, académie, visuels et démarrage : toutes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_arena_repair/`.


---

## Annexe FJ-bis - Infrastructure : plafond persistant et sauvegarde réellement réparée

### COMPLÉMENTS
- `facility_max_<bâtiment>` conserve le plus haut niveau atteint, même après
  purge des actualités et des mouvements financiers.
- L'arène est reconstituée depuis : projets terminés, finances, actualités
  (`démarre pour X €`), puis motif de corruption (plusieurs « Tribunes niv. 2 »
  + au moins trois installations principales au niveau 6+).
- Un chantier dont la cible est inférieure ou égale au niveau/plafond est
  refusé. Un vrai chantier supérieur en cours n'est pas appliqué avant sa
  livraison, mais un ancien niv. 2 est neutralisé.
- `upgrade_facility` et `process_facility_projects` utilisent le plafond.

### ÉTAT DE LA SAUVEGARDE ACTIVE
- Arène restaurée à **8/8**.
- Aucun chantier `in_progress` restant.
- `facility_max_arena_level = 8` enregistré.
- Intégrité SQLite : **ok**.
- `data/active_save.txt` restauré sur la sauvegarde réelle et inchangé par les
  tests.

### TESTS
- `test_facility_arena_repair` couvre : finances, actualités, motif de
  corruption, garde-fou niv. 2, non-downgrade et non-anticipation.
- `test_infra_save_ui` n'active plus aucune carrière réelle et ne modifie plus
  `data/active_save.txt` (vérifié par empreinte).
- Suites infrastructure, académie, visuels et démarrage : toutes passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine finale : `code_backups/backup_*_known_good_arena_repair_final/`.


---

## Annexe FK - Mercato : accords hors fenêtre, changements à l'ouverture

### RÈGLE
- Acheter, vendre ou signer un joueur libre reste **possible hors mercato**.
- Le **changement de club** n'intervient qu'à l'ouverture de la prochaine
  fenêtre (1er juillet ou 1er janvier). Le joueur reste dans son club actuel
  jusqu'à cette date.
- Pendant une fenêtre ouverte, les délais habituels restent : arrivée sous 2-3
  jours pour un achat, signature immédiate pour un joueur libre, vente immédiate.

### ACHATS
- L'offre n'est plus bloquée hors fenêtre.
- L'indemnité est réglée à l'accord ; l'arrivée est programmée à l'ouverture.
- À l'arrivée : vérification du club vendeur, du plafond salarial et
  remboursement de l'indemnité si le joueur n'est plus disponible ou si le
  plafond est atteint.

### VENTES
- Une offre reçue hors fenêtre peut être acceptée.
- Un message `transfer_departure` est programmé à l'ouverture : le joueur
  reste disponible pour le club jusque-là, puis part et le club encaisse
  l'indemnité à cette date.
- À l'ouverture : contrôle du budget acheteur et de l'effectif valide (5
  joueurs minimum) ; annulation propre sinon.

### JOURS LIBRES
- Une signature de joueur libre acceptée hors fenêtre est programmée via
  `transfer_arrival` à l'ouverture ; le joueur reste libre jusque-là.
- Si un autre club le signe avant, la signature est annulée.

### UI
- Le bandeau mercato affiche : « MERCATO FERMÉ • accords possibles •
  changements le JJ/MM/AAAA ».
- Le message final indique « Accord enregistré » et la date effective, au lieu
  d'annoncer une signature immédiate.
- Le joueur n'est pas retiré du terrain pour une vente différée.

### VALIDATION
- Nouveau `tests/test_transfer_window_deferral.py` : offre hors fenêtre
  acceptée, joueur libre + achat + vente programmés au 01/01/2027, frais
  d'achat réglés, puis changements exécutés à l'ouverture.
- `test_transfer_history`, `test_transfer_scouting_ui`, `test_offers_cards`,
  `test_loans`, `test_market_columns`, `test_daily_loop`,
  `test_new_features`, `test_ui_labels_clean` et `test_visual_glitches`
  passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_transfer_windows/`.


---

## Annexe FL - Onglets : style pastille Transferts généralisé, ligne blanche retirée

### STYLE GLOBAL
- `QTabBar::tab` reprend exactement le style de la page Transferts :
  fond acier `#101b2a`, bordure `#26374d`, rayon 8, texte `#9fb0c6`,
  padding 6 × 16, espacement 6, gras 900, letter-spacing 0.5.
- Onglet sélectionné : fond `#1b3045`, bordure `#4f6c8b`, texte `#edf5fc`.
- Survol identique au Transferts ; état désactivé adouci.

### LIGNE BLANCHE
- `QTabWidget::pane` passe en fond transparent, bordure 0, marge haute 6.
- `QTabBar` passe en fond transparent, bordure 0, et `qproperty-drawBase: 0`
  pour supprimer la ligne de base dessinée derrière les onglets.
- Les onglets d'investissement qui avaient un liseré vert local utilisent
  désormais le style global comme les autres.

### PORTÉE
- Finances, Compétitions (Championnat/Coupe/Statistiques/Historique/Palmarès),
  Staff, Entraînement, Transferts, Infrastructure, Centre de formation,
  Profil joueur, historique et sous-onglets héritent du même rendu.

### VALIDATION
- `test_visual_glitches`, `test_ui_labels_clean`, `test_finance_exploitation`,
  `test_competitions_ui`, `test_staff_ui`, `test_training_ui` et
  `test_dashboard_fit` passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_tabs_pills/`.


---

## Annexe FM - Transferts : plus d'Accepter/Refuser après l'arrivée

### CAUSE
- Le message `transfer_arrival` qui confirme l'arrivée était laissé au statut
  `ready` **sans outcome**.
- L'onglet OFFRES interprétait tout message `ready` sans outcome comme
  « RÉPONSE À CONSULTER » et affichait CONTRE / REFUSER / ACCEPTER.
- Le joueur était déjà dans l'effectif, mais le dossier restait actionnable.

### CORRECTIFS
- Une arrivée réussie enregistre désormais `outcome = completed`.
- État dédié `arrival` :
  - arrivée programmée (waiting) : carte « ARRIVÉE PROGRAMMÉE », uniquement
    OUVRIR, aucun bouton de décision ;
  - arrivée confirmée (ready/handled) : « ARRIVÉE CONFIRMÉE », classée close
    et masquée quand les dossiers clos sont cachés ;
  - arrivée annulée : « ARRIVÉE ANNULÉE », classée close.
- Les anciennes sauvegardes avec un `transfer_arrival` ready sans outcome sont
  aussi classées closes : plus de boutons fantômes.

### VALIDATION
- `test_transfer_window_deferral` vérifie :
  - arrivée programmée sans Accepter/Refuser ;
  - après l'ouverture, aucun bouton de décision fantôme ;
  - ancien message ready sans outcome classé clos.
- `test_transfer_history`, `test_offers_cards`, `test_transfer_scouting_ui`,
  `test_daily_loop`, `test_ui_labels_clean` et `test_visual_glitches`
  passent.
- `data/error.log` : **0 octet**.
- Sauvegarde saine : `code_backups/backup_*_known_good_transfer_arrival_clean/`.

## Annexe FN - Performance : navigation instantanée et rafraîchissements ciblés

### CAUSE
- `show_page` terminait par un `refresh_all()` différé : chaque clic de menu
  reconstruisait tout le jeu (effectif, marché, finances, classements, messages)
  alors que rien n'avait changé depuis la dernière action.
- `refresh_all` recalculait en plus des blocs invisibles : exploitation,
  statistiques, prévisualisation de fréquentation, cartes d'entraînement.
- La messagerie reconstruisait sa liste complète à chaque rafraîchissement,
  même quand la page n'était pas affichée.
- Le mode de difficulté était relu en base plusieurs fois par rafraîchissement,
  et l'inférence d'arène relançait ses requêtes même au niveau maximum.

### CORRECTIFS
- **Navigation sans `refresh_all`** : `show_page` ne rafraîchit plus le jeu.
  Les données restent à jour car chaque action (journée, transfert, match,
  réglage) appelle déjà son propre rafraîchissement.
- **Drapeaux « dirty »** par page :
  `_finance_dirty`, `_finance_exploitation_dirty`, `_facility_dirty`,
  `_market_dirty`, `_training_dirty`, `_calendar_dirty`, `_messages_dirty`,
  `_staff_dirty`.
  Une page n'est recalculée qu'à sa première ouverture ou après une action
  qui l'a marquée périmée.
- **Rafraîchissements ciblés** : `_refresh_finance_page`,
  `_refresh_training_page`, `_refresh_calendar_page`, `_refresh_market_page`,
  `_refresh_facility_page`, `_refresh_competitions_page`, `_staff_refresh`.
- **`refresh_all(ui_only=True)`** : le calendrier peut se rafraîchir sans
  marquer Finance / Infrastructure / Marché comme périmés.
- **Entraînement paresseux** : `refresh_training_schedule` ne construit plus
  les cartes Progression et Individuel ; elles sont créées à l'activation de
  leur onglet, puis conservées.
- **Messagerie paresseuse** : la liste n'est reconstruite que si la page est
  visible ; sinon un simple drapeau est posé.
- **Staff** : `_staff_refresh` enveloppe l'implémentation et remet le drapeau
  à zéro ; le calcul complet n'a lieu qu'à l'ouverture ou après une action.
- **Cache du mode de difficulté** : lu une fois par session, invalidé au
  changement d'options.
- **Inférence d'arène** : arrêt immédiat si le niveau courant est déjà 8.

### MESURES (sauvegarde réelle, rendu hors écran)
- Démarrage : `init_db` ~120 ms, `MainWindow` ~1,7 s.
- `refresh_all` : ~125 ms (contre ~350 ms avant la phase).
- Navigation stable (2e passage) : **2 à 7 ms** par page.
- Pages lourdes, premier passage seulement :
  - Entraînement ~47 ms (au lieu de ~950 ms) ;
  - Infrastructure ~127 ms (une fois) ;
  - Transferts ~120 ms (une fois) ;
  - Calendrier ~120 ms (une fois) ;
  - Finances ~28 ms (une fois) ;
  - Staff ~33 ms (une fois) ;
  - Messagerie ~17 ms ;
  - Recherche ~250 ms (une fois), ~8 ms ensuite.
- Total d'un tour complet de 14 pages : ~670 ms au premier passage,
  ~100 ms ensuite (contre ~5 400 ms avant la phase).

### VALIDATION
- Suite complète `python tests\run_tests.py` : **ALL OK**.
- `data\error.log` : **0 octet** après la suite et après les benchmarks.
- `data\active_save.txt` inchangé ; aucune écriture dans les sauvegardes
  utilisateur (tests sur copies TEMP).
- Sauvegarde active : intégrité SQLite `ok`, arène 8/8,
  `facility_max_arena_level = 8`.
- Sauvegarde saine :
  `code_backups/backup_*_known_good_perf_fluid/`.

## Annexe FO - Captures de presentation et finitions reperees a l'ecran

### BESOIN
- Produire un jeu de visuels propre pour presenter FM2027V2 : ecran d'accueil,
  creation de club, 14 pages, tous les onglets et sous-onglets, messagerie,
  centre de match (avant-match, direct, action, rapport).

### INCOHERENCES REPEREES EN CAPTURANT
- La liste « DERNIERES SAUVEGARDES » de l'accueil affichait la date ISO
  (`2033-01-02`) au lieu du format francais.
- Le bouton de lancement du match etait tronque a l'ecran : « VALIDER L' ».

### CORRECTIFS
- Accueil : la date des sauvegardes recentes passe par `fmt_date_fr`, donc
  **JJ/MM/AAAA** comme partout ailleurs.
- Centre de match : libelle court « VALIDER » (le detail reste dans l'infobulle
  « Verifier le cinq de depart avant le coup d'envoi »), plus de troncature.
- Nouvel outil reutilisable : `tests/capture_presentation.py`.
  - capture les 14 pages, les onglets visibles et leurs sous-onglets ;
  - capture la messagerie (boite de reception + dossiers a traiter) ;
  - capture le centre de match (avant-match, direct, action, rapport) ;
  - capture l'accueil et la creation de club ;
  - travaille sur une **copie TEMP** de la sauvegarde active, jamais sur
    `data/active_save.txt` ni sur les sauvegardes utilisateur.

### LIVRABLES
- Dossier `captures_fm2027/` (55 PNG, 1600x1000 sauf le rapport en 1240x920) :
  - `01_ecran_daccueil.png`, `creation_club.png` ;
  - 14 pages numerotees de la Direction sportive au Centre de formation ;
  - onglets Transferts (6), Entrainement (3), Finances (4), Calendrier (3),
    Infrastructure (2 + 3 sous-onglets), Staff (2), Competitions (5 + 5
    sous-onglets) ;
  - messagerie « a traiter », reglages tactiques avances ;
  - centre de match : avant-match, direct, action, rapport de match.
- `index.md` : table des captures.
- `planche_contact_pages.png` : vue d'ensemble des 14 pages.

### VALIDATION
- Regeneration : `python tests\capture_presentation.py [dossier]`.
- Suites ciblees : `date_formats`, `ui_start_render`, `visual_glitches`,
  `match_pitch2d`, `ui_labels_clean`, `splash_sequence` -> **ALL OK**.
- `data/error.log` : **0 octet**.
- Aucune ecriture dans la sauvegarde active (copies TEMP uniquement).

## Annexe FP - Saison test par difficulte et sauvegarde « changement de club »

### TEST : UNE SAISON PAR NIVEAU
- Outil : `tests/sim_season_difficulties.py` (univers neuf a chaque fois,
  Ligue 3, une saison jouee match par match puis transition de saison).
- Niveaux : Facile (creation Facile), Normal (creation Normal),
  Difficile (creation Difficile + mode en jeu Difficile).

| Niveau | Rang | Pts | Buts | Budget debut | Budget fin | Board | Offres |
|---|---|---|---|---|---|---|---|
| Facile | 2e (promotion) | 32 | 47-36 | 1 593 750 € | 2 099 533 € | 79 | 2 |
| Normal | 10e (relegation) | 14 | 33-52 | 1 275 000 € | 1 583 759 € | 65 | 0 |
| Difficile | 9e (relegation) | 17 | 35-53 | 918 000 € | 1 098 385 € | 61 | 0 |

- Les moyens de depart suivent exactement les modificateurs (1,25 / 1,00 /
  0,72) et l'ecart de niveau d'effectif est bien applique.
- Le classement reste une photo d'une seule saison : la variance des matchs
  peut inverser deux niveaux voisins. Le test sert de fumee d'equilibrage,
  pas de preuve statistique.

### BUG CORRIGE : OFFRES DE CLUB
- Un manager en **Ligue 1** ne pouvait jamais recevoir d'offre : la liste des
  clubs candidats ne regardait que les divisions superieures (`cdiv < div`),
  donc vide au sommet de la pyramide.
- Une **relegation** pouvait aussi declencher des offres de clubs plus huppes
  des que la confiance du board depassait 68.
- Correctifs dans `generate_job_offers` :
  - une relegation n'est plus consideree comme une saison « forte » ;
  - si aucun club n'est au-dessus, proposition de **mouvement lateral** parmi
    les six meilleurs clubs de la meme division.

### SAUVEGARDE PREPAREE
- Fichier : `data/saves/test_changement_club_20261030_194018.db`
  (nom de slot « Test - Changement de club »).
- Contenu : Arbot Futsal, saison 8 au 01/07/2033, champion de Ligue 1 la saison
  precedente (48 pts, 71-28), deux offres en attente sur la Direction sportive :
  - **Union Sportive de Rome** (Ligue 1, 2e la saison passee) ;
  - **Amicale Laique de Lisbonne** (Ligue 1, 3e la saison passee).
- Chaque offre propose ACCEPTER LE POSTE / REFUSER. La sauvegarde active et
  `data/active_save.txt` ne sont pas touches : il faut la charger depuis
  CHARGER / SAUVEGARDES.
- Outil : `tests/prepare_club_change_save.py` (copie TEMP, fin de saison,
  transition, ecriture d'une nouvelle sauvegarde, relecture de controle).

### VALIDATION
- `sim_season_difficulties` : **ALL OK** (3 saisons, 0 erreur).
- `prepare_club_change_save` : sauvegarde creee et relue, 2 offres, panneau
  visible.
- Suites : `balance_soak`, `club_swap`, `daily_loop`, `new_features`,
  `ui_start_render`, `date_formats`, `visual_glitches` -> **ALL OK**.
- `data/error.log` : **0 octet**.

### COMPLEMENT
- Nouvelle suite de non-regression : `tests/test_job_offers.py` (ajoutee au
  registre `run_tests.py`).
  - champion de Ligue 1 -> 2 offres laterales dans la meme division ;
  - relegation -> aucune offre ;
  - saison moyenne sans confiance -> aucune offre.
- Acceptation testee sur une **copie** de la sauvegarde preparee :
  Arbot Futsal -> Union Sportive de Rome, budget 6 818 001 €, reputation 92,
  offres videes, integrite SQLite `ok`.

## Annexe FQ - Changement de club : messagerie videe, club neuf et accueil

### DEMANDE
- Vider la messagerie lors d'un changement de club.
- Appliquer les elements du nouveau club (et non ceux du club quitte).
- Ajouter un message de bienvenue.

### CORRECTIFS DANS `change_manager_club`
- **Messagerie remise a zero** : `manager_message`, `manager_message_archive`
  et le journal `news` du club quitte sont supprimes.
- **Elements du club quitte effaces** : chantiers `facility_project`, prets
  bancaires `loan`, sessions d'entrainement et journal d'actions d'effectif.
- **Nouveau club sans heritage** :
  - sponsor (`sponsor_deal`, `sponsor_used_season`) supprime : a ressigner ;
  - centre de formation recale sur le niveau de jeunes du club cible
    (`academy_unlocked` = 1 si `youth_level` >= 6), detections remises a zero ;
  - rival supprime puis recalcule pour le nouveau club ;
  - installations et **plafonds `facility_max_*`** recalcules depuis le profil
    estime du club cible (plus de niveaux 8 herites) ;
  - plans et connaissances IA (`ai_club_plan`, `ai_scout_knowledge`,
    `ai_manager_history`) echanges avec l'ancien club ;
  - objectifs du board recrees pour le nouveau club avant l'accueil.
- **Message de bienvenue** : message persistant `club_news`
  « Bienvenue a <club> » dans la boite de reception (non lu), actualite
  « Nouveau club » sur la Direction sportive, et toast de confirmation.
- **Messagerie re-identifiee** : le rail (nom, adresse, avatar) et l'en-tete
  suivent le nouveau club ; les noms/adresses longs sont elides avec infobulle.
- Toast corrige en `success` (etait `succes`).

### SAUVEGARDE DE TEST
- `data/saves/test_changement_club_20261030_201049.db`
  (slot « Test - Changement de club (v2) »).
- Saison 8 au 01/07/2033, champion de Ligue 1, deux offres :
  Union Sportive de Rome (2e) et Renaissance de Bruxelles (1er).
- Apres ACCEPTER LE POSTE : club, effectif, budget, installations, sponsors,
  centre de formation, messagerie et objectifs basculent sur le nouveau club,
  avec un seul message « Bienvenue ».
- Capture : `captures_fm2027/bienvenue_nouveau_club.png`.

### VALIDATION
- Nouvelle suite `tests/test_club_change_elements.py` :
  - club bascule, messagerie videe + 1 message de bienvenue ;
  - archives/actualites/chantiers/prets effaces ;
  - sponsor, centre de formation, rival, offres remis a zero ;
  - installations et plafonds du nouveau club ;
  - objectif du board et messagerie re-identifiee.
- Suite complete `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.

### COMPLEMENT - INFRASTRUCTURES DU NOUVEAU CLUB
- Les batiments secondaires suivaient encore l'ancien club : location de
  terrains, salle evenementielle, fan zone, laboratoire video, benevoles et
  restaurant. Ils sont desormais estimes depuis le profil du club cible
  (`club_facility_profile`) et ecrits en base au changement de club.
- Bug corrige : la conversion `est.get(col,1) or 1` transformait un `0` en `1`
  et reactivait les drapeaux (VIP, boutique, salle evenementielle) du club
  quitte. Les valeurs `0` sont maintenant conservees.
- La suite `test_club_change_elements` bascule vers un club de **Ligue 4** :
  les niveaux passent bien de 8/8 a 3/3/2 (arene/medical/jeunes), avec
  VIP 0, salle evenementielle 0, video 1, restaurant 1.

## Annexe FR - Fiche club : effectif respire et onglet DERNIERS MATCHS

### DEMANDE
- Meilleur affichage de la fiche des autres clubs.
- Effectif trop a l'etroit.
- Separer les derniers matchs sur un onglet dedie.

### CORRECTIFS
- Fenetre de fiche club agrandie : **1280 x 940** (minimum 1000 x 720).
- Les six indicateurs passent sur **une seule ligne** : budget, effectif,
  bilan, differentiel, forme (5 derniers), top buteur.
- La synthese d'effectif devient une ligne compacte : niveau moyen, age moyen,
  masse salariale, valeur, fins de contrat.
- Cartes joueurs plus denses : hauteur 74 px, avatar 40 px.
- Le tableau « derniers matchs » ne mange plus l'onglet EFFECTIF : celui-ci
  occupe toute la hauteur restante (5 a 6 joueurs visibles d'un coup).
- **Nouvel onglet DERNIERS MATCHS** (tous les clubs) :
  - 10 dernieres rencontres, toutes competitions ;
  - date JJ/MM/AAAA, competition (Jxx / COUPE), domicile, score colore
    (vert victoire, jaune nul, rouge defaite), exterieur ;
  - resume « N match(s) • xV yN zD » et legende.
- Pour les autres clubs, l'onglet EFFECTIF reste l'onglet d'ouverture.

### VALIDATION
- Nouvelle suite `tests/test_club_sheet_ui.py` : taille de la fiche, onglets,
  effectif sans tableau de matchs, onglet DERNIERS MATCHS avec 8 lignes.
- `tests/test_club_sheet_ai.py` mis a jour pour la nouvelle synthese d'effectif
  et l'onglet dedie.
- Suite complete `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.
- Captures : `captures_fm2027/fiche_club_effectif.png` et
  `captures_fm2027/fiche_club_derniers_matchs.png`.

## Annexe FS - Coupe : le bloc REPÈRES suit vraiment les tours

### CAUSE
- Le dénominateur du KPI valait `len(rounds)` : comme les tours sont créés au
  fur et à mesure, il affichait toujours `N/N` (et `1/1` au premier tour).
- Les exemptés étaient annoncés « DU 1ER TOUR » en permanence.
- Le PETIT POUCET rajoutait les exemptés du 1er tour à chaque tour : au moment
  de la finale, 4 clubs éliminés depuis longtemps réapparaissaient comme
  « encore en lice ».
- Après la finale, le statut restait « QUALIFIÉ », la bannière « EN COURS » et
  l'enjeu « VAINQUEUR : 1 000 000 € ».
- À l'ouverture, le tableau affichait « TOUS LES TOURS » et commençait donc
  toujours par les 32es, ce qui donnait l'impression de rester au 1er tour.

### CORRECTIFS
- Nombre total de tours calculé depuis `cup_slots` (64 places -> 6 tours).
  Le KPI affiche désormais `2/6 · 16es`, `3/6 · 8es`, etc.
- Le KPI « MATCHS AU TABLEAU » devient **MATCHS DU TOUR** (nombre de
  confrontations du tour courant).
- À l'ouverture de l'onglet, le filtre se place sur le **tour courant** ; les
  rafraîchissements de fond conservent le filtre choisi par le joueur.
- EXEMPTÉS : « DU 1ER TOUR » avant le 2e tour, puis « D'ENTRÉE (N) : intégrés au
  2e tour ».
- PETIT POUCET : les exemptés ne sont ajoutés qu'au 1er tour ; le tour affiché
  est le tour courant (ou le suivant si le tour vient de se terminer), et le
  nombre de survivants par division est exact.
- Coupe terminée :
  - bannière « SAISON X · TERMINÉE » ;
  - statut « VAINQUEUR » pour le club du manager, sinon « ÉLIMINÉ » ;
  - parcours « vainqueur de la Coupe Inter-Ligue » ou « éliminé · X remporte » ;
  - enjeu « COUPE GAGNÉE · +1 000 000 € » ;
  - repères « COUPE TERMINÉE · VAINQUEUR : X ».

### VALIDATION
- Nouvelle suite `tests/test_cup_reperes.py` : tableau 64 -> 6 tours,
  passage 2/6 puis 3/6, exemptés au 2e tour, survivants du 3e tour = 16,
  finale -> « TERMINÉE » + « VAINQUEUR » + « COUPE TERMINÉE ».
- Suite complète `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.
- Capture : `captures_fm2027/coupe_reperes.png`.

## Annexe FT - Centre de formation : un chantier à la fois, avec délai

### DEMANDE
- Limiter les actions du centre de formation.
- Mettre un temps de développement avant qu'une amélioration soit active.

### CORRECTIFS
- **Un seul chantier de développement à la fois** : lancer une structure ou un
  éducateur bloque les autres cartes (`BLOQUÉ`) jusqu'à la livraison.
- **Délais de livraison** :
  - niveau 1 : **14 jours** ;
  - niveau 2 : **21 jours** ;
  - niveau 3 : **28 jours**.
- Le coût est payé au lancement (ligne de trésorerie « chantier »), mais le
  niveau n'est appliqué qu'à l'échéance.
- Suivi quotidien (`complete_academy_dev_project`) + vérification paresseuse à
  l'ouverture de la page : pas de chantier bloqué si le joueur avance plusieurs
  jours d'un coup.
- UI :
  - carte active : pastille `NIV. 1→2`, statut `Chantier en cours · J-21`,
    bouton `EN COURS` ;
  - autres cartes : `Un chantier est en cours` / `BLOQUÉ` ;
  - en-tête : `... • chantier : École de football J-21`.
- Fin de chantier : actualité + message `club_news`
  « Chantier terminé : ... » et application immédiate du bonus.
- La journée de détection (2/saison, cooldown 14 jours) et les moyens renforcés
  (1/saison) restent les autres actions limitées du centre.
- Le dialogue secondaire de développement affiche le même état de chantier.

### VALIDATION
- Nouvelle suite `tests/test_academy_project.py` : lancement, blocage du
  deuxième chantier, livraison à l'échéance, message, niveau 2 à 21 jours.
- `test_academy_options` et `test_academy_development` adaptés au flux chantier.
- Suite complète `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.
- Capture : `captures_fm2027/centre_formation_chantier.png`.

## Annexe FV - Prêts : suivi, évolution, fiche et fin de prêt

### DEMANDE
- Suivre nos joueurs prêtés.
- Cliquer sur un joueur pour ouvrir sa fiche.
- Voir son évolution.
- Mettre fin au prêt s'il ne joue pas.

### CORRECTIFS
- Nouvel onglet PRÊTS enrichi :
  - colonnes `NIVEAU`, `ÉVOLUTION`, `TEMPS DE JEU` (au lieu du simple compteur
    de matchs) ;
  - `ÉVOLUTION` compare le niveau actuel à la référence
    `player_attr_baseline` de début de saison (`+1 niv.`, `+12 pts`, `stable`) ;
  - `TEMPS DE JEU` affiche `matchs depuis le prêt / matchs du club depuis le
    prêt` pour les nouveaux prêts, et `X m. saison` pour les prêts plus anciens.
- Deux nouvelles colonnes `player.loan_start_matches` et
  `player.loan_start_date`, remplies à la signature du prêt (sortant et
  entrant). Le temps de jeu est donc calculé depuis l'arrivée, sans compter les
  matchs joués avant le prêt.
- Double-clic sur une ligne = **fiche complète du joueur** ; bouton
  `FICHE DU JOUEUR` pour la même action.
- Alerte de sous-utilisation : promesse TITULAIRE = 65 % des matchs du club,
  ROTATION = 35 % (à partir de 3 matchs du club). La cellule passe en rouge
  avec `⚠` et un bandeau indique `N prêt(s) sans temps de jeu`.
- `METTRE FIN AU PRÊT` :
  - prêt sortant qui ne joue pas : rappel immédiat (confirmation) ;
  - prêt sortant qui joue assez : action bloquée avec renvoi vers
    `RAPPELER LE JOUEUR` ;
  - prêt entrant : fin de prêt classique.
- Les anciennes sauvegardes sont migrées automatiquement (colonnes ajoutées,
  valeurs par défaut).

### VALIDATION
- Nouvelle suite `tests/test_loan_tracking.py` : colonnes, évolution, temps de
  jeu, double-clic fiche, fin de prêt si le joueur ne joue pas, blocage s'il
  joue, fin de prêt entrant.
- Suite complète `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.
- Capture : `captures_fm2027/prets_suivi.png`.

## Annexe FW - Messagerie : badge leger, notifications sans charger la page

### CAUSE
- Le badge etait calcule a partir des 40 messages `waiting/ready` charges par
  `refresh_all`. Ces 40 lignes etaient majoritairement des rapports de scouting,
  filtres ensuite de la liste : le compteur tombait a 0 et le badge restait
  cache.
- Depuis la navigation paresseuse, la page Messagerie n'est plus reconstruite
  hors écran : sans compteur dedie, plus aucune notification visible.

### CORRECTIF
- `message_badge_count()` : une seule requete `COUNT(*)` sur les messages non
  lus, sans charger la liste ni les widgets. Les catégories masquées sont
  exclues (`scout_report`, et `media` si l'option est coupee), comme dans la
  boite de reception.
- `_apply_message_badges()` met a jour la pastille de la barre laterale et celle
  du compte messagerie, sans toucher a la liste.
- `refresh_message_badges()` est appele :
  - par un **timer leger de 30 s** ;
  - apres chaque `refresh_all` / journee ;
  - a l'ouverture de la Messagerie (meme compteur complet).
- La page n'est toujours PAS chargee pour afficher la notification : le drapeau
  `_messages_dirty` reste arme jusqu'a son ouverture.

### VALIDATION
- Nouvelle suite `tests/test_message_badges.py` :
  - 2 infos + 5 rapports scouting non lus -> badge `2` (scouting ignore) ;
  - badge mis a jour sans ouvrir la messagerie ;
  - `_messages_dirty` reste vrai ;
  - timer de 30 s ;
  - ouverture de la messagerie -> compteur synchronise.
- Suite complete `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.
- Capture : `captures_fm2027/notif_messagerie.png`.

## Annexe FX - Ventes différées : plus d'offres sur un joueur déjà vendu

### CAUSE
- `generate_transfer_interest` excluait seulement les joueurs ayant déjà une
  offre de vente active. Un joueur dont le départ était programmé au 01/07
  restait donc ciblable : de nouvelles offres apparaissaient.
- L'acceptation d'une vente ne vérifiait pas qu'un départ était déjà programmé :
  un même joueur pouvait accumuler plusieurs `transfer_departure` (3 pour un
  joueur dans la sauvegarde active).
- Les anciennes offres restaient au statut `ready` dans l'onglet OFFRES.

### CORRECTIF
- `pending_departure_ids()` : liste des joueurs avec un départ déjà programmé.
- `repair_pending_departures()` :
  - ne conserve qu'un seul départ par joueur (le premier accord),
  - classe les doublons (`duplicate`),
  - classe toutes les offres de vente encore ouvertes (`already_sold`),
  - retire le joueur de la liste des transferts.
- Le nettoyage tourne au chargement (une fois par session) et à chaque ouverture
  de l'onglet OFFRES.
- `generate_transfer_interest` exclut désormais ces joueurs (offres listées et
  spontanées).
- Accepter une offre sur un joueur déjà vendu ne crée plus un second départ :
  l'offre est classée et un message l'explique.

### VALIDATION SUR LA SAUVEGARDE ACTIVE (copie)
- 7 départs en attente -> **5 départs uniques** (doublons classés).
- 4 offres fantômes sur ces joueurs -> **0**.
- Joueurs concernés retirés de la liste des transferts.
- Aucune écriture dans la vraie sauvegarde : réparation appliquée à l'ouverture.

### TESTS
- Nouvelle suite `tests/test_sold_player_offers.py` : doublon de départ,
  offres classées, joueur retiré de la liste, offre tardive refusée et classée.
- Suite complète `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.

## Annexe FY - Coupe : message de bilan du parcours et primes

### DEMANDE
- Recevoir un message retraçant le parcours de coupe.
- Avoir un récapitulatif et l'argent gagné.

### CORRECTIF
- `send_cup_recap()` construit un message unique par saison avec :
  - le parcours tour par tour (domicile/exterieur, adversaire, score, V/D) ;
  - le statut final : VAINQUEUR ou ÉLIMINÉ au tour X ;
  - le total des primes du parcours, dont le 1 000 000 € du titre.
- Envoi automatique :
  - à l'élimination (match de coupe perdu) ;
  - a la victoire en finale ;
  - vérification paresseuse `ensure_cup_recap()` au chargement et a l'ouverture
    de l'onglet COUPE, pour les sauvegardes ou la coupe est déjà terminée.
- Un drapeau `cup_recap_<saison>` garantit un seul message.
- Le panneau REPÈRES affiche aussi `PRIMES DU PARCOURS : X €` en permanence.

### VALIDATION SUR LA SAUVEGARDE ACTIVE (copie)
- Coupe saison 7 déjà terminée : le message est généré au chargement.
- Parcours complet affiche (32es -> finale), statut VAINQUEUR.
- Total : **1 700 000 €** (6 primes de tour + 1 000 000 € de titre).
- Un seul message créé, meme apres plusieurs rafraîchissements.

### TESTS
- `tests/test_cup_reperes.py` vérifie désormais le message de bilan, son
  contenu (parcours + primes) et l'absence de doublon.
- Suite complete `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.
- Capture : `captures_fm2027/coupe_bilan_message.png`.

## Annexe FZ - Marché : le tri porte sur tout le marché (30/10/2026)

### DEMANDE
- En triant le marché (ex. POTENTIEL), les meilleurs profils apparaissaient en
  page 3 : il fallait changer de page pour les voir alors qu'on avait trié.

### CAUSE
- La pagination découpait d'abord `filtered` en pages de 20, puis
  `QTableWidget.sortItems()` triait **uniquement les 20 lignes affichées**.
- Le tri Qt restait actif : un clic d'en-tête réordonnait la page courante sans
  recharger le marché.

### CORRECTIF
- `refresh_market_only()` trie désormais **toute la liste filtrée** avant la
  pagination, via `_market_sorted_rows()` + `_market_sort_key()` (mêmes valeurs
  de tri que le tableau : niveau, potentiel, forme, valeur, scout, etc.).
- Ordre : valeurs connues d'abord (asc/desc selon l'en-tête), puis colonnes
  texte (nom, club, poste, nationalité), puis valeurs inconnues en fin de liste.
- Tri Qt désactivé (`setSortingEnabled(False)`) pour éviter le double tri ;
  `_market_header_clicked()` gère le clic d'en-tête : bascule asc/desc,
  affiche la flèche (`setSortIndicator`) et **revient page 1**.
- L'ordre par défaut du marché (libres puis listés puis valeur) est conservé
  tant qu'aucun en-tête n'a été cliqué.

### VALIDATION
- Sauvegarde active (copie TEMP) : 736 joueurs, 37 pages.
- Tri POTENTIEL décroissant : les 5 premiers (20/20) sont en page 1.
- Tri ÂGE décroissant : 39, 38, 38… en page 1 ; la page 2 continue l'ordre.
- Tri conservé après changement de page et rafraîchissement.
- Capture : `data/apercu_marche_tri_potentiel.png`.

### TESTS
- Nouvelle suite `tests/test_market_sort.py` (tri global, pagination, retour
  page 1, ordre par défaut) branchée dans `tests/run_tests.py`.
- Suite complète `python tests\run_tests.py` : **ALL OK**.
- `data/error.log` : **0 octet**.

## Annexe GA - Offres de club : message SECRET / privé (30/10/2026)

### DEMANDE
- Quand un club veut recruter le manager (propositions de changement de club),
  recevoir **en plus** un message privé, du genre SECRET / confidentiel.

### MISE EN PLACE
- Nouveau type de message `job_offer` :
  - titre `🔒 SECRET — <Club> veut vous recruter` ;
  - corps « CONFIDENTIEL — ne pas diffuser. » + club, ligue, projet, marche à
    suivre (répondre dans Direction sportive) et rappel que décliner ne casse
    rien ;
  - expéditeur = le club, adresse `secret@<club>.fm` ;
  - badge `SE` doré et libellé « SECRET • OFFRE DE CLUB » ;
  - pastille d'état **CONFIDENTIEL** dans la lecture du message.
- Nouvelle famille de messagerie **Carrière** (`job_offer`), avec pastille de
  compteur, dossier dédié et option `msg_cat_carriere` dans Options →
  MESSAGERIE (« Offres de club (SECRET) »).
- Bouton **VOIR LES OFFRES DE CLUB** dans le message : ouvre la Direction
  sportive (panneau OFFRES DE CLUB où l'on accepte ou refuse).
- Génération dans `generate_job_offers()` via `_notify_job_offers()` :
  - un message par club recruteur, créé en même temps que la news publique ;
  - **une seule vague par saison** (méta `job_offer_notified`) : pas de doublon
    si la génération repasse ;
  - refuser une offre (`_decline_job_offer`) clôt son message
    (`status='handled'`, lu) et rafraîchit la boîte.
- Sauvegardes existantes : `refresh_job_offers()` crée à la volée les messages
  SECRET manquants pour les offres déjà en attente (aucun doublon).

### VALIDATION
- Sauvegarde de test (Ligue 1, champion) : 2 offres → 2 messages SECRET.
- Sauvegarde active (copie) : 2 offres déjà en attente (Rome, Milan) → les 2
  messages SECRET apparaissent à l'ouverture, sans doublon au rafraîchissement.
- Dossier Carrière : 2 messages, 2 non lus ; lecture = badge CONFIDENTIEL +
  bouton VOIR LES OFFRES DE CLUB.
- Refus : le message lié passe en « traité », l'offre disparaît du panneau.
- Capture : `data/apercu_message_secret.png`.

### TESTS
- `tests/test_job_offers.py` étendu : création des messages, contenu SECRET,
  absence de doublon, famille `carriere`, badge `SE`, clôture au refus.
- `tests/test_messaging_ui.py` mis à jour : 7 familles d'options, présence de
  `msg_cat_carriere` (coché par défaut).
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GB - Moteur de match v2 : mentalités, dynamique et réalisme (31/10/2026)

### DEMANDE
- Analyser en profondeur le moteur entre les équipes, exploiter le maximum de
  stats et de réglages, pousser le réalisme, garder de l'aléatoire et de la
  surprise, et faire en sorte que **les mentalités se ressentent** en jeu.

### ANALYSE
- Document complet : `ANALYSE_MOTEUR_MATCH.md` (architecture, ce qui était
  modélisé, les 10 manques, le plan v2, les mesures).

### CORRECTIFS
- **Identité tactique complète** (`club_profiles.py`) : chaque profil de club
  reçoit mentalité, hauteur de bloc, largeur, axe de jeu et discipline, en plus
  du style/formation/pressing/tempo. `identity_for_club()` remplace
  `style_for_club()` dans `opponent_tactical_identity()` (les 4 clés
  historiques restent identiques).
- **Moteur IA v2** (`match_engine.py`) :
  - forme du jour (moral + condition + hasard), arbitre tiré par match ;
  - possession pondérée (passe, style, pressing, tempo, fatigue, momentum) ;
  - duel individuel porteur/défenseur à chaque séquence (les stars pèsent) ;
  - occasion nette / normale / spéculative avec conversions distinctes ;
  - erreur de gardien, frappe déviée, corner, 6e faute → 10 m, blessures en match ;  - fautes liées à la discipline et au pressing, cartons liés à l'arbitre,
    **rouge = 2 minutes à 4** avec vrai malus ;
  - momentum (buts, grosses occasions) et effet du score dans le money-time ;
  - **fatigue en direct** (pressing/tempo se paient, endurance amortit) ;
  - notes, cartons, buts, passes et fatigue cohérents avec le déroulé.
- **Moteur manager** (`app.py`) : la mentalité devient un arbitrage symétrique
  (Offensive +6 % attaque / −4,5 % défense / conversion +3 % ; Prudente
  −4,5 % attaque / +5 % défense / conversion −3 %), appliqué aussi à l'IA.
  Gestion de score des 8 dernières minutes selon la mentalité, momentum amplifié
  pour l'offensive et amorti pour la prudente.

### VALIDATION
- 400 matchs/scénario : équipes égales **4,69 buts/match**, domicile **48 %**,
  nul 15 %, extérieur 37 % ; +20 points de niveau → **75 %** de victoires mais
  **11,5 %** d'exploits.
- Mentalités à niveau égal : offensive **2,75** marqués / **2,44** encaissés ;
  prudente **2,60** / **2,08** — aucune n'est dominante.
- Discipline : 2,5 cartons/match, 0,13 rouge/match.
- Soak 599 matchs : **4,82 buts/match**, 0 erreur, `error.log` 0 octet.

### TESTS
- Nouvelle suite `tests/test_match_engine_v2.py` (déterminisme, domicile,
  hiérarchie, buts/match, mentalités, discipline, rapport) branchée dans
  `tests/run_tests.py`.
- `tests/test_ai_profiles.py` adapté à l'identité enrichie (les 4 clés
  historiques restent vérifiées).
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GC - Rendu 2D fluide et lisible (31/10/2026)

### DEMANDE
- Rendre le terrain 2D plus fluide, « comme un vrai match de futsal »,
  améliorer la retranscription des textes et supprimer les sauts brusques
  entre temps réel et actions.

### CORRECTIFS (`match_pitch2d.py`)
- **Course lissée** : chaque pion a une vitesse (`vx/vy`) et une accélération ;
  plus de changement de direction instantané, les trajectoires décrivent des
  courbes (freinage à l'arrivée inclus).
- **Ballon physique** : vitesse, inertie, impulsions de frappe/passe, conduite
  de balle sur le porteur, ombre portée et **traînée** sur les actions vives.
- **Porteur réaliste** : le porteur est le joueur le plus proche du ballon (et
  non plus un index qui tournait) ; sur une passe, le ballon vise **le joueur
  nommé** dans le détail (« Cissé → Roussel »).
- **Cadence adaptative** : `set_pace(intervalle_ms)` raccourcit les verrous
  d'action quand la simulation accélère (1× → 5×), pour que le ballon suive
  toujours l'action au lieu de sauter d'une cible à l'autre.
- **Textes** : libellés d'action enrichis (TIR CADRÉ, RÉCUPÉRATION,
  INTERCEPTION, CARTON JAUNE/ROUGE, 10 M, TEMPS MORT, CONSIGNE…), pastille
  d'action en **pilule arrondie** (couleur du club, détail sur deux lignes,
  fondu entrée/sortie), overlay AVANT-MATCH / MI-TEMPS / FIN DU MATCH en pilule.
- **Popup BUT** recalibrée : plus compacte, descendue sous le centre, le
  terrain et les joueurs restent visibles pendant la célébration.
- **Changement de côté / remplacement** : vitesses remises à zéro pour éviter
  les glissades fantômes.

### VALIDATION
- 3 captures successives (220 ms d'écart) : ballon et joueurs avancent en
  continu, aucun saut (pas max mesuré 0,064 sur une frappe).
- 5× : `pace_k = 0,35`, match joué sans erreur, ballon toujours sur l'action.
- Captures : `data/apercu_pitch_1..3.png`, `data/apercu_pitch_5x.png`.

### TESTS
- Nouvelle suite `tests/test_pitch_flow.py` (vitesse bornée joueurs/ballon,
  cadence 1×/5×, passe nommée, rendu sans exception) branchée dans
  `tests/run_tests.py`.
- `test_pitch_render.py` et `test_visual_glitches.py` inchangés et verts.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GD - Audit de jeu : 6 divisions, styles et scénarios (31/10/2026)

### DEMANDE
- Lancer des tests de jeu pour trouver des bugs et les corriger, sur
  différentes divisions et différents styles de club.

### MATRICE JOUÉE
| Division | Durée | Matchs manager | Transition | Résultat |
|---|---|---|---|---|
| L1 | 400 j (2 saisons) | 26 | 1 | OK |
| L2 | 300 j | 19 | 1 | OK |
| L3 | 300 j | 19 | 1 | OK |
| L4 | 300 j | 19 | 1 | OK |
| L5 | 300 j | 19 | 1 | OK |
| L6 | 400 j (2 saisons) | 26 | 1 | OK |

- Les 7 profils IA sont présents dans chaque univers (Bâtisseur, Formateur,
  Guerrier, Opportuniste, Riche, Spectacle, Économe) et leurs identités
  complètes sont lues par le moteur.

### INVARIANTS VÉRIFIÉS (tous les 6 jours + fin de saison)
- matchs joués avec score valide, aucun score négatif ;
- classements : joués = V+N+D, points = 3V+N, GF = GA par division ;
- calendrier sans doublon, coupe sans match nul, finale unique et jouée ;
- archives : 10 clubs/division, rangs 1→10 uniques ;
- montées/descentes (2 par division) réellement appliquées et primes versées ;
- classements remis à zéro + nouveau calendrier après clôture ;
- effectifs 5-30, numéros de maillot uniques, joueurs sans club orphelins ;
- prêts expirés rentrés, budgets > -50 M€, messagerie < 900 messages ;
- buts/match par division entre 1,8 et 8,0 ; pas plus de 35 % de 0-0 ;
- `error.log` : **0 octet**.

### SCÉNARIOS EXTRÊMES (`tests/audit_scenarios.py`, dans la suite)
- **Forfait** : club IA décimé (tous blessés) + aucun libre recrutable →
  défaite 0-3, classement adverse +3, rapport « forfait », effectif conservé ;
- **Deux forfaits consécutifs** : aucun crash ;
- **Changement de club en cours de saison** : ids uniques, une seule ligne de
  classement par club, effectif 5-30, puis match joué normalement (2-5) sans
  erreur.

### RÉSULTAT
- Aucune anomalie fonctionnelle détectée sur ces parcours.
- Un défaut du **harnais** d'audit a été corrigé (la boucle d'avance de
  calendrier s'arrêtait un jour avant la date du match).
- `tests/audit_gameplay.py` (long) et `tests/audit_scenarios.py` (court, intégré
  à `run_tests.py`) restent disponibles pour les prochaines sessions.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

### SCÉNARIOS PROFONDS (`tests/audit_deep.py`)
- **3 changements de club successifs** (L1, puis L5, puis L2) : ids uniques,
  un seul club id=1, effectif 11-13, classements non dupliqués, calendrier
  présent, et un match joué après chaque bascule.
- **Faillite forcée** (budget -4 M€, confiance 15) sur 160 jours :
  - alerte « Trésorerie négative » au 1er jour rouge ;
  - **Plan de redressement** au 60e jour rouge (joueur le plus cher mis en vente) ;
  - remontée temporaire au vert → compteur remis à zéro, puis nouvelle série ;
  - effectif jamais sous 8, aucune exception, `error.log` 0.

### BUG TROUVÉ ET CORRIGÉ — fil d'actualité saturé par le marché
- Constat : 84-87 % des news étaient « Marché des transferts » (listings,
  signatures de libres et transferts IA), ce qui masquait les news utiles
  (trésorerie, coupe, saison) et polluait les « faits marquants » du bilan.
- Correctif :
  - `ai_finance._market_news()` : **2 news marché par jour maximum**, partagées
    entre listings, signatures de libres et transferts ;
  - listings annoncés seulement au-dessus de 60 k€ ; transferts seulement
    au-dessus de 50 k€ ou si l'acheteur a une réputation ≥ 60 ;
  - le bilan de saison exclut les news « Marché des transferts » de ses
    faits marquants.
- Après correctif : **58 %** de news marché (au lieu de 87 %), news financières
  de nouveau visibles dans le fil.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GE - Chargement, Options et Aide (31/10/2026)

### BUG D'AFFICHAGE — « Saison SAISON 6 » dans Charger une partie
- Cause : le nom de sauvegarde était pré-rempli avec
  `"{club} - Saison {self.season_label...}"` où l'étiquette contenait déjà
  « SAISON 8 » → « Arbot Futsal - Saison SAISON 6 », figé pour toujours.
- Correctifs :
  - `save_display_name()` nettoie le nom affiché (retire « Saison SAISON N »,
    « - Saison N ») et garde un éventuel nom personnalisé ;
  - le pré-remplissage « Enregistrer sous » n'extrait plus que le **numéro**
    de saison (« Arbot Futsal - Saison 8 ») ;
  - le nom de club est utilisé comme repli si le nom nettoyé est vide.

### CHARGER UNE PARTIE — plus lisible
- Fenêtre 720×560, en-tête et sous-titre explicites, rappel « double-clic ».
- Chaque sauvegarde affiche **3 lignes** :
  1. nom nettoyé + pastille `PARTIE ACTIVE` ;
  2. `LIGUE 1 • SAISON 8 • J1 • 31/07/2033` ;
  3. `166 match(s) • 96V 20N 10D • sauv. 31/10 12:22`.
- Icônes d'écusson 40 px, liste sobre (fond transparent, sélection en carte).
- Plus de doublon de saison : la saison affichée est **celle du fichier**.

### OPTIONS — finition sobre
- Fond plat, cartes discrètes, bordures fines.
- Onglets **soulignés** (APPARENCE / MESSAGERIE / AIDE) au lieu de boîtes.
- En-tête plus compact, bouton principal plat, moins de dégradés.

### AIDE — 4 nouveaux sujets (26 → 30)
- **Mentalités : doser le risque** (attaque/défense/conversion, momentum,
  money-time).
- **Lire le terrain 2D** (pions, traînée, pilule d'action, popup but, vitesses
  1×-5×, pause/mi-temps).
- **Offres de club et messages SECRET** (news publique vs message confidentiel,
  accepter/refuser, conséquences).
- **Trésorerie négative : embargo et redressement** (alerte, plan à 60 jours,
  noyau de 8, retour au vert, primes).

### VALIDATION
- Captures : `data/apercu_charger_partie.png` (nom « Arbot Futsal », SAISON 8),
  `data/apercu_options.png`, `data/apercu_aide.png` (30 sujets).
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GF - Effectif, fins de contrat et pré-contrats (31/10/2026)

### DEMANDE
- L'état de l'effectif n'est pas bien filtré / lisible.
- Aucune offre reçue pour les joueurs à 1 an de contrat.
- Pas de visibilité des pré-contrats signés dans Transferts.
- Les pré-contrats doivent être possibles au mercato d'hiver (6 mois restants).

### CORRECTIFS
- **Colonne ÉTAT** : elle n'affichait qu'un point de couleur (texte vide).
  Elle affiche maintenant `OK`, `FATIGUÉ`, `SUSPENDU`, `BLESSÉ` ou `MARCHÉ`,
  avec le point de couleur et une largeur dédiée (92 px).
- **Filtres Effectif** : `Tout l'effectif`, `Disponibles`, `Fatigués`, `Blessés`,
  `Suspendus`, `Sur le marché`, `Fin de contrat`. L'état d'un joueur listé est
  désormais `MARCHÉ` pour que le filtre et la colonne racontent la même chose.
- **Offres pour les fins de contrat** : `generate_transfer_interest()` cible
  aussi les joueurs du club à **1 an de contrat**, même non listés
  (~7 %/jour, 10 % en difficile), avec une indemnité décotée (55-85 % de la
  valeur). Le dossier `transfer_sale` est marqué `expiring: true` et le message
  explique « à un an de la fin de son contrat ».
- **Pré-contrats** :
  - la règle est explicite : possible pendant la **dernière année** de contrat,
    donc au **mercato d'hiver à 6 mois** (fenêtre 1-31 janvier) ;
  - bouton `PRÉ-CONTRAT • fin de contrat` ajouté au panneau du marché (visible
    seulement pour un joueur éligible) en plus de la fiche joueur ;
  - message d'erreur clarifié pour un contrat > 1 an.
- **Visibilité** : bandeau `ARRIVÉES PRÉVUES • N PRÉ-CONTRAT(S)` en haut de
  l'onglet OFFRES, avec une carte par joueur (poste, club quitté, salaire,
  durée). Il disparaît quand aucun pré-contrat n'est signé.

### VALIDATION
- Effectif : 22 joueurs, filtres Blessés/Suspendus/Marché/Fatigués renvoient
  chacun la bonne ligne, colonne ÉTAT lisible.
- Hiver (15/01/2027) : pré-contrat accepté pour un contrat à 1 an, refusé à 2 ans.
- OFFRES : bandeau visible avec 2 cartes.
- Offres IA : une offre « fin de contrat » générée sur l'échantillon.
- Captures : `data/apercu_effectif_etats.png`, `data/apercu_precontrats.png`.

### TESTS
- Nouvelle suite `tests/test_transfer_contracts.py` branchée dans
  `tests/run_tests.py` (états/filtres, pré-contrat hiver, bandeau, offre IA).
- `tests/test_visual_glitches.py` : colonnes de l'effectif de nouveau
  **Interactive** (redimensionnables) après l'ajout de la colonne ÉTAT.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GG - Objectifs du board explicites (31/10/2026)

### DEMANDE
- « Objectif du board, jeunes 0/2 : comment c'est calculé ? Il faut peut-être
  quelque chose de plus parlant. »

### CALCUL EXACT
- Compteur : `SELECT COUNT(*) FROM player WHERE club_id=1 AND age<=21
  AND season_matches>=3` (retirés/libres exclus par construction : ils ne sont
  plus `club_id=1`).
- Cible : `board_objective_youth` = **2** (3 en mode difficile).
- Un U21 avec 1 ou 2 matchs ne compte donc pas encore.

### CORRECTIFS UI
- Pastille renommée `JEUNES (U21) • 1/2` (au lieu de `JEUNES • 1/2`).
- Infobulle détaillée : règle, joueurs validés / cible, nombre d'U21 dans
  l'effectif, et le meilleur jeune avec son nombre de matchs.
- Sous-ligne visible sous les pastilles : `Saison N • ambition (top X) •
  jeunes U21 avec au moins 3 matchs : 1/2 • confiance 79 %`.
- Panneau passé en deux lignes (pastilles au-dessus, explication en dessous)
  pour rester lisible à 1000 px de large.
- Message d'avertissement du board reformulé avec la même règle.
- Aide : nouveau sujet `objectifs-board` (31 sujets au total) avec tableau
  pastille / mesure / condition de réussite et l'exemple `0/2`.

### VALIDATION
- Scénario : 1 U21 à 4 matchs + 1 U21 à 2 matchs → chip `⚠ JEUNES (U21) • 1/2`,
  infobulle `Validé(s) : 1/2 • U21 dans l'effectif : 4 • Meilleur : Héldon Brito
  (4 match(s))`, sous-ligne `jeunes U21 avec au moins 3 matchs : 1/2`.
- Capture : `data/apercu_dashboard_objectifs.png`
  (copiée dans `Documents\Projet par défaut\apercu_ui\`).
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GH - Entraînement individuel et progression lisibles (02/11/2026)

### DEMANDE
- « Je veux encore plus de clarté / visibilité sur l'entraînement individuel et la
  progression, c'est encore trop usine à gaz. »

### RÈGLES RENDUES EXPLICITES
- Un joueur suit **un** attribut prioritaire :
  - `FOCUS` = ton choix, il pèse **×2,2** dans la séance en plus du plan collectif ;
  - `AUTO` = attribut prioritaire du poste (gardien → arrêts, défenseur → défense,
    ailier → technique, pivot → finition, universel → passe).
- `PLAFOND` = niveau ≈ potentiel : plus aucun point à gagner.
- « Points gagnés » = **somme des deltas positifs** depuis le début de saison
  (les baisses de fatigue/matchs ne viennent plus annuler les gains).

### CORRECTIFS UI
- **INDIVIDUEL**
  - légende pleine largeur : `FOCUS = ton choix (×2,2) • AUTO = poste • PLAFOND = potentiel atteint` ;
  - chips : `JOUEURS`, `FOCUS MANUELS`, `AUTO`, `PLAFOND`, `30 J : +N PTS` ;
  - filtre : `Tous / Focus manuels / Auto / Plafond atteint / Sans gain sur 30 j` ;
  - chaque carte dit sa marge (`reste 3,0 pt avant le plafond` ou `plafond atteint`),
    affiche un état `EN HAUSSE / EN ATTENTE / PLAFOND`, le total 30 jours et la date
    du dernier gain positif.
- **PROGRESSION**
  - une seule barre : **niveau actuel sur potentiel** (`12 / 16`) au lieu de deux barres ;
  - état `EN HAUSSE / STABLE / PLAFOND` par carte ;
  - ligne `INFO` : dernière progression + marge restante ;
  - pastilles `SAISON` = gains en vert ; les baisses sont regroupées dans une pastille
    neutre `↓ END −1` (infobulle qui explique la fatigue/les matchs) ;
  - filtre : `Tous / En progression / Plafond atteint / Sans évolution` ;
  - KPI `MEILLEURE MONTÉE` affiche `+N PTS`, le nom du joueur passe en infobulle.
- **Aide** : sujet `Entraînement et progression` réécrit (FOCUS/AUTO, plafond, lecture
  d'une carte, filtres, que faire quand un joueur stagne).

### BUGS CORRIGÉS AU PASSAGE
- `tot30` additionnait gains et pertes : un joueur à `TEC +1` et `END −1` affichait
  `0 PT` et disparaissait du filtre « En progression ». Il ne somme plus que les gains.
- `refresh_training_evolution` recevait l'entier de `currentIndexChanged` et le prenait
  pour une date → fenêtre de saison erronée au changement de filtre.
- « Dernier gain » se basait sur le dernier log, y compris une baisse : il ne considère
  plus que les deltas positifs.

### VALIDATION
- Cartes : marge/plafond visibles, états cohérents, infobulles détaillées.
- Filtres testés : manuels 1 / auto 11 ; progression 8/12, plafond 4, sans évolution 4.
- Captures : `data/apercu_entrainement_individuel.png`,
  `data/apercu_entrainement_progression.png`
  (copiées dans `Documents\Projet par défaut\apercu_ui\`).
- `tests/test_training_ui.py` étendu : filtres INDIVIDUEL et PROGRESSION, marge/plafond,
  pastille de plafond. Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GI - Vérification des bugs potentiels (02/11/2026)

### DEMANDE
- « Vérifie les bugs potentiels. »

### BUGS RÉELS TROUVÉS ET CORRIGÉS
1. **Pré-contrats : cartes dupliquées.** `deleteLater()` n'est pas traité tant que
   la boucle d'événements n'a pas repris : trois rafraîchissements laissaient 8 fiches
   visibles au lieu de 2. Les widgets sont maintenant détachés (`setParent(None)`)
   avant suppression. Vérifié : 3 rafraîchissements → 2 fiches, aucun doublon.
2. **Compteurs INDIVIDUEL figés.** `_update_training_indiv_summary()` sortait
   immédiatement sur `training_indiv_summary`, un attribut qui n'existe pas : passer un
   joueur de AUTO à FOCUS ne mettait pas les chips à jour. Garde supprimée ; les
   compteurs se mettent à jour, et le total affiche le filtre (`3 / 12 JOUEURS`).
3. **Changement de focus sous filtre.** Un joueur passé de FOCUS à AUTO restait affiché
   dans le filtre « Auto (poste) ». Un rafraîchissement différé (`QTimer.singleShot`)
   réévalue le filtre après la sélection.
4. **Filtre vide muet.** Zone blanche sans explication. Message ajouté sur les deux
   onglets : « Aucun joueur ne correspond à ce filtre. ».
5. **Point d'état incohérent dans l'effectif.** Un joueur listé ET fatigué montrait un
   point orange alors que la colonne disait `MARCHÉ`. Le violet (marché) est prioritaire,
   sauf blessure/suspension (rouge).
6. **Offres « fin de contrat ».** Un club pouvait proposer une indemnité pour un joueur
   ayant déjà signé un pré-contrat ailleurs. Les joueurs `precontract_club>0` sont exclus.
7. **Bandeau pré-contrats > 6.** Seules 6 fiches étaient affichées sans le dire.
   Ajout de `+N autre(s) — voir la messagerie`.
8. **Infobulle board jeunes.** « Meilleur : X (0 match) » s'affichait alors que personne
   n'avait encore joué : messages adaptés (aucun U21 dans l'effectif / aucun U21 à 3 matchs).
9. **Toolbar entraînement illisible en fenêtre réduite (1000 px).** Titre tronqué,
   chips coupées, combo vide. Les deux toolbars passent en 3 lignes :
   titre + filtre + actions / légende / compteurs.
10. **Infobulle des baisses.** Elle parlait de matchs/fatigue ; la baisse d'`END` vient
    de l'inactivité (endurance −1). Formulation corrigée.

### SONDE DE RÉGRESSION (exécutée)
- Filtres vides, changements rapides de filtre (pas de doublon), focus sous filtre.
- 20 jours d'entraînement : `points gagnés = somme des deltas positifs`, pertes suivies
  à part, aucun total négatif.
- Pré-contrats : 3 rafraîchissements → aucune fiche en double.
- Board sans U21 : `0/2` et infobulle adaptée.
- `data/error.log` : 0 octet après la sonde.

### VALIDATION
- `tests/test_training_ui.py` : ajout de l'état vide (aucune carte, message visible,
  compteur `0 / N`).
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GJ - Campagne de tests approfondis (02/11/2026)

### DEMANDE
- « Continue les tests. »

### NOUVEAUX TESTS
- **`tests/test_precontract_season.py`** (branché dans `run_tests.py`) :
  pré-contrats de bout en bout — signature au mercato d'hiver, clôture de saison,
  arrivée réelle au club, durée et salaire respectés, nettoyage des champs, historique,
  bandeau OFFRES vidé. Couvre aussi les deux annulations : joueur transféré dans un
  autre club, joueur qui prolonge. Vérifie qu'un joueur pré-signé n'est plus ciblé par
  les offres « fin de contrat ».
- **`tests/audit_training_soak.py`** (audit long, hors suite) : 60 jours de séances
  « Défense », moitié de l'effectif en focus manuel. Vérifie les plafonds de potentiel
  (aucun attribut ne dépasse, aucun gain au-delà du plafond), les bornes forme/moral,
  l'absence de blessures négatives, la cohérence KPI = gains positifs, et le ratio
  d'efficacité du focus (×2,2).

### RÉSULTATS
- **Pré-contrats** : 3 signés → 1 arrivée effective, 2 annulations correctes,
  contrat net 2 ans / 2 100 €, bandeau vidé, `error.log` 0.
- **Soak entraînement** : 60 jours, **21 gains** et 27 pertes (inactivité, par design),
  KPI `21 PTS` cohérent, ratio focus/auto **2,20**, plafonds respectés.
- **`audit_deep.py`** : 3 changements de club successifs + faillite forcée (budget
  −3,85 M€, 147 jours rouges, 56 % de news marché) → **ALL OK**.
- **`audit_gameplay.py`** : 6 divisions × 116 jours, 8 matchs manager par division.
  Aucune anomalie d'invariant (scores, classements, calendrier, coupe, effectifs,
  maillots, finances, messages, prêts, distributions de buts). Profils IA stables
  (7 profils représentés). `error.log` 0 à chaque division.

### NOTE TECHNIQUE
- Les seuls deltas de journal autres que ±1 pour le club sont les **+2 de
  l'entraînement des clubs IA** (`process_ai_training`) ; le soak vérifie donc ±1
  uniquement pour les joueurs du club 1.

### VALIDATION
- Suite complète (avec `test_precontract_season.py`) : **ALL OK** ·
  `data/error.log` : **0 octet**.

## Annexe GK - Processus de transfert et concurrence entre clubs (02/11/2026)

### DEMANDE
- « Process transfert : teste bien, et surtout la concurrence entre les clubs. »

### BUG RÉEL TROUVÉ ET CORRIGÉ
- **Offre concurrente non facturée.** Quand un club rival doublait une offre
  insuffisante (`bid < prix demandé`, 18 % de chance), le joueur changeait de club
  sans que l'acheteur soit débité ni le vendeur crédité : transfert gratuit et
  trésorerie incohérente. Le moteur débite désormais l'acheteur du prix demandé et
  crédite le vendeur (mêmes règles que le marché IA-IA).

### NOUVEAU TEST `tests/test_transfer_competition.py` (branché dans la suite)
1. **Rival plus offrant** : offre sous le prix demandé → un club rival souffle le
   joueur. Vérifie l'issue `rival` + club nommé, le joueur hors du club vendeur,
   **+prix pour le vendeur**, **−prix pour l'acheteur**, aucun autre budget modifié,
   aucune arrivée programmée chez le manager.
2. **Payer le prix demandé sécurise** : avec `bid ≥ seller_ask`, aucun rival,
   la cible reste au vendeur et l'offre est acceptée.
3. **Marché IA-IA** (5 mercredis) : au plus 4 transferts par journée, **somme des
   budgets conservée**, club du manager jamais touché.
4. **Vente d'un joueur du club** : un départ programmé classe les offres
   concurrentes (`already_sold`), sort le joueur de la liste, une seule vente.
5. **Joueur libre signé ailleurs** : dossier `SIGNÉ AILLEURS` avec le nom du club,
   aucune signature chez le manager.

### VALIDATION
- Exécution : 5/5 scénarios OK, `data/error.log` 0.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GL - Réalisme des tactiques (02/11/2026)

### DEMANDE
- « Teste maintenant les différentes tactiques pour le réalisme. »

### MÉTHODE : `tests/audit_tactics_realism.py`
- **A. Facteurs déterministes** (`_attack_score` / `_defense_score`) : chaque plan
  (5 presets, 6 formations, 4 mentalités, rythme, pressing) doit avoir un effet réel,
  ordonné et borné (0,80–1,25).
- **B. Matchs simulés** : 400 matchs par preset, 300 par formation/rythme/pressing,
  domicile et extérieur alternés. Contrôle des buts/match, victoires/nuls/défaites,
  possession, tirs/cadrés/buts, cartons et rouges.

### CORRECTIFS DE RÉALISME
1. **Possession** : le style ne contrôlait que ~51,5 % du ballon.
   `STYLE.possession.poss` 1,10 → **1,28** (≈53 % en match, 4-0 + largeur + ailes).
2. **Powerplay sans risque** dans le moteur IA : le gardien volant donnait +3 %
   d'attaque sans exposer la cage. L'adversaire reçoit désormais **+8,5 % d'attaque**
   (but à découvert) — total 5,20 buts/match contre 4,60 en équilibré.
3. **1-2-1 et 1-1-2 sans effet** (purement cosmétiques) : ajout de modificateurs
   d'attaque (+1,2 % / +2,5 %) dans le moteur IA **et** le moteur live du manager.
4. **Pressing haut trop propre** : cartons +0,07 seulement. Multiplicateur de faute
   1,12 → **1,28** : 3,27 cartons/match contre 2,64 en équilibré.
5. **Mentalité prudente strictement supérieure** : son bonus de conversion (+5 %)
   compensait sa baisse d'attaque. Conversion remise à 1,00 et offensive 1,075 → 1,085 :
   l'offensive marque et encaisse plus, la prudente défend mieux.

### MESURES APRÈS CORRECTIFS
| Plan | Buts | Total | V / N / D | Possession |
|---|---|---|---|---|
| Équilibré (miroir) | 2,25–2,34 | 4,60 | 40,5 / 15,5 / 44,0 | 50 % |
| Possession | 2,60–2,18 | 4,78 | 47,2 / 20,2 / 32,5 | 52,6 % |
| Contre | 2,19–2,27 | 4,46 | 38,0 / 19,8 / 42,2 | 48,9 % |
| Pressing | 2,50–2,56 | 5,05 | 41,8 / 15,2 / 43,0 | 50,2 % |
| Powerplay | 2,57–2,63 | 5,20 | 41,8 / 16,5 / 41,8 | 50,2 % |

- Formations : 4,60 à 4,77 buts/match, victoires 41,7–43,3 % — aucune cassée.
- Tirs ≥ cadrés ≥ buts sur chaque match ; rouges ≤ 0,4/match.
- Aucune tactique ne dépasse 60 % de victoires.

### VALIDATION
- `audit_tactics_realism.py` : **ALL OK**.
- `test_match_engine_v2.py` : **ALL OK** (4,64 buts/match, domicile 45,5 %).
- `test_balance_soak.py` : 300 jours, 599 matchs, **4,69 buts/match**, 0 erreur.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GM - Filière de formation des joueurs (02/11/2026)

### DEMANDE
- « Teste le process de formation des joueurs. »

### NOUVEAU TEST `tests/test_academy_pipeline.py` (branché dans la suite)
1. **Promotion annuelle** : 1 à 3 jeunes par saison, âges 15-17, postes variés,
   contrat 3 ans, salaire > 0, forme 85-100, moral 62-84, attributs ≤ potentiel×5,
   numéros de maillot uniques, historique `formation`, news de promotion.
2. **Campus fermé** : aucune promotion générée.
3. **Investissement de saison** (50 000 €) : note +8, mentionnée dans la news,
   puis consommée (une seule génération).
4. **Entraînement quotidien** : 60 séances à campus fermé puis 60 à campus ouvert
   (niveau 8). Le U18 progresse plus que le senior, et plus vite campus ouvert.
5. **Développement hebdomadaire** (`process_player_development`) : 30 semaines.
   Le jeune monte de niveau, le vétéran de 34 ans régresse physiquement,
   aucun attribut ne dépasse le potentiel.

### RÉSULTATS MESURÉS
- Promotion : 2 jeunes (17 ans, potentiels 15 et 18/20), campus fermé → 0.
- Investissement : « investissement +8 » appliqué puis consommé.
- Quotidien : U18 **+6** (fermé) → **+8** (ouvert) ; senior **+3** → **+1**.
- Hebdo : U18 **7,0 → 12,0/20** (+159 points d'attributs en 30 semaines, rythme
  conforme à la calibration « ~1 note / 6-8 semaines » pour un centre élite) ;
  vétéran **22 régressions**, endurance **60 → 49**.
- Plafonds de potentiel respectés partout, `error.log` 0.

### STABILISATION AU PASSAGE
- `test_precontract_season.py` : les cibles sont désormais **âgées de moins de
  30 ans** (`retired=0`). Un pré-contrat signé avec un joueur qui prend sa retraite
  à la clôture faisait varier l'effectif de 0 au lieu de +1 (test instable, pas un
  bug produit : le joueur arrivait puis prenait sa retraite le même jour).
  Vérifié 3 exécutions consécutives : ALL OK.

### VALIDATION
- Suite complète (avec `test_academy_pipeline.py`) : **ALL OK** ·
  `data/error.log` : **0 octet**.

## Annexe GN - Renouvellement de contrat, priorité aux jeunes (02/11/2026)

### DEMANDE
- « Revois le process de renouvellement de contrat des joueurs, surtout les jeunes. »

### PROBLÈMES TROUVÉS
1. **Demande de l'agent incohérente.** Pour une prolongation, l'agent réclamait
   `salaire + 250 €` ou `+6 %` (sans tenir compte du potentiel), alors que les
   pré-contrats utilisaient le **salaire juste** (`player_salary_demand`).
   Un jeune à fort potentiel sous-payé était donc prolongé trop facilement, et
   l'offre conseillée dans le dialogue ne correspondait pas à la réponse.
2. **Dialogue aveugle.** La proposition démarrait à `salaire actuel +8 %` au
   hasard, sans indiquer l'attente de l'agent.
3. **Jeunes non signalés.** À la clôture, seuls les joueurs ayant peu joué
   (55 % de chance) recevaient l'alerte « hésite à rester ». Un U21 titulaire
   en fin de contrat partait libre **sans aucun avertissement**.
4. **Visibilité faible.** Aucun filtre dédié aux jeunes à prolonger.

### CORRECTIFS
- **Demande unifiée** : `player_salary_demand` (niveau, âge, potentiel, division)
  avec plancher **+2 %** du salaire actuel, arrondi sans jamais passer sous le
  salaire actuel. Les pré-contrats, prolongations et l'UI parlent le même langage.
- **Dialogue de prolongation** : proposition pré-remplie à l'attente de l'agent,
  avec la ligne « Attente de l'agent : environ X € / mois (actuel : Y) ».
- **Alerte dédiée « Jeunes à prolonger »** à chaque clôture : **tous** les U21 en
  fin de contrat sont listés (nom + âge), même s'ils ont joué, avec consigne de
  prolonger avant la clôture.
- **Effectif** : nouveau filtre `Jeunes à prolonger` (U21, ≤1 an, hors prêt) et
  infobulle du KPI contrats : « N contrats à 1 an ou moins, dont X jeunes U21 ».

### NOUVEAU TEST `tests/test_contract_renewal.py`
1. Jeune 17 ans, 1 200 €, 1 an : offre à l'attente (**1 224 €**) sur 3 ans →
   acceptée, contrat 3 ans, salaire 1 224 €, moral conservé.
2. Offre trop basse → contre-offre au bon montant (**3 060 €**), puis acceptation.
3. Filtre `Jeunes à prolonger` : seuls les U21 en fin de contrat ressortent
   (2 lignes), KPI « 5 contrats, dont 2 jeunes U21 ».
4. Clôture : message « Jeunes à prolonger » listant **les 3 U21**, y compris
   celui qui a joué 9 matchs.

### STABILISATION
- `test_academy_pipeline.py` : le volet quotidien utilise 200 séances et vérifie
  le **facteur académie déterministe** (0,0405 → 0,0810 par séance) au lieu de
  comparer deux phases bruitées.

### VALIDATION
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GO - Audit de la messagerie (02/11/2026)

### DEMANDE
- « Audit de la messagerie : la plus propre et la plus immersive possible. »

### PROBLÈMES TROUVÉS
1. **`transfer_departure` sans dossier** : les messages de vente programmée tombaient
   dans « Club & alertes » au lieu de « Dossiers ».
2. **Dossiers clos présentés comme à traiter** : un accord accepté, refusé ou un
   joueur signé ailleurs restait compté dans « À traiter » et affichait encore
   ACCEPTER / REFUSER / SIGNER.
3. **Pastilles d'état muettes** : un dossier clos s'affichait « LU » ou « À TRAITER »,
   sans dire son issue.
4. **Échéance affichée sur un dossier clos**.
5. **Boutons fantômes** : les boutons d'action précédents restaient visibles un
   instant au changement de message (`deleteLater` non détaché).
6. **Expéditeurs génériques** : rapports mensuels et arrivées signés « Direction
   sportive », négociations de contrat sans nom d'agent.
7. **Layout étroit** : sous 1180 px, le volet de lecture était écrasé (400/640).

### CORRECTIFS
- `transfer_departure` ajouté au dossier **Dossiers**.
- **`_message_is_actionable()`** : un dossier n'est actionnable que si `status=ready`
  ET sans issue terminale (accepté, refusé, rival, indisponible, déjà vendu, clos).
  Le filtre « À traiter », le compteur et les boutons utilisent cette règle.
- Pastilles d'issue : **ACCEPTÉ** (vert), **SIGNÉ AILLEURS** (rouge, club nommé),
  **REFUSÉ** / **DOSSIER CLOS** (gris), **CONTRE-OFFRE** (ambre).
- Boutons adaptés : `ACCEPTER LE PRIX` (transfert après contre-offre),
  `ACCEPTER LA CONTRE-OFFRE` (contrat).
- Échéance masquée pour les dossiers clos.
- Boutons d'action détachés avant suppression (plus de fantômes).
- Expéditeurs : `Cellule de recrutement` pour le digest et les arrivées ;
  `Agent de <joueur>` + `agents@<joueur>.fm` pour les négociations.
- Layout : split 50/50 sous 1180 px, 400/640 au-dessus.
- Infobulle du dossier Scouting : les fiches détaillées sont dans Transferts → Scouting.
- **Badge de non-lus** : il respecte désormais les familles masquées dans les options
  (un match masqué ne fait plus clignoter le badge) et reste cohérent avec la liste.
- **Pas de lecture automatique** : ouvrir la messagerie ou changer de filtre ne
  marque plus le premier message comme lu. Le volet affiche « Sélectionne un message »
  jusqu'au clic. 	est_message_badges.py a été adapté (badge 2 après ouverture,
  1 après lecture réelle).

### NOUVEAU TEST `tests/test_messaging_audit.py` (branché dans la suite)
- **23 types** de messages répartis sur **8 familles** : chacun tombe dans le bon dossier.
- Expéditeur crédible (nom + adresse + initiales) pour chaque type.
- Offre fraîche actionnable ; acceptée / rivale / refusée non.
- Filtre « À traiter » : 2 dossiers, les clos exclus ; boutons ACCEPTER/REFUSER présents.
- Dossiers clos : pastilles ACCEPTÉ / SIGNÉ AILLEURS, aucun bouton d'action.
- Contre-offre : pastille CONTRE-OFFRE + bouton ACCEPTER LA CONTRE-OFFRE.
- Dossiers : 13 messages ; recherche « Diomandé » → 4 résultats.
- Badge non lus = compteur de la liste = valeur du badge.
- Aucun message vide.

### CAPTURES
- `data/apercu_messagerie.png` (boîte de réception, 1600×1000).
- `data/apercu_messagerie_dossier.png` (dossier SIGNÉ AILLEURS).
- `data/apercu_messagerie_1000.png` (layout compact).

### VALIDATION
- Suite complète (avec `test_messaging_audit.py`) : **ALL OK** ·
  `data/error.log` : **0 octet**.

## Annexe GP - Audit du calendrier (02/11/2026)

### DEMANDE
- « Audit du calendrier. »

### PROBLÈMES TROUVÉS
1. **Coupe reléguée en fin de liste** : la liste était triée par `matchday`, donc le
   tour de coupe (matchday 101) apparaissait après la J18 alors qu'il se joue en
   novembre.
2. **Carte coupe illisible** : elle affichait `J101` (au lieu d'une étiquette coupe).
3. **Vue « autre division » mélangée** : la liste contenait les 90 matchs de la
   division choisie **et** les 19 matchs du club (90 L1 + 19 L2). Le filtre
   « prochains / résultats » y était ignoré et les en-têtes affichaient
   `JOURNÉE 101` pour la coupe.
4. **« RAPPORT RÉCENT » pointait le plus ancien** (liste `matches` en ordre
   chronologique, `next()` prenait la première entrée).
5. **Sous-titre trompeur** : « Classement en direct » sur la page calendrier.
6. **Titre cassé** : « CALENDRIER DE LA SAISON » se coupait sur trois lignes.
7. **UnboundLocalError** : `friendly_fixtures` défini dans le bloc « division du
   club » mais utilisé par l'onglet AMICAUX hors de ce bloc.

### CORRECTIFS
- Tri de la liste par **date** (matchday en second) : coupe insérée à sa date.
- Carte coupe : étiquette **🏆 / C1 / COUPE**, date préfixée « COUPE ».
- Vue autre division : **championnat seul**, filtre prochains/résultats appliqué,
  plus de `JOURNÉE 101`.
- `latest_match_report` : parcours **reversed(matches)**.
- Sous-titre : « JOURNÉES, COUPE ET AMICAUX • Ligue X ».
- Titre sur une ligne (`wordWrap=False`).
- `friendly_fixtures` défini avant le bloc conditionnel.

### NOUVEAU TEST `tests/test_calendar_audit.py` (branché dans la suite)
1. Championnat : 6 × 90 matchs, 18 journées, 5 matchs / 10 clubs, paires aller-retour,
   9 domicile / 9 extérieur, trêve hivernale, une seule rencontre par club et par date.
2. Coupe : 28 matchs, 56 clubs distincts, mercredis, repos ≥ 3 j avec le championnat
   du club.
3. Affichage : lignes chronologiques, carte coupe étiquetée COUPE.
4. Filtres : résultats 0 / prochains 19 / tout 19.
5. Autre division : 0 résultat, 90 à venir (filtre appliqué).
6. Amicaux : date occupée et veille refusées, 5 programmés, 6e bloqué par le quota.
7. Résultat joué : score affiché, filtre RÉSULTATS = 1.
8. Nouvelle saison : 540 matchs + 28 coupe régénérés, ancienne saison purgée,
   club 9/9.

### CAPTURES
- `data/apercu_calendrier.png` (calendrier 1600×1000).
- `data/apercu_calendrier_resultats.png` (filtre résultats vide).

### VALIDATION
- `test_calendar_audit.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GQ - Audit de la Direction sportive (02/11/2026)

### DEMANDE
- « Audit de la page Direction sportive : la plus classe possible, c'est la page de
  démarrage, le tableau de bord du club. »

### AMÉLIORATIONS
1. **Bandeau FORME** : les 5 derniers résultats de championnat en pastilles
   `V` / `N` / `D` (vert / ambre / rouge), avec le bilan (`1V 1N 1D`) et une
   infobulle par match (journée, date, score). Ordre chronologique, le plus récent
   à droite.
2. **Prochain match** : pastille `DOMICILE` / `EXTÉRIEUR` + compte à rebours
   (`J−6`, `AUJOURD'HUI`), masquée en fin de saison.
3. **OBJECTIFS DU BOARD** : légende **CONFIANCE** au-dessus du pourcentage (le
   `85%` flottait sans libellé) ; sous-ligne simplifiée, plus de doublon
   « maintien / top 8 / confiance ».
4. **ACTUALITÉS** : flux compact de 5 entrées (date, titre, corps tronqué),
   séparateurs supprimés, barre de défilement discrète.
5. **PALMARÈS vide** : état centré avec trophée et phrase d'accroche
   (« Le premier trophée écrira la première ligne d'or »).
6. **JOUEURS EN VUE** : valeur mise en avant à droite (chiffre doré), nom en
   dessous ; pour un joueur non observé, `•••` + infobulle expliquant le scouting.
7. **Accroche** : « au programme : … » au lieu de « à la une aujourd'hui » (le
   prochain match n'est pas forcément le jour même).

### NOUVEAU TEST `tests/test_dashboard_audit.py` (branché dans la suite)
1. Aucun match : 5 cases `—`, résumé « aucun match ».
2. Trois matchs V/N/D : pastilles dans l'ordre, `1V 1N 1D`.
3. Prochain match : pastille lieu + `J−…`, journée `J04`.
4. Board : légende CONFIANCE + valeur en `%`.
5. Actualités : titre affiché une fois, flux compact.

### VALIDATION
- `test_dashboard_fit.py` : page 996×786 dans 996×786, prochain match 160 px.
- `test_dashboard_honours.py` : palmarès 10 titres, scroll 166.
- Captures : `data/apercu_direction.png`, `data/apercu_direction_1280.png`.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GR - Audit de la page Compétitions (02/11/2026)

### DEMANDE
- « Audit de la page Compétitions. »

### PROBLÈMES TROUVÉS ET CORRIGÉS
1. **Forme du classement polluée par la coupe** : elle était calculée sur tous les
   matchs hors amicaux, et affichée du plus récent au plus ancien. Désormais
   **championnat uniquement**, du plus ancien au plus récent (comme le tableau de bord).
2. **Noms décalés dans le classement** : les lignes avec flèche de promotion ou
   couronne avaient leur nom décalé de 16 px. Un emplacement fixe de 16 px est
   réservé sur toutes les lignes.
3. **Historique / Palmarès sur Ligue 1 par défaut** : les sélecteurs de ces onglets
   ignorent la division du club. Ils s'ouvrent maintenant sur la **Ligue du club**
   et suivent le sélecteur global (MON CLUB / Ligue 1..6).
4. **Onglet « CLASSEMENTS FINAUX »** : pour la saison en cours il affiche le
   classement live. Renommé **« CLASSEMENTS »**, l'en-tête précise « CLASSEMENT LIVE ».
5. **KPI « SAISONS 0 »** ambigu : renommé **« SAISONS ARCHIVÉES »**.
6. **Statuts live vides** : la colonne STATUT affiche maintenant
   **EN TÊTE / PROMOTION / RELÉGATION** selon la position (au lieu de « — »).
7. **Repères de coupe tronqués** : « PETIT POUCET » et « Survivants par division »
   étaient coupés (hauteur insuffisante). Hauteurs minimales ajoutées ; le texte
   complet s'affiche.
8. **Palmarès vide** : état centré avec trophée et message explicite.

### NOUVEAU TEST `tests/test_competitions_audit.py` (branché dans la suite)
1. Classement : 10 clubs, MJ = V+N+D, points = 3V+N, GF = GA.
2. Liste : zones promotion/relégation, club du manager surligné, noms alignés.
3. Forme : 5 derniers résultats de championnat, coupe exclue.
4. Sélecteurs : historique/palmarès synchronisés avec la division globale.
5. Historique : statuts EN TÊTE / PROMOTION / RELÉGATION.
6. Palmarès : Ligue 2 par défaut, état vide lisible.
7. Coupe : 28 matchs, repères non tronqués (hauteur 56 px).

### CAPTURES
- `data/apercu_competitions_championnat.png`, `_coupe.png`, `_stats.png`,
  `_historique.png`, `_palmares.png`.

### VALIDATION
- `test_competitions_audit.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GS - Audit des finances (02/11/2026)

### DEMANDE
- « Audit des finances. »

### VÉRIFICATIONS COMPTABLES
- **Budget = somme des transactions** : exact (1 950 000 € à la création, 0 € d'écart).
- **Paie mensuelle** : le débit du 1er du mois est exactement la masse salariale
  (45 500 €) et la baisse de trésorerie correspond à la transaction.
- **Prêt** : `coût total = échéance × semaines` (104 000 € pour 100 000 € sur 52
  semaines), frais de dossier 1 % (1 000 €), capacité et taux cohérents.
- **Sponsors** : 10 partenaires, session disponible, bouton actif.

### PROBLÈMES TROUVÉS ET CORRIGÉS
1. **Santé « TENDU » alors que le club gagne de l'argent** : un net positif
   (+49 926 €/mois) était étiqueté « TENDU » à cause du seuil 50 000 €.
   Libellés revus : **SAINE** (≥ 50 000 €/mois), **ÉQUILIBRÉE** (≥ 0),
   **TRÉSORERIE CRITIQUE** (déficit et réserve < 3 mois), **DÉFICIT**.
2. **Prêt : « intérêts » incohérents avec le taux** (3,16 % affiché mais 4 000 €
   d'intérêts). L'écart vient de l'échéance arrondie à 100 € supérieurs ;
   le résumé parle maintenant de **coût du crédit (échéance arrondie)**.
3. **Historique des emprunts vide** : tableau vide massif. État vide centré
   (« Aucun emprunt souscrit — la banque suit le club »), tableau masqué.
4. **Onglet Sponsors** : grand vide sous le réseau. Ajout d'un **parcours guidé
   en 3 étapes** : lancer la session → comparer les offres → signer le contrat,
   puis d'un panneau **HISTORIQUE DES ACCORDS** (date, opération, montant) avec
   état vide centré et ligne créée dès la signature d'un partenaire.

### NOUVEAU TEST `tests/test_finances_audit.py` (branché dans la suite)
1. Budget = transactions à la création.
2. Paie mensuelle = masse salariale, budget après paie = transactions.
3. Simulateur de prêt : taux, échéance, total, frais, état vide de l'historique.
4. Santé financière : jamais « TENDU » sur un net positif.
5. KPI entrées/sorties/solde affichés.
6. Sponsors : session disponible, 10 partenaires, parcours en 3 étapes,
   historique vide au départ.
7. Signature d'un sponsor : prime créditée, transaction `Sponsoring`,
   budget = transactions, une ligne dans l'historique.

### CAPTURES
- `data/apercu_finances_vue.png`, `_exploitation.png`, `_pret.png`,
  `_sponsors.png`, `_sponsors_accord.png` (accord signé).

### VALIDATION
- `test_finances_audit.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GT - Audit du staff et de son utilité (02/11/2026)

### DEMANDE
- « audit des staffs et de leur utilité »

### VÉRIFICATIONS
- 8 postes : recruteur, kiné, préparateur physique, comptable, directeur
  sportif, adjoint, responsable marketing, architecte.
- Chaque dépense (embauche, formation, protocole kiné) crée une transaction :
  budget = somme des transactions (vérifié à chaque étape).
- Effets mesurés un par un : missions de scouting, soin, progression,
  placements/paie, shortlist, forme, réputation, chantiers.

### PROBLÈMES TROUVÉS ET CORRIGÉS
1. **Comptable = piège économique.** Sa remise ne portait que sur la paie du
   staff (100 € au niveau 1) pour un salaire de 2 200 €/mois : jamais rentable.
   Il **place désormais la trésorerie** (0,15 %/niveau et par mois du solde
   positif, plafond 12 000 €). La carte affiche le gain réel en euros.
2. **Recruteur : formation bradée.** « FORMER » coûtait 3 200 €/14 j pour +1
   niveau, alors que la mise à niveau officielle du scouting coûte 30 000 €.
   Le bouton devient **AMÉLIORER** au tarif officiel (immédiat) ; `train_staff`
   redirige vers ce tarif.
3. **Architecte : places de chantier fantômes.** `facility_project_capacity()`
   sans argument fermait sa connexion puis l'utilisait : elle renvoyait
   toujours 1 place. Corrigé. Le libellé annonçait « l chantier(s) » au lieu de
   **1 + l** (3 → 4 chantiers).
4. **Directeur sportif quasi inutile** (+2 connaissance/lundi sur une seule
   cible, quand une mission standard donne 32+ points en 4 jours). Il traite
   maintenant **2 cibles par niveau** (+2 connaissance/niveau sur chacune).
5. **Libellés faux.** Kiné « bonus +0 % » → « pts de réussite » ; adjoint
   « +l » → « en plus des +3 quotidiens » ; préparateur « risque −9 % » →
   « moins de blessures » (+ infobulle avec les risques exacts) ; « Kine » et
   « Prepareur » accentués.
6. **Effet du niveau suivant calculé mais invisible.** Ajout de la ligne
   « → niv. N : … » sur chaque carte : on voit ce que la formation apporte.
7. **Licenciement sans confirmation.** Désormais confirmation explicite :
   niveau, formation et effet sont perdus, aucune indemnité.
8. **Masse salariale nette non expliquée.** L'en-tête affiche
   « REMISE COMPTABLE −X € » (la somme des salaires des cartes est brute) et un
   bandeau « Embaucher / Former / Effets réels » guide les postes vacants.

### NOUVEAU TEST `tests/test_staff_audit.py` (branché dans la suite)
1. 8 cartes, effet annoncé et tarif sur chacune.
2. Comptable : embauche payée, placement + remise > salaire.
3. Paie : salaires remisés + placements crédités, budget = transactions.
4. Adjoint +2 forme/jour, marketing +2 réputation le lundi, directeur sportif
   +8 connaissance sur 3 cibles.
5. Recruteur : mise à niveau à 30 000 € (aucune formation à 3 200 €).
6. Architecte : devis et délai réduits, 4 places de chantier au niveau 3.
7. Préparateur : progression ×1,10 (niv. 1) et ×1,50 (niv. 5), planification.
8. Kiné : blessure 10 → 9 j, forme 60 → 66, protocole −2 100 €.
9. Paie complète : remise comptable appliquée, budget = transactions.

### CAPTURES
- `data/apercu_staff_vacant.png` (0/8), `data/apercu_staff_equipe.png` (8/8).

### VALIDATION
- `test_staff_audit.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GU - Audit de la page Tactiques : rendu (02/11/2026)

### DEMANDE
- « audit de la page tactique le meilleur rendu possible »

### PROBLÈMES DE RENDU TROUVÉS ET CORRIGÉS
1. **Débordement horizontal de la barre de réglages.** Les listes déroulantes
   imposaient 379 + 249 + 171 px (largeur du plus long libellé) et la barre
   mesurait 1513 px pour une page de 1245 : les boutons de droite étaient
   rognés. Passage en `AdjustToMinimumContentsLengthWithIcon`, boutons empilés
   dans une seule colonne et lecture sur 4 colonnes : **960 px**.
2. **« DÉFENSE ◀ • ATTAQUE ▶ » invisible** : la politique `Ignored` réduisait
   le libellé à 0 px. Politique `Preferred` : le sens de jeu s'affiche.
3. **Bandeau de lecture du plan tronqué** sous le terrain
   (« Récupération : Médian … »). Il devient un bandeau **pleine largeur
   au-dessus du terrain**, avec deux lignes (phase + valeur) et des textes
   reformulés : « largeur équilibrée », « pressing médian », etc.
4. **Traits pointillés parasites** en haut et en bas du terrain (artefacts de
   peinture) : supprimés.
5. **Tuiles de joueurs tronquées** : le maillot occupait trop de largeur et
   l'espace du statut était réservé même sans statut. Maillot adaptatif et
   réservation corrigée → « GARDIEN », noms complets et notes lisibles même à
   1366 px.
6. **« VIDER LE TERRAIN » rogné** en bas du banc. Les deux actions passent
   côte à côte (« COMPOSER AUTO » + « VIDER ») : plus de rognage.
7. **Aperçu du banc illisible** (6 attributs + salaire sur une ligne) :
   4 attributs clés affichés, le reste (END, MOR, salaire) dans l'infobulle.
8. **Responsive** : le seuil de bascule (1080 px) mettait le banc hors écran à
   1366. Seuil ramené à **920 px**, partage terrain/banc 68/32 avec banc
   ≥ 400 px : terrain et banc côte à côte à 1366, colonne seulement sous 920.
   La description du preset est masquée sous 900 px (elle ne tenait pas).
9. **État vide** : message explicite dans le banc (« Tous les joueurs
   disponibles sont sur le terrain » / « Aucun joueur ne correspond »).
10. **Lecture plus parlante** : compatibilité/risque/contrôle colorés avec
    séparateurs, légende des notes sur le terrain (● ≥ 15 / ● < 15), bouton
    « RÉGLAGES + / − » et « CONSIGNES & CPA ».

### NOUVEAU TEST `tests/test_tactics_render_audit.py` (branché dans la suite)
1. Barre de réglages ≤ 1050 px, largeur = page.
2. Bandeau de phases pleine largeur, au-dessus du terrain, aucun texte tronqué.
3. Lecture colorée + séparateurs.
4. Sens de jeu visible, 5 tuiles ≥ 130 px, terrain 2:1.
5. Banc : actions visibles et non rognées, aperçu complet en infobulle.
6. État vide propre (0/5, 12 joueurs au banc).
7. Responsive : colonne à 1000 px, côte à côte à 1600 px.
8. Enregistrement : retour « PLAN ENREGISTRÉ » lisible.

### CAPTURES
- `data/apercu_tactiques_1600.png` (référence),
  `_1366.png` (portable), `_avance.png` (réglages fins),
  `_vide.png` (état vide), `_1000.png` (colonne).

### VALIDATION
- `test_tactics_render_audit.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.

## Annexe GV - Bug coupe : étiquette J<n> et calendrier (02/11/2026)

### DEMANDE
- « Il m'affiche J13 dans la messagerie alors que c'était un match de coupe,
  le calendrier aussi est bizarre, il n'affiche plus nos propres matchs. »

### DIAGNOSTIC
1. **Titre du rapport de match** : construit avec `career.matchday` (journée de
   championnat) même pour une coupe. Le quart de finale du 08/02/2034 (tour 4)
   s'appelait donc « J17 », et le 16e du 07/12/2033 « J13 ».
2. **Lien rapport/coupe perdu** : un match de coupe est stocké avec
   `match_record.matchday=0` (hors championnat). Le calendrier refusait donc
   explicitement le rapport détaillé de coupe (`record=None`) et affichait le
   rapport simplifié de l'IA, sans lien « RAPPORT ↗ ».
3. **Bouton « dernier rapport »** : il parcourait les matchs à l'envers et
   ouvrait le plus ANCIEN (J1), en ignorant la coupe.
4. **Calendrier perçu vide** : filtre par défaut « PROCHAINS MATCHS » — en fin
   de saison il ne reste qu'une ligne. De plus la requête chargeait les
   fixtures de toutes les saisons sans filtre.
5. **Libellés de coupe** : détail « COUPE R1 » au lieu du vrai tour
   (32es de finale) et trophée affiché dès le premier tour.

### CORRECTIONS
- Titre et corps du message : `_match_tag` (« COUPE R4 », « AMICAL », « J17 »).
  `action_data` contient désormais `fixture_type`, `matchday` (101+ pour la
  coupe) et `fixture_id`.
- Calendrier : les rapports sont reliés par **(date, domicile, extérieur)**,
  ce qui couvre la coupe. Les cartes de coupe affichent « RAPPORT ↗ » et le
  panneau de droite ouvre le **rapport complet archivé**.
- Bouton « dernier rapport » : dernier match officiel par `id` (coupe incluse),
  libellé « RAPPORT • COUPE ↗ » ou « RAPPORT • J17 ↗ ».
- Filtre par défaut **TOUT**, fixtures limitées à la **saison en cours**.
- Détail de coupe : nom réel du tour (« 32es DE FINALE », « QUARTS DE FINALE »…),
  étiquette de carte C1…C6 (plus de trophée au 1er tour).
- **Réparation des anciennes sauvegardes** : `repair_match_report_labels()`
  corrige les messages « Rapport de match • J<n> » créés un jour de coupe
  (titre + « journée n » dans le corps), y compris quand les fixtures de la
  saison ont été purgées (repli sur `match_record`). Vérifié sur une copie de
  la sauvegarde : J13 → COUPE R2, J17 → COUPE R4.

### NOUVEAU TEST `tests/test_cup_report_links.py` (branché dans la suite)
1. Un vrai match de coupe joué produit « Rapport de match • COUPE R1 »,
   `action_data` cohérent, corps sans « journée ».
2. Calendrier en TOUT : carte coupe « C1 » + « RAPPORT ↗ ».
3. Détail : « 32es DE FINALE » et rapport complet (pas le simplifié).
4. « Dernier rapport » ouvre l'enregistrement de coupe.
5. Réparation d'un ancien « J5 » de coupe, sans toucher au « J6 » de championnat.

### CAPTURES
- `data/apercu_calendrier_fix.png` (calendrier complet, filtre TOUT),
  `data/apercu_calendrier_coupe_rapport.png` (rapport complet de coupe).

### VALIDATION
- `test_cup_report_links.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.


## Annexe GW - Coupe : séance de 10 m visible (03/11/2026)

### DEMANDE
- « 2-2 en fin de match de coupe, et dès la 40e hop je perds 3-2 ...
  il n'y a pas eu les tirs au but à 10 m ? »

### DIAGNOSTIC
1. À égalité en coupe, le code **ajoutait un but au score** (2-2 → 3-2) pour
   désigner le qualifié, avec une seule ligne « 10 m — qualifié/éliminé ».
   Aucun tir n'était simulé ni affiché : le score officiel mentait.
2. Le qualifié était tiré par un simple aléa (attaque/défense), pas par une
   séance de tirs.
3. Le bilan de coupe comparait `notre score > leur score` : une victoire aux
   10 m était lue comme une **élimination**.
4. Le tableau de coupe et les cartes utilisaient `hg>ag` : mauvais vainqueur.

### CORRECTIONS
- **Vraie séance de 10 m** : 5 tirs chacun puis mort subite, arrêt dès que le
  sort est scellé. Chaque tentative est visible dans le direct (tireur,
  but/échec, score courant) et reprise dans un bloc **« SÉANCE DE 10 M »** du
  rapport ; l'en-tête affiche « 2 — 2 · 10 m : 4 — 2 · X qualifié ».
- **Le score du temps réglementaire reste 2-2**. Nouvelles colonnes
  `pen_home` / `pen_away` sur `fixture` et `match_record` ; `_cup_winner_of`
  les utilise pour le tableau et la progression.
- News : « COUPE R1 : QUALIFIÉ » / « ÉLIMINÉ » au lieu de « NUL ».
- Bilan de coupe, tableau et cartes lisent le vainqueur des 10 m : une
  victoire aux tirs n'est plus une élimination.
- Les matchs IA à égalité en coupe enregistrent aussi des 10 m (4-3) **sans
  gonfler le score**.
- Calendrier : mention « 10 m 4-2 » sur la carte et « (4 — 2 aux 10 m) » dans
  le détail. L'audit interne n'accepte un nul de coupe que s'il est résolu.
- Les matchs de coupe déjà joués avant ce correctif (3-2) restent tels quels :
  le score d'origine n'était pas conservé, on ne peut pas le reconstituer.

### NOUVEAU TEST `tests/test_cup_shootout.py` (branché dans la suite)
1. Égalité 2-2 : score conservé, `pen_home/pen_away` renseignés et différents.
2. Le qualifié du tableau est bien le vainqueur des 10 m.
3. Le direct contient les tentatives et le qualifié.
4. Calendrier : carte « 10 m x-y », détail 2-2 + tir au but, rapport complet.
5. Bilan de coupe : une victoire aux 10 m donne « VAINQUEUR » (pas « ÉLIMINÉ »).

### CAPTURES
- `data/apercu_coupe_10m_direct.png` (rapport : 2-2 + séance),
  `data/apercu_coupe_10m_rapport.png` (calendrier + rapport archivé).

### VALIDATION
- `test_cup_shootout.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.


## Annexe GX - Pré-contrats : réflexion et contre-offre (03/11/2026)

### DEMANDE
- « Les pré-contrats semblent signés rapidement sans même un temps de réflexion
  du joueur ; cela pourrait inciter son club à faire une contre-offre pour le
  faire rester. »

### CE QUI A CHANGÉ
- **Plus de signature immédiate.** Une proposition de pré-contrat crée un
  dossier `precontract_offer` : le joueur réfléchit **6 à 9 jours** et le club
  actuel a **3 jours** pour réagir.
- **Contre-offre du club** : selon l'importance du joueur et le montant offert,
  son club propose une prolongation (salaire calculé, souvent au-dessus de
  l'offre). Le dossier affiche alors « Contre-offre de son club : X €/mois »,
  et un message « Pré-contrat • contre-offre » arrive dans la messagerie.
- **Décision du joueur** : elle dépend du salaire proposé face à sa demande,
  de l'écart de réputation/division entre les deux clubs et de la contre-offre.
  Issue visible par message et news :
  - « Pré-contrat signé : X rejoindra le club… » ;
  - « Pré-contrat refusé : X ne rejoindra pas le club. Son club a réagi avec
    une contre-offre à Y €/mois et il prolonge. »
- **Bandeau ARRIVÉES PRÉVUES** : il distingue désormais les **pré-contrats
  signés** et les **dossiers en réflexion** (carte ambre avec la date de
  décision et la contre-offre éventuelle). Le titre annonce
  « N PRÉ-CONTRAT(S) • M EN RÉFLEXION ».
- **Pas de doublon** : une deuxième offre sur le même joueur est refusée
  (« Offre déjà en cours — décision le … »).
- **Fin de saison** : les dossiers encore ouverts sont tranchés puis nettoyés
  avant l'arrivée officielle des pré-contrats signés.
- Les anciens pré-contrats déjà signés restent valides.

### TESTS
- `tests/test_precontract_season.py` mis à jour : l'offre est en attente,
  la décision est appliquée via `finalize_precontract`, puis l'arrivée à la
  nouvelle saison est vérifiée.
- Nouveau `tests/test_precontract_negotiation.py` (branché dans la suite) :
  1. offre en réflexion, aucune signature immédiate, date de décision future ;
  2. bandeau « EN RÉFLEXION » et carte d'attente ;
  3. contre-offre du club visible (message + salaire) ;
  4. refus argumenté (le joueur prolonge) ;
  5. acceptation malgré la contre-offre, champs pré-contrat corrects ;
  6. bandeau final : le signé remplace l'attente.

### CAPTURE
- `data/apercu_precontrat_attente.png` (dossier en réflexion + contre-offre).

### VALIDATION
- `test_precontract_negotiation.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.


## Annexe GY - Audit Effectif / fiche joueur / fiche club (03/11/2026)

### DEMANDE
- « Audit de la page effectif / fiche joueur / fiche club. »

### EFFECTIF
- **Tableau qui débordait** : les largeurs mémorisées dans la sauvegarde
  (N° 174, POSTE 124, VALEUR 141, BUTS 188… soit 1 822 px) dépassaient la page
  (1 212 px) : les colonnes après CONTRAT étaient hors écran. Les largeurs
  mémorisées ne sont conservées que si elles restent raisonnables ; au-delà de
  145 % de l'espace disponible, le tableau revient aux largeurs de référence.
  Toutes les colonnes tiennent maintenant à 1600 px.
- **Cellules plus courtes** : SALAIRE sans « € / mois » (le titre suffit),
  VALEUR sans le préfixe « VALEUR », MORAL sans « /20 », J/S en `2J/1S`.
- En-têtes lisibles (padding réduit, largeur minimale 28 px) et dernière
  colonne qui absorbe l'espace restant.
- **Fiche express invisible** : le panneau n'était jamais affiché
  (`setVisible(True)` manquant). Il apparaît désormais dès qu'une ligne est
  sélectionnée, **au-dessus du tableau**, avec un résumé sur deux lignes
  (niveau/forme/moral/contrat/salaire) et les 6 barres d'attributs bornées.
- Hauteur du tableau plafonnée : la fiche express reste visible sans devoir
  faire défiler toute la page.

### FICHE JOUEUR
- **Contrat approximatif pour nos propres joueurs** : « ≈ 2-4 an(s) » alors que
  le contrat est connu. Le contrôle de connaissance ignorait `is_own` :
  affichage exact désormais (« 2 ans », « 1 an »), au lieu d'une fourchette.
- Pluriels corrigés (an/ans) dans la tuile contrat.

### FICHE CLUB
- **Classement illisible** : « 61 » (buts pour/contre collés) devient
  **« BP 6 · BC 1 »**.
- **Singuliers** : « 1 PT » (au lieu de 1 PTS), « 1 MATCH » (au lieu de
  1 MATCHS), « 1 but » (au lieu de 1 buts), « 1 arrêt », « Contrat 1 an /
  N ans » dans les effectifs IA.

### BONUS (trouvé pendant la validation)
- Tableau de bord : le prochain match contre le rival affichait « DERBY » et
  perdait le numéro de journée. Il affiche maintenant **« J04 • DERBY »**.

### NOUVEAU TEST `tests/test_squad_audit.py` (branché dans la suite)
1. Tableau : aucun dépassement horizontal, en-têtes présents, contrat « 1 an »,
   salaire sans « /mois », valeur sans préfixe, moral sans /20, J/S compact.
2. Fiche express visible, au-dessus du tableau, résumé contrat/forme/moral.
3. Fiche joueur : contrat exact (« 1 an »), aucune fourchette « ≈ ».
4. Fiche club : « BP 2 · BC 2 », « 1 PT », « 1 MATCH », « 1 but ».
5. Fiche club IA : aucun « an(s) », « 1 but » correct.

### CAPTURES
- `data/apercu_effectif.png`, `apercu_fiche_joueur.png`,
  `apercu_fiche_club.png`, `apercu_fiche_club_ia.png`.

### VALIDATION
- `test_squad_audit.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.


## Annexe GZ - Audit visuel des images : fonds et placement (03/11/2026)

### DEMANDE
- « Audit visuel des images pour leur placement, fond, que ce soit le plus
  propre et beau. »

### CE QUI N'ALLAIT PAS
1. **Bandeau de la barre latérale** (`ban2.png`) : le PNG a un **fond blanc**
   opaque. Affiché dans la barre sombre, il formait un **rectangle blanc** en
   haut à gauche, avec un bord net et sans cadre.
2. **Logo de l'écran de démarrage** (`logo1.png`) : le logo a un **fond noir**
   carré. Sur le dégradé sombre du démarrage, le carré noir restait visible
   autour de l'écusson.
3. Vérification des autres images : écussons, maillots, avatars (coins
   arrondis transparents), logos sponsors (vectoriels transparents) — rien à
   corriger.

### CORRECTIONS
- Nouveau détourage `_transparent_key_pixmap(path, key)` : le fond uni (blanc
  ou noir) **relié aux bords** est rendu transparent par flood-fill. Les zones
  claires **internes** (lettres « FUTSAL », écusson) restent opaques.
- **Bandeau** : détouré (fond blanc), centré, posé sur une **plaque sombre
  arrondie** avec un liseré discret (`border-radius`, dégradé) et scalé
  286×96 au-dessus de la barre de recherche.
- **Logo de démarrage** : `logo1.png` détouré de son fond noir (flood-fill),
  le logo flotte sur le fond du StartBackdrop au lieu d'un carré noir.
- Les avatars restent des vignettes arrondies transparentes (64×64 dans la
  fiche express, 88 dans la fiche joueur), les écussons/maillots sont déjà
  transparents.

### NOUVEAU TEST `tests/test_images_audit.py` (branché dans la suite)
1. Détourage du bandeau : coins alpha 0, logo central conservé.
2. Bandeau en place : 223×96, centré, cadre arrondi, au-dessus de la recherche.
3. Logo de démarrage : fond noir supprimé, centre opaque.
4. Avatars : 64×64, coins transparents, fiche express alimentée.

### CAPTURES
- `data/apercu_images_demarrage.png` (écran de démarrage, logo détouré),
  `data/apercu_images_banniere.png` (bandeau dans la barre latérale).

### VALIDATION
- `test_images_audit.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.


## Annexe HA - Écussons, tarifs finances et fenêtres Python (03/11/2026)

### DEMANDE
- « Certaines images sont décalées, notamment les écussons des clubs pour les
  rencontres sur la page Direction sportive ; bugs d'affichage sur les
  applications de tarifs dans Finances ; plein de fenêtres Python qui s'ouvrent
  et se ferment quand j'ouvre les entraînements. » (+ « relance »)

### ÉCUSSONS (DIRECTION SPORTIVE)
- **Cause** : `set_fixture_visual` demandait des écussons de **48 px** pour les
  badges du prochain match, alors que les labels du tableau de bord sont
  **36×36**. Le pixmap était rogné et le blason apparaissait décalé.
- **Correction** : la taille du badge suit désormais la largeur réelle du label
  (36 px au tableau de bord, 66 px au centre de match). Les deux écussons sont
  centrés et complets.
- Test : `test_images_audit.py` vérifie `dashboard 36×36`, `match 66×66`.

### TARIFS (FINANCES > EXPLOITATION)
- **Cause** : « APPLIQUER LE TARIF » (et les prix bar/boutique) appelaient
  `refresh_all()`. Ce refresh global recalculait la **confiance des
  supporters** (68 → 71) et donc l'affluence estimée : la projection changeait
  sous les yeux juste après l'application.
- **Correction** : rafraîchissement **ciblé** de l'onglet Exploitation et des
  visuels finances, sans rechargement global. Le tarif appliqué, l'affluence,
  la recette et l'onglet restent stables ; la confiance des supporters ne bouge
  plus sur une simple application de tarif.
- Test : 8e contrôle de `test_finances_audit.py` (tarif 25 €, projection et
  confiance identiques avant/après, onglet conservé).

### FENÊTRES PYTHON (ENTRAÎNEMENT)
- Vérification : la page Entraînement ne crée **aucun processus** ni fenêtre
  supplémentaire (un seul `MainWindow` visible avant/après, tous les onglets).
- Les fenêtres qui clignotaient venaient du **lanceur** : `LANCER.bat` faisait
  `pip install` puis `python main.py` dans une console visible.
- `LANCER.bat` installe maintenant en silence et démarre avec **`pythonw`**
  (aucune console). Le jeu a été relancé : processus `pythonw`, fenêtre JGames.

### FINITION
- Les tuiles « JOUEURS EN VUE » affichaient des emojis (🥅/🧤) rendus en barres
  verticales/tofu selon la police. Les libellés texte sont conservés, sans
  emoji, pour un rendu net.

### CAPTURES
- `data/apercu_direction_fix.png` (écussons alignés),
  `data/apercu_finances_tarifs.png` (tarifs bar/boutique + prix appliqué stable).

### VALIDATION
- `test_images_audit.py`, `test_finances_audit.py`, `test_dashboard_audit.py`
  rejoués : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.


## Annexe HB - Prêts : fiches complètes et mentions (03/11/2026)

### DEMANDE
- « Nos joueurs prêtés doivent être visibles sans scouting et complets ; la
  mention "prêté par tel club" doit être visible sur la fiche du joueur. »

### CE QUI A ÉTÉ CORRIGÉ
1. **Joueur prêté PAR NOUS** (club_id = club d'accueil, loan_from_club = 1) : la
   fiche le considérait comme un joueur adverse (`is_own` = club_id==1), donc
   attributs masqués par le scouting. `is_own` inclut désormais **nos prêts
   sortants** : niveau, potentiel, salaire, valeur et attributs sont complets.
2. **Mention dans la fiche** (bandeau ambre sous l'identité) :
   - joueur prêté **chez nous** : « PRÊTÉ PAR [club propriétaire] • retour en fin
     de saison » ;
   - notre joueur **prêté ailleurs** : « PRÊTÉ À [club d'accueil] • il appartient
     à votre club » ;
   - joueur d'un autre club lui-même prêté : « PRÊTÉ PAR [club propriétaire] ».
3. **Fiche express de l'Effectif** : la ligne de résumé affiche aussi
   « PRÊTÉ PAR [club] » pour un joueur prêté chez nous.
4. L'onglet **Transferts > PRÊTS** reste la vue complète : prêts sortants (club
   d'accueil, division, promesse, niveau, évolution, temps de jeu, note) et
   prêts entrants (club propriétaire, niveau, évolution, temps de jeu).

### NOUVEAU TEST `tests/test_loan_profiles.py` (branché dans la suite)
1. Un prêt sortant et un prêt entrant sont listés dans l'onglet PRÊTS.
2. Fiche du prêt sortant : niveau exact (pas de « ≈ »), attributs visibles,
   « PRÊTÉ À … ».
3. Fiche du prêt entrant : niveau exact, attributs visibles, « PRÊTÉ PAR … ».
4. Fiche express : mention « PRÊTÉ PAR … ».

### CAPTURES
- `data/apercu_prets.png` (les deux listes),
  `data/apercu_fiche_pret_entrant.png` (PRÊTÉ PAR),
  `data/apercu_fiche_pret_sortant.png` (PRÊTÉ À).

### VALIDATION
- `test_loan_profiles.py` : **ALL OK** · `data/error.log` : **0 octet**.
- Suite complète : **ALL OK** · `data/error.log` : **0 octet**.


## Annexe HC - Audit global : parcours complet et images (03/11/2026)

### DEMANDE
- « Test des bugs sur la globalité, attention ne lance pas l'appli au premier
  plan. »

### MÉTHODE (hors écran, aucune fenêtre au premier plan)
- Nouveau `tests/global_smoke.py` : instancie la vraie fenêtre en
  `QT_QPA_PLATFORM=offscreen` + `WA_DontShowOnScreen`, puis :
  1. visite **toutes les pages** et **tous les onglets** (`QTabWidget`) ;
  2. ouvre fiches joueur (notre club et adversaire), fiches club 1/2, prêts,
     offres, pré-contrats, dialogues ;
  3. exerce la composition auto, l'enregistrement de tactique, le staff, les
     4 onglets Finances, les 3 onglets Calendrier et les 3 filtres ;
  4. avance 70 jours et joue les matchs du jour (`start_match` +
     `finish_match_now`) ;
  5. re-visite toutes les pages après matchs ;
  6. scanne chaque **pixmap visible** : tout pixmap plus grand que son QLabel
     révèle un écusson rogné/décalé (nom du label, parent, infobulle).
- Deux modes : `fresh` (univers neuf) et `save` (copie TEMP de la sauvegarde
  utilisateur, jamais modifiée).

### BUGS TROUVÉS ET CORRIGÉS
1. **Écusson d'en-tête rogné** : le pixmap était dessiné en 64x64 dans un
   QLabel de 62x62. `draw_badge` reçoit désormais `size=62` → plus aucun
   débordement (constaté sur toutes les pages).
2. **Icône maillot de la boutique rognée** : pixmap 30x30 dans un label 28x28
   (rangée produit « Maillot »). Taille ramenée à **28**.
- Aucun autre débordement d'image, aucune exception de page/onglet, sur
  univers neuf **et** sur la sauvegarde réelle.

### TESTS
- `tests/global_smoke.py` ajouté en fin de `SUITES` (`tests/run_tests.py`) :
  il se termine par `RESULT: ALL OK` et sort en code 1 au moindre problème.
- `tests/test_images_audit.py` : nouveau contrôle **3c** — pixmap de l'écusson
  d'en-tête ≤ label, icône boutique ≤ label (boutique activée pour le test).

### VALIDATION
- `global_smoke.py fresh` : **problèmes 0**, `error.log` 0 octet (33 s).
- `global_smoke.py save` : **problèmes 0**, `error.log` 0 octet.
- Suite complète : **89 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` : **0 octet** (≈ 8 min).

### CAPTURES
- `data/apercu_global_header.png` : en-tête, écusson + maillot 62x62 nets.
- `data/apercu_global_boutique.png` : Finances > Exploitation > Boutique,
  icône maillot 28x28 et tarifs appliqués proprement.


## Annexe HD - Préparation bêta : propreté technique (03/11/2026)

### OBJECTIF
- « Je veux le jeu le plus clean possible avant de lancer une bêta test. »

### NETTOYAGE APPLIQUÉ
1. **Trace UI coupée par défaut** : `log_trace` écrivait à chaque changement de
   page ; `data/ui_trace.log` pesait **14 Mo**. Désormais muette sauf
   `FM2027_TRACE=1`, avec plafond 2 Mo et rotation en `.1`. Après la suite
   complète : le fichier **n'est pas recréé**.
2. **Journal de crash plafonné** : `data/fault.log` tourne en `.1` au-delà de
   512 Ko (conservé, il sert au diagnostic).
3. **Racine nettoyée** : `app.py.corrupt.bak` (1,4 Mo) archivé. Quatre modules
   morts (jamais importés) archivés : `calendar_service.py`, `league_table.py`,
   `model.py`, `theme.py`. `__pycache__/` supprimé.
4. **Données rangées** : 65 captures d'audit déplacées de `data/` vers
   `data/captures/`. Les 5 sauvegardes de test (`test_*.db`) sorties du dossier
   `data/saves/` : le menu **CHARGER UNE PARTIE** n'affiche plus que les
   4 carrières réelles.
5. **README réécrit** : il décrivait des fichiers inexistants (`views/`,
   `app_assembly.py`) et affichait des caractères corrompus. Il reflète
   maintenant l'architecture réelle, les emplacements de données, les tests et
   une checklist bêta (résolutions, rapport de bug, `error.log`).
6. **Table des transferts** : une nationalité vide affiche **« — »** au lieu de
   « N/A ».

### TESTS AJOUTÉS
- `tests/test_beta_clean.py` :
  1. scan des labels, boutons, onglets, tables et infobulles des 14 pages :
     **0 résidu** (« None », « NaN », « Traceback », « N/A », `{}`, mojibake…) ;
  2. trace muette par défaut, écriture et rotation quand activée ;
  3. racine sans fichier corrompu/backup.
- `tests/test_old_save_boot.py` : vrai boot (`init_db()` puis `MainWindow`) sur
  une copie de **chaque** sauvegarde présente — les 4 carrières réelles
  s'ouvrent sans erreur (migrations comprises). Ignoré si aucune sauvegarde.
- `tests/global_smoke.py` : scan des textes ajouté, en plus des images, sur
  univers neuf **et** sur copie de sauvegarde.

### VÉRIFICATIONS COMPLÉMENTAIRES
- Premier lancement **sans aucune sauvegarde** : écran de démarrage, catalogue
  vide, `error.log` 0 octet.
- `data/error.log` : **0 octet** après tous les essais.
- Aucun chemin absolu `C:\FM2027V2` / `C:\Users` codé dans les modules.

### VALIDATION
- Suite complète : **91 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` **0 octet** (≈ 7 min 15).
- `python tests\global_smoke.py fresh` et `save` : 0 problème.

### CAPTURE
- `data/captures/apercu_charger_partie_beta.png` : menu de chargement propre,
  4 carrières réelles, plus aucune sauvegarde de test.


## Annexe HE - Éditeur de sauvegarde autonome (03/11/2026)

### DEMANDE
- « Autre chose qu'un simple module triche : un éditeur permettant de modifier
  les stats des joueurs, les budgets des clubs, le niveau des infras, le staff,
  voir toute la base des joueurs avec leur potentiel et les changer de club…
  sans qu'il soit trop visible en jeu. »

### CHOIX D'INTÉGRATION : HORS DU JEU
- Aucun bouton, onglet, raccourci ni texte n'est ajouté dans le jeu. Rien ne
  pointe vers l'éditeur depuis l'interface : impossible de le confondre avec
  une fonction de jeu.
- L'éditeur est un programme séparé dans `editeur/` :
  - `EDITEUR.bat` (lancement) ;
  - `editeur_sauvegarde.py` (application) ;
  - `LISEZMOI.md` (mode d'emploi + « ne pas distribuer »).
- Il ouvre directement un fichier `.db` de `data/saves/` et travaille sur la
  copie choisie. Pour une bêta publique, il suffit de retirer le dossier
  `editeur/` de l'archive.

### FONCTIONS
1. **Clubs** : budget, réputation, division, nom de la salle. Table des 60 clubs.
2. **Joueurs** : toute la base (860+ joueurs), recherche, filtre par club,
   filtre « joueurs libres », tri par nom / niveau / potentiel / valeur / âge.
   - identité : prénom, nom, âge, poste, nationalité, numéro ;
   - club : transfert direct vers n'importe quel club ou statut « joueur libre » ;
   - 9 attributs affichés **/20 comme dans le jeu** (stockés 0-100 en base) ;
   - potentiel (`potential_fixed`), valeur, salaire, contrat, condition, moral ;
   - blessures, suspensions, cartons, liste des transferts ;
   - bouton **RECALCULER LA VALEUR** avec le même barème que le jeu.
3. **Staff** : 8 postes (adjoint, architecte, comptable, directeur sportif,
   marketing, kiné, préparateur physique, recruteur) : embauche, niveau 1-5,
   nom, nationalité.
4. **Infrastructures** : 9 niveaux (tribunes, médical, formation, marketing,
   éclairage, parking, vidéo, bénévoles, restaurant), 6 équipements, prix du billet.
5. **Sauvegardes** : intégrité SQLite, nombre de joueurs/clubs, création et
   restauration de copies de secours.

### GARDE-FOUS
- **Aucune migration de schéma** : l'éditeur ne crée, ne supprime et ne modifie
  aucune table ; il n'écrit que des colonnes existantes.
- **Copie automatique avant la première écriture** :
  `data/saves/editeur_backups/<sauvegarde>_AAAAMMJJ_HHMMSS_auto.db` ; 10 copies
  conservées. Ce sous-dossier n'est pas lu par le menu **CHARGER UNE PARTIE** :
  les copies de l'éditeur n'apparaissent jamais comme des carrières.
- **Restauration** : copie de sécurité de l'état courant avant remplacement.
- **Détection jeu ouvert** : verrou SQLite ou fichiers `-wal`/`-shm` → bandeau
  d'avertissement ; écritures bloquées si la base est verrouillée.
- **Validation stricte** : âge 15-60, attributs 1-20, potentiel 1-20,
  budget ≥ 0, etc. Les valeurs hors limites sont refusées avec un message.
- **Cohérence** :
  - changement de club → prêt et pré-contrat remis à zéro ;
  - numéro de maillot déjà pris → libéré automatiquement ;
  - potentiel < niveau → potentiel relevé au niveau ;
  - `player_attr_baseline` de la saison recalé sur les nouvelles valeurs pour
    que la progression affichée dans le jeu reparte de zéro.

### TESTS (`tests/test_save_editor.py`, 13 contrôles)
1. ouverture d'une sauvegarde neuve (60 clubs, 860 joueurs, 8 postes) ;
2. club : budget, réputation, division, salle ;
3. infrastructures : niveaux, équipements, tarif ;
4. joueur : 9 attributs, potentiel, valeur, salaire, transfert ;
5. numéro déjà pris → libéré ;
6. joueur libre sans casser le club d'origine ;
7. staff : 8 postes niveau 5 avec noms ;
8. valeur recalculée ;
9. copie de secours + intégrité `ok` ;
10. valeurs hors limites refusées ;
11. **la sauvegarde éditée s'ouvre dans le jeu sans erreur** (`init_db` +
    `MainWindow` + `refresh_all`) ;
12. modifications réelles via l'interface (joueur, staff, club, infras) ;
13. interface : 5 onglets peuplés, ouverture/fermeture propres.

### VALIDATION
- `test_save_editor.py` : **ALL OK**, `data/error.log` 0 octet.
- Suite complète : **92 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` 0 octet.

### CAPTURES
- `data/captures/apercu_editeur_clubs.png`
- `data/captures/apercu_editeur_joueurs.png`
- `data/captures/apercu_editeur_staff.png`
- `data/captures/apercu_editeur_infrastructures.png`
- `data/captures/apercu_editeur_sauvegardes.png`


## Annexe HE-bis - Éditeur : filtres et lisibilité des sauvegardes (03/11/2026)

### DEMANDE
- « Plus de filtres sur les colonnes, et que ce soit plus clair sur la
  sauvegarde de la base pour jouer avec. »

### FILTRES AJOUTÉS (onglet JOUEURS)
- **Poste** (Gardien, Défenseur, Universel, Pivot, Ailier).
- **Âge minimum / maximum** (0 = sans limite).
- **Niveau minimum** (0–20).
- **Potentiel minimum** (0–20).
- **Valeur minimum** (pas de 250 000 €, 0 = toutes).
- **Contrat** : tous, ≤ 1 an, ≤ 2 ans, ≤ 3 ans, expiré.
- **Statut** : disponible, blessé, suspendu, sur la liste, prêté, libre, retraité.
- Combinés à la recherche par nom, au filtre club, au filtre « joueurs libres »,
  à l'inclusion des retraités et au tri (club / nom / niveau / potentiel /
  valeur / âge).
- Compteur **« X / Y joueur(s) »** et bouton **RÉINITIALISER LES FILTRES**.
- **EXPORTER CSV** : exporte exactement la liste filtrée (séparateur `;`,
  UTF-8 BOM pour Excel), avec niveau, potentiel, 9 attributs /20, valeur,
  salaire, contrat, condition, moral et statut.

### FILTRES AJOUTÉS (onglet CLUBS)
- Recherche par nom, filtre par division, tri (division / nom / budget /
  réputation), compteur de clubs.

### SAUVEGARDE PLUS CLAIRE
- En-tête en deux lignes :
  - **chip d'état** : `PRÊTE · ÉCRITURE` (vert), `JEU OUVERT ?` (ambre, fichiers
    `-wal`/`-shm`), `VERROUILLÉE` (rouge) ;
  - métadonnées : fichier, taille, date de modification, club/division/saison,
    nombre de joueurs ;
  - bouton **DUPLIQUER POUR TESTER**.
- **DUPLIQUER POUR TESTER** crée `..._test.db` et bascule l'éditeur dessus :
  la carrière d'origine n'est plus touchée, la copie apparaît dans
  **CHARGER UNE PARTIE** pour jouer avec les modifications.
- Onglet SAUVEGARDES restructuré :
  - carte **SAUVEGARDE OUVERTE** : chemin complet, taille, date, intégrité
    SQLite, joueurs/clubs, boutons dupliquer / copier le chemin / ouvrir le
    dossier ;
  - section **COPIES DE SECOURS** : dossier affiché, explication « écriture
    immédiate », liste datée, création/restauration, ouverture du dossier.
- Les copies automatiques vont dans `editeur_backups/` : **invisibles** dans
  CHARGER UNE PARTIE.
- Bandeau permanent : « écriture immédiate + utiliser DUPLIQUER POUR TESTER ».
- Raccourcis : `Ctrl+F` recherche, `Ctrl+S` copie de secours, `Ctrl+D` dupliquer.
- Correction d'affichage : le formulaire suit désormais la ligne réellement
  sélectionnée après un changement de filtre.

### TESTS
`tests/test_save_editor.py` passe à **17 contrôles** :
- filtres cœur : poste, âge, niveau, potentiel, statut ;
- export CSV (en-tête + nombre de lignes) ;
- copie de travail indépendante (même base, autre fichier) ;
- filtres dans l'interface + compteur + réinitialisation ;
- filtre clubs + panneau sauvegarde (chemin, copie, liste).

### VALIDATION
- `test_save_editor.py` : **ALL OK**, `error.log` 0 octet.
- Suite complète : **92 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` 0 octet.

### CAPTURES MISES À JOUR
- `apercu_editeur_clubs.png` (recherche + division + tri)
- `apercu_editeur_joueurs.png` (filtres poste/âge/tri + export)
- `apercu_editeur_sauvegardes.png` (sauvegarde ouverte + copies de secours)
- `apercu_editeur_staff.png`, `apercu_editeur_infrastructures.png`


## Annexe HF - Cohérence des icônes directionnelles (03/11/2026)

### PROBLÈME SIGNALÉ
- « Les icônes de formes ne sont jamais toutes dans le bon sens entre les
  différents affichages, c'est perturbant. »

### LANGAGE VISUEL UNIFIÉ
| Glyphe | Usage unique |
| --- | --- |
| **→** | navigation / ouvrir une fiche, un rapport, une page |
| **▶** | lancer ou reprendre un match (play) |
| **▲ / ▼** | direction : tri, évolution, promotion / relégation |
| **◀ / ▶** | uniquement l'axe défense → attaque du terrain tactique |

Les glyphes **↗**, **↑** et **↓** ont été supprimés de toute l'interface.

### CORRECTIONS
1. **Bouton REPRENDRE** : il affichait à la fois une icône play et un `▶` dans
   le texte. Le doublon est retiré ; l'icône play reste seule.
2. **Bouton QUITTER LE JEU** : il utilisait l'icône « flèche retour » (kind 302).
   Nouvelle icône **power** dédiée (kind 303).
3. **Bouton OPTIONS** : il affichait trois barres (icône menu). Il utilise
   maintenant une **roue crantée** (kind 301) ; le bouton menu du bandeau garde
   les trois barres. L'ancien helper `_gear_icon_pixmap` (qui dessinait des
   barres) est renommé `_menu_icon_pixmap`.
4. **Navigation** : `FICHE ↗`, `RAPPORT ↗`, `RAPPORT RÉCENT ↗` et
   `RAPPORT • COUPE ↗` passent à **→** ; tous les boutons `FICHE` (classements,
   recherche, banc, prêts) affichent `FICHE →` ; `RAPPORT DU MATCH →`.
5. **Actions de message** : `▶ Voir le Mercato` et le lien
   `▶ Ouvrir le centre de match` passent à **→**.
6. **Tri du banc** : `NOTE ↓`, `FORME ↓`, `SALAIRE ↓`, `ÂGE ↑`, `CONTRAT ↑`
   deviennent **`NOTE ▼`, `FORME ▼`, `SALAIRE ▼`, `ÂGE ▲`, `CONTRAT ▲`**, avec
   une infobulle « ▼ = plus haut d'abord, ▲ = plus bas d'abord ».
7. **Évolutions** : la perte d'entraînement `↓` devient **▼** ; le badge de
   niveau de saison utilise **▲ / ▼** au lieu de `+1` / `▼` (le détail chiffré
   reste dans l'infobulle).
8. **Consignes individuelles** : l'icône `↗` de « Montée en puissance » devient
   **▲**, cohérente avec les autres indicateurs de progression.

### NOUVEAU TEST `tests/test_icon_consistency.py`
1. Source : plus aucun `↗`, `↑`, `↓` ; présence des libellés de tri ▲▼ et des
   icônes power/engrenage.
2. Interface : scan des labels, boutons, listes, onglets et infobulles de toutes
   les pages → aucun `↗/↑/↓`.
3. Navigation : tout bouton FICHE/RAPPORT/OUVRIR LE CENTRE utilise `→`, jamais
   `▶` ni `↗` ; le bouton REPRENDRE ne contient plus `▶` (icône seule).
4. Tri du banc : ordre et glyphes exacts.
5. **Orientation réelle** des icônes promotion/relégation : analyse des pixels
   opaques (tête en haut pour ▲, en bas pour ▼).
6. **Orientation réelle** des flèches de steppers QSpinBox (PNG générés).
7. Le bouton QUITTER n'utilise plus l'icône « retour ».

### VALIDATION
- `test_icon_consistency.py` : **ALL OK**.
- Suites ciblées (démarrage, calendrier, coupe, tactiques, dashboard) : **ALL OK**.
- Suite complète : **93 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` **0 octet**.

### CAPTURES
- `data/captures/apercu_icones_demarrage.png` (play, engrenage, power, menu)
- `data/captures/apercu_icones_tactiques.png` (tri ▼, FICHE →, axe ◀▶)
- `data/captures/apercu_icones_calendrier.png` (RAPPORT →)


## Annexe HG - Calendrier : étiquette « TON CLUB » sur les autres ligues (03/11/2026)

### PROBLÈME SIGNALÉ
- « Sur calendrier, sur les autres ligues c'est écrit TON CLUB, c'est
  perturbant et inutile. »

### CAUSE
- `build_division_fixture_card` créait une étiquette `TON CLUB` pour **chaque**
  match de division. Pour les matchs sans le club du joueur, seul le fond et la
  bordure étaient neutralisés (`border:none`) : le **texte restait visible**.
  Résultat : toutes les cartes des autres championnats affichaient « TON CLUB ».

### CORRECTION
- L'étiquette est désormais **créée et ajoutée uniquement si le match implique
  le club du joueur** (`is_own`). Les autres ligues n'affichent plus aucun
  « TON CLUB ».
- Le comportement reste correct si le club du joueur apparaît dans une vue de
  division (par exemple après un changement de division via l'éditeur) :
  l'étiquette est alors présente uniquement sur ses matchs.

### TEST (`tests/test_calendar_audit.py`, section 5)
- Passage en **Ligue 1** (autre division que le club de test) : les **90 cartes**
  sont contrôlées, aucune ne contient « TON CLUB ».
- Carte synthétique avec le club du joueur : « TON CLUB » présent.
- Carte synthétique entre deux autres clubs : « TON CLUB » absent.

### VALIDATION
- `test_calendar_audit.py` : **ALL OK**.
- Suite complète : **93 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` **0 octet**.

### CAPTURE
- `data/captures/apercu_icones_calendrier.png` : calendrier complet de la
  Ligue 2 (autre ligue) sans aucune étiquette « TON CLUB ».


## Annexe HH - Forme VND : même sens partout (03/11/2026)

### PROBLÈME SIGNALÉ
- « L'affichage de la forme des équipes VND n'est pas dans le même sens dans
  tous les menus. »

### CONSTAT
- **Direction du tableau de bord** : du plus ancien (gauche) au plus récent
  (droite), avec l'infobulle « le plus récent à droite ».
- **Classement autonome** : même sens (oldest → newest).
- **Fiche club** : sens inverse (plus récent à gauche) pour la tuile FORME, le
  bandeau de pastilles et les cartes de classement.
- **Périmètre incohérent** : le tableau de bord et le classement ne comptaient
  que le championnat, tandis que la fiche club incluait la coupe (et les
  amicaux dans sa tuile FORME).

### CORRECTION
1. **Sens unique** : toutes les séquences VND se lisent désormais **du plus
   ancien (gauche) au plus récent (droite)**, comme le tableau de bord.
2. **Périmètre unique** : la forme ne compte que les **matchs de championnat**
   partout (dashboard, classement, cartes de clubs, tuile et pastilles de la
   fiche club). Coupe et amicaux sont exclus.
3. **Fiche club** :
   - `form_by_club` repasse en ordre chronologique avant affichage des cartes ;
   - la tuile « FORME • 5 DERNIERS » et le bandeau de pastilles utilisent les
     5 derniers matchs de championnat dans le bon sens ;
   - la liste **DERNIERS RÉSULTATS** est également chronologique et son titre
     indique « DU PLUS ANCIEN AU PLUS RÉCENT » (elle garde toutes compétitions,
     avec leurs étiquettes COUPE/AMICAL).
4. **Infobulles** ajoutées sur les pastilles, la tuile FORME et le KPI du
   classement : « Forme en championnat : du plus ancien (gauche) au plus récent
   (droite) ».

### TESTS RENFORCÉS
- `test_dashboard_audit.py` : V N D déjà vérifié de gauche à droite.
- `test_competitions_audit.py` : la KPI **et** les pastilles de la carte du club
  doivent afficher exactement la même séquence chronologique ; la coupe reste
  exclue.
- `test_club_sheet_ui.py` : la tuile FORME et les pastilles de la fiche club
  doivent correspondre aux 5 derniers matchs de championnat, dans l'ordre
  chronologique (test ouvert sur le club du joueur).

### VALIDATION
- `test_club_sheet_ui.py`, `test_competitions_audit.py`,
  `test_dashboard_audit.py` : **ALL OK**.
- Suite complète : **93 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` **0 octet**.

### CAPTURES
- `data/captures/apercu_forme_dashboard.png` : tableau de bord, forme N V.
- `data/captures/apercu_forme_fiche_club.png` : fiche club, tuile N V, pastilles
  N V, cartes de classement N V, liste chronologique N puis V.


## Annexe HI - Objectifs du board : indulgence en début de saison (03/11/2026)

### DEMANDE
- « Direction sportive > objectif du board : être indulgent quand la saison
  démarre. C'est normal de ne pas pouvoir atteindre l'objectif en 1 ou 2 matchs ;
  il faut juger selon la possibilité de l'atteindre. »

### ANCIEN COMPORTEMENT
- Le classement actuel était comparé directement à la place visée : après une
  ou deux journées, une position provisoire pouvait afficher une alerte rouge,
  faire baisser la confiance et déclencher un avertissement du board.

### NOUVEAU COMPORTEMENT
1. **Phase de lancement : les 3 premiers matchs de championnat.**
   - pastille bleue **« … OBJECTIF • Xe/Y »** au lieu d'un verdict ;
   - sous-titre : « début de saison : évaluation après 3 matchs » ;
   - confiance neutre (`+5` ou `+8`), **aucun avertissement**, **aucun gel des
     transferts** ;
   - la confiance des supporters ne baisse pas sur cette phase.
2. **Après 3 matchs : évaluation par la faisabilité**, pas seulement le rang :
   - retard en points sur la place visée ;
   - matchs restants et points encore gagnables (`+3 par match`) ;
   - écart de places encore rattrapable (`slack` calculé sur les matchs restants).
   - **✔ sous contrôle** : place visée déjà atteinte ;
   - **⚠ atteignable** (ambre) : retard compatible avec les matchs restants ;
   - **⚠ compromis** (rouge) : retard trop important pour la fin de saison.
3. **Infobulle détaillée** : position, matchs joués/restants, retard en points,
   maximum encore gagnable, statut.
4. **Avertissement du board et gel des transferts** uniquement après 3 matchs
   et si la confiance passe sous les seuils (30 % / 22 %).
5. Le nombre de matchs joués est lu dans les **fixtures de championnat** (plus
   fiable que le classement, y compris après édition d'une sauvegarde).

### TESTS (`test_dashboard_audit.py`)
- **0 match** : pastille « … », sous-titre « début de saison », confiance 65 %.
- **2 défaites** : toujours en lancement, confiance 65 %, pas de gel, pas
  d'avertissement.
- **3 matchs** : la phase de lancement se termine et le board évalue.

### VALIDATION
- `test_dashboard_audit.py` : **ALL OK**.
- Suite complète : **93 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` **0 octet**.

### CAPTURE
- `data/captures/apercu_forme_dashboard.png` : saison 9, 2 matchs joués,
  « … TITRE • 2e/1 », sous-titre « début de saison : évaluation après
  3 matchs », confiance 70 %.


## Annexe HJ - Éditeur : tri par colonnes et baisse des infrastructures (03/11/2026)

### DEMANDES
- « Éditeur : il faut des tris sur les colonnes. »
- « J'ai tenté de baisser les infras sur un club mais ça ne semble pas avoir
  marché. »

### 1) TRI PAR CLIC SUR LES EN-TÊTES
- **Clubs** : ID, nom, division, réputation, budget, saison, salle.
- **Joueurs** : ID, nom, club, poste, âge, niveau, potentiel, valeur, salaire,
  contrat, statut.
- **Sauvegardes** : fichier, date, taille.
- Tri **numérique réel** (pas alphabétique) grâce à `SortableItem` : budget
  16 129 924 € passe avant 600 000 €, âge 9 avant 40, etc.
- Le tri est conservé après une modification/actualisation ; la ligne
  sélectionnée est retrouvée par son ID, pas par son ancienne position.
- Le tri par liste déroulante reste disponible (club / nom / niveau / potentiel
  / valeur / âge) et sert d'ordre initial.

### 2) BAISSE DES INFRASTRUCTURES
**Cause :** le jeu répare automatiquement les niveaux au chargement depuis :
- `meta.facility_max_<bâtiment>` (plus haut niveau historique) ;
- les chantiers `facility_project` terminés ;
- pour l'arène, les anciens paiements/actualités « Tribunes ».
Une baisse écrite seulement dans `facility` était donc remontée.

**Correction :**
- L'éditeur pose un **plafond manuel** `facility_editor_cap_<bâtiment>` et
  abaisse aussi `facility_max_<bâtiment>` et les cibles historiques ;
- les chantiers **en cours** au-dessus du nouveau niveau sont annulés ;
- `_repair_facility_levels` respecte ce plafond (niveaux et équipements) ;
- `_infer_arena_level_from_finance` ne peut plus reconstruire l'arène au-dessus ;
- dès qu'un **vrai chantier se termine dans le jeu**, le plafond de ce bâtiment
  est supprimé pour laisser une progression normale.
- Seuls les champs **modifiés** reçoivent un plafond : ouvrir puis appliquer
  sans rien changer ne verrouille pas les autres bâtiments.

**Précision :** l'onglet INFRASTRUCTURES concerne le **club du joueur (club 1)**.
Les autres clubs n'ont pas de campus séparé dans la base ; l'écran l'indique
désormais explicitement.

### TESTS
`tests/test_save_editor.py` :
- **3b** : création d'un historique arena 8 + plafond 8, puis baisse éditeur à 3
  → `facility` = 3, plafond = 3, chantiers historiques alignés ;
- **14** : au chargement réel du jeu (`init_db` + `MainWindow` + `refresh_all`),
  l'arène reste à 3 et le médical à 2 (pas de réparation vers le haut) ;
- **15** : tri par en-tête vérifié sur niveau, âge, budget et nom ; la sélection
  suit le bon joueur après tri.

### VALIDATION
- `test_save_editor.py` : **ALL OK** (18 contrôles).
- Suites infrastructures : **ALL OK**.
- Suite complète : **93 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` **0 octet**.

### CAPTURES
- `data/captures/apercu_editeur_clubs.png` : tri budget décroissant.
- `data/captures/apercu_editeur_joueurs.png` : tri potentiel décroissant.
- `data/captures/apercu_editeur_infrastructures.png` : club concerné affiché.


## Annexe HK - Installateur bêta Windows (03/11/2026)

### LIVRABLE
- `release\FutsalManager2027_Setup_2027.2.exe` — **70 478 056 octets** (~67 Mo).
- `release\SHA256.txt`.
- `release\LISEZMOI_BETA.txt`.
- SHA256 : `4B0BBAEE2D8F1EC6594E01332FBCB30DF37239959B350E59A5FE33ABB759827E`.

### COMPILATION
- PyInstaller **6.22.0**, Python 3.13.2, PySide6.
- Jeu : `FutsalManager2027.exe` (one-dir, `_internal` inclus).
- Éditeur : `FutsalManager2027Editeur.exe` (one-dir séparé, installé dans
  `Editeur\`).
- Icône **data/fm27.ico** sur les deux exécutables, le setup et les raccourcis.
- Installateur : Inno Setup **6.7.3**, français, installation **par utilisateur**
  (aucun droit administrateur).

### ADAPTATIONS POUR LA VERSION COMPILÉE
- `BASE_DIR` = `%APPDATA%\FM2027V2` (sauvegardes, logs, options) ;
- nouveaux chemins d'assets en lecture seule (`ASSET_DIR`) pour logo, bannière,
  fond, splash : les images restent dans l'installation ;
- icônes de combos/steppers générées dans `%APPDATA%\FM2027V2\data\icons`
  (dossier inscriptible, plus dans Program Files) ;
- sauvegardes de code désactivées en mode compilé (inutiles et non inscriptibles) ;
- l'éditeur compilé lit/écrit aussi `%APPDATA%\FM2027V2\data` pour retrouver les
  carrières du jeu.

### INSTALLATEUR
- Dossier : `%LOCALAPPDATA%\Programs\Futsal Manager 2027`.
- Groupe Démarrer : **Futsal Manager 2027**.
  - `Futsal Manager 2027` (jeu) ;
  - `Futsal Manager 2027 — Éditeur` (si l'option est cochée) ;
  - `Désinstaller Futsal Manager 2027`.
- Case optionnelle **« Installer l'éditeur de sauvegarde (outil avancé) »**,
  décochée par défaut : le jeu reste propre pour une bêta publique, l'éditeur
  est proposé aux testeurs avancés.
- Raccourci bureau optionnel pour le jeu.
- **Aucune sauvegarde utilisateur n'est incluse** : seuls les assets du jeu
  (logo, bannière, fond, splash) sont embarqués. Une mise à jour ou une
  désinstallation ne touche pas `%APPDATA%\FM2027V2`.
- `LISEZMOI_BETA.txt` installé dans le dossier du jeu (chemins des sauvegardes,
  error.log, éditeur, rapport de bug).

### VÉRIFICATIONS
- Jeu compilé lancé hors écran (APPDATA temporaire) : processus stable,
  `error.log` 0 octet, assets chargés.
- Jeu compilé avec une **vraie sauvegarde** (copie de la carrière saison 9) :
  démarrage stable, `error.log` et `fault.log` 0 octet.
- Éditeur compilé lancé hors écran : stable, retrouve les sauvegardes APPDATA.
- Installation silencieuse testée : jeu + éditeur + `fm27.ico` + readme + désinstalleur.
- Raccourcis vérifiés : cibles correctes, icône `fm27.ico` pour le jeu et l'éditeur.
- Désinstallation testée : dossier et groupe Démarrer supprimés, sauvegardes
  APPDATA conservées.
- Suite complète : **93 suites PASS, 0 FAIL** · `data/error.log` **0 octet**.

### REMARQUE BÊTA
- L'installateur n'est **pas signé** : Windows SmartScreen peut afficher un
  avertissement « Éditeur inconnu ». Pour le supprimer, il faudra un certificat
  de signature de code.


## Annexe HL - Immersion match day : avant-match, direct, vestiaire (07/11/2026)

### DEMANDE
- Avant-match + causerie.
- Commentaire live + sons de salle.
- Après-match : vestiaire + conférence de presse.

### AVANT-MATCH
- Le dialogue de confirmation affiche désormais une mise en scène :
  - **ARRIVÉE AU GYMNASE** : affluence estimée et remplissage ;
  - **VESTIAIRE** : ambiance selon derby / moral du groupe ;
  - **ADVERSAIRE** : forme récente et joueur dangereux ;
  - **ENJEU** : objectif du board et position actuelle.
- La causerie d'avant-match garde ses effets réels et ajoute une citation du
  capitaine (derby ou match normal).
- Les données viennent de `league_standing`, `fixture`, `player`, `facility` et
  `meta` (rival, objectif).

### COMMENTAIRE LIVE + SONS
- Nouveau module `immersion.py` :
  - `commentary_line()` : lignes de commentaire courtes, nettoyées du HTML et
    des timestamps, avec préfixes par catégorie (but, arrêt, carton, pause…).
  - `ArenaSound` : WAV synthétisés à la première utilisation dans `data/audio`
    (sifflet, buzzer, but, arrêt, frappe, foule, applaudissements).
- Centre de match :
  - bandeau de commentaire sous le chrono ;
  - nouvel onglet **COMMENTAIRE** avec historique coloré ;
  - bouton **SON : ON / SON : MUET**, choix conservé dans `game_options.json` ;
  - ambiance de fond démarrée au coup d'envoi, arrêtée au coup de sifflet final ;
  - sons déclenchés par les événements (but, arrêt, carton, temps mort, etc.).
- Aucun asset externe. En mode hors écran ou avec `FM2027_NO_AUDIO=1`, tout est
  silencieux et aucun WAV n'est créé (tests reproductibles).

### APRÈS-MATCH
- Nouvelle scène **VESTIAIRE** avant le rapport :
  - ambiance selon le résultat ;
  - citations du héros du match, du gardien et du capitaine ;
  - avatars et score.
- La conférence de presse s'ouvre ensuite si le joueur continue :
  - première question adaptée au résultat (réponses existantes) ;
  - deuxième question **« le mot aux supporters »** avec effet réel sur la
    confiance des supporters et ajout dans les actualités.
- `PASSER` permet de sauter la scène ; le mode accéléré ignore tout.

### TESTS
- Nouveau `tests/test_immersion.py` branché dans la suite :
  1. commentaire nettoyé et préfixé ;
  2. sons désactivés hors écran, aucun fichier créé ;
  3. ticker + journal branchés sur un but ;
  4. avant-match : salle, vestiaire, adversaire, enjeu ;
  5. vestiaire accepté → passage en conférence.
- `test_coaching_options.py` et `test_staff_delegations.py` restent OK
  (causeries/interviews déléguées).
- Suite complète : **94 suites PASS, 0 FAIL** · `data/error.log` **0 octet**.

### CAPTURES
- `apercu_avant_match.png` : arrivée, vestiaire, adversaire, enjeu.
- `apercu_causerie.png` : citation du capitaine + tons de causerie.
- `apercu_commentaire_live.png` : ticker, onglet COMMENTAIRE, bouton SON.
- `apercu_vestiaire.png` : héros, gardien, capitaine.
- `apercu_conference_presse.png` : salle de presse et première question.


## Annexe HM - QA immersion, rapport de bug et onboarding (07/11/2026)

### 1) QA IMMERSION
- Nouveau `tests/test_immersion_flow.py` : parcours complet avec une vraie
  sauvegarde copiée :
  1. avant-match accepté → match lancé ;
  2. commentaire de coup d'envoi présent, chrono/timer actifs ;
  3. fin de match : vestiaire et presse ignorés proprement, rapport enregistré,
     `error.log` à 0.
- Vérifications complémentaires :
  - `tests/test_immersion.py` : commentaire, sons coupés hors écran, avant-match,
    vestiaire ;
  - génération réelle des WAV testée à part (7 fichiers, QSoundEffect chargé) ;
  - captures d'écran des 5 scènes.
- Petits bugs corrigés pendant la QA :
  - doublon possible du même joueur dans le vestiaire (héros = capitaine) ;
  - en-tête de la presse renommé **CONFÉRENCE DE PRESSE** ;
  - import manquant `QPlainTextEdit` pour le formulaire de rapport.

### 2) RAPPORT DE BUG
- Nouveau `support.py` : `create_bug_report()` construit un ZIP autonome avec :
  - `rapport.txt` (version, OS, Python/PySide6, club/saison/date, description) ;
  - `error.log`, `fault.log`, `game_options.txt`, `ui_trace.log` si présents ;
  - **copie optionnelle de la sauvegarde active** via `sqlite3.backup` (jamais
    le fichier original).
- UI : bouton **SIGNALER UN BUG** dans les options (accueil et en jeu), dialogue
  avec description et case « inclure la sauvegarde » cochée par défaut.
- Les rapports vont dans `data/reports/rapport_bug_AAAAMMJJ_HHMMSS.zip`.
- `tests/test_bug_report.py` : contenu du ZIP, copie SQLite valide, sauvegarde
  intacte, option sans copie.

### 3) ONBOARDING
- Panneau **PREMIERS PAS** accessible depuis la Direction sportive et affiché
  une seule fois après le premier lancement d'une carrière (hors écran/tests :
  auto-affichage désactivé).
- Quatre étapes suivies en base :
  1. composer le cinq ;
  2. choisir une causerie avant-match ;
  3. jouer le premier match ;
  4. repérer une recrue au mercato.
- Boutons directs TACTIQUES / MATCH / MERCATO, **PLUS TARD** et **NE PLUS
  AFFICHER**. L'auto-affichage s'arrête après 3 matchs de championnat.
- `tests/test_onboarding.py` : 4 étapes, causerie/mercato marqués, pas
  d'auto-affichage en mode test.

### VALIDATION
- Suite complète : **97 suites PASS, 0 FAIL** · `RESULT : ALL OK` ·
  `data/error.log` **0 octet**.

### CAPTURES
- `apercu_onboarding.png`, `apercu_rapport_bug.png`
- `apercu_avant_match.png`, `apercu_causerie.png`,
  `apercu_commentaire_live.png`, `apercu_vestiaire.png`,
  `apercu_conference_presse.png`


## Annexe HN - Audit moteur / equilibrage (07/11/2026)

### 1) PROTOCOLE
- Trois echantillons deterministes, hors ecran, sans toucher aux sauvegardes :
  1. **800 matchs** avec appariements aleatoires dans l'univers (comparaison
     avant/apres) ;
  2. **1200 matchs** stratifies (favoris, divisions, cartons, 10 m) ;
  3. **1320 matchs intra-division** (conditions reelles de championnat).
- Diagnostic supplementaire : distribution des fautes par equipe et des 10 m
  par match, grace a deux compteurs non intrusifs ajoutes a l'etat d'equipe
  (`fouls`, `ten_meter`).

### 2) CE QUE L'AUDIT A REVELE
- **Regle du 10 m incorrecte** : le compteur de fautes etait remis a zero au
  6e coup franc. Une mi-temps ne pouvait donc produire qu'un seul 10 m, alors
  que la regle futsal accorde un 10 m pour la 6e faute **et chacune des
  suivantes**.
- **Fautes trop dispersees** : jusqu'a 18 fautes pour une equipe dans un match,
  ce qui produisait des fins de mi-temps irrealistes.
- Le reste etait dans les clous : buts, avantage du terrain, cartons, favoris.

### 3) CORRECTIONS
- `match_engine.py` :
  - 10 m accorde a chaque faute a partir de la 6e de la mi-temps ;
  - le 10 m compte desormais comme une frappe (cadree si but ou arret) ;
  - frein de prudence : a partir de 5 fautes dans la mi-temps, la probabilite
    de faute est reduite (x0,65), comme une equipe qui evite le 10 m ;
  - compteurs `fouls` et `ten_meter` exposes pour les audits.
- `app.py` (match en direct) : meme frein de prudence, et le journal affiche
  desormais la bonne faute (« 7e faute cumulee », plus « 6e » a chaque fois).
- Aucun changement aux sauvegardes, a `data/active_save.txt` ou aux builds.

### 4) MESURES AVANT / APRES (800 matchs, meme protocole)
| Indicateur | Avant | Apres |
|---|---|---|
| Buts / match | 4,88 | 4,92 |
| 1X2 | 44,6 / 16,4 / 39,0 % | 45,5 / 15,6 / 38,9 % |
| Tirs (cadres) | 33,1 (17,0) | 33,8 (17,5) |
| Arrets / corners | 12,5 / 4,4 | 12,8 / 4,4 |
| Cartons (rouges) | 3,58 (0,21) | 3,45 (0,21) |
| Buts sur 10 m | 0,14 | 0,19 |
| Clean sheets / 0-0 | 22,2 % / 0,8 % | 21,0 % / 0,9 % |
| Matchs a 8 buts et + | 12,5 % | 13,1 % |

### 5) MESURES INTRADIVISION (1320 matchs, conditions de championnat)
- **4,69 buts/match**, 33,8 tirs, 45,6 / 18,6 / 35,8 % (domicile/nul/exterieur).
- Par division : 4,46 a 5,01 buts/match ; ecart domicile/extérieur stable.
- **11,7 fautes/match** (5,9 par equipe), **3,35 cartons** (3,16 jaunes,
  0,19 rouge).
- **10 m : 0,80 tir/match**, 0,196 but, **24,6 % de conversion**, et 35,8 % des
  matchs avec au moins un 10 m.
- 18,1 % de clean sheets, 0,6 % de 0-0, 9,5 % de matchs a 8 buts et plus.
- Favoris (reputation) : +20 -> 79,2 % de victoires a domicile ; +10 a 19 ->
  64,2 % ; equilibre -> 47,9 / 15,7 / 36,4 % ; outsider -20 -> 20,5 %.
- Le taux de nuls global plus bas (15,6 %) vient des appariements aleatoires
  entre divisions ; en conditions reelles (intra-division) il remonte a 18,6 %.

### 6) TEST DE REGRESSION
- Nouveau `tests/test_engine_balance.py` (2 s, sans base de donnees) :
  1. buts/match, 1X2, tirs, arrets, clean sheets, 0-0, matchs a 8 buts ;
  2. fautes, cartons, rouges ;
  3. 10 m avec profil discipline ;
  4. profil agressif : plusieurs 10 m dans une mi-temps possible (max >= 3),
     conversion et coherence fautes/10 m ;
  5. favori nettement superieur : victoires et exploits bornes ;
  6. determinisme du score, des tirs, des fautes et des buteurs.
- Ajoute a `tests/run_tests.py` (98 suites).

### 7) VALIDATION
- Suite complete : **98 suites PASS, 0 FAIL** - `RESULT : ALL OK` -
  `data/error.log` **0 octet** (554 s).
- `test_balance_soak.py` (saison complete) : 599 matchs simules,
  4,68 buts/match, 0 erreur.
- Aucun `.exe` reconstruit.


## Annexe HO - Attributs cachés, étoiles et scouting imparfait (15/11/2026)

### 1) ATTRIBUTS CACHÉS
- Neuf traits mentaux/cachés, jamais affichés en chiffres :
  **sang-froid, régularité, matchs à enjeu, activité, agressivité, leadership,
  professionnalisme, fragilité, polyvalence**.
- Ils sont dérivés de façon **stable** à partir de l'identité du joueur
  (id/nom/poste/âge) : aucune migration de sauvegarde, mêmes traits après
  rechargement, et aucun risque d'écraser les données existantes.
- Le poste et l'âge orientent le profil (un gardien est plus calme, un ailier
  plus actif, un vétéran plus professionnel, etc.) sans caricature.

### 2) NIVEAU ET POTENTIEL EN ÉTOILES
- Échelle **0,5 à 5 étoiles par demi-pas** : `½`, `★`, `★½`, `★★`…
- Le niveau et le potentiel ne sont plus affichés en `/20` dans l'interface
  du jeu : fiches joueurs, marché, effectif, académie, prêts, formation,
  comparaisons et rapports de scouting.
- Les notes de **performance** (note de match, forme, moral) restent en `/20` :
  elles ne révèlent pas le niveau réel du joueur.
- L'éditeur de sauvegarde conserve les valeurs internes pour l'administration.

### 3) ERREUR DE SCOUTING
- `scout_star_band()` estime le niveau et le potentiel avec :
  - un **biais stable** par joueur et par recruteur ;
  - une **amplitude** qui dépend de la fiabilité, de la connaissance, du niveau
    du recruteur et du nombre de rapports ;
  - le **potentiel** plus difficile à percer que le niveau actuel.
- Un recruteur faible peut donc **surestimer ou sous-estimer** un joueur.
- La fiche affiche une ligne de confiance :
  `N rapports • recruteur niv. X/5 • fiabilité Y % • erreur possible ±Z ★`.
- Les indices sur les traits cachés sont eux aussi qualitatifs et peuvent être
  faux avec un mauvais recruteur ; ils restent invisibles sous 25 % de connaissance.
- Les rapports de scouting dans la messagerie affichent désormais étoiles,
  potentiel estimé et sources d'erreur.

### 4) STATISTIQUES DÉTAILLÉES
- Nouveau journal par match : tirs, tirs cadrés, passes tentées/réussies,
  tacles, interceptions, fautes, minutes, buts encaissés.
- Nouveaux totaux de saison correspondants, plus clean sheets.
- Alimentés par les **matchs live** et par les **matchs IA**.
- La fiche joueur affiche un panneau **STATISTIQUES DÉTAILLÉES** : MJ, buts,
  passes déc., tirs, cadrés, % cadrés, passes, % passes, tacles, interceptions,
  fautes, minutes ; pour les gardiens : arrêts, % arrêts, clean sheets, encaissés.
- Les 5 derniers matchs gagnent un tooltip détaillé (tirs, passes, duels, minutes).

### 5) PRISE EN COMPTE DANS LE MATCH
- Moteur IA (`match_engine.py`) :
  - sang-froid : conversion et 10 m ;
  - régularité + professionnalisme : réduction de la variance de forme ;
  - activité : attaque/défense et fatigue ;
  - agressivité : fautes et cartons ;
  - leadership : poussée dans les fins de match ;
  - matchs à enjeu : coupes et grands rendez-vous ;
  - fragilité : risque de blessure ;
  - notes récentes : la forme du jour tient compte des 3+ dernières notes.
- Moteur live (`app.py`) : mêmes traits via le profil d'équipe et les effets
  individuels (tirs, passes, fautes, fatigue, blessures), plus les matchs à enjeu.
- Les attributs visibles (technique, passe, finition, défense, dribble, vitesse,
  placement, endurance, gardien) étaient déjà pris en compte ; ils le restent.

### 6) TEST DE RÉGRESSION
- Nouveau `tests/test_hidden_scouting.py` :
  1. traits stables, bornés, profil de poste ;
  2. étoiles et demi-étoiles ;
  3. fourchette de scouting plus large avec un faible recruteur, exacte à haut niveau ;
  4. effet mesuré des traits hauts/bas sur les résultats ;
  5. agressivité cachée -> plus de fautes ;
  6. stats joueur cohérentes avec les totaux d'équipe ;
  7. notes récentes -> forme du jour.
- `tests/test_loan_profiles.py` vérifie que les fiches n'affichent plus de niveau
  numérique et contiennent les sections Mental caché / Statistiques détaillées.
- `tests/test_immersion_flow.py` vérifie l'écriture des stats détaillées après un match live.
- Suite complète : **99 suites PASS, 0 FAIL** ; `RESULT : ALL OK` ;
  `data/error.log` **0 octet** (503 s).
- Aucune sauvegarde utilisateur modifiée, aucun `.exe` reconstruit.
- Capture : `apercu_fiche_scouting.png`, `apercu_fiche_stats.png`,
  `apercu_scouting_erreur.png` (étoiles, mental caché, stats, erreur de scout).


## Annexe HP - Terrain 2D : fluidité, mouvement réel et synchronisation texte (15/11/2026)

### 1) BOUCLE DE RENDU
- Passage de ~30 fps à **~60 fps** (`FPS_MS = 16`).
- Le pas physique utilise un **dt réel** borné (1/120 à 1/30 s) : vitesses,
  accélérations et freinages ne dépendent plus de la cadence de la machine.
- Vitesses exprimées **par seconde** : course ~0,46 unité/s, frappe ~1,82,
  conduite ~0,62. Les animations restent bornées (aucun téléport).
- Le timer du terrain reste actif pendant le direct, même quand aucun joueur
  n'a strictement fini sa course : le terrain ne se fige plus.

### 2) MOUVEMENT RÉEL DES JOUEURS
- Le porteur **progresse vers la cage adverse** balle au pied.
- Le gardien vit dans sa cage, glisse latéralement avec le ballon et sort
  légèrement quand son équipe attaque.
- Le pressing, les appels, le repli et le bloc glissant continuent de suivre
  les consignes tactiques.
- **Écartement des pions** : une répulsion douce évite les superpositions
  (pressing, corner, célébration), sans à-coups.
- Hystérésis du porteur : le ballon ne saute plus d'un joueur à l'autre à
  chaque frame.
- Les acteurs cités par le texte (passeur, tireur, fautif, gardien, corner)
  convergent vers le ballon et sont entourés d'un halo temporaire.

### 3) FIDÉLITÉ TEXTE -> TERRAIN
- **Passe** : le receveur nommé est retrouvé et le ballon le suit réellement
  pendant ~1 s, même après le verrou d'action.
- **Tir** : le tireur est maintenant transmis au terrain (`detail=shot_name`)
  et mis en avant ; le ballon part vers la cage.
- **Arrêt** : correction du côté du gardien (le terrain visait l'équipe
  adverse) ; le ballon va vers le bon gardien.
- **Récupération** : correction de la possession (le terrain donnait le ballon
  à l'adversaire du récupérateur) ; le ballon reste au récupérateur.
- **Faute** : le fautif cité est transmis et mis en avant.
- **Corner** : le tireur le plus proche est envoyé au coin et le ballon vise
  le poteau de corner.
- **But** : buteur, flash, célébration et ballon au fond des filets restent
  synchronisés, y compris après le tick suivant.

### 4) HORLOGE FLUIDE
- Le moteur continue de résoudre un évènement toutes les 20 s simulées, mais
  l'horloge affichée avance **en continu** entre deux ticks (timer 100 ms).
- La vitesse de l'horloge suit le réglage 1×..5× et se fige en pause ou pendant
  un ralenti de but.
- Le score et les évènements restent la propriété exclusive du moteur : le
  terrain et l'horloge sont en lecture seule.

### 5) TESTS
- `tests/test_pitch_flow.py` : pas de saut > 0,05, ballon physique, passe
  nommée suivie, **turnover rendu au récupérateur**, **arrêt vers le bon
  gardien**, **tireur nommé mis en avant**.
- `tests/test_motion_step.py` : 5/5 joueurs bougent, ballon collé au porteur,
  vitesse plafonnée, verrou de tir respecté.
- `tests/test_match_pitch2d.py` : déterminisme OFF/ON terrain, robustesse,
  verrou de tir, célébration qui survit au tick, captures.
- `tests/test_immersion_flow.py` : parcours complet et stats détaillées.
- Suite complète : **99 suites PASS, 0 FAIL**, `RESULT : ALL OK`,
  `data/error.log` **0 octet** (509 s).
- Capture : `apercu_match_2d.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.




## Annexe HQ - Étoiles vectorielles, temps réel strict et 2D vivant (15/11/2026)

### 1) ÉTOILES VISUELLES
- Nouveau rendu vectoriel `star_pixmap()` / `StarRatingWidget` dans
  `ui_components.py` : les étoiles sont dessinées par `QPainter`, plus jamais
  écrites avec les caractères `★`, `☆` ou `½`.
- Les demi-étoiles sont réellement remplies à moitié (clip vectoriel), pas
  affichées comme du texte.
- Remplacement dans les écrans principaux :
  - fiche joueur (niveau + potentiel) ;
  - marché (colonnes NIV. / POT.) ;
  - effectif (tableau et cartes de club) ;
  - académie (jeunes et promotions) ;
  - prêts (entrants/sortants) ;
  - formation (cartes de progression) ;
  - carrière (niveau par saison) ;
  - fiche express, aperçu banc, fiches de contrat.
- Les notes de performance restent numériques (`/20`) : ce ne sont pas le
  niveau ou le potentiel du joueur.
- Les tooltips et messages ne contiennent plus de séries d'étoiles écrites :
  ils renvoient vers l'affichage visuel.

### 2) TEMPS RÉEL STRICT
- Nouveau barème de vitesse :
  - **1× = temps réel strict** : 20 s réelles par tranche de 20 s simulées,
    soit ~40 minutes pour un match ;
  - 2× = ~20 min, 3× = ~10 min, 4× = ~4 min, 5× = ~2 min.
- L'horloge est **fluide** (timer 100 ms) et avance à 1 seconde de match par
  seconde réelle en 1× ; elle se fige en pause et pendant un ralenti de but.
- Le moteur reste autoritaire : les évènements et le score sont toujours
  décidés par `simulate_event`, le terrain ne fait que les représenter.

### 3) TERRAIN 2D EN TEMPS RÉEL
- Rendu **~60 fps**, pas physique en dt réel (1/120 à 1/30 s).
- Mouvement continu : porteur qui progresse, gardien qui glisse, pressing,
  repli, appels, écartement des pions, halo de l'acteur cité.
- **Circulation de balle visuelle** entre deux ticks : toutes les 2,4 à 4,8 s
  réelles, une passe courte est jouée entre coéquipiers pour garder le match
  vivant, sans modifier le score, les stats ni le texte.
- Synchronisation texte -> terrain :
  - passeur/receveur suivis ;
  - tireur mis en avant ;
  - arrêt dirigé vers le bon gardien ;
  - récupération rendue au récupérateur ;
  - fautif, corner, buteur et célébration cohérents.
- Le verrou de balle et les durées d'animation suivent la vitesse choisie.

### 4) VALIDATION
- `tests/test_loan_profiles.py` vérifie la présence des **widgets d'étoiles**
  et l'absence de niveau numérique.
- `tests/test_immersion_flow.py` vérifie le mode **1× temps réel** (20 000 ms)
  et une horloge à 1,0 seconde de match par seconde réelle.
- `tests/test_pitch_flow.py` vérifie passe nommée, turnover, arrêt et tireur.
- `tests/test_pitch_flow.py` / `test_motion_step.py` / `test_match_pitch2d.py`
  couvrent mouvement, vitesse bornée, déterminisme et robustesse.
- Suite complète : **99 suites PASS, 0 FAIL**, `RESULT : ALL OK`,
  `data/error.log` **0 octet**.
- Captures : `apercu_fiche_stats.png`, `apercu_marche_etoiles.png`,
  `apercu_match_2d.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.



## Annexe HR - Phases de construction, tactiques réelles et attributs en 2D (15/11/2026)

### 1) PHASES DE CONSTRUCTION
Le terrain lit désormais une vraie phase de jeu, mise à jour à chaque frame :
- **CONSTRUCTION BASSE** : ballon dans le premier tiers, défenseurs bas et larges ;
- **CONSTRUCTION** : première relance / progression médiane ;
- **PROGRESSION** : ballon dans la moitié adverse sans être dans la surface ;
- **DERNIER TIERS** : appels plus agressifs des attaquants vers la surface ;
- **TRANSITION** : récupération ou style contre, course vers l'avant ;
- **PHASE ARRÊTÉE** : corner, faute, temps mort ;
- **BLOC DÉFENSIF** : équipe sans possession.
La phase est affichée dans un badge sobre en haut à gauche du terrain.

### 2) LECTURE RÉELLE DES TACTIQUES
- **Système / formation** : 2-2, 3-1, 4-0, 1-2-1, 1-1-2 (et gardien volant replié
  sur une base 4-0) → les slots de base changent réellement.
- **Largeur** : Large écarte les lignes, Étroite resserre le bloc.
- **Axe de jeu** : Ailes écarte les joueurs de couloir, Axe les rapproche.
- **Pressing / bloc** : la hauteur du bloc et le nombre de presseurs changent.
- **Mentalité** : offensive pousse, prudente se protège.
- **Tempo** : Rapide accélère la circulation et avance le bloc, Patient temporise.
- **Preset** : possession, pressing, contre, powerplay, équilibré.
- Les consignes de coach en cours de match mettent à jour `tactics_2d` pour que
  le terrain réagisse immédiatement aux changements.

### 3) ATTRIBUTS DES JOUEURS DANS LE 2D
- **Vitesse** : facteur de course réel (0,74 à 1,20 ×).
- **Accélération** : lissage de la vitesse et des changements de direction.
- **Passe / technique / placement** : pondèrent le choix du receveur.
- **Dribble / finition** : orientent la progression et les appels en dernier tiers.
- **Endurance / condition** : réduisent la vitesse de course.
- **Traits cachés** : activité, agressivité et professionnalisme influencent
  pressing, fautes et fatigue visuelle.
- Le porteur progresse vers la cage, le gardien glisse, les pions s'écartent.

### 4) CIRCULATION VISUELLE PILOTÉE
- Toutes les 1,8 à 4,8 s selon le tempo/pressing, une passe visuelle est jouée.
- Le choix du receveur dépend de la phase, du style et des attributs :
  - construction basse : défenseurs et joueurs sûrs à la passe ;
  - progression : passe/placement ;
  - transition / dernier tiers : vitesse et projection vers l'avant ;
  - possession : conservation et technique.
- Aucun impact sur le score, les statistiques ou le texte : le moteur reste
  l'unique autorité.

### 5) TESTS
Nouveau `tests/test_pitch_tactics.py` :
1. formation réellement appliquée (2-2 → 4-0) ;
2. largeur Large vs Étroite change les cibles latérales ;
3. phases build_low / build_mid / final_third / transition / set_piece ;
4. vitesse 20 vs 95 : déplacement réellement plus grand ;
5. circulation avec receveur cohérent en dernier tiers ;
6. `note_state` ne mute jamais l'état du moteur.
- Suite complète : **100 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- Capture : `apercu_match_2d.png` avec badge de phase.

### 6) VALIDATION
- `data/error.log` : **0 octet**.
- Aucune sauvegarde utilisateur modifiée, aucun `.exe` reconstruit.


## Annexe HS - Démarrage, vitesse, buts et fluidité du direct (15/11/2026)

### 1) DÉMARRAGE
- Les images d'ouverture sont **dédupliquées par nom** : `data/jgames.png` et
  `assets/jgames.png` ne produisent plus deux écrans identiques.
- Chaque écran d'ouverture avance **automatiquement après 1,4 s** ; un clic
  permet toujours de passer immédiatement.
- Le libellé devient **CLIQUEZ POUR PASSER**.

### 2) VITESSE
- Le sélecteur passe de 5 à **8 vitesses** :
  - 1× temps réel strict (~40 min) ;
  - 2× ~20 min, 3× ~10 min, 4× ~4 min, 5× ~2 min ;
  - 6× ~72 s, 7× ~36 s, 8× ~12 s.
- L'horloge fluide suit la vitesse choisie ; elle est exacte à 1× (1 s de match
  par seconde réelle).
- Les animations et verrous de balle sont mis à l'échelle pour rester lisibles
  même à 8×.

### 3) BUTS / GARDIEN
- Un tir ne vise plus directement le fond du filet : le ballon s'arrête avant
  la ligne tant qu'aucun évènement `goal` n'a été émis.
- Nouvel évènement visuel **`shot_miss`** : un tir à côté sort réellement à côté
  du but, il ne traverse plus la ligne comme un but.
- Un **arrêt** dirige le ballon vers le gardien concerné et le verrouille
  brièvement ; le gardien ne « laisse plus passer » un ballon qui n'est pas but.
- Seul un évènement `goal` autorise le ballon à franchir la ligne (clamp
  spécifique), avec flash et célébration.

### 4) FLUIDITÉ
- Rendu 60 fps, pas physique en dt réel, interpolation des vitesses.
- Circulation visuelle de balle entre les ticks, phases de construction,
  lecture des tactiques et attributs (annexe HR).
- Le terrain ne bloque jamais le moteur : toute la couche 2D reste en lecture
  seule.

### 5) TESTS
- `tests/test_splash_startup.py` : déduplication des logos + auto-avance.
- `tests/test_pitch_flow.py` : tir à côté hors cadre, but autorisé, arrêt,
  turnover, passe nommée.
- `tests/test_immersion_flow.py` : 1× = 20 000 ms, horloge 1 s/s, maximum 8×.
- Suite complète : **101 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe HT - Réalisme tactique, attributs et stress 2D (15/11/2026)

### 1) AUDIT RÉALISÉ
- 600 à 900 matchs synthétiques par scénario, joueurs et profils cohérents.
- Comparaison de :
  - possession / pressing / contre / équilibré ;
  - offensive / prudente ;
  - largeur Large/Étroite, axe Ailes/Axe, tempo Rapide/Patient ;
  - finition, défense, gardien, passe, vitesse/dribble, placement.

### 2) CORRECTIONS D'ÉQUILIBRAGE
- **Possession trop dominante** : elle atteignait ~57 % de victoires à domicile
  contre 44 % en équilibré. Réduction de la possession, de la passe et ajout
  d'une petite vulnérabilité défensive : elle revient autour de **50 %**.
- **Contre trop faible** : attaque et défense du bloc contre relevées pour
  rester une option viable (~44 %).
- **Largeur/axe/tempo trop discrets** : effets offensifs renforcés (Large +
  Ailes, Axe, Rapide/Patient) sans écraser le niveau des joueurs.
- **Vitesse/dribble trop faibles** : ajout d'un poids direct dans la qualité
  offensive. Les écarts de vitesse/dribble se voient maintenant dans les buts.
- **Mentalités trop proches** : offensive pousse davantage et s'expose plus,
  prudente marque moins et concède moins.
- Les attributs **finition, défense, gardien, passe, vitesse et placement**
  ont tous un effet mesurable sur les buts ou les buts encaissés.

### 3) TESTS DE NON-RÉGRESSION
- Nouveau `tests/test_tactics_realism.py` :
  1. possession vs équilibré ;
  2. offensive vs prudente ;
  3. pressing haut vs bloc bas/contre ;
  4. contre vs possession ;
  5. réglages déterministes large/ailes/rapide et offensive/prudente ;
  6. finition, défense, gardien, passe, vitesse, placement.
- `tests/test_pitch_tactics.py` : stress de **600 frames** avec 5 systèmes,
  changements de possession et de tactique, aucun saut, aucun ballon dans le
  but sans évènement `goal`.
- Suite complète : **102 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Aucune sauvegarde utilisateur modifiée, aucun `.exe` reconstruit.


## Annexe HU - Fluidité des actions 2D et changements tactiques (26/12/2026)

### 1) CHANGEMENT DE SYSTÈME SANS TÉLÉPORTATION
- Avant : changer de formation en cours de match réinitialisait la position des
  pions sur les nouveaux slots (saut brutal).
- Maintenant : un simple changement de système conserve la position et la vitesse
  des joueurs ; ils **courent vers leur nouveau slot**. Seul un vrai changement
  de joueur (remplacement) réinitialise proprement le pion.
- Cela vaut aussi pour le passage à la seconde période (changement de côté).

### 2) CONSIGNES DE COACH IMMÉDIATES
- `apply_match_instruction` met à jour `tactics_2d` ET rafraîchit le terrain
  immédiatement (plus d'attente du prochain tick de 20 s).
- `_restore_match_instruction` remet aussi le terrain sur le plan initial quand
  la consigne de 5 minutes expire.

### 3) RENDU DU BALLON
- Ajout d'une **hauteur de ballon** (`z`) : les frappes, corners et passes
  s'élèvent légèrement, l'ombre se décale et le ballon grossit un peu.
- Le ballon retombe naturellement à la fin de l'action.
- Les trajectoires restent fidèles : tir à côté hors cadre, arrêt vers le
  gardien, but seulement sur évènement `goal`.

### 4) TESTS
- `tests/test_pitch_tactics.py` vérifie en plus qu'un changement 2-2 → 4-0
  **ne déplace pas** instantanément les joueurs.
- Stress de 600 frames avec 5 systèmes, changements de possession/tactique :
  aucun saut > 0,06, ballon jamais dans le but sans `goal`, joueurs bornés.
- Suite complète : **102 suites PASS, 0 FAIL**.
- `data/error.log` : **0 octet**.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe HV - Identité des clubs, interface enrichie et vue 3D (26/12/2026)

### 1) BLASONS DE CLUBS UNIQUES
- Chaque club reçoit désormais un **emblème vectoriel distinct** dérivé de son
  identité : ballon de futsal, étoile, tour, éclair, couronne, montagne, aile
  ou losange.
- Ajout d'**étoiles d'honneur** (1 à 3), d'un **motif de fond** (rayures,
  chevrons ou diagonales) et d'un petit emblème de club sous le monogramme.
- Le blason garde ses couleurs, initiales, forme (bouclier, rond, losange,
  carré moderne, monogramme), reflets et anneau métallique.
- Aucune image externe ni police d'icônes : tout est dessiné par `QPainter`,
  donc identique sur toutes les machines et hors ligne.

### 2) VUE 3D DE LA SALLE
- Nouvelle vue **Arena3DView** dans Infrastructure, accessible via le bouton
  **VUE 3D** à côté de INTÉRIEUR et EXTÉRIEUR.
- Rendu en perspective : terrain de futsal, tribunes à étages, foule, toit et
  charpente, projecteurs avec halos, tableau d'affichage, panneaux LED et
  reflets sur le parquet.
- La scène réagit aux infrastructures : niveau des tribunes (nombre d'étages),
  éclairage (intensité des halos), laboratoire vidéo (écran et liseré),
  loges VIP (rangée éclairée) et taux de remplissage.
- 100 % vectoriel `QPainter`, sans OpenGL ni dépendance externe, compatible
  avec le rendu hors écran des tests.

### 3) INTERFACE
- Bouton 3D intégré à la barre de vues de l'Infrastructure.
- Les vues INTÉRIEUR et EXTÉRIEUR existantes sont conservées.
- Les icônes vectorielles de navigation et de gestion restent utilisées.

### 4) TESTS
- Nouveau `tests/test_club_visuals.py` :
  - blasons différents selon initiales/couleurs ;
  - 5 formes historiques rendues sans erreur ;
  - vue 3D modifiée par tribunes, éclairage, vidéo, loges et remplissage.
- Suite complète : **103 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe HW - Entraînement visuel, homogénéité des pages et temps pour évoluer (26/12/2026)

### 1) ENTRAÎNEMENT SIMPLE ET VISUEL
- **Calendrier compact** : les 14 cases ne sont plus de grands blocs vides.
  Chaque jour affiche un atelier coloré, une barre d'intensité, le match
  éventuel et un état lisible (FAIT / Légère / Normale / Intense / Libre).
- **Bandeau de charge** : 14 barres sur une quinzaine (couleur = atelier,
  hauteur = intensité, or = match) pour lire la semaine d'un seul coup d'œil.
- **Aperçu du jour** : avant de programmer, l'éditeur affiche qualité estimée,
  fatigue, risque de blessure et niveau du centre d'entraînement.
- **Centre d'entraînement visible** : niveau /8, qualité des séances, vitesse
  de base, effet du préparateur et bonus U18 sont rappelés dans l'en-tête et
  sur les onglets INDIVIDUEL et PROGRESSION.
- **Cartes joueurs** : barre niveau / potentiel, étoiles vectorielles, marge
  restante et estimation `≈ X sem. pour +1 pt` / `≈ X mois pour +1 niveau`.
- Plus de doublon de dates entre l'en-tête et le calendrier, plus de
  « plafond atteint » répété deux fois sur une même carte.

### 2) COHÉRENCE CENTRE / POTENTIEL / TEMPS
- Nouveaux helpers `training_center_profile`, `estimate_player_development`
  et `format_development_eta` : ils reprennent les MÊMES facteurs que le
  moteur (`process_player_development` et `apply_training_schedule`) :
  âge, marge avant potentiel, moral, temps de jeu, centre de formation,
  préparateur, focus individuel et séances programmées de la semaine.
- Le niveau du centre accélère réellement l'estimation (niv. 1 → 0 %,
  niv. 8 → +69 % de vitesse de base) et la qualité des séances (≈ 70 → 85).
- Un joueur proche du plafond affiche « plafond atteint » sans fausse promesse.
- **Correction** : une nouvelle carrière ne pénalise plus les joueurs pour
  « inactivité » dès le jour 1. Le compteur d'inactivité démarre au premier
  contrôle ; les pertes n'arrivent qu'après 14 jours sans entraînement.

### 3) TOUTES LES PAGES : HOMOGÈNES ET SANS DOUBLONS
- Feuille de style dédoublonnée (HeroPanel / Panel / KPI / listes) et états
  hover / focus / pressed cohérents sur boutons, tableaux et listes.
- Transitions de page adoucies (130 ms) et immédiates hors écran pour des
  tests/captures déterministes.
- **Finances** : plus de « -0 € » ni de « +0 € » dans les cartes et catégories.
- **Mercato** : largeurs de colonnes encadrées (lisibilité des noms, postes et
  en-têtes) sans barre horizontale, même avec un ancien en-tête mémorisé ;
  joueurs libres affichés « GRATUIT ».
- **Calendrier** : l'affiche avant-match est plus visuelle (affiche centrale
  DOM / VS / EXT, date et compétition).

### 4) TESTS ET LIVRAISON
- Nouveau `tests/test_training_visuals.py` : centre, potentiel, âge, focus,
  séances, plafond, calendrier compact, ETA sur les cartes, absence de
  pénalité d'inactivité au jour 1.
- Nouveau `tests/test_interface_polish.py` : CSS sans doublon, finances,
  colonnes du mercato, transitions et aperçu calendrier.
- Suite complète : **105 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures : `apercu_training_page.png`, `apercu_entrainement_individuel.png`,
  `apercu_entrainement_progression.png`, `apercu_interface_transferts.png`,
  `apercu_interface_finances.png`, `apercu_interface_direction.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe HX - Démarrage immersif, création de club et sons du match (26/12/2026)

### 1) OUVERTURE ET ÉCRAN DE DÉMARRAGE
- **Splash enrichi** : calque de finition par-dessus l'image (voile dégradé,
  légendes JGames / Futsal Manager 2027, compteur, barre de progression dorée,
  points, balayage lumineux, pilule d'aide). Échap mène au menu.
- **Fond d'accueil vivant** : complexe en filigrane renforcé, halo de salle,
  projecteurs, poussières lumineuses dérivantes, terrain en perspective et
  balayage lent.
- **Bandeau de promesses** sous la fiche de carrière : 5v5 temps réel, mercato
  vivant, campus de formation, sauvegarde automatique.
- Fiche carrière, sauvegardes récentes et conseil tournant conservés.

### 2) CRÉATION DE CLUB
- En-tête avec **étapes lisibles** (1 Projet, 2 Monde, 3 Identité), fond
  dégradé nuit et cartes harmonisées.
- Aperçu en direct enrichi : projecteurs de salle et foule stylisée derrière
  l'écusson et le maillot.
- **Objectif du board** affiché et recalculé selon la division ET la difficulté.
- Boutons **INVERSER LES COULEURS** et **IDENTITÉ ALÉATOIRE** (nom, arena,
  couleurs, motif) ; le résumé et l'aperçu suivent immédiatement.
- `ensure_club_setup` transmet désormais les ligues et capacités au dialogue
  (cohérence des anciennes sauvegardes sans configuration).

### 3) SONS DU MATCH ET OPTIONS
- **Ambiance supporters** en boucle pendant le match, **son de but** (corne +
  explosion de la salle + applaudissements), applaudissements, sifflet, buzzer,
  tirs et arrêts : 7 WAV synthétisés localement dans `data/audio`.
- Versionnement des assets (`AUDIO_VERSION = 2`, `version.txt`) : les anciens
  WAV sont régénérés automatiquement sans dépendance externe.
- Catégories activables séparément : supporters, but, effets (sifflet, buzzer,
  tirs, arrêts) + interrupteur général + volume 0–100 %.
- **Options → AUDIO** : cases dédiées, curseur de volume, boutons d'écoute
  (BUT / FOULE / SIFFLET) et application immédiate ; le bouton **SON : ON/MUET**
  du centre de match reste synchronisé.
- `FM2027_NO_AUDIO=1` ou mode hors écran : silence total, aucun WAV créé.

### 4) TESTS ET LIVRAISON
- Nouveau `tests/test_start_visuals.py` : splash (légendes, progression,
  calque), accueil (fond animé, promesses), création de club (étapes, objectif,
  aperçu réactif, inversion, aléatoire).
- Nouveau `tests/test_audio_options.py` : synthèse locale et version, options
  par défaut, onglet AUDIO, gating des catégories, branchement coup d'envoi /
  but / fin de match et synchronisation du bouton SON.
- Suite complète : **107 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures : `apercu_splash_jgames.png`, `apercu_splash_intro.png`,
  `apercu_demarrage.png`, `apercu_creation_club.png`, `apercu_options_audio.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe HY - Immersion totale : fenêtre sans cadre, listes maison et logos enrichis (26/12/2026)

### 1) FENÊTRE SANS CADRE WINDOWS
- La fenêtre principale utilise désormais `Qt.FramelessWindowHint` : plus de
  barre de titre ni de bordures Windows.
- **Contrôles vectoriels intégrés** en haut à droite : réduire, agrandir /
  restaurer, fermer. Le bouton fermer passe au rouge au survol.
- **Déplacement** en glissant l'en-tête du club ou l'écran d'accueil ; double-clic
  pour agrandir / restaurer ; 8 poignées invisibles sur les bords et coins pour
  redimensionner (avec repli manuel si le système ne prend pas la main).
- Les contrôles restent accessibles sur l'accueil comme dans la carrière et
  l'en-tête laisse l'espace nécessaire sans chevauchement.
- Dialogues frameless et déplaçables en glissant leur contenu non interactif ;
  `AcademyDevDialog`, `MarketColumnsDialog` et `AcademyTrialDialog` passent
  aussi en sans-cadre.

### 2) LISTES DÉROULANTES ET COULEURS MAISON
- Nouveau `GameComboBox` utilisé par tous les menus déroulants du jeu (47
  instances) : popup `QListView` arrondi, sans cadre ni ombre Windows, fond
  sombre cohérent, survol et sélection lisibles, ombre douce.
- La molette est neutralisée sur les combos pour éviter de changer une tactique
  par accident en faisant défiler une page.
- `ColorNuancier` devient un vrai sélecteur intégré : 32 teintes + curseurs
  **Teinte / Saturation / Lumière**, aperçu et code hexadécimal, bouton
  **VALIDER LA COULEUR**. Plus aucun appel au dialogue de couleur Windows.

### 3) BLASONS DE CLUBS ENCORE PLUS DIFFÉRENTS
- Empreinte MD5 stable de l'identité (initiales, couleurs, motif) pour une
  meilleure dispersion.
- **16 emblèmes** vectoriels (ballon, étoile, tour, éclair, couronne, montagne,
  aile, losange, flamme, soleil, boussole, roue, rameau, ancre, chevrons, croix).
- **8 motifs de fond** (diagonales, bandes, chevrons, damier, anneaux,
  bicolore, demi-teintes, treillis), **4 cadres**, **4 médaillons** (cercle,
  écu, losange, carré arrondi), **4 accents** (or, argent, bronze, turquoise),
  ruban optionnel et 1 à 4 étoiles.
- Silhouettes variées pour les clubs « shield » (bouclier, rond, losange,
  moderne) : les blasons des clubs IA sont immédiatement reconnaissables.
- Correction d'un liseré blanc qui lavait certains blasons (cadre à points) :
  les couleurs du club restent riches et contrastées.

### 4) TESTS ET LIVRAISON
- Nouveau `tests/test_interface_immersion.py` : fenêtre sans cadre, contrôles,
  poignées, 47 combos personnalisés, popup sans cadre, 12 blasons uniques,
  16 emblèmes, richesse des couleurs, sélecteur HSV, dialogues frameless.
- Suite complète : **108 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures : `apercu_fenetre_immersive.png`, `apercu_menu_deroulant.png`,
  `apercu_logos_clubs.png`, `apercu_couleur_club.png`, `apercu_demarrage.png`,
  `apercu_creation_club.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe HZ - Moteur de rendu 3D OpenGL du match et choix Texte / 2D / 3D (26/12/2026)

### 1) VUE 3D QOPENGLWIDGET
- Nouveau module `match_pitch3d.py` :
  - `Pitch3DView` (QOpenGLWidget) : scène OpenGL 3.3 avec shaders (lumière
    directionnelle + ambiance + rim), VBO statiques/dynamiques, blending des
    ombres et traînées.
  - `Pitch3DOverlay` : HUD transparent (numéros projetés, phase de construction,
    action en cours, popup de but, phase de match, repère caméra, halos de
    projecteurs et vignettage).
  - `MatchPitchView` : façade commune Texte / 2D / 3D qui expose l'API
    historique de `Pitch2DWidget` et partage le même modèle de simulation.
- Scène : terrain 40×20 en bandes, lignes et zones, buts et filets, panneaux
  LED aux couleurs du club, gradins et foule stylisée, bancs, projecteurs.
- Joueurs low-poly : maillots et shorts issus des couleurs/kits, gardiens dorés,
  animation de course, célébration, ombres, numéros en surimpression.
- Ballon sphérique avec panneaux, hauteur de balle, traînée de frappe.
- Trois caméras : **TACTIQUE**, **BORD DE SALLE**, **DERRIÈRE LE BUT**, avec
  léger suivi du ballon et bouton **CAMÉRA** dans l'en-tête du match.

### 2) CHOIX TEXTE / 2D / 3D ET REPLI 2D
- Option `match_view_mode` (`"text"`, `"2d"`, `"3d"`, défaut **3d**).
- **Options → Apparence → Affichage du match** + sélecteur rapide dans le
  centre de match.
- Mode **Texte uniquement** : le panneau terrain est masqué, le fil/commentaire
  et les statistiques occupent toute la largeur.
- **Repli automatique 2D** :
  - hors écran / `QT_QPA_PLATFORM=offscreen` : bascule directe 2D ;
  - contexte OpenGL invalide, shader en échec ou exception de rendu : bascule
    2D sans boucle de retry, repère « REPLI AUTOMATIQUE » ;
  - le modèle 2D continue à tourner en mode 3D (animation 60 fps déléguée).
- Le mode 3D reste strictement en lecture seule : aucun test ni rendu n'écrit
  dans `match_state`.

### 3) PERFORMANCE ET TESTS
- Scène statique ~11 300 sommets mise en cache ; maillage dynamique ~5 500
  sommets (~4,3 ms de construction par frame en Python) pour rester fluide.
- Nouveau `tests/test_pitch3d.py` : géométrie statique/dynamique, options,
  modes texte/2D, rendu OpenGL réel (si disponible), changement de caméra par
  projection, lecture seule de `match_state`, repli forcé.
- Suite complète : **109 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures : `apercu_match_3d.png`, `apercu_match_3d_scene.png`,
  `apercu_match_3d_bord.png`, `apercu_match_3d_but.png`, `apercu_match_2d.png`,
  `apercu_match_texte.png`, `apercu_options_match.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe IA - Perfectionnement du rendu 3D et de l'interface match (26/12/2026)

### 1) RENDU 3D PERFECTIONNÉ
- **Parquet éclairé** : 12 bandes × 6 rangées avec pool de lumière central
  (plus de vert uniforme), lignes, zones, marques et arcs de corner en vrais
  quarts de cercle.
- **Arène fermée** : murs d'enceinte sur les quatre côtés, coins sombres,
  ruban de club sur le mur du fond, tribune basse côté caméra pour un premier
  plan immersif, bancs de touche assombris.
- **Foule améliorée** : spectateurs avec corps et têtes, couleurs adoucies et
  moins saturées, répartition plus naturelle sur les gradins.
- **Joueurs** : bande de poitrine contrastée sur le maillot, gardiens dorés,
  shorts, chaussettes, crampons, course animée, célébration et ombres.
- **Repère de porteur** : pastille avec le nom du joueur au ballon ou de
  l'acteur de l'action au-dessus de son numéro.
- **Caméras fluides** : interpolation exponentielle de l'œil, de la cible et
  du FOV lors d'un changement de caméra (plus de téléportation visuelle).

### 2) INTERFACE MATCH
- Sélecteur **Texte / 2D / 3D** et bouton **CAMÉRA** déplacés dans l'en-tête du
  terrain : la ligne de score est plus aérée (phase, son, compétition).
- Barre de commande réorganisée sur **deux rangées compactes** :
  - rangée 1 : flux du match (Valider / Reprendre / +20 s / Finir) + vitesse ;
  - rangée 2 : coach (consigne, OK, Remplacer, état).
- Libellés raccourcis et largeurs réajustées pour éviter toute troncature en
  1360×900 comme en 1600×1000 ; combo coach élargi pour les consignes.
- Mode Texte : le terrain disparaît, le fil/commentaire et les statistiques
  occupent toute la largeur.

### 3) TESTS ET LIVRAISON
- `tests/test_pitch3d.py` enrichi : géométrie, interpolation de caméra
  progressive, position des contrôles dans l'en-tête du terrain, rendu OpenGL,
  repli 2D et lecture seule.
- Suite complète : **109 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour : `apercu_match_3d.png`, `apercu_match_3d_scene.png`,
  `apercu_match_3d_bord.png`, `apercu_match_3d_but.png`, `apercu_match_2d.png`,
  `apercu_match_texte.png`, `apercu_options_match.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe IB - Joueurs, spectateurs, coup d'envoi, but bloqué et actions fluides (26/12/2026)

### 1) JOUEURS ET SPECTATEURS 3D
- **Joueurs articulés** : torse galbé, bande de poitrine aux couleurs du club,
  short, manches et avant-bras, jambes avec genoux, chaussettes, crampons,
  têtes avec chevelure et carnations variées ; gardiens dorés avec gants.
- **Animations de match** : course avec bras opposés, élan de frappe, plongeon
  latéral du gardien, célébration, regard tourné vers le ballon à l'arrêt.
- **Foule enrichie** : ~206 spectateurs détaillés (assis ou debout), tailles,
  tenues, peaux et coiffures variées, allées entre les gradins, ultras debout
  dans la tribune côté caméra, drapeaux supporters et bannières de club.
- **Célébration vivante** : des supporters lèvent les bras et des confettis
  tombent pendant le flash de but ; les bancs accueillent remplaçants et coach.

### 2) COUP D'ENVOI ET BUTS
- **Démarrage immédiat** : `start_match()` synchronise le terrain dès le coup
  d'envoi ; la phase passe en direct et les joueurs sont déployés dans leur
  camp (plus de « chrono bloqué » ni de pions empilés pendant les 20 premières
  secondes). La reprise de la 2e période repasse aussi en direct au rond central.
- **But : temps bloqué** : le chrono et la simulation sont figés pendant la
  célébration (`BUT ! • TEMPS BLOQUÉ`), puis reprennent automatiquement dans la
  vitesse choisie ; un clic sur pause/reprendre relance immédiatement.
- **Remise en jeu** : après la célébration, l'équipe qui encaisse revient au
  rond central avec le ballon et engage ; badge `REMISE EN JEU • ROND CENTRAL`.

### 3) ACTIONS PLUS FLUIDES ET RÉALISTES
- **Déplacements** : accélération/freinage lissés, sprints de pressing, de duel
  et de retour au rond central, écartement mutuel, courses de soutien.
- **Passes** : vitesse dosée selon la distance, ballon légèrement levé, cible
  en avance sur un receveur lancé, receveur qui devient porteur, élan du passeur.
- **Récupérations** : le récupérateur le plus proche sprinte sur le ballon,
  duel court mis en évidence, possession et porteur basculés proprement.
- **Tirs** : cible plus variée, frappe avec élan du tireur, ballon levé et traînée.
- **Arrêts** : le gardien plonge sur la trajectoire du tir, repousse le ballon
  vers le centre et un partenaire vient le récupérer.

### 4) TESTS ET LIVRAISON
- Nouveau `tests/test_match_polish.py` (enregistré dans `tests/run_tests.py`) :
  géométrie joueurs/foule/célébration, coup d'envoi immédiat, remise au rond
  central après but, reprise de mi-temps, passes en avance, tir, plongeon et
  déviation, duel de récupération, gel du temps sur but et reprise auto/coach.
- Suite complète : **110 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour (data/captures et Documents/Projet par défaut/apercu_ui) :
  `apercu_match_3d.png`, `apercu_match_3d_scene.png`, `apercu_match_3d_bord.png`,
  `apercu_match_3d_but.png`, `apercu_match_2d.png`, `apercu_match_texte.png`,
  `apercu_options_match.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe IC - Réalisme 3D, affluence, sponsors et tableau de bord de match (26/12/2026)

### 1) SALLE 3D PLUS RÉALISTE
- **Parquet** : lames nuancées et joints discrets, pool de lumière central,
  emblème central peint aux couleurs du club et de l'adversaire.
- **Éclairage** : shader avec lumière hémisphérique, reflet spéculaire doux,
  liseré de contour et ombres portées décalées.
- **Arbitres** : deux arbitres low-poly en noir et jaune suivent le ballon le
  long des lignes de touche (déplacement fluide, animation de marche).
- **Ambiance** : tribune basse d'ultras, drapeaux, bannières, bancs avec
  remplaçants et entraîneur, confettis et bras levés pendant les buts.

### 2) PUBLIC VISIBLE LIÉ À L'AFFLUENCE ATTENDUE
- L'affluence attendue et la capacité de la salle sont calculées avant-match
  (`_prematch_atmosphere`, salle domicile ou adverse) puis transmises au match
  (`attendance_expected`, `arena_capacity`, `arena_fill`, `arena_name`).
- La densité de spectateurs visibles suit le taux de remplissage : environ
  35 spectateurs à 15 %, 117 à 60 %, 181 à 95 % (sur ~200 places visibles),
  avec priorité aux ultras et aux tribunes basses quand la salle se remplit.
- L'affluence est affichée dans le HUD 3D (jauge), sur le terrain 2D et dans
  la ligne d'ambiance du centre de match.

### 3) SPONSORS AFFICHÉS DANS LA SALLE
- Contrat de sponsor signé (mêta `sponsor_deal`) + partenaires déterministes du
  club et de l'adversaire (`sponsor_names` dans `match_state`).
- Panneaux LED et bannières murales aux couleurs des marques ; noms des
  sponsors projetés dans la perspective 3D sur les panneaux et bannières.
- Ruban `PARTENAIRES` dans le HUD 3D et le terrain 2D, ligne partenaires dans
  le centre de match et mention dans l'avant-match.

### 4) INTERFACE JEU PLUS POUSSÉE
- **Ligne d'ambiance** : salle, affluence attendue / capacité (%), jauge de
  dynamique du match et partenaires.
- **Tableau de bord live** : barres comparées (tirs, tirs cadrés, passes
  réussies, interceptions) + compteurs compacts (corners, possession, fautes,
  cartons) ; plan tactique live (système, pressing, rythme) sur la barre coach.
- **Repère pause** : `PAUSE • temps arrêté` affiché sur le terrain 2D/3D quand
  le direct est en pause ; mis à jour avec les boutons pause/reprendre et +20 s.
- Espacements resserrés pour que la page tienne sans troncature en 1600×1000.

### 5) TESTS ET LIVRAISON
- Nouveau `tests/test_match_realism_ui.py` (enregistré dans `tests/run_tests.py`) :
  foule liée au remplissage, géométrie/arbitres, couleurs sponsors, contexte
  d'ambiance de la fenêtre, libellés salle/affluence/partenaires, tableau de
  bord live et repère de pause.
- Suite complète : **111 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour (data/captures et Documents/Projet par défaut/apercu_ui) :
  `apercu_match_3d.png`, `apercu_match_3d_scene.png`, `apercu_match_3d_bord.png`,
  `apercu_match_3d_but.png`, `apercu_match_2d.png`, `apercu_match_texte.png`,
  `apercu_options_match.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.


## Annexe ID - Ergonomie, menus fluides et dimensionnement multi-résolutions (26/12/2026)

### 1) MENUS PLUS INTUITIFS ET HOMOGENES
- **Menu latéral défilable** : les entrées vivent dans une `SmoothScrollArea`
  dédiée ; plus aucune compression ni texte coupé en 1360×768. L'entrée active
  est automatiquement ramenée dans la zone visible au changement de page.
- **États interactifs uniformes** : `NavButton` dispose désormais de règles
  hover / pressed / checked / checked:hover / disabled ; focus uniforme sur
  `TileButton`, `Primary` et `ContinueMain`.
- **Icônes et badges calibrés** : puces 28×28, pictogrammes 18 px, boutons de
  navigation 40 px, badge de page actif à liseré bleu sobre.
- **Molette adoucie** (`SmoothScrollArea`) : défilement progressif par pas
  proportionnel à la hauteur visible, sans toucher au défilement clavier ni aux
  listes/tableaux internes.

### 2) DIMENSIONNEMENT PAR AFFICHAGE
- **Chrome compact** : en-tête club réduit à 88 px (118 max), marges principales
  12/8, bandeau de page à icône 50 px et marges 14/8, sous-titres sur une ligne,
  espacement de page 6.
- **1600×900** : les 14 pages tiennent SANS défilement vertical ni horizontal et
  sans aucun texte tronqué (audit réel des libellés, boutons et combos).
- **1360×768** : défilement vertical propre et fluide, zéro troncature, menu
  latéral accessible par molette et auto-centré sur la page active.
- **Palier KPI** : chips Infrastructure élargies (108 px) et polices ajustées,
  KPI Effectif compacts (6,5 / 10,8 pt), cartes financières à hauteur de ligne
  garantie (BigNumber 36 px), graphiques financiers 88–112 px, panneaux
  d'équilibre et de synthèse resserrés.
- **Dashboard / Entraînement / Formation** : marges et hauteurs de cartes
  recalibrées pour tenir dans 900 px de haut sans sacrifier la lisibilité.

### 3) ONGLETS ET DEFILEMENT RESPONSIFS
- Nouveau `ResponsiveTabWidget` : le `sizeHint` suit l'onglet actif au lieu du
  plus grand onglet caché (Finances, Transferts, Compétitions, Entraînement,
  Staff, Infrastructure, Centre de match).
- La hauteur du contenu défilable est recalculée à chaque changement d'onglet ;
  le calcul tient compte du layout courant pour éviter les hauteurs fantômes.
- Correction du `sizeHint` des bandeaux de page (sous-titres sans retour à la
  ligne) qui gonflait artificiellement la hauteur des pages.

### 4) FLUIDITE 3D
- `_MeshBuilder` met en cache les conversions `QColor -> RGBA` par maillage et
  sérialise les sommets via `array('f').tobytes()` au lieu de `struct.pack`.
- Gain mesuré : construction du maillage dynamique ~6,2 ms au lieu de ~8,3 ms
  par frame (~25 % plus rapide) ; scène statique ~0,038 s.

### 5) TESTS ET LIVRAISON
- Nouveau `tests/test_ui_responsive_polish.py` (enregistré dans
  `tests/run_tests.py`) : 14 pages sans défilement ni troncature en 1600×900,
  menu latéral complet, défilement/auto-centrage en 1360×768, molette adoucie,
  KPI Infrastructure/Effectif/Finances lisibles, styles homogènes, onglets
  responsifs, cache et vitesse du maillage 3D.
- Suite complète : **112 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour dans `data/captures` et
  `Documents/Projet par défaut/apercu_ui` :
  - `apercu_ui_dashboard.png`, `apercu_ui_infrastructure.png`,
    `apercu_ui_finances.png`, `apercu_ui_sidebar_1360.png`,
    `apercu_ui_staff_1360.png` (nouvelles) ;
  - `apercu_match_3d.png`, `apercu_match_3d_scene.png`,
    `apercu_match_3d_bord.png`, `apercu_match_3d_but.png`,
    `apercu_match_2d.png`, `apercu_match_texte.png`,
    `apercu_options_match.png` (régénérées après harmonisation).
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IE - Vues Infrastructure : VUE 3D perspective et EXT?RIEUR illustr? (26/12/2026)

### 1) VUE 3D reconstruite en vraie cam?ra perspective
- **Bol de tribunes continu** : anneaux de gradins g?n?r?s autour du terrain (c?t?s,
  fond et coins raccord?s sans d?calage), 11 ? 16 rangs selon `arena_level` ;
  escaliers, all?es et foule assise proportionn?e ? la profondeur, densit? li?e au
  remplissage ; culling propre du c?t? situ? derri?re la cam?ra.
- **Sc?ne compl?te** : charpente/arcs de toit, fa?ade annulaire avec bandeau LED,
  loge VIP 3D dor?e int?gr?e, projecteurs avec halos et faisceaux r?actifs ?
  `lighting_level`, ?cran g?ant suspendu (textes ajust?s sans troncature, badge
  LIVE si `video_level>0`), panneaux LED p?riph?riques en perspective avec textes
  inclin?s (nom du club/ar?ne, FUTSAL, LIGUE), parquet, trac?s r?glementaires,
  embl?me central, buts avec filets, 10 joueurs et ballon.
- Rendu vectoriel ~85 ms en 1200?560.

### 2) EXT?RIEUR enti?rement r?illustr?
- **Sc?ne architecturale 3/4 jour / cr?puscule** : skyline urbaine, collines,
  nuages doux, ?toiles/lune ou soleil, faisceaux de recherche ; ar?ne embl?matique
  ? coque diamant?e lumineuse aux couleurs du club (toit annulaire, verri?re de
  tribune, enseigne ? ARENA ?, ?cusson, entr?e vitr?e et auvent, ?cran vid?o ou
  panneau sobre), taille et coque li?es ? `arena_level` et `lighting_level`.
- **Campus vivant** : terrain d'entra?nement, p?le m?dical, acad?mie
  (`youth_level>=2`), labo vid?o (`video_level>=1`), restaurant + food truck
  (`restaurant_level>=1`), b?n?voles (`volunteer_level>=1`), kiosques
  bar/boutique/VIP (`has_bar`/`has_shop`/`has_vip`), fan zone (`has_fan_zone`),
  parking dimensionn? (`parking_level`), parvis pav? avec ?cusson incrust?,
  foule li?e ? l'affluence, bus et voitures, arbres, lampadaires et bancs ;
  emplacements pointill?s ? ? construire ? pour les ?quipements absents.
- Rendu vectoriel ~100 ms en 1200?650.

### 3) INT?RIEUR (polish)
- Tribunes premium (gradins, escaliers, vomitoires, si?ges + spectateurs),
  parquet nuanc? avec embl?me central et trac?s, loge VIP dor?e lisible, tableau
  d'affichage compact (affluence + %), tunnel ?tiquet?, ?clairage r?actif.

### 4) TESTS ET LIVRAISON
- Nouveau `tests/test_infra_views_polish.py` (enregistr? dans `tests/run_tests.py`) :
  digests r?actifs des 3 vues (niveaux, ?quipements, ?clairage, affluence),
  g?om?trie terrain 2:1, rendus multi-tailles non vides et color?s.
- Inspirations : photos de stades modernes (Wikimedia Commons / Unsplash)
  consult?es comme r?f?rences visuelles ; aucune image externe int?gr?e.
- Suite compl?te : **115 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises ? jour dans `data/captures` et
  `Documents/Projet par d?faut/apercu_ui` : `apercu_infra_interieur.png`,
  `apercu_infra_exterieur.png`, `apercu_infra_3d.png`, `apercu_ui_infrastructure.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifi?e.

## Annexe IF - Direction sportive : miniature du complexe et note en ?toiles (26/12/2026)

### 1) CARTOUCHE COMPLEXE SPORTIF SUR DIRECTION SPORTIVE
- **Miniature vectorielle vivante** (`ComplexMiniView`, 148?85, agrandie et encadr?e d'un liser? color?) int?gr?e au
  bandeau CLIMAT DU CLUB : ciel jour/cr?puscule (selon `lighting_level`), ?toiles
  ou soleil/lune, skyline, ar?ne ? coque diamant?e aux couleurs du club avec
  enseigne et ?cusson, ?cran vid?o si `video_level>0`, loge VIP dor?e si
  `has_vip`, p?le m?dical (hauteur li?e ? `medical_level`), acad?mie/labo/
  restaurant ? droite, terrain d'entra?nement, parking, kiosques, fan zone,
  foule li?e ? l'affluence, bus et voitures.
- **Note en ?toiles** (`StarRatingView`) : 5 ?toiles vectorielles ? remplissage
  partiel (0,5 ? 5) calcul?es ? partir des niveaux (tribunes, m?dical, formation,
  marketing, ?clairage, parking) et des ?quipements (bar, boutique, VIP, fan
  zone, vid?o, b?n?voles, restaurant) ; note num?rique `x,x / 5` et statut
  (EXCEPTIONNEL, TR?S BON, SOLIDE, CORRECT, ? D?VELOPPER) + rappel
  `Tribunes x/8 ? n/7 ?quip.`. Couleur du statut associ?e.
- **Carte cliquable** (curseur main, infobulle d?taill?e) : un clic ouvre la page
  Infrastructure. Mise ? jour automatique via `refresh_all` /
  `refresh_dashboard_complex`.
- **Lisibilit?** : jauges du bandeau rendues shrinkables (`Ignored` horizontal)
  pour que la page Direction sportive conserve son `sizeHint` dans la largeur
  disponible en 1360?900 et tienne sans d?filement en 1600?900.

### 2) TESTS ET LIVRAISON
- Nouveau `tests/test_dashboard_complex_mini.py` (enregistr? dans
  `tests/run_tests.py`) : pr?sence du cartouche, miniature non vide et color?e,
  note/statut coh?rents, passage minimum 1,0/5 ? maximum 5,0/5, r?activit? de la
  miniature aux ?quipements et ? l'?clairage, clic vers Infrastructure,
  1360?900 sans d?filement et sans troncature.
- Suite compl?te : **115 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures : `apercu_ui_dashboard.png` (r?g?n?r?e) et
  `apercu_dashboard_complex_mini.png` (zoom cartouche) dans `data/captures` et
  `Documents/Projet par d?faut/apercu_ui`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifi?e.

## Annexe IG - Cartouche complexe agrandi, vues plus vivantes et salle du match 3D personnalis?e (26/12/2026)

### 1) DIRECTION SPORTIVE : CARTOUCHE COMPLEXE PLUS GRAND ET PLUS COLOR?
- Miniature agrandie (148?85 au lieu de 108?62, dessin vectoriel mis ? l'?chelle
  sans perte), ?toiles 104?20, note/statut plus lisibles, bordure gauche et
  note color?es selon le statut, fond d?grad? plus lumineux. Toujours cliquable
  vers Infrastructure, sans d?filement ni troncature en 1600?900 et 1360?900.

### 2) VUES DU COMPLEXE ENCORE PLUS VIVANTES
- **EXT?RIEUR** : guirlandes de fanions color?s sur le parvis, confettis
  festifs li?s ? l'affluence, halos au sol des lampadaires la nuit, drapeaux
  suppl?mentaires.
- **VUE 3D INT?RIEURE** : bancs de touche avec rempla?ants et entra?neur de
  chaque c?t?, auvents et ?clairage d'appoint, en plus du bol de tribunes,
  de la loge VIP, de l'?cran g?ant et des LEDs.

### 3) SALLE DU MATCH 3D = NOTRE AR?NE OU CELLE DE L'ADVERSAIRE
- **Domicile** : le rendu OpenGL du match reprend notre salle (`arena_name`,
  couleurs du club, `arena_level`, `lighting_level`, `has_vip`, `video_level`,
  capacit? de notre ar?ne).
- **Ext?rieur** : le rendu prend l'identit? de la salle du club h?te adverse
  (nom de la salle, couleurs, niveau estim? via `club_facility_profile`,
  ?clairage, loge VIP, ?cran vid?o, capacit?) ? les couleurs de la salle ne se
  confondent plus avec celles de l'?quipe du joueur.
- **Sc?ne 3D** : coque diamant?e lumineuse autour des tribunes (nombre de rangs
  et de losanges li? au niveau, 1 ? 3 rang?es), enseigne du nom de la salle et
  ?cusson/initiales sur la fa?ade, ?crans lat?raux `INITIALES ? DIRECT` si
  vid?o (sinon panneau club sobre), loge VIP dor?e si construite, ?clairage de
  toit renforc? selon `lighting_level`, si?ges, drapeaux, embl?me central et
  panneaux LED aux couleurs de la salle h?te.
- **Cam?ra tactique** recadr?e pour r?v?ler la fa?ade et la couronne de la
  salle ; **HUD** : banni?re de salle avec ?cusson color?, nom, `NIV. x/8`,
  ?toiles ? remplissage partiel, affluence et jauge aux couleurs de la salle.
- **Tests** : nouveau `tests/test_match_arena_identity.py` (enregistr? dans
  `tests/run_tests.py`) : r?activit? de la sc?ne 3D aux couleurs/niveau/
  ?clairage/VIP/vid?o, API `MatchPitchView.set_atmosphere`, identit? de la
  salle ? domicile et ? l'ext?rieur, propagation de bout en bout au mod?le 3D.

### 4) TESTS ET LIVRAISON
- `tests/test_dashboard_complex_mini.py` mis ? jour pour la miniature agrandie.
- Suite compl?te : **115 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures dans `data/captures` et `Documents/Projet par d?faut/apercu_ui` :
  `apercu_ui_dashboard.png`, `apercu_dashboard_complex_mini.png`,
  `apercu_infra_interieur.png`, `apercu_infra_exterieur.png`,
  `apercu_infra_3d.png`, `apercu_ui_infrastructure.png`, `apercu_match_3d.png`
  (match ? l'ext?rieur), `apercu_match_3d_home.png` (notre ar?ne ? domicile) et
  les autres captures de match r?g?n?r?es.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifi?e.


## Annexe IH - Fiches joueurs en onglets, grand complexe, ext?rieur r?agenc? et audit des transferts (26/12/2026)

### 1) FICHES JOUEURS : 5 ONGLETS SCROLLABLES
- La fiche joueur n'est plus une seule colonne trop haute : elle est d?coup?e en
  5 onglets compacts, chacun avec son propre `QScrollArea` vertical (ascenseur
  styl?, molette fluide, jamais de scroll horizontal) :
  - `PROFIL` : identit?, niveau/potentiel en ?toiles, postes, forme du jour et
    forme r?cente par comp?tition ;
  - `ATTRIBUTS` : attributs par groupe + mental cach? (indices du staff) ;
  - `STATISTIQUES` : statistiques d?taill?es de la saison en cours ;
  - `CARRI?RE` : totaux grav?s, clubs du joueur, saisons archiv?es et ?volution ;
  - `GESTION` : tuiles contrat / salaire / valeur / saison + actions (pr?ter,
    mettre sur le march?, n?gocier un contrat, licencier).
- Fen?tre compacte (1000?760 max, 920?560 minimum) ; textes longs en
  `wordWrap`, tuiles KPI shrinkables, aucun d?bordement en 1000 px comme en
  1360?900.

### 2) EXT?RIEUR INFRASTRUCTURE : PLACEMENT DES TEXTES ET B?TIMENTS
- B?timents et ?tiquettes r?agenc?s pour supprimer les chevauchements :
  - gauche : `B?N?VOLES` (x?86, base 386), `P?LE M?DICAL` (132, 458),
    terrain d'entra?nement (y 482-541) et son chip ? 545, parking ? 568-592
    et son chip ? 593 ;
  - droite : `FORMATION` (1054, 392), `LABO VID?O` (1072, 462), `RESTAURANT`
    (1052, 536) avec terrasse, `FOOD TRUCK` sur le parvis (882-944, 548-582),
    `FAN ZONE` (734, 506) et son chip ? 573 ;
  - kiosques du parvis d?cal?s (bar 446, boutique 510, VIP 698) pour d?gager
    l'acc?s central et la fan zone.
- Beaut? architecturale : plinthes et corniches de fa?ade, bandeaux de toiture
  avec joints et petits ?quipements techniques, fen?tres lat?rales vitr?es en
  perspective, appuis de fen?tres, auvents et marches ; cheminements discrets
  reliant les b?timents au parvis ; arbres, buissons, lampadaires et foules de
  kiosques repositionn?s. Toujours 100 % QPainter vectoriel (aucune image
  externe int?gr?e).

### 3) DIRECTION SPORTIVE : GROSSE TUILE DU COMPLEXE EN 2 COLONNES
- Bandeau d'accueil r?organis? en deux colonnes : ? gauche `CLIMAT DU CLUB`
  (4 jauges + forme), puis les 4 KPI (budget, points, bilan, effectif) ; ?
  droite la grande tuile `COMPLEXE SPORTIF` sur la moiti? de la page.
- Miniature vectorielle agrandie ? **250?140**, ?toiles 126?22, note num?rique
  `x,x / 5`, barre de progression, statut color?, rappel `Tribunes x/8 ? n/7
  ?quip.` et lien ? Ouvrir l'infrastructure ? ? ; clic vers Infrastructure.
- KPI r??quilibr?s (budget 2, bilan 2, points 1, effectif 1, sous-titre
  ? Sous contrat ?) pour que tous les montants/values restent entiers en
  1360?900 comme en 1600?900, sans d?filement.

### 4) AUDIT COMPLET DU SYST?ME DE TRANSFERTS
- **Contre-offre de vente** : quand l'acheteur accepte notre demande, le dossier
  passe en `buyer_accepted` (et non plus `accepted` consid?r? comme clos) :
  carte `ACCORD ? ? CONFIRMER`, boutons ACCEPTER/REFUSER, puis vente r?ellement
  finalis?e (joueur d?plac?, budget cr?dit?/d?bit?, message clos).
- **Achat d'un joueur list?** : l'accord vendeur utilise `seller_accepted`
  (actionnable dans la messagerie et les offres), le salaire annonc? int?gre
  le plancher de la demande du joueur, l'indemnit? est r?gl?e et l'arriv?e
  diff?r?e honor?e ; le contrat final respecte la demande.
- **Gardes de coh?rence** : impossibilit? de signer un joueur libre d?j? parti
  ailleurs ou de prolonger un joueur vendu (v?rification du club d'appartenance
  ? l'acceptation) ; garde contre les issues closes ; nettoyage des donn?es
  (`outcome`, `final_fee`, `counter_fee`, `closed_reason`) lors des contre-offres.
- **Ventes** : hors mercato, dossier affich? `D?PART PROGRAMM? ? date` et actif
  jusqu'? l'ouverture (puis ex?cut? au bon club) ; offre class?e automatiquement
  si l'acheteur n'a plus les moyens ou si le joueur n'est plus disponible ;
  offres concurrentes closes d?s la vente ; impossible de vendre un joueur
  pr?t? chez nous.
- **Pr?-contrats** : joueur actuellement pr?t? refus? ; une seule n?gociation
  active par joueur ; messages d'offre / contre-offre clos apr?s d?cision
  (plus de relance fant?me ? l'?ch?ance) ; relecture de la contre-offre avant
  d?cision ; pr?-contrat nettoy? ? chaque changement de club (transfert, pr?t,
  vente, march? IA-IA).
- **Pr?ts** : ?ligibilit? rev?rifi?e ? la r?ponse du club (?ge, blessure,
  effectif minimum, offre de vente en cours) ; demandes entrantes valid?es sur
  le club vendeur, le contrat et l'absence de pr?t en cours ; offres de vente
  annul?es lors d'un pr?t sortant.
- **March? IA / IA-IA** : joueurs pr?t?s exclus des offres spontan?es, des
  offres fin de contrat, des rumeurs, des listes hebdomadaires et du march?
  secondaire ; joueurs pr?-sign?s et cibles ayant un `transfer_arrival` en
  attente prot?g?s (jamais relist?s ni vendus par l'IA) ; pr?-contrats nettoy?s
  lors des achats IA.
- **Panneau march?** : logique d'affichage unifi?e (`update_market_compare`)
  apr?s rafra?chissement/filtre ? prix demand?, salaire propos?, dur?e et bouton
  pr?-contrat conserv?s ; panneau lat?ral plac? dans un `QScrollArea` d?filable,
  contr?les shrinkables et libell?s qui s'adaptent (aucun d?bordement
  horizontal ni chevauchement en 1600?900 et 1360?900) ; boutons raccourcis
  quand n?cessaire (`SUIVRE LES N?GOCIATIONS`).
- **Offres UI** : cartes avec ?tat `confirm` (ACCORDER/REFUSER sans contre-offre
  inutile), compteurs actifs/clos exacts, bonus d'offre spontan?e, salaire et
  montant n?goci?s affich?s, statut ? contre-offre en attente ? pour les ventes.

### 5) TESTS ET LIVRAISON
- Nouveaux tests enregistr?s dans `tests/run_tests.py` :
  - `tests/test_player_profile_tabs.py` : 5 onglets, r?partition des contenus,
    aucun d?bordement horizontal, ascenseurs verticaux fonctionnels ;
  - `tests/test_transfer_system_audit.py` : 10 sc?narios (contre-offre de vente
    accept?e, achat list? + arriv?e diff?r?e, joueur libre sign? ailleurs,
    d?part programm? hors mercato, panneau march? + panneau lat?ral, protection
    pr?t?s/pr?-sign?s/r?serv?s, pr?-contrats, pr?t sortant, n?gociation unique,
    offre retir?e faute de budget) ;
  - `tests/test_dashboard_complex_mini.py` mis ? jour (grande tuile 250?140,
    moiti? droite de la page en 1600?900 et 1360?900) ;
  - `tests/test_infra_views_polish.py`, `tests/test_immersive_polish.py`
    conserv?s et v?rifi?s sur les vues retravaill?es.
- Suite compl?te : **119 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises ? jour / ajout?es dans `data/captures` et copi?es dans
  `Documents/Projet par d?faut/apercu_ui` :
  - `apercu_ui_dashboard.png`, `apercu_dashboard_complex_mini.png` (1360?900) ;
  - `apercu_infra_interieur.png`, `apercu_infra_exterieur.png`,
    `apercu_infra_3d.png`, `apercu_ui_infrastructure.png` (onglet EXT?RIEUR) ;
  - `apercu_fiche_joueur.png`, `apercu_fiche_joueur_profil.png`,
    `apercu_fiche_joueur_attributs.png`, `apercu_fiche_joueur_statistiques.png`,
    `apercu_fiche_joueur_carriere.png`, `apercu_fiche_joueur_gestion.png` ;
  - `apercu_transferts_offres.png`, `apercu_transferts_marche.png`,
    `apercu_interface_transferts.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifi?e.

## Annexe IJ - Audit complet : lisibilité, match compact, tactiques adaptatives et robustesse (27/12/2026)

### 1) AUDIT VISUEL NATIF (1600×900, 1360×900, 1360×768, 1280×720, 1920×1080)
- Les 14 pages et les 25 sous-onglets (Entraînement, Infrastructure, Transferts
  ×6, Calendrier ×3, Finances ×4, Staff ×2, Compétitions ×5) ont été rendus avec
  les polices natives puis contrôlés : 0 texte tronqué, 0 débordement horizontal
  en 1600×900 et 1360×900, aucun défilement vertical sur ces pages.
  En 1360×768 et 1280×720, le défilement vertical réapparaît proprement et aucun
  libellé n'est coupé (0 clip sur les 14 pages).
- Temps mesurés (à chaud) : changement de page 6–60 ms (hors 1er accès),
  `refresh_all` ~267 ms, `refresh_market_only` ~55 ms, vue EXTÉRIEUR 92 ms,
  vue INTÉRIEUR 33 ms, VUE 3D 79 ms.

### 2) CENTRE DE MATCH : COMPACT, SANS DÉFILEMENT EN 900p
- En-tête de match resserré sans sacrifier les badges 66 px ni la lisibilité :
  score 26 pt, chrono 13 pt, marges/espaces réduits, commentaire plus compact.
- Nouveau `CompactMatchSplitter` : la hauteur idéale du splitter est bornée à
  323 px tout en conservant son minimum ; la page tient désormais entièrement en
  1600×900 et 1360×900 (0 défilement) tout en gardant un défilement propre et
  des panneaux non écrasés en 1360×768 et 1280×720.
- Vérifié en live 2D, 3D OpenGL et mode Texte, avec scoreboard 3D, HUD de salle
  et statistiques visibles jusqu'en bas.

### 3) TUILES TACTIQUES ET VUES INFRASTRUCTURE ADAPTATIVES
- `PitchZone._fit_player_tile` : le nom est raccourci « P. Nom » puis la police
  est réduite jusqu'à tenir dans la largeur réelle de la tuile (min 8 px) ; la
  ligne `note · forme` utilise une seule espace et s'ajuste de la même façon.
  Résultat : en 1360×900, « A. Guérin », « S. Fontaine », « 15.7 · F15 » sont
  entiers (plus de « Manolis ... » ni de « 17.1 · ... »).
- `FacilityArenaView.arena_caption` : la légende `TRIBUNES • NIVEAU x/8 • …`
  réduit sa police (6–12 px) pour tenir dans la largeur disponible ; plus de
  « 5 S… » en 1360×900.

### 4) DIRECTION SPORTIVE ET PETITS LIBELLÉS
- KPI répartis 5/3/5/3 (budget, points, bilan, effectif) : les 4 tuiles gardent
  tous leurs libellés entiers de 1280×720 à 1920×1080.
- Bouton d'entraînement « APPLIQUER » (infobulle explicite), titre calendrier
  « CALENDRIER • SAISON », carte académie « Partenariat local » : plus aucune
  coupure en 1280×720.

### 5) MOTEUR DE MATCH : STYLE POSSESSION ET TEMPO
- `STYLE["possession"]["poss"]` porté à 1,08 et tempo `Patient` = 1,03 (au lieu
  de 0,98) / `Rapide` = 0,98 : le style Possession + tempo Patient contrôle
  désormais ≥ 52 % du ballon face à un profil équilibré, tandis que Contre
  laisse le ballon (48,9 %) et Pressing/Powerplay restent équilibrés.
- `tests/audit_tactics_realism.py` : **RESULT: ALL OK** (facteurs, 400 matchs
  par preset, formations, mentalités, rythme/pressing, cartons, buts).

### 6) AUDITS ET SIMULATIONS COMPLÉMENTAIRES
- `audit_deep.py` (3 changements de club + faillite forcée) : ALL OK.
- `audit_gameplay.py` (6 divisions, 120 jours, classements/effectifs/coupe/
  finances/messages) : ALL OK, 0 erreur.
- `audit_training_soak.py` (60 jours) : ALL OK.
- `sim_season_difficulties.py` (saison complète Facile/Normal/Difficile) :
  ALL OK, 3 fins de saison propres, 0 erreur.
- `sim_career10.py` (carrière depuis la Ligue 6, 9 saisons jouées jusqu'à la
  fin, sauvegardes de saison, transferts, infrastructure, académie) :
  RUN TERMINE, 0 erreur, `error.log` 0 octet.
- `scan_conn_leak.py` : 0 fonction à revoir (scans compatibles BOM UTF-8) ;
  `scan_nplusone.py` exécuté (146 boucles signalées, aucune bloquante).
- `tests/test_final_polish_audit.py` ajouté (moteur possession/tempo, tuile
  tactique adaptative, légende tribunes, KPI 1360, match sans scroll en 900p
  et scroll propre en 768p).

### 7) TESTS ET LIVRAISON
- Suite complète : **120 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_ui_dashboard.png`, `apercu_dashboard_complex_mini.png`,
  `apercu_tactiques_1600.png`, `apercu_tactiques_1366.png`,
  `apercu_infra_interieur_page.png`, `apercu_match_2d.png`,
  `apercu_match_3d.png`, plus les captures de la passe précédente.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IK - Fiche joueur repensée, sons de salle v3 et rendu 3D enrichi (27/12/2026)

### 1) FICHE JOUEUR : RADAR, JAUGES ET HAUTEUR ADAPTATIVE
- **Hauteur automatique par onglet** : la fenêtre s'ajuste au contenu réel
  (PROFIL ≈ 570 px, ATTRIBUTS ≈ 510, STATISTIQUES ≈ 455, CARRIÈRE ≈ 385,
  GESTION ≈ 360) au lieu d'un grand cadre fixe à 760 px : plus de grands vides.
- **Bandeau d'identité** : liseré gauche coloré selon le poste (gardien or,
  défenseur bleu, ailier vert, pivot orange, universel violet) et dégradé
  profond ; portrait, étoiles niveau/potentiel, postes et forme conservés.
- **PROFIL** : carte `FORME & DISPONIBILITÉ` avec 6 jauges dégradées (forme,
  moral, endurance, polyvalence, niveau, potentiel) et carte `PROFIL DE JEU`
  avec un **radar 6 axes** QPainter (grille, polygone dégradé, points, libellés
  + valeurs autour sans chevauchement).
- **ATTRIBUTS** : barres de progression colorées par attribut dans les 3
  groupes ; `MENTAL CACHÉ` transformé en cartes lisibles (libellé + indice)
  adaptatives sans débordement horizontal.
- **STATISTIQUES** : compétition + forme récente, tuiles détaillées et nouvelle
  section `RENDEMENT DE LA SAISON` (note moyenne, passes réussies, tirs cadrés,
  buts/match) en jauges ; placeholder de scouting si statistiques masquées.
- **GESTION** : tuiles contrat/salaire/valeur/saison, actions et panneau
  `CONSEIL DU STAFF` contextuel (fin de contrat, prêt, moral, blessure, joueur
  libre, etc.).

### 2) SONS DE SALLE V3 (44,1 kHz, STÉRÉO, 100 % SYNTHÈSE LOCALE)
- `AUDIO_VERSION = 3`, `SAMPLE_RATE = 44100` : régénération automatique des WAV
  existants. Écriture rapide via `array('h')`.
- **Foule (`crowd.wav`, 6 s, stéréo)** : grondement grave + murmure médium à
  modulation lente + couches de voix + souffle aigu + claps épars, fondu croisé
  de bouclage sans clic. **Applaudissements (`applause.wav`)** : 210 claps
  répartis en cloche + rugissement de foule.
- **Sifflet arbitre (`whistle.wav`)** : double tonalité 2,94/3,235 kHz avec
  harmoniques, trille de pois ~36 Hz, vibrato, souffle filtré et écho de salle.
- **Buzzer (`buzzer.wav`)** : accord grave saturé (110/165/220/330 Hz), growl,
  légers battements et réverbération.
- **Ballon** : frappe (`shot.wav`) avec thump descendant 120→50 Hz, claquement
  de cuir et queue de salle ; arrêt (`save.wav`) avec claquement de gant, corps
  de ballon et souffle de foule.
- **But (`goal.wav`, 5,6 s, stéréo)** : fanfare originale en cuivres (mélodie +
  harmonie + accord final + tambours), corne de salle, souffle de filet,
  explosion de foule et 260+180 claps superposés, normalisés sans écrêtage.
- Ambiance de fond portée à 52 % du volume général ; réglages/catégories
  (supporteurs, but, effets) inchangés.

### 3) RENDU 3D DU MATCH ENRICHI
- **Shader** : éclairage principal + contre-jour, reflets spéculaires renforcés
  sur le parquet, rehaut émissif des couleurs vives (LED/écrans), brouillard de
  profondeur bleu nuit et léger relèvement gamma.
- **Parquet** : bordure boisée teintée aux couleurs de la salle, liseré de
  terrain, zones de 6 m légèrement teintées, emblème central étoilé et anneau
  doré.
- **Architecture** : liserés lumineux autour des panneaux LED, garde-corps
  métalliques, marches d'escalier claires, charpente/poutres de toit, poteaux,
  bannières verticales et bandeaux lumineux sur les murs latéraux, habillage
  des bancs de touche.
- **Public et joueurs** : écharpes colorées pour une partie des spectateurs
  (surtout tribune basse), liserés de maillot sur les joueurs.
- **Effets dynamiques** : 6 faisceaux volumétriques de projecteurs (et 2 latéraux
  si éclairage ≥ 3), double halo du porteur, halo du ballon, éclat de but avec
  halo radial et rayons animés derrière le popup.
- **Volume** : ~53 000 sommets statiques (au lieu de ~42 000), rendu OpenGL
  réel vérifié (gl_ok), 3 caméras (tactique, bord de salle, derrière le but).

### 4) TESTS ET LIVRAISON
- `tests/test_player_profile_tabs.py` étendu : radar 6 valeurs, contenus
  répartis, hauteurs compactes, ascenseurs fonctionnels.
- `tests/test_audio_options.py` étendu : 44,1 kHz, stéréo foule/but/applaud.,
  durées minimales, version ≥ 3, catégories et lecture.
- `tests/test_final_polish_audit.py` étendu : faisceaux volumétriques 3D.
- Tests ciblés : `pitch3d`, `match_polish`, `match_realism_ui`,
  `match_arena_identity`, `immersive_polish`, `audio_options`, `immersion`,
  `player_profile_tabs`, `squad_audit`, `final_polish_audit` : PASS.
- Suite complète : **120 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_fiche_joueur.png`, `apercu_fiche_joueur_profil.png`,
  `apercu_fiche_joueur_attributs.png`, `apercu_fiche_joueur_statistiques.png`,
  `apercu_fiche_joueur_carriere.png`, `apercu_fiche_joueur_gestion.png`,
  `apercu_match_3d.png`, `apercu_match_3d_home.png`, `apercu_match_2d.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IL - Centre de match épuré (27/12/2026)

### 1) BANDEAU DE SCORE SOBRE
- Ligne haute unique : pastille de phase + compétition/date à gauche, bouton
  `SON : ON/MUET` à droite (plus de ligne redondante).
- Bloc central entre les deux blasons (66 px conservés) : score, chrono,
  contexte (temps effectif / remise en jeu / but) et fine barre de progression
  (240 px) recentrée sous le chrono au lieu d'une barre pleine largeur.
- Ligne d'ambiance unique : `salle • affluence` à gauche, `DYNAMIQUE` + barre
  au centre, `PARTENAIRES • …` à droite.
- Ticker de commentaire discret (une ligne, liseré gauche bleu nuit) au lieu
  d'un grand encadré ; le rapport vidéo reste optionnel et masqué par défaut.

### 2) BANDEAU D'ACTION COMPACT (ui_components.MatchActionBanner)
- Remplacement des 5 cases vides en pointillés par **une seule ligne** :
  liseré de couleur équipe, libellé du temps fort, détail (buteur, passeur,
  arrêt…), chrono et score à droite.
- `sizeHint()` ≈ 30 px (avant ≈ 80 px) ; l'historique complet reste dans
  l'onglet `FIL DU MATCH` et `commentary_log`.
- API conservée (`set_teams`, `set_colors`, `set_clock`, `clear`,
  `animate_action`, `animate_pass`, `push_action`, `rename_last_action`,
  `entries`, `goal_flash`, `stop_flash`, `stop_animation`) ; flash de but
  discret (fond et bordure teintés, sans clignotement plein écran).

### 3) BARRE DE CONDUITE ALLÉGÉE
- Suppression des trois titres colorés (`FLUX DU MATCH`, `VITESSE`, `COACH`)
  et des séparateurs : les commandes parlent d'elles-mêmes.
- Vitesses préréglées `1× 2× 4× 8×` (boutons de 34 px, style neutre) ; le
  curseur caché `match_speed_slider` garde la plage 1–8 pour le moteur et les
  tests, et `_sync_speed_buttons()` coche la bonne valeur.
- Ligne 2 discrète : consigne du coach + `OK` + `REMPLACER` + statut, plan
  tactique à droite.

### 4) PANNEAU DROIT LISIBLE
- Onglets raccourcis : `FIL DU MATCH`, `COMMENTAIRE`, `ÉQUIPES` (plus de
  troncature dans 330–400 px).
- Journaux encadrés sobrement (fond bleu nuit, bordure fine, 8,5 pt).
- `STATISTIQUES` : 4 barres comparées contrastées (piste plus claire, texte
  9 px) + 4 compteurs compacts (corners, possession, fautes, cartons) sur une
  seule rangée ; le tout tient dans le panneau en 1600×900 et 1360×900.
- Hauteur minimale du splitter fixée à 330 px pour préserver le confort de
  lecture même en 1360×768 (défilement propre de la page).

### 5) TERRAINS SANS HUD REDONDANT
- **2D** : `Pitch2DWidget.paintEvent` ne dessine plus la pastille d'action, le
  badge de phase de construction ni le bandeau salle/affluence/partenaires :
  le terrain montre le court, les joueurs, le ballon, et conserve le popup but
  et les phases (avant-match, pause, mi-temps, fin, remise en jeu).
- **3D** : `Pitch3DOverlay.paintEvent` ne trace plus la puce d'action, le badge
  de phase, le rappel partenaires en bas à gauche ni le repère caméra (déjà
  affichés par la page). Sont conservés : mini-scoreboard 3D, carte de salle
  (niveau, étoiles, affluence), numéros/noms des joueurs, marquages sponsors
  dans la salle, popup de but et phases de match.
- La barre de possession au-dessus du terrain est masquée : la possession est
  lue dans les statistiques du panneau droit.

### 6) TESTS ET LIVRAISON
- Nouveau test enregistré dans `tests/run_tests.py` :
  `tests/test_match_center_sober.py` — bandeau d'action ≤ 44 px sans cases
  vides, API/flash/entrées, terrains 2D/3D sans HUD redondant, vitesses
  1/2/4/8 et synchro curseur, absence des titres colorés, onglets, statistiques
  visibles et non tronquées en 1600×900 et 1360×900, aucun défilement en 900p.
- Suite complète : **121 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_match_3d.png`, `apercu_match_2d.png`,
  `apercu_match_3d_home.png`, `apercu_ui_dashboard.png`,
  `apercu_dashboard_complex_mini.png`, `apercu_tactiques_1600.png`,
  `apercu_tactiques_1366.png`, `apercu_infra_interieur_page.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IM - Mode « moments clés » dans le centre de match (27/12/2026)

### 1) CASE À COCHER MOMENTS CLÉS (app.py)
- Ajout d'une case `QCheckBox` **MOMENTS CLÉS** dans la barre de conduite
  (à gauche des vitesses `1× 2× 4× 8×`), style sobre violet (indicateur 14 px,
  texte passé à `✓  MOMENTS CLÉS` quand elle est cochée) et info-bulle
  explicative.
- Préférence persistée dans `game_options.json` (`match_key_moments`, défaut
  `false`) : elle est conservée d'un match à l'autre et rechargée à l'ouverture.
- Décochée, le comportement historique est strictement inchangé (vitesses du
  curseur `1×…8×`).

### 2) ACCÉLÉRATION ENTRE LES TEMPS FORTS
- Constantes : `KEY_MOMENT_SKIP_MS = 100` (un tick de 20 s toutes les 100 ms,
  comme le 8×), `KEY_MOMENT_WATCH_MS = 900` (ralenti de lecture),
  `KEY_MOMENT_WINDOW_S = 3,2` (durée du ralenti en secondes réelles).
- `match_interval_ms()` retourne l'intervalle d'accélération tant que la case
  est cochée et que le match est en direct (hors mi-temps, pause de but et
  `FINIR`) ; `timer`, horloge fluide et libellé de vitesse sont resynchronisés
  immédiatement au cochage/décochage.
- Le libellé de vitesse devient `MOMENTS CLÉS  •  ACCÉLÉRÉ` ou
  `MOMENTS CLÉS  •  RALENTI` (violet doux).

### 3) DÉTECTION DES ACTIONS CHAUDES
- `log_match_event()` pose un marqueur `_key_signal` dans l'état du match
  lorsque la catégorie appartient à `KEY_MOMENT_CATEGORIES` :
  `goal`, `shot` (tir cadré ou manqué), `yellow_card`, `red`, `ten_metre`
  (10 m), `injury`.
- À chaque tick de `advance_minute()`, le marqueur est consommé : s'il est
  présent (hors mi-temps / fin de match), `_activate_key_moment_watch()` ouvre
  une fenêtre de ralenti de 3,2 s (minuterie mono-shot
  `_key_moment_watch_timer`), puis `_end_key_moment_watch()` rend la main à
  l'accélération.
- Les événements de jeu courant (`pass`, `corner`, `foul`, `turnover`,
  `interception`, `timeout`, `coach`, `substitution`, `kickoff`…) ne
  déclenchent pas de ralenti.
- Coup d'envoi et reprise de seconde période : fenêtre de ralenti initiale
  (`_reset_key_moment_watch(show_kickoff=True)`).
- Après un but, le temps bloqué existant (`_slow_for_goal`) s'applique, puis
  `_resume_after_goal()` ouvre une fenêtre de ralenti avant de reprendre
  l'accélération ; `FINIR`, la pause, la mi-temps et la fin de match purgent
  proprement la minuterie.

### 4) TESTS ET LIVRAISON
- Nouveau test enregistré dans `tests/run_tests.py` :
  `tests/test_match_key_moments.py` — présence/défaut de la case, option
  sauvegardée, vitesses du curseur inchangées décochée, accélération
  (100 ms) cochée, absence de ralenti sur jeu courant, ralenti (900 ms,
  libellé RALENTI) sur tir/but/carton/10 m/blessure puis reprise ACCÉLÉRÉ,
  retour aux vitesses du curseur au décochage.
- Suite complète : **122 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_match_moments_cles.png` (case cochée, libellé RALENTI),
  `apercu_match_3d.png`, `apercu_match_2d.png`, `apercu_match_3d_home.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IN - Moteur de match : jeu fluide, tactiques/stats et buts construits (27/12/2026)

### 1) MOUVEMENT CONTINU ET BLOC DYNAMIQUE (match_pitch2d.py)
- Nouvelle cible dynamique par joueur et par image (`_live_target`) : base
  tactique + glissement compact vers le ballon + rôles (gardien, défenseur,
  ailier, pivot, universel) + largeur/axe/mentalité/pressing/bloc/style/rythme
  + courses d'ajustement permanentes (aucun joueur figé, gardien compris).
- Marquage goal-side de l'adversaire le plus proche pour les défenseurs (force
  selon placement, position selon défense) ; appels et courses entre les lignes
  pour ailiers/pivots en possession ; repli du bloc hors possession.
- Vitesses recalibrées pour un vrai rythme futsal : `PLAYER_SPEED` 0.46 → 0.21
  (≈ 6–8 m/s, pointes en transition/turnover/duel), `BALL_KICK_SPEED` 1.82 →
  0.90 (frappe), `BALL_DRIBBLE_SPEED` 0.62 → 0.36, multiplicateurs de sprint
  adoucis ; inertie, accélération et pas par image restent bornés.
- Énergie de match : condition + endurance + minutes écoulées (`fatigue_knock`)
  → `speed_factor`/`accel_factor` ; traits cachés (`work_rate`, `aggression`,
  `composure`) stockés sur chaque entité visuelle.

### 2) TACTIQUES ET STATS RÉELLEMENT RETRANSCRITES
- `_aim_slot` : direction d'attaque corrigée en 2e mi-temps (les consignes
  poussaient auparavant les blocs vers leur propre but après la pause) ; lecture
  du bloc (`Bas/Médian/Haut`) en défense, du pressing, de la mentalité, du
  style et du tempo.
- Corps de `_step` : `deep`/`ball_progress`/repli/flying GK calculés dans le
  sens d'attaque réel de chaque équipe ; gardien volant (`powerplay` ou
  formation « Gardien volant ») qui monte comme 5e joueur en possession haute,
  gardien qui suit le ballon avec anticipation (placement/défense), plongeons
  conservés.
- Conduite (`_carrier_target`) : avancée selon dribble/vitesse/énergie/tempo/
  focus, crochet pour éviter le défenseur proche, consignes individuelles
  (`dribble`, `power`, `tempo`, `defend`, `long_shot`).
- Circulation visuelle (`_visual_circulate`) : choix du receveur pondéré par
  passe/placement/technique/vitesse, démarquage, phase de construction, style,
  largeur/axe, dernière passe évitée ; vitesse de passe et durée de vol issues
  de la qualité de passe, du tempo et de la distance ; imprécision latérale
  (`_pass_scatter`) selon passe/technique/pression ; arc de passe plus bas en
  passe courte, plus haut en passe longue ; porteur progressant balle au pied.
- App : `_pitch_sync()` immédiat après consigne coach, retour au plan initial
  et remplacement en direct pour voir la tactique/le joueur changer sans
  attendre le tick suivant.

### 3) BUTS CONSTRUITS, PAS APPARUS DE NULLE PART
- Moteur (`app.py`) : chaque passe réussie mémorise le dernier receveur
  (`state["last_touch"]`) ; `random_scorer` lui donne un poids ×3,2 pour que
  le tireur/buteur soit presque toujours le joueur qui vient de recevoir la
  passe. `note_state` aligne le ballon visuel sur ce dernier receveur.
- Tir : le tireur nommé (ou le porteur) est l'acteur mis en avant, le ballon
  part de sa zone vers un angle du but choisi selon finition/composure
  (15–85 % de la largeur), vitesse de frappe selon finition ; le lock de tir
  existant est conservé.
- But : la cible reste l'angle du tir (plus de ballon qui saute au centre),
  le ballon file au fond des filets, `_goal_flash` dure au moins 2,2 s même en
  8× (`GOAL_FLASH_MIN_S`) ; le popup 3D/2D et le grand carton « BUT ! » de la
  page sont retardés de 0,6 s (`GOAL_REVEAL_DELAY_S`, `_goal_celebration_delay`)
  pour laisser voir le ballon entrer ; étincelles au fond du filet en 3D dès
  l'impact, confettis/public debout après le reveal, célébration au coin puis
  remise en jeu au rond central conservée.
- 3D (`match_pitch3d.py`) : animation d'attente des joueurs (respiration,
  appuis, bras) pour ne plus jamais avoir de silhouette figée, seuil de course
  abaissé, popup BUT retardé, impact filet immédiat.

### 4) TESTS ET LIVRAISON
- Nouveau test enregistré dans `tests/run_tests.py` :
  `tests/test_match_flow_realism.py` — 10 joueurs en mouvement continu et
  ballon fluide sans saut ; bloc bas→haut, largeur/axe, rythme Rapide vs
  Patient ; passe→receveur→tir→but avec angle, ballon au fond, popup retardé,
  célébration ≥ 2,2 s à 8× ; condition/énergie, précision de passe, avancée
  selon dribble/consigne individuelle ; gardiens du bon côté en 1re/2e
  mi-temps ; consigne coach répercutée, dernier receveur favori, passes
  mémorisées, popup BUT différé dans la fenêtre réelle.
- Suite complète : **123 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_match_3d_but.png` (but en cours, popup retardé),
  `apercu_match_3d_jeu.png` (jeu fluide à 2×), `apercu_match_3d.png`,
  `apercu_match_2d.png`, `apercu_match_3d_home.png`,
  `apercu_match_moments_cles.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IO - Vue 3D du match : anti-aliasing, modélisation et ambiance (27/12/2026)

### 1) ANTI-ALIASING ET NETTETÉ
- Constat : le contexte QOpenGLWidget de la machine renvoie `samples() == 0`
  malgré `QSurfaceFormat.setSamples(4)` (et `hasOpenGLFramebufferBlit` faux
  hors contexte) ; les arêtes restaient crénelées.
- Solution robuste : **super-échantillonnage par FBO** dans
  `Pitch3DView.paintGL` — rendu de la scène dans un `QOpenGLFramebufferObject`
  RGBA8 + profondeur à l'échelle 2× (≤ 1,2 Mpx), 1,5× (≤ 3 Mpx) ou 1,25×,
  puis réduction lissée vers le FBO du widget via `QOpenGLTextureBlitter`
  (`OriginBottomLeft`). Repli automatique sur le rendu direct si FBO/blitter
  indisponible. `samples(4)` reste demandé au format du widget.
- **Normales lissées** : nouvelles primitives `_MeshBuilder.add_tri_n` /
  `add_quad_n` ; `add_sphere` (paramètre `panel_phase` pour le roulement du
  ballon), `add_limb` et `add_cylinder` émettent désormais une normale par
  sommet au lieu d'une normale plate par face — têtes, bras, jambes, torse,
  ballon et spectateurs ne sont plus facettés.

### 2) JOUEURS ET BALLON PLUS MODÉLISÉS
- `_add_player` enrichi : morphologie par poste (Pivot 1,045×/1,085× large,
  Ailier 0,975×/0,925×, Gardien 1,035×/1,055× avec gants et manches longues,
  Défenseur 1,02×/1,04×) ; torse en deux volumes galbés, col, ceinture, short
  avec bande, chaussettes à bande club, semelles, crampons, mains modelées,
  oreilles, chevelure en deux volumes (calotte + mèche), brassard capitaine
  doré, crampons dorés/rouges pour les joueurs aux attributs élevés.
- Animation : inclinaison du buste en course, fréquence de foulée liée à la
  vitesse, énergie de match (condition/endurance) dans l'amplitude, respiration
  et appuis à l'arrêt, gardien en garde bras ouverts, frappe, plongeon,
  célébration ; double ombre portée (pénombre + cœur).
- Ballon : sphère 12×8 lissée, motif à panneaux qui alterne avec le
  déplacement (effet de roulement), taille 0,235, traînée et halo conservés.
- Volume maîtrisé : ~17 600 sommets dynamiques (≈ 15 ms/frame en Python),
  segments ajustés pour rester fluide à 60 fps.

### 3) SHADER ET AMBIANCE DE SALLE
- Shader : trois directions de lumière (clé chaude, contre-jour froide,
  appoint), ambiante hémisphérique ciel/sol, spéculaire parquet renforcé +
  reflet fresnel du plafond, spéculaire secondaire, rim, brouillard
  exponentiel bleu nuit, étalonnage (saturation 1,06, contraste 1,05, gamma
  1,08), émissivité des LED/écrans.
- Dynamique : pulsation douce des faisceaux de projecteurs, liseré LED animé
  autour du terrain aux couleurs des clubs, éclairs d'appareils photo dans
  les tribunes (fréquence liée au niveau d'arène et à l'affluence), étincelles
  au fond du filet dès l'impact du ballon, confettis et public debout après
  le reveal du but.
- La salle continue de refléter son identité : couleurs du club hôte, niveau
  (gradins, couronne, loge VIP, écran vidéo, éclairage), sponsors sur LED et
  bannières ; les tactiques, consignes et niveaux de forme pilotent les
  déplacements et les attitudes des joueurs.

### 4) TESTS ET LIVRAISON
- Nouveau test enregistré dans `tests/run_tests.py` :
  `tests/test_pitch3d_quality.py` — normales lissées (sphère/membres),
  joueurs modélisés (pivot plus grand, crampons de star, brassard capitaine,
  double ombre, > 900 sommets/joueur), scène dynamique dense (> 12 000 sommets)
  et rapide (< 50 ms/frame), pipeline de super-échantillonnage FBO + blit et
  format 4×.
- Suite complète : **124 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures mises à jour dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_match_3d.png`, `apercu_match_3d_home.png`,
  `apercu_match_3d_but.png`, `apercu_match_3d_jeu.png`,
  `apercu_match_moments_cles.png`, `apercu_match_2d.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IP - Finition visuelle : maillots, écussons, avatars et enseigne extérieure (27/12/2026)

### 1) MAILLOTS ADOUCIS (ui_components.kit_pixmap / paint_kit)
- `kit_pixmap` : rendu sur QImage ARGB32 prémultipliée en supersampling 3×
  (≤ 56 px) ou 2×, puis réduction `Qt.SmoothTransformation` à la taille
  demandée (dimensions physiques conservées : 66 px pour les badges match,
  cache `v3`). Ajout d'un halo radial doux aux couleurs du club, d'une ombre
  diffuse en trois passes (pénombre → cœur) et d'un fond optionnel arrondi
  avec liseré discret.
- `paint_kit` : plus aucun `setClipPath` bitmap pour les motifs — rayures
  verticales/horizontales, diagonale (QPainterPathStroker), damier et dégradé
  sont intersectés vectoriellement avec la silhouette du maillot puis remplis
  (`QPainterPath.intersected` + `fillPath`) : bords nets et lisses. Reflets,
  ombres latérales et bas utilisent `fillPath(path, brush)` ; le contour blanc
  dur (alpha 170) devient un liseré dégradé translucide (alpha 84–150) plus
  doux. Anti-aliasing + SmoothPixmapTransform explicites.
- `PitchZone` : `SmoothPixmapTransform` activé pour le maillot redimensionné
  dans les tuiles tactiques.

### 2) ÉCRUSSONS ET AVATARS (ui_components.paint_crest, app.draw_badge, draw_player_avatar)
- `paint_crest` : render hints anti-aliasing explicites ; ombre portée douce en
  trois passes (halo diffus + cœur) ; dégradés bas, reflet diagonal et halo
  peint directement dans la silhouette via `fillPath`.
- `draw_badge` : rendu supersamplé (3× ≤ 48 px, sinon 2×) sur image
  prémultipliée, halo radial doux aux couleurs du club derrière l'écusson,
  réduction lisse ; cache `v2` ; coins transparents et tailles inchangées.
- `_render_player_avatar` : image supersamplée, carte arrondie clippée
  proprement, buste de maillot rentré (x 3,5 %, largeur 93 %), voile lumineux
  supérieur et fondu bas progressif (plus de découpe nette du maillot aux
  bords), badge de poste et statut conservés.

### 3) VUE EXTÉRIEURE : ENSEIGNE DE LA SALLE (app.campus_sign_layout)
- Nouvelle fonction `campus_sign_layout` (utilisée par `FacilityCampusView`) :
  bandeau sombre agrandi (v 0,155 → 0,375), police ajustée en largeur ET en
  hauteur (letter spacing léger, min 9 px, élision si nom très long), rectangle
  de texte centré avec marges ≥ 2 px en haut/bas, ombre douce en deux passes
  et lueur chaude discrète la nuit.
- L'écusson quitte le chevauchement avec le bandeau : rayon adaptatif (11–20 px)
  et centre calculé au milieu de l'espace libre entre le bas du bandeau et le
  haut du vitrage (marges ≥ 1 px garanties aux niveaux 1 à 8).
- Captures mises à jour : enseigne parfaitement centrée sur fond sombre, sans
  collision avec les liserés or ni l'écusson.

### 4) TEST ET LIVRAISON
- Nouveau test enregistré dans `tests/run_tests.py` :
  `tests/test_visual_smoothness.py` — maillots : taille exacte, cache, coins
  transparents, > 120 pixels en alpha partiel (halo/ombre/liseré), 6 motifs ;
  écusson : coins transparents, centre opaque, ombre douce ; badge et avatar
  réels via `MainWindow` : dimensions, cache, coins arrondis transparents,
  pixels adoucis ; enseigne extérieure : géométrie testée pour 2 noms et 4
  niveaux d'arène (texte dans le bandeau, marges, écusson dégagé du vitrage) et
  rendu effectif de `FacilityCampusView`.
- Suite complète : **133 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures rafraîchies dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_infra_exterieur.png`, `apercu_ui_dashboard.png`,
  `apercu_match_3d.png`, `apercu_match_2d.png`, `apercu_match_3d_home.png`,
  `apercu_match_3d_but.png`, `apercu_match_3d_jeu.png`,
  `apercu_match_moments_cles.png`, `apercu_fiche_joueur*.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IQ - Fiche joueur modernisée : chiffres 1–20, radar conservé (27/12/2026)

### 1) HÉROS MODERNE (app.show_player_profile)
- Avatar agrandi à 96 px avec cadre arrondi et liseré coloré par poste.
- Identité en pastilles arrondies (N°, poste, âge, nationalité, club) et ligne
  de naissance discrète ; rôle, postes secondaires/pied/polyvalence et statut
  (disponible, fatigue, suspension, liste des transferts) conservés.
- Bloc note à droite remplaçant les étoiles : grand chiffre **NIVEAU**
  (1–20) + `/20` coloré (vert ≥ 15, or sinon) et **POTENTIEL** (1–20) +
  `/20` ; états scouting inconnu (`?`) / estimé (`~`) conservés avec info-bulle.

### 2) PROFIL : PODS NUMÉRIQUES + RADAR CONSERVÉ
- Suppression totale des barres `QProgressBar` de l'onglet PROFIL.
- 4 pods modernes en grille 2×2 : `FORME`, `MORAL`, `ENDURANCE`,
  `POLYVALENCE` (cette dernière affichée sur 20 avec détail /100 dans
  l'info-bulle) : fond dégradé teinté, bord supérieur coloré, grand chiffre
  22–20 pt, `/20` discret et mot de tendance (Excellent / Très bon / Correct /
  Moyen / À travailler). Les pods s'étirent pour occuper la même hauteur que
  la carte radar (plus de vide en bas).
- `PROFIL DE JEU • 6 AXES / 20` (radar QPainter) conservé à droite, avec
  contour lumineux accentué autour du polygone ; libellés/valeurs inchangés.

### 3) ATTRIBUTS : NOTES 1–20 SANS BARRES
- Chaque groupe (`TECHNIQUE`, `DÉFENSIF`, `PHYSIQUE`) devient une carte à
  bord supérieur coloré avec pastille `MOY. x.y` et lignes `AttrRow` :
  libellé à gauche, grand chiffre 1–20 à droite + `/20`, couleur par niveau
  (or 16+, vert 13–15, clair 10–12, gris < 10, rouge < 6).
- Plus aucune `QProgressBar` ; les informations de scouting (fourchettes,
  fiabilité, `—` non observé) restent dans les lignes avec info-bulles.
- `MENTAL CACHÉ • INDICES DU STAFF` inchangé.

### 4) STATISTIQUES ET GESTION
- `RENDEMENT DE LA SAISON` : 4 pods numériques (Note moyenne `/20`, Passes
  réussies `%`, Tirs cadrés `%`, Buts / match) remplacent les jauges.
- Tuiles `STATISTIQUES DÉTAILLÉES` modernisées (fond dégradé, valeurs 13 pt).
- Tuiles GESTION (Contrat, Salaire, Valeur, MJ, Buts, Note, Cartons/Arrêts)
  avec libellés espacés et valeurs 11,5 pt ; contrat exact `1 an` conservé.

### 5) TEST ET LIVRAISON
- `tests/test_player_profile_tabs.py` étendu : zéro `QProgressBar` dans
  PROFIL/ATTRIBUTS/STATISTIQUES, ≥ 4 valeurs numériques + ≥ 4 mentions `/20`
  dans PROFIL, ≥ 10 valeurs + ≥ 10 mentions `/20` dans ATTRIBUTS, présence de
  `NIVEAU`/`POTENTIEL`, radar 6 axes et hauteur ≥ 200, 5 onglets sans
  débordement horizontal et ascenseurs opérationnels.
- Suite complète : **133 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures régénérées dans `data/captures` et `Documents/Projet par défaut/
  apercu_ui` : `apercu_fiche_joueur.png`, `apercu_fiche_joueur_profil.png`,
  `apercu_fiche_joueur_attributs.png`,
  `apercu_fiche_joueur_statistiques.png`, `apercu_fiche_joueur_carriere.png`,
  `apercu_fiche_joueur_gestion.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

- Pr?cision : le bloc note du h?ros conserve aussi deux petites rang?es d'?toiles (niveau et potentiel) sous les grands chiffres 1-20 (test_loan_profiles).

## Annexe IR - Bloc Carrière aéré, moteur de match cohérent, portail 3D et audio v4 (27/12/2026)

### 1) SIDEBAR « CARRIÈRE — AUJOURD'HUI » (app.py)
- En-tête sur une seule ligne : titre `CARRIÈRE • AUJOURD'HUI` (retour à la
  ligne autorisé si la police est large) + date de carrière en pastille à
  droite (`side_date_label`), plus de ligne « Date : » séparée.
- Carte `DayMatchCard` encadrée : kicker `DOMICILE/EXTÉRIEUR • Jxx` (derby
  inclus), adversaire en gras 9,2 pt, compte à rebours/état du jour ; libellés
  et carte à retour à la ligne propre.
- Boutons pleine largeur 34 px espacés : `CONTINUER` (vert) et
  `OUVRIR LE MATCH • Jx` / `VOIR LE MATCH EN DIRECT` (bleu, pulsation douce) ;
  textes sans emoji (pas de tofu), `AUCUN MATCH AUJOURD'HUI` si indisponible.
- Panneau 176→186 px selon la police, sans hauteur maximale fixe ; défilement
  navigation/contenu conservé en 1366×768 et 1280×720.
- Test : `tests/test_career_sidebar.py` (géométrie, marges, espacement ≥ 3 px,
  hauteur/pleine largeur des boutons, date alignée, styles distincts, captures
  `tests/captures/sidebar_career_1600.png`, 768p/720p).

### 2) MOTEUR DE MATCH COHÉRENT (match_pitch2d.py, match_pitch3d.py)
- Géométrie de cage unifiée : poteaux à ±1,50 m sur 20 m (`GOAL_MOUTH_HALF_Y =
  0.075`), marge ballon `GOAL_SAFE_MIN/MAX = 0.437/0.563` ; le tracé 2D du but
  passe de 0,22 à 0,15 de la hauteur du terrain pour coller aux poteaux 3D.
- Frappes : `_stage_shot` recadre tireur + ballon dans le dernier tiers
  (progression ≥ 0,78) quand la frappe part de trop loin ; `_last_shot["y"]`
  est toujours dans la cage, la cible du tir reste `1.0`/`0.0` (compat tests)
  et le tir à côté part à ~1 m hors du poteau (0,373/0,627) au lieu des coins.
- Buts : `_score_goal`/`note_event("goal")` visent la cage réelle
  (`±1.006`, y dans `GOAL_SAFE`), ignorent une cible polluée (coin, mauvais
  côté), placent le buteur dans le dernier tiers balle au pied quand aucun tir
  récent n'existe, et deviennent idempotents quand `note_state` rattrape le
  score (`_goal_sync_pending/_goal_sync_key`) — la cible, le flash et le popup
  retardé ne bougent plus. Les étincelles 3D du filet suivent `_goal_target`.
- Passes : une passe en vol garde la vitesse de frappe (`pass_flight`) au lieu
  de retomber à 0,36/s ; le point de chute `_pass_landing` est fixe et le
  receveur vient le chercher (`_follow_run_target`) au lieu de sprinter sans
  fin avec le ballon ; `note_state` ne téléporte plus le ballon vers le
  dernier receveur moteur (biais de passe + suivi seulement à ≤ 0,18).
- Circulation : cycles construction → progression → dernier tiers → remise en
  retrait quand le ballon colle la ligne (`> 0,84`), cœur du terrain
  prioritaire, porteur freiné avant la cage (0,85) ; 60 s de jeu testées :
  ballon x 0,30–0,92, y 0,25–0,80, pas max joueur 0,013 / ballon 0,029.
- Joueurs : oscillations haute fréquence remplacées par un balancement lent
  (amplitude ~0,009–0,019), glissement de bloc mesuré, marquage défensif borné
  autour du slot, limites de terrain resserrées (0,06–0,94 / 0,10–0,90),
  acteur d'action qui ne traverse plus le terrain, pressing et duel placés du
  bon côté du ballon en 2e mi-temps (attaque inversée).
- Tests : `tests/test_match_engine_coherence.py` (20 frappes, 4 buts
  1re/2e mi-temps dom/ext, tir à côté, arrêt, idempotence du but, circulation
  60 s, pressing 1re/2e période, match complet : 4 buts cadrés / 27 tirs) et
  suites existantes (`test_pitch_flow`, `test_match_polish`,
  `test_match_flow_realism`, `test_pitch_tactics`, `test_motion_step`) PASS.

### 3) PORTAIL 3D (app.py, match_pitch3d.py)
- `_match_3d_gate_allowed` : 3D autorisée à 1×/2× en mode 3D ; en mode
  MOMENTS CLÉS, uniquement pendant la fenêtre de ralenti (`_key_play_until`) ;
  un but (`_goal_pause_active`) autorise TOUJOURS la 3D, même à 4×/8× ou hors
  mode moments clés.
- `_refresh_match_3d_gate` bascule `MatchPitchView.set_view_mode` 3D↔2D, met à
  jour le libellé (`3D RÉSERVÉE À 1×/2× (VITESSE ACTUELLE)` ou `MOMENTS CLÉS
  (3D SUR LES TEMPS FORTS)`), l'info-bulle et le bouton caméra, sans jamais
  afficher « REPLI AUTOMATIQUE ».
- Hooks : changement de vitesse, case moments clés, activation/fin de fenêtre
  clé, remise à zéro, but (`_slow_for_goal`), reprise (`_resume_after_goal`),
  mi-temps. `update_simulation_speed(value)` synchronise aussi le slider.
- Test : `tests/test_match_3d_gate.py` (1×/2×→3D, 4×/8×→2D, but en 8×→3D puis
  2D, moments clés, modes 2D/texte sans bascule parasite).

### 4) AUDIO v4 (immersion.py)
- `AUDIO_VERSION = 4` (7 WAV 44,1 kHz régénérés, durées/channels compat).
- Synthèses retravaillées : sifflet (triple partiel + trille du pois + souffle
  + salle), klaxon de période (accord grave désaccordé, saturation douce),
  frappe (impact sec + clapet cuir), arrêt (gant + corps + « oh »), foule en
  nappe filtrée (suppression des sinus « orgue »), claps à trois impulsions,
  fanfare plus douce, cornes et but stéréo plus large.
- `_master` : filtre anti-DC (~25 Hz), normalisation, mode `soft` (crêtes
  arrondies puis re-normalisées) ; `_room_mono/_room_tail` (réflexions) ;
  boucle de foule à puissance constante + raccord exact (`seam = 0`).
- Mesures : génération ~3,8 s ; crêtes 0,88–0,94 ; RMS 0,077–0,409 ; écart
  stéréo but 0,104 / foule 0,246 / applaudissements 0,097 ; DC ≤ 0,0013.
- Test : `tests/test_audio_options.py` étendu (version ≥ 4, crêtes, RMS, DC,
  largeur stéréo, raccord de boucle).

### 5) TESTS ET LIVRAISON
- `tests/run_tests.py` : ajout de `test_career_sidebar.py`,
  `test_match_engine_coherence.py`, `test_match_3d_gate.py` (puis
  `test_academy_realism.py` à l'annexe IS, IT et IU, 133 suites au total).
- Suite complète finale (avec annexe IS) : **133 suites PASS, 0 FAIL**,
  `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures natives régénérées dans `data/captures` et
  `Documents/Projet par défaut/apercu_ui` : `apercu_sidebar_carriere.png`,
  `apercu_sidebar_carriere_1360.png`, `apercu_sidebar_carriere_720.png`,
  `apercu_ui_dashboard.png`, `apercu_ui_sidebar_1360.png`,
  `apercu_dashboard_complex_mini.png`, `apercu_match_3d.png`,
  `apercu_match_3d_jeu.png`, `apercu_match_2d.png`,
  `apercu_match_3d_gate_2d.png`, `apercu_match_3d_but.png`,
  `apercu_match_3d_but_popup.png`, `apercu_match_3d_home.png`,
  `apercu_match_moments_cles.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IS - Centre de formation réaliste : potentiels aléatoires, 15-16 ans, contrat 5 ans (27/12/2026)

### 1) MODÈLE DE POTENTIEL ET DE PROSPECT (app.py)
- `ACADEMY_POTENTIAL_MIN/MAX = 8/20`, moyenne `9,2 + 4,3 × (note/100)^0,72`
  (rendements décroissants) et écart-type 2,35 : la note du centre relève la
  moyenne de façon saturée, l'aléatoire reste large. Superclub (note 100) :
  moyenne ~13,5/20, 17+ ≈ 10 %, 19-20 ≈ 1,7 %, 15+ ≈ 34 %, déçus ≤ 12 ≈ 33 % ;
  petit centre (note 20) : moyenne ~10,7, 17+ < 1 %, 15+ ≈ 4 %. Aucune pépite
  garantie, même à 100.
- Tirage par génération (`class_shift = gauss(0 ; 0,70)` borné ±1,3) : années
  fastes/creuses possibles partout ; maturité précoce -1 / tardif +1 ;
  partenariat étranger +1/+2 ; plancher de progression `niveau + 1` et
  potentiel toujours borné 8-20.
- `academy_potential_outlook(grade)` : probabilités théoriques (talent 17+,
  solide 15-16, à polir ≤ 14) sans consommer l'aléatoire, affichées sur la page.
- `academy_roll_prospect(...)` : attributs bruts de jeune (base 46-62 % du
  niveau de division selon centre/réputation, plafonnés à 66), archétype
  réellement appliqué (0,60 × offsets ; « Gardien de race » réservé aux
  gardiens), niveau moyen D1 élite ~10,3 vs petit D6 ~5,0, marge de progression
  ≥ 1 point, tous les attributs ≤ potentiel × 5.

### 2) PROMOTION DE FIN DE SAISON ET CONTRATS
- `process_academy_intake` : par défaut 1 à 3 jeunes (poids 24/46/30 % au
  niveau 8 ; 62/30/8 % au niveau 1-2), âges 15-16 uniquement (poids 62/38),
  contrat de **5 ans** (`ACADEMY_YOUTH_CONTRACT_YEARS = 5`) pour éviter que
  les jeunes des petits clubs ne partent libres, valeur calculée avec 5 ans,
  numéros uniques, historique « Formation — archétype, maturité, promotion N »,
  actualité « Promotion N : … 15-16 ans … contrat 5 ans … potentiels tirés au
  sort ».
- `_generate_academy_prospect` (détection) passe par le même moteur, âges
  15-17, archétype appliqué, plafonds réalistes ; `sign_academy_prospect`
  signe aussi pour 5 ans.
- Vivier IA (`process_youth_intakes`) : âges 15-16, contrat 5 ans ; pépites
  hébergées (`process_youth_gems`) : contrat 5 ans.
- Développement (`process_player_development`, `training_center_profile`,
  `estimate_player_development`) : avantage du centre adouci et saturé
  (facteur de base 0,625-0,94 ; bonus U18 +5,5 %/niveau au lieu de +10 %,
  boost jeune ×1,20 au lieu de ×1,30), variance hebdomadaire ±18 % : un
  superclub garde un avantage mesuré, la progression n'est plus linéaire.

### 3) PAGE CENTRE DE FORMATION
- Sous-titre : « 1 À 3 JEUNES DE 15-16 ANS PAR SAISON • CONTRAT 5 ANS ».
- Héros : « … 1 à 3 jeunes de 15-16 ans par promotion (contrat 5 ans) » et
  ligne de projection « PROCHAINE GÉNÉRATION : 1 à 3 jeunes de 15-16 ans
  (contrat 5 ans) • potentiel 17+ ≈ 10 % • 15-16 ≈ 23 % • à polir ≈ 66 % —
  tirages aléatoires, aucune pépite garantie. » (recalculée avec la note,
  +8 si moyens renforcés).
- Mot du responsable : message spécifique centres d'élite (note ≥ 85) sur les
  tirages au sort ; bonus affiché dans le tableau des jeunes aligné sur le
  nouveau barème (+39 % au niveau 8).

### 4) TESTS ET LIVRAISON
- `tests/test_academy_pipeline.py` mis à jour : 15-16 ans et contrat 5 ans.
- Nouvelle suite `tests/test_academy_realism.py` : distributions de potentiel
  (25 000 tirages par note : moyennes croissantes saturées, 17+ ≈ 10 % et
  19-20 < 6 % à 100, déçus possibles, petit centre < 4 % de 17+), projection
  d'affichage, 600 profils (niveau brut, archétype, marge ≥ 1, plafonds),
  10 promotions en base (1-3 jeunes, âges 15/16, contrats {5}, potentiels
  moyens ≤ 15, 17+ minoritaires, actualité, page + capture
  `tests/captures/academy_realism.png`), détection signée 5 ans, vivier IA
  15-16 ans / contrat 5 ans.
- Suites ciblées PASS (`test_academy_facility`, `test_academy_options`,
  `test_academy_development`, `test_academy_project`, `test_academy_pipeline`,
  `test_academy_realism`, `test_training_visuals`, `test_training_ui`).
- Suite complète finale : **133 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures natives : `apercu_centre_formation.png`,
  `apercu_centre_formation_1360.png` dans `data/captures` et
  `Documents/Projet par défaut/apercu_ui`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IT - Page Tactiques agréable et cohérente futsal 5v5 (27/12/2026)

### 1) TERRAIN FUTSAL AUTHENTIQUE (ui_components.FutsalCourt)
- Dimensions futsal explicites : 40 × 20 m, but 3 m (au lieu de 3,6 m), cercle
  central 3 m (au lieu de ~4,6 m), surface de 6 m en arcs (D futsal tracé
  depuis les poteaux, plus de rectangles façon football), point de 10 m à
  25 % de la longueur, arcs de corner et zones de remplacement sur les lignes
  de touche ; tracé horizontal ET vertical mis à jour.
- Badge « FUTSAL 5v5 » dans l'en-tête du terrain à côté de « TERRAIN • CINQ »,
  légende des notes et sens du jeu conservés.

### 2) SYSTÈMES ET RÔLES FUTSAL (app.py, ui_components.py)
- `update_formation_layout` dispose les cinq selon le vrai système :
  - 3-1 : GARDIEN · FIXO G · FIXO · FIXO D · PIVOT (3 fixos + pivot) ;
  - 2-2 : GARDIEN · FIXO G · FIXO D · ALA G · ALA D ;
  - 4-0 : GARDIEN · ALA G · UNIVERSEL G · UNIVERSEL D · ALA D ;
  - 1-2-1 : GARDIEN · FIXO · ALA G · ALA D · PIVOT ;
  - 1-1-2 : GARDIEN · FIXO · UNIVERSEL · PIVOT G · PIVOT D ;
  - Gardien volant : GK VOLANT · FIXO G · FIXO D · ALA G · ALA D (powerplay 5v4).
- `tactical_player_rating` note désormais par rôle futsal (Gardien, Fixo, Ala,
  Pivot, Universel) ; les anciens libellés restent acceptés.
- `auto_pick_lineup` compose le cinq par rôle futsal (Pivot prioritaire, puis
  Fixo, Ala, Universel) : un 3-1 aligne 3 fixos + 1 pivot, un 2-2 deux fixos
  + deux alae, gardien conservé, aucun doublon.
- Aide sous le terrain mise à jour et infobulle complète : rôles futsal,
  powerplay et glisser-déposer.

### 3) ERGONOMIE DE LA PAGE
- Sous-titre « FUTSAL 5v5 · 2 × 20 MIN · CHOISIS TON SYSTÈME, PLACE TES CINQ… »,
  bouton « RÔLES · COUPS DE PIED » (plus d'esperluette avalée en mnémonique),
  infobulles futsal sur système, mentalité, rotations et relance.
- « Pressing haut » retiré de la liste MENTALITÉ (doublon avec PRESSING) :
  MENTALITÉ = Équilibrée / Prudente / Offensive ; préréglage PRESSING et
  consigne coach = Équilibrée + Pressing/Bloc Haut (même comportement moteur).
- Terrain tactique à hauteur minimale 400 px : l'ouverture des RÉGLAGES
  avancés ne comprime plus les tuiles (131 × 66 px au lieu de 96 × 47 px), la
  page défile proprement (barre verticale).
- Retour de placement : « joueur placé : FIXO » (libellé futsal au lieu de la
  clé interne).

### 4) COHÉRENCE UI -> MOTEUR DE MATCH
- Nouveau `_tactics_2d_payload()` utilisé au coup d'envoi, en consigne coach et
  à la restauration : « Étroit » -> « Étroite », « Axe central » -> « Axe »,
  mentalité texte -> 0/1/2 (Prudente/Équilibrée/Offensive), pressing 0/1/2,
  bloc/rythme/formation inchangés. Le terrain 2D/3D applique enfin réellement
  la largeur étroite, l'axe central et la mentalité choisie.

### 5) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_tactics_futsal_ux.py` : dimensions et rendu du
  terrain futsal, 6 systèmes (rôles exacts, tuiles non superposées),
  composition auto par rôle, ergonomie (mentalité sans doublon, panneau avancé
  qui n'écrase pas les tuiles, préréglages), transmission fidèle au moteur
  après lancement d'un match, capture `tests/captures/tactics_futsal_1600.png`.
- Suites existantes conservées : `test_tactics_layout`,
  `test_tactics_render_audit`, `test_tactical_instructions_ui`,
  `test_immersive_polish`, `test_ui_labels_clean` PASS.
- Suite complète finale : **133 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures natives régénérées dans `data/captures` et
  `Documents/Projet par défaut/apercu_ui` : `apercu_tactiques_1600.png`,
  `apercu_tactiques_1366.png`, `apercu_tactiques_avancees.png`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IU - Partenariats de clubs : prêts facilités et aide financière (27/12/2026)

### 1) MODULE partnerships.py
- Table `club_partnership` (créée au boot par `init_db` + `ensure_schema` pour
  les vieux saves) : partenaire unique, type (`sportif`, `financier`,
  `complet`), relation 0-100 (départ 55), aide totale, prêts sortants/entrants,
  dates de début et de dernière aide.
- 3 partenariats maximum par club ; création / rupture ; clubs disponibles
  triés par division puis réputation.
- Aide financière : versements 25 000 / 50 000 / 100 000 € (budget vérifié,
  débit club 1 / crédit partenaire, `finance_tx` catégorie Partenariat),
  relation +6, réputation +1 (sportif) ou +2 (financier/complet), cooldown
  7 jours par partenaire, réputation plafonnée à 100.
- `loan_targets` : jeunes de 24 ans ou moins, contrat > 1 an, non prêtés, des
  clubs partenaires.

### 2) PRÊTS PRIVILÉGIÉS DANS LES DEUX SENS
- `loan_engine.loan_candidates` : clubs partenaires sportif/complet
  prioritaires (+8 de score), capacité d'accueil étendue jusqu'à 18 joueurs,
  écart de niveau toléré -6 ; le drapeau `partner` remonte dans le dialogue
  « Prêter un jeune » (« PARTENAIRE : accord prioritaire »).
- `resolve_outgoing_loan` : un partenaire sportif/complet accepte sans tirage
  de refus ni condition de place de titulaire ; message « Partenariat actif »,
  relation +4 et compteur prêts sortants.
- `_loan_analysis` : un partenaire sportif/complet prête ses joueurs en
  priorité (raison « partenariat sportif actif — prêt prioritaire ») ;
  l'acceptation incrémente prêts entrants et relation.
- Onglet PRÊTS inchangé sur le suivi (rappel, évolution, fin de prêt).

### 3) ONGLET « PARTENARIATS » (Transferts)
- Septième onglet de la page Transferts : compteur `PARTENAIRES : n / 3`,
  total `AIDE VERSÉE`, bouton `NOUVEAU PARTENARIAT` (dialogue club + type avec
  description), tableau des partenaires (club, ligue, type, relation, aide
  versée, prêts sortants/entrants, statut), actions `AIDE FINANCIÈRE`
  (montant + VERSER L'AIDE), `PRÊTER UN JEUNE`, `DEMANDER LE PRÊT`,
  `METTRE FIN`.
- Tableau `JOUEURS PRÊTABLES DES PARTENAIRES` (club, joueur, poste, âge,
  niveau/potentiel en étoiles) ; sélection + `DEMANDER LE PRÊT` envoie la
  demande de prêt, acceptée prioritairement par le partenaire.
- Rafraîchissement à l'ouverture de l'onglet et lors des rafraîchissements
  globaux (doctrine de visibilité, pas de travail caché).

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_club_partnerships.py` : création/limites 3,
  types, doublons, aide financière (transfert budget, réputation +1/+2,
  relation, finance_tx, cooldown 7 j, budget insuffisant, montants invalides),
  prêt sortant partenaire garanti, prêt entrant prioritaire, UI (onglet,
  compteurs, aide 25k, cibles, fin, 1600×900/1360×900, dialogues), migration
  vieux save (table recréée), capture `tests/captures/partnerships_tab.png`.
- `tests/test_loans.py` mis à jour (7 onglets). Suites prêts existantes PASS.
- Suite complète finale : **133 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures natives : `apercu_partenariats.png`, `apercu_partenariats_1360.png`
  dans `data/captures` et `Documents/Projet par défaut/apercu_ui`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IV - Messagerie lissée : boîte webmail plus claire et agréable (27/12/2026)

### 1) RAIL DES DOSSIERS ALLÉGÉ
- Compte du club (avatar, nom, adresse, pastille non-lus) conservé ; l'encart
  `MailStats` redondant est supprimé au profit d'un résumé discret sans
  bordure (NON LUS / À TRAITER / DOSSIERS).
- Boutons de dossiers plus fins (31 px), pastilles de compteur sans bordure,
  sections « COURRIER » / « DOSSIERS » adoucies ; bas du rail séparé par un
  filet fin avec « HISTORIQUE » et « PURGER LA BOÎTE » en actions plates.
- Largeur du rail ramenée à 224 px ; bascule rail ↔ sélecteur de dossier
  à 1240 px.

### 2) LISTE DES MESSAGES AÉRÉE
- Lignes de 74 px dessinées en cartes arrondies uniques : plus de barre
  latérale bleue ni de séparateur lourd ; non-lus sur fond légèrement plus
  clair et texte plus contrasté ; indicateur de ton (or/bleu/violet/rouge/
  vert) réduit à un point de 5 px près de la date.
- Avatar 30 px adouci, expéditeur 8,2 pt, objet 8,3 pt, aperçu 7,1 pt ;
  défilement fluide au pixel près (`ScrollPerPixel`) et survol actif.
- En-tête de liste : titre + compteur empilés sur deux lignes (fini la
  troncature en 1360 px), « TOUT LU » discret, recherche avec icône intégrée
  et placeholder court « Rechercher… », tri à largeur fixe 146 px.
- En mode étroit (< 1240 px) : « TOUT LU » passe dans le menu ⋯
  (« Tout marquer comme lu », « Historique », « Purger la boîte ») ; le
  sélecteur de dossier et le menu ne se chevauchent plus.

### 3) LECTURE ÉPURÉE
- Suppression de la barre colorée de 4 px, des adresses répétées et du double
  pied de page : en-tête expéditeur (nom + adresse) avec date à droite, titre
  14,5 pt, ligne meta (type • échéance • pastille de statut), faits groupés
  dans un panneau doux, corps 10,2 pt interligne 1,72, pied unique
  « Envoyé à ».
- Pastilles de statut adoucies (mêmes libellés : À TRAITER, ACCEPTÉ, SIGNÉ
  AILLEURS, REFUSÉ, DOSSIER CLOS, CONTRE-OFFRE, CONFIDENTIEL, RAPPORT
  MENSUEL, EN ATTENTE, LU).
- États vides apaisés (« Sélectionne un message », « Aucun message ici ») ;
  changer de dossier ou chercher sans résultat efface aussi les boutons
  d'action du message précédent.
- La sélection et la position de défilement de la liste sont conservées après
  lecture et « marquer non lu » (`_mail_preserve_scroll`).
- Répartition liste/lecture recalculée par `_fit_mail_layout` : en 1000×720,
  liste 255 px et lecture 352 px (marge de document réduite à 15 px).

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_messaging_smooth.py` : structure allégée (74 px,
  scroll pixel, rail 224 px, sans encart redondant), 1600×900 et 1360×900
  sans chevauchement ni titre tronqué, HTML de lecture épuré, conservation du
  défilement et de la sélection, filtre sans sélection, 1000×720, menu
  étroit, captures `tests/captures/messaging_smooth_1600.png` et
  `messaging_smooth_1000.png`.
- Suites existantes `test_messaging_ui.py`, `test_messaging_audit.py`,
  `test_message_badges.py`, `test_messagerie.py`, `test_scouting_digest.py`
  PASS. Suite complète finale : **133 suites PASS, 0 FAIL**,
  `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures natives régénérées : `apercu_messagerie.png`,
  `apercu_messagerie_dossier.png`, `apercu_messagerie_1360.png`,
  `apercu_messagerie_1000.png` dans `data/captures` et
  `Documents/Projet par défaut/apercu_ui`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IW - Effectif modernisé : lisible, fluide et personnalisable (27/12/2026)

### 1) SYNTHÈSE ET RÔLES
- Les 7 indicateurs (aptes, infirmerie, niveau moyen, masse salariale,
  valeur totale, âge moyen, contrats ≤ 1 an) sont réunis dans un seul bandeau
  `SquadSummaryBar` : 7 colonnes sur grand écran, 4 colonnes × 2 lignes sous
  1000 px, séparateurs fins et valeurs plus lisibles.
- Les 5 pastilles de rôle (`ClickableRoleChip`) sont cliquables : un clic
  filtre l'effectif sur le poste (pastille mise en évidence), un second clic
  revient à tout l'effectif ; le filtre « poste » reste synchronisé. Une barre
  de répartition proportionnelle à 5 segments colorés complète la ligne.
- Le bandeau de synthèse, la fiche express et le tri des cartes sont
  affichables/masquables depuis la personnalisation.

### 2) TABLEAU ALLÉGÉ ET LISIBLE
- Les 22 colonnes sont conservées, avec en-têtes 7,2 pt dotés d'infobulles
  explicatives et un padding réduit ; lignes de 46 px (confort) ou 36 px
  (compact), défilement au pixel (`ScrollPerPixel`).
- NIV et POT passent des petites étoiles aux chiffres /20 colorés (15+ en
  gras), avec le détail en infobulle.
- Largeurs de base calibrées pour tenir en 1360×900 sans défilement
  horizontal (ÉTAT 80 px, JOUEUR 112 px, POSTE 78 px, J/S 48 px…) ; l'espace
  excédentaire (1600+) est redistribué en priorité à JOUEUR (plafonné à
  320 px) puis aux colonnes clés (POSTE, MORAL, CONTRAT, SALAIRE, VALEUR,
  NOTE, J/S). Une base de largeurs `_roster_base_widths` sépare les largeurs
  choisies par l'utilisateur des extras d'affichage : le redimensionnement de
  fenêtre reste propre et la largeur personnalisée d'une colonne est gardée.
- Titre de panneau adaptatif (« JOUEURS » sous 1180 px, « JOUEURS SOUS
  CONTRAT » au-delà) pour ne rien tronquer en 1000 px.
- Recherche temporisée (110 ms, `QTimer`) au lieu de relancer tout le
  rafraîchissement à chaque frappe.

### 3) VUE CARTES
- Bascule TABLEAU / CARTES dans l'en-tête du panneau ; grille responsive
  `QGridLayout` recalculée au redimensionnement (4 colonnes en 1600, 2 en
  1000), sans débordement horizontal.
- Chaque carte `RosterPlayerCard` affiche : liseré coloré par poste, avatar,
  nom, poste/âge/nationalité, numéro, pastille de statut (OK, FATIGUÉ,
  MARCHÉ, BLESSÉ, SUSPENDU), niveau/potentiel/note de saison en chiffres
  colorés, contrat/salaire/valeur et barres fines forme/moral. Clic = fiche
  express, double-clic = fiche complète.
- Tri des cartes : Poste, Note ▼, Nom A→Z, Âge ▲, Contrat ▲, Salaire ▼,
  Forme ▼.

### 4) PERSONNALISATION MÉMORISÉE
- Bouton PERSONNALISER : dialogue avec Affichage (Tableau détaillé / Cartes
  joueurs), Densité (Confort / Compact), Options (Fiche express, Bandeau de
  synthèse), Tri des cartes, et boutons COLONNES…, RÉINITIALISER, ANNULER,
  APPLIQUER.
- Préférences enregistrées dans `roster_columns.json` à côté de l'ordre et de
  la visibilité des colonnes (`view`, `density`, `express`, `summary`,
  `cards_sort`) ; les anciens fichiers restent compatibles. La base des
  largeurs reste dans `meta.roster_column_widths`.
- Fiche express en 3 lignes lisibles (poste/âge/nationalité, état + forme +
  moral, contrat + salaire + prêt éventuel), panneau 128-154 px, barres
  d'attributs 13 px.

### 5) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_roster_ux.py` : synthèse, rôles cliquables,
  tableau 1600/1360 sans débordement, NIV/POT numériques, infobulles, vue
  cartes (sélection, double-clic, tris), recherche temporisée,
  densité/options, dialogue + réinitialisation, persistance au rechargement,
  1000×720 (2 colonnes sans débordement), captures
  `tests/captures/roster_table_1600.png`, `roster_cards_1600.png`,
  `roster_cards_1000.png`.
- Ajustements liés : messagerie — nom et adresse du compte tronqués
  proprement selon la largeur réelle du rail (`_fit_mail_identity`) ;
  tactiques — marges du banc ajustées pour que la liste garde ≥ 380 px en
  1360 et un banc large en 1920.
- Suites existantes Effectif / interface / tactiques PASS. Suite complète
  finale : **133 suites PASS, 0 FAIL**, `RESULT : ALL OK`.
- `data/error.log` : **0 octet**.
- Captures natives : `apercu_effectif.png`, `apercu_effectif_cartes.png`,
  `apercu_effectif_1360.png`, `apercu_effectif_1000.png`,
  `apercu_effectif_personnaliser.png` dans `data/captures` et
  `Documents/Projet par défaut/apercu_ui`.
- Aucun `.exe` reconstruit, aucune sauvegarde utilisateur modifiée.

## Annexe IX - Rapport de test 9 carrières × 10 saisons enrichi : transferts, centre de formation, staff, chantiers (27/12/2026)

### 1) EXTRACTION DES STATISTIQUES APPROFONDIES (rapports_tests/extract_deep_stats.py)
- Nouveau script d'extraction lancé après les 9 simulations : lit chaque
  sauvegarde finale (`sauvegardes/*_10saisons.db`) et les snapshots JSON, puis
  écrit `donnees/<scenario>_deep.json`.
- **Transferts** : arrivées payantes / académie / libres / appoint / prêts,
  départs (ventes, fins de contrat, retraites), dépenses, revenus,
  remboursements de transferts annulés, net (`ventes + remboursements −
  dépenses`), frais moyen, âge et potentiel moyen des recrues payées, plus
  gros mouvement par saison et par carrière. Les écritures `finance_tx`
  (`Transfert entrant …`, `Vente …`, `Remboursement …`) sont rattachées aux
  lignes d'historique du club en privilégiant la saison d'arrivée (gère les
  homonymes et les paiements décalés) ; les dépenses non rattachables restent
  tracées en événement orphelin pour ne rien perdre. Les joueurs arrivés par
  promotion académique sont marqués `is_academy_product`.
- **Centre de formation** : promotions (`player_history` kind `formation`,
  détail `Formation — <archétype>, <profil>, promotion N`), archétype, profil
  (précoce / affirmé / tardif), âge, potentiel, niveau initial (archive
  d'attributs) → pic → fin S10, progression, matchs / buts / note moyenne au
  club, statut au club ou vente. La colonne « passes » héritée de l'archive
  (`player_season_archive.assists`) correspond en réalité aux passes réussies
  pour les joueurs du club managé (voir §6 « Point de vigilance ») : elle est
  libellée « Passes réussies » dans le rapport. Investissements : ouverture
  250 000 €, moyens renforcés 50 000 €/saison (lignes `finance_tx`
  `Moyens renforcés du centre de formation` ou, pour les saves antérieures au
  correctif, news « Investissement de 50 000 € engagé »), chantiers
  `facility_project` `youth_level`, autres frais `Formation`.
- **Staff** : ledger `finance_tx` catégorie `Staff` (embauches, amélioration
  scouting niveau 2 à 5), salaires mensuels (`Salaire` / « Salaires du staff ·
  mois … »), rôles actifs et niveau de scouting par saison (snapshots), part
  des dépenses, placements du comptable (`Placement`).
- **Chantiers** : ledger `facility_project` (installation, niveau cible,
  coût, durée, dates, statut) et agrégats par installation.
- Contrôle de réconciliation : sur les 9 sauvegardes, dépenses transferts =
  somme `finance_tx` « Transfert entrant », salaires staff = `finance_tx`
  « Salaires du staff », chantiers + ouverture académie = `finance_tx`
  `Infrastructure` — 0 écart.

### 2) RAPPORT ENRICHI (build_report.py, build_readme.py)
- Classeur Excel : **25 feuilles**. Nouvelles feuilles :
  `Transferts_analyse` (90 lignes), `Transferts_flux` (ledger 1 000+
  écritures), `Academie_saisons` (90 lignes), `Academie_promotions`
  (88 jeunes promus), `Staff_saisons` (90 lignes), `Staff_evenements`
  (81 événements), `Chantiers` (139 projets), `Synthese_plus` (37 colonnes de
  KPIs approfondis), `Strategies_plus` (moyennes par stratégie et par palier),
  `Graphiques_Plus` (6 courbes Excel) et `Graphiques_Plus_Synthese`
  (3 histogrammes).
- PDF : **16 pages** avec 4 nouvelles pages dédiées :
  - « Transferts : volumes, dépenses et rentabilité » (tableau des 9
    carrières, transferts cumulés par stratégie, dépenses par saison,
    synthèse et lecture) puis « Transferts : plus gros mouvements et lecture
    par stratégie » (net par saison, tableau par stratégie, top 8 des
    arrivées payantes) ;
  - « Centre de formation : promotions, investissements et produits » (note,
    investissement, promotions, produits dans l'effectif, lecture) puis
    « Centre de formation : lecture et profils des promus » (top 20 des
    promus, répartition par archétype) ;
  - « Staff et infrastructures : embauches, compétences et chantiers »
    (tableau, coût total staff, masse salariale, lecture) puis page
    chronologies (investissements par installation, chronologie des
    embauches/améliorations par carrière, chantiers par carrière).
- Page de garde : 2ᵉ rangée de 5 KPI approfondis (dépenses transferts,
  promotions académie, investissement académie, événements staff, chantiers
  d'infrastructures) ; sommaire et page méthodologie mis à jour (source des
  stats approfondies, 3 correctifs).

### 3) CORRECTIFS MOTEUR ET RE-RUN
- `_notify_job_offers` : lecture de la date via la connexion SQLite en cours
  pendant la transaction de transition de saison (plus de 2ᵉ connexion →
  risque `database is locked` supprimé).
- `hire_scout_staff` : niveau de scouting relu depuis `meta.scout_level` et
  resynchronisé en mémoire (`self.scout_level = next_level`) — fini le
  rachat répété du niveau 1 facturé 18 000 € à chaque clic.
- `invest_academy` : la branche « moyens renforcés 50 000 € » crée désormais
  l'écriture `Formation` « Moyens renforcés du centre de formation » dans
  `finance_tx` (corrige aussi l'accent du libellé).
- Les 9 carrières ont été relancées après ces correctifs (tirage aléatoire
  fixé par scénario) : **90 saisons, 1 888 matchs du club testé, 48 600
  matchs de championnat, 5,14 buts/match, 0 erreur, 0 incohérence de
  classement, 0 trésorerie négative, 0 gel de transferts**.

### 4) RÉSULTATS CLÉS (9 carrières, 10 saisons)
- **Transferts** : 248 transferts payants sur 558 arrivées recensées pour
  31 179 500 € (frais moyen 125 724 €) ; 221 signatures libres/appoint
  (toutes des recrutements d'appoint d'urgence après fins de contrat) ; aucune
  vente payante (départs en fin de contrat/libre) ; plus gros transfert :
  Cristian Stoica (669 500 €, Gros club • Stars, S9). Stars concentre
  19,36 M€ de dépenses, Équilibre 9,25 M€, Formation 2,57 M€.
- **Centre de formation** : 24 559 000 € investis (ouverture, 50 000 €/saison,
  chantiers `youth_level`), 88 promus, 55 produits académie encore présents
  en fin de saison 10 (6 633 matchs, 179 buts) ; meilleur espoir Jules
  Roussel (18,0/20, niveau 15 → 16), plus forte progression Kevin Schulz
  (+7,0 niveaux). Notes finales moyennes : Formation 96/100, Équilibre 83/100,
  Stars 0/100 (académie jamais ouverte).
- **Staff** : 81 événements (45 embauches, 36 améliorations scouting) pour
  12 415 450 € (2 820 600 € d'embauches/améliorations + 9 594 850 € de
  salaires mensuels) ; 757 250 € de placements du comptable. Les 3 stratégies
  recrutent le même socle (préparateur physique, recruteur, kiné, comptable,
  architecte) et montent le scouting au niveau 5.
- **Chantiers** : 139 projets réalisés pour 108 251 000 € (salle
  24 648 000 €, centre de formation 20 309 000 €, éclairage 16 209 000 €,
  parking 15 810 000 €, pôle médical 15 794 000 €, marketing 15 481 000 €).

### 5) VÉRIFICATIONS ET LIVRAISON
- `python rapports_tests\extract_deep_stats.py` → `RESULT: ALL OK` ;
  réconciliation comptable des 9 sauvegardes sans écart.
- `python rapports_tests\build_report.py` + `build_readme.py` → XLSX 25
  feuilles (1 060 Ko), PDF 16 pages (169 Ko), `rapports_tests/README.md`.
- `python rapports_tests\verify_saves.py` → intégrité SQLite, saison 11,
  archives 1-10, chargement réel dans l'application des 9 sauvegardes
  (Effectif 12 à 15 joueurs) → `RESULT: ALL OK` ; copies mises à jour dans
  `data/saves/Test10Saisons_*.db`.
- Tests ciblés académie / finances / scouting après correctifs :
  `test_academy_pipeline.py`, `test_academy_realism.py`,
  `test_academy_facility.py`, `test_academy_options.py`,
  `test_academy_project.py`, `test_finance_exploitation.py`,
  `test_scouting_digest.py`, `test_new_features.py`, `test_job_offers.py`,
  `global_smoke.py` → PASS.
- `data/error.log` : **0 octet** ; `data/active_save.txt` et les sauvegardes
  utilisateur inchangés ; aucun `.exe` reconstruit.

### 6) POINT DE VIGILANCE — « PASSES DÉCISIVES » DES JOUEURS DU CLUB MANAGÉ
- Constat lors de l'extraction : dans l'archive d'une saison, un défenseur
  peut afficher 123 « passes déc. » en 19 matchs. Vérification dans le code :
  en match live, `s["player_passes"]` compte **toutes les passes réussies**
  (incrément à chaque passe complétée) et c'est ce compteur qui est écrit
  dans `player_match_log.assists`, additionné à `player.season_assists` puis
  archivé dans `player_season_archive.assists` (et utilisé comme « passes »
  dans le calcul de note du match). Les matchs simulés par
  `match_engine.simulate_other_fixtures` utilisent au contraire un vrai
  compteur `assists_by_player`.
- Conséquence : pour les joueurs du club managé, la statistique « passes
  déc. » de l'interface et des archives est en réalité le nombre de passes
  réussies (les joueurs IA ont de vrais assists). Les colonnes concernées du
  rapport sont renommées « Passes réussies » (pas de chiffre trompeur sur les
  passes décisives) ; les pages PDF n'affichent pas cette statistique.
- Correction non incluse dans ce lot (elle demande de tracer les vrais
  passes décisives dans le moteur live — dernier passeur avant le but — et
  d'ajuster le calcul de note et les tests de match) : à planifier comme
  correctif moteur dédié.

## Annexe IY - Moteur de match 3D très fluide, façon Football Manager (27/12/2026)

### 1) CONSTAT DE DÉPART
- Le rendu 3D reconstruisait toute la géométrie dynamique en Python à chaque
  frame (~17 600 sommets joueurs + ~1 350 transparents, ~14 ms de
  construction + conversion sur la machine de test), réallouait les VBO à
  chaque frame, et lisait les positions du modèle à son dernier pas de
  simulation : rendu correct mais potentiellement saccadé quand les horloges
  du modèle (16 ms) et de la vue (16 ms) ne tombaient pas en phase.
- Objectif : un rendu **très fluide** inspiré des retransmissions
  « Football Manager » (caméra souple qui suit l'action), sans jamais
  modifier `match_state` ni casser les tests existants (seuils de sommets,
  format 40 octets/sommet, littéraux du pipeline de super-échantillonnage,
  repli 2D, portail 3D 1×/2× + moments clés + buts).

### 2) INTERPOLATION TEMPORELLE (match_pitch2d.py, lecture seule)
- `_capture_rx_prev(now, dt)` est appelé au début de chaque `_step` : il
  mémorise position de chaque entité et position/hauteur du ballon **avant**
  le pas ; `_rx_t1` est posé à la fin du pas. La chaîne est continue (le
  `t1` d'un pas devient le `t0` du suivant).
- `sample_entity(ent, now)` / `sample_ball(now)` : interpolation linéaire
  entre l'état précédent et l'état courant à l'instant de rendu demandé ;
  après `t1`, extrapolation à la vitesse courante **bornée à 30 ms** ;
  garde anti-téléportation (saut > 0,30 unité joueur / > 0,45 ballon ⇒
  position courante, ex. remise au rond central) ; fenêtre de validité
  ≤ 0,12 s sinon position courante.
- `note_state` et `reset_teams` réinitialisent l'instantané (nouvelle photo
  moteur / nouvelle rencontre) : aucun glissement parasite entre deux
  ticks moteur.
- Timers modèle et vue 3D en `PreciseTimer` : frames régulières sans dérive.
- `Pitch3DView._snapshot_poses(now)` + `entity_world_pos(ent)` : la frame 3D
  et le HUD (numéros projetés de `Pitch3DOverlay`) utilisent la même pose
  échantillonnée.

### 3) CAMÉRA « TÉLÉVISION » (match_pitch3d.py, `_update_camera`)
- Point d'intérêt : ballon (68 %) pondéré avec l'acteur de l'action, le
  receveur suivi (`_follow_ent`) ou le porteur (32 %), plus une
  anticipation bornée le long de la vitesse du ballon.
- Tension d'action : proximité d'une cage, frappe/plongeon en cours
  (+0,30) ou flash de but (1,0) → l'œil descend légèrement et le FOV se
  resserre (zoom dynamique), puis revient au cadrage calme.
- Amortissement exponentiel indépendant du framerate, constantes séparées
  pour l'œil / la cible / le FOV selon la caméra (tactique, bord, but) ;
  flottement organique léger (sinus combinés) et micro-secousse amortie
  dans les 0,65 s suivant un but. La caméra converge toujours
  progressivement : jamais de saut entre deux vues.

### 4) QUALITÉ ADAPTATIVE ET UPLOAD EFFICACE
- `_MeshBuilder.detail` (défaut 1,0 = finesse maximale) : à détail réduit,
  segments des sphères/membres/disques/anneaux et effectifs d'ambiance
  (éclairs photo, confettis) sont allégés. Mesuré : 17 604 sommets à 1,0 →
  12 582 à 0,80 → 10 176 à 0,62 (construction + conversion ~13,8 ms →
  ~10,0 ms → ~8,3 ms par frame sur la machine de test), format 40 octets
  et normales lissées inchangées.
- `Pitch3DView._adapt_quality(ms)` : moyenne glissante du coût CPU par
  frame ; > 15,5 ms pendant ~30 frames ⇒ palier −1 (max 2 : détail
  0,80/0,62 et facteur de super-échantillonnage ×0,82/×0,62) ; < 8,5 ms
  pendant ~240 frames ⇒ palier +1. Une marche à la fois : aucune
  oscillation sur une frame isolée.
- `_upload` réutilise l'espace GPU existant (`vbo.write`) quand le buffer
  suffit ; conversion finale des sommets en `array('f')` (plus rapide que
  `numpy.asarray` sur les listes Python, repli numpy conservé).
- Traînée de frappe : sillage directionnel semi-transparent derrière le
  ballon rapide (> 4,5 m/s monde), proportionné à la vitesse.

### 5) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_pitch3d_fluidity.py` (135 suites au total) :
  interpolation au milieu exact, extrapolation bornée à 30 ms, garde
  anti-téléportation, ballon interpolé ; poses injectées qui déplacent les
  sommets du maillage sans muter entités ni `match_state` ; décroissance
  des sommets avec le détail + traînée de frappe ; transitions de qualité
  0 → 1 → 2 sous charge puis remontée douce ; timers `PreciseTimer` ;
  caméra qui suit le ballon sans sauter et se resserre sous tension ;
  HUD aligné sur la pose interpolée.
- Suites pitch/3D existantes revérifiées : `test_pitch3d.py`,
  `test_pitch3d_quality.py`, `test_match_3d_gate.py`,
  `test_match_pitch2d.py`, `test_pitch_flow.py`, `test_motion_step.py`,
  `test_match_polish.py`, `test_visual_smoothness.py` → PASS.
- Suite complète : **135 suites PASS, 0 FAIL**, `RESULT : ALL OK` ;
  `data/error.log` **0 octet** ; `data/active_save.txt` et les sauvegardes
  utilisateur inchangés ; aucun `.exe` reconstruit ; aucune modification
  de `match_state` par le rendu.

## Annexe IZ - Interface sobre et immersive : raffinement des menus (27/12/2026)

### 1) INTENTION
- Garder l'identité « nuit » du jeu, mais en retirer l'effet néon :
  bordures trop nettes, dégradés contrastés, aplats de couleur active,
  menus contextuels Qt non stylés. Objectif : des menus sobres,
  chaleureux et immersifs, où la couleur sert d'accent et non de signal.

### 2) FEUILLE DE STYLE GLOBALE (`STYLE`, app.py)
- Panneaux (`Panel`, `KPI`, `PlayerSection`, `FixtureCard`,
  `MatchBanner`, `NegotiationPanel`, `LaunchPanel`, rubans) : bordures
  ramenées à des gris-bleu feutrés (#263646…#33455c), dégradés adoucis ;
  les deux teintes figées par `test_immersive_polish` (`HeroPanel`
  `#1b2d46`, `KPI` `#172331`) sont conservées.
- Boutons et champs : fond/bordure désaturés (#17212c / #2b3947), rayon
  unifié à 8 px, survols en #4a617c, focus clavier en bleu acier #7d9cc0
  (visible, jamais agressif) ; `Primary`/`ContinueMain` en #35465e.
- Navigation latérale : survol en voile blanc 3,5 %, page active en
  accent translucide (10 %, 16 % au survol) avec liseré gauche conservé ;
  sélection de liste/tableau dans la même famille feutrée.
- Onglets, barres de défilement, infobulles (arrondies, padding doux),
  jauges (vert #4aa37f) et titres de section (#9db8a9) dans la même
  gamme. Les thèmes Clair / Vert futsal / Noir & or continuent de
  transformer ces valeurs via `THEME_REPLACEMENTS` / `light_stylesheet`.

### 3) MENUS ET PASTILLES
- Nouveau bloc `QMenu` dans `STYLE` : panneau #131e2a arrondi (10 px),
  items rembourrés avec survol translucide bleu, séparateurs discrets,
  états désactivés lisibles — les menus contextuels partagent enfin le
  langage visuel des listes déroulantes personnalisées.
- Pastilles d'icônes de la sidebar : repos en #1c2939 bordé #2b3c52 ;
  page active désaturée par mélange à l'ardoise #5b6b82 (25 %, fonction
  `_refresh_nav_chips`) et dégradé raccourci (`darker(118)` au lieu de
  140). Barre de recherche : focus bleu acier au lieu du violet.
- Boutons CONTINUER / OUVRIR LE MATCH : survols assagis ; leurs couleurs
  de base (#2c815c, #1e4569) et l'assertion de `test_career_sidebar`
  sont inchangées.

### 4) VÉRIFICATIONS
- Captures hors écran 1600×900 avant/après (accueil, bureau, tactiques :
  bordures et pastilles visiblement plus calmes, aucune troncature).
- Suites ciblées PASS : `test_ui_responsive_polish.py`,
  `test_interface_polish.py`, `test_interface_immersion.py`,
  `test_immersive_polish.py`, `test_career_sidebar.py`,
  `test_ui_start_render.py`, `test_beta_clean.py`,
  `test_match_center_sober.py`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur et
  `data/active_save.txt` inchangés ; aucun `.exe` reconstruit.
  (La suite complète relancée pour l'Annexe IY couvrait le code avant ce
  lot d'interface ; les suites d'interface ci-dessus ont été relancées
  après coup sur le code final.)

## Annexe JA - Audit page par page : centrages, Direction sur une page, vues de salle (27/12/2026)

### 1) MÉTHODE
- Les 14 pages ont été capturées en 1600×900 avec Segoe UI chargée dans le
  banc de capture (`addApplicationFont` : Segoe UI complète + Emoji +
  Symbol — la plateforme offscreen n'expose aucune police, d'où les
  captures lisibles de l'Annexe IZ), plus les vues Infrastructure
  INTÉRIEUR / EXTÉRIEUR / VUE 3D et le match en vraie 3D (plateforme
  réelle invisible, comme `test_pitch3d.py`). Chaque image a été relue ;
  les défauts ci-dessous sont les seuls relevés — le reste des pages
  (Effectif, Tactiques, Transferts, Calendrier, Compétitions, Recherche,
  Staff) était déjà bien placé et n'a pas été touché.

### 2) DIRECTION SPORTIVE — UNE PAGE, MIEUX RANGÉE
- Rythme vertical resserré : jauges du climat (marges 4 px), chips de
  forme 19 px, KPI 42-46 px, marges des panneaux 3-5 px, rangées
  Prochain match / Actualités plafonnées à 122 px, rangée patrimoine à
  142 px, héros de page allégé (pictogramme 44 px, marges 6 px).
- « Joueurs en vue » fusionné en troisième colonne de la rangée
  Palmarès + Records (proportions 3/3/2) au lieu de sa propre rangée :
  une rangée entière en moins. Tuiles leaders empilées (62 px), titres
  Records en `ElidedLabel` une ligne (fini les retours à la ligne
  disgracieux en tiers de largeur), objectifs du board centrés.
- Résultat vérifié par captures : tout tient sans défilement en
  1600×900 **et** en 1360×768 (auparavant la rangée du bas était coupée
  dès 768p).

### 3) INFRASTRUCTURE — INTÉRIEUR, EXTÉRIEUR, 3D
- Intérieur (`FacilityArenaView`) : échelle du bol relevée
  (0,82 + 0,022 × (niveau−1), plafond 0,96 ; réserve verticale 87 % au
  lieu de 82 %) — la salle occupe ~20 % de surface en plus et remplit le
  cadre ; titre du club, légende des tribunes et pied de plan restent
  centrés sur la même ligne de visée.
- Les trois vues passent en hauteur maximale 640 px (au lieu de 520) :
  l'extérieur 2.5D et la vue 3D remplissent la scène au lieu de flotter
  dans un cadre trop court. Boutons segmentés centrés (`text-align:center`),
  libellé de chantier sur une ligne aligné à droite (340 px, fini le
  retour « AUCUN / CHANTIER »), légende « Recette match estimée »
  centrée sous la scène, rail latéral rééquilibré (vide réparti entre
  travaux et services, lignes de service aérées).

### 4) MATCH 3D
- Caméra tactique reculée (œil −30,2 m / 25,9 m au lieu de −28,4 / 24,6) :
  le terrain entier, ses buts et les dégagements tiennent dans le cadre
  avec marge, sans toucher aux autres caméras ni à la fluidité.

### 5) CORRECTIONS PONCTUELLES PAGE PAR PAGE
- Centre de formation : l'en-tête affichait encore le texte figé
  « 1 À 3 JEUNES • CONTRAT 5 ANS » ; il est désormais dynamique
  (constantes d'équilibrage : 2 à 5 jeunes, contrat 8 ans), aligné sur
  le campus et les tests.
- Messagerie : le bloc d'attente « Sélectionne un message » collait au
  haut du panneau. Mesure sur banc Qt : padding/margin/table HTML sont
  ignorés par le moteur de texte, seuls des `<br/>` répétés décalent —
  le placeholder est donc généré avec un nombre de `<br/>` calculé sur
  la hauteur réelle du panneau, recalculé en différé (60 ms) après
  stabilisation de la géométrie. Centrage vertical effectif sur capture.
- Entraînement : le bouton RECRUTER était illisible (padding 8 px dans
  26 px de hauteur, texte écrasé) ; largeur minimale 106 px, hauteur
  30-32 px, padding 4 px, texte centré.
- Finances : les en-têtes verticaux des deux tableaux laissaient une
  barre noire parasite à gauche ; masqués (`verticalHeader().setVisible(False)`).

### 6) VÉRIFICATIONS ET LIVRAISON
- Captures finales relues : `data/captures/apercu_direction_sobre.png`
  (+ 1360×768), `apercu_infra_interieur_sobre.png`,
  `apercu_infra_exterieur_sobre.png`, `apercu_infra_vue3d_sobre.png`,
  `apercu_match3d_sobre.png`, `apercu_formation_sobre.png`,
  `apercu_entrainement_sobre.png`, `apercu_finances_sobre.png`,
  `apercu_messagerie_sobre.png`.
- Suites relancées sur le code final → PASS : `test_ui_responsive_polish`,
  `test_dashboard_audit`, `test_dashboard_honours`, `test_dashboard_fit`,
  `test_facility_arena_repair`, `test_facility_gestion_fit`,
  `test_facility_new_buildings`, `test_academy_balance`,
  `test_academy_options`, `test_messagerie`, `test_messaging_smooth`,
  `test_training_ui`, `test_training_visuals`, `test_pitch3d`,
  `test_pitch3d_quality`, `test_pitch3d_fluidity`, `test_interface_polish`,
  `test_interface_immersion`, `test_immersive_polish`,
  `test_match_center_sober`, `test_beta_clean`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur et
  `data/active_save.txt` inchangés ; aucun `.exe` reconstruit.

## Annexe JB - Staff : réelle plus-value et rééquilibrage prix/effets (27/12/2026)

### 1) AUDIT (avant rééquilibrage)
- Les 8 postes avaient bien des effets branchés (vérifiés dans le code,
  pas seulement annoncés) : recruteur (missions/slots/auto-supervision),
  kiné (protocole payé), préparateur (×1,10→1,50 progression, 0,85 sans
  lui), comptable (remise paie 4→12 % + placements 0,15 %/niv. cap
  12 000 €), directeur sportif (+2 connaissance/niveau le lundi),
  adjoint (+1 forme/niveau/jour), marketing (+1 à +3 réputation/lundi),
  architecte (−1,5 %/−3 % par niveau, places 1+niveau).
- Mais le rapport prix/valeur était inégal : directeur sportif le plus
  cher (3 500 €/mois) pour +4 points de connaissance/semaine au total ;
  comptable perdant sous ~1,5 M€ de trésorerie (placement 0,15 % <
  salaire 2 200 €) ; kiné niveau 1 : 1 jour soigné pour 2 100 € de
  protocole à 64 % de réussite ; marketing +52 réputation/an au mieux.
  Et surtout : **prix plats identiques de la L1 à la L6**, contrairement
  à l'académie et aux structures déjà dégressives.

### 2) PRIX DÉGRESSIFS PAR DIVISION
- Nouvelle échelle `STAFF_DIVISION_SCALE` : 1,00 / 0,92 / 0,84 / 0,76 /
  0,68 / 0,60 (L1→L6), appliquée aux embauches (générique, recruteur et
  ses montées de niveau, kiné, préparateur, architecte), aux formations
  (`_staff_formation_cost`) et aux salaires mensuels
  (`staff_effective_salary`). Arrondis : 500 € (frais), 50 € (salaires).
- `wage_budget._staff_salary` appliquait sa propre formule sans échelle :
  alignée via `host._staff_division_scale(conn)` pour que plafond salarial
  et paie réelle restent cohérents (le test d'audit paie complète le prouve).
- Libellés de la page Staff mis à jour (embauche/salaire affichés = prix
  réels dégressifs ; messages d'embauche dynamiques au lieu de « 30 000 € » figés).

### 3) EFFETS RELEVÉS (chaque poste doit rendre son prix)
- Comptable : placements 0,22 %/niveau (cap 15 000 €), remise paie
  −5 % → −13 % (app + `wage_budget` synchronisés). À 500 k€ de solde,
  placements niv.1 (1 100 €) + remise couvrent le salaire dégressif.
- Directeur sportif : +4 points de connaissance (+2/niveau) sur
  2×niveau cibles chaque lundi (niv.1 : +6 × 2 cibles, niv.5 : +14 × 10).
- Marketing : +1/+2/+3/+3/+4 réputation le lundi (`min(4, 1+(2×niv)//3)`).
- Adjoint : +2 formes/jour au niv.1, +1 par niveau (max +6).
- Kiné : soin −(niv//2 + 1) jours (1/2/2/3/3), réussite 70 % +4 %/niv.
  médical +3 %/niv. kiné (cap 97 %), protocole 2 100 € → 1 000 €
  (−250 €/niveau). Niveau 1 inchangé (1 j, 2 100 €) : seuls les étages
  gagnent — la formation devient un vrai investissement.
- Architecte : devis −2 %/niveau (cap −10 %), délais −4 %/niveau (cap −20 %).
- Recruteur : auto-supervision en max(1, 3−niv) jours (2 j au niv.1).
- Préparateur : inchangé (déjà au prix : ×1,10→1,50, pénalité 0,85 sans lui).
- Délégations (causerie, mercato, billetterie…) inchangées : elles
  débloquent déjà une vraie valeur d'usage par poste.

### 4) VÉRIFICATIONS
- `tests/test_staff_audit.py` mis à jour aux nouvelles valeurs (prix L2 :
  embauches 20 000/27 500/29 500 €, salaire comptable 2 000 €, paie
  1 900 €) + nouvelle section 10 : échelle division, placement 0,22 %,
  architecte niv.3 (−6 %/−12 %), marketing niv.5 (+4), adjoint niv.5
  (+6/j), kiné niv.4 (−3 j, protocole 1 350 €, forme +9). → PASS.
- Suites voisines PASS : `test_staff_ui`, `test_wage_budget`,
  `test_daily_loop`, `test_finance_exploitation`.
- Capture relue : `data/captures/apercu_staff_sobre.png` (tarifs et effets
  affichés = valeurs réelles dégressives). `data/error.log` : 0 octet ;
  sauvegardes utilisateur inchangées ; aucun `.exe` reconstruit.

## Annexe JC - Entraînement : intensités cohérentes, constantes partagées, aperçu transparent (27/12/2026)

### 1) AUDIT (œil neuf sur les 3 onglets)
- Le moteur était riche (qualité aléatoire cadrée par centre/médical,
  facteur préparateur et facteur académie U18, focus collectif ×1,45,
  focus individuel ×2,2, risque de blessure par séance, inactivité
  sanctionnée) et les présélections (`match`/`development`/`recovery`/
  `intense`) sont cohérentes avec le calendrier des matchs.
- Mais les intensités n'avaient pas de profil propre : **Légère et
  Normale coûtaient la même fatigue (−1)** alors que Légère progresse
  ×0,80 — un choix perdant sans contrepartie ; Intense ne donnait que
  ×1,25 de progression pour ×3 de fatigue et ×2,5 de risque.
- Les constantes (fatigue, risques, poids de charge, plans d'ateliers)
  étaient recopiées à la main dans le moteur, l'aperçu du jour, le KPI
  de charge et les estimations : terrain fertile pour les divergences.
- Boutons FICHE des onglets Individuel/Progression écrasés (padding
  TileButton de 8 px dans 24 px de hauteur, 56 px de large) : texte
  illisible, comme le RECRUTER corrigé à l'Annexe JA.

### 2) CONSTANTES PARTAGÉES + PROFILS D'INTENSITÉ
- Nouvelles constantes module utilisées par `apply_training_schedule`,
  `_training_update_day_preview`, `_update_training_load_ui` et le calcul
  de charge hebdomadaire : `TRAINING_FATIGUE` {0, 1, 3},
  `TRAINING_RISK_BASE` {0,2 %, 0,6 %, 1,5 %}, `TRAINING_LOAD_POINTS`
  {1, 2, 3}, `TRAINING_PLANS` (les 5 ateliers et leurs attributs/poids).
- `training_effective_intensity(intensité, réglage global)` : l'intensité
  réellement appliquée (séance ±1 cran selon le réglage global), utilisée
  par l'aperçu pour ne plus vendre une intensité différente de l'exécution.
- Nouveaux profils : **Légère** fatigue 0, progression ×0,85, risque
  0,2 % (jour d'entretien réel) ; **Normale** inchangée (×1,00, −1) ;
  **Intense** ×1,35 (au lieu de ×1,25), fatigue −3, risque 1,5 %.
  Le bandeau de charge visuel suit la même échelle (0,38/0,68/1,0).

### 3) APERÇU DU JOUR + KPI CODED COULEUR
- L'aperçu de l'éditeur affiche désormais : atelier et intensité
  **effective**, attributs travaillés, mention « focus collectif +45 % »
  quand il s'applique, qualité attendue du centre, fatigue, risque par
  joueur, charge ajoutée et niveau du centre — soit exactement les
  paramètres que le moteur utilisera. Repos/Récupération gardent leurs
  textes dédiés (+12 forme / +8 + soin).
- Le KPI « Charge de la semaine » est codé couleur selon la zone
  conseillée 11–16/20 (doré sous 11, vert dedans, rouge au-delà).

### 4) VÉRIFICATIONS
- Nouvelle suite `tests/test_training_balance.py` (136 suites au total) :
  constantes et ratios de progression (×0,85/×1,35), intensité effective,
  aperçu (attributs, fatigue, charge, centre) avec et sans décalage
  global, boutons FICHE ≥ 28 px, KPI rouge à 17/20 et doré à 0/20. → PASS.
- Suites voisines PASS : `test_training_visuals`, `test_training_ui`,
  `test_staff_audit`, `test_academy_development`.
- Captures relues et mises à jour : `apercu_entrainement_sobre.png`,
  `apercu_entrainement_individuel_sobre.png`,
  `apercu_entrainement_progression_sobre.png`. `data/error.log` : 0 octet ;
  sauvegardes utilisateur inchangées ; aucun `.exe` reconstruit.

## Annexe JD - Centre de match : cohérence 2D/3D/Texte, pilotage et stats en direct (27/12/2026)

### 1) AUDIT EN MATCH RÉEL
- La page a été capturée **en plein match** (04:40 simulées, but inclus)
  dans les trois modes, avec la vraie police. Le moteur commun
  (`Pitch2DWidget` modèle + vues 2D/3D/Texte) garantit déjà la cohérence
  des positions et des événements ; les défauts relevés étaient côté page :
- **Double annonce de but** : l'encadré « BUT ! » de la page (centré sur
  la page entière) se superposait au popup du terrain ET masquait la
  rangée coach (APPLIQUER/REMPLACER illisibles au moment du but).
- **Barre de possession jamais affichée** : `PossessionBar` était créée,
  colorée aux clubs des deux équipes et mise à jour à chaque tick…
  mais jamais ajoutée à un layout (`setVisible(False)` sans `addWidget`).
- **Rangée coach cryptique** : bouton « OK » de 48 px, REMPLACER serré,
  statut coach renvoyé à la ligne (« ROTATION : / COLIN »).
- **Caméra tactique trop reculée en jeu réel** (recul de l'Annexe JA
  pensé pour l'avant-match) : joueurs minuscules dès que l'action se
  concentre au centre.

### 2) CORRECTIONS
- **Annonce de but unique** : `_tick_goal_celebration` ne montre
  l'encadré de page que si le panneau terrain est masqué (mode Texte) ;
  en 2D/3D, le popup du terrain (ondes au point de but en 2D, HUD +
  confettis en 3D) annonce seul, sur l'action. Le minuteur et le
  clignotement de l'encadré restent inchangés pour le mode Texte.
- **Possession visible** : `poss_bar` ajoutée en tête du bloc
  Statistiques du rail droit (aux couleurs des clubs, 14 px de haut pour
  un pourcentage lisible), au-dessus des barres comparées
  Tirs/Tirs cadrés/Passes/Interceptions et des tuiles
  Corners/Possession/Fautes/Cartons déjà présentes.
- **Rangée coach** : « OK » → « APPLIQUER » (92 px mini), REMPLACER
  élargi (128 px), combo resserré (224 px), statut coach sur une ligne
  (360 px). Le plan tactique live reste aligné à droite.
- **Caméra tactique** : œil recalibré (−29,0 m / 25,2 m) entre le cadrage
  avant-match et le plein jeu — terrain entier visible avec marge,
  joueurs et badges lisibles pendant l'action.

### 3) VÉRIFICATIONS
- Captures live relues (2D avec but à 04:40 : un seul popup sur le
  terrain, rangée coach entièrement visible, barre de possession
  43–57 % ; 3D : même but annoncé sur l'action, terrain cadré ;
  Texte : encadré page + fil + stats pleine largeur) :
  `apercu_match_live2d_sobre.png`, `apercu_match_live3d_sobre.png`,
  `apercu_match_texte_sobre.png`.
- `test_match_center_sober` étendu : possession visible ≤ 16 px, bouton
  APPLIQUER, overlay but masqué en 2D et visible en Texte → PASS.
- Suites voisines PASS : `test_match_3d_gate`, `test_match_pitch2d`,
  `test_pitch3d`, `test_pitch3d_fluidity`, `test_match_realism_ui`,
  `test_match_key_moments`, `test_match_polish`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JE - Icônes du menu, en-têtes de page et onglets : accent par rubrique (27/12/2026)

### 1) ÉTAT DES LIEUX
- Pastilles du menu (`_make_icon`, icônes vectorielles maison) : trait
  blanc uniforme sur fond gris-bleu au repos ; seule la page active
  avait un dégradé de couleur (`_refresh_nav_chips`). Le menu était
  donc monochrome au repos malgré les 13 teintes de rubrique existantes
  (`nav_colors`).
- Héros de page (`PageHero`) : dégradé bleu unique pour les 14 pages,
  pastille d'icône bleue unique — aucune concordance avec la couleur
  de la rubrique dans le menu.
- Onglets : le style global (`STYLE`) avait été adouci à l'Annexe IZ,
  mais trois copies locales de l'ancien style subsistaient (dialogue
  des consignes tactiques, onglets Marché, onglets Entraînement) et les
  onglets de la fiche joueur (ProfileTabs) avaient leur propre gamme.

### 2) ACCENT PAR RUBRIQUE, MENU ↔ EN-TÊTE
- Pastilles : au repos, fond et bordure teintés de la couleur de la
  rubrique (mélanges calculés vers les fonds sombres existants) et
  pictogramme dans la teinte éclaircie de la rubrique ; page active :
  dégradé plein existant + pictogramme blanc. Le `icon_kind` est stocké
  sur la pastille (`setProperty`) pour repeindre sans dupliquer la table
  de correspondance ; la pastille Centre de match (page 3) garde son
  pictogramme géré par l'état d'ouverture du match.
- En-têtes : `page_shell` associe chaque page à sa teinte de rubrique
  (mêmes hexadécimaux que `nav_colors`) : le dégradé du héros est fondu
  dans le navy (accent 12–28 %), bordure et liseré bas dans l'accent,
  pastille en dégradé radial de la teinte (clair → accent → foncé) avec
  icône blanche. Menu et en-tête racontent la même couleur, page par page.

### 3) ONGLETS UNIFIÉS
- Suppression des trois feuilles de style d'onglets locales dupliquées
  (consignes tactiques, Marché, Entraînement) : tous les onglets des
  pages utilisent désormais le style global.
- Style global renforcé : l'onglet sélectionné reçoit un liseré bas
  d'accent bleu (#7fb7e8) qui le distingue au premier coup d'œil.
- ProfileTabs (fiche joueur) aligné sur la même gamme (fond/bordure
  globaux + liseré d'accent sur l'onglet actif), en conservant son
  panneau bordé propre.

### 4) VÉRIFICATIONS
- Captures relues : menu entièrement coloré par rubrique, héros rose
  (Messagerie), violet (Transferts) assortis à leur pastille du menu,
  onglets Marché avec liseré d'accent sur l'onglet actif :
  `apercu_direction_sobre.png`, `apercu_messagerie_sobre.png`,
  `apercu_transferts_sobre.png`, `apercu_finances_sobre.png` mis à jour.
- Suites PASS : `test_visual_glitches` (bandeau unique 14 pages),
  `test_interface_immersion`, `test_ui_responsive_polish`,
  `test_immersive_polish`, `test_roster_ux`, `test_player_profile_tabs`,
  `test_training_ui`, `test_interface_polish`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JF - Messagerie sobre : rail sans redondance, textes variés, rendu resserré (27/12/2026)

### 1) AUDIT
- Rail : le bandeau NON LUS / À TRAITER / DOSSIERS répétait exactement
  les compteurs des lignes de dossiers (« Non lus », « À traiter »,
  « Dossiers ») juste en dessous.
- Lecture : l'indice en haut du panneau répétait « TYPE • date » alors
  que la date figure déjà dans l'en-tête HTML du message ; double filet
  horizontal avant le pied « Envoyé à… » ; corps en interligne 1,72
  peu dense.
- Liste : lignes de 74 px pour trois lignes de texte — de l'air en
  trop, moins de messages visibles.
- Textes : chaque rubrique du brief du club avait **une seule
  formulation**, recopiée mot pour mot chaque semaine ; la déduplication
  « fin de contrat » cherchait « fin de contrat » après le nom (une
  tournure différente l'aurait fait passer) et régénérer le même jour
  pouvait produire un second brief quand le cooldown changeait la
  composition du corps (déduplication sur le corps entier).

### 2) INTERFACE
- Bandeau de compteurs supprimé (les compteurs vivent sur les lignes de
  dossiers, seuls endroits où ils servent) ; l'audit messagerie vérifie
  le compteur du dossier « À traiter » à la place.
- Indice de lecture : type seul quand un message est ouvert (la date
  reste dans l'en-tête du message) ; placeholders inchangés.
- Rendu du détail : titre 13,5 pt, corps 10 pt en interligne 1,62, un
  seul filet avant le pied de page. Le reste (expéditeur une fois,
  faits structurés, pastille de statut, boutons contextuels) est inchangé.
- Liste : `MessageListDelegate.ROW_HEIGHT` 74 → 64 px (textes resserrés
  de 1–3 px), vérifié par `test_messaging_smooth` mis à jour.

### 3) TEXTES VARIÉS + ANTI-SPAM
- Helper `_pick(rubrique, variantes, sujet)` déterministe
  (somme pondérée des caractères de « date|rubrique|sujet ») : trois
  formulations par rubrique de brief (buteur, gardien, prometteur,
  déclin — avec la coquille « Son valeur » corrigée —, blessure,
  entraînement, recrutement, médical, transferts, fin de contrat),
  toutes commençant par le même préfixe joueur/rubrique.
- Cooldown par **nom + chiffres clés** de l'en-tête (le buteur reparle
  quand ses stats ont bougé, pas quand la tournure change) et par
  mot-clé pour les rubriques collectives ; blessure et recrutement
  entrent dans le cooldown (4 et 7).
- Garde « un seul brief par jour » explicite avant insertion, et
  déduplication fin de contrat sur les deux motifs réels
  (« fin de contrat » / « Dossier contrat pour … »).

### 4) VÉRIFICATIONS
- Nouvelle suite `tests/test_messaging_texts.py` (137 suites au total) :
  déterminisme le même jour sans doublon, ≥ 2 tournures du buteur sur
  5 semaines, retour du buteur après hausse de ses chiffres. → PASS.
- Suites messagerie PASS : `test_messagerie`, `test_messaging_smooth`
  (64 px), `test_messaging_audit` (compteur de dossier), `test_messaging_ui`,
  `test_message_badges`.
- Capture relue : `apercu_messagerie_sobre.png` (rail sans bandeau de
  compteurs, ligne compacte, lecture centrée). `data/error.log` : 0 octet ;
  sauvegardes utilisateur inchangées ; aucun `.exe` reconstruit.

## Annexe JG - Bord du terrain : cris du coach en direct (27/12/2026)

### 1) POINT DE DÉPART
- Le coach disposait déjà de deux leviers : les consignes tactiques de
  5 minutes (pressing, bloc bas & contre, possession, ailes, gardien
  volant — elles réécrivent les contrôles tactiques puis les restaurent)
  et la causerie de mi-temps (effets permanents sur la seconde période).
  Il manquait l'échelon intermédiaire demandé : le cri du banc, court,
  émotionnel et immédiatement ressenti, sans changer le plan de jeu.

### 2) CINQ CRIS, DEUX CANAUX D'EFFET
- Nouvelle table `TOUCHLINE_SHOUTS` (même format que `HALFTIME_TALKS`) :
  **CALMEZ-VOUS** (défense +3 %, passes +3 %, forme +2, momentum −2,
  tempo Patient, 3 min), **RÉVEILLEZ-VOUS** (attaque +4 %, finition +2 %,
  moral +3, momentum +6, tempo Rapide, 3 min), **MOINS DE RYTHME**
  (passes +2 %, forme +2, momentum −3, Patient, 4 min), **PLUS DE
  RYTHME** (attaque +3 %, moral +2, momentum +5, Rapide, 3 min),
  **PERDEZ DU TEMPS** (défense +4 %, passes +3 %, momentum −4, Patient,
  4 min).
- Application (`apply_touchline_shout`) : effet immédiat — momentum du
  match (±, clampé ±20), forme des joueurs sur le terrain (conditions),
  moral du vestiaire en base — puis modificateurs temporaires
  attaque/défense/finition/passes appliqués dans
  `_tactical_profile_mods` tant que le cri est actif, et tempo visuel
  2D/3D synchronisé (`tactics_2d`), restauré à l'expiration. Le cri est
  journalisé au fil du match comme une consigne, avec animation du
  bandeau d'action.
- Anti-abus : un seul cri à la fois, repos de 6–10 min après expiration
  (boutons verrouillés, statut « CRIS EN REPOS • n MIN »), cris
  désactivés hors direct et pendant la pause de mi-temps, et
  « PERDEZ DU TEMPS » refusé quand on est menés de 2 buts ou plus
  (message au fil du match).
- UI : rangée « BORD DU TERRAIN • CRIS DU COACH » dans le rail droit du
  centre de match (au-dessus des Statistiques, les onglets Fil/
  Commentaire/Équipes se rétractent en conséquence — la page tient
  toujours sans défilement à 900p). Libellés courts (CALMEZ, ALLEZ !,
  LENT, VITE, TEMPS) + infobulles complètes avec effets et durées.
  Le statut en direct (« ALLEZ ! • 2 MIN », « À VOUS DE JOUER ») suit
  le cycle cri/repos via `_refresh_shout_buttons`, branché au lancement
  du match, à sa fin et à chaque tick de minute (`tick_match_shout`,
  à côté de `tick_match_instruction`).

### 3) VÉRIFICATIONS
- Nouvelle suite `tests/test_touchline_shouts.py` (138 suites au total) :
  cinq boutons actifs en direct ; RÉVEILLEZ-VOUS mesuré (momentum +6,
  moral moyen +3, multiplicateur d'attaque ×1,04 isolé du momentum) ;
  exclusivité pendant l'effet ; expiration puis repos 6 min puis nouveau
  cri ; PERDEZ DU TEMPS refusé à −2 et accepté à score favorable. → PASS.
- Suites voisines PASS : `test_match_center_sober`, `test_match_3d_gate`,
  `test_match_polish`, `test_match_realism_ui`.
- Capture relue : `apercu_match_live2d_sobre.png` (rangée des cris dans
  le rail, libellés complets, statut « À VOUS DE JOUER »).
  `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JH - Conférence de presse interactive : journalistes, contexte, mémoire (27/12/2026)

### 1) ÉTAT DES LIEUX
- La conférence d'après-match consistait en une seule question générique
  selon le résultat (5 réponses à effets affichés : moral/supporters),
  suivie d'une seconde boîte « mot aux supporters ». Aucun journaliste
  nommé, aucune réaction, aucune mémoire d'une conférence à l'autre, et
  les citations ne vivaient que dans les news — jamais dans la boîte mail.

### 2) NOUVELLE CONFÉRENCE (un dialogue, trois questions)
- `PRESS_JOURNALISTS` : cinq personas nommés avec média et style
  (bienveillant, exigeant, caustique, analytique, supporter), attribués
  par rotation déterministe sur la date et le match ; chacun réagit dans
  son style aux réponses flatteuses comme aux réponses tendues
  (`PRESS_REACTIONS`).
- Les questions sont construites par `_press_context_question` à partir
  du vrai déroulé : doublé du buteur (nommé), carton rouge/arbitrage,
  cage inviolée en victoire, bascule de momentum (|momentum| ≥ 10), ou
  pression des supporters par défaut — trois réponses chacune, avec
  citation écrite du coach et effets moral/supporters/presse.
- Le dialogue unique affiche l'en-tête du score, la progression
  « Question n/3 — NOM, MÉDIA », la relation presse en temps réel et un
  fil de transcription (question, citation, réaction) qui s'écrit au fil
  des réponses ; « TERMINER LA CONFÉRENCE » clôt proprement à tout moment
  (les réponses déjà données gardent leurs effets).
- Relation presse persistante (`meta media_relation`, départ 55) :
  chaque réponse la déplace (`PRESS_MEDIA_DELTA` pour les réponses
  historiques : assumer/relatif +, contester l'arbitrage −3…) ;
  `_apply_press_answer` centralise morale/supporters/relation/news et
  `_apply_postmatch_answer` (signature publique conservée) y délègue.
- Écho du lendemain : `_queue_press_echo` dépose un message `media`
  daté du match, échéance +1 jour, ton selon la relation (défendante /
  mesurée / hostile) avec les citations marquantes.
- Délégation : l'adjoint répond la première question
  (`_assistant_interview_choice`), remercie les supporters, la relation
  bouge (+3 net sur le cas testé) et l'écho part quand même — sans
  dialogue. L'ancien `_show_postmatch_fans_question` n'est plus appelé
  (la troisième question l'absorbe).

### 3) VÉRIFICATIONS
- Capture pilotée au clic (Q1 « Comment jugez-vous cette victoire ? »
  par Hugo Perrin, Presse FM → réaction « Une petite phrase pour les
  gros titres » ; Q2 doublé de Christian Mbemba par Marc Dubois) :
  `apercu_presse_q1_sobre.png`, `apercu_presse_q2_sobre.png`.
- Nouvelle suite `tests/test_press_conference.py` (139 suites au total) :
  questions contextuelles doublé/arbitrage ; conférence complète pilotée
  (3 clics, relation 55→60, moral +5, supporters +5, écho en boîte) ;
  délégation sans dialogue (relation 55→58, écho conservé). → PASS.
- Suites voisines PASS : `test_coaching_options`, `test_staff_delegations`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JI - Audit complet pages et sous-pages : smooth, centré, intuitif (27/12/2026)

### 1) MÉTHODE
- Capture systématique (police Segoe UI chargée, 1600×900) de toutes les
  sous-pages : Effectif en vue CARTES, fiche joueur en 5 onglets
  (dialogue piloté onglet par onglet), lecture de message en Messagerie,
  Infrastructure GESTION, Centre de formation campus ouvert, les
  7 onglets du Marché, les 3 du Calendrier, les 5 des Compétitions,
  les 4 des Finances, l'onglet DÉLÉGATIONS du Staff — relues une à une
  avec l'œil d'un joueur qui cherche l'information sans mode d'emploi.

### 2) CE QUI TENAIT DÉJÀ (vérifié sur captures)
- Effectif CARTES et fiche joueur PROFIL/STATISTIQUES/GESTION :
  cartes lisibles, radar centré, valeurs alignées, aucun débordement.
- Infrastructure GESTION : cartes de chantiers équilibrées (lignes
  3/3/2 assumées par `_facility_row_counts`), prix et délais lisibles.
- Centre de formation ouvert : note du campus, cartes de développement
  avec prix alignés à droite, jeunes au centre en état vide centré.
- Marché SCOUTING/SHORTLIST/PRÊTS : états vides centrés avec action
  évidente (« OUVRIR LE MARCHÉ »), actions contextuelles correctement
  grisées quand rien n'est sélectionnable.
- Sponsors (réseau en grille régulière, entonnoir en 3 étapes),
  Coupe (tableau + parcours + repères, aucun texte tronqué),
  Délégations (lignes homogènes, interrupteur JE GÈRE à droite).

### 3) DÉFAUTS CORRIGÉS
- **OFFRES (Marché)** : le bouton « EXPLORER LE MARCHÉ » de l'état vide
  était collé à gauche alors que son texte est centré — centré dans le
  layout de la colonne.
- **PARTENARIATS** : VERSER L'AIDE / PRÊTER UN JEUNE / combo montant
  paraissaient actifs sans aucun partenaire. Désactivation complète tant
  qu'il n'y a pas de partenaire, et première ligne sélectionnée d'office
  dès qu'il y en a un (les actions ciblent alors immédiatement le bon
  club). Au passage, le test d'audit Partenariats est rendu
  déterministe (jeune prêtable garanti plutôt que dépendant de l'univers
  généré) — il avait révélé au passage un vrai bug introduit ici-même :
  `QTableWidget.setCurrentRow` n'existe pas, l'exception interrompait le
  rafraîchissement avant les cibles ; remplacé par `selectRow(0)`.
- **CALENDRIER / AMICAUX** : les puces de dates suggérées étaient en
  anglais (`strftime("%a %d %b")` → « Fri 03 Jul ») dans une interface
  française — tableaux de jours/mois en français codés en dur
  (« ven. 3 juil. »).
- **FICHE JOUEUR / STATISTIQUES** : le tiret « — » des cartes de
  rendement sans valeur flottait à gauche dans une grande carte vide ;
  centré dans la rangée de valeur.

### 4) VÉRIFICATIONS
- Nouvelle suite `tests/test_ui_audit_pages.py` (140 suites au total) :
  pastilles teintées au repos, liseré de héros assorti à la rubrique,
  bouton Marché centré (alignement layout), actions Partenariats
  désactivées sans partenaire, puces de dates en français. → PASS.
- Suites voisines PASS : `test_visual_glitches`, `test_interface_immersion`,
  `test_ui_responsive_polish`, `test_immersive_polish`, `test_roster_ux`,
  `test_player_profile_tabs`, `test_club_partnerships` (rendu
  déterministe), `test_interface_polish`.
- Captures d'audit sauvegardées : `apercu_effectif_cartes_sobre.png`,
  `apercu_infra_gestion_sobre.png`, `apercu_formation_ouvert_sobre.png`,
  `apercu_calendrier_sobre.png`, `apercu_fiche_joueur_sobre.png`,
  `apercu_staff_delegations_sobre.png`. `data/error.log` : 0 octet ;
  sauvegardes utilisateur inchangées ; aucun `.exe` reconstruit.

## Annexe JK - Direction artistique Football Manager : moins Windows, plus broadcast (27/12/2026)

### 1) DIAGNOSTIC
- L'interface, malgré les audits précédents (sobre, colorée par rubrique),
  gardait trois marqueurs « fenêtre Windows / jeu générique » : une barre
  de contrôles de fenêtre en pastille bordée et fondue dans un cadre,
  des onglets en pastilles encadrées (boutons Windows), et des panneaux
  à bordures bleues bien visibles avec dégradés partout. Le langage de
  Football Manager est inverse : surfaces plates presque sans bordures,
  onglets-texte soulignés, données denses façon tableau de bord TV,
  la seule couleur portée par l'accent du club et les héros.

### 2) APPLICATION (feuille de style globale + chrome)
- Panneaux : rayon 12 → 8 px, bordures Panel/KPI/Hero ramenées à des
  gris-bleu feutrés (#212b36/#222b37/#2b3e55) ; les dégradés des héros
  `#1b2d46`/`#172331` sont conservés (signature, et test
  `test_immersive_polish`).
- Boutons : plats, bordures adoucies (#252f3a), rayon 6 px ; Primary et
  ContinueMain dans la même gamme (le bouton CONTINUER du bas reste
  vert, signature du jeu).
- Onglets globaux : fini les pastilles encadrées — texte seul, liseré
  bas transparent au repos, accent bleu (#7fb7e8) sur l'onglet actif,
  survol en liseré discret. S'applique d'un coup à Marché, Entraînement,
  Finances, Staff, Compétitions, Calendrier et au centre de match
  (leurs feuilles locales avaient déjà été supprimées à l'Annexe JE) ;
  ProfileTabs (fiche joueur) garde son panneau mais partage le liseré.
- Menu latéral : la rubrique active passe d'un voile translucide à un
  fond uni soutenu (#21344a) avec liseré d'accent — en phase avec les
  pastilles colorées et les héros teintés par rubrique (Annexe JE).
- Tableaux : en-têtes plats quasi noirs (#10151c), filet inférieur fin ;
  barres de défilement affinées (7 px).
- Fenêtre : la `WindowControlBar` perd fond et bordure (icônes fantômes
  sur le header dégradé du club) ; survol en voile blanc léger pour
  réduire/agrandir, rouge adouci et translucide pour fermer.
- Héros de page : rayon 14 → 10 px (dégradés teintés par rubrique
  inchangés).

### 3) VÉRIFICATIONS
- Captures avant/après relues (Direction : panneaux plats, fenêtre
  allégée en haut à droite, rubrique active en bandeau plein ;
  Transferts : onglets soulignés façon broadcast, tableau à en-tête plat) :
  `apercu_direction_sobre.png`, `apercu_transferts_sobre.png`,
  `apercu_effectif_sobre.png` mis à jour.
- Suites PASS : `test_interface_polish`, `test_immersive_polish`,
  `test_ui_responsive_polish`, `test_visual_glitches`,
  `test_career_sidebar`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JL - Re-run v3 des 9 carrières : effet de l'équilibrage académie/staff/structures (28/12/2026)

### 1) PROTOCOLE
- `run_all_simulations.py` (9 processus parallèles, 10 saisons chacun,
  1 062 s) → `extract_deep_stats.py` → `build_report.py` →
  `build_readme.py` → `verify_saves.py` : tous en `RESULT: ALL OK`.
- 90 saisons, 1 888 matchs du club testé, 48 600 matchs de championnat,
  5,15 buts/match, 0 erreur simulateur, 0 incohérence de classement,
  0 trésorerie négative, 0 gel de transferts, journaux vides.
- Livrables régénérés : XLSX 25 feuilles (1 060 Ko), PDF 16 pages
  (171 Ko), `rapports_tests/README.md` daté du 28/12/2026, 9 sauvegardes
  `*_10saisons.db` (+ copies `data/saves/Test10Saisons_*.db`).

### 2) COMPARAISON v2 → v3 (même protocole, après l'Annexe IY et le
rééquilibrage académie/staff : coûts dégressifs par division, contrats
8 ans, promotions 2-5, plafond souple, staff plus rentable, structures
moins chères)
- Académie : investissement total **24,56 → 15,35 M€** (coûts dégressifs),
  promus **88 → 145** (+65 %), produits académie dans l'effectif final
  **55 → 135**, 15 139 matchs / 1 303 buts cumulés pour ces produits ;
  note académie finale Formation 89/100 (82 / 84 / 100 selon le palier).
- Marché : transferts payants **248 → 171**, dépenses **31,18 → 24,33 M€**,
  frais moyen 125 724 → 142 254 €, signatures libres/appoint
  **221 → 163** (moins d'achats d'urgence), toujours 0 vente payante
  (la vente reste une action manuelle du manager).
- Staff : 81 événements pour 10,80 M€ (2,32 M€ embauches/formations +
  8,49 M€ salaires, contre 12,42 M€ en v2) ; placements du comptable
  **0,76 → 1,43 M€** (rééquilibrage Annexe JB).
- Structures : **155 chantiers pour 90,43 M€** (139 / 108,25 M€ en v2) :
  plus de chantiers, moins chers.
- Stratégies : Formation 7 titres / 8 montées / 644 500 € de dépenses
  transferts / 22 joueurs formés dans l'effectif final ; Équilibre 5 titres /
  7 montées ; Stars 14 titres / 20,65 M€ dépensés / académie 0.
  Formation confirme son modèle (moins de dépenses, plus de produits,
  progression sportive réelle) ; Stars garde l'avantage sportif à coup
  de dépenses.

### 3) CORRECTIFS RELEVÉS PAR LA SUITE COMPLÈTE
- `generate_live_club_messages` (cooldown des briefs, Annexe JF) : le
  marqueur ne lisait les chiffres qu'avant le premier « — », si bien que
  certaines tournures (« nom seul avant le tiret ») bloquaient à tort un
  joueur dont les stats avaient changé ; il lit désormais tous les
  chiffres de la ligne. `test_messaging_texts` repasse.
- `test_match_flow_realism` (bloc popup BUT différé) : aligné sur la règle
  de l'Annexe JD — en 2D/3D c'est le popup du terrain qui annonce le but,
  l'encadré de page ne s'affiche qu'en mode Texte ; le test vérifie les
  deux cas.
- Suite complète relancée en détaché après ces deux correctifs
  (`run_tests_full4.out`).

### 4) POINTS DE VIGILANCE POUR LA SUITE
- Montée L6 → L1 des petits clubs toujours très rapide (5 à 7 saisons).
- Scénario « gros club • Équilibre » : 5 relégations sur 10 saisons
  (L1 → L5) — cible d'un futur équilibrage du moteur de saison.
- 43 fichiers modifiés non commités : découper en commits par lot avant
  la prochaine itération.

## Annexe JM - Pépites des petits clubs : valorisation et débauchage par les moyens/gros (28/12/2026)

### 1) VALORISATION
- `compute_market_value` : prime pépite renforcée pour les ≤21 ans à
  potentiel ≥16 : `1 + (pot−14)×(0,10 + 0,012×max(0,6−division)) +
  0,02×max(0,pot−niveau)` (les paliers 22 ans / 24 ans restent inchangés).
  Exemple mesuré : niveau 10 / 17 ans / potentiel 19 en L6 = 32 500 €
  contre 14 500 € pour le même joueur à potentiel 12 (×2,24).
- Nouveau helper `wonderkid_profile(player)` → `(pépite, marge, potentiel)`
  (≤21 ans, potentiel ≥16, marge potentiel−niveau ≥4), utilisé par la
  valeur, le prix demandé et les deux circuits de débauchage.
- `player_ask_price` : surcote `×1,12 + 0,015×marge` pour une pépite
  (mesuré +31 % sur le cas de test).

### 2) DÉBAUCHAGE PAR LE MANAGER (offres reçues)
- `generate_transfer_interest` : bonus de probabilité +12 pts pour un
  joueur listé pépite ; offre spontanée dédiée « Offre pépite » pour les
  pépites non listées : club moyen/gros (division ≤4 privilégiée, poids
  ×(1+rep/40+0,15×(6−division))), offre +45 % à +120 % de la valeur
  (min 25 000 €), cooldown de 8 jours (meta `wonderkid_offer_date`)
  au lieu de 18 pour les offres classiques, une seule offre par jour,
  message `transfer_sale` avec `wonderkid: True` et news.

### 3) DÉBAUCHAGE IA-IA
- `ai_finance.process_ai_transfer_market` : suppression du retour
  anticipé quand aucun joueur n'est listé ; bloc « débauchage des pépites »
  (même budget de deals ≤4 par mercredi) : cible un joueur IA ≤21 ans,
  potentiel ≥16, marge ≥4, hors liste, non pré-signé/réservé ; acheteur
  d'une division strictement meilleure, réputation ≥ vendeur+3 et budget
  suffisant ; offre ×1,6 à ×2,3 (min 30 000 €), clause de revente via
  `apply_sell_on`, historique « Débauchage … », news. Le club vendeur
  reçoit le montant, budgets globaux conservés.

### 4) VÉRIFICATIONS
- Nouvelle suite `tests/test_wonderkid_poaching.py` (141 suites au total)
  → PASS : valorisation ×2,24 ; prix demandé +31 % ; offre de débauchage
  manager reçue sous 160 jours (77 500 €, +158 %, club L1) ; pépite IA
  de L6 débauchée vers L1 avec historique « Débauchage » et budgets
  conservés.
- Suites voisines PASS : `test_academy_balance` (offres produits académiques
  32 500 €), `test_transfer_competition`, `test_transfer_system_audit`,
  `test_sold_player_offers`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JN - Économie vivante, croissance des petits clubs et nouvelle génération annuelle (28/12/2026)

### 1) AUDIT
- Dotations du club du joueur : `process_league_distribution` versait
  `4000 + 6500 × (7−division)` soit 10 500 €/mois en L6 et 43 000 € en L1 ;
  l'estimation `estimate_monthly_finance` recopiait la même formule à la main.
- Revenus locaux quotidiens : 8 % de chance, base (140 + rep×4)×(0,55+0,05×(6−div)).
- Primes de fin de saison : classement L6 2 500 € (base), montée L6→L5
  40 000 €, parachute 8 000 € — modestes pour financer les structures.
- Clubs IA : revenus mensuels `max(28 000, division_base/36) × rep × profil`
  → un club de L6 type (17 300 € de revenus pour 14 400 € de salaires
  + 2-3,6 k€ d'entretien) tournait autour de zéro et n'accumulait pas.
- Nouvelle génération : `process_youth_gems` ne créait rien 3 saisons
  sur 10 et, quand elle se déclenchait, 1 à 2 joueurs seulement avec
  22 % de potentiel 19-20.

### 2) REVENUS ET ÉQUILIBRE
- Constantes de module : `LEAGUE_TV_BASE=7000`, `LEAGUE_TV_STEP=8000`,
  `league_tv_amount(division)` → **L6 15 000 €**, L5 23 000, L4 31 000,
  L3 39 000, L2 47 000, **L1 55 000 €** ; utilisée par
  `process_league_distribution` ET `estimate_monthly_finance` (source unique).
- `SEASON_RANK_BASE` {6: 5 000, 5: 9 000, 4: 18 000, 3: 32 000, 2: 58 000,
  1: 100 000}, `PROMOTION_PRIZES` {6: 55 000 … 1: 650 000} et
  `PARACHUTE_PRIZES` {6: 10 000 … 1: 220 000} deviennent des constantes
  de module utilisées par la clôture de saison.
- Recettes locales : `base_gain=(170+rep×4.5)×(0.55+(6−div)×0.05)`,
  chance 8 % → 10 %.
- `ai_finance.monthly_income` : `AI_INCOME_FLOOR = 38 000` et division
  `÷30` (au lieu de ÷36) → les clubs de L5-L6 dégagent un excédent
  (mesuré : +6 954 €/mois en moyenne en L6), les hautes divisions sont
  aussi un peu plus riches : plus de cash pour salaires et marchés.
- Le plafond salarial suit l'estimation mise à jour (même fonction).

### 3) NOUVELLE GÉNÉRATION ANNUELLE
- `process_youth_gems` devient la génération annuelle : **2 à 4 nouveaux
  joueurs** par intersaison (15-17 ans, moitié libres / moitié en club
  IA). Potentiel à longue queue : 20 à 2 %, 19 à 5 %, 18 à 11 %, 17 à
  20 %, 16 à 30 %, 15 à 32 % — soit ~7 % de superstars potentielles et
  ~94 % d'espoirs moyens ; les joueurs hébergés restent plafonnés (17/16)
  pour éviter les dynasties IA.
- News « Nouvelle génération » (compte, sans nommer) + rumeur conservée
  pour les libres à très fort potentiel.

### 4) VÉRIFICATIONS
- Nouvelle suite `tests/test_economy_growth.py` (142 suites au total) :
  TV L6 15 000 €/mois crédités et estimés, primes relevées, excédent IA
  L6 > 0, 40 saisons de nouvelle génération (117 joueurs, 2 superstars
  soit 2 %, 94 % d'espoirs moyens, annonces présentes) → PASS.
- Suites voisines PASS : `test_ai_profiles`, `test_finance_exploitation`,
  `test_finances_audit`, `test_daily_loop`, `test_ai_clubs`,
  `test_academy_realism`, `test_academy_pipeline`, `test_balance_soak`.
- `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JO - Partenariats repensés : liste courte, aide annuelle fixe automatique (28/12/2026)

### 1) PROBLÈMES RELEVÉS
- Le dialogue de création listait **tous** les clubs disponibles (~50)
  dans un combo déroulant : trop d'équipes, sélection pénible, validation
  peu fiable (combo + bouton dans un dialogue sans cadre).
- L'aide financière dépendait d'un bouton « VERSER L'AIDE » et d'un combo
  de montants (25k/50k/100k), alors qu'un partenariat doit être un
  engagement annuel fixe.
- Aucune orientation : on pouvait proposer n'importe quel club à
  n'importe quel niveau.

### 2) NOUVEAU MODÈLE (partnerships.py)
- Schéma `club_partnership` enrichi : `annual_aid`, `aid_direction`
  ('in' = le partenaire verse au club du manager, 'out' = le club du
  manager verse au partenaire), `last_aid_season` ; `ensure_schema` ajoute
  les colonnes manquantes sur les anciens saves (PRAGMA table_info +
  ALTER TABLE).
- `annual_aid_preview(mdiv, mrep, pdiv, prep, kind)` : (montant, sens).
  Le plus grand club (division inférieure, ou même division avec +15 de
  réputation) paie ; barème `ANNUAL_AID_BASE` {1: 90 000, 2: 60 000,
  3: 40 000, 4: 28 000} × facteur type {sportif 0,75, complet 1,0,
  financier 1,25} × (1 + 0,15 par division d'écart au-delà de 1),
  arrondi au millier. Clans de même niveau/réputation : pas d'aide.
- `create_partnership` stocke montant et sens à la signature et les
  annonce dans le message de confirmation.
- `process_partnership_annual_aid(conn, season, today)` (appelé dans
  `process_season_transition` avant la mise à jour de réputation) :
  verse l'aide fixe automatiquement une fois par saison (colonne
  `last_aid_season`), débite le grand club / crédite le petit, écrit la
  ligne `finance_tx` catégorie Partenariat, la news, met à jour
  `total_aid` et la relation (+4) ; côté mécénat (out), réputation
  +1 (sportif) / +2 (financier, complet). Trésorerie insuffisante :
  versement sauté avec news, sans bloquer.
- `recommended_clubs(conn, limit=10)` : liste courte et orientée — petit
  club (L4-L6) : grands clubs d'abord (L1 → L3) puis même niveau ;
  gros club (L1-L2) : petits clubs d'abord (L6 → L4) puis même niveau ;
  L3 : grands puis petits.

### 3) INTERFACE
- Dialogue de création refondu : liste (QListWidget) de ≤10 clubs avec
  Ligue, réputation et aide annuelle prévisionnelle, type de partenariat
  (Sportif / Financier / Complet) avec description, aperçu vivant
  (« Aide annuelle fixe : 108 000 €/an versés par … »), club
  présélectionné, double-clic ou **VALIDER LE PARTENARIAT** (bouton par
  défaut), garde si aucune sélection.
- Onglet PARTENARIATS : colonne **AIDE / AN** (+/− montant ou —), note
  « AIDE ANNUELLE FIXE versée automatiquement », combo + bouton
  « VERSER L'AIDE » masqués/désactivés ; migration douce des anciens
  partenariats au premier affichage (calcul + enregistrement).
- Textes d'en-tête mis à jour (sens de l'aide, parrainage).

### 4) VÉRIFICATIONS
- `tests/test_club_partnerships.py` réécrit : création + aide annuelle
  calculée, versement sortant (manager L2 → petits clubs) et idempotence,
  versement entrant (grand club L1 → manager L6, +180 000 €, finance_tx et
  budget vérifiés), fin de partenariat, prêts sortants/entrants, UI
  (AIDE / AN lisible, bouton manuel masqué, cibles prêtables), candidats
  courts et orientés (≤10), dialogue validable (création réelle via
  exec Accepté), migration d'un ancien schéma sans colonnes. → PASS.
- Suites voisines PASS : `test_ui_audit_pages`, `test_beta_clean`,
  `test_economy_growth`, `test_transfer_system_audit`.
- Captures relues : `data/captures/apercu_partenariats_sobre.png`
  (onglet), `apercu_partenariat_dialog_sobre.png` (dialogue).
  `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JP - Fiches joueurs défilables, potentiel secret, Effectif épuré (28/12/2026)

### 1) ASCENSEUR DES FICHES JOUEURS (show_player_profile)
- Cause : le dialogue grandissait jusqu'à 760 px selon l'onglet, sans tenir
  compte de la hauteur utile de l'écran. Sur portable (1366×768, mise à
  l'échelle 125-150 %), le bas du dialogue passait sous la barre des tâches
  et, comme le contenu tenait dans la zone interne, aucune barre de
  défilement n'apparaissait : impossible de descendre.
- Correctif : hauteur initiale calculée sur l'écran (`avail.height()`),
  `_fit_profile_height` plafonné à `min(760, hauteur_écran - 56)` et
  dialogue recentré dans l'écran utile. Le contenu qui dépasse fait
  apparaître l'ascenseur (QScrollArea resizable), vérifié sur les 5 onglets.
- L'onglet CARRIÈRE utilise le même style de barre de défilement sobre
  (`ProfileScroll`, poignée 10 px, pas de flèches) et un pas de 28 px.

### 2) POTENTIEL : NOTRE ÉQUIPE UNIQUEMENT, EN ÉTOILES SANS CHIFFRES
- Fiche joueur : le bloc POTENTIEL n'est construit que pour `is_own`
  (club ou prêt nous appartenant). Plus de grand nombre « 16 /20 » ni de
  dénominateur : uniquement le libellé + `StarRatingWidget` (tooltip
  « Potentiel affiché en étoiles »). Pour tout autre club, le bloc est
  absent (aucun chiffre, aucune étoile, ni dans la fiche ni dans son infobulle).
- Effectif : colonne POT en étoiles texte (`stars_compact`), sans chiffre,
  largeur 72 px (minimum imposé même sur anciennes largeurs sauvegardées) ;
  tri conservé sur la valeur interne. Cartes joueurs : POTENTIEL en étoiles.
  Barre de sélection : NIV. et POT. en étoiles vectorielles.
- Hors effectif : tableau du marché (`POTENTIEL` = « — », tooltip
  « Potentiel masqué… », aucune icône, tri neutre), détail marché (mention
  « Potentiel masqué »), cibles de prêt des partenaires (« — »), rapports
  de scouting (le potentiel n'est mentionné que si le joueur appartient à
  notre club). Les centres de formation (notre équipe) restent en étoiles.

### 3) PAGE EFFECTIF
- Suppression du panneau « fiche express » au-dessus du tableau (avatar
  68 px + 6 barres QProgressBar TEC/PAS/FIN/DÉF/G/END) qui faisait doublon
  avec le tableau et encombrait l'espace au-dessus du menu de la liste.
- Nouvelle barre de sélection compacte (72 px) placée **sous** la liste :
  avatar 56 px, nom, NIV. + POT. en étoiles, méta sur une ligne (poste, âge,
  nationalité, état, forme, moral, contrat, salaire, mention prêt), bouton
  **FICHE COMPLÈTE →**. `player_panel`, `player_name`, `player_meta`,
  `player_avatar`, `player_stars`, `player_open_btn` conservés ;
  `player_potential_stars` ajouté ; `player_bars` supprimé.
- Le tableau gagne la hauteur du panneau (≈ 456 px à 900 px de haut, 10
  lignes visibles), sans débordement horizontal à 1600 ni 1360.
- Dialogue « Personnaliser » : libellé de l'option mis à jour (barre de
  sélection sous le tableau), logique express/summary inchangée.

### 4) VÉRIFICATIONS
- `test_player_profile_tabs` : 5 onglets, potentiel étoiles seules (un seul
  « /20 » dans le bloc note), dialogue réduit à 430 px → ascenseur
  opérationnel jusqu'au bas, joueur d'un autre club sans POTENTIEL → PASS.
- `test_roster_ux` : POT en étoiles sans chiffre (tableau + carte), tableaux
  1600/1360 sans débordement, cartes, filtres, personnalisation → PASS.
- `test_squad_audit` : barre de sélection sous le tableau, aucune barre de
  stats, méta contrat/forme/moral → PASS.
- `test_immersive_polish`, `test_images_audit` (avatar 56) → PASS.
- `test_visual_glitches` : colonne POTENTIEL du marché entièrement masquée → PASS.
- Suites voisines PASS : `test_loan_profiles`, `test_loan_tracking`,
  `test_hidden_scouting`, `test_market_sort`, `test_market_columns`,
  `test_ui_responsive_polish`, `test_contract_renewal`.
- Captures relues : `data/captures/apercu_effectif_sobre.png`,
  `apercu_fiche_joueur_sobre.png`, `apercu_fiche_joueur_autre.png`.
  `data/error.log` : 0 octet ; sauvegardes utilisateur inchangées ;
  aucun `.exe` reconstruit.

## Annexe JQ - Rééquilibrage v7 : montée éclair corrigée, gros club Équilibre stabilisé (28/12/2026)

### 1) DIAGNOSTIC DES SCÉNARIOS v3
- Les 9 carrières v3 utilisaient des **recrutements d'appoint** massifs
  (jusqu'à 60 par carrière) : `maintain_minimum_squad` complétait un club
  sous 12 joueurs en prenant les meilleurs libres par valeur marchande,
  sans plafond de division ni budget (d'où des stars L20 à 9 000 €/mois
  dans un club de L6, et les montées L6 → L1 en 5-7 saisons).
- Le simulateur créait les prolongations en statut `ready` sans `outcome` :
  `react_messages` ne les validait jamais, tous les cadres partaient libres
  à l'échéance (cause de l'effondrement « gros club Équilibre » L1 → L5).
- `ensure_free_agents` cassait des contrats IA en cours chaque lundi
  (`Fin de contrat — redevient libre` en pleine saison) pour alimenter le
  marché ; le simulateur utilisait un plafond salarial statique (95 k€ en
  L1) très inférieur au vrai `wage_budget` (314 k€) ; les arrivées
  différées n'étaient pas comptées dans l'effectif (empilement de 10-16
  signatures arrivant le même jour).

### 2) CORRECTIFS APPLIQUÉS
- `squad_engine.maintain_minimum_squad` : recrues filtrées par plafond de
  niveau (`22 - 2×division + réputation//12`), proches du niveau du groupe,
  salaire abordable (6 mois de budget), postes déficitaires prioritaires,
  contrat ≥ 2 ans ; les jeunes promus complètent le reste.
- `app.ensure_free_agents` : génère de vrais joueurs libres via
  `generate_free_agents(count)` ; `rebuild_ai_squads` ne complète le vivier
  qu'en dessous de 12 libres (plus de rupture de contrat).
- Académie : `ACADEMY_POTENTIAL_BASE` 9,2 → 9,8 et `SPAN` 4,3 → 4,6
  (moyenne élite 14,4/20 ; 17+ ≈ 18 %, 19+ ≈ 4 % — tests académie PASS).
- Simulateur (`rapports_tests/simulate_career.py`) : prolongations en
  statut `waiting` (résolues par le vrai moteur), plafond `wage_budget`
  réel moins le staff, arrivées différées comptées dans l'effectif,
  prolongations avant chantiers, offres de vente traitées avec noyau
  protégé (top 5 niveau + top 4 potentiel, âge minimum, marge d'effectif),
  `sell_age` 22/24/24 et `sell_mult` 1,15.

### 3) ITÉRATIONS ET COMPARAISON
- v4 (après garde-fou + marché libre + académie, avant corrections
  simulateur) : petits clubs bloqués en L6/L5, gros Formation L1 → L3,
  gros Équilibre L1 → L2, moyen Formation L1.
- v5 (plafond réel + arrivées différées + académie) : gros Formation L1
  (4 titres), gros Équilibre L1 → L2, moyen Formation L1 (2 titres),
  petits clubs L6/L4.
- v6 (prolongations avant chantiers + ventes) : gros Équilibre L1
  (2 titres, 16,85), gros Formation L1 (2 titres), gros Stars L1
  (7 titres) ; mais moyen Formation L3 → L4 (ventes trop faciles).
- **v7 (politique de vente encadrée)** — résultats finaux :
  | Scénario | v3 | v7 | Titres v7 | Rang moyen % |
  |---|---|---|---:|---:|
  | Petit • Formation | L6→L3 (5M/2R) | **L6→L3 (4M/1R)** | 1 | 40,0 |
  | Petit • Équilibre | L6→L3 (4M/2R) | **L6→L6 (3M/3R)** | 0 | 56,0 |
  | Petit • Stars | L6→L1 (5M/0R) | **L6→L3 (5M/1R)** | 4 | 35,0 |
  | Moyen • Formation | L3→L2 (2M/1R) | **L3→L2 (2M/1R)** | 0 | 43,0 |
  | Moyen • Équilibre | L3→L2 (3M/3R) | **L3→L2 (4M/4R)** | 2 | 59,0 |
  | Moyen • Stars | L3→L1 (2M/0R) | **L3→L1 (2M/0R)** | 1 | 36,0 |
  | Gros • Formation | L1→L1 (1M/1R) | **L1→L1 (0M/0R)** | 3 | 31,0 |
  | Gros • Équilibre | L1→L5 (0M/5R) | **L1→L1 (0M/0R)** | 0 | 53,0 |
  | Gros • Stars | L1→L1 (0M/0R) | **L1→L1 (0M/0R)** | 6 | 21,0 |
- Totaux v7 : 90 saisons, 1 847 matchs du club testé, 48 600 matchs de
  championnat, 5,14 buts/match, 0 erreur, 0 trésorerie négative, 0 gel de
  transferts ; 138 transferts payants (22,86 M€), 130 promotions académiques,
  13 signatures libres/appoint (contre 163 en v3), 113 produits académie
  dans les effectifs finaux, 15,89 M€ investis au centre, 147 chantiers
  (84,33 M€). Montée éclair L6 → L1 supprimée ; effondrement du gros club
  Équilibre supprimé (stable en L1).

### 4) VÉRIFICATIONS
- `tests/test_squad_balance.py` créé : un club de L6 sous 12 joueurs ne
  signe pas une star L20 du marché libre, contrats ≥ 2 ans ; `ensure_free_agents`
  génère des libres sans casser de contrat en cours → PASS.
- `test_academy_realism`, `test_academy_balance`, `test_academy_pipeline`,
  `test_world_integrity`, `test_ai_scouting`, `test_economy_growth` → PASS.
- Suite complète **143 suites** (`tests/run_tests.py`) : `RESULT : ALL OK`,
  `data/error.log` 0 octet.
- Livrables régénérés : `rapports_tests/Rapport_tests_9_carrieres_10_saisons.xlsx`
  (1 009 707 octets), PDF (171 529 octets), `rapports_tests/README.md`,
  9 sauvegardes `rapports_tests/sauvegardes/*_10saisons.db` +
  `data/saves/Test10Saisons_*.db` (verify_saves.py : 9/9 OK, chargement
  application OK).

## Annexe JR - Dialogues sans cadre : ascenseurs, listes et menus déroulants cliquables (28/12/2026)

### 1) PROBLÈMES SIGNALÉS
- Fiches joueurs / partenariats : impossible de descendre en cliquant sur
  l'ascenseur — le dialogue entier se déplaçait à la place.
- Partenariats : le menu déroulant TYPE s'ouvrait mais cliquer un choix ne
  validait pas la sélection ; même symptôme sur les listes de clubs.

### 2) CAUSE
- `GameDialog._install_dialog_drag` (dialogues sans cadre déplaçables)
  posait son filtre de déplacement sur **tous** les widgets enfants sauf
  quelques types, sans exclure leurs descendants. Les ascenseurs
  (`QScrollBar`), viewports de `QScrollArea`/`QAbstractItemView` et le
  conteneur/popup des `QComboBox` recevaient donc le filtre : chaque clic
  était transformé en `startSystemMove()` (déplacement de la fenêtre) au
  lieu d'atteindre l'ascenseur, la liste ou l'élément de menu.
- `GameComboBox._apply_popup_style` rappelait `setWindowFlags()` sur le
  popup déjà visible après `showPopup()` : le popup pouvait perdre son grab
  souris (choix affichés mais non sélectionnables).
- Même défaut latent dans `MainWindow._install_drag_areas` (en-tête / écran
  de démarrage) qui ne skippait pas `QScrollBar`/`QScrollArea`.

### 3) CORRECTIFS
- `ui_components.GameDialog._install_dialog_drag` : liste d'exclusion
  élargie (`QAbstractSlider`, `QScrollBar`, `QScrollArea`,
  `QAbstractScrollArea`, `QDoubleSpinBox`, `QDateEdit`, `QMenu`…) + helper
  `_interactive_ancestor()` : aucun widget interactif ni aucun de ses
  descendants (viewport, ascenseur, popup, item) n'est marqué zone de
  déplacement. Les en-têtes/fonds non interactifs restent déplaçables.
- `app.MainWindow._install_drag_areas` : même logique d'ancêtres
  interactifs ; imports `QScrollBar`, `QAbstractSlider`,
  `QAbstractScrollArea`, `QDoubleSpinBox`, `QTabBar` complétés.
- `ui_components.GameComboBox._apply_popup_style` : les flags/attributs
  translucides du conteneur popup ne sont appliqués que lorsqu'il est
  encore caché ; le style de la vue est réappliqué sans recréer la popup.

### 4) VÉRIFICATIONS
- Nouveau test `tests/test_dialog_mouse_events.py` :
  1. dialogue générique (ascenseur, `QListWidget`, combo) : aucun contrôle
     interactif marqué `dialogDragArea`, clic ascenseur → défilement sans
     déplacement du dialogue, clic item de liste → sélection, clic choix
     combo → sélection « Financier » ;
  2. vraie fiche joueur (`open_player_profile`) réduite à 430 px :
     ascenseur opérationnel sans déplacer le dialogue ;
  3. vrai dialogue Partenariats : clic liste club, ouverture du menu TYPE
     et clic sur « Financier », clic sur VALIDER → partenariat créé.
- Suites ciblées PASS : `test_club_partnerships`, `test_player_profile_tabs`,
  `test_interface_immersion`, `test_ui_audit_pages`, `test_roster_ux`.
- Suite complète **144 suites** : `RESULT : ALL OK`, `data/error.log` 0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe JS - Chantier 1 : audit et robustesse de l'interface (28/12/2026)

### 1) PÉRIMÈTRE
- Dialogues réels : Options (`GameOptionsDialog`), contrat
  (`counter_terms_dialog`, `confirm_player_contract`), colonnes de l'effectif,
  personnaliser l'effectif, fiche club, fiche joueur, partenariats, prêt d'un
  joueur, dialogue générique `GameDialog`.
- 14 pages de carrière vérifiées en 1280×720, 1366×768, 1600×900 et 1920×1080.

### 2) CORRECTIFS
- `ui_components.GameDialog._fit_to_screen()` (appelé dans `showEvent`) :
  centre le dialogue et le borne à `availableGeometry()` - 32 px (largeur
  plancher préservée sur les écrans virtuels < 900 px) ; les fiches club /
  options / rapports ne débordent plus sous l'écran en 768p ou scaling Windows.
- Clavier :
  - `GameDialog.keyPressEvent` : Échap ferme toujours ; Entrée active le bouton
    par défaut ;
  - `_install_dialog_keys()` + `eventFilter` : Entrée déclenche le bouton par
    défaut depuis `QLineEdit`, `QSpinBox`, `QComboBox`, cases… ; les zones
    `QTextEdit`/`QPlainTextEdit` et `QAbstractItemView` gardent Entrée ;
  - `setDefault(True)` / `setAutoDefault(False)` ajoutés sur Options
    (ENREGISTRER), Contrat (CONFIRMER), Prêt (ENVOYER LA DEMANDE), Colonnes
    (FERMER), Personnaliser (APPLIQUER), Fiche club (FERMER LA FICHE) ;
    Partenariats déjà en place.
- Focus : `:focus` global pour cases/radios et listes/tableaux ; focus ajouté
  dans la feuille de style des Options.
- Infobulles : helper `attach_clear_button_tooltip()` pour les boutons
  d'effacement des 5 champs de recherche ; flèches période précédente/suivante
  + AUJOURD'HUI du calendrier d'entraînement ; vitesses de match (`×1`…) ;
  cases de colonnes (« Afficher ou masquer la colonne … »).

### 3) TESTS ET LIVRABLE
- `tests/test_dialog_mouse_events.py` étendu à 8 scénarios : générique,
  fiche joueur, partenariat, options, contrat, colonnes, fiche club, prêt ;
  vérifie absence de zone de drag sur contrôles interactifs, ascenseurs,
  listes, cases, onglets, combos, bouton par défaut, chaîne Tab, Entrée et
  Échap, bornage à l'écran, libellés/infobulles.
- `tests/test_ui_responsive_polish.py` étendu : 1280×720 et 1920×1080 sans
  débordement/troncature sur les 14 pages + audit infobulles des boutons
  icône/courts.
- Livrable dédié : `AUDIT_UI.md`.
- Tests ciblés PASS : `test_dialog_mouse_events`, `test_ui_responsive_polish`,
  `test_interface_immersion`, `test_audio_options`, `test_club_partnerships`,
  `test_player_profile_tabs`, `test_roster_ux`, `test_ui_audit_pages`.
- Suite complète **144 suites** : `RESULT : ALL OK`, `data/error.log` 0 octet
  (passage complet après ces modifications UI : 144/144 PASS).

## Annexe JT - Chantier 2 : centre de match, caméras et replays (28/12/2026)

### 1) CAMÉRAS TV / TACTIQUE / DERRIÈRE LE BUT
- `Pitch3DView.CAMERAS = ("tactique", "tv", "but")` ; libellés `TACTIQUE`,
  `TV`, `DERRIÈRE LE BUT`. Alias historique `bord` → `tv` conservé pour les
  anciens appels et tests.
- Nouvelle caméra TV : plus basse que la tactique (bord de salle), panoramique
  sur le ballon/porteur (facteur 0,58), zoom sous tension et flottement
  organique. Transitions douces : œil/cible/FOV amortis indépendamment,
  `camera_is_transitioning()` et `CAMERA_TRANSITION_S = 0,85 s` ; aucun
  changement de `match_state`.
- Aide caméra de l'en-tête mise à jour (`tactique, TV (bord de salle) ou
  derrière le but`).

### 2) REPLAYS ET TEMPS FORTS
- `match_pitch2d` : tampon circulaire `_replay_history` borné
  (`REPLAY_MAX_FRAMES = 180`, `REPLAY_MAX_SECONDS = 2,8 s`) enregistré à chaque
  frame (`_record_replay_frame`, lecture seule) ; `capture_replay()` fige un
  extrait autonome (poses joueurs + ballon, couleurs, libellé) sans référence
  aux entités.
- Libellés : `goal` → `BUT`, `shot` → `OCCASION`, `yellow_card` →
  `CARTON JAUNE`, `red` → `CARTON ROUGE`, `ten_metre` → `COUP FRANC 10 M`.
- `MatchReplayInset` : incrustation QPainter en ralenti (`REPLAY_SPEED = 0,55`)
  sur le terrain (mini-terrain, joueurs cercles/losanges, ballon avec traînée,
  barre de progression, badge REPLAY), auto-masquée en fin de lecture ; enfant
  de `MatchPitchView`, repositionnée au redimensionnement.
- `app.py` : `_schedule_match_replay()` après `log_match_event()` (délais :
  but 760 ms pour laisser le ballon entrer, occasion 320 ms, carton 240 ms),
  `_start_scheduled_replay()`, `_replay_last_highlight()` (bouton `↻ REPLAY`
  dans l'en-tête du terrain). Désactivé en mode Texte, pendant `FINIR` et hors
  match en direct ; annulé au coup d'envoi / à la fin.

### 3) RYTHME DU DIRECT
- File de commentaire (`_commentary_queue`, max 8, timer 220 ms) : les lignes
  de jeu courant restent affichées ≥ 1,1 s avant d'être remplacées, les temps
  forts (`goal`, `shot`, `yellow_card`, `red`, `remplacement`, `coach`,
  `ten_metre`, `injury`…) passent immédiatement devant.
- Liseré de couleur par catégorie sur le ticker ; journal complet inchangé
  dans `commentary_log`.

### 4) REMPLACEMENTS ET CONSIGNES EN DIRECT
- `quick_substitution_candidates()` / `open_live_substitution_menu()` :
  rotations conseillées triées par gain (forme + qualité, bonus poste,
  pénalité gardien), menu `ROTATIONS CONSEILLÉES` + `CHOISIR MANUELLEMENT…`
  déclenché par `REMPLACER` (un clic suffit).
- Dialogue manuel : sortants triés par fatigue croissante, remplaçants triés
  pour le sortant choisi avec le meilleur gain présélectionné, bouton
  `EFFECTUER LE CHANGEMENT` par défaut (Entrée).
- Feedback terrain : `note_event("substitution")` retrouve l'entrant après
  `⇢`, le met en avant (`_action_actor`, `_follow_ent`, `entered_at`) avec
  anneau d'entrée 2,2 s et halo d'équipe ; la 3D affiche son nom et un halo.
- Consignes : `coach_instruction_combo.activated` applique immédiatement la
  consigne sélectionnée (`APPLIQUER` conservé) ; `apply_match_instruction()`
  et `apply_touchline_shout()` passent par `note_event("instruction")` →
  `flash_tactic_feedback()` (halo d'équipe 1,25 s en 2D et 3D) et bandeau
  `CONSIGNE` (`MATCH_ACTION_LABELS` enrichi : instruction, cri, cartons,
  tir à côté).
- `perform_live_substitution()` et rotations automatiques transmettent le nom
  de l'entrant au bandeau/terrain.

### 5) OPTIMISATION 3D / MÉMOIRE GPU
- `_capped_render_size()` plafonne le FBO de super-échantillonnage à
  `MAX_SS_PIXELS = 4 000 000` pixels (~32 Mo RGBA8 + profondeur) ; l'ancien FBO
  est libéré au redimensionnement, le FBO est relâché dans `hideEvent()` et
  les VBO/FBO sont détruits à la fermeture (`release_gpu_resources`,
  `_release_ss_fbo`, `_on_context_destroyed`).
- `gpu_memory_bytes()`, `quality_report()` (palier, finesse, perf lissée, FPS
  estimé, mémoire GPU, pic, taille FBO, caméra), signal `quality_changed` à
  chaque changement de palier ; compteurs d'images et d'uploads.

### 6) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_match_center_live.py` (145 suites au total) :
  caméras/alias/transitions sans mutation, plafond VRAM/paliers/libération,
  tampon et incrustation replay, replay en direct but/occasion/carton + mode
  Texte, file de commentaire, remplacements rapides/menu/dialogue/feedback,
  consignes/cris, charge **10 matchs visuels** (40 maillages, tampon borné).
- Suite complète : `RESULT : ALL OK`, `data/error.log` 0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe JU - Chantier 3 : tactiques et plan de match (28/12/2026)

### 1) ANALYSE ADVERSE ET PLAN CONSEILLÉ
- Constantes `TACTICAL_PRESETS` (5 préréglages, labels courts + valeurs) et
  `COACH_INSTRUCTIONS` (5 consignes du direct réutilisées par le plan auto).
- `recommended_plan_for_style(style)` : recommandation argumentée par famille
  adverse — `possession` → pressing, `pressing` → possession, `contre` →
  possession, `equilibre` → equilibre (conseils + 2 points de vigilance).
- `opponent_match_plan_report(fx=None)` : lit le prochain match (ou `fx`
  fourni), l'identité tactique adverse (`opponent_tactical_identity`),
  formation/pressing/tempo, forme récente (5 matchs), niveau estimé et arme
  principale ; retourne `recommended_preset`, `recommended_title`, `summary`,
  `advice`, `summary_line` et le plan courant. Repli propre sans match.

### 2) DIALOGUE PLAN DE MATCH ET PERSISTANCE
- Bouton `PLAN DE MATCH` dans la ligne de réglages de la page Tactiques (à
  côté de `RÉGLAGES +`, sans changer la hauteur ni la largeur minimale de la
  barre). Tooltip enrichi : conseil adverse + résumé du plan + état AUTO.
- `_build_match_plan_dialog(fx=None)` : en-tête adversaire, analyse et conseil,
  combo de plan de départ, bouton `APPLIQUER LE CONSEIL : …`, case
  `ACTIVER LES AJUSTEMENTS AUTOMATIQUES EN DIRECT`, 3 combos de scénarios
  (`reaction`, `protect`, `final_push`), aperçu vivant et bouton
  `ENREGISTRER LE PLAN` par défaut.
- Persistance `meta.match_plan_config` (`get_match_plan_config`,
  `save_match_plan_config`, normalisation `normalize_match_plan_config`) ;
  défaut `{"auto": False, "reaction": "pressing", "protect": "counter",
  "final_push": "powerplay"}` (aucun changement de comportement du moteur
  tant que l'auto n'est pas activé par le joueur).
- `save_match_plan_config` / `_save_match_plan_from_dialog` : applique le plan
  de départ choisi (préréglage), sauvegarde la config, met à jour le bouton
  et le message `PLAN DE MATCH ENREGISTRÉ …`.
- Avant-match (`start_match`) : ligne tactique + bouton `PLAN DE MATCH` +
  résumé `Plan conseillé …` et plan de départ/AUTO, rafraîchis après fermeture
  du dialogue imbriqué.

### 3) AJUSTEMENTS AUTOMATIQUES EN DIRECT
- `_launch_match_after_confirmation` fige `self._match_plan_runtime`
  (`config`, `triggered`, `active`, `used`) au coup d'envoi.
- `apply_match_instruction(key=None, source_label="")` accepte une clé directe
  (utilisée par le plan) et conserve le flux manuel existant ; statut
  `PLAN AUTO` + log `Plan de match (…)` + bandeau `CONSIGNE` + halo terrain.
- `_evaluate_match_plan()` appelé à chaque tick de `advance_minute()` :
  `final_push` (6 dernières minutes, diff ≤ 0 et ≥ −1), `reaction` (menés :
  −2 ou après la 25e), `protect` (en tête : +2 ou après la 30e) ; une seule
  fois par scénario et par match, jamais pendant le fast-forward, la
  mi-temps/fin ou si une consigne est déjà active (priorité au coach).
- `build_match_report` / `match_report_text` : trace `match_plan` (scénarios,
  minutes, consignes) et ligne `AJUSTEMENTS AUTO : …` dans le rapport.

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_match_plan_tactics.py` (146 suites au total) :
  recommandations par style + normalisation, page Tactiques et bouton,
  dialogue (widgets, conseil 1 clic, sauvegarde/persistance, wrapper accept),
  avant-match (labels/bouton), déclenchements automatiques menés/en tête/fin
  serrée, usage unique, priorité consigne manuelle, rapport, auto désactivé.
- Suites voisines PASS : `test_tactics_futsal_ux`, `test_tactics_render_audit`,
  `test_tactics_layout`, `test_tactical_instructions_ui`, `test_tactics_realism`,
  `test_match_engine_coherence`, `test_engine_balance`, `test_match_center_live`,
  `test_ui_responsive_polish`.
- Isolation des tests : `test_immersion_flow.py` et `test_old_save_boot.py`
  redirigent désormais `OPTIONS_FILE` / `ROSTER_COLS_FILE` vers TEMP (plus de
  dépendance aux options utilisateur, notamment `match_key_moments`).
- Suite complète : `RESULT : ALL OK`, `data/error.log` 0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe JV - Retours match : bande-son v5, buts 8× et mouvements 3D (28/12/2026)

### 1) BANDE-SON DU MATCH ENTIÈREMENT REVUE (immersion.py, AUDIO_VERSION 5)
- 10 WAV locaux : `crowd`, `goal`, `whistle`, `buzzer`, `shot`, `save`, `pass`,
  `post`, `applause`, `ooh`.
- Synthèse retravaillée : foule bouclable 8 s (nappe chaude, respiration lente,
  claps épars, raccord exact), clameur de but organique (formants vocaux +
  claps denses + corne grave `_stadium_horn_chord`, retombée douce, plus de
  fanfare mélodique), sifflet à pois 2,4 kHz adouci, klaxon grave feutré,
  frappe/passe/arrêt/poteau feutrés, applaudissements et « oh » de salle.
- Mixage : `SOUND_GAINS`, `SOUND_VOICES` (2–3 voix superposées), `SOUND_MIN_INTERVAL`,
  `AMBIENCE_GAIN`, normalisation stéréo commune dans `_master`, baisse
  temporaire de l'ambiance sous le but (`_duck_ambience`), `play()` sans
  coupure des sons courts, `set_options()` applique les gains par son.
- App : `SOUND_FOR_CATEGORY` enrichi (passe, faute, 10 m, corner/oh, etc.) et
  anti-mitraillette des micro-sons de passe en 4×/8× / `FINIR` + espacement
  minimal (0,34 s en jeu courant, 0,28 s sifflet).

### 2) BUT EN 8× / MOMENTS CLÉS PLUS LISIBLES
- `ui_components.GOAL_SLOW_MS = 6800` (temps bloqué du but).
- `app.KEY_MOMENT_GOAL_WINDOW_S = 5.8` et `KEY_MOMENT_GOAL_WATCH_MS = 1200` :
  `_reset_key_moment_watch(..., window, watch_interval)` et
  `_key_watch_interval_override` ; `_resume_after_goal()` utilise cette
  fenêtre dédiée (au lieu de 3,2 s / 900 ms), puis `_end_key_moment_watch()`
  rend l'accélération 100 ms.
- Replay de but : délai 950 ms (au lieu de 760) + apparition en fondu 220 ms
  (`MatchReplayInset._shown_at`).
- Transitions 2D ↔ 3D : `MatchPitchView._start_view_fade()` capture l'ancienne
  vue, la pose en voile `QLabel` et l'estompe en 300 ms (OutCubic) avant la
  nouvelle vue ; nettoyé au hide/resize.

### 3) MOUVEMENTS 3D : PASSE, CONTRÔLE, RÉCUPÉRATION (match_pitch2d.py / match_pitch3d.py)
- Modèle visuel : `face_angle` / `turn_lean` lissés (pivot progressif, jamais
  180° en une frame), `run_phase` indexé sur la vitesse réelle, `run_intensity`.
- Passe : `_pass_fx` (départ → point de chute) et `_receive_fx` (instant de
  contrôle du receveur) créés par `note_event("pass")` et `_visual_circulate` ;
  `control_at` posé à l'arrivée.
- Récupération : `_duel` enrichi (`opp`, `started`, `duration` 0,72 s) ; le
  défenseur adverse converge aussi vers le ballon pendant le duel.
- 3D : orientation issue de `face_angle`, buste qui bascule en course/virages,
  geste de passe latéral distinct du tir, appuis fléchis et jambe tendue en
  duel/contrôle, amortissement du receveur ; tracé de passe pointillé au sol
  avec pointe de flèche, halo de contrôle, anneaux de duel au sol.

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_match_sound_motion.py` (147 suites au total) :
  stats des 10 WAV v5 (durées, canaux, peak/RMS/DC/stéréo, boucle foule,
  attaque/retombée du but), anti-mitraillette des sons en direct, but 8×
  (temps bloqué, fenêtre 5,8 s / 1200 ms, fondu 2D/3D), tracé de passe, halo
  de contrôle, convergence des deux joueurs en récupération et orientation
  lissée.
- Suites voisines PASS : `test_audio_options`, `test_match_key_moments`,
  `test_match_3d_gate`, `test_pitch3d_fluidity/quality`, `test_match_pitch2d`,
  `test_match_flow_realism`, `test_match_polish`.
- Robustesse de test : `test_match_engine_coherence.py` force
  `inner._force_animate = True` pendant ses pas manuels (un but au tick 40:00
  laisse sinon la page masquée et le ballon ne bouge plus dans l'assertion).
- Suite complète : `RESULT : ALL OK`, `data/error.log` 0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe JW - Chantier 4 : messagerie et presse (28/12/2026)

### 1) ÉTATS, TRI, PURGE ET ARCHIVAGE
- `DOSSIER_MESSAGE_KINDS` et `INFORMATIONAL_MESSAGE_KINDS` distinguent les vrais
  dossiers en cours des messages d'information. `_message_status_code` et la
  fiche de lecture affichent `PRESSE`, `RAPPORT`, `INFO` au lieu de « À TRAITER »
  ou « EN ATTENTE » pour la presse, les briefs club, rapports et saisons.
- Nouveaux briefs club, anniversaires, messages presse et échos de conférence
  enregistrés en `handled` ; le tri `Prioritaires` se base sur
  `_message_is_actionable` (dossiers en attente ensuite).
- `delete_all_messages` protège les offres actionnables et les dossiers
  `waiting` de `DOSSIER_MESSAGE_KINDS` ; le texte de confirmation distingue
  messages supprimés et dossiers conservés.
- `archive_old_history` laisse partir les informations lues même si leur ancien
  statut était `waiting`/`ready`, mais protège les dossiers en attente.

### 2) RECHERCHE ET HISTORIQUE
- `_fold_search_text` / `_message_search_haystack` : recherche multi-mots sans
  accents sur titre, corps, type, catégorie, expéditeur, adresse, dates,
  joueur, club, journaliste et rédaction.
- `_build_message_archive_dialog` / `open_message_archive` : historique moderne
  sans emoji, recherche, liste expéditeur/type/date, lecture détaillée avec
  dates de réception et d'archivage.

### 3) PRESSE SIGNÉE ET MÉMOIRE DES JOURNALISTES
- `_press_journalist_for` (déterminisme stable), `_insert_media_message` :
  chaque article porte `journalist`, `outlet`, `style`, `relation`,
  `article_type` et son expéditeur réel (`journaliste@redaction.fm`, slugs).
- `_generate_media_preview` : article « Avant-match » la veille des rencontres
  du club (option `msg_media`), avec relation presse, buteur en forme et
  dédoublonnage par date.
- `_queue_press_echo` : compte rendu signé avec rédaction, journaliste, ton,
  citations, relation libellée et statut `handled`.
- `_press_relation_label` (`Bienveillante`, `Favorable`, `Neutre`, `Fragile`,
  `Hostile`) ; `_journalist_relation` / `_apply_journalist_delta` persistent la
  confiance par journaliste (`press_journalist_*`, départ 50), mise à jour à
  chaque réponse de conférence et affichée dans le fil de la conférence.
- Fiche article : blocs `SIGNATURE`, `RÉDACTION`, `RUBRIQUE`, `RELATION PRESSE`.

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_messaging_press_polish.py` (148 suites au total) :
  états et tri, purge protectrice, recherche enrichie, article signé,
  avant-match dédoublonné, relation et libellés, mémoire des trois journalistes
  en conférence, archivage ciblé et historique recherchable.
- Suites voisines PASS : `test_messagerie`, `test_message_badges`,
  `test_messaging_ui`, `test_messaging_audit`, `test_messaging_smooth`,
  `test_messaging_texts`, `test_new_features`, `test_press_conference`,
  `test_staff_delegations`, `test_staff_delegations_extended`,
  `test_dialog_mouse_events`.
- Suite complète : `RESULT : ALL OK`, `data/error.log` 0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe JX - Chantier 5 : transferts, marché et agents (28/12/2026)

### 1) AGENTS DE JOUEURS (`agents.py`)
- `agent_for(player)` : profil déterministe par joueur (nom, agence, style
  exigeant / ferme / négociateur / arrangeant / opportuniste, patience,
  facteurs salaire et indemnité).
- `get_relation` / `set_relation` / `adjust_relation` persistent la confiance
  dans `meta` (`agent_relation_<id>`, départ 50) ; `salary_expectation` et
  `fee_factor` modulent les exigences selon le style et la relation.
- `app.py` : panneau marché avec ligne agent (`market_agent_label`), relation
  mise à jour lors des contre-offres / refus / signatures, attente salariale
  ajustée sur les négociations de transfert et de joueur libre, et rappel de
  l'agent dans le dialogue de prolongation.

### 2) NÉGOCIATIONS PLUS RICHES
- **Paiement échelonné** : `submit_market_offer(..., installments=1..3)` ;
  nouvelle table `transfer_installment` (schéma `app.py` + `db.py`) ; première
  part débitée/créditée à la signature, échéances suivantes payées par
  `process_transfer_installments` (appelé chaque jour) avec écritures
  `finance_tx` et news.
- **Clause de revente négociée** : `clause_pct` (0–25 %) stockée dans
  `meta.transfer_clause_<id>` lors d'un achat ; `_apply_negotiated_clause`
  reverse le pourcentage au club vendeur d'origine lors de la revente, en plus
  de la clause de formation existante.
- **Échange** : `swap_player_id` dans l'offre ; sa valeur (90 % de la valeur
  marchande) entre dans l'évaluation du prix demandé, et le joueur rejoint le
  club vendeur à l'accord (historique, effectif, dossiers clôturés).
- **Prêt avec option d'achat** : colonne `player.loan_option_price` ;
  `request_loan(..., option_price=...)`, `loan_engine.request_loan_out(...,
  option_price=...)`, dialogue « PRÊT + OPTION D'ACHAT » dans le panneau
  marché, bouton « LEVER L'OPTION D'ACHAT » dans l'onglet Prêts et
  `exercise_loan_option` ; en fin de saison `return_outgoing_loans` exerce
  l'option sortante si le club emprunteur peut la payer.

### 3) MARCHÉ, CONCURRENCE ET SHORTLIST
- `transfer_window_info` : phase, date de fermeture/réouverture et compte à
  rebours (`J-36` / `J-78`) affichés dans l'en-tête du marché.
- `market_rival_clubs` : clubs IA crédibles listés dans le payload d'offre
  (`rival_ids`, `rival_interest`) et rappelés dans le corps du message.
- `process_shortlist_alerts` : alertes `shortlist_alert` (valeur en hausse ou
  en baisse ≥ 12 %, connaissance +25 points) sans doublon, catégorie Scouting.
- `shortlist_compare_html` / `open_shortlist_compare_dialog` + bouton
  « COMPARER LA SÉLECTION » : club, poste/âge, niveau estimé, connaissance,
  valeur/prix, écart, agent et confiance agent.

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_transfer_market_agents.py` (149 suites au total) :
  agents stables/exigences/relation, fenêtre lisible et panneau marché,
  achat en 3 échéances + clause 15 %, échange, prêt entrant avec option levée
  et prêt sortant avec option exercée en fin de saison, alertes et comparatif
  shortlist, concurrence IA.
- Suites voisines PASS : `test_transfer_system_audit`,
  `test_transfer_competition`, `test_transfer_contracts`,
  `test_transfer_window_deferral`, `test_precontract_negotiation`,
  `test_precontract_season`, `test_loans`, `test_loan_tracking`,
  `test_loan_profiles`, `test_wonderkid_poaching`, `test_market_columns`,
  `test_market_sort`, `test_shortlist_cleanup`, `test_transfer_scouting_ui`,
  `test_ui_labels_clean`.
- Suite complète : `RESULT : ALL OK`, `data/error.log` 0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe JY - Chantier 6 : académie et formation (28/12/2026)

### 1) PARCOURS DES JEUNES : FICHE DÉDIÉE, PLAN ET TUTEUR (`academy_plus.py`)
- `academy_plus.py` (pur, sans Qt ni base) : `YOUTH_PLANS` (`equilibre`,
  `technique`, `physique`, `mental`) avec poids d'attributs, bonus de
  progression (+2,5 à +3 %), `apply_plan_to_weights`, `plan_growth_bonus`,
  `TUTOR_MIN_AGE = 24`, `tutor_growth_bonus` (+4 %), `promotion_mood` et
  `promotion_status` (`Pépite confirmée`, `Réussite`, `En formation`,
  `Départ / échec`, `Promotion dispersée`).
- `app.py` : `academy_youth_pathway_profile` lit `meta.youth_plan_<id>` /
  `meta.youth_tutor_<id>` et valide le tuteur (club 1, non libre, non retraité,
  âge ≥ 24, autre joueur) ; `save_youth_pathway` persiste les deux clés ;
  `process_player_development` applique réellement les poids du plan (jeunes
  ≤ 21 ans du club 1) et les bonus de progression plan + tuteur.
- Page Académie : bouton `PARCOURS` à côté du tableau des jeunes (double-clic
  sur une ligne), `academy_youth_path_btn` activé dès qu'un jeune existe ;
  `_build_youth_pathway_dialog` / `open_youth_pathway_dialog` : avatar,
  poste/âge/stade (`DÉCOUVERTE`, `PROGRESSION`, `PRÉ-GROUPE`, `SENIOR`),
  étoiles niveau/potentiel, tuteur (liste des seniors du club), plan de
  progression avec description/bonus, projection du prochain point d'attribut
  (`format_development_eta`), statut du prêt formateur
  (`loan_engine.loan_out_block_reason`) et bouton `PRÊTER CE JEUNE` (ouvre
  `open_loan_out_dialog`).

### 2) PROMOTIONS NARRATIVES ET COMPARAISON AUX ATTENTES
- `process_academy_intake` enregistre `meta.academy_promo_report_<saison>`
  (humeur `Année faste` / `Génération équilibrée` / `Année creuse`, note du
  centre, attentes `talent`/`solid`/`raw`, `class_shift`, boost, joueurs avec
  id/nom/poste/potentiel) ; la news de promotion ajoute l'humeur et les talents
  17+ observés contre le pourcentage attendu.
- `academy_promotion_narratives` calcule le bilan courant (joueurs encore au
  club, niveau max, statut, ton) ; la page affiche `academy_promo_narrative`
  (3 derniers bilans) dans le panneau des promotions, visible dès qu'un
  rapport existe et masqué sinon (garde-fou `test_academy_facility`).

### 3) CENTRE DE FORMATION PLUS LISIBLE
- `academy_projection_table` : projection pour les 8 niveaux (note estimée
  = 20 + 8 × (niveau − 1) + autres piliers, chances 17+/solide/brut via
  `academy_potential_outlook`, facteur académie 0,63 → 0,94, facteur U18).
- Page : `academy_projection_label` (niveau courant → note/17+, niveau
  suivant, plafond niveau 8) et `academy_dev_bonus_label` (bonus cumulés des
  projets : progression jeunes +x %, détection +y, projets livrés niveau n/3,
  effets de la note).

### 4) ÉQUILIBRE DU PETIT CLUB (ÉQUILIBRE PLUS RÉGULIER)
- `PROMOTION_STABILITY_AIDE = {6: 110000, 5: 180000, 4: 260000, 3: 360000,
  2: 520000}` et `award_promotion_stability(conn, club_id, old_division,
  new_division, season)` : verse l'enveloppe au club promu (budget), trace
  `meta.promotion_stability_<club_id>`, écrit une ligne `finance_tx`
  « Performance » et une news pour le club 1. Appelé dans
  `process_season_transition` pour chaque `kind == "promotion"` ; zones de
  montée/descente inchangées (top 2 / bottom 2).
- `rapports_tests/simulate_career.py` : drapeau `promo_grace` détecté au début
  de saison via `club_honours` (`kind='promotion'`, saison précédente) ; en
  première saison après montée, `budget_allowance` réserve moins (réserve
  max(25 k€, 1,25 × masse salariale), 72 % du budget) et `try_facility` gèle
  les chantiers secondaires pour orienter l'effectif.
- Simulation ciblée TEMP (`petit_equilibre`, 10 saisons, `out_root` temporaire,
  0 erreur, error.log 0 o) : L6→L6→L6→L5→L6→L6→L6→L6→L6→L6 ; plus
  d'alternance L5/L6 ni de montée éclair (une seule montée, saison 3), niveau
  moyen du club 9,25 → 11,09. Les rapports officiels de `rapports_tests/` n'ont
  pas été écrasés.

### 5) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_academy_pathway.py` (150 suites au total) :
  parcours jeune (plan, tuteur validé/invalide, fiche, prêt), effet réel
  plan + tuteur sur le développement (1,659 → 1,778), rapport/narratif de
  promotion et comparaison attentes, projections 1→8 et bonus projets,
  enveloppe de maintien (club 1 + IA, budget, finance_tx, meta, news),
  mini-simulation 18 semaines sans dépasser le plafond.
- Suites voisines PASS : `test_academy_facility`, `test_academy_options`,
  `test_academy_development`, `test_academy_pipeline`, `test_academy_project`,
  `test_academy_realism`, `test_academy_balance`, `test_squad_balance`,
  `test_competitions_audit`, `test_new_features`, `audit_gameplay.py`.
- Suite complète : **150/150 PASS**, `RESULT : ALL OK`, `data/error.log`
  0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe JZ - Chantier 7 : staff et entraînement (28/12/2026)

### 1) PLANS D'ENTRAÎNEMENT : SEMAINES TYPES, CHARGE PAR JOUEUR, ALERTES
- `staff_plus.py` (pur, sans Qt ni base) : `clean_pattern`, `template_summary`
  (séances et charge /20), `parse_templates` / `dump_templates`,
  `upsert_template`, `delete_template`, `validate_template_name`
  (3–32 caractères, doublon interdit, limite 8 modèles),
  `player_load_index` (charge selon charge d'équipe, âge et forme),
  `player_load_alert` (`BLESSÉ`, `FATIGUE`, `SURCHARGE`, `CHARGE HAUTE`,
  `VIGILANCE`, `JEUNE`, `OK` + conseil), `team_player_loads` et
  `alerts_summary`.
- `app.py` : bouton `SEMAINES TYPES` (`training_templates_btn`) et dialogue
  `_build_training_templates_dialog` / `open_training_week_templates_dialog` ;
  `save_training_week_template`, `apply_training_week_template` (jours futurs
  non terminés uniquement), `delete_training_week_template`,
  `list_training_week_templates` ; persistance `meta.training_week_templates`.
- Onglet Individuel : jauge `CHARGE` + statut + conseil par carte, pastille
  `training_indiv_alert` (`ALERTES : n`) ; `training_alerts_info` et bandeau
  `training_feedback` listant les alertes de la semaine.

### 2) DÉLÉGATIONS : COMPTE-RENDU HEBDOMADAIRE
- `build_delegation_report` compile les tâches actives (adjoint, séances
  d'entraînement, tarif de billetterie, cibles ajoutées en shortlist).
- `process_delegation_weekly_report` publié chaque lundi dans la boucle
  quotidienne (après les délégations automatiques) : message `club_news`
  « Compte-rendu du staff », marqueur `meta.delegation_report_week` (sans
  doublon), dernier bilan `meta.delegation_report_last`.
- Onglet DÉLÉGATIONS : panneau `DERNIER COMPTE-RENDU`
  (`delegation_report_label`) mis à jour par `_refresh_staff_delegations`.

### 3) STAFF : FICHES DE RÔLE, EFFETS CHIFFRÉS, FORMATION CONTINUE
- `staff_plus.STAFF_ROLE_MISSIONS` : missions concrètes des 8 rôles.
- Page Personnel du club : panneau `FICHE DE RÔLE` dans le conteneur défilable
  (sélecteur `staff_role_combo`, titre/statut, missions, effets chiffrés
  actuel → niveau suivant + salaire, formation continue avec coût/durée/note
  et compteur de formations suivies) via `_refresh_staff_role_sheet`.
- `process_staff_training` incrémente `meta.staff_formations_done_<rôle>` à
  chaque niveau terminé (news et salaire revalorisé inchangés).

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_staff_training_workshop.py` (151 suites au
  total) : semaines types (validation, sauvegarde, application 7 jours avec
  jour terminé préservé, suppression, limite), charge/alertes par joueur
  (module + cartes + bandeau), fiches de rôle (8 rôles, effets actuel/suivant)
  et formation continue (niveau +1, compteur, news), compte-rendu du lundi
  sans doublon (adjoint, entraînement, billetterie, veille) et absence de
  rapport sans tâche déléguée.
- Suites voisines PASS : `test_training_balance`, `test_training_ui`,
  `test_training_visuals`, `test_staff_audit`, `test_staff_ui`,
  `test_staff_delegations`, `test_staff_delegations_extended`,
  `test_ui_responsive_polish`, `test_ui_labels_clean`, `test_daily_loop`,
  `test_messagerie`, `test_message_badges`, `test_messaging_*`.
- Suite complète du chantier 7 : 150/151 au run initial, seul
  `test_wonderkid_poaching.py` a échoué sur son échantillonnage `RANDOM()`
  (test rendu déterministe en isolant la pépite dans le marché IA) ; validé
  dans la suite complète 152/152 ci-dessous, `data/error.log` 0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe KA - Chantier 8 : économie et infrastructures (28/12/2026)

### 1) TABLEAU DE BORD FINANCIER ET ALERTES (`economy_plus.py`)
- `monthly_breakdown` (recettes/dépenses/net et catégories par mois),
  `month_label`, `months_to_season_end`, `budget_forecast`,
  `finance_alerts` (`negative`, `runway`, `deficit`, `payroll`, `forecast`).
- `finance_dashboard_data(conn=None)` assemble les 6 derniers mois, l'estimation
  mensuelle (`estimate_monthly_finance`), la projection fin de saison et les
  alertes ; `_build_finance_dashboard_dialog` / `open_finance_dashboard`
  affichent le tableau mensuel, la synthèse prévisionnelle et les alertes.
- Vue d'ensemble Finances : bouton `TABLEAU DE BORD MENSUEL`
  (`finance_dashboard_btn`) et badge d'état `finance_alert_badge` mis à jour par
  `refresh_finance_visuals`.

### 2) NOUVEAUX LEVIERS D'EXPLOITATION
- **Billetterie dynamique** : `dynamic_ticket_price`, bouton
  `PRIX DYNAMIQUE` (`fin_dynamic_btn`), `toggle_dynamic_ticket_pricing`,
  `apply_dynamic_ticket_price` (appelé chaque jour, une seule application par
  rencontre via `meta.dynamic_price_fixture`) ; le prix conseillé affiché dans
  l'Exploitation devient dynamique quand l'option est active.
- **Abonnements saison** : `suggested_season_ticket_price`,
  `season_ticket_offer`, carte dans `LEVIERS DE DÉVELOPPEMENT`
  (`fin_season_ticket_spin`, `fin_season_ticket_preview`,
  `fin_season_ticket_btn`, `fin_season_ticket_status`) et
  `launch_season_ticket_campaign` (recette immédiate, catégorie
  `Abonnements`, `meta.season_ticket_*`, confiance supporters +5, unique par
  saison).
- **Boutique en ligne** : `online_shop_weekly`, `division_cost`, bouton
  `fin_shop_online_btn` et `open_online_shop` (lancement payant 30 k€ dégressif
  si boutique construite, `meta.shop_online`) ; `process_facility_revenue`
  ajoute les ventes web du lundi et `estimate_monthly_finance` les intègre aux
  revenus prévisionnels.
- **Événement de la salle** : `events_gala_offer`, bouton `fin_gala_btn` et
  `organize_events_gala` (gala unique par saison si salle d'événements,
  `meta.events_gala_season`, catégorie `Événements`).

### 3) PLANIFICATION DES CHANTIERS ET IMPACT SPORTIF
- `economy_plus` : `parse_facility_plan`, `dump_facility_plan`,
  `facility_plan_add`, `facility_plan_move`, `facility_plan_remove` (8 entrées
  max, ordre = priorité).
- `app.py` : `_facility_upgrade_catalog` (catalogue coûts/durées/verrous),
  `_facility_impact_details` (impact **sportif** et **recettes** chiffré pour
  chaque bâtiment/service), `facility_plan_items`, `add_facility_plan_item`,
  `move_facility_plan_item`, `remove_facility_plan_item`,
  `_build_facility_plan_dialog` / `open_facility_plan_dialog`.
- Bouton `PLAN • n` (`facility_plan_btn`) dans le bandeau de pilotage
  Infrastructure → Gestion ; persistance `meta.facility_plan`.
- `auto_start_planned_projects(conn,current_date)` appelé par
  `process_facility_projects` : lance le premier chantier planifié faisable
  (place et budget disponibles), débite le budget, inscrit `facility_project`
  et `finance_tx`, publie une news, retire les entrées périmées et conserve
  les suivantes en attente.

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_economy_infrastructure_plus.py` (152 suites au
  total) : module pur (mensuel, prévisionnel, alertes, leviers, plan),
  tableau de bord et badge d'alerte, prix dynamique (bascule, tarif, marqueur),
  abonnements (campagne unique, recette, supporters +5), boutique en ligne
  (lancement, ventes hebdomadaires, estimation), gala (salle requise, net,
  unique par saison), plan de chantiers (catalogue, priorités, dialogue,
  auto-lancement, place libérée, budget insuffisant, entrée périmée,
  intégration livraison → lancement).
- Test `test_wonderkid_poaching.py` stabilisé (marché IA isolé sur la pépite
  ciblée pour éviter l'échantillonnage aléatoire `RANDOM()`).
- Suites voisines PASS : `test_finance_exploitation`, `test_finances_audit`,
  `test_finance_sponsors_ui`, `test_economy_growth`, `test_facility_gestion_fit`,
  `test_facility_gestion_actions`, `test_facility_new_buildings`,
  `test_facility_project_repair`, `test_facility_arena_repair`,
  `test_ui_responsive_polish`, `test_ui_labels_clean`, `test_daily_loop`,
  `audit_scenarios`.
- Suite complète : **152/152 PASS**, `RESULT : ALL OK`, `data/error.log`
  0 octet.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ; aucun
  `.exe` reconstruit.

## Annexe KB - Moteur de rendu 3D réaliste, Phase 3 (29/12/2026)

### 1) ARCHITECTURE ET MODULES (`match_render/`)
- Audit Phase 1 et choix ModernGL validés (backup
  `code_backups/backup_20261229_182630_pre_3d_modern`) ; `moderngl 5.13.0`
  et `glcontext 3.3.0` installés, `requirements.txt` complété avec
  `moderngl>=5.10` et `numpy>=1.26`.
- Modules découplés : `math3d.py` (matrices numpy, `rotation_axis`,
  `look_at`, `perspective`, `ortho`, `orient_z_to`), `frame.py`
  (`MatchFrame` immuable en lecture seule depuis `Pitch2DWidget`),
  `camera.py` (`MatchCamera` 3 vues TV + 3 vues cinéma, alias, transitions
  amorties, réalisateur, `shadow_light_matrix`), `assets.py` (meshes salle,
  tribunes, public, filets, LED, faisceaux ; textures PBR procédurales sol
  2048×1024, LED 1024×64, ballon 512×256), `shaders.py` (GLSL 330 : PBR,
  ombres PCF, ombre instanciée, FX additifs, post ACES/gamma/vignette),
  `characters.py` (`InstanceWriter` 23 floats, joueurs/arbitres instanciés
  ~350 instances, animations procédurales), `renderer.py`
  (`ModernRenderer` : shadow map, cible HDR RGBA16F, post vers FBO Qt,
  comptabilité VRAM, libération), `view.py` (`ModernPitch3DView`, timer
  60 Hz, qualité adaptative 3 paliers, signaux, API compatible overlay).

### 2) INTÉGRATION ET COMPORTEMENT
- `MatchPitchView` essaie `from match_render import ModernPitch3DView` par
  défaut ; `FM2027_LEGACY_3D=1` force le moteur legacy `Pitch3DView`.
  `Pitch3DOverlay` reste compatible (`model`, `frame_tick`, `gl_ok`,
  `project`, `entity_world_pos`) ; en mode moderne l'overlay n'ajoute plus
  halos/vignette/sponsors peints (déjà rendus en 3D), ce qui double la
  fluidité avec HUD (~40 fps au lieu de ~22 fps).
- Rendu : éclairage PBR + 2 lumières de salle, ombres PCF, sol vert à bandes
  et lignes, panneaux LED orientés (texte lisible), public instancié, buts
  et filets, faisceaux additifs, ballon texturé roulant, FX action/passe/
  duel/confettis. Personnages lisses par capsules/sphères instanciées avec
  maillots, manches, chaussettes, crampons, gants, cheveux et animations
  (course, frappe, passe, duel, réception, plongeon, célébration).
- Caméras : `TACTIQUE`, `TV`, `DERRIÈRE LE BUT` + `PANORAMIQUE`, `BALLON`,
  `CÉLÉBRATION` ; projection `project()` compatible tests/overlay.
- Qualité adaptative basée sur l'intervalle réel entre images (30 images
  > 20 ms → palier +1, 240 images < 12 ms → palier −1), plafond de rendu
  4 Mpx, `quality_report()` enrichi (`cpu_ms`, `scene_builds`,
  `scene_build_ms`), libération GPU à la fermeture.
- Mesures sonde native (Intel UHD Graphics, OpenGL 4.6, 1280×720) :
  ~60 fps hors overlay, ~40 fps avec HUD complet, 3,6 ms CPU/image,
  ~38–42 Mo GPU ; scène construite en ~450 ms au premier rendu.
- Repli 2D automatique conservé (échec init/rendu, contexte détruit, hors
  écran) ; `match_state` jamais modifié par le rendu.

### 3) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_modern_render_phase3.py` (153 suites au
  total) : `MatchFrame` immuable/lecture seule, caméras et transitions,
  assets PBR, personnages instanciés, qualité adaptative/plafond de pixels,
  rendu natif ModernGL (palettes, vert du terrain, projecteurs, caméras,
  VRAM, libération) ou repli 2D vérifié, `data/error.log` 0 octet.
- Suites voisines PASS : `test_pitch3d.py` (rendu natif, 74+ palettes),
  `test_match_3d_gate.py`, `test_match_center_live.py`,
  `test_pitch3d_quality.py`, `test_pitch3d_fluidity.py`.
- Documentation : `ARCHITECTURE_3D.md` créé ; `README.md` mis à jour
  (prérequis, architecture, section Phase 3, 153 suites).
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ;
  `data/game_options.json` inchangé ; aucun `.exe` reconstruit.

## Annexe KC - Moteur de rendu 3D réaliste, Phase 4 (29/12/2026)

### 1) PERSONNAGES SKINNÉS ET PIPELINE GLTF (`match_render/`)
- Backup préalable : `code_backups/backup_20261229_190913_pre_3d_phase4`.
- `humanoid.py` : maillage humanoïde unique procédural (1 808 sommets,
  2 878 triangles, 17 os, 4 influences/sommet, poids normalisés) par sections
  anatomiques profilées (torse/ceinture/col/cou, tête avec nez, oreilles, yeux
  et chevelure, bras/manches/avant-bras/mains avec pouce, jambes avec short
  et bande, chaussettes, chaussures et semelles, brassard de capitaine) ;
  10 matières par sommet (peau, cheveux, maillot, short, chaussettes,
  chaussures, finitions, gants, semelle, brassard) résolues par uniformes de
  kit. Remplace les capsules/sphères instanciées (conservées en repli).
- `gltf.py` : pipeline glTF 2.0 / GLB minimal sans dépendance : export/import
  du personnage skinné (POSITION, NORMAL, TEXCOORD_0 = id de matière,
  JOINTS_0, WEIGHTS_0, indices, skin 17 os avec `inverseBindMatrices`,
  nœuds hiérarchiques) ; validation stricte (en-tête, accesseurs, squelette
  canonique, poids) ; `assets/models/humanoid.glb` (115 544 octets) généré
  par `export_humanoid_glb()` et chargé en priorité par le renderer, repli
  procédural si absent/corrompu. Aller-retour exact vérifié par les tests.
- `humanoid_anim.py` : animation squelettique vectorisée en batch numpy
  (17 triplets d'angles + racine par personnage → matrices d'os colonne-
  majeur), ~0,8 ms par image pour 12 personnages. Poses : repos avec
  respiration, course/sprint (foulée, genoux, bras opposés, inclinaison,
  rebond, torsion), passe, frappe, duel, contrôle, gardien en garde et
  plongeon latéral (corps incliné/abaissé), célébration bras levés, arbitre
  en noir/jaune.
- `shaders.py` / `renderer.py` : skinning 100 % GPU (`SKIN_VERT`/`SKIN_FRAG`
  et `SKIN_SHADOW_VERT`, tableau `uBones[17]`, 10 uniformes de couleurs de
  kit, rim light et occlusion douce) ; un tirage par personnage (joueurs +
  arbitres, IBO indexé), passe d'ombre skinnée ; repli automatique sur les
  instances Phase 3 si le pipeline skinné échoue. `quality_report()` expose
  `skinned`, `character_source`, `character_vertices`, `character_triangles`.

### 2) PHYSIQUE VISUELLE DU BALLON (`ball_physics.py`)
- Gravité 9,81 m/s², rebond amorti (restitution 0,52) déclenché sur les
  impacts détectés, avance prédictive bornée (≤ 0,26 m) sur les ballons
  rapides, effet de courbe type Magnus borné (≤ 0,10 m), traînée de vitesse
  additive (14 points max), écrasement au rebond, anneau de rebond, rotation
  de roulement ; resynchronisation propre sur téléportation (> 4 m ou dt
  > 0,2 s). Écart au ballon simulé borné, `match_state` jamais modifié.
- Branché dans `renderer.py` (`_ball_model`, FX traînée/rebond) ; tests dédiés
  sur fonctions pures et scénarios.

### 3) PERFORMANCE ET TESTS
- Sonde native (Intel UHD Graphics, OpenGL 4.6, 1280×720) : ~62 fps avec ou
  sans HUD complet (contre ~40 fps avec HUD en Phase 3), ~3,8–6,5 ms CPU par
  image, ~41,9 Mo GPU ; 12 personnages animés en ~0,8 ms.
- Nouvelle suite `tests/test_modern_render_phase4.py` (154 suites au total) :
  en-tête GLB, skin 17 os, attributs skinnés, aller-retour exact, rejets des
  GLB invalides/squelettes incomplets, qualité du maillage (matières,
  normales, poids, bornes), invariance des pivots, animations distinctes
  (repos/course/frappe/plongeon/célébration), budget CPU, physique ballon
  (gravité, rebond, avance bornée, traînée, téléportation), rendu natif avec
  personnages GLB skinnés ou repli 2D vérifié, `data/error.log` 0 octet.
- Suites voisines PASS : `test_modern_render_phase3.py`, `test_pitch3d.py`,
  `test_match_3d_gate.py`, `test_match_center_live.py`,
  `test_pitch3d_quality.py`, `test_pitch3d_fluidity.py`.
- Documentation : `README.md` (section Phase 4, 154 suites, asset GLB),
  `ARCHITECTURE_3D.md` (modules, flux, performances, feuille de route
  Phases 5–6), `ETAT.md` (présente annexe).
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ;
  `data/game_options.json` inchangé ; aucun `.exe` reconstruit.

## Annexe KD - Moteur de rendu 3D réaliste, Phase 5 (29/12/2026)

### 1) RÉALISATION TV AUTOMATIQUE (`match_render/director.py`, `camera.py`)
- Backup préalable : `code_backups/backup_20261229_194449_pre_3d_phase5`.
- `TVDirector` : sélection automatique du plan à chaque frame — but →
  `DERRIÈRE LE BUT` puis `CÉLÉBRATION` (bascule à ~1 s de la fin du flash),
  tir/plongeon ou ballon dans le dernier tiers (|x| > 14,5) → `DERRIÈRE LE BUT`
  ou `BALLON`, duel/passe/contrôle → `BALLON`, plan d'ensemble `PANORAMIQUE`
  périodique (> 21 s depuis le dernier, 2,8 s), sinon `TV`. Prioritaires et
  durées minimales de plan (tv 2,1 s, panoramique 2,6 s, ballon/but 1,5 s,
  célébration 1,4 s), tolérance de coupe anticipée à 0,45 s vers un plan plus
  prioritaire, mémoire de tir 1,25 s, historique borné à 64 entrées.
- `MatchCamera` : nouveau mode `realisation` (« RÉALISATION TV », alias
  `auto`, `réalisateur`, `director`…), `active_shot()`, `is_director_mode()`,
  `director_report(now)`, `cycle_tv_camera()` (4 vues : tactique → TV → but →
  réalisation TV) ; `cycle_camera()` historique conserve son cycle à 3 vues.
  En mode réalisation, `update()` interroge le réalisateur et `_targets()`
  utilise le plan actif ; les autres modes manuels restent inchangés.
- `ModernPitch3DView` : `cycle_tv_camera`, `active_shot`, `is_director_mode`,
  `director_report`, rapport enrichi (`active_shot`). `MatchPitchView` :
  façade `cycle_tv_camera`, `active_shot`, `director_report`. Bouton
  `CAMÉRA` de l'application : cycle 4 vues en 3D moderne (3 vues pour le
  legacy), info-bulle mise à jour.

### 2) POST-TRAITEMENT AVANCÉ ET PROFILS GRAPHIQUES
- `shaders.py` : `BRIGHT_FRAG` (hautes lumières 4 taps, seuil doux 0,86),
  `BLUR_FRAG` (gaussien séparable 5 taps), `POST_FRAG` refondu (bloom additif
  optionnel + ACES + gamma + vignette + contraste + FXAA-lite 5 taps sur
  arêtes + grain filmique animé `hash12`).
- `renderer.py` : programmes/VAO bright et blur, cibles bloom quart de
  résolution RGBA16F (ping-pong A/B) allouées avec les cibles de rendu,
  libérées avec elles et comptées dans la VRAM ; 2 itérations de flou en
  palier 0, 1 en palier 1, coupé en palier 2 ; FXAA activé en paliers 0/1 ;
  rapport `_last_post` (`bloom`, `bloom_strength`, `fxaa`, `grain`,
  `quality`) exposé dans `quality_report()["post_fx"]`. En replay, la
  physique prédictive du ballon est court-circuitée (frame synthétique).
- `view.py` : profils `set_quality_profile()` — `auto` (adaptatif),
  `cinema`/`qualite` (palier 0 verrouillé, bloom 0,50), `equilibre`
  (palier 1), `performance` (palier 2, sans bloom ni FXAA) ; compteurs
  d'adaptation remis à zéro au changement de profil ; rapport `profile` et
  `quality_locked`.
- Sonde native (Intel UHD Graphics, 1280×720) : ~62–63 fps sur tous les
  paliers et avec HUD complet, ~42 Mo GPU.

### 3) REPLAY 3D EN RALENTI (`match_render/replay3d.py`, vue, overlay, app)
- `build_replay_frame(base, clip, rel, now)` : interpolation temporelle des
  images du clip visuel (`capture_replay`) — balle (position, hauteur, vitesse,
  traînée), joueurs (positions monde, vitesses, orientation, phase/intensité
  de course, statut affiché), arbitres, `extra["replay"]=True`, effets et
  célébrations neutralisés ; `replay_duration(clip)` = `span / speed`.
- `ModernPitch3DView` : `play_replay(clip)`, `stop_replay()`,
  `replay_active()`, `replay_progress()`, `replay_label()`, signal
  `replay_changed` ; caméra `CÉLÉBRATION` pour un but sinon `BALLON`,
  restauration du mode caméra précédent à la fin (auto ou manuelle) ; arrêt
  du replay à la fermeture/masquage, au changement de mode ou de caméra ;
  interpolation/image interpolée rendue avec l'horloge courante.
- `MatchPitchView` : façade `play_replay_3d(clip)`, `stop_replay_3d()`,
  `replay_active()` ; arrêt automatique lors d'un repli 2D ou d'un passage
  2D/texte.
- `Pitch3DOverlay` : pendant le replay 3D, masque les badges joueurs, la
  phase et le popup de but, et affiche l'incrustation TV « ● RALENTI » +
  libellé du temps fort + barre de progression dorée (score/ambiance
  conservés).
- `app.py` : `_start_scheduled_replay`, `_replay_last_highlight` et
  `_cancel_match_replay` tentent d'abord le replay 3D quand la vue 3D est
  active (`effective_mode == "3d"`), sinon le replay 2D existant reste
  utilisé (aucune régression hors écran/2D).

### 4) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_modern_render_phase5.py` (155 suites au total) :
  règles et hystérésis du réalisateur, caméra `RÉALISATION TV`/alias/cycle
  4 vues, replay 3D pur (interpolation, vitesses, traînée, bornes, frame de
  base intact), profils graphiques verrouillés/adaptatifs, vue native
  (bloom/FXAA selon palier, réalisateur, replay 3D avec incrustation, arrêt
  auto/manuel et changement de mode), `data/error.log` 0 octet.
- Suites voisines PASS : `test_modern_render_phase3.py`,
  `test_modern_render_phase4.py`, `test_pitch3d.py` (rendu natif),
  `test_match_3d_gate.py`, `test_match_center_live.py` (replay 2D inchangé),
  `test_pitch3d_quality.py`, `test_pitch3d_fluidity.py`,
  `test_ui_responsive_polish.py`.
- Documentation : `README.md` (section Phase 5, 155 suites),
  `ARCHITECTURE_3D.md` (modules director/replay3d, post-traitement, flux,
  performances, feuille de route Phase 6), `ETAT.md` (présente annexe).
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ;
  `data/game_options.json` inchangé ; aucun `.exe` reconstruit.

## Annexe KE - Moteur de rendu 3D réaliste, Phase 6 : finition et performance (29/12/2026)

### 1) OPTIMISATIONS (`camera.py`, `renderer.py`)
- Backup préalable : `code_backups/backup_20261229_201212_pre_3d_phase6`.
- `MatchCamera` : la matrice d'ombre de la lumière principale (fixe) est
  calculée une seule fois à l'initialisation (`_compute_shadow_light_matrix`
  → `_shadow_vp_cache`) puis renvoyée par `shadow_light_matrix()` ; plus de
  recalcul (2×/image auparavant).
- `ModernRenderer` : cache d'uniformes de couleurs de kit
  (`_char_color_cache` + `_set_char_colors(prog, colors)`) — 10 écritures au
  premier tirage, 0 si les couleurs n'ont pas changé, ~12 écritures/image
  contre 140 auparavant (14 personnages × 10 matières).
- `_build_fx_mesh` : grille plate de tuples convertie en un seul
  `np.asarray(float32)` (au lieu d'un `np.zeros` par triangle + `vstack`) ;
  anneaux, traînée, rebond et confettis inchangés au rendu (336 sommets de
  base, 510 avec traînée/rebond), ~0,4 ms/image.
- Gains mesurés (sonde native, 1280×720, Intel UHD) : rendu CPU total
  ~3,0 ms → ~2,2–2,3 ms par image ; frame ~0,2 ms ; animation 12 personnages
  ~0,7–0,8 ms ; ~62–63 fps sur tous les paliers et avec HUD ; scène et VRAM
  stables (aucune reconstruction de scène par frame).

### 2) AUDIT VISUEL ET TESTS
- Nouvelle suite `tests/test_modern_render_phase6.py` (156 suites au total) :
  cache d'ombre (identité et stabilité sur toutes les caméras), FX plat
  (formes, `float32`, 336 → 510 sommets, 0,4 ms, cas vide), cache de couleurs
  de kit (10 → 0 → 2 écritures et valeurs des uniformes), budgets CPU
  (frame < 3 ms, animation < 4 ms mesurés ~0,2/0,8 ms), vue native : rendu
  direct ~2,2 ms/image, `scene_builds` constant, VRAM stable à 64 Ko près,
  audit des 7 vues (tactique, tv, but, panoramique, ballon, célébration,
  réalisation) et des 4 profils (cinema, equilibre, performance, auto) avec
  images non nulles et palettes > 6, source personnages `gltf:humanoid.glb`,
  libération GPU à 0, `match_state` intact, `data/error.log` 0 octet.
- Suites voisines PASS : `test_modern_render_phase3.py`,
  `test_modern_render_phase4.py`, `test_modern_render_phase5.py`,
  `test_pitch3d.py`, `test_match_3d_gate.py`, `test_match_center_live.py`,
  `test_pitch3d_quality.py`, `test_pitch3d_fluidity.py`,
  `test_ui_responsive_polish.py`.
- Documentation : `README.md` (section Phase 6, 156 suites, bilan mission 3D),
  `ARCHITECTURE_3D.md` (caches, budgets, bilan Phases 1–6),
  `ETAT.md` (présente annexe).
- Mission 3D réaliste façon retransmission TV (Phases 1 à 6) complète.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ;
  `data/game_options.json` inchangé ; aucun `.exe` reconstruit.

## Annexe KF - Correctifs centre de match : score 3D à l'extérieur et ralentis (29/12/2026)

### 1) SCORE 3D ORIENTÉ COACH
- Cause : le mini-tableau d'affichage 3D associait les noms/couleurs des slots
  coach (`_names[0]`/couleur `h` = club du joueur, `_names[1]`/couleur `a` =
  adversaire) au score moteur brut `_score = (hg, ag)` (h = domicile réel).
  À l'extérieur, les buts étaient donc affichés à l'envers (AF 1 — 7 AP au
  lieu de AF 7 — 1 AP).
- Correctif : `Pitch2DWidget._is_home` mémorisé dans `note_state` (vrai par
  défaut), nouvelle méthode `coach_score()` (inverse les buts si extérieur) et
  helper `_scoreboard_data(model)` dans `match_pitch3d.py` utilisé par
  `_paint_mini_scoreboard` ; `_score` reste le score moteur brut (test
  `test_match_engine_coherence` inchangé). Domicile et extérieur affichent
  désormais la même chose pour un même résultat orienté coach (AF 7 — 1 AP),
  cohérent avec le bandeau de l'application.

### 2) RALENTIS ×0,5 ET TRANSITIONS DOUCES
- `match_pitch2d.REPLAY_SPEED = 0.5` (clips `capture_replay` buts et temps
  forts) ; `match_render.replay3d.DEFAULT_REPLAY_SPEED = 0.5` et repli ×0,5
  pour les anciens clips sans clé `speed` ; badge 3D « RALENTI ×0,5 ».
- Replay 3D : voile de fondu au noir court (`REPLAY_FADE_S = 0.32`) géré par
  `ModernPitch3DView.replay_veil_alpha(now)` — fondu d'entrée depuis le noir
  (masque la coupe live → ralenti), effacement progressif dans les 0,32 s
  avant la fin, puis fondu de retour au direct après `stop_replay(now)` ;
  dessiné par `Pitch3DOverlay` par-dessus le HUD. `replay_speed()` exposé pour
  le badge.
- Replay 2D : `MatchReplayInset` ajoute un fondu de sortie de 0,28 s en plus
  du fondu d'entrée de 0,22 s.

### 3) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_match_score_replay_fix.py` (157 suites au
  total) : score domicile/extérieur (données `_scoreboard_data`, `coach_score`,
  score brut conservé), vérification au pixel du mini-score 3D (extérieur
  inversé, AF 7 — 1 AP identique domicile/extérieur), vitesse ×0,5 des clips
  et durées, courbe du voile de fondu (entrée, milieu, sortie, retour direct),
  vue native avec replay ×0,5 et fondus, `match_state` intact, `data/error.log`
  0 octet.
- Suites voisines PASS : `test_match_center_live.py`, `test_pitch3d.py`,
  `test_match_3d_gate.py`, `test_modern_render_phase3.py` à
  `phase6.py`, `test_ui_responsive_polish.py`.
- Documentation : `README.md` (section correctifs, 157 suites),
  `ARCHITECTURE_3D.md` (tests 157 suites), `ETAT.md` (présente annexe).
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ;
  `data/game_options.json` inchangé ; aucun `.exe` reconstruit.

## Annexe KG - Perfectionnement visuel du moteur 3D, lots 1 à 3 (29/12/2026)

### 1) AUDIT ET VALIDATION
- Audit critique complet livré dans `AUDIT_VISUEL_3D.md` (captures natives
  1280×720 + gros plans isolés dans
  `C:\Users\jauvray\AppData\Local\Temp\opencode\audit_3d\`), 10 améliorations
  priorisées puis validation utilisateur « lance tout » = lots 1 à 3.
- Backup préalable : `code_backups/backup_20261229_230624_pre_visual_lots`.

### 2) LOT 1 — ÉCLAIRAGE, TENUES, COMPORTEMENTS
- **PBR/IBL** (`shaders.py`) : `env_radiance`/`env_light` (plafond lumineux,
  tribunes, reflet du sol, bandes de néons, Fresnel/gloss) dans `MAIN_FRAG`,
  `INSTANCED_FRAG`, `SKIN_FRAG` ; lumières rééquilibrées ; rugosités par
  matière ; éclairage public/ombres : frustum ±24/±15 m, shadow map 1536 px
  en palier 0, 1024 en palier 1, 512 en palier 2 ; post : saturation 1,07,
  contraste 1,045.
- **Tenues** (`frame.py`, `match_pitch2d.py`, `app.py`, `humanoid_anim.py`,
  `renderer.py`, `assets.py`) : motifs de kit du club (`vertical`,
  `horizontal`, `diagonal`, `checker`, `gradient`) transmis via
  `set_team_kits(..., home_pattern, away_pattern)` puis `PlayerFrame.pattern`
  (gardiens unis) ; shader jersey : motifs + écusson poitrine + numéro dos
  (atlas `make_number_texture` 640×64, contraste automatique selon le
  maillot) ; plis de tissu procéduraux discrets ; bande latérale de short ;
  `uMorph` (épaules/torse/membres) ; `ModernRenderer._set_char_colors` +
  `_set_char_extras` (cache par uniforme).
- **Comportements** (`humanoid_anim.py`) : regard/tête vers le ballon
  (yaw/pitch limités), réaction aux tirs/ballons rapides, posture de
  disponibilité, frustration des adversaires au but encaissé, 3 variantes de
  célébration, arbitres qui suivent le ballon et pointent l'action.

### 3) LOT 2 — ANIMATIONS, CONTACT, BALLE
- **Crossfade** d'actions (0,15–0,24 s), lissage d'orientation, inclinaison
  d'accélération (inertie buste), **recalage automatique des pieds au sol**
  (IK analytique par points de semelle, hors plongeon), course avec variations
  par joueur, pas latéraux, course arrière, frappe jambe gauche/droite selon
  le joueur (`reset_pose_cache()` pour les tests).
- **Ballon** (`ball_physics.py`) : verrouillage au pied durant l'armement
  (passe/frappe/contrôle, avance prédictive ×0,1), impulsion d'écrasement au
  contact + anneau de poussière ; rebond/gravité/Magnus conservés.
- **Filet** : anneaux d'ondulation sur le plan du filet au moment du but.

### 4) LOT 3 — ANATOMIE, AMBIANCE, RÉALISATION
- **Anatomie** (`humanoid.py`, GLB régénéré : 2 077 sommets, 3 316 triangles,
  132 Ko) : yeux blancs + pupilles, sourcils, bouche, mâchoire/menton, ligne
  de cheveux dégageant le front, épaules/manches adoucies, 4 doigts + pouce,
  languette/lacets mat 10, nouvelles matières 10/11 dans le shader.
- **Ambiance** : public animé par shader (`uv.x=2`, `uTime`/`uCrowdExcite`,
  balancement + sauts au but), flashs d'appareils photo (FX), LED 2048×128
  ajustée + défilement (UV ×2), ballon 1024×512, occlusion de contact douce
  vectorisée (gabarit `_soft_disc_template`), **staff de touche animé** :
  `build_sideline_draws` (3 remplaçants + coach par équipe = 8 personnages)
  ajouté aux draws du renderer, réactions aux actions/buts.
- **Réalisation/replay** : anticipation ballon/acteur accrue, **coupe franche**
  en mode réalisation (snap caméra sur changement de plan), durées minimales
  allongées (TV 2,6 s, ballon/but 1,7 s, bascule prioritaire 0,55 s), plan
  rapproché périodique d'entrejeu (15 s), cadrage célébration élargi ;
  `replay3d.build_replay_frame` reconstruit passes/frappes, plongeon gardien
  et célébrations en fin de but.
- **Performances** (sonde native, Intel UHD, 1280×720, palier 0 + HUD) :
  ~62–63 fps, ~4,9–5,4 ms CPU, ~50,6 Mo GPU (optimisation IBL/soft discs
  incluse après un pic initial à 52 fps).

### 5) TESTS ET LIVRAISON
- Nouvelle suite `tests/test_visual_realism_lots.py` (158 suites au total) :
  motifs/patterns, anatomie/textures/marqueur public, regards/morphologies/
  célébrations/frustration, crossfade + recalage sol, verrouillage ballon,
  staff de touche + replay enrichi, coupe franche réalisateur, cache extras,
  vue native (palettes/vert/GLB/libération GPU), `data/error.log` 0 octet.
- Suites voisines PASS : `test_modern_render_phase3.py` à `phase6.py`,
  `test_pitch3d.py`, `test_match_3d_gate.py`, `test_match_center_live.py`,
  `test_match_score_replay_fix.py`, `test_ui_responsive_polish.py`.
- Documentation : `README.md` (section « Perfectionnement visuel — Lots 1 à
  3 », 158 suites), `ARCHITECTURE_3D.md` (section 7, tests 158 suites),
  `AUDIT_VISUEL_3D.md`, `ETAT.md` (présente annexe).
- **Complément de finition (même journée)** : profondeur de champ en
  post-traitement (cible de profondeur passée en texture, bokeh 7 taps activé
  sur `BALLON` 0,55, `CÉLÉBRATION` 0,50, `DERRIÈRE LE BUT` 0,30,
  `PANORAMIQUE` 0,28 ; coupée en tactique/TV et palier performance ; FXAA
  désactivé quand le DOF est actif) ; foule densifiée (~16 350 triangles :
  ~30 places par rangée au fond, 16 sur les côtés, 22 devant, bras levés pour
  les ultras, écharpes) ; test `test_visual_realism_lots.py` enrichi
  (crowd > 14 000 triangles, DOF actif/inactif selon plan et profil) ; sondes
  palier 0 cinéma + HUD : tactique/TV ~62,5 fps, ballon/célébration (DOF)
  ~62,5 fps, panoramique ~60,8 fps.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ;
  `data/game_options.json` inchangé ; aucun `.exe` reconstruit.

## Annexe KH - Correctifs de test : fin de match, joueurs, ballon, replay (30/12/2026)

Retours utilisateur après test : le terrain 2D continuait d'animer en fond
après la fin du match, certains joueurs paraissaient « gonflés », le ballon
semblait loin des joueurs dans les actions et le replay de but manquait d'une
caméra suivant le ballon.

### 1) Gel du terrain en fin de match
- `match_pitch2d.py` : nouvel état `_frozen` ; `freeze_animation()` et alias
  `pause_for_match_end()` arrêtent le timer, coupent `_force_animate` et
  remettent `_paused` à faux ; `note_state` détecte `state["finished"]` et
  déclenche le gel (timer arrêté, `_force_animate = False`) ; `_step`, `_wake`,
  `set_force_animate` et `showEvent` refusent tout réveil tant que le terrain
  est gelé ; `hideEvent` coupe le timer si la vue est masquée sans
  `_force_animate` ; `reset_teams` dégèle pour la rencontre suivante.
- `match_pitch3d.py` : `MatchPitchView._match_frozen`,
  `pause_for_match_end()` (arrêt replay 3D + `pitch3d.stop()` + gel du modèle
  2D), `note_state` gèle sur `finished` et dégèle sinon ; `showEvent` et la
  bascule 3D respectent le gel ; `hideEvent` arrête toujours le modèle 2D en
  mode 2D.
- `app.py` : dans `finish_match()`, juste après `s["finished"] = True`,
  appel de `self.match_pitch.pause_for_match_end()` (encapsulé) avant les
  écrans de fin de match : plus rien ne tourne en fond.

### 2) Silhouettes / proportions des joueurs
- `match_render/humanoid.py` : `BONE_PIVOTS` des bras resserrés (±0,205 /
  0,296 / 0,334 m), épaules à ±0,175 m, torse/ceinture affinés (largeurs
  ~0,104–0,131 au lieu de 0,114–0,143 ; profondeurs ~0,149–0,208), tête et
  cou légèrement réduits en largeur, bras/avant-bras/mains affinés, cuisses
  et tibias −8 à −10 %, pieds plus fins ; GLB régénéré
  (`assets/models/humanoid.glb`, 2 077 sommets, 3 316 triangles, 17 os).
- `match_render/humanoid_anim.py` : `_morph_for` borné (épaules 0,965–0,98,
  torse 0,965–1,009, membres 0,955–1,03 ; Pivot ×1,022/1,010/1,018,
  Ailier ×0,975/0,980, Gardien ×1,010/1,010/1,012) — plus de joueurs
  « gonflés » ; les porteurs non en action tournent légèrement le buste vers
  le ballon (protection).

### 3) Ballon collé au pied et fluidité
- `match_render/ball_physics.py` : `BallVisual` expose `pull_x/pull_y` ;
  `BallPhysics` calcule une attraction visuelle bornée (≤ 0,65 m) vers le
  pied de l'acteur (passe/frappe en armement et accompagnement, réception,
  duel) et vers le pied du porteur (avance prédictive réduite à 22–50 % près
  du porteur, gardien le plus proche exclu de l'attraction), stockée dans
  `_pull_x/_pull_y` avec lissage exponentiel (18 Hz en action, 26 Hz en
  relâchement) et remise à zéro à la téléportation ; impulsion d'écrasement
  (`kick_pulse`) déclenchée à la libération du verrou de frappe.
- `match_render/humanoid_anim.py` : détection du porteur (équipe en
  possession, < 1,35 m) et micro-rotation du buste vers le ballon.

### 4) Replay de but : caméra qui suit le ballon
- `match_render/camera.py` : `REPLAY_MODE = "replay"` (hors `EXTRA_CAMERAS`
  et `TV_CAMERAS` pour ne pas casser les cycles/tests existants), alias
  `ralenti`, libellé `REPLAY` ; nouvelle branche `_targets` : œil
  `(fx*0.56, fy*0.32 − 10.6, 6.2)`, cible `(fx*0.84, fy*0.58 + 0.10, 1.08)`,
  FOV 40, lissages (2,6 / 3,4 / 2,8) ; `_focus_point` suit le ballon avec
  anticipation bornée.
- `match_render/view.py` : `play_replay` bascule en mode `replay` pour tous
  les clips (les buts ne passent plus en `celebration`).
- `match_render/renderer.py` : DOF `replay` 0,42.
- Captures de contrôle : gros plans joueur (silhouette athlétique, épaules
  normales) et image de replay (`07_replay.png`) avec ballon et joueurs bien
  cadrés ; sonde palier 0 cinéma + HUD 1280×720 : ~60 fps, ~5,2 ms CPU,
  ~51,6 Mo GPU, `data/error.log` 0 o.

### 5) Tests et livraison
- Nouvelle suite `tests/test_match_fixes_end_players_ball_replay.py` ajoutée à
  `tests/run_tests.py` (159 suites) : gel fin de match 2D/3D (timer arrêté,
  gel persistant, bascule de vue, dégel sur nouveau match), proportions du
  maillage + GLB + bornes de morphologies, attraction ballon porteur/armement
  + impulsion, caméra replay qui suit et anticipe le ballon, vue native
  (rendu, replay caméra `replay`, gel fin de match 3D + 2D, libération GPU).
- Suites 3D voisines PASS : `test_modern_render_phase3.py` à `phase5.py`,
  `test_visual_realism_lots.py`, `test_match_score_replay_fix.py` (mise à jour
  de l'attendu replay but : `camera._camera_mode == "replay"`).
- Documentation : `README.md` (section « Correctifs de test »),
  `ARCHITECTURE_3D.md` (section 8), `AUDIT_VISUEL_3D.md`, présente annexe.
- Sauvegarde préalable :
  `code_backups/backup_20261230_002602_pre_fix_end_players_ball_replay`.
- Aucune sauvegarde utilisateur ni `data/active_save.txt` modifiés ;
  `data/game_options.json` inchangé ; aucun `.exe` reconstruit.
