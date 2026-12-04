"""Semaine 4 - Preuve « versions retrouvées » (question Q06 : que prévoyait la loi sur les cas de recours au CDD en 1993 ?).

  python scripts/preuve_q06.py     -> docs/preuves/q06_versions.md
Montre, pour les articles 12, 12 bis et 146 bis, la version en vigueur à la date de la question et aujourd'hui, avec les dates, le texte source
et la trace des règles. Aucun appel au modèle. Demande la table `relations` remplie (semaine 3).
"""
from jurideazor.config import ROOT, load_config
from jurideazor.reasoning.legal import Candidate, LegalKB
from jurideazor.reasoning.refs import label

L = "loi:90-11"


def main():
    kb = LegalKB.from_cfg(load_config())
    if not kb.ready:
        raise SystemExit("table relations vide : lancez d'abord scripts/build_versions.py (semaine 3)")
    nver = sum(1 for f in kb.static_facts if f[0] == "version")
    out = ["# Q06 — versions retrouvées : « Que prévoyait la loi sur les cas de recours au CDD en 1993 ? »", "",
           f"_Généré par `python scripts/preuve_q06.py` sur `data/jurideazor.sqlite` ({nver} versions, {len([f for f in kb.static_facts if f[0] == 'article'])} articles)._", "",
           "## Version retrouvée pour chaque date", "", "| Article | Date | État | Version valable du | au | Texte source | Remplacée / modifiée ensuite |", "|---|---|---|---|---|---|---|"]
    for no in ("12", "12 bis", "146 bis"):
        for d in ("1993-01-01", "2026-11-28"):
            v = kb.version_at(L, no, d)
            ver = v["version"] or {}
            out.append(f"| {label(L, no)} | {d} | {v['status']} | {ver.get('valid_from', '—')} | {ver.get('valid_to') or '—'} | {ver.get('source') or '—'} | {v['remplacee_depuis'] or '—'} |")
    d = kb.analyse([Candidate(L, "12")], "1993-01-01")
    out += ["", "## Dossier juridique donné au modèle pour Q06 (date 1993-01-01)", ""]
    for it in d.items:
        out += [f"**{it.header()}** ({it.origin})", "", "> " + " ".join(it.content.split())[:900], ""]
    out += ["Notes :", ""] + [f"* {n}" for n in d.all_notes()] + ["", "Écartés :", ""] + [f"* {label(r, n)} — {w}" for r, n, w in d.excluded]
    d2 = kb.analyse([Candidate(L, "12")], "1993-01-01")
    out += ["", "Trace des règles :", ""] + [f"1. {t}" for t in d2.trace] + [""]
    v12 = kb.version_at(L, "12", "1993-01-01")
    v13 = kb.version_at(L, "12", "2026-11-28")
    out += ["## Lecture", "", f"* en 1993 l'article 12 est la **version initiale** (valable du {v12['version']['valid_from']} jusqu'au {v12['remplacee_depuis']}), source `{v12['version']['source']}` ;",
            f"* aujourd'hui c'est la version du {v13['version']['valid_from']} (source `{v13['version']['source']}`) ;",
            "* les articles 12 bis et 146 bis n'existent pas en 1993 : ils ne doivent pas être cités pour cette date."]
    (ROOT / "docs/preuves").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/preuves/q06_versions.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
