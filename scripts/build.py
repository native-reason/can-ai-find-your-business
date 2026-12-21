"""Build paper/paper.html from paper/paper.src.html and the counts in data/*.csv, then print paper/paper.pdf.

Every number in the paper comes from the CSV files in data/ (written by scripts/counts.py) through
a {{MARKER}}, so none is copied by hand. This script runs on the published repository as it is.
The PDF is printed by a headless browser with a throwaway profile, so no window opens.

Usage: python scripts/build.py [--status "Draft 6, 21 December 2026. Not yet published."]
       [--release "(date of release)"] [--no-pdf]
"""
import argparse
import csv
import datetime
import html
import re
import shutil
import subprocess
import sys
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

STUDY = Path(__file__).resolve().parent.parent
DATA = STUDY / "data"
SRC = STUDY / "paper" / "paper.src.html"
OUT_HTML = STUDY / "paper" / "paper.html"
OUT_PDF = STUDY / "paper" / "paper.pdf"
TEMPLATES = STUDY / "templates"  # the post and summary templates are kept private
# Headless only. Chrome first: Brave hung in headless print mode on this machine (2026-11-18).
BROWSERS = [Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]
ENGINES = {"chatgpt": "GPT-6.2 Sol", "claude": "Claude Sonnet 5.5"}
TRADE_LABEL = {"plumber": "Plumber", "electrician": "Electrician", "accountant": "Accountant",
               "hairdresser": "Hairdresser", "dentist": "Dentist", "cafe": "Cafe", "florist": "Florist",
               "solicitor": "Solicitor", "builder": "Builder", "groomer": "Dog groomer"}
SIZE_LABEL = {"london": "London boroughs", "city": "Cities", "town": "Market towns"}


def log(message):
    print(datetime.datetime.now().astimezone().isoformat(timespec="seconds") + " " + message, flush=True)


def number(text):
    value = float(text)
    return int(value) if value.is_integer() and "." not in text else value


def table(name):
    """A CSV file as a list of dicts, with numbers read as numbers."""
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for key, value in row.items():
            if re.fullmatch(r"-?\d+(\.\d+)?", value):
                row[key] = number(value)
    return rows


def keyed(rows, column):
    return {row[column]: row for row in rows}


def half_up(x):
    """Round halves up (22.5 to 23), as a reader re-adding the CSVs by hand would; Python's round()
    rounds halves to the even number."""
    return int(Decimal(str(round(x, 9))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def pct(part, whole):
    return "%d%%" % half_up(100.0 * part / whole) if whole else "n/a"


def num(x, places=0):
    return ("%." + str(places) + "f") % x


def num_half_up(x, places):
    """x to the given places, halves rounded up (8.95 to 9.0), as half_up does for percentages."""
    step = Decimal(1).scaleb(-places)
    return str(Decimal(str(round(x, 9))).quantize(step, rounding=ROUND_HALF_UP))


def spread_table(caption, rows, label_head):
    """Median and mean only: for a trade or a place, the fewest and the most are one question's
    figure, so data/by_group.csv leaves them out (scripts/counts.py)."""
    body = "".join("<tr><td>%s</td><td class=n>%s</td><td class=n>%s</td></tr>"
                   % (html.escape(label),
                      num(s["different_businesses_median"], 1 if s["different_businesses_median"] % 1 else 0),
                      num_half_up(s["different_businesses_mean"], 1))
                   for label, s in rows)
    return ('<div class="tablewrap"><div class="caption">%s</div><table><thead><tr><th>%s</th>'
            '<th class=n>Median</th><th class=n>Mean</th></tr></thead><tbody>%s'
            '</tbody></table></div>' % (caption, label_head, body))


def fills():
    out = {}
    by_eng = {eng: row for eng, label in ENGINES.items() for row in table("by_assistant.csv")
              if row["assistant"] == label}
    for eng, a in by_eng.items():
        e = eng.upper()
        out["MEDIAN_NAMED_" + e] = num(a["names_per_answer_median"])
        out["MAX_NAMED_" + e] = num(a["names_per_answer_max"])
        out["NONE_NAMED_" + e] = str(a["answers_naming_no_business"])
        out["STAB_" + e] = pct(a["overlap_asked_again_median"], 1)
        out["STAB_L_" + e] = pct(a["overlap_asked_again_median_loose"], 1)
        out["FIRST_SAME_" + e] = "%d of %d" % (a["questions_same_first_pick"], a["questions_with_a_pick_both_times"])
        out["KEPT_" + e] = pct(a["names_back_median"], 1)
        out["KEPT_L_" + e] = pct(a["names_back_median_loose"], 1)
        out["PHONE_" + e] = "%d of %d" % (a["answers_giving_a_phone_number"], a["answers"])
    out["ANSWERS"] = str(sum(a["answers"] for a in by_eng.values()))
    out["NONE_NAMED_ALL"] = str(sum(a["answers_naming_no_business"] for a in by_eng.values()))
    between = keyed(table("between_assistants.csv"), "name_match")
    s, sl = between["strict"], between["loose"]
    out["SOL_IN_CLAUDE"] = pct(s["sol_names_in_either_claude_answer_mean"], 1)
    out["SOL_IN_CLAUDE_L"] = pct(sl["sol_names_in_either_claude_answer_mean"], 1)
    out["SOL_NONE_IN_CLAUDE"] = "%d of %d" % (s["sol_answers_with_no_name_in_either_claude_answer"],
                                              s["sol_answers_with_names"])
    out["SOL_NONE_IN_CLAUDE_L"] = str(sl["sol_answers_with_no_name_in_either_claude_answer"])
    out["DISTINCT_STUDY"] = str(s["different_names_whole_study"])
    out["AGREE_MEAN"] = pct(s["overlap_sol_vs_claude_mean"], 1)
    out["AGREE_MEAN_L"] = pct(sl["overlap_sol_vs_claude_mean"], 1)
    out["AGREE_MEDIAN"] = pct(s["overlap_sol_vs_claude_median"], 1)
    out["QUESTIONS"] = str(s["questions"])
    out["NO_SHARED"] = str(s["questions_with_no_business_in_common"])
    out["NO_SHARED_L"] = str(sl["questions_with_no_business_in_common"])
    out["DISTINCT_TOTAL"] = str(s["names_counted_per_question"])
    out["ONCE"] = str(s["names_in_one_answer_only"])
    out["ONCE_PCT"] = pct(s["names_in_one_answer_only"], s["names_counted_per_question"])
    out["ONCE_PCT_L"] = pct(sl["names_in_one_answer_only"], sl["names_counted_per_question"])
    out["ONCE_CLAUDE"] = str(s["names_in_one_answer_only_from_claude"])
    out["ONCE_SOL"] = str(s["names_in_one_answer_only_from_sol"])
    out["ALL4"] = str(s["names_in_all_four_answers"])
    out["ALL4_L"] = str(sl["names_in_all_four_answers"])
    groups = [g for g in table("by_group.csv") if g["name_match"] == "strict"]
    out["DISTINCT_MEDIAN"] = num([g for g in groups if g["group"] == "all"][0]["different_businesses_median"])
    sizes = {g["value"]: g for g in groups if g["group"] == "place_size"}
    for key, marker in (("town", "TOWN_MEDIAN"), ("city", "CITY_MEDIAN"), ("london", "LONDON_MEDIAN")):
        median = sizes[key]["different_businesses_median"]
        out[marker] = num(median, 1 if median % 1 else 0)
    links = table("cited_links.csv")
    for eng, label in ENGINES.items():
        mine = {r["link_kind"]: r["links"] for r in links if r["assistant"] == label}
        total = sum(mine.values())
        out["LINKS_" + eng.upper()] = str(total)
        for kind in ("directory", "own_site", "best_of_list"):
            out["%s_%s" % (kind.upper(), eng.upper())] = pct(mine.get(kind, 0), total)
    out["TABLE_SIZE"] = spread_table(
        "<b>Table 2.</b> Different businesses named per question, all four answers together, by kind of place "
        "(20 questions each). The fewest and the most are not given for a group, as each is one question's figure.",
        [(SIZE_LABEL[k], sizes[k]) for k in ("london", "city", "town")], "Place")
    trades = [(TRADE_LABEL[g["value"]], g) for g in groups if g["group"] == "trade"]
    out["TABLE_TRADE"] = spread_table(
        "<b>Table 3.</b> Different businesses named per question, all four answers together, by trade (6 places each; "
        "the fewest and the most are not given).",
        sorted(trades, key=lambda r: (-r[1]["different_businesses_median"], r[0])), "Trade")
    rows = []
    for eng, label in ENGINES.items():
        rows.append("<tr><td>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td><td class=n>%s</td></tr>"
                    % (label, out["MEDIAN_NAMED_" + eng.upper()], out["KEPT_" + eng.upper()],
                       out["FIRST_SAME_" + eng.upper()], out["DIRECTORY_" + eng.upper()]))
    out["TABLE_MAIN"] = ('<div class="tablewrap"><div class="caption"><b>Table 1.</b> The two assistants side by side '
                         '(%s questions, two answers each; medians across answers).</div><table><thead><tr><th>Assistant</th>'
                         '<th class=n>Named per<br>answer (median)</th><th class=n>Names back when<br>asked again (median)</th>'
                         '<th class=n>Same first<br>pick</th><th class=n>Cited links that<br>are directories</th>'
                         '</tr></thead><tbody>%s</tbody></table></div>' % (out["QUESTIONS"], "".join(rows)))
    own = table("own_firm.csv")
    for eng, label in ENGINES.items():
        out["CASE_OWNER_" + eng.upper()] = [r for r in own if r["assistant"] == label
                                            and r["questions"] == "five owner questions"][0]["result"]
        out["CASE_BRAND_" + eng.upper()] = [r for r in own if r["assistant"] == label
                                            and r["questions"] == "asked by name"][0]["result"]
    lookups = keyed(table("firm_lookups.csv"), "assistant")
    for eng, label in ENGINES.items():
        f = lookups[label]
        out["VER_" + eng.upper()] = "%d of %d" % (f["found"], f["firms_looked_up"])
        out["CLOSED_" + eng.upper()] = str(f["closed"])
        out["NOTVER_" + eng.upper()] = str(f["could_not_verify"])
        out["OUTPLACE_" + eng.upper()] = str(f["in_another_place"])
    out["PLACE_CONFIRMED"] = str(sum(f["in_the_place_asked"] for f in lookups.values()))
    out["FOUND_TOTAL"] = str(sum(f["found"] for f in lookups.values()))
    out["PLACE_UNCONFIRMED"] = str(sum(f["firms_looked_up"] - f["in_the_place_asked"] for f in lookups.values()))
    out["VERIFY_TOTAL"] = str(sum(f["firms_looked_up"] for f in lookups.values()))
    per = {f["firms_looked_up"] for f in lookups.values()}
    if len(per) != 1:
        raise ValueError("the paper says the same number of firms was looked up per assistant")
    out["LOOKUP_PER"] = str(per.pop())
    recheck = table("name_recheck.csv")[0]
    out["EXTRACT_N"] = str(recheck["answers_reread"])
    out["EXTRACT_MISSED"] = str(recheck["missed_by_first_pass"])
    out["EXTRACT_WRONG"] = str(recheck["wrongly_split_by_first_pass"])
    out["EXTRACT_TOTAL"] = str(recheck["businesses_listed_on_reread"])
    run = table("run.csv")
    if any(r["failed_attempts"] for r in run):
        raise ValueError("the paper says no answer failed, but run.csv lists failed attempts")
    out["ANSWERS_AI_HELP"] = str(sum(r["answers"] for r in run if r["questions"] == "questions about AI help"))
    out["ANSWERS_ALL"] = str(sum(r["answers"] for r in run))
    out["RUN_FIRST"] = min(r["first_answer_utc"] for r in run)[-5:]
    out["RUN_LAST"] = max(r["last_answer_utc"] for r in run)[-5:]
    out.update(astra_fills())
    return out


LINK_KIND = {"directory": "a directory", "own_site": "the firm's own website", "best_of_list": "a \"best of\" list",
             "other": "\"other\""}


def split(row):
    """Where a count falls between the two assistants' answers, in words."""
    sol, claude = row["GPT-6.2 Sol"], row["Claude Sonnet 5.5"]
    if not claude:
        return "all in Sol answers"
    if not sol:
        return "all in Claude answers"
    return "%d in Sol answers and %d in Claude answers" % (sol, claude)


def astra_fills():
    """The outside check of the name and link sorting (Section 2.6), from data/astra_check.csv."""
    a = keyed(table("astra_check.csv"), "measure")
    out = {"ASTRA_N": str(a["answers"]["both"]), "ASTRA_PER": str(a["answers"]["GPT-6.2 Sol"]),
           "ASTRA_STUDY_BIZ": str(a["study_businesses"]["both"]), "ASTRA_BOTH": str(a["businesses_in_both"]["both"]),
           "ASTRA_NEAR": str(a["businesses_in_both_near_match"]["both"]),
           "ASTRA_SAME_ANSWERS": str(a["answers_with_the_same_businesses"]["both"]),
           "ASTRA_SAME_SOL": str(a["answers_with_the_same_businesses"]["GPT-6.2 Sol"]),
           "ASTRA_SAME_CLAUDE": str(a["answers_with_the_same_businesses"]["Claude Sonnet 5.5"]),
           "ASTRA_ANS_LEFT": str(a["answers_with_a_business_left_out_by_astra"]["both"]),
           "ASTRA_ANS_ADDED": str(a["answers_with_a_business_added_by_astra"]["both"])}
    if a["answers"]["GPT-6.2 Sol"] != a["answers"]["Claude Sonnet 5.5"]:
        raise ValueError("the paper says the outside check took the same number of answers per assistant")
    left_out, added = a["businesses_study_only"], a["businesses_astra_only"]
    out["ASTRA_LEFT_OUT"] = "%d (%s)" % (left_out["both"], split(left_out)) if left_out["both"] else "none"
    out["ASTRA_ADDED"] = "%d (%s)" % (added["both"], split(added)) if added["both"] else "none"
    study, astra, both = a["study_links"]["both"], a["astra_links"]["both"], a["links_in_both"]["both"]
    if study == astra == both:
        links = "Both listed the same %d cited links" % both
    else:
        links = "The first pass listed %d cited links and Astra %d, %d of them the same" % (study, astra, both)
    same = a["links_in_both_same_kind"]["both"]
    links += " and sorted %d of them the same way" % same
    differ = [(m[len("kind_"):].split("_vs_"), r["both"]) for m, r in a.items() if m.startswith("kind_")]
    if differ:
        parts = ["%d the first pass called %s and Astra %s" % (n, LINK_KIND[x], LINK_KIND[y]) for (x, y), n in differ]
        links += "; of the rest, " + "; ".join(parts)
    out["ASTRA_LINKS"] = links
    if sum(n for _, n in differ) != both - same:
        raise ValueError("astra_check.csv: the link kinds that differ do not add up")
    return out


def find_browser():
    for path in BROWSERS:
        if path.exists():
            return path
    raise RuntimeError("no headless browser found")


def print_pdf(html_file, pdf_file):
    browser = find_browser()
    profile = Path(tempfile.mkdtemp(prefix="paper-pdf-"))
    command = [str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
               "--user-data-dir=%s" % profile, "--no-pdf-header-footer", "--virtual-time-budget=4000",
               "--print-to-pdf=%s" % pdf_file, html_file.as_uri()]
    if pdf_file.exists():
        pdf_file.unlink()
    browser_log = profile / "browser.log"  # a file, not a pipe: helper processes keep pipes open
    try:
        with browser_log.open("w", encoding="utf-8", errors="replace") as handle:
            process = subprocess.Popen(command, stdout=handle, stderr=subprocess.STDOUT)
            try:
                returncode = process.wait(timeout=120)
            except subprocess.TimeoutExpired:
                process.kill()
                returncode = "timeout"
        tail = browser_log.read_text(encoding="utf-8", errors="replace")[-800:]
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if not pdf_file.exists():
        raise RuntimeError("printing failed with %s (exit %s): %s" % (browser.name, returncode, tail))
    log("wrote %s (%d KB)" % (pdf_file.name, pdf_file.stat().st_size // 1024))


def main():
    parser = argparse.ArgumentParser()
    # Pass both on publication: the defaults describe the current draft.
    parser.add_argument("--status", default="Draft 6, 21 December 2026. Not yet published.")
    parser.add_argument("--release", default="(date of release)", help="the date in the versions table")
    parser.add_argument("--no-pdf", action="store_true")
    args = parser.parse_args()
    text = SRC.read_text(encoding="utf-8")
    values = fills()
    values["STATUS_LINE"] = html.escape(args.status)
    values["RELEASE_DATE"] = html.escape(args.release)
    for key, value in values.items():
        text = text.replace("{{%s}}" % key, value)
    left = sorted(set(re.findall(r"\{\{([A-Z0-9_]+)\}\}", text)))
    if left:
        raise ValueError("markers with no value: %s" % left)
    bad = [ch for ch in set(text) if ch in "\u2013\u2014\u2015\u2018\u2019\u201c\u201d"]
    if bad:
        raise ValueError("long dashes or curly quotes in the paper: %s" % bad)
    if TEMPLATES.exists():  # the post and summary use the same numbers as the paper
        for name, limit in (("post", 1300), ("summary", 300)):
            body = (TEMPLATES / ("%s.src.txt" % name)).read_text(encoding="utf-8")
            for key, value in values.items():
                body = body.replace("{{%s}}" % key, html.unescape(value))  # plain text, not HTML
            if re.search(r"\{\{[A-Z0-9_]+\}\}", body):
                raise ValueError("markers left in %s" % name)
            if any(ch in body for ch in "\u2013\u2014\u2015"):
                raise ValueError("long dashes in %s" % name)
            if len(body) >= limit:
                raise ValueError("%s.txt is %d characters, the limit is %d" % (name, len(body), limit))
            (STUDY / ("%s.txt" % name)).write_text(body, encoding="utf-8")
    else:
        log("no templates folder: post.txt and summary.txt not rebuilt")
    OUT_HTML.write_text(text, encoding="utf-8")
    log("wrote %s" % OUT_HTML.name)
    if not args.no_pdf:
        print_pdf(OUT_HTML, OUT_PDF)
    return 0


if __name__ == "__main__":
    sys.exit(main())
