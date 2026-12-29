# Audit visuel critique du moteur 3D — FM2027V2 (29/12/2026)

Audit réalisé **sans modifier le moteur** : lecture complète de `match_render/`
(`frame.py`, `camera.py`, `director.py`, `assets.py`, `shaders.py`,
`humanoid.py`, `humanoid_anim.py`, `gltf.py`, `ball_physics.py`, `replay3d.py`,
`renderer.py`, `view.py`) et campagne de captures natives à 1280×720
(`WA_DontShowOnScreen`), profil cinéma, plus gros plans personnages isolés
(640×640, vrai shader PBR) et mesure de performance avec HUD.
Captures de référence : `C:\Users\jauvray\AppData\Local\Temp\opencode\audit_3d\`
(01 tactique, 02 TV, 03 ballon, 04 célébration, 05 panoramique, 06 but,
07 replay, 08 gros plan face repos, 09 profil course, 10 frappe).

Mesures du jour (Intel UHD Graphics, OpenGL 4.6, 1280×720, profil cinéma +
HUD complet) : **62,5 fps**, ~3,0 ms CPU/image, **42,9 Mo GPU**, personnage
GLB 1 808 sommets / 2 878 triangles / 17 os / 10 matières, ombre 1024 px,
sol 2048×1024, LED 1024×64, ballon 512×256.

---

## 1. Joueurs — modèles, anatomie, morphologie

- **Silhouette de mannequin lisse** : un seul maillage partagé par tous les
  joueurs (seule l'échelle varie de ±4 % selon le rôle). Aucune variation de
  largeur d'épaules, de masse musculaire, de longueur de membres, d'âge ou de
  posture.
- **Tête très sommaire** : ellipsoïde lisse, nez en petit tube, oreilles en
  plots, deux billes sombres pour les yeux (peu lisibles de face), pas de
  bouche, sourcils, arcades, mâchoire ni cou visible (la tête repose sur le
  col). Chevelure = calotte + arc arrière (« casque »), aucune mèche, barbe
  ou coiffure réellement variée.
- **Mains en moufles** : paume + pouce, pas de doigts ; pieds/chaussures =
  blocs arrondis + semelle, pas de crampons, lacets ni cheville.
- **Épaules/manches** : le maillot est un torse tubulaire + des manches
  séparées ; les captures montrent des bourrelets d'épaule, des coutures
  visibles aux emmanchures et un aspect « plastron » détaché des bras.
  Le skinning linéaire (LBS) sans os de torsion ni formes correctives peut
  écraser/chevauchere les épaules et hanches dans les poses extrêmes
  (célébration bras levés, plongeon).
- **Tenues** : couleurs unies uniquement (maillot, short, chaussettes,
  finitions) ; **aucun motif de club** (rayures, damiers, dégradés du
  `kit_pattern` ignorés), **aucun numéro ni flocage** dans le dos, pas
  d'écusson, pas de variante manches longues/courtes, gardien = simple
  recoloration du même maillage. Brassard capitaine = simple anneau.
- **Aspect plastique** : en gros plan, shorts blancs et tibias présentent des
  reflets spéculaires brûlés ; pas de micro-texture, plis, coutures ni
  variation de rugosité (rugosité constante par matière).

## 2. Textures et matériaux

- **Sol** : texture procédurale 2048×1024 (~20 px/m) avec bandes, bruit et
  tracés peints dans l'albedo ; pas de carte d'usure, de reflets des joueurs
  ou des LED, pas de clearcoat/couche sportive ; en plan large le parquet
  paraît plat et mat.
- **Panneaux LED** : 1024×64 répétée (4 créneaux) → texte énorme, flou et
  répétitif (« MORENT » tronqué) ; statiques, non réactifs au score/au temps
  fort.
- **Ballon** : 512×256 procédural, pas de normal/roughness map, rugosité
  fixe 0,36 → lecture plastique ; pas de rayures ni variation.
- **Personnages** : aucune texture (couleurs par sommet uniquement) ;
  cheveux/peau/chaussures en couleur unie ; pas de normal map de tissu.
- **Décor** : murs, gradins, bancs et foule sans textures (couleurs unies),
  pas de salissures, panneaux ou détails de salle.

## 3. Squelette, animations et transitions

- **Squelette** : 17 os (hanches, colonne, poitrine, cou, tête, 6 os par
  bras, 6 par jambe), 4 influences/sommet, LBS pur ; pas d'os de doigts,
  d'orteils, de mâchoire/paupières, ni d'IK.
- **Animation procédurale sans état** : chaque image recalcule les angles à
  partir de `speed`, `run_phase`, `action`, `stance`. La machine est une
  cascade de `if/elif` (réception > duel > gardien > frappe > plongeon) :
  **aucun crossfade ni blend entre actions** ; à la fin d'une action, retour
  instantané à la course/repos. Les transitions sont donc des sauts de pose.
- **Course** : cycle sinusoïdal fréquence = f(vitesse) ; les appuis ne sont
  pas plantés (pas d'IK) : les pieds peuvent glisser, flotter ou traverser
  légèrement le sol (descente approximative `_leg_drop`), surtout en
  accélération/freinage et en changement de direction.
- **Pas de bibliothèque biomécanique** : ni accélération/freinage avec
  inclinaison, ni pas latéraux, course arrière, reprise d'appui, pivot,
  saut, chute/relèvement, contact physique ; frappe/passe toujours jambe
  droite et même cinématique pour tous ; pas de feinte, contrôle orienté,
  déviation, remise en jeu spécifique.
- **Gardien** : position en garde et plongeon latéral corrects mais
  limités (un seul type de plongeon, pas de sortie au sol, prise de balle,
  dégagement main/poing).
- **Célébration** : boucle bras levés + sautillement identique pour tous
  (simple décalage de phase), pas de course vers les partenaires, glissade,
  embrassade ou émotion selon le buteur/l'équipe.
- **Arbitres** : unique cycle de course, aucun geste de sifflet/carton/
  signalement ; **replay 3D** : les frames synthétiques ne rejouent que
  course/repos — les frappes, plongeons et célébrations réels disparaissent
  du ralenti.
- **Absence de matière** : pas de mouvement secondaire (maillot, cheveux),
  pas de ride de tissu, pas de sueur ni respiration visible en gros plan.

## 4. Ballon, interactions et collisions

- **Position du ballon dictée par le modèle 2D** ; `ball_physics.py` n'est
  qu'une couche visuelle (rebond amorti 0,52 déclenché sur impact, avance
  prédictive ≤ 0,26 m, courbe Magnus ≤ 0,10 m, traînée, écrasement). Pas de
  vraie balistique 3D (gravité/effet intégrés au trajet), pas de rotation
  physique liée au spin.
- **Contact pied-ballon approximatif** : la frappe suit `action_phase` mais
  aucune IK ne cale le pied sur le ballon ; le ballon peut traverser un pied,
  un tibia ou le corps ; pas de collision joueur/ballon, joueur/joueur,
  joueur/arbitre ni ballon/panneaux/poteaux.
- **Filets et buts** : filets statiques, aucune déformation ni gonflement au
  but ; cage en barres simples ; pas de collision poteau/ballon.
- **Effets** : anneaux et disques stylisés (possession, duel, contrôle,
  traînée) lisibles mais « arcade », pas de poussière, d'éclats ni de
  réaction du sol.

## 5. Environnement et foule

- Salle construite en boîtes/quads : gradins en gradins plats, murs et
  coins sombres, toit partiel, pas d'escaliers, rambardes, portes, panneaux
  ou détails de gymnase ; en panoramique, les volumes paraissent cubiques.
- **Foule** : ~8 800 triangles pour quelques dizaines/centaines de silhouettes
  « quilles » immobiles (tête + buste), couleurs pâles répétitives, alignées
  sagement ; aucune animation, réaction au but, Flash appareil photo, drapeau
  ou mouvement de foule. En plan TV, l'écart entre chaque spectateur rend la
  tribune artificielle.
- **Bancs** : silhouettes statiques, pas de remplaçants qui se lèvent, ni
  entraîneur qui gestuelle, ni arbitre de touche.
- **Écrans/LED** : contenu figé, pas de rythme publicitaire ni d'info score.

## 6. Éclairage, ombres et rendu

- **Éclairage** : 1 lumière directionnelle + 2 lumières ponctuelles dans le
  shader (ces deux dernières sans ombre) + ambiante hémisphérique. Aucune
  sonde d'environnement ni cubemap : les reflets PBR ne reflètent rien
  (d'où le rendu plastique/mat). Pas de lumière chaude/froide contrastée,
  pas de faisceaux volumétriques réels (simples quads additifs).
- **Ombres** : une seule shadow map orthographique de 1024×1024 (768/512 en
  paliers réduits) couvrant ~54×40 m, PCF 4 taps fixes → ombres douces mais
  peu définies, pas d'ombre de contact sous les pieds, pas d'ombres des
  lumières de salle. Risque d'acné/décollement selon l'angle.
- **Post-traitement** : ACES + gamma + vignette + bloom quart-résolution +
  FXAA-lite + grain ; pas de SSAO, pas de profondeur de champ, pas de flou
  de mouvement, pas de TAA/SSAA (hors échelle de rendu), pas de reflets
  écran ni de color grading par ambiance.

## 7. Caméras, réalisation et replay

- 7 vues + réalisateur automatique avec seuils et durées minimales ; caméra
  TV = suivi exponentiel du ballon + léger balancement + petite avance
  (`vx * 0,28 m`). Pas d'anticipation de passe/tir, pas de composition
  (règle des tiers, espace de fuite), pas de vraie grammaire de coupes
  (plan large/rapproché/contre-champ), pas de focale variable hors tension.
- Transitions par lissage exponentiel (0,85 s) : correctes, mais lors d'une
  coupe le recadrage glisse au lieu d'une vraie coupe franche maîtrisée ;
  les plans de célébration peuvent coller/tronquer un joueur au bord cadre.
- **Replay** : vitesse ×0,5 et fondus (0,32 s) acquis ; mais les animations
  rejouées sont ré-interprétées en course/repos (perte de la frappe, du
  plongeon, de la célébration), caméra fixe célébration/ballon, pas de
  ralenti cinématique à focale variable ni de montage multi-angles.

## 8. Performances

- 62,5 fps à 1280×720 en profil cinéma avec HUD (mesure du jour), ~3,0 ms
  CPU, 42,9 Mo GPU. La marge existe pour du visuel supplémentaire (SSAO,
  textures, ombres 2048, foule animée) à condition de rester dans le budget
  GPU/fill-rate des GPU intégrés Intel UHD.
- Points de coût futurs à surveiller : ombres plus grandes, bloom/SSAO
  plein écran, foule animée, doigts/cloth, mélange d'animations et IK.

---

## Synthèse : ce qui donne l'aspect artificiel aujourd'hui

1. **Personnages clones et lisses** : pas de motifs/numéros/plis, visage et
   mains simplistes, reflets plastiques, morphologies identiques.
2. **Animations rigides sans transition ni IK** : pieds qui glissent, sauts
   d'action, absence de pas latéraux/pivots/accélérations, tous les joueurs
   font le même geste.
3. **Éclairage sans environnement** : reflets PBR vides, pas de SSAO/ombre de
   contact, ombres globales peu piquées.
4. **Monde statique** : foule en quilles, banc/coach/arbitres inertes, LED
   et décor figés, sol plat sans reflets.
5. **Ballon décorrélé du pied** : physique visuelle seulement, pas de
   collisions ni de filet déformable, contact pied-ballon approximatif.
6. **Réalisation encore « démo »** : suivi mathématique du ballon, peu de
   grammaire de plans, replay ré-interprété sans les actions réelles.

---

## Top 10 des améliorations — classement impact / priorité / difficulté

Légende : **Priorité** P1 = à faire d'abord (meilleur rapport
impact/effort/risque), P2 = ensuite, P3 = finition. **Difficulté** : Faible,
Moyenne, Élevée. **Gain visuel** : Moyen, Fort, Très fort.

| Rang | Amélioration | Priorité | Difficulté | Gain visuel | Lot |
| --- | --- | --- | --- | --- | --- |
| 1 | **Blending d'animations + IK pieds/sol + synchronisation contact pied-ballon** | P1 | Élevée | Très fort | Lot 2 |
| 2 | **Locomotion & actions futsal enrichies** (accélérations/freinages, latéral, pivots, feintes, gardien, variantes) | P1 | Élevée | Très fort | Lot 2 |
| 3 | **Éclairage PBR réaliste** : IBL/reflets d'environnement, ombres resserrées 2048 + ombres de contact/SSAO | P1 | Moyenne | Très fort | Lot 1 |
| 4 | **Tenues & identité visuelle des joueurs** : motifs du club, numéros/flocage, plis & micro-textures, variations morphologiques, matériaux tissu/peau/cheveux | P1 | Moyenne | Très fort | Lot 1 |
| 5 | **Physique du ballon complète & collisions** : trajectoire 3D avec spin, contacts pied/ballon, collisions joueurs/panneaux/filets, filet déformable | P1/P2 | Moyenne-Élevée | Fort | Lot 2 |
| 6 | **Comportements visuels & langage corporel** : regards vers le ballon/partenaires, pointage, réactions aux tirs/buts, frustration, célébrations variées, arbitres expressifs, banc/coach vivants | P2 | Faible-Moyenne | Fort | Lot 1 puis 3 |
| 7 | **Anatomie fine & modèles 3D** : visage (yeux, bouche, mâchoire, coiffures variées), mains à doigts, chaussures/chaussettes détaillées, épaules/cou, morphologies multiples | P2 | Élevée | Fort | Lot 3 |
| 8 | **Environnement & foule vivante** : spectateurs animés et variés (réactions, flashs), banc/remplaçants, sol haute définition avec reflets, marquages usés, LED dynamiques, filets détaillés | P2 | Moyenne | Fort | Lot 3 |
| 9 | **Réalisation TV & replay cinématique** : anticipation des actions, cadrages composés/plans de coupe, focales, profondeur de champ, montage de ralenti multi-angles rejouant les vraies actions | P2 | Moyenne | Fort | Lot 3 |
| 10 | **Finition image & post-traitement** : SSAO/contact, AA de meilleure qualité (TAA/FXAA++), flou de mouvement optionnel, color grading, bloom/lentilles/vignette affinés | P2/P3 | Moyenne | Moyen-Fort | Lot 1/3 |

### Détail des 10 chantiers

1. **Blending + IK pieds + contact ballon** — Machine à états d'animation
   avec crossfades (0,12–0,25 s) par pistes (locomotion / haut du corps /
   action), IK deux os pour caler les pieds d'appui au sol (élimine la
   glisse), synchronisation de la phase de frappe sur l'instant de contact
   réel du ballon (événement moteur ou prédiction frame), et pénalité de
   rotation progressive. Fichiers : `humanoid_anim.py`, `view.py`,
   `frame.py` (lecture seule). Validation : mesure du glissement résiduel
   (pied d'appui immobile dans le repère monde), captures avant/après.
2. **Locomotion & gestes futsal** — Ajout de cycles et blend-spaces :
   démarrage/arrêt avec inclinaison, course latérale et en recul, appuis
   courts, pivot sur l'avant-pied, feintes de corps, contrôle orienté
   (intérieur/extérieur/semelle), passe courte, frappe en pivot, déviation,
   gardien (sortie, prise, dégagement), remises en jeu ; variantes gauche/
   droite et bruit procédural par joueur pour casser la répétition.
3. **Éclairage PBR** — Génération d'une cubemap/irradiance de la salle
   (procédurale, sans asset externe) pour les reflets spéculaires et
   l'ambiante, réglage des rugosités (tissu, peau, sol, métal LED), shadow
   map 2048 centrée sur l'action ou cascade 2 niveaux, PCF plus large,
   SSAO/ombres de contact (budget mesuré), lumières de salle supplémentaires
   avec atténuation physique et températures de couleur contrastées.
4. **Tenues & identité** — UV/atlas de maillot par équipe (motifs du
   `kit_pattern` existant, col, manches, short, chaussettes, écusson) +
   numéros/flocage générés par shader/texture ; normal map procédurale de
   plis de tissu animée très légèrement par la pose ; rugosité variable
   (tissu 0,75–0,9, peau 0,45–0,6, cheveux 0,6, cuir 0,35) ; variations
   morphologiques (épaules, taille, muscles, taille des membres) sans
   multiplier les assets.
5. **Physique ballon & collisions** — Passage d'une couche d'offset visuel à
   une vraie simulation visuelle 3D prédictive : gravité, rebonds, roulement,
   effet Magnus sur la trajectoire, contacts pied/ballon calés sur l'IK,
   collisions joueur/ballon et ballon/panneaux/poteaux, filet qui se déforme
   et absorbe le ballon. Le `MatchFrame` reste immuable et le rendu ne touche
   jamais `match_state`.
6. **Comportements visuels** — Regard et tête orientés vers le ballon/
   porteur/partenaires (avec priorités et limites d'angle), micro-postures
   d'attention (genoux fléchis, bras ouverts), réaction immédiate aux tirs
   (mains/visage), frustration après occasion manquée, célébrations
   contextuelles variées (buteur, gardien, score, dernières minutes),
   arbitres qui signalent, remplaçants et coach qui se lèvent. Peu coûteux
   mais énorme gain de « vie ».
7. **Anatomie fine & modèles** — Refonte progressive du générateur
   `humanoid.py`/GLB : tête sculptée (arcades, nez, bouche, mâchoire),
   plusieurs coiffures/barbes, mains à 5 doigts simplifiés, chaussures avec
   semelle/crampons/lacets, modèle de torse plus anatomique (pectoraux,
   omoplates, cou), plusieurs morphologies (fin/athlétique/puissant/petit/
   grand) et gardiens avec tenue dédiée. Alternatives glTF CC0/MIT évaluées
   uniquement si licence compatible.
8. **Environnement & foule** — Spectateurs en instances animées par shader
   (idle, debout, saut au but, flashs) avec variété de vêtements/coiffures,
   banc animé, coach, zone technique, panneaux LED animés (défilement,
   score), sol 4K avec reflets doux et usure, marquages plus nets aux
   abords, filets en maillage plus fin, détails de salle (rambardes,
   escaliers, portes, panneaux).
9. **Réalisation TV & replay** — Cadrage avec anticipation (cible =
   position prédite ballon/action + espace de fuite), bibliothèque de plans
   (plan large, plan moyen, contre-champ, caméra épaule, ralenti bord
   terrain) avec règles de composition, coupes franches au bon tempo,
   transitions douces, focale/DOF dynamiques, replay multi-angles rejouant
   les poses réelles (enregistrer les poses/actions clés dans le clip plutôt
   que de les ré-interpréter).
10. **Finition image & post-traitement** — SSAO/contact shadows si pas
    déjà couverts par le lot 1, TAA ou FXAA amélioré + SSAA adaptatif,
    flou de mouvement optionnel, profondeur de champ ciblée en plans
    rapprochés, color grading par ambiance de salle, bloom/lentilles/
    vignette/grain calibrés, gestion HDR/ACES affinée, tests de
    performances sur tous les profils.

## Lots proposés (validation par étapes)

- **Lot 1 — « Fin de l'aspect plastique et des clones »** (risque maître,
  gain immédiat, ~1 itération) : #3 (éclairage/reflets/ombres/SSAO calibré),
  #4 (tenues/motifs/numéros/plis/morphologies), #6 (comportements visuels de
  base), amorce #10 (AA/color grading). Cibles mesurables : captures studio
  avant/après (gros plans + TV + panorama), fps ≥ 60 à 1280×720 sur tous les
  profils, `data/error.log` 0 o, suite complète PASS.
- **Lot 2 — « Crédibilité humaine »** (cœur du réalisme, gros chantier mais
  localisé à `humanoid_anim.py` + `ball_physics.py`) : #1 (blending + IK +
  contact ballon), #2 (locomotion/actions futsal), #5 (physique/collisions/
  filet), avec métriques de glissement des pieds et de synchro frappe/ballon.
- **Lot 3 — « Monde vivant et réalisation TV »** : #7 (anatomie fine/modèles),
  #8 (foule/environnement), #9 (caméras/replay cinématique), #10 (finition
  image), chaque sous-lot validé par captures et mesures avant le suivant.

Aucune modification du moteur n'a été lancée : attendre la validation des
lots et de leur ordre avant de commencer.

---

## Suivi de mise en œuvre (29/12/2026)

Les lots 1 à 3 ont été validés (« lance tout ») puis livrés sans refonte :
éclairage PBR/IBL, ombres resserrées, occlusion de contact, motifs de kit,
numéros de maillot, plis, morphologies, visage/doigts/chaussures, regards et
réactions, crossfades + recalage des pieds au sol, pas latéraux/recul,
frappe gauche/droite, verrouillage ballon au pied, ondulation du filet, public
animé + flashs + LED défilante, staff de touche animé, réalisateur avec coupe
franche/anticipation et replay enrichi (actions/célébrations reconstituées).
Performances mesurées : ~62–63 fps à 1280×720 en palier 0 avec HUD
(~50,6 Mo GPU). Détails : `README.md` (section dédiée) et `ETAT.md`
(Annexe KG). Restent optionnels pour plus tard : flou de mouvement et assets
externes sous licence compatible. Livrés ensuite : profondeur de champ, foule
densifiée (~16 350 triangles), puis correctifs de test du 30/12/2026 (gel du
terrain en fin de match, silhouettes affinées, attraction ballon/pied bornée,
caméra `replay` qui suit le ballon ; `tests/test_match_fixes_end_players_ball_replay.py`,
159 suites — Annexe KH).
