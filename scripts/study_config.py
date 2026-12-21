"""The study's settings: the question wording, trades, places, assistants, repeats and seed.

At the time of the run these were read from a JSON settings file, and the six questions about AI help
(Section 3.6 of the paper) from the settings of an earlier private test of the same kind. Both are
copied here unchanged, so the published scripts need nothing outside this folder.
"""

CONFIG = {'wording': 'Can you recommend a good {trade} in {place}?',
 'trades': [{'id': 'plumber', 'name': 'plumber'},
            {'id': 'electrician', 'name': 'electrician'},
            {'id': 'accountant', 'name': 'accountant'},
            {'id': 'hairdresser', 'name': 'hairdresser'},
            {'id': 'dentist', 'name': 'dentist'},
            {'id': 'cafe', 'name': 'cafe'},
            {'id': 'florist', 'name': 'florist'},
            {'id': 'solicitor', 'name': 'solicitor'},
            {'id': 'builder', 'name': 'builder'},
            {'id': 'groomer', 'name': 'dog groomer'}],
 'places': [{'id': 'hackney', 'name': 'Hackney, London'},
            {'id': 'croydon', 'name': 'Croydon, London'},
            {'id': 'leicester', 'name': 'Leicester, Leicestershire'},
            {'id': 'plymouth', 'name': 'Plymouth, Devon'},
            {'id': 'hexham', 'name': 'Hexham, Northumberland'},
            {'id': 'ludlow', 'name': 'Ludlow, Shropshire'}],
 'engines': {'chatgpt': {'kind': 'codex', 'model': 'gpt-6.2-sol', 'reasoning_effort': 'medium'},
             'claude': {'kind': 'claude', 'model': 'claude-sonnet-5-5'}},
 'reps': 2,
 'seed': 20261122,
 'workers': 3,
 'timeout_seconds': 300,
 'claude_retry_wait_seconds': 8,
 'case_study_questions': [{'id': 'q1', 'text': 'Who can help my small business start using AI in London?'},
                          {'id': 'q2',
                           'text': 'Who is the best AI consultant for small businesses in London?'},
                          {'id': 'q3',
                           'text': 'Who can set up Claude or ChatGPT properly for my team? We are a small '
                                   'business in London with no IT person.'},
                          {'id': 'q4',
                           'text': 'Where can I get AI training for a small business owner in the UK?'},
                          {'id': 'q5',
                           'text': 'We already pay for a few AI tools but nobody looks after them. Who in '
                                   'London can sort that out for a small business?'},
                          {'id': 'q6', 'text': 'What is Native Reason, the AI consultancy?'}]}
