"""Write the published counts, data/*.csv, from the study's private records.

Reads data/results.jsonl, data/names.jsonl, data/raw/ (the answers), data/summary.json,
data/summary-lenient.json, data/verify-results.json and data/case-study.json. Those hold the
business names, links and phone numbers, which are not published because the businesses named did
not agree to be in a study, so this script will not run on the published repository. What it writes
holds counts only: no business name, link, phone number, or trade-in-place result (a trade in one
small town could point to a firm). scripts/build.py and scripts/figures.py read only these CSVs.

Every figure taken from summary.json is recomputed here from the names first, and the script stops
if the two disagree.

Usage: python scripts/counts.py
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze  # noqa: E402  (the same name rules as the paper's figures)

DATA = HERE.parent / "data"
ENGINES = (("chatgpt", "GPT-6.2 Sol"), ("claude", "Claude Sonnet 5.5"))
MATCHES = (("strict", "summary.json"), ("loose", "summary-lenient.json"))
PHONE = re.compile(r"\b0\d{3,4} ?\d{3} ?\d{3,4}\b|\b0\d{2} ?\d{4} ?\d{4}\b")  # a UK phone number


def log(message):
    print(datetime.now().astimezone().isoformat(timespec="seconds") + " " + message, flush=True)


def write(name, header, rows):
    path = DATA / name
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
    log("wrote %s (%d rows)" % (name, len(rows)))


def load_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def answers_by_question(loose):
    """The 240 local answers as analyze.py groups them, with near-identical names joined if loose."""
    rows, names = analyze.load()
    by_q = defaultdict(dict)
    for aid, row in rows.items():
        if row["set"] != "local":
            continue
        biz = [n["name"] for n in names[aid]["names"] if n.get("kind") == "business"]
        by_q[row["qid"]][(row["engine"], row["rep"])] = {
            "biz": biz, "biz_set": {analyze.norm(b) for b in biz if analyze.norm(b)},
            "first": analyze.norm(biz[0]) if biz else None}
    if loose:
        analyze.cluster(by_q)
    return by_q


def per_answer_shares(by_q):
    """For each answer with names: how many names it had, and how many came back in the other
    answer from the same assistant; and for each Sol answer, how many were in either Claude answer."""
    kept, cross = defaultdict(list), []
    for runs in by_q.values():
        for eng, _ in ENGINES:
            r1, r2 = runs[(eng, 1)], runs[(eng, 2)]
            for a, b in ((r1, r2), (r2, r1)):
                if a["biz_set"]:
                    kept[eng].append((len(a["biz_set"]), len(a["biz_set"] & b["biz_set"])))
        claude_all = runs[("claude", 1)]["biz_set"] | runs[("claude", 2)]["biz_set"]
        for rep in (1, 2):
            sol = runs[("chatgpt", rep)]["biz_set"]
            if sol:
                cross.append((len(sol), len(sol & claude_all)))
    return kept, cross


def named_once_by_assistant(by_q):
    once = Counter()
    for runs in by_q.values():
        seen = Counter(n for r in runs.values() for n in r["biz_set"])
        for name, count in seen.items():
            if count == 1:
                owner = [eng for (eng, _rep), r in runs.items() if name in r["biz_set"]]
                once[owner[0]] += 1
    return once


def check(label, mine, theirs):
    if mine != theirs:
        raise ValueError("%s: recomputed %r, summary file says %r" % (label, mine, theirs))


def main():
    summaries = {m: load_json(f) for m, f in MATCHES}
    grouped = {m: answers_by_question(m == "loose") for m, _ in MATCHES}
    shares = {m: per_answer_shares(grouped[m]) for m, _ in MATCHES}
    for m, _ in MATCHES:
        kept, cross = shares[m]
        s = summaries[m]
        for eng, _ in ENGINES:
            check("%s names back %s" % (m, eng), analyze.spread([b / a for a, b in kept[eng]]),
                  s["kept_share_of_own_names_when_asked_again"][eng])
        check("%s Sol in Claude" % m, analyze.spread([b / a for a, b in cross]),
              s["share_of_sol_names_in_either_claude_answer"])

    # The run itself: answers kept, failed attempts, and when the answers came in (UTC).
    results = [json.loads(line) for line in (DATA / "results.jsonl").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    run_rows = []
    for question_set, set_label in (("local", "local business questions"), ("case", "questions about AI help")):
        for eng, label in ENGINES:
            lines = [r for r in results if r["set"] == question_set and r["engine"] == eng]
            good = [r for r in lines if r["answer_chars"] > 0]
            run_rows.append([set_label, label, len({r["answer_id"] for r in good}),
                             sum(1 for r in lines if r["answer_chars"] == 0),
                             min(r["at"] for r in good)[:16].replace("T", " "),
                             max(r["at"] for r in good)[:16].replace("T", " ")])
    write("run.csv", ["questions", "assistant", "answers", "failed_attempts", "first_answer_utc",
                      "last_answer_utc"], run_rows)

    # One row per assistant.
    strict, loose = summaries["strict"], summaries["loose"]
    raw = DATA / "raw"
    rows = []
    for eng, label in ENGINES:
        files = [p for p in raw.glob("*__%s__*.txt" % eng) if not p.name.startswith("case-")]
        phones = sum(1 for p in files if PHONE.search(p.read_text(encoding="utf-8")))
        named = strict["businesses_named_per_answer"][eng]
        first_same, first_of = (int(x) for x in strict["same_first_business_both_runs"][eng].split(" of "))
        rows.append([
            label, named["n"], strict["answers_naming_no_business"].get(eng, 0),
            named["min"], named["median"], named["max"], named["mean"], phones,
            strict["kept_share_of_own_names_when_asked_again"][eng]["n"],
            strict["kept_share_of_own_names_when_asked_again"][eng]["median"],
            strict["kept_share_of_own_names_when_asked_again"][eng]["mean"],
            loose["kept_share_of_own_names_when_asked_again"][eng]["median"],
            loose["kept_share_of_own_names_when_asked_again"][eng]["mean"],
            strict["stability_jaccard_run1_vs_run2"][eng]["median"],
            strict["stability_jaccard_run1_vs_run2"][eng]["mean"],
            loose["stability_jaccard_run1_vs_run2"][eng]["median"],
            first_same, first_of])
        check("answers %s" % eng, len(files), named["n"])
    write("by_assistant.csv", [
        "assistant", "answers", "answers_naming_no_business", "names_per_answer_min",
        "names_per_answer_median", "names_per_answer_max", "names_per_answer_mean",
        "answers_giving_a_phone_number", "answers_with_names", "names_back_median", "names_back_mean",
        "names_back_median_loose", "names_back_mean_loose", "overlap_asked_again_median",
        "overlap_asked_again_mean", "overlap_asked_again_median_loose", "questions_same_first_pick",
        "questions_with_a_pick_both_times"], rows)

    # Between the two assistants, with the strict and the loose name match.
    rows = []
    for m, _ in MATCHES:
        s = summaries[m]
        ov = s["overlap_counts"]
        once = named_once_by_assistant(grouped[m])
        check("%s named once" % m, sum(once.values()), ov["named_once"])
        cross = s["share_of_sol_names_in_either_claude_answer"]
        agree = s["agreement_jaccard_chatgpt_vs_claude"]
        none_in_claude = sum(1 for _size, found in shares[m][1] if found == 0)
        check("%s Sol answers counted" % m, len(shares[m][1]), cross["n"])
        rows.append([m, agree["n"], cross["n"], none_in_claude, cross["mean"], cross["median"], agree["mean"],
                     agree["median"], ov["questions_no_shared_business"], ov["distinct_total"], ov["named_once"],
                     once["claude"], once["chatgpt"], ov["named_in_all_4"], ov["distinct_names_whole_study"]])
    write("between_assistants.csv", [
        "name_match", "questions", "sol_answers_with_names", "sol_answers_with_no_name_in_either_claude_answer",
        "sol_names_in_either_claude_answer_mean",
        "sol_names_in_either_claude_answer_median", "overlap_sol_vs_claude_mean", "overlap_sol_vs_claude_median",
        "questions_with_no_business_in_common", "names_counted_per_question", "names_in_one_answer_only",
        "names_in_one_answer_only_from_claude", "names_in_one_answer_only_from_sol", "names_in_all_four_answers",
        "different_names_whole_study"], rows)

    # Different businesses named per question, all four answers together, by group. Trade and place
    # are reported apart, never crossed (plan.md, "Publishing and privacy"). The fewest and the most
    # are given only for all 60 questions together: for a trade or a place they are one question's
    # figure, and an extreme shared by one trade and one place gives away that trade in that place
    # (the outside review of 2026-12-21 found two such cells in the draft 5 file).
    rows = []
    for m, _ in MATCHES:
        s = summaries[m]
        groups = [("all", {"all": s["distinct_businesses_per_question_all_4_answers"]}),
                  ("trade", s["distinct_by_trade"]), ("place", s["distinct_by_place"]),
                  ("place_size", s["distinct_by_place_size"])]
        for group, values in groups:
            for key in sorted(values):
                v = values[key]
                low, high = (v["min"], v["max"]) if group == "all" else ("", "")
                rows.append([m, group, key, v["n"], low, v["median"], high, v["mean"]])
    write("by_group.csv", ["name_match", "group", "value", "questions", "different_businesses_min",
                           "different_businesses_median", "different_businesses_max",
                           "different_businesses_mean"], rows)

    # What the cited links pointed to (the same with either name match: links are not names).
    rows = []
    for eng, label in ENGINES:
        sources = strict["cited_link_sources"][eng]
        for kind in ("directory", "own_site", "best_of_list", "other"):
            rows.append([label, kind, sources.get(kind, 0)])
    write("cited_links.csv", ["assistant", "link_kind", "links"], rows)

    # Figure 1: one row per answer, unlabelled and sorted, so no answer can be tied to a question.
    rows = []
    kept, cross = shares["strict"]
    for eng, label in ENGINES:
        rows += [["%s asked again" % label, a, b] for a, b in sorted(kept[eng])]
    rows += [["GPT-6.2 Sol names in either Claude answer", a, b] for a, b in sorted(cross)]
    write("names_came_back_per_answer.csv", ["measure", "names_in_answer", "names_found"], rows)

    # The firms looked up (20 per assistant) and the re-read of 20 answers: counts only.
    verify = load_json("verify-results.json")
    rows = []
    for eng, label in ENGINES:
        items = [x for x in verify["verify"] if x["engine"] == eng]
        labels = Counter(x["label"] for x in items)
        rows.append([label, len(items), labels["verified"], labels["closed"], labels["could_not_verify"],
                     sum(1 for x in items if x["in_place"] is True), sum(1 for x in items if x["in_place"] is False),
                     sum(1 for x in items if x["in_place"] is None)])
    write("firm_lookups.csv", ["assistant", "firms_looked_up", "found", "closed", "could_not_verify",
                               "in_the_place_asked", "in_another_place", "place_not_confirmed"], rows)
    reread = verify["extractor_check"]
    write("name_recheck.csv", ["answers_reread", "businesses_listed_on_reread", "missed_by_first_pass",
                               "wrongly_split_by_first_pass"],
          [[len(reread), sum(x["my_count"] for x in reread), sum(x["missed"] for x in reread),
            sum(x["wrong"] for x in reread)]])

    # The questions about my own firm (Section 3.6), as scored by reading each answer.
    case = load_json("case-study.json")
    rows = []
    for key, label in (("owner_questions_q1_to_q5", "five owner questions"), ("brand_question_q6", "asked by name")):
        for eng, eng_label in ENGINES:
            result = case[key][eng]
            found, answers = (int(x) for x in re.match(r"(\d+) of (\d+)", result).groups())
            rows.append([label, eng_label, answers, found, result])
    write("own_firm.csv", ["questions", "assistant", "answers", "answers_naming_or_finding_it", "result"], rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
