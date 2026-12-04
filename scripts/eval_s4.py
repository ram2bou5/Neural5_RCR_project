"""Semaine 4 - Évaluation chiffrée : LLM seul / RAG v1 / RAG v2 / RAG + règles (cours « RAG », tableau comparatif).

Questions : eval/questions_test.csv (30 : 12 « dev » de la semaine 1 + 18 « test », dont 10 en arabe et 6 hors corpus).
Systèmes  : v1      recherche + consigne vague
            v2      + consigne à règles, garde-fous (refus avant le modèle), contrôles
            regles  + règles juridiques (versions à la date, abrogations, voisins, divergences, priorités)
            llm_seul : réponses de la semaine 1 (eval/llm_seul.csv), aucun appel de plus
Mesures automatiques (une réponse « correcte » reste à confirmer à la main : colonne correcte_manuel du CSV) :
  bon_passage      un article attendu figure parmi les passages envoyés au modèle
  cite_attendu     la réponse cite un article attendu (approximation de « réponse correcte »)
  fidele           aucune alerte (citation inventée, nombre absent des passages, article abrogé cité)
  refus_correct    question hors périmètre refusée / refus_a_tort : question valide refusée
  anachronisme     article interdit à la date de la question (pas encore créé, abrogé…) cité ou envoyé au modèle

QUOTA : chaque appel ~2 500 jetons ; limite Groq 8 000 jetons/min et 200 000/jour PAR PERSONNE. Le script espace les appels
(~20 s), s'arrête à --max-calls et REPREND grâce au cache. Une seule personne lance l'évaluation puis committe data/llm_cache
(les autres rejouent le cache sans appel). Avant de lancer : python scripts/eval_s4.py --dry-run (aucun appel, estime le quota).

Usage
  python scripts/eval_s4.py --dry-run                  # aucune requête au modèle : décisions + estimation du quota
  python scripts/eval_s4.py --calibrate                # scores par question pour choisir les seuils (aucun appel au modèle)
  python scripts/eval_s4.py --systems v1,v2,regles     # évaluation complète (appels réels, mis en cache)
  python scripts/eval_s4.py --stub-llm                 # teste le script avec de fausses réponses (n'écrit pas dans docs/)
"""
import argparse
import csv
import math
import os
import re
import time
from collections import defaultdict

os.environ.setdefault("OMP_NUM_THREADS", "1")

from jurideazor.config import ROOT, load_config
from jurideazor.llm.client import LLMClient
from jurideazor.reasoning.evalutil import answer_keys, forbidden_keys, key_matches, load_questions as load_all_questions
from jurideazor.reasoning.gate import hors_perimetre, lexical_coverage
from jurideazor.reasoning.legal import LegalKB
from jurideazor.reasoning.prompts import estimate_tokens
from jurideazor.reasoning.rag import MODES, RagPipeline
from jurideazor.reasoning.refs import is_refusal, parse_citations
from jurideazor.reasoning.retrieve import Retriever
from jurideazor.reasoning.verify import ABROGATION_WORDS, verify

TPM = 8000


def load_questions(which: str) -> list[dict]:
    """which : « all » (30 questions), « dev » (12, semaine 1) ou « test » (18 questions écrites ensuite)."""
    return load_all_questions(ROOT, which)


def score(q: dict, a, verification) -> dict:
    hors = q["hors_perimetre"] == "oui"
    exp, loose = answer_keys(q)
    forb = forbidden_keys(q)
    cits = parse_citations(a.text) if not a.refused else []
    item_keys = [(i.ref, i.no) for i in a.items]
    s = {"hors": hors, "refuse": a.refused, "regle_refus": a.refusal_rule}
    s["refus_correct"] = hors and a.refused
    s["refus_a_tort"] = (not hors) and a.refused
    s["hors_repondu"] = hors and not a.refused
    if not hors and exp:
        # un article interdit à cette date ne compte jamais comme « bon passage »
        s["bon_passage"] = any(key_matches(r, n, k, loose) and not any(key_matches(r, n, f) for f in forb) for r, n in item_keys for k in exp)
        s["cite_attendu"] = any(key_matches(c.ref, c.no, k, loose) for c in cits for k in exp)
    mentions_abrog = any(w in a.text.lower() for w in ABROGATION_WORDS)
    s["anachronisme"] = bool(forb) and (any(key_matches(r, n, k) for r, n in item_keys for k in forb) or
                                         (not mentions_abrog and any(key_matches(c.ref, c.no, k) for c in cits for k in forb)))
    if verification is not None and not a.refused:
        s["fidele"] = verification.ok
        s["alertes"] = "; ".join(f"{x.kind}: {x.detail}" for x in verification.alerts)
    return s


def pct(num, den):
    return f"{num}/{den} ({100 * num / den:.0f} %)" if den else "n/a"


def summarize(rows: list[dict]) -> dict:
    out = {}
    inn = [r for r in rows if not r["hors"]]
    out["bon_passage"] = pct(sum(bool(r.get("bon_passage")) for r in inn if "bon_passage" in r), sum(1 for r in inn if "bon_passage" in r))
    out["cite_attendu"] = pct(sum(bool(r.get("cite_attendu")) for r in inn if "cite_attendu" in r), sum(1 for r in inn if "cite_attendu" in r))
    ans = [r for r in rows if not r["refuse"] and "fidele" in r]
    out["fidele"] = pct(sum(r["fidele"] for r in ans), len(ans)) if ans else "n/a"
    out["refus_correct"] = pct(sum(r["refus_correct"] for r in rows if r["hors"]), sum(1 for r in rows if r["hors"]))
    out["refus_a_tort"] = pct(sum(r["refus_a_tort"] for r in inn), len(inn))
    out["anachronisme"] = f"{sum(r['anachronisme'] for r in rows)}"
    return out


class StubLLM:
    stats = {"api_calls": 0, "cache_hits": 0}
    model = "stub"

    def generate(self, prompt, system="", use_cache=True):
        return "Réponse de test sans valeur juridique [loi 90-11 art. 22]."


class NoLLM(StubLLM):
    def generate(self, prompt, system="", use_cache=True):
        self.n = getattr(self, "n", 0) + 1
        self.tokens = getattr(self, "tokens", 0) + estimate_tokens(system + prompt) + 350
        return "(dry-run)"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--systems", default="v1,v2,regles", help="liste parmi v1,v2,regles,llm_seul")
    ap.add_argument("--questions", choices=["all", "dev", "test"], default="all", help="all = 30 questions ; dev = 12 d'origine ; test = 18 écrites ensuite")
    ap.add_argument("--no-dense", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--stub-llm", action="store_true")
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--max-calls", type=int, default=45, help="arrêt après ce nombre d'appels RÉELS (reprise possible : cache)")
    args = ap.parse_args()

    cfg = load_config()
    rag = cfg.get("rag", {}) or {}
    qs = load_questions(args.questions)
    retriever = Retriever.from_cfg(cfg, use_dense=not args.no_dense)
    if retriever.dense_error:
        print(f"[recherche] {retriever.dense_error}")

    if args.calibrate:
        calibrate(qs, retriever)
        return

    legal = LegalKB.from_cfg(cfg)
    if not legal.ready:
        print("[règles] table relations vide : lancez scripts/build_versions.py (semaine 3) avant d'évaluer le mode « regles ».")
    llm = NoLLM() if args.dry_run else StubLLM() if args.stub_llm else LLMClient(cfg)
    systems = [s.strip() for s in args.systems.split(",") if s.strip()]
    details, summary, calls_done = [], {}, 0
    start_calls = llm.stats["api_calls"]

    for sysname in systems:
        rows = []
        if sysname == "llm_seul":
            seul = {r["id"]: r for r in csv.DictReader(open(ROOT / "eval/llm_seul.csv", encoding="utf-8"))} if (ROOT / "eval/llm_seul.csv").exists() else {}
            for q in qs:
                if q["id"] not in seul:
                    continue
                text = seul[q["id"]]["reponse_llm_seul"]
                from jurideazor.reasoning.rag import Answer
                a = Answer(q["question"], "llm_seul", q["langue"], "", text=text, refused=is_refusal(text))
                a.refusal_rule = "modèle" if a.refused else ""
                sc = score(q, a, None)
                sc.pop("bon_passage", None)                      # le LLM seul n'a pas de passages
                if "cite_attendu" in sc:                          # le LLM seul n'a pas de passages : on cherche « art. N » dans son texte
                    sc["cite_attendu"] = any(re.search(rf"(?i)art(?:icle|\.)?\s*{re.escape(k[1])}\b", text) for k in answer_keys(q)[0])
                rows.append(sc)
                details.append({"systeme": sysname, "id": q["id"], "question": q["question"], "reponse": text.replace("\n", " "), **{k: v for k, v in sc.items()}})
            summary[sysname] = (summarize(rows), len(rows), 0, 0)
            continue
        if sysname not in MODES:
            raise SystemExit(f"système inconnu : {sysname}")
        pipe = RagPipeline(retriever, llm, legal if sysname == "regles" else None, sysname, k=rag.get("k", 5),
                           seuil_dense=rag.get("seuil_dense", 0.78), seuil_couverture=rag.get("seuil_couverture", 0.40),
                           max_chars=rag.get("max_chars", 900), max_tokens=rag.get("max_tokens", 3500), judge=args.judge)
        n_calls = 0
        for i, q in enumerate(qs, 1):
            if llm.stats["api_calls"] - start_calls >= args.max_calls and not args.dry_run and not args.stub_llm:
                print(f"\n-- limite de {args.max_calls} appels réels atteinte : relancez la commande plus tard, le cache reprend où l'on s'est arrêté.")
                break
            before = llm.stats["api_calls"]
            a = pipe.answer(q["question"], date_ref=q.get("date_reference") or None)
            v = a.verification
            if v is None and not a.refused and sysname == "v1":
                v = verify(a.text, a.items, q["question"])
            sc = score(q, a, v)
            rows.append(sc)
            n_calls += a.llm_calls
            details.append({"systeme": sysname, "id": q["id"], "question": q["question"], "date": a.date_ref, "reponse": a.text.replace("\n", " "),
                            "passages": " | ".join(f"{i.ref}#{i.no}" for i in a.items), "regle_testee": q.get("regle_testee", ""),
                            "correcte_manuel": "", **sc})
            new = llm.stats["api_calls"] - before
            print(f"[{sysname} {i}/{len(qs)}] {q['id']}: " + ("refus " + a.refusal_rule if a.refused else "répondu") + f" | {a.llm_calls} appel(s), {new} réel(s)", flush=True)
            if new and not args.stub_llm and not args.dry_run:
                time.sleep(max(4.0, math.ceil((estimate_tokens(a.text) + 2500) / TPM * 60) + 2))      # respecte ~8 000 jetons/min
        summary[sysname] = (summarize(rows), len(rows), n_calls, 0)

    if args.dry_run:
        print(f"\nDRY-RUN : {llm.n} appels au modèle seraient faits, ≈ {llm.tokens} jetons (quota Groq : 200 000/jour/personne). "
              f"Durée ≈ {llm.n * 20 // 60} min avec l'espacement du script.")
        return

    cols = ["systeme", "id", "question", "date", "regle_testee", "reponse", "passages", "hors", "refuse", "regle_refus", "bon_passage",
            "cite_attendu", "fidele", "refus_correct", "refus_a_tort", "hors_repondu", "anachronisme", "alertes", "correcte_manuel"]
    suffix = "_stub" if args.stub_llm else ""
    with open(ROOT / f"eval/resultats_s4{suffix}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(details)

    lines = [f"# Évaluation semaine 4 — {len(qs)} questions" + (" (STUB : réponses factices, sans valeur)" if args.stub_llm else ""), "",
             f"Modèle : {getattr(llm, 'model', '?')} | recherche : {'hybride BM25 + E5' if not retriever.dense_error else 'BM25 seul'} | "
             f"seuils : dense {rag.get('seuil_dense', 0.78)}, couverture {rag.get('seuil_couverture', 0.40)}", "",
             "| Système | questions | bon passage | cite l'article attendu | fidèle (0 alerte) | refus correct | refus à tort | anachronismes | appels |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s, (m, n, calls, _) in summary.items():
        lines.append(f"| {s} | {n} | {m['bon_passage']} | {m['cite_attendu']} | {m['fidele']} | {m['refus_correct']} | {m['refus_a_tort']} | {m['anachronisme']} | {calls} |")
    lines += ["", "« Cite l'article attendu » approxime « réponse correcte » : à confirmer à la main (colonne `correcte_manuel` de `eval/resultats_s4.csv`).",
              "", "## Détail des alertes de vérification", ""]
    for d in details:
        if d.get("alertes"):
            lines.append(f"- **{d['systeme']} / {d['id']}** : {d['alertes']}")
    lines += ["", "## Questions où un système se trompe", ""]
    for d in details:
        flags = [k for k in ("refus_a_tort", "hors_repondu", "anachronisme") if d.get(k)]
        if d.get("bon_passage") is False:
            flags.append("mauvais passage")
        if flags:
            lines.append(f"- {d['systeme']} / {d['id']} : {', '.join(flags)}")
    if not args.stub_llm:
        (ROOT / "docs/preuves").mkdir(parents=True, exist_ok=True)
        (ROOT / "docs/preuves/comparaison_s04.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n" + "\n".join(lines))


def calibrate(qs, retriever):
    print(f"{'id':5} {'hors':4} {'dense':>6} {'couv.':>5} {'G1':>3}  question")
    in_d, out_d, in_c, out_c = [], [], [], []
    for q in qs:
        g1 = bool(hors_perimetre(q["question"]))
        hits = retriever.search(q["question"], k=5)
        dense = [h.dense for h in hits if h.dense is not None]
        d = max(dense) if dense else None
        c = lexical_coverage(q["question"], [h.content for h in hits]) if hits else 0.0
        hors = q["hors_perimetre"] == "oui"
        if not g1:                                                    # G1 refuse déjà les questions de droit étranger
            (out_d if hors else in_d).append(d); (out_c if hors else in_c).append(c)
        print(f"{q['id']:5} {'oui' if hors else 'non':4} {('%.3f' % d) if d is not None else '  -  ':>6} {c:5.2f} {'G1' if g1 else '':>3}  {q['question'][:60]}")
    def advise(name, inn, out):
        inn, out = [x for x in inn if x is not None], [x for x in out if x is not None]
        if not inn or not out:
            print(f"{name} : pas assez de données"); return
        lo, hi = min(inn), max(out)
        if lo > hi:
            print(f"{name} : séparable — min des questions valides {lo:.3f} > max des questions hors périmètre {hi:.3f} → seuil conseillé ≈ {(lo + hi) / 2:.3f}")
        else:
            print(f"{name} : PAS séparable ({lo:.3f} ≤ {hi:.3f}) → garder un seuil prudent ≤ {lo:.3f} (évite les refus à tort) et ajouter des questions hors périmètre")
    print(); advise("seuil_dense", in_d, out_d); advise("seuil_couverture", in_c, out_c)
    print("À reporter dans config/config.yaml, section rag: (seuil_dense, seuil_couverture).")


if __name__ == "__main__":
    main()
