# Can AI find your business?

**GPT-6.2 Sol and Claude Sonnet 5.5 asked for local firms in six English places.**
Joseph Riggs, Native Reason Ltd, London. Native Reason research note 3.

GPT-6.2 Sol and Claude Sonnet 5.5, with web search, through their command-line tools, were each asked "Can you recommend a good [trade] in [place]?" for 10 trades in 6 English places, twice, and the businesses they named were compared. The short answer is on page 1 of the paper; the method, the limits and every number follow it.

[Read the paper (PDF)](paper/paper.pdf)

## What is in this repository

| Path | What it is |
|---|---|
| `paper/paper.pdf` | The paper |
| `paper/paper.src.html` | Its source; `scripts/build.py` fills in every number from the files in `data/` and prints the PDF |
| `paper/figures/` | The two figures as SVG and PNG, drawn by `scripts/figures.py` from the files in `data/` |
| `data/rules.md` | The rules written before the run, with every later change logged |
| `data/by_assistant.csv` | Per assistant: answers, names per answer, names back when asked again, same first pick, answers giving a phone number |
| `data/between_assistants.csv` | The two assistants compared, with names matched exactly and with near-matches joined |
| `data/by_group.csv` | Different businesses named per question: overall, by trade, by place and by kind of place (median and mean; the fewest and the most only overall) |
| `data/cited_links.csv` | What each assistant's cited links pointed to |
| `data/names_came_back_per_answer.csv` | Figure 1: for each answer, how many names it had and how many came back (no question labels) |
| `data/firm_lookups.csv`, `data/name_recheck.csv` | The two checks in Section 2.6, as counts |
| `data/astra_check.csv` | The check from outside Claude in Section 2.6, added on 21 December 2026: GPT-6.3 Astra's sorting of 20 answers against the study's, as counts |
| `data/own_firm.csv` | The questions about my own firm (Section 3.6) |
| `data/run.csv` | Answers and failed attempts per assistant, and when the answers came in |
| `scripts/study_config.py` | The question wording, trades, places, assistants, repeats and seed |
| `scripts/run.py` | Ask the questions |
| `scripts/extract.py` | Sort the names and links in each answer |
| `scripts/analyze.py` | Work out every measure |
| `scripts/counts.py` | Write the counts in `data/` |
| `scripts/rules_copy.py` | Write `data/rules.md` from the study's plan |
| `scripts/astra_check.py` | Draw the 20 answers for the outside check, and count where GPT-6.3 Astra's sorting and the study's agree |

**What is not here.** The answers, the business names, links and phone numbers in them, and the list of firms looked up are not published, because the businesses named did not agree to be in a study. So `run.py`, `extract.py`, `analyze.py`, `counts.py`, `rules_copy.py` and `astra_check.py` show what was done but will not run on this repository as it stands; `build.py` and `figures.py` do, from the CSV files. Counts are given by trade and by place, never for one trade in one place, because one trade in one small town could point to a single firm. For the same reason the fewest and the most different businesses per question are given only for all 60 questions together, not for a trade or a place, where each would be one question's figure. Results for single questions are not published either, so the figures worked out question by question are given as the totals, medians and means the scripts computed and cannot be re-added from these files; the shares of names that came back (Figure 1) can.

`run.py` is the script that ran on 22 November 2026, with two changes made in December 2026 for publication: its three engine calls (a clean settings folder, and a call to each assistant), which it took from a private helper script, are copied in unchanged, and its settings, read at the time from a JSON file, are in `study_config.py` with the same values. In `data/rules.md`, a private file path is shown as a placeholder.

## Licence

CC BY 4.0 for the paper, figures and data; MIT for the scripts. See `LICENSE`.
