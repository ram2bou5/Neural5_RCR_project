# Rapport d'avancement — Semaine 4 (vendredi 04/12) — brouillon à compléter

_Dépôt ouvert vendredi 10h00 → samedi 10h00. Ce brouillon répond point par point au retour de l'enseignant du 28/11/2026 (« remplacer les intentions par des résultats »).
Les chiffres déjà écrits ont été **mesurés** (commande indiquée) ; les passages **[À COMPLÉTER]** attendent un résultat que seule l'équipe peut produire (modèle E5, appels au modèle, relecture sur PDF). Aucune valeur n'a été estimée à leur place._

## 1. Résultats de la semaine (un seul tableau « qui a fait quoi »)

Source : `python scripts/qui_a_fait_quoi.py --since 2026-11-27` → `docs/QUI_A_FAIT_QUOI.md` (tiré de Git, pas déclaré à la main). Coller ici le tableau généré. Contenu attendu de chaque commit :

| Membre | Commit (hash) | Fichiers produits cette semaine |
|---|---|---|
| Djawad | [hash] | `reasoning/engine.py`, `refs.py`, `scripts/graph_tableau.py`, `scripts/qui_a_fait_quoi.py`, `docs/OUTILS_IA.md`, tests moteur et références |
| Oussama | [hash] | `reasoning/facts.py`, `rules.py`, `legal.py`, `docs/regles.md`, `docs/edition_reference.md`, `arabic_entry.py`, `scripts/arabe_*.py`, `scripts/ocr_erreur.py`, `data/saisie_manuelle_ar.yaml` |
| Amin | [hash] | `reasoning/retrieve.py`, `prompts.py`, `evalutil.py`, `eval/questions_test.csv` (30 questions), `scripts/eval_retrieval_s4.py`, `docs/preuves/retrieval_avant_apres.md` |
| Siradj | [hash] | `reasoning/gate.py`, `verify.py`, `completude.py`, `scripts/filtre_independant.py`, `docs/preuves/filtre_completude.md`, bloc `rag:` de la configuration |
| Moncef | [hash] | `reasoning/rag.py`, `scripts/ask.py`, `scripts/eval_s4.py`, `scripts/preuve_q06.py`, `docs/SEMAINE_04.md`, ce rapport |

## 2. Graphe : types, nombres, statut de vérification  (`python scripts/graph_tableau.py` → `docs/preuves/graphe_s04.md`)

712 nœuds, 1 431 relations (export `data/graph/graphe.json`, semaine 3).

| Élément | Nombre | Origine | Vérifié sur PDF |
|---|---|---|---|
| Nœuds Texte | 92 | segmentation automatique + filtre | complétude : voir §4 |
| Nœuds Article | 212 | découpage « Art. N » | 7 articles de la loi 90-11 (9, 10, 11, 12, 18, 31, 33) |
| Nœuds Version | 387 | version initiale + versions créées par les textes modificatifs | non vérifié |
| Nœuds Concept | 21 | ontologie écrite à la main | — |
| Relation `modifie` (Texte→Article) | 11 | automatique (expressions régulières) | [0 / 11 → À COMPLÉTER] |
| Relation `complete` | 34 | automatique | [0 / 34 → À COMPLÉTER] |
| Relation `abroge` | 5 | automatique | [0 / 5 → À COMPLÉTER] |
| Relation `repris_dans` (Article→Article) | 5 | **saisie manuelle** (`amendements.yaml`), une personne | [0 / 5 → À COMPLÉTER] |
| Relation `vise` (Texte→Texte) | 161 | automatique (visas) | échantillon de 20 tiré : [À COMPLÉTER] |
| Relation `traite_de` (Article→Concept) | 343 | mots-clés | échantillon de 20 tiré : [À COMPLÉTER] |
| Relations `contient` 212 · `a_version` 387 · `introduit` 242 · `remplacee_par` 31 | 872 | automatique | non vérifié |

Chiffres « Vérifié » = 0 aujourd'hui : **aucune relation n'a encore été relue sur le PDF**. La feuille `eval/verification_graphe.csv` (95 lignes : les 55 relations modifie / complete / abroge / repris_dans + 2 échantillons de 20, chacune attribuée à un membre et relue par un autre)
sert à faire passer ces cases à « vérifié » ou « erreur », puis `graph_tableau.py` recalcule ce tableau.

**Versions retrouvées (Q06)** : `python scripts/preuve_q06.py` → `docs/preuves/q06_versions.md` [À COMPLÉTER : coller le résultat sur la base de l'équipe]. Résultat attendu et déjà observé sur l'export du graphe : en 1993 l'art. 12 est la version initiale
(1990-04-21 → 1996-07-10) ; aujourd'hui c'est la version de l'ordonnance 96-21 (depuis 1996-07-10) ; 12 bis et 146 bis n'existent pas en 1993.

## 3. Évaluation : 30 questions, mesure avant / après  (`python scripts/eval_retrieval_s4.py` → `docs/preuves/retrieval_avant_apres.md`)

* **Jeu de test** `eval/questions_test.csv` : 30 questions — 20 en français, **10 en arabe**, **6 hors corpus** (droit étranger : Q07, Q18 ; hors sujet : Q17, QA10 ; sujet de travail absent du corpus : Q19 congé de maternité, Q20 âge de la retraite). Abréviations CDD / CDI : Q03, Q14, Q16.
* **Méthode** : les 12 questions de la semaine 1 (« dev ») ont servi à régler la recherche ; les **18 autres** (« test ») ont été écrites à partir des textes de loi **avant** toute mesure sur elles et ne servent qu'à mesurer. Chaque variante est mesurée sur les mêmes questions (rang du premier article attendu, parmi 10).

Variantes lexicales (BM25), **mesurées** — 24 questions avec article attendu (rappel@1 · @3 · @5 · MRR) :

| Variante | 11 « dev » | 13 « test » | français (15) | arabe (9) | toutes (24) |
|---|---|---|---|---|---|
| V0 avant : BM25 (semaine 2) | 4 · 4 · 5 · 0,40 | 4 · 6 · 11 · 0,45 | 6 · 6 · 11 · 0,47 | 2 · 4 · 5 · 0,35 | 8 · 10 · 16 · 0,43 |
| V1 + racines | 2 · 4 · 5 · 0,27 | 7 · 10 · 12 · 0,68 | 8 · 11 · 11 · 0,61 | 1 · 3 · 6 · 0,30 | 9 · 14 · 17 · 0,49 |
| V2 + abréviations | 4 · 5 · 7 · 0,47 | 4 · 6 · 11 · 0,45 | 6 · 7 · 13 · 0,52 | 2 · 4 · 5 · 0,35 | 8 · 11 · 18 · 0,46 |
| V3 + racines + abréviations | 3 · 6 · 8 · 0,43 | 7 · 10 · 12 · 0,68 | 9 · 13 · 14 · 0,73 | 1 · 3 · 6 · 0,30 | 10 · 16 · 20 · 0,57 |
| V4 E5 seul · V5 hybride (BM25 S2 + E5) · V6 hybride final | [À COMPLÉTER : relancer avec `sentence-transformers`] | | | | |

Lecture honnête : sur les 13 questions « test », les racines + abréviations font passer le rappel@3 de **6/13 à 10/13** (MRR 0,45 → 0,68) ; sur les 11 « dev » le gain est plus faible et le rappel@1 baisse (4 → 3) ; **en arabe le BM25 reste mauvais** (rappel@3 4/9 → 3/9, les racines ne l'aident pas) :
c'est le travail des embeddings E5, à mesurer. L'index utilisé est celui de la semaine 2 (articles créés après 1990 absents, ex. Q12 / art. 87 bis) : [À COMPLÉTER : relancer après `build_index.py` sur l'index de la semaine 3].
Détail question par question : `docs/preuves/retrieval_avant_apres.md` et `eval/retrieval_s4_details.csv`.

**Rappel du filtre sur un échantillon indépendant** (`python scripts/filtre_independant.py completude`, référence = sommaire imprimé de chaque JO) : sur 11 JO français, **78 textes numérotés sur 88 retrouvés par la segmentation (89 %)** ; 10 perdus, dont **3 jugés pertinents**
(décret législatif 94-03, ordonnance 97-01, ordonnance 97-02) : ils sont perdus **avant** le filtre, donc le rappel de 100 % mesuré en semaine 2 (6 textes pertinents seulement : intervalle de confiance 61–100 %) ne les voyait pas. À relire à la main : certaines lignes perdues sont des rectificatifs.
Rappel et précision du filtre avec intervalle de confiance : étiqueter `eval/filter_sample_independant.csv` (`scripts/filtre_independant.py sample` puis `eval`) [À COMPLÉTER].

**Réponses du modèle** (LLM seul / RAG v1 / v2 / règles, 30 questions) : `python scripts/eval_s4.py --dry-run` puis `--systems v1,v2,regles` [À COMPLÉTER : tableau de `docs/preuves/comparaison_s04.md`] ; estimation : 84 appels, ≈ 120 000 jetons.

## 4. Arabe  (`python scripts/arabe_manquants.py` → `docs/preuves/arabe_s04.md`)

* **Automatique : 145 / 158 articles (91,8 %)**. **Liste des 13 manquants** : 16, 35, 49, 60, 69, 70, 79, 85, 88, 90, 92, 93, 100 (voisins et pages dans `arabe_s04.md`).
* **Saisie manuelle sourcée** (page du JO, saisi par un membre, relu par un autre, fichier séparé `90-11_ar_manuel.jsonl`) : [À COMPLÉTER : n saisis, n « source illisible »] → **total avec saisie manuelle : [145 + n] / 158**, rapporté à part (pas un résultat de l'OCR). Fichier de travail : `data/saisie_manuelle_ar.yaml` ; contrôle : `python scripts/arabe_saisie.py`.
* **Taux d'erreur de l'OCR** sur une page transcrite à la main : [À COMPLÉTER : transcrire `eval/ocr_ar_page_verite.txt` (page 4 du PDF), puis `python scripts/ocr_erreur.py` : CER, WER, erreur sur les nombres, chiffres inversés].
* **Constat côté français** : l'article 146 existe dans le texte OCR mais est numéroté « 148 » (6 lu comme 8) ; l'extraction française garde un seul « 148 » et perd le 146 (157 / 158).
* **Édition de référence pour l'art. 18** : `docs/edition_reference.md` — l'édition arabe (originale, « (TRADUCTION FRANÇAISE) » en tête du PDF français ; décret 64-147 art. 2 ; Constitution art. 3). Sources secondaires à confirmer sur texte officiel avant signature.

## 5. Raisonnement (planning de la semaine 4)

Moteur de règles à chaînage avant (`engine.py`), 16 règles juridiques (`docs/regles.md`) : version en vigueur à une date, article abrogé jamais présenté comme actuel et remplacé, date d'effet ≠ date de signature (ord. 97-03 signée le 1997-01-11, effet le 1997-03-12),
article pas encore créé, divergence FR / AR, articles voisins, hiérarchie des normes ; recherche hybride, consigne v1 puis v2, garde-fous (périmètre, seuils), contrôles de la réponse ; pipeline `scripts/ask.py` avec trace des règles. 160 tests (`tests/test_week4_*.py`), sans réseau.
Limites : voir `docs/SEMAINE_04.md`.

## 6. Conformité

* **Outils d'IA** : une seule liste, `docs/OUTILS_IA.md` (modèle et tâche pour chaque outil, semaines 1 à 4) [À COMPLÉTER par chaque membre pour ses propres usages].
* **Qui a fait quoi** : §1, tiré de l'historique Git.

## 7. Ce qui est prévu ensuite et qui s'en occupe (semaine 5 : mise à jour, sources, explicabilité, outils)
[À COMPLÉTER : responsables] — afficher la trace des règles et les sources cliquables ; gérer l'arrivée d'une nouvelle version ; brancher au moins un outil réel.

## 8. Questions pour l'enseignant
* L'édition arabe fait-elle foi en cas de divergence avec la traduction française (art. 18) ? Nous n'avons pas trouvé de disposition expresse qui tranche ce cas précis.
* Pour une question datée, faut-il toujours rappeler ce qui a changé depuis, ou seulement la règle en vigueur à la date demandée ?
