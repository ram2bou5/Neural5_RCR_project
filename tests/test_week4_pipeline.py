"""Tests semaine 4 : pipeline complet (recherche -> règles -> modèle -> vérification) avec un faux modèle.

Lancer : python -m pytest tests/test_week4_pipeline.py -q
Aucun appel réseau : FakeLLM remplace le modèle et enregistre les consignes reçues.
"""
import datetime as dt

import pytest

from week4_fixtures import FR12_1996, make_db, write_amendements
from jurideazor.reasoning.legal import LegalKB
from jurideazor.reasoning.prompts import SYSTEM_V1, SYSTEM_V2
from jurideazor.reasoning.rag import RagPipeline, detect_date, detect_lang, format_answer
from jurideazor.reasoning.refs import REFUS
from jurideazor.reasoning.retrieve import Retriever

TODAY = dt.date(2026, 11, 28)
P22 = "Art. 22. — La durée légale de travail est fixée à quarante quatre (44) heures par semaine."
P97 = "Art. 2. — La durée légale hebdomadaire de travail est fixée à quarante (40) heures par semaine."
PASSAGES = [
    {"pid": "p22", "text_ref": "loi:90-11", "lang": "fr", "article_no": "22", "content": P22, "source_url": "https://j/90-11", "date": "1990-04-21"},
    {"pid": "p97", "text_ref": "ordonnance:97-03", "lang": "fr", "article_no": "2", "content": P97, "source_url": "https://j/97-03", "date": "1997-01-11"},
    {"pid": "p12", "text_ref": "loi:90-11", "lang": "fr", "article_no": "12", "content": "Art. 12. — Le contrat de travail peut être conclu pour une durée déterminée dans les cas prévus.", "source_url": "https://j/90-11", "date": "1990-04-21"},
    {"pid": "p33", "text_ref": "loi:90-11", "lang": "fr", "article_no": "33", "content": "Art. 33. — Le jour de repos hebdomadaire est fixé au vendredi.", "source_url": "https://j/90-11", "date": "1990-04-21"},
]


class FakeLLM:
    def __init__(self, reply="x"):
        self.reply, self.calls, self.stats = reply, [], {"api_calls": 0, "cache_hits": 0}

    def generate(self, prompt, system="", use_cache=True):
        self.calls.append((system, prompt))
        self.stats["api_calls"] += 1
        return self.reply(prompt) if callable(self.reply) else self.reply


@pytest.fixture(scope="module")
def legal(tmp_path_factory):
    return LegalKB(make_db(), write_amendements(tmp_path_factory.mktemp("a") / "am.yaml"))


def pipe(legal, mode="regles", reply="x", passages=PASSAGES, **kw):
    llm = FakeLLM(reply)
    return RagPipeline(Retriever(passages), llm, legal, mode, seuil_dense=None, today=TODAY, **kw), llm


# ---------- date et langue ----------
@pytest.mark.parametrize("q,expected", [
    ("Que prévoyait la loi en 1993 ?", "1993-01-01"), ("Quel était le régime le 15 mars 1995 ?", "1995-03-15"),
    ("Quel était le régime en mars 1995 ?", "1995-03-01"), ("règle au 12/03/1997", "1997-03-12"),
    ("règle valable le 1996-07-10", "1996-07-10"), ("ما كان الحكم سنة ١٩٩٣؟", "1993-01-01"),
])
def test_detect_date(q, expected):
    assert detect_date(q, TODAY)[0] == expected


@pytest.mark.parametrize("q", ["Quelle est la durée légale ?", "Que dit la loi 90-11 ?", "Quel délai en 2026 ?", "Décret 94-77 du texte"])
def test_no_date_in_question(q):
    assert detect_date(q, TODAY)[0] is None


def test_detect_lang():
    assert detect_lang("Quel est le jour de repos ?") == "fr" and detect_lang("ما هو يوم الراحة الأسبوعية؟") == "ar"


# ---------- mode regles ----------
def test_today_abrogated_article_is_replaced_and_model_sees_the_current_rule(legal):
    p, llm = pipe(legal, reply="La durée légale est de 40 heures par semaine [ordonnance 97-03 art. 2].")
    a = p.answer("Quelle est la durée légale de travail par semaine ?")
    system, prompt = llm.calls[0]
    assert system == SYSTEM_V2 and a.date_ref == "2026-11-28" and a.date_note == "aujourd'hui"
    assert "quarante (40)" in prompt and "quarante quatre (44)" not in prompt
    assert "ABROGÉ depuis le 1997-03-12" in prompt and "DATE DE RÉFÉRENCE : 2026-11-28" in prompt
    assert not a.refused and a.verification.ok and a.verification.n_citations == 1
    assert any(t.startswith("R3 abrogation") for t in a.trace) and any(t.startswith("R10") for t in a.trace)


def test_question_in_1995_gets_the_rule_of_the_time(legal):
    p, llm = pipe(legal, reply="En 1995 la durée légale est de 44 heures [loi 90-11 art. 22].")
    a = p.answer("Quelle était la durée légale de travail par semaine en 1995 ?")
    prompt = llm.calls[0][1]
    assert a.date_ref == "1995-01-01" and "quarante quatre (44)" in prompt and "quarante (40)" not in prompt
    assert a.verification.ok and "sera abrogée le 1997-03-12 par ordonnance 97-03" in llm.calls[0][1]     # l'évolution ultérieure est dite au modèle
    assert any("pas encore en vigueur" in why for _, _, why in a.excluded)          # ord. 97-03 écartée


def test_old_version_is_served_instead_of_the_retrieved_text(legal):
    """L'index contient la rédaction de 1990 de l'art. 12 ; la question date de 2026 -> version de 1996."""
    p, llm = pipe(legal, reply="Le CDD [loi 90-11 art. 12].")
    p.answer("Dans quels cas un contrat de travail à durée déterminée peut-il être conclu ?")
    prompt = llm.calls[0][1]
    assert "temporaires par nature" in prompt and "[loi 90-11 art. 12 bis" in prompt


def test_force_a_date(legal):
    p, llm = pipe(legal, reply="44 heures [loi 90-11 art. 22].")
    a = p.answer("Quelle est la durée légale de travail par semaine ?", date_ref="1992-06-01")
    assert a.date_ref == "1992-06-01" and a.date_note == "date imposée" and "quarante quatre (44)" in llm.calls[0][1]


def test_all_candidates_excluded_refuses_without_calling_the_model(legal):
    autres = [{"pid": f"x{i}", "text_ref": "ordonnance:97-03", "lang": "fr", "article_no": str(i), "content": f"Art. {i}. — Disposition sans rapport sur les caisses.",
               "source_url": "u", "date": "1997-01-11"} for i in (3, 4)]
    p97_art4 = dict(PASSAGES[1], pid="p97b", article_no="4")        # art. 4 de l'ord. 97-03 : aucun renvoi vers un article ancien
    p, llm = pipe(legal, passages=[p97_art4] + autres)
    a = p.answer("Quelle est la durée légale hebdomadaire de travail ?", date_ref="1995-01-01")
    assert a.refused and a.refusal_rule.startswith("R0") and llm.calls == [] and a.text == REFUS["fr"]


# ---------- garde-fous ----------
@pytest.mark.parametrize("mode", ["v2", "regles"])
def test_foreign_law_is_refused_without_any_call(legal, mode):
    p, llm = pipe(legal, mode)
    a = p.answer("Quelle est la durée légale de travail par semaine en France ?")
    assert a.refused and a.refusal_rule.startswith("G1") and llm.calls == [] and a.hits == []


def test_unrelated_question_is_refused_by_the_gate(legal):
    p, llm = pipe(legal, "regles")
    a = p.answer("Comment fonctionne un moteur diesel ?")
    assert a.refused and a.refusal_rule.startswith(("G2", "G4")) and llm.calls == []


def test_plain_rag_has_no_guard_and_always_calls_the_model(legal):
    p, llm = pipe(legal, "v1", reply="Je ne sais pas.")
    a = p.answer("Quelle est la recette du couscous ?")
    assert len(llm.calls) == 1 and llm.calls[0][0] == SYSTEM_V1 and a.verification is None


def test_model_refusal_is_recorded(legal):
    p, llm = pipe(legal, reply=REFUS["fr"])
    a = p.answer("Quel est le jour de repos hebdomadaire ?")
    assert a.refused and a.refusal_rule == "modèle" and a.verification is None


# ---------- contrôles ----------
def test_invented_citation_and_number_are_reported(legal):
    p, _ = pipe(legal, reply="Le repos est de 2 jours [loi 90-11 art. 99].")
    a = p.answer("Quel est le jour de repos hebdomadaire ?")
    assert not a.verification.ok
    assert a.verification.count("citation_fausse") == 1 and a.verification.count("nombre_absent") == 1


def test_abrogated_article_cited_as_current_is_reported(legal):
    p, _ = pipe(legal, reply="La durée est de 44 heures [loi 90-11 art. 22].")
    a = p.answer("Quelle est la durée légale de travail par semaine ?")
    assert a.verification.count("article_abroge_cite") == 1


def test_judge_option_adds_one_call(legal):
    def reply(prompt):
        return "1:OUI" if "PHRASES" in prompt else "Le repos est le vendredi [loi 90-11 art. 33]."
    p, llm = pipe(legal, reply=reply, judge=True)
    a = p.answer("Quel est le jour de repos hebdomadaire ?")
    assert len(llm.calls) == 2 and a.llm_calls == 2 and a.verification.ok


def test_prompt_stays_under_budget(legal):
    p, llm = pipe(legal, reply="x")
    p.answer("Quelle est la durée légale de travail par semaine ?")
    system, prompt = llm.calls[0]
    assert (len(system) + len(prompt)) // 3 < 4000


def test_format_answer_sections(legal):
    p, _ = pipe(legal, reply="La durée légale est de 40 heures par semaine [ordonnance 97-03 art. 2].")
    a = p.answer("Quelle est la durée légale de travail par semaine ?")
    txt = format_answer(a, trace=True)
    for s in ("RÉPONSE :", "SOURCES :", "NOTES DES RÈGLES :", "RAISONNEMENT (règles appliquées) :", "VÉRIFICATIONS :", "ne remplace pas l'avis d'un avocat"):
        assert s in txt
    assert "ordonnance 97-03 art. 2" in txt and "https://j/97-03" in txt


def test_unknown_mode_and_missing_legal_kb(legal):
    with pytest.raises(ValueError):
        RagPipeline(Retriever(PASSAGES), FakeLLM(), None, "regles")
    with pytest.raises(ValueError):
        RagPipeline(Retriever(PASSAGES), FakeLLM(), legal, "inconnu")
