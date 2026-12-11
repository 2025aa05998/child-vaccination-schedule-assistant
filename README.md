# Group 148: Child Vaccination Schedule Assistant


A rule-based conversational assistant for parents. It extracts supported details from messages, keeps the child's synthetic history in session memory, calculates due doses from a JSON schedule, asks before recording or correcting a dose, and reports the current record.

**Important:** `data/sample_schedule.json` is synthetic educational data and is not a clinical schedule or medical advice. Do not use it to make healthcare decisions. The schedule requires review by course staff before submission.

## Run in Jupyter

Open `Group148_Vaccination_Assistant.ipynb` from the project directory and run its cells from top to bottom. To use your own notebook, run:

```python
from src.vaccine_assistant import VaccineAssistant
bot = VaccineAssistant()
print(bot.schedule["notice"])
```

Then converse turn by turn:

```python
bot.reply("My child is Asha, born 2025-01-01")
bot.reply("Which vaccines are due?")
bot.reply("DTaP dose 1 on 2025-03-02")  # proposes a write
bot.reply("yes")                       # confirms the mock write
bot.reply("DTaP dose 1 on 2025-03-03")  # correction proposal
bot.reply("yes")
bot.summary()
```

Dates accepted in messages are `YYYY-MM-DD`, `DD-MM-YYYY`, or `DD/MM/YYYY`. Chat matching is intentionally rule-based and limited to the listed vaccine names. The Python API is the main callable interface. Run the terminal chat from the project root with `python3 src/vaccine_assistant.py`.

## Tests

From the project root run `python3 -m unittest discover -s tests -v`. The tests exercise due calculation, confirmed recording, correction, invalid dates, future dates, unknown vaccines, ambiguous references, mock service errors, and an empty due list.

## Architecture

```mermaid
flowchart LR
  U[Parent message] --> P[Rule-based extraction]
  P --> D[Dialogue manager and session state]
  D --> V[Validation against synthetic schedule]
  V -->|Due query| C[Due-dose calculator]
  V -->|Record or correction| M[Confirmation gate]
  M -->|Confirmed| R[Mock history service]
  C --> G[Response and review summary]
  R --> G
```

The schedule is loaded from JSON. `VaccineAssistant.reply` extracts supported details and routes them to validation and dialogue logic. `Session` holds the synthetic child name, birth date, dose history, pending confirmation, and transcript in memory. `due` compares the child's age with each schedule age and enforces sequence order. For later doses, eligibility is the later of the schedule age and the prior dose date plus the configured minimum interval. Correcting a previous date therefore recalculates later-dose eligibility. These intervals are invented solely for the project demo. A real deployment would require an approved schedule and secure storage.

## Use cases and test coverage

| ID | Scenario | Expected behavior | Test/evidence |
|---|---|---|---|
| UC1 | Parent gives name and birth date together | Save context for later turns | `reply` multi-field parsing |
| UC2 | Parent asks which doses are due | List unrecorded doses whose sample age and interval rules have passed | `test_due_calculation` |
| UC3 | Parent records a dose | Ask for confirmation, then record and show result | `test_record_requires_confirmation` |
| UC4 | Parent corrects a recorded dose date | Show old and proposed date, then replace only after confirmation | `test_correction_replaces_date_after_confirmation` |
| UC5 | Parent gives unknown vaccine or malformed/future/too-early date | Explain the validation failure and leave history unchanged | unknown, bad-date, future-date, minimum-age tests |
| UC6 | No currently due doses remain | Report no due doses | `test_no_due_when_all_due_doses_recorded` |

The test suite has seventeen tests. Run the notebook and capture five complete conversation transcripts, test outputs, and labeled screenshots in BITS Prayogshala for the final report.

## Four-member ownership and demonstration record

Fill this table with your team's actual work. Each person should make and be able to explain a substantive contribution and corresponding commits. Do not invent commits or timestamps.

| Member / registration | Owned files/functions | Commit evidence | Video time | Challenge and resolution |
|---|---|---|---|---|
| Member 1 |  |  |  |  |
| Member 2 |  |  |  |  |
| Member 3 |  |  |  |  |
| Member 4 |  |  |  |  |

## Reproducibility and current limits

This implementation uses Python standard library only. Record Python version and actual environment in the report. The sample schedule has fixed ages and no medical validity claims. Session state lasts only for the current process. Parsing supports a small set of English patterns. The mock backend can simulate a write error. There is no authentication or persistent database. These are current Phase I limits, and the app should only be demonstrated with synthetic records.

## Report evidence still to add

Add team identities, actual screenshots and transcripts from the required Prayogshala run, actual test results, repository URL and `assignment-1` tag, Stream link and verified timestamps, citations used by the team, and disclosure of meaningful AI assistance. These items depend on your team's real execution and contribution evidence.
