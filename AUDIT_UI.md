# Audit UI — interactions souris/clavier, tailles et libellés (28/12/2026)

## 1. Périmètre audité

### Dialogues réels testés à la souris et au clavier
- `GameOptionsDialog` (Options : cases à cocher, onglets, bouton ENREGISTRER par défaut, Échap).
- `counter_terms_dialog` (contre-proposition de contrat : Tab entre champs, Entrée valide, bouton par défaut).
- `confirm_player_contract` (confirmation de contrat : bouton CONFIRMER par défaut, Échap).
- `open_roster_columns_dialog` (colonnes de l'effectif : ascenseur, cases à cocher, bouton FERMER par défaut).
- `show_club_profile` (fiche club : onglets cliquables, tient dans l'écran, bouton FERMER LA FICHE par défaut).
- `show_player_profile` (fiche joueur : 5 onglets, ascenseur sans déplacement du dialogue).
- `open_partnership_dialog` (partenariats : liste de clubs, menu TYPE, bouton VALIDER).
- `open_loan_out_dialog` (sélection de joueur pour prêt : listes sans drag, Tab, Échap annule, défaut).
- Dialogue générique `GameDialog` : ascenseur, `QListWidget`, `GameComboBox`, grand dialogue borné à l'écran.

### Pages vérifiées
Les 14 pages de la carrière : Direction sportive, Effectif, Tactiques, Centre de match,
Entraînement, Infrastructure, Messagerie, Transferts, Calendrier, Finances,
Personnel du club, Compétitions, Recherche, Centre de formation.

## 2. Résultats de l'audit

| Contrôle | Résultat |
|---|---|
| Ascenseurs des dialogues : clic piste/handle → défilement, pas de déplacement de fenêtre | OK |
| Listes / tableaux / cases / onglets / boutons désactivés cliquables sans effet parasite | OK |
| Menus déroulants : ouverture, survol, clic de sélection, popup refermée | OK |
| Aucun contrôle interactif (ascenseur, viewport, popup, item) marqué zone de drag | OK |
| Tab : chaîne de focus cohérente entre champs, listes et bouton principal | OK |
| Entrée : valide le bouton par défaut (hors zones multilignes et popups) | OK |
| Échap : ferme/annule tous les dialogues sans souris | OK |
| Focus visible : boutons, champs, cases, listes et tableaux | OK |
| Tailles 1280×720, 1366×768, 1600×900, 1920×1080 : 14 pages sans débordement horizontal ni texte tronqué | OK |
| Dialogues : bornés à l'écran disponible (petits écrans / mise à l'échelle Windows) | OK |
| Infobulles : boutons icône/courts documentés sur les 14 pages | OK |
| Libellés : pas de texte tronqué sur les pages aux 4 tailles ; boutons de dialogue avec libellé ou infobulle | OK |

## 3. Corrections appliquées

- `GameDialog._fit_to_screen()` : tout dialogue sans cadre est recentré et borné à
  la géométrie utile de l'écran (marge 16 px), y compris les fiches club/options.
- Clavier : `GameDialog.keyPressEvent` (Échap ferme), filtre clavier sur les champs
  (`QLineEdit`, `QSpinBox`, `QComboBox`, cases…) pour qu'**Entrée** déclenche le
  bouton par défaut ; zones de texte et listes gardent Entrée pour elles.
- Boutons par défaut ajoutés : Options (ENREGISTRER), Contrat (CONFIRMER), Prêt
  (ENVOYER LA DEMANDE), Colonnes (FERMER), Personnaliser (APPLIQUER), Fiche club
  (FERMER LA FICHE), Partenariats (VALIDER — déjà présent).
- Focus : styles `:focus` ajoutés pour boutons, cases/radios, listes et tableaux
  (dans le thème global et dans la feuille des Options).
- Infobulles ajoutées : boutons d'effacement des champs de recherche, flèches
  période précédente/suivante et AUJOURD'HUI du calendrier d'entraînement,
  vitesses de match, cases « colonnes » de l'effectif.
- Test existant étendu : `test_dialog_mouse_events.py` (8 scénarios réels) et
  `test_ui_responsive_polish.py` (4 tailles + audit infobulles).

## 4. Commandes de vérification

```text
python tests\test_dialog_mouse_events.py
python tests\test_ui_responsive_polish.py
python tests\run_tests.py
```

Dernier passage complet : **144/144 suites PASS**, `data/error.log` = 0 octet.
