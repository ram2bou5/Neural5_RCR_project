# Semaine 4 — Raisonnement : règles explicites + modèle de langage

Objectif du planning : *écrire des règles explicites et les combiner au raisonnement du modèle*.
Principe de la semaine : **les règles décident, le modèle rédige, des contrôles vérifient.**

| Qui décide quoi | Outil | Pourquoi |
|---|---|---|
| Quelle version d'un article s'applique à la date de la question ? L'article est-il abrogé, pas encore créé ? Où lire la règle qui le remplace ? Quel texte l'emporte ? | **règles** (`reasoning/rules.py`, moteur `engine.py`) | un modèle de langage se trompe de version ou cite un article abrogé (voir `docs/preuves/llm_seul.md`) ; une règle explicite donne toujours la même réponse et **sa preuve** |
| Rédiger la réponse en langage naturel (FR / AR) à partir des passages valables | **modèle** `openai/gpt-oss-120b` (consigne v2) | c'est ce qu'il fait bien |
| La réponse cite-t-elle des articles qui existent ? Les nombres viennent-ils des passages ? | **contrôles** (`verify.py`) | « une alerte signale, elle ne tranche pas » |

## Chaîne complète (`reasoning/rag.py`)

```
question ──► date de référence (détectée ou aujourd'hui)
   │
   ├─ G1 périmètre (droit d'un autre pays ?) ──► refus, sans recherche ni appel
   ▼
recherche hybride BM25 + E5 (+ abréviations CDD/CDI…)  ──► articles candidats
   │
   ├─ G2..G4 seuils (aucun résultat, score E5 trop bas, trop peu de mots communs) ──► refus, sans appel
   ▼
RÈGLES R1..R16 sur les candidats (à la date de référence)
   │   écartés : texte pas encore en vigueur, article pas encore créé, article abrogé
   │   ajoutés : règle qui remplace l'article abrogé, règle « de l'époque », articles voisins (12 bis…)
   │   notes   : évolution ultérieure, divergence FR/AR, priorités entre textes
   ▼
consigne v2 (cinq couches) + passages en vigueur + notes ──► MODÈLE ──► réponse citée
   ▼
contrôles V1 citations · V2 article abrogé · V3 nombres · (V4 phrases, option) ──► réponse + sources + trace des règles
```

## Fichiers

| Fichier | Rôle |
|---|---|
| `src/jurideazor/reasoning/engine.py` | moteur à chaînage avant : faits, règles à variables, unification, négation par l'échec (strates), trace de preuve, « et si ? » |
| `src/jurideazor/reasoning/refs.py` | libellés `loi 90-11 art. 12`, lecture des citations `[…]`, phrase de refus FR/AR, `ContextItem` |
| `src/jurideazor/reasoning/facts.py` | SQLite (semaine 3) + `data/amendements.yaml` → faits |
| `src/jurideazor/reasoning/rules.py` | vocabulaire (prédicats) et règles **R1..R16** ; `docs/regles.md` est généré à partir de ce fichier |
| `src/jurideazor/reasoning/legal.py` | `LegalKB.analyse()` : le dossier juridique d'une question ; `version_at()` |
| `src/jurideazor/reasoning/retrieve.py` | recherche BM25 + E5, fusion RRF, expansion des abréviations |
| `src/jurideazor/reasoning/prompts.py` | consigne v1 (vague) et v2 (7 règles explicites) |
| `src/jurideazor/reasoning/gate.py` | garde-fous G1..G4 avant le modèle |
| `src/jurideazor/reasoning/verify.py` | contrôles V1..V4 après le modèle |
| `src/jurideazor/reasoning/rag.py` | enchaînement complet, trois modes : `v1`, `v2`, `regles` |
| `scripts/ask.py` | poser une question (`--trace`, `--date`, `--dry-run`, `--mode`) |
| `scripts/eval_s4.py` | évaluation chiffrée et calibration des seuils |
| `scripts/doc_regles.py` | génère `docs/regles.md` |
| `eval/questions_test.csv` | **30 questions** (20 FR, 10 AR, 6 hors corpus) : 12 « dev » de la semaine 1 + 18 « test » écrites ensuite ; colonnes `cle_attendue`, `article_interdit`, `regle_testee`, `jeu` |
| `src/jurideazor/reasoning/evalutil.py` | lecture du jeu de test, correspondance article attendu / trouvé |
| `scripts/eval_retrieval_s4.py` | mesure avant / après de la recherche, variante par variante, sur les mêmes questions |
| `scripts/graph_tableau.py`, `eval/verification_graphe.csv` | tableau du graphe (type, nombre, statut de vérification) + feuille de relecture des relations |
| `scripts/preuve_q06.py` | preuve des versions retrouvées pour Q06 |
| `src/jurideazor/arabic_entry.py`, `scripts/arabe_manquants.py`, `scripts/arabe_saisie.py`, `scripts/ocr_erreur.py`, `data/saisie_manuelle_ar.yaml`, `eval/ocr_ar_page_verite.txt` | articles arabes manquants, saisie manuelle sourcée et relue, taux d'erreur de l'OCR |
| `docs/edition_reference.md` | quelle édition (FR ou AR) fait foi, avec les sources |
| `src/jurideazor/completude.py`, `scripts/filtre_independant.py` | complétude et filtre sur un échantillon indépendant (sommaire des JO) |
| `scripts/qui_a_fait_quoi.py`, `docs/membres.yaml`, `docs/OUTILS_IA.md` | « qui a fait quoi » tiré de Git ; liste unique des outils d'IA |
| `tests/test_week4_*.py`, `tests/week4_fixtures.py` | tests unitaires (aucun appel réseau) |

## Utilisation

```bash
pytest tests/test_week4_*.py -q                    # tests (sans réseau)
python scripts/ask.py "Quelle est la durée légale hebdomadaire du travail ?" --trace
python scripts/ask.py "Quelle était la durée légale du travail en 1995 ?" --trace
python scripts/ask.py "..." --dry-run              # voir la consigne envoyée, sans appeler le modèle
python scripts/eval_s4.py --calibrate              # choisir les seuils (aucun appel au modèle)
python scripts/eval_s4.py --dry-run                # estimer le quota avant d'évaluer (≈ 84 appels, ≈ 120 000 jetons, ≈ 28 min)
python scripts/eval_s4.py --systems v1,v2,regles   # évaluation (appels réels, mis en cache)
python scripts/doc_regles.py                       # régénère docs/regles.md
python scripts/eval_retrieval_s4.py                # mesure avant / après de la recherche (E5 si installé)
python scripts/graph_tableau.py --init             # une fois : feuille de relecture des relations ; puis sans --init : tableau
python scripts/preuve_q06.py                       # versions retrouvées pour Q06
python scripts/arabe_manquants.py                  # les 13 articles arabes manquants et les deux chiffres (auto / avec saisie)
python scripts/arabe_saisie.py                     # contrôle et export de la saisie manuelle
python scripts/ocr_erreur.py                       # taux d'erreur de l'OCR sur la page transcrite à la main
python scripts/filtre_independant.py completude    # textes du sommaire perdus avant le filtre
python scripts/qui_a_fait_quoi.py --since 2026-11-27   # qui a fait quoi, depuis Git
```

Section facultative de `config/config.yaml` (valeurs par défaut dans le code) :

```yaml
rag:
  k: 5                  # passages retrouvés
  seuil_dense: 0.78     # refus si le meilleur score E5 est plus bas (À CALIBRER : eval_s4.py --calibrate)
  seuil_couverture: 0.40  # refus si moins de 40 % des mots de la question figurent dans les passages
  max_chars: 900        # longueur maximale d'un passage dans la consigne
  max_tokens: 3500      # un appel reste sous ~4 000 jetons (consigne du module)
```

## Lien avec le cours

* **Chapitre 2 (règles)** : faits / paramètres / faits dérivés, règles SI-ALORS à variables, unification, chaînage avant jusqu'à saturation, négation et strates, trace de preuve, « et si ? » → `engine.py`, `docs/regles.md`.
* **Chapitre 4 (RAG)** : consigne en cinq couches et comparaison v1/v2, refus par seuil **et** par la consigne, contrôles de la réponse (citation, nombres, phrases), mesures chiffrées → `prompts.py`, `gate.py`, `verify.py`, `eval_s4.py`.

## Limites connues (à écrire telles quelles dans le rapport)

* Les règles ne valent que ce que valent les faits : elles lisent les versions et relations produites en **semaine 3** (`build_versions.py`, `amendements.yaml`). Table `relations` vide → `ask.py` le signale et les règles de version ne s'appliquent pas.
* Le **seuil dense** (0.78) est une valeur de départ, **pas** une valeur calibrée : le lancer `eval_s4.py --calibrate` avec le modèle E5 installé, puis reporter les seuils.
* La détection de **divergence FR/AR** compare les nombres écrits « en toutes lettres puis entre parenthèses ». Mesure sur les 144 articles de la loi 90-11 en FR et AR : 4 alertes — art. 18 (divergence confirmée sur les PDF), art. 101 (« trois (30) ans » dans le texte arabe), art. 103 et 142 (faux positifs : chiffres notés autrement en AR). C'est un **signal à vérifier**, pas un verdict.
* La **date** est lue dans la question (« en 1993 », « le 15 mars 1995 », date ISO), sinon aujourd'hui. Une année seule = le 1er janvier ; on le dit dans la réponse (`date_note`).
* Hiérarchie et postériorité (R14, R15) : le corpus ne contient aucune circulaire ; ces règles sont testées sur une base de test, pas sur un conflit réel. « À rang égal, le plus récent l'emporte » n'est appliqué que si les deux articles partagent **au moins deux thèmes** et ne sont pas liés par une modification (sinon : bruit).
* Un texte récent **absent du corpus** (nouveau décret sur le SNMG, par exemple) reste invisible : la réponse est « dans les textes fournis », pas « en droit ».
* L'édition arabe est traitée comme référence en cas de divergence (`docs/edition_reference.md`) : décision d'équipe appuyée sur des sources secondaires, à confirmer par l'enseignant.
* Le contrôle des nombres ne voit pas les nombres écrits en lettres seules ; V4 (phrases) coûte un appel de plus par réponse.

## Corrections demandées par l'enseignant (retour du 28/11/2026) → où se trouve la preuve

| Demande | Preuve | État |
|---|---|---|
| 1. Un commit ou fichier par membre ; tableau du graphe (type, nombre, statut) | `docs/QUI_A_FAIT_QUOI.md` (Git) ; `docs/preuves/graphe_s04.md` | graphe : chiffres réels ; **aucune relation n'est encore relue sur PDF** (0 / 55) |
| 2. 30 questions (10 AR, plusieurs hors corpus), CDD/CDI, hybride, avant/après, filtre sur échantillon indépendant | `eval/questions_test.csv` ; `docs/preuves/retrieval_avant_apres.md` ; `docs/preuves/filtre_completude.md` | questions écrites ; variantes BM25 mesurées ; **variantes E5 à mesurer** ; rappel du filtre à étiqueter |
| 3. Les 13 articles arabes, taux d'erreur OCR, édition de référence (art. 18) | `docs/preuves/arabe_s04.md` ; `docs/preuves/ocr_erreur_ar.md` ; `docs/edition_reference.md` | liste des 13 faite ; **saisie et transcription à faire à la main** ; note de référence à signer |
| Conformité : outils d'IA ; une seule liste « qui a fait quoi » | `docs/OUTILS_IA.md` ; `docs/QUI_A_FAIT_QUOI.md` | à compléter par chaque membre |
