# Architecture du moteur de rendu 3D — FM2027V2

Document de référence des phases 1 à 6 du chantier « rendu 3D réaliste façon
retransmission TV ». La **Phase 1** (audit du moteur legacy et choix
techniques) et la **Phase 2** (socle ModernGL / Qt) sont livrées ; la
**Phase 3** (prototype graphique PBR, personnages instanciés, caméras TV,
intégration à `MatchPitchView` et repli 2D) est intégrée et testée.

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
  via la variable d'environnement `FM2027_LEGACY_3D=1`.
- **Zéro reconstruction d'exécutable** sans demande explicite ; aucune
  sauvegarde utilisateur ni option (`game_options.json`) n'est modifiée par
  le rendu.

## 2. Modules (`match_render/`)

| Module | Rôle |
| --- | --- |
| `math3d.py` | Matrices numpy (translation, rotation, `rotation_axis`, `look_at`, `perspective`, `ortho`, `orient_z_to`, sérialisation colonne-majeur). |
| `frame.py` | Adaptateur lecture seule : `build_match_frame(model, now)` → `MatchFrame` (`PlayerFrame`, `RefereeFrame`, `BallFrame`, `ArenaFrame`, effets). |
| `camera.py` | `MatchCamera` : 3 caméras cœur (`tactique`, `tv`, `but`) + 3 caméras cinéma (`panoramique`, `ballon`, `celebration`), alias, transitions amorties, réalisateur (focus ballon/action/tension/but), `project`, matrice d'ombre. |
| `assets.py` | Assets procéduraux PBR générés une fois par thème de salle : sol 2048×1024 (albedo/normal/roughness), panneaux LED 1024×64, ballon 512×256, meshes salle/tribunes/public/filets/buts/bancs/faisceaux. Pipeline prêt pour des assets glTF/PBR en Phase 4. |
| `shaders.py` | GLSL 330 : vertex/fragment PBR, shader d'ombre (statique, instancié, balle, filets), FX additifs (cercles d'action, passes, confettis), post-traitement ACES + gamma + vignette, instancing. |
| `characters.py` | `InstanceWriter` (23 floats/instance) + `build_frame_instances` : figures athlétiques lisses par capsules/sphères instanciées (têtes, cheveux, maillots, manches, chaussettes, crampons, gants gardien), animations procédurales (course, frappe, passe, duel, réception, plongeon, célébration). Couche isolée à remplacer par des modèles glTF squelettés en Phase 4. |
| `renderer.py` | `ModernRenderer` : programmes, VAO/VBO, shadow map, cible HDR RGBA16F, post-traitement vers le FBO du `QOpenGLWidget`, FX, comptabilité VRAM, libération complète. |
| `view.py` | `ModernPitch3DView(QOpenGLWidget)` : contexte ModernGL, timer 60 Hz, `MatchCamera`, qualité adaptative 3 paliers, rapport de performance, signaux `fallback_requested` / `frame_tick` / `camera_changed` / `quality_changed`, API compatible overlay et tests. |

Le moteur legacy (`Pitch3DView` dans `match_pitch3d.py`) est conservé intact
(shaders 330, maillage procédural 40 octets/sommet, 3 caméras) pour le repli
`FM2027_LEGACY_3D=1` et les tests historiques.

## 3. Flux de rendu

1. Le timer 60 Hz de `ModernPitch3DView` appelle `update()` puis émet
   `frame_tick` (overlay HUD).
2. `paintGL()` construit `MatchFrame` via `build_match_frame(model, now)`.
3. `ModernRenderer.render()` met à jour la caméra, dessine la shadow map
   (1024/768/512 selon qualité), la scène PBR dans la cible HDR (échelle de
   rendu plafonnée à 4 Mpx), les FX additifs, puis le post-traitement ACES vers
   le FBO Qt.
4. La vue met à jour `vp`/`_mvp` (projection HUD), mesure le temps CPU et
   l'intervalle entre images, et ajuste le niveau de qualité (0 : pleine,
   1 : 0,82, 2 : 0,62 avec ombre réduite).

## 4. Qualité et performances (Phase 3, Intel UHD Graphics, OpenGL 4.6)

- 1280×720 : scène rendue à ~3,6 ms CPU/image ; ~60 fps hors overlay, ~40 fps
  avec l'overlay Qt complet (HUD, badges projetés, score). L'overlay allégé en
  mode moderne (l'éclairage, la vignette, les LED et les sponsors sont gérés
  par le shader/la 3D).
- Empreinte GPU mesurée : ~38–42 Mo (textures PBR, meshes, cibles HDR,
  shadow map).
- Qualité adaptative : 30 images lentes (> 20 ms d'intervalle) montent d'un
  palier (max 2) ; 240 images rapides (< 12 ms) redescendent d'un palier.
- VRAM libérée quand la vue est masquée/fermée (`release_gpu_resources`,
  `aboutToBeDestroyed`).

## 5. Feuille de route Phases 4 à 6

- **Phase 4 — Assets et animation** : modèles glTF squelettés (joueurs,
  arbitres), clips d'animation (idle, course, sprint, frappe, passe, duel,
  plongeon, célébration), physique ballon (gravité, rebonds, effet), variantes
  de salles et public, textures PBR photographiques/peintes, remplacement de
  `characters.py` sans toucher au reste du pipeline.
- **Phase 5 — Réalisation TV** : réalisateur multi-caméras automatique
  (coupes TV/but/panoramique/ballon selon l'action, ralentis, incrustations
  broadcast), post-traitement avancé (bloom, AO, tone mapping filmique,
  motion blur optionnel), réglages joueur (qualité, caméra, effets).
- **Phase 6 — Finition et performance** : optimisation multi-thread du frame
  building, cache d'animations, réglage fin 60 fps sur GPU intégrés, tests de
  non-régression complets, documentation utilisateur.

## 6. Tests

- `tests/test_modern_render_phase3.py` : `MatchFrame` immuable/lecture seule,
  caméras et transitions, assets PBR, personnages instanciés, API de la vue
  moderne (qualité adaptative, plafond de pixels, rapport), rendu natif
  ModernGL (projection, palettes, vert du terrain, VRAM, libération) ou repli
  2D vérifié si OpenGL est indisponible.
- `tests/test_pitch3d.py`, `tests/test_match_3d_gate.py`,
  `tests/test_match_center_live.py` : non-régression de la façade
  `MatchPitchView`, du portail 3D et du moteur legacy.
- Suite complète : `python tests\run_tests.py` (153 suites), `RESULT : ALL OK`,
  `data/error.log` 0 octet.
