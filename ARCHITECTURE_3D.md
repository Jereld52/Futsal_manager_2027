# Architecture du moteur de rendu 3D — FM2027V2

Document de référence des phases 1 à 6 du chantier « rendu 3D réaliste façon
retransmission TV ». La **Phase 1** (audit du moteur legacy et choix
techniques), la **Phase 2** (socle ModernGL / Qt), la **Phase 3** (prototype
graphique PBR, caméras TV, intégration à `MatchPitchView` et repli 2D), la
**Phase 4** (personnages humanoïdes squelettés, pipeline glTF/GLB, animations
procédurales, physique visuelle du ballon), la **Phase 5** (réalisateur TV
automatique, post-traitement bloom/FXAA/grain, profils graphiques, replay 3D
en ralenti avec incrustation) et la **Phase 6** (finition et performance :
caches d'ombre et d'uniformes, FX sans allocations, budgets CPU, audit visuel)
sont livrées et testées.

## 1. Principes

- **Séparation stricte** : le rendu ne connaît jamais `match_state` ni les
  objets de simulation. La couche `frame.py` produit un `MatchFrame` immuable
  (dataclasses gelées) à partir du modèle visuel `Pitch2DWidget` en lecture
  seule. Simulation, IA, physique, animation et rendu restent découplés.
- **Façade stable** : `match_pitch3d.MatchPitchView` reste le seul point
  d'entrée utilisé par l'application et les tests (`set_view_mode`,
  `camera_label`, `cycle_camera`, `quality_report`, `overlay3d`…). Le portail
  3D (1×/2×, moments clés, buts) est inchangé.
- **Repli automatique** : toute erreur ModernGL/OpenGL (initialisation, rendu,
  contexte détruit, hors écran) émet `fallback_requested` et bascule la façade
  sur le terrain 2D, sans boucle de retry. Le moteur legacy reste disponible
  via la variable d'environnement `FM2027_LEGACY_3D=1`. Si le pipeline de
  personnages skinnés échoue, le renderer retombe sur les instances de la
  Phase 3.
- **Zéro reconstruction d'exécutable** sans demande explicite ; aucune
  sauvegarde utilisateur ni option (`game_options.json`) n'est modifiée par
  le rendu.

## 2. Modules (`match_render/`)

| Module | Rôle |
| --- | --- |
| `math3d.py` | Matrices numpy (translation, rotation, `rotation_axis`, `look_at`, `perspective`, `ortho`, `orient_z_to`, sérialisation colonne-majeur). |
| `frame.py` | Adaptateur lecture seule : `build_match_frame(model, now)` → `MatchFrame` (`PlayerFrame`, `RefereeFrame`, `BallFrame`, `ArenaFrame`, effets). |
| `camera.py` | `MatchCamera` : 3 caméras cœur (`tactique`, `tv`, `but`) + 3 caméras cinéma (`panoramique`, `ballon`, `celebration`) + mode `RÉALISATION TV` (`realisation`, alias `auto`/`réalisateur`), alias, transitions amorties, focus ballon/action/tension/but, `cycle_camera` (3 vues) et `cycle_tv_camera` (4 vues), `active_shot`, `director_report`, `project`, matrice d'ombre fixe calculée une seule fois (cache). |
| `director.py` | `TVDirector` : choix automatique du plan (but → `but` puis `celebration`, tir/zone de but → `but`/`ballon`, duel/passe/contrôle → `ballon`, plan d'ensemble périodique, sinon `tv`), priorités et durées minimales de plan, historique borné des coupes. |
| `replay3d.py` | Reconstruction d'un `MatchFrame` synthétique de replay en ralenti à partir d'un clip visuel `capture_replay()` (interpolation balle/joueurs, vitesses, course, orientation, traînée, `extra["replay"]=True`), sans modifier le frame de base. |
| `assets.py` | Assets procéduraux PBR générés une fois par thème de salle : sol 2048×1024 (albedo/normal/roughness), panneaux LED 1024×64, ballon 512×256, meshes salle/tribunes/public/filets/buts/bancs/faisceaux. |
| `shaders.py` | GLSL 330 : vertex/fragment PBR, shader d'ombre (statique, instancié, balle, filets), FX additifs (cercles d'action, passes, confettis, traînée de ballon), post-traitement avancé (`BRIGHT_FRAG` hautes lumières, `BLUR_FRAG` gaussien séparable, `POST_FRAG` bloom + ACES + gamma + vignette + FXAA-lite + grain animé), instancing, **skinning GPU** (`SKIN_VERT`/`SKIN_FRAG` et ombre `SKIN_SHADOW_VERT`, 17 os en tableau d'uniformes, 4 influences/sommet, 10 matières de kit). |
| `characters.py` | Repli Phase 3 : `InstanceWriter` et `build_frame_instances` (capsules/sphères instanciées) conservés si le pipeline skinné est indisponible et pour les tests. |
| `humanoid.py` | Maillage humanoïde skinné procédural (1 808 sommets, 2 878 triangles, 17 os, 4 influences, matières par sommet : peau, cheveux, maillot, short, chaussettes, chaussures, finitions, gants, semelle, brassard), export GLB, chargement avec cache et repli procédural. |
| `humanoid_anim.py` | Animation squelettique vectorisée : 17 triplets d'angles par personnage + paramètres de racine (translation, inclinaison, échelle), résolution batch numpy des matrices d'os (~0,8 ms pour 12 personnages) et conversion colonne-majeur pour le GPU. Pose repos/course/sprint/passe/frappe/duel/contrôle/gardien/plongeon/célébration/arbitre. |
| `gltf.py` | Pipeline glTF 2.0 minimal (GLB) : `write_character_glb` (POSITION, NORMAL, TEXCOORD_0=matière, JOINTS_0, WEIGHTS_0, indices, skin 17 os + `inverseBindMatrices`) et `load_character_glb` (parsing JSON/binaire, validation du squelette, normalisation des poids). |
| `ball_physics.py` | Physique visuelle du ballon : gravité, rebond amorti (restitution 0,52), avance prédictive bornée (0,26 m), courbe de Magnus, écrasement, traînée, téléportation propre ; `BallVisual` / `BallPhysics`. |
| `renderer.py` | `ModernRenderer` : programmes, VAO/VBO, shadow map, cible HDR RGBA16F, cibles bloom quart-résolution et passes bright/blur, post-traitement vers le FBO du `QOpenGLWidget` (bloom + FXAA + grain selon palier), FX en grille plate sans allocation par triangle, cache d'uniformes de couleurs de kit (`_set_char_colors`), physique ballon (désactivée en replay), personnages skinnés (14 tirages max, IBO compris), comptabilité VRAM, libération complète. |
| `view.py` | `ModernPitch3DView(QOpenGLWidget)` : contexte ModernGL, timer 60 Hz, `MatchCamera`, qualité adaptative 3 paliers + profils verrouillables (`set_quality_profile` : auto/cinema/equilibre/performance), replay 3D (`play_replay`, `stop_replay`, `replay_active`, `replay_progress`, `replay_label`), rapport de performance (`profile`, `quality_locked`, `post_fx`, `active_shot`, `skinned`, `character_source`, `character_vertices`, `character_triangles`), signaux `fallback_requested` / `frame_tick` / `camera_changed` / `quality_changed` / `replay_changed`, API compatible overlay et tests. |

Le moteur legacy (`Pitch3DView` dans `match_pitch3d.py`) est conservé intact
(shaders 330, maillage procédural 40 octets/sommet, 3 caméras) pour le repli
`FM2027_LEGACY_3D=1` et les tests historiques.

## 3. Flux de rendu

1. Le timer 60 Hz de `ModernPitch3DView` appelle `update()` puis émet
   `frame_tick` (overlay HUD).
2. `paintGL()` construit `MatchFrame` via `build_match_frame(model, now)`.
3. `ModernRenderer.render()` met à jour la caméra (en mode `realisation`, le
   réalisateur choisit le plan actif), résout les poses des personnages
   visibles (`build_character_draws` : 10 joueurs + 2 arbitres), avance la
   physique visuelle du ballon (ou utilise le frame de replay synthétique),
   dessine la shadow map (1024/768/512 selon qualité), la scène PBR dans la
   cible HDR (échelle de rendu plafonnée à 4 Mpx), les FX additifs (dont
   traînée et rebond du ballon), puis les passes bloom (bright + flou
   séparable en quart de résolution) et le post-traitement ACES + FXAA +
   grain vers le FBO Qt.
4. La vue met à jour `vp`/`_mvp` (projection HUD), mesure le temps CPU et
   l'intervalle entre images, et ajuste le niveau de qualité (0 : pleine,
   1 : 0,82, 2 : 0,62 avec ombre réduite) ou respecte un profil verrouillé.
   Pendant un replay 3D, elle injecte le `MatchFrame` de `replay3d.py` avec
   l'horloge courante et une caméra `celebration`/`ballon`.

## 4. Qualité et performances (Phases 3–4, Intel UHD Graphics, OpenGL 4.6)

- 1280×720 : ~62–63 fps hors overlay comme avec le HUD complet sur tous les
  paliers de qualité (avec bloom/FXAA/grain), rendu CPU total ~2,2–2,3 ms par
  image (contre ~3,0 ms avant la Phase 6), construction d'image ~0,2 ms,
  animation des 12 personnages ~0,7–0,8 ms. Scène et VRAM stables entre les
  images (aucune reconstruction de scène par frame).
- Empreinte GPU mesurée : ~42 Mo (textures PBR, meshes, personnage GLB
  skinné ~115 Ko + IBO, cibles HDR, cibles bloom quart-résolution, shadow map).
- Qualité adaptative : 30 images lentes (> 20 ms d'intervalle) montent d'un
  palier (max 2) ; 240 images rapides (< 12 ms) redescendent d'un palier.
- VRAM libérée quand la vue est masquée/fermée (`release_gpu_resources`,
  `aboutToBeDestroyed`).

## 5. Phase 6 — finition et performance (livrée)

- **Caches** : matrice d'ombre constante calculée une fois dans `MatchCamera`
  (`_shadow_vp_cache`) ; cache d'uniformes de couleurs de kit par programme
  (`_char_color_cache`, 10 écritures au premier tirage puis uniquement les
  changements) ; scène et cibles de rendu réutilisées sans reconstruction par
  image.
- **FX** : `_build_fx_mesh()` empile des tuples dans une grille plate convertie
  une seule fois en `float32` (anneaux, traînée, rebond, confettis), sans
  allocation numpy par triangle.
- **Budgets vérifiés** : rendu direct ~2,2 ms/image à 1280×720, frame ~0,2 ms,
  animation ~0,7–0,8 ms ; 7 vues et 4 profils audités par la suite
  `test_modern_render_phase6.py` (images non nulles et variées).
- **Bilan** : la mission 3D réaliste façon retransmission TV (Phases 1 à 6)
  est complète : architecture ModernGL découplée, PBR/ombres/post-traitement,
  personnages humanoïdes squelettés glTF 17 os, physique visuelle du ballon,
  réalisateur TV automatique, replay 3D en ralenti, profils graphiques,
  façade `MatchPitchView` et repli 2D automatique préservés.

## 6. Tests

- `tests/test_modern_render_phase3.py` : `MatchFrame` immuable/lecture seule,
  caméras et transitions, assets PBR, personnages instanciés (repli),
  API de la vue moderne (qualité adaptative, plafond de pixels, rapport),
  rendu natif ModernGL (projection, palettes, vert du terrain, VRAM,
  libération) ou repli 2D vérifié si OpenGL est indisponible.
- `tests/test_modern_render_phase4.py` : en-tête GLB, skin 17 os, attributs
  skinnés, aller-retour export/import exact, validations d'erreurs, qualité du
  maillage (matières, normales, poids), animations distinctes (repos, course,
  frappe, plongeon, célébration) et invariance des pivots, budget CPU,
  physique du ballon (gravité, rebond, avance bornée, traînée, téléportation),
  rendu natif avec personnages GLB skinnés ou repli 2D vérifié.
- `tests/test_modern_render_phase5.py` : règles du réalisateur TV (but →
  célébration, tir → but, duel → ballon, hystérésis, panoramique périodique),
  caméra `RÉALISATION TV`/alias/cycle 4 vues, replay 3D pur (interpolation,
  vitesses, traînée, bornes, frame de base intact), profils graphiques
  verrouillés, vue native avec bloom/FXAA, réalisateur et replay 3D avec
  incrustation `RALENTI`, arrêt auto/manuel.
- `tests/test_modern_render_phase6.py` : cache d'ombre stable, FX plat sans
  allocation, cache de couleurs de kit (10 → 0 → 2 écritures), budgets CPU
  (frame/animation/rendu direct), stabilité scène/VRAM, audit des 7 vues et
  4 profils graphiques.
- `tests/test_match_score_replay_fix.py` : score 3D orienté coach (domicile /
  extérieur, cohérence au pixel du mini-score), ralenti ×0,5, voile de fondu
  du replay 3D (entrée/sortie/retour direct).
- `tests/test_pitch3d.py`, `tests/test_match_3d_gate.py`,
  `tests/test_match_center_live.py` : non-régression de la façade
  `MatchPitchView`, du portail 3D, du replay 2D et du moteur legacy.
- `tests/test_visual_realism_lots.py` : motifs de kit et motifs 3D, anatomie
  (yeux/bouches/doigts/lacets), morphologies, regards/réactions/célébrations/
  frustration, crossfade et recalage au sol, verrouillage pied-ballon, staff de
  touche animé, replay enrichi, coupe franche du réalisateur, cache d'extras.
- `tests/test_match_fixes_end_players_ball_replay.py` : gel du terrain en fin
  de match (timer 2D/3D arrêté, gel persistant, dégel sur nouveau match),
  proportions du maillage et morphologies, attraction bornée ballon/pied
  (porteur et armement), caméra `replay` qui suit le ballon, vue native.
- Suite complète : `python tests\run_tests.py` (159 suites), `RESULT : ALL OK`,
  `data/error.log` 0 octet.

## 7. Perfectionnement visuel — Lots 1 à 3 (livrés)

- **Shader PBR** : IBL analytique (plafond/tribunes/sol/bandes lumineuses) et
  reflets Fresnel dans `env_light`, rugosités par matière, plis de tissu
  procéduraux, motifs de kit (5 styles + écusson + bande short), numéros de
  maillot par atlas de chiffres, morphologie `uMorph` (épaules/torse/membres),
  public animé (marqueur `uv.x = 2`, `uTime`/`uCrowdExcite`), LED défilante.
- **Scène** : occlusion de contact douce sous les personnages/ballon, flashs
  de tribunes, ondulation de filet au but, LED 2048×128, ballon 1024×512,
  ombre 1536/1024/512 avec frustum resserré (±24/±15 m).
- **Anatomie/GLB** : 2 077 sommets / 3 316 triangles, visage (yeux, sourcils,
  bouche, mâchoire), doigts, épaules adoucies, lacets.
- **Animation** : crossfade d'actions + lissage d'orientation + inertie,
  recalage automatique des pieds au sol (IK analytique), pas latéraux, course
  arrière, frappe gauche/droite, variations par joueur, regards contextuels,
  3 célébrations, frustration, staff de touche animé (8 personnages).
- **Réalisateur/replay** : anticipation accrue, coupe franche en mode
  réalisation, plan rapproché périodique, cadrage célébration élargi, replay
  avec actions/célébrations/plongeon reconstitués. Performances : ~62–63 fps
  en palier 0 à 1280×720 avec HUD (~50,6 Mo GPU).
- **Finition complémentaire** : profondeur de champ post-traitement (cible
  profondeur en texture, bokeh 7 taps par plan : ballon 0,55, célébration
  0,50, but 0,30, panoramique 0,28, coupée en tactique/TV et palier 2) ;
  foule densifiée (~16 350 triangles, bras levés/écharpes) ; sondes caméra :
  ~60,8–62,5 fps dans tous les plans en palier 0.

## 8. Correctifs de test (30/12/2026)

- **Gel fin de match** : `Pitch2DWidget._frozen` (`freeze_animation()` /
  `pause_for_match_end()`) coupe le timer d'animation et bloque `_wake`,
  `set_force_animate`, `_step` et `showEvent` ; `note_state({"finished": True})`
  et `finish_match()` (`self.match_pitch.pause_for_match_end()`) l'activent.
  `MatchPitchView` ajoute `_match_frozen` et relaie
  `pause_for_match_end()` (arrêt `pitch3d.stop()`, `stop_replay_3d()` et gel
  du modèle 2D) ; `reset_teams()` dégèle pour le match suivant. Le rendu ne
  touche toujours pas `match_state`.
- **Silhouettes** : `humanoid.py` affiné (pivots bras `BONE_PIVOTS` resserrés,
  torse/épaules/bras/jambes plus fins), GLB régénéré (`humanoid.glb`,
  2 077 sommets / 3 316 triangles / 17 os) ; `humanoid_anim._morph_for` borné
  (facteurs 0,95–1,05).
- **Ballon** : `ball_physics.BallPhysics` ajoute `_pull_x/_pull_y`
  (`BallVisual.pull_x/pull_y`) — attraction visuelle bornée (≤ 0,65 m) vers le
  pied de l'acteur (armement/contrôle) et du porteur (hors gardien), lissage
  exponentiel, remise à zéro à la téléportation ; `kick_pulse` déclenché à la
  libération du verrou.
- **Caméra replay** : `MatchCamera.REPLAY_MODE = "replay"` (hors
  `EXTRA_CAMERAS` et `TV_CAMERAS`), alias `ralenti`, cible ballon anticipée,
  plan cinéma `eye (fx*0.56, fy*0.32-10.6, 6.2)`, `center (fx*0.84, fy*0.58+0.1, 1.08)`,
  FOV 40 ; `ModernPitch3DView.play_replay` l'utilise pour tous les clips
  (buts compris) ; DOF `replay` 0,42 dans le renderer.
