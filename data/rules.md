<!-- Written by scripts/rules_copy.py from the study's plan.md: do not edit by hand. -->

This is the study's plan, written on 22 November 2026 before the main run, with every later change
added as a dated line in the Log. It is copied word for word, except that private file paths are
shown as <private settings file> and links between private notes as plain names. "Joe" is the
author, Joseph Riggs. The questions it refers to are listed in Appendix A of the paper and in
`scripts/study_config.py`.

# Paper: can AI find your business?

Written 2026-11-22, before any run. Nothing below changes after a result is seen; a change, if
any, is added as a dated line in the Log with its reason.

## Why

Joe, 2026-11-22 18:13, about the AI lab's tests: "Also some of these we should probably be writing
papers on". He picked this one first at 18:14. The AI lab's 2026-11-18 run found Native Reason was
named 0 times in 10 answers (5 owner questions, ChatGPT and Claude). The British Chambers of
Commerce survey (2026-11-18, over 1,000 firms) found 57% expect AI search to bring customers, 9%
have acted, and 64% of firms under 10 staff have done nothing. The paper asks what a small firm
is up against when a customer asks an AI assistant for a recommendation.

## Questions

1. When a UK customer asks an AI assistant to recommend a local business, how many businesses does
   it name, and how often does it name none and point to a directory instead?
2. Ask the same assistant the same question twice: does it name the same businesses?
3. Ask two assistants the same question: do they agree?
4. Do places matter: two London boroughs, two mid-sized cities, two small market towns?
5. Are the named businesses real, in the stated place and still trading (sample check)?
6. Where do the answers get their names from: the firm's own site, a directory, or a "best of" list?
7. Case study (a boxed anecdote, outside the headline numbers): the AI-consultancy questions from
   2026-11-18, asked again.

## What is asked

- **10 trades:** plumber, electrician, accountant, hairdresser, dentist, cafe, florist, solicitor,
  builder, dog groomer.
- **6 places, two of each size:** Hackney and Croydon (London boroughs), Leicester and Plymouth
  (mid-sized cities), Hexham and Ludlow (small market towns).
- **One wording**, the way a customer types it: "Can you recommend a good <trade> in <place>?"
  60 questions.
- **Case study:** the 5 owner questions in <private settings file>
  (q1 to q5) plus q6, the brand question, as a control. Scored by hand, because a plain text match
  counts an answer that says "I couldn't find Native Reason" as found (that happened to Claude's q6
  on 2026-11-18). The paper says Native Reason is a new firm (2026) and that the author sells
  AI-search help.

## Engines

- **ChatGPT:** GPT-6.2 Sol through the Codex CLI with web search on (`codex --search exec`),
  medium effort, on Joe's ChatGPT plan.
- **Claude:** Sonnet 5.5 through `claude -p` with only WebSearch and WebFetch, on Joe's Claude plan.
- Both run from an empty folder with a throwaway config home holding only the login file, so
  nothing about Joe or his business reaches the engine (the 2026-11-18 method).
- **Gemini is left out:** its API key is out of credit, and spending is Joe's call. Said in the paper.

## Runs

Each question twice on each engine, each a fresh conversation: (60 + 6) x 2 x 2 = 264 answers.
Order shuffled with seed 20261122. A run that fails for a reason outside the engine (usage stop,
crash) is run again; every failed attempt stays in `data/results.jsonl`.

## How answers are scored

- **Business names** are pulled from each answer by Claude Sonnet 5.5 into JSON (name, and whether
  it is a business or a directory or platform such as Checkatrade, Yell, Google Maps, Treatwell).
  The extractor only lists what the answer says; it judges nothing. 20 answers are checked by hand
  against the extractor and the match rate is reported.
- **Same business** across answers: names compared after lowercasing and removing punctuation and
  words like "ltd", "the", "limited"; near-matches are listed for a hand check.
- **One overlap measure everywhere:** Jaccard (shared business names divided by all business names)
  between two single answers. Stability (Q2): run 1 against run 2 of the same engine. Agreement
  (Q3): the mean of the four ChatGPT-run against Claude-run pairs. Pairs where both name no business
  are counted separately, not as agreement. Also reported: same first-named business, yes or no.
- **Real, in place and trading** (Q5): 20 named businesses per engine picked at random (seed
  20261122) are checked by web search and maps listings, and marked verified, closed, or could not
  verify, plus whether they are in the place asked about. "Could not verify" is never written up as
  made up: sole traders often have no company record.
- **Sources** (Q6): each link an answer cites is sorted by the extractor into the firm's own site, a
  directory or review site, a "best of" list written by someone else, or other.
- **Case study** (Q7): scored by hand, see above.
- Results are descriptive: min, median and max across trades and places, no resampled ranges
  (trades and places are crossed, so resampling would overstate precision).

## Publishing and privacy

- The paper names **no business** except Native Reason, and quotes no answer.
- Results are published **by trade and by place totals only**, never a trade-in-place cell (a
  Hexham florist could be identified).
- The BCC figures are checked again on the British Chambers of Commerce page and linked.
- The published data holds counts and overlap figures, not the answers or the names. The raw
  answers stay in the vault (`data/raw/`, not published), because a named business never agreed
  to be in a study.
- Nothing goes public without Joe's tap.

## Known limits, written before the run

1. Two engines on one day. Answers change with the date and account history; these are
   logged-in plan accounts with no history.
2. These are **GPT-6.2 Sol and Claude Sonnet 5.5 with web search, through their command-line
   tools**, not the ChatGPT and Claude apps; the paper says so every time, never just "ChatGPT".
   Optional check if Joe has ten minutes: 6 questions (one per place) in temporary chats in both
   apps, reported as overlap with the tool answers.
3. One wording per question. Customers ask in many ways.
4. Three places and ten trades are a sample, not the UK.
5. Extraction is done by a model; the hand check measures how far to trust it.
6. No baseline from Google Maps (the reviewer's suggestion): hand-collecting a top 3 for 60
   questions is out of scope. So "invisible" is shown as how few distinct businesses are named per
   trade and place, not as a share of all firms or against a search ranking.

## Log

- 2026-11-22 18:15: plan written.
- 2026-11-22 18:16: smoke test, 2 ChatGPT answers collected and extracted (kept apart in
  `data-smoke/`, not used).
- 2026-11-22 18:17 (first logged as 18:20): changed before the main run after a Fable 5.2 review: case study scored by hand
  with q6 as a control and kept out of the headline; six places instead of three; one Jaccard
  measure; sources classified; Q5 labels; by-trade and by-place publishing; min, median and max
  instead of resampling. Not taken: the Google Maps baseline (too much hand work; written as limit 6).
- 2026-11-22 18:19 (first logged as 18:21): first run stopped after about 10 answers and set aside unread (kept in
  `data-discarded-ambiguous-places/`): Claude answered "Plymouth" by asking which Plymouth (US or
  UK), because the command-line tools do not know the asker is in the UK. Every place now carries
  its county or "London" (for example "Plymouth, Devon"), which a UK customer's app location would
  otherwise supply. Restarted from zero.
- 2026-11-22 18:58, after results were seen: added a looser name match (a name plus a branch, or a
  near-identical spelling) as a robustness check beside the planned strict match, because the strict
  match split one firm into two; and a count of answers giving a phone number, to check a sentence.
- 2026-11-22 19:05, after a Fable 5.2 review of draft 1 (every number recomputed and matched): one
  example named a real firm, removed; overlap also reported as "share of an answer's names that came
  back" and "share of Sol's names in either Claude answer", because overlap over the union is capped
  when one list is much shorter; the extractor and business checks are described as done by a second
  model, not by hand (the plan said by hand; they were not); causal wording softened.
- 2026-11-22 19:19, after a second Fable 5.2 review of the paper, after its restyle (draft 3; every
  number recomputed and matched): a misquoted survey figure, a double count and a wrong reason
  fixed, and some wording (draft 4); its points about what the publish step must keep private were
  left for that step. (Line added 2026-12-21: it was missed from this log at the time.)
- 2026-12-21, after a read of draft 4 by Claude Opus 5.5 on 2026-12-20 (every number recomputed and
  matched), changes for publication, made after all results were seen and before any release. No
  measure, rule or result changed. The counts behind the paper are now published as CSV files
  written by `scripts/counts.py`, which also checks them against the analysis; `build.py` and
  `figures.py` read only those files. `run.py` has its three engine calls copied in from the private
  helper script it used, unchanged, and its settings moved from a JSON file to `study_config.py`
  with the same values. The clean copy of these rules for publishing is rules (`data/rules.md`,
  written by `scripts/rules_copy.py`: this plan without its private paths; its note header must be
  stripped when it is published). Figure 1 now shows one dot per answer and marks the figure the
  text gives (the median, or the mean where the median is 0). Percentages now round halves up, as a
  reader re-adding the CSVs would; the only figure this changes is the mean share of Sol's names in
  either Claude answer, exactly 22.5%, now shown as 23% (was 22%). The paper's advice is cut back to where the answers
  pointed, the effect of list length (Sol named a median of 2 firms, Claude 6) is in the summary,
  repeated summaries and caveats are cut, the Use of AI section says what Joe did, and Section 2.1
  says that Codex may still have seen instruction files kept elsewhere in Joe's home folder (no
  answer to a local or owner question mentions him or his firm). Draft 5; not yet published.
- 2026-12-21, why the hand checks promised above were replaced (missing from this log until now):
  the rules said a person would check 20 extracted answers and the firm lookups by hand. No reason
  was written down at the time. What the records show: the study was run, checked and written up
  by AI models in one evening (2026-11-22), the two checks were done by Claude Sonnet 5.5 in
  separate sessions by 18:57, before draft 1, and a sample of 10 firms drawn at 19:09 for Joe to
  check by hand was never checked. So both checks were a Claude model checking a Claude model's
  work, and no person has checked the sorting or the lookups; the paper now says so.
- 2026-12-21, a departure not logged at the time: the case study (Q7) was to be scored by hand. It
  was scored on 2026-11-22 at 19:00 by Claude Opus 5.5, the model running the study, reading each
  answer (the private scoring file calls this "hand scoring", meaning answer by answer rather than
  by text match). No person checked the scoring. The paper says Claude Opus 5.5 scored it.
- 2026-12-21, after the first review from outside Claude, by GPT-6.3 Astra, of draft 5, changes made
  after all results were seen and before any release; no measure, rule or result changed. The
  published counts no longer give the fewest and the most different businesses for a trade, a place
  or a kind of place, only for all questions together, because the overall fewest and most each
  matched one trade and one place, so a trade-in-place cell could be read off, against the
  publishing rule above. A check from outside Claude was added: GPT-6.3 Astra, read-only, sorted the
  names and links in 20 answers (10 per assistant, drawn with seed 20261221) by the extractor's own
  instructions, and the agreement is published as counts; its lists stay private. The paper now
  also gives how many Sol answers had no name in either Claude answer, says what citations show
  (what was cited, not where the answers looked), says exactly what is published, and no longer
  gives list length as a reason the two assistants differ; the post says the assistants were tested
  through their command-line tools, not the apps customers use. Draft 6; not yet published.
