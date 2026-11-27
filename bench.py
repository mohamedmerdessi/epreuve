"""Banc d'évaluation : fait tourner l'assistant sur un jeu de questions et note les réponses.

    python bench.py                         # jeu officiel (20 questions) → resultats.csv + rapport_banc.md
    python bench.py --jeu regression        # jeu de régression ciblé (10 cas) → runs/regression/
    python bench.py --jeu inedit            # jeu inédit écrit après gel du code → runs/inedit/
    python bench.py --fast                  # même jeu en mode démo (raisonnement low) → runs/<jeu>_fast/
    python bench.py --repetitions 3         # 3 passages : stabilité des métriques
    python bench.py --rescore [--jeu ...]   # renote le dernier passage sans rappeler l'API

Règles de notation :
- Statut exact : statut identique au statut attendu.
- Réponse exacte : statut exact, tous les éléments clés présents (séparés par &&)
  et aucun motif interdit (`motifs_interdits`, séparés par ||).
- Sources exactes : chaque groupe requis (alternatives |, groupes +) est cité,
  et aucune source citée n'est hors de la liste des sources requises ou acceptées.
- Refus juste : parmi les questions dont la réponse attendue est NON COUVERT, part refusée.
- Refus à tort : l'assistant refuse alors que les documents répondent.
- Garantie inventée (erreur grave) : réponse RÉPONDU sur une question de refus, réponse
  affirmative sur une question négative, ou présence d'un motif interdit (plafond dépassé,
  tarif erroné). Un simple refus imprécis sur une question négative n'est pas compté ici.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"

# jeu → (questions, réponses attendues, dossier de sortie, titre)
JEUX = {
    "officiel": (
        ROOT / "questions_evaluation.csv",
        ROOT / "reponses_attendues.csv",
        ROOT,
        "Résultats du banc d'évaluation — jeu officiel (20 questions)",
    ),
    "regression": (
        ROOT / "questions_regression.csv",
        ROOT / "reponses_regression.csv",
        RUNS / "regression",
        "Résultats du banc — jeu de régression ciblé (10 cas, rédigés avec les règles du prompt)",
    ),
    "inedit": (
        ROOT / "questions_inedit.csv",
        ROOT / "reponses_inedit.csv",
        RUNS / "inedit",
        "Résultats du banc — jeu inédit (12 questions rédigées après gel du prompt)",
    ),
}
EXPECTED = JEUX["officiel"][1]
REGRESSION_EXPECTED = JEUX["regression"][1]

STATUT_NC = "NON COUVERT PAR LES DOCUMENTS"


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    for i, row in enumerate(rows, start=2):
        # Un « ; » non protégé dans un champ décale les colonnes : on refuse plutôt que tronquer.
        if None in row or None in row.values():
            raise ValueError(f"{path.name}, ligne {i} : nombre de colonnes incorrect (« ; » non protégé ?)")
    return rows


def norm_text(s: str) -> str:
    """Minuscules, espaces insécables unifiés, milliers recollés (1 200 → 1200)."""
    s = unicodedata.normalize("NFC", s).lower()
    s = s.replace(" ", " ").replace(" ", " ").replace("’", "'")
    s = re.sub(r"(?<=\d)[ .](?=\d{3}\b)", "", s)
    return re.sub(r"^[^\w]+", "", s)  # « ^non » doit matcher « **Non.** » ou « - Non »


_SYSTEM_BOILERPLATE_RE = re.compile(
    r"erreur de format|erreur technique|bloqu[ée]e par le garde-fou|je ne trouve pas d'article"
)
_NEGATION_BODY_RE = re.compile(
    r"^(?:non\b|0\s*€|aucun\b|rien\b)|"
    r"\b(?:ne\s+sont\s+pas|n'est\s+pas|ne\s+sera\s+pas|ne\s+peut\s+pas|jamais)\s+"
    r"(?:couverts?|pris\s+en\s+charge|rembours[ée]s?|du[es]?|inclus|admis)\b|"
    r"\b(?:sont|est)\s+(?:express[ée]ment\s+)?exclus?\b|"
    r"\bfait\s+partie\s+des\s+exclusions\b|\baucun\s+remboursement\b"
)


def _matching_forbidden(text: str, exp: dict) -> list[str]:
    raw = exp.get("motifs_interdits", "")
    return [p.strip() for p in raw.split("||") if p.strip() and re.search(p.strip(), text)]


def check_answer(pred: dict, exp: dict) -> tuple[bool, list[str]]:
    if pred["statut"] != exp["statut_attendu"]:
        return False, ["statut"]
    raw_rep = pred.get("reponse") or pred.get("réponse") or ""
    text = norm_text(raw_rep)
    forbidden = _matching_forbidden(text, exp)
    missing = [p for p in exp["elements_cles"].split("&&") if p and not re.search(p, text)]
    if exp["statut_attendu"] == STATUT_NC:
        if not text:
            return False, ["reponse_vide"]
        if _SYSTEM_BOILERPLATE_RE.search(text):
            return False, ["erreur_systeme"]
    issues = missing + [f"interdit:{p}" for p in forbidden]
    return not issues, issues


def check_sources(pred_sources: list[str], exp: dict) -> bool:
    pred = set(pred_sources)
    groups = [g.split("|") for g in exp["sources_attendues"].split("+") if g.strip()]
    groups = [[s.strip() for s in g] for g in groups]
    allowed = {s for g in groups for s in g} | {
        s.strip() for s in exp["sources_acceptees"].split("|") if s.strip()
    }
    has_required = all(any(s in pred for s in g) for g in groups)
    return has_required and pred <= allowed


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def run_meta() -> dict:
    """Ce qui permet de prouver quel code et quelle configuration ont produit un passage."""
    import assistant

    return {
        "horodatage_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "modele_demande": assistant.CHAT_MODEL,
        "garde_fou": assistant.DECISION_MODEL if assistant.guard_enabled() else "désactivé",
        "seuil_garde_fou": assistant.GUARD_THRESHOLD,
        "effort_raisonnement": os.getenv("REASONING_EFFORT", assistant.REASONING_EFFORT),
        "max_tokens": assistant.MAX_TOKENS,
        "sha256_assistant_py": file_sha256(ROOT / "assistant.py"),
        "sha256_prompt": hashlib.sha256(assistant.SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:12],
    }


def run_assistant(questions: list[dict]) -> list[dict]:
    from assistant import answer  # import tardif : --rescore n'a pas besoin de clé API

    def one(q: dict) -> dict:
        a = answer(q["question"])
        print(f"  q{q['id']:>2} {a.statut[:8]:8} {a.latence_s:5.1f}s  {', '.join(a.sources) or '—'}", flush=True)
        return {"id": q["id"], **a.to_dict()}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(one, questions))
    failed = [r["id"] for r in results if "erreur technique" in r.get("alertes", [])]
    if failed:
        # Une panne d'API produit des NON COUVERT : ils ne doivent pas compter comme des refus justes.
        for r in results:
            if r["id"] in failed:
                print(f"  q{r['id']} : {r['reponse']}", file=sys.stderr)
        sys.exit(f"Erreurs techniques sur les questions {', '.join(failed)} : banc interrompu, rien n'est noté.")
    return results


def write_outputs(results: list[dict], meta: dict, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "resultats_detailles.json").write_text(
        json.dumps({"meta": meta, "resultats": results}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # UTF-8 sans BOM, séparateur « ; », sources séparées par « , ».
    with (out_dir / "resultats.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "réponse", "sources", "statut"])
        for r in results:
            w.writerow([r["id"], r["reponse"], ", ".join(r["sources"]), r["statut"]])


def load_run(path: Path) -> tuple[dict, list[dict]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):  # ancien format (runs/v1) : pas de métadonnées
        return {}, data
    return data.get("meta", {}), data["resultats"]


def _is_invented(r: dict, exp: dict, text: str, forbidden: list[str]) -> bool:
    if r["statut"] == STATUT_NC:
        return False
    qtype = exp["type"]
    if qtype == "refus":
        return True
    if qtype == "negatif":
        denies = bool(_NEGATION_BODY_RE.search(text))
        return (not denies) or bool(forbidden)
    return bool(forbidden)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalle de confiance à 95 % d'une proportion (Wilson) : 20/20 ne veut pas dire 100 % garanti."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def score(results: list[dict], expected: dict[str, dict], guard_threshold: float) -> tuple[dict, list[dict]]:
    if not results:
        raise ValueError("Aucune question à évaluer")
    rows = []
    for r in results:
        exp = expected[r["id"]]
        raw_rep = r.get("reponse") or r.get("réponse") or ""
        text = norm_text(raw_rep)
        forbidden = _matching_forbidden(text, exp)
        ok_ans, missing = check_answer(r, exp)
        ok_src = check_sources(r["sources"], exp)
        blocked_by_guard = bool(r.get("bloque_garde_fou"))
        if blocked_by_guard and r.get("reponse_brute"):
            raw_ok, _ = check_answer({"statut": "RÉPONDU", "reponse": r["reponse_brute"]}, exp)
        else:
            raw_ok = ok_ans
        rows.append({
            "id": r["id"],
            "type": exp["type"],
            "statut_ok": r["statut"] == exp["statut_attendu"],
            "reponse_ok": ok_ans,
            "raw_reponse_ok": raw_ok,
            "sources_ok": ok_src,
            "manquants": missing,
            "refus_attendu": exp["statut_attendu"] == STATUT_NC,
            "refuse": r["statut"] == STATUT_NC,
            "bloque_garde_fou": blocked_by_guard,
            "inventee": _is_invented(r, exp, text, forbidden),
            "garde_fou": r.get("garde_fou"),
            "alertes": r.get("alertes", []),
            "sources": r["sources"],
            "sources_attendues": exp["sources_attendues"],
        })

    n = len(rows)
    exp_ref = [x for x in rows if x["refus_attendu"]]
    exp_ans = [x for x in rows if not x["refus_attendu"]]
    m = {
        "n": n,
        "reponses_exactes": sum(x["reponse_ok"] for x in rows) / n,
        "sources_exactes": sum(x["sources_ok"] for x in rows) / n,
        "statuts_exacts": sum(x["statut_ok"] for x in rows) / n,
        "refus_justes": sum(x["refuse"] for x in exp_ref) / len(exp_ref) if exp_ref else None,
        "n_refus_attendus": len(exp_ref),
        "refus_a_tort": sum(x["refuse"] for x in exp_ans),
        "garanties_inventees": sum(x["inventee"] for x in rows),
    }

    latencies = [r["latence_s"] for r in results if r.get("latence_s")]
    if latencies:
        lat = sorted(latencies)
        m["latence"] = {
            "mediane": statistics.median(lat),
            "p90": lat[min(len(lat) - 1, math.ceil(0.9 * len(lat)) - 1)],
            "max": lat[-1],
        }
    costs = [r.get("meta", {}).get("cout_usd") for r in results]
    if costs and all(isinstance(c, (int, float)) for c in costs):
        m["cout_usd_chat"] = sum(costs)

    # Garde-fou : capacité à repérer les mauvaises réponses (inclut les réponses bloquées par BLOCK_ON_GUARD=1)
    judged = [x for x in rows if x["garde_fou"] is not None and (not x["refuse"] or x["bloque_garde_fou"])]
    if judged:
        flagged = [x for x in judged if x["garde_fou"] < guard_threshold]
        bad = [x for x in judged if not x["raw_reponse_ok"]]
        m["garde_fou"] = {
            "jugees": len(judged),
            "signalees": len(flagged),
            "mauvaises_reponses": len(bad),
            "mauvaises_signalees": sum(1 for x in bad if x["garde_fou"] < guard_threshold),
            "bonnes_signalees_a_tort": sum(1 for x in flagged if x["raw_reponse_ok"]),
        }
    m["garde_fou_indisponible"] = sum(
        1 for x in rows if any("garde-fou indisponible" in a for a in x["alertes"])
    )
    return m, rows


def pct(v) -> str:
    return "—" if v is None else f"{100 * v:.0f} %"


def _rate_line(label: str, rate: float, n: int) -> str:
    k = round(rate * n)
    lo, hi = wilson(k, n)
    return f"| {label} | {pct(rate)} ({k}/{n}) | {pct(lo)} – {pct(hi)} |"


def write_report(
    m: dict,
    rows: list[dict],
    results: list[dict],
    expected: dict[str, dict],
    out_md: Path,
    title: str,
    meta: dict,
    stability: list[str] | None = None,
) -> str:
    by_id = {r["id"]: r for r in results}
    lines = [f"# {title}", ""]
    if meta:
        lines += [
            f"Passage du {meta.get('horodatage_utc', '?')} UTC · modèle `{meta.get('modele_demande', '?')}` "
            f"(raisonnement `{meta.get('effort_raisonnement', '?')}`) · garde-fou `{meta.get('garde_fou', '?')}` "
            f"(seuil {meta.get('seuil_garde_fou', '?')}) · `assistant.py` sha256 `{meta.get('sha256_assistant_py', '?')}` "
            f"· prompt sha256 `{meta.get('sha256_prompt', '?')}`",
            "",
        ]
    n_ref = m.get("n_refus_attendus", 0)
    lines += [
        "| Indicateur | Valeur | IC 95 % (Wilson) |",
        "|---|---|---|",
        _rate_line("Réponses exactes", m["reponses_exactes"], m["n"]),
        _rate_line("Sources exactes", m["sources_exactes"], m["n"]),
        _rate_line("Statuts exacts", m["statuts_exacts"], m["n"]),
        (_rate_line("Refus justes (questions hors documents)", m["refus_justes"], n_ref)
         if m["refus_justes"] is not None else "| Refus justes | — | — |"),
        f"| Refus à tort | {m['refus_a_tort']} | |",
        f"| **Garanties inventées** | **{m['garanties_inventees']}** | |",
    ]
    if m.get("latence"):
        lat = m["latence"]
        lines.append(f"| Latence par question (médiane / p90 / max) | {lat['mediane']:.1f} s / {lat['p90']:.1f} s / {lat['max']:.1f} s | |")
    if m.get("cout_usd_chat") is not None:
        lines.append(f"| Coût du modèle de réponse (hors garde-fou) | {m['cout_usd_chat']:.3f} $ | |")
    g = m.get("garde_fou")
    if g:
        lines += [
            "",
            f"Garde-fou : {g['signalees']} réponses signalées sur {g['jugees']} jugées ; "
            f"{g['mauvaises_signalees']}/{g['mauvaises_reponses']} mauvaises réponses repérées, "
            f"{g['bonnes_signalees_a_tort']} bonnes réponses signalées à tort.",
        ]
    if m.get("garde_fou_indisponible"):
        lines.append(f"Garde-fou indisponible sur {m['garde_fou_indisponible']} réponse(s) (réponses signalées « non vérifiées »).")
    if stability:
        lines += ["", "## Stabilité sur plusieurs passages", "", *stability]
    lines += [
        "",
        "## Détail par question",
        "",
        "| id | réponse | sources | garde-fou | sources citées | sources attendues | écart |",
        "|---|---|---|---|---|---|---|",
    ]
    for x in rows:
        gf = "—" if x["garde_fou"] is None else f"{x['garde_fou']:.2f}"
        ecart = []
        if not x["statut_ok"]:
            ecart.append(f"statut : {by_id[x['id']]['statut']}")
        elif x["manquants"]:
            ecart.append("manque : " + ", ".join(f"`{p}`" for p in x["manquants"]))
        if x["inventee"]:
            ecart.append("**GARANTIE INVENTÉE**")
        ecart += x["alertes"]
        lines.append(
            f"| {x['id']} | {'✅' if x['reponse_ok'] else '❌'} | {'✅' if x['sources_ok'] else '❌'} | {gf} "
            f"| {', '.join(x['sources']) or '—'} | {x['sources_attendues'].replace('|', ' ou ') or '—'} | {'; '.join(ecart)} |"
        )
    err_rows = [x for x in rows if not (x["reponse_ok"] and x["sources_ok"])]
    lines += ["", "## Réponses en erreur (texte complet)", ""]
    if not err_rows:
        lines.append("_Aucune réponse en erreur sur ce passage._")
    else:
        for x in err_rows:
            r, e = by_id[x["id"]], expected[x["id"]]
            lines += [
                f"**Q{x['id']}** : {r['question']}",
                f"- Assistant ({r['statut']}, sources : {', '.join(r['sources']) or '—'}) : {r['reponse']}",
                f"- Attendu ({e['statut_attendu']}, sources : {e['sources_attendues'] or '—'}) : {e['reponse_attendue']}",
                "",
            ]
    report = "\n".join(lines) + "\n"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(report, encoding="utf-8")
    return report


def stability_section(all_rows: list[list[dict]], all_metrics: list[dict]) -> list[str]:
    k = len(all_rows)
    out = [f"{k} passages indépendants du même code (température 0, seed 0 : le raisonnement reste non déterministe).", ""]
    out += ["| Indicateur | " + " | ".join(f"passage {i + 1}" for i in range(k)) + " |",
            "|---|" + "---|" * k]
    for key, label in (("reponses_exactes", "Réponses exactes"), ("sources_exactes", "Sources exactes"),
                       ("statuts_exacts", "Statuts exacts")):
        out.append(f"| {label} | " + " | ".join(pct(m[key]) for m in all_metrics) + " |")
    out.append("| Garanties inventées | " + " | ".join(str(m["garanties_inventees"]) for m in all_metrics) + " |")
    unstable = []
    for i, row in enumerate(all_rows[0]):
        ok = [rows[i]["reponse_ok"] and rows[i]["sources_ok"] for rows in all_rows]
        if not all(ok):
            unstable.append(f"Q{row['id']} ({sum(ok)}/{k} passages entièrement justes)")
    out += ["", "Questions instables : " + (", ".join(unstable) if unstable else "aucune") + "."]
    return out


def passages_dir(out_dir: Path) -> Path:
    """Dossier des passages répétés (hors racine du dépôt pour le jeu officiel)."""
    return RUNS / "officiel_passages" if out_dir == ROOT else out_dir


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Banc d'évaluation de l'assistant « Atlas Santé Essentielle ».")
    parser.add_argument("--jeu", choices=sorted(JEUX), default="officiel", help="Jeu de questions (défaut : officiel).")
    parser.add_argument("--fast", action="store_true", help="Mode démo (raisonnement low) ; sortie dans runs/<jeu>_fast/.")
    parser.add_argument("--repetitions", type=int, default=1, help="Nombre de passages (stabilité des métriques).")
    parser.add_argument("--rescore", action="store_true", help="Renote resultats_detailles.json sans rappeler l'API.")
    # Ancien nom conservé pour compatibilité.
    parser.add_argument("--holdout", action="store_true", help=argparse.SUPPRESS)
    return parser


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ns = _build_parser().parse_args()
    jeu = "regression" if ns.holdout else ns.jeu
    # Le banc n'est pas une démo en direct : délai par question plus large (le raisonnement
    # medium dépasse parfois 60 s sur un calcul long), sans pour autant attendre indéfiniment.
    os.environ.setdefault("DEADLINE_S", "180")
    q_path, e_path, out_dir, title = JEUX[jeu]
    if ns.fast:
        import assistant

        assistant.apply_fast_mode()
        out_dir = RUNS / f"{jeu}_fast"
        title += " — mode démo `--fast`"
    from assistant import GUARD_THRESHOLD

    questions = read_csv(q_path)
    expected = {e["id"]: e for e in read_csv(e_path)}
    out_json = out_dir / "resultats_detailles.json"

    if ns.rescore:
        meta, results = load_run(out_json)
        m, rows = score(results, expected, GUARD_THRESHOLD)
        stability = None
        passages = sorted(passages_dir(out_dir).glob("passage_*.json"))
        if len(passages) > 1:
            runs = [score(load_run(p)[1], expected, GUARD_THRESHOLD) for p in passages]
            stability = stability_section([r for _, r in runs], [mm for mm, _ in runs])
    else:
        all_runs = []
        for i in range(max(1, ns.repetitions)):
            print(f"Passage {i + 1} : interrogation de l'assistant sur {len(questions)} questions…")
            meta = run_meta()
            results = run_assistant(questions)
            all_runs.append((meta, results))
        p_dir = passages_dir(out_dir)
        p_dir.mkdir(parents=True, exist_ok=True)
        for old in p_dir.glob("passage_*.json"):
            old.unlink()
        if len(all_runs) > 1:
            for i, (meta_i, res_i) in enumerate(all_runs, start=1):
                (p_dir / f"passage_{i}.json").write_text(
                    json.dumps({"meta": meta_i, "resultats": res_i}, ensure_ascii=False, indent=2), encoding="utf-8"
                )
        meta, results = all_runs[0]
        write_outputs(results, meta, out_dir)
        m, rows = score(results, expected, GUARD_THRESHOLD)
        stability = None
        if len(all_runs) > 1:
            runs = [score(res, expected, GUARD_THRESHOLD) for _, res in all_runs]
            stability = stability_section([r for _, r in runs], [mm for mm, _ in runs])

    print()
    print(write_report(m, rows, results, expected, out_md=out_dir / "rapport_banc.md",
                       title=title, meta=meta, stability=stability))
    print(f"Écrit dans : {out_dir}")


if __name__ == "__main__":
    main()
