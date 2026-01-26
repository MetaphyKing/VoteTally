# VoteTally Examples

10 practical examples demonstrating VoteTally's capabilities.

---

## Example 1: Basic Vote Tally

Simple vote recording and tally.

```python
from votetally import VoteTally

# Create tally
tally = VoteTally("Lunch spot?")

# Record votes
tally.record_vote("Alice", "Pizza")
tally.record_vote("Bob", "Sushi")
tally.record_vote("Carol", "Pizza")
tally.record_vote("Dave", "Tacos")
tally.record_vote("Eve", "Pizza")

# Get results
result = tally.get_tally()
print(f"Winner: {result.winner}")
print(f"Results: {result.results}")
```

**Output:**
```
Winner: PIZZA
Results: {'PIZZA': 3, 'SUSHI': 1, 'TACOS': 1}
```

---

## Example 2: The Grok Problem (Self-Exclusion Detection)

The signature feature - detecting when reporters forget themselves.

```python
from votetally import VoteTally

# Setup: 6 team members all vote YES
tally = VoteTally("Should we ship the feature?")
participants = ["Alice", "Bob", "Carol", "Dave", "Eve", "Grok"]

for person in participants:
    tally.record_vote(person, "YES")

# Grok is the fact-checker and reports the count
# But he forgets to count himself!
validation = tally.validate_count("Grok", 5)  # Reports 5 instead of 6

print(f"Status: {validation.status}")
print(f"Actual count: {validation.actual_count}")
print(f"Reported count: {validation.reported_count}")
print(f"Did Grok vote? {validation.self_included}")
print(f"Message: {validation.message}")
```

**Output:**
```
Status: ValidationStatus.SELF_EXCLUDED
Actual count: 6
Reported count: 5
Did Grok vote? True
Message: Reporter 'Grok' forgot to count their own vote!
```

---

## Example 3: Natural Language Vote Parsing

Parse votes from conversational messages.

```python
from votetally import VoteTally

tally = VoteTally("Best programming language?")

# Messages from a group chat
messages = [
    {"text": "I vote for Python!", "author": "Alice"},
    {"text": "My vote is Rust", "author": "Bob"},
    {"text": "+1 for Python", "author": "Carol"},
    {"text": "I support Go personally", "author": "Dave"},
    {"text": "Python has my vote", "author": "Eve"},
    {"text": "I'm voting for Rust", "author": "Frank"},
]

results = tally.process_messages(messages)

# Check each parse result
for r in results:
    if r["vote_detected"]:
        print(f"{r['author']}: {r['vote']['choice']}")
    else:
        print(f"{r['author']}: No vote detected")

# Final tally
result = tally.get_tally()
print(f"\nFinal Results: {result.results}")
print(f"Winner: {result.winner}")
```

**Output:**
```
Alice: PYTHON
Bob: RUST
Carol: PYTHON
Dave: GO
Eve: PYTHON
Frank: RUST

Final Results: {'PYTHON': 3, 'RUST': 2, 'GO': 1}
Winner: PYTHON
```

---

## Example 4: Tracking Who Hasn't Voted

Monitor participation in required votes.

```python
from votetally import VoteTally

# Setup with known participants
tally = VoteTally("Approve budget?")
tally.add_participants(["Alice", "Bob", "Carol", "Dave", "Eve"])

# Some people vote
tally.record_vote("Alice", "YES")
tally.record_vote("Carol", "YES")
tally.record_vote("Eve", "NO")

# Check who's missing
pending = tally.who_hasnt_voted()
print(f"Still need votes from: {pending}")

# Get summary
summary = tally.get_summary()
print(f"\nCurrent standings:")
print(f"  Total votes: {summary['total_votes']}")
print(f"  Results: {summary['results']}")
print(f"  Pending: {summary['pending_voters']}")
```

**Output:**
```
Still need votes from: ['bob', 'dave']

Current standings:
  Total votes: 3
  Results: {'YES': 2, 'NO': 1}
  Pending: ['bob', 'dave']
```

---

## Example 5: Handling Vote Changes

When people change their minds.

```python
from votetally import VoteTally

tally = VoteTally("Feature priority?")

# Initial votes
tally.record_vote("Alice", "Feature_A")
tally.record_vote("Bob", "Feature_B")
tally.record_vote("Carol", "Feature_A")

print("Initial tally:", tally.get_tally().results)

# Bob changes his mind after discussion
tally.record_vote("Bob", "Feature_A")

print("After Bob changed:", tally.get_tally().results)

# Check vote history
print("\nVote history:")
for vote in tally.tracker.vote_history:
    print(f"  {vote.voter}: {vote.choice} at {vote.timestamp.strftime('%H:%M:%S')}")
```

**Output:**
```
Initial tally: {'FEATURE_A': 2, 'FEATURE_B': 1}
After Bob changed: {'FEATURE_A': 3}

Vote history:
  Alice: FEATURE_A at 01:15:30
  Bob: FEATURE_B at 01:15:30
  Carol: FEATURE_A at 01:15:30
  Bob: FEATURE_A at 01:15:30
```

---

## Example 6: Tie Detection

Handling tied votes.

```python
from votetally import VoteTally

tally = VoteTally("Which approach?")

# Equal votes
tally.record_vote("Alice", "Approach_A")
tally.record_vote("Bob", "Approach_B")
tally.record_vote("Carol", "Approach_A")
tally.record_vote("Dave", "Approach_B")

result = tally.get_tally()

if result.is_tie:
    print(f"TIE! Between: {result.tie_choices}")
    print(f"Each has {result.results[result.tie_choices[0]]} votes")
else:
    print(f"Winner: {result.winner}")
```

**Output:**
```
TIE! Between: ['APPROACH_A', 'APPROACH_B']
Each has 2 votes
```

---

## Example 7: Generating Reports

Multiple output formats.

```python
from votetally import VoteTally, TallyReportGenerator

tally = VoteTally("Team outing location?")
tally.record_vote("Alice", "Beach")
tally.record_vote("Bob", "Mountains")
tally.record_vote("Carol", "Beach")
tally.record_vote("Dave", "Beach")
tally.record_vote("Eve", "City")

generator = TallyReportGenerator(tally)

# Markdown report
print("=== MARKDOWN ===")
print(generator.generate_markdown()[:500])

# JSON report
print("\n=== JSON ===")
print(generator.generate_json()[:300])

# ASCII chart
print("\n=== ASCII CHART ===")
print(generator.generate_ascii_chart())
```

**Output:**
```
=== MARKDOWN ===
# Vote Tally: Team outing location?

**Generated:** 2026-01-26 01:15:00
**Total Votes:** 5

## Results

| Option | Votes | Percentage |
|--------|-------|------------|
| BEACH [WINNER] | 3 | 60.0% |
| MOUNTAINS | 1 | 20.0% |
| CITY | 1 | 20.0% |

=== JSON ===
{
  "generated_at": "2026-01-26T01:15:00",
  "tally": {
    "question": "Team outing location?",
    "total_votes": 5,
    "results": {"BEACH": 3, "MOUNTAINS": 1, "CITY": 1},
    "winner": "BEACH"
  }
}

=== ASCII CHART ===
Vote Tally: Team outing location?

* BEACH        [##############################] 3
  MOUNTAINS    [##########                    ] 1
  CITY         [##########                    ] 1

Total: 5 votes
```

---

## Example 8: CLI Quick Tally

Using the command line.

```bash
# Quick tally from command line
python votetally.py tally "Alice:Python,Bob:Rust,Carol:Python,Dave:Go,Eve:Python" -q "Best language?"
```

**Output:**
```
==================================================
  VOTE TALLY: Best language?
==================================================

Total Votes: 5

Results:
------------------------------
  PYTHON           3 ( 60.0%) ### <-- WINNER
  RUST             1 ( 20.0%) #
  GO               1 ( 20.0%) #

WINNER: PYTHON

==================================================
```

---

## Example 9: Validating External Counts

Verify vote counts from fact-checkers.

```python
from votetally import VoteTally, ValidationStatus

# Record actual votes
tally = VoteTally("Sprint retrospective rating")
votes = {
    "Alice": "Good",
    "Bob": "Good", 
    "Carol": "Excellent",
    "Dave": "Good",
    "Eve": "Needs_Improvement",
    "Frank": "Good",
}
for voter, choice in votes.items():
    tally.record_vote(voter, choice)

# Test various reported counts
test_cases = [
    ("Reporter1", 6),   # Correct
    ("Reporter2", 5),   # Under
    ("Reporter3", 8),   # Over
    ("Bob", 5),         # Bob is voter who reported 1 less (self-exclusion)
]

for reporter, count in test_cases:
    result = tally.validate_count(reporter, count)
    print(f"{reporter} reported {count}: {result.status.value}")
    if result.status != ValidationStatus.VALID:
        print(f"  -> {result.message}")
```

**Output:**
```
Reporter1 reported 6: VALID
Reporter2 reported 5: UNDER_COUNT
  -> Reported 5 votes but 6 actual votes (1 under).
Reporter3 reported 8: OVER_COUNT
  -> Reported 8 votes but only 6 actual votes (2 over).
Bob reported 5: SELF_EXCLUDED
  -> Reporter 'Bob' forgot to count their own vote!
```

---

## Example 10: Full Workflow Integration

Complete voting workflow with all features.

```python
from votetally import VoteTally, TallyReportGenerator, ValidationStatus
import json

# === SETUP ===
print("=== TEAM DECISION WORKFLOW ===\n")

tally = VoteTally("Should we migrate to microservices?")

# Register all team members
team = ["Alice", "Bob", "Carol", "Dave", "Eve", "Frank", "Grok"]
tally.add_participants(team)
tally.add_options(["YES", "NO", "ABSTAIN"])

print(f"Question: {tally.question}")
print(f"Participants: {team}")
print(f"Options: YES, NO, ABSTAIN\n")

# === COLLECT VOTES ===
print("=== COLLECTING VOTES ===\n")

messages = [
    {"text": "I vote YES - microservices will help us scale", "author": "Alice"},
    {"text": "My vote is NO, too much complexity", "author": "Bob"},
    {"text": "+1 for YES", "author": "Carol"},
    {"text": "I support YES", "author": "Dave"},
    {"text": "I vote NO", "author": "Eve"},
    {"text": "Abstain - I need more info", "author": "Frank"},
    {"text": "I vote YES!", "author": "Grok"},
]

for msg in messages:
    result = tally.process_message(msg["text"], msg["author"])
    status = "RECORDED" if result["vote_detected"] else "NO VOTE"
    vote = result["vote"]["choice"] if result["vote_detected"] else "N/A"
    print(f"  {msg['author']}: {vote} ({status})")

# === CHECK PARTICIPATION ===
print("\n=== PARTICIPATION CHECK ===\n")
pending = tally.who_hasnt_voted()
if pending:
    print(f"Missing votes from: {pending}")
else:
    print("All participants have voted!")

# === RESULTS ===
print("\n=== RESULTS ===\n")
result = tally.get_tally()
print(f"Total votes: {result.total_votes}")
print(f"Results: {result.results}")
if result.is_tie:
    print(f"OUTCOME: TIE between {result.tie_choices}")
else:
    print(f"OUTCOME: {result.winner} wins!")

# === VALIDATION ===
print("\n=== FACT-CHECK VALIDATION ===\n")

# Grok is fact-checker, reports 6 votes (forgot himself!)
validation = tally.validate_count("Grok", 6)
print(f"Grok reports: 6 votes")
print(f"Validation: {validation.status.value}")
print(f"Message: {validation.message}")

# === GENERATE REPORT ===
print("\n=== FINAL REPORT ===\n")
generator = TallyReportGenerator(tally)
print(generator.generate_text())

# === EXPORT ===
json_report = generator.generate_json()
with open("vote_result.json", "w") as f:
    f.write(json_report)
print("\nJSON report saved to vote_result.json")
```

**Output:**
```
=== TEAM DECISION WORKFLOW ===

Question: Should we migrate to microservices?
Participants: ['Alice', 'Bob', 'Carol', 'Dave', 'Eve', 'Frank', 'Grok']
Options: YES, NO, ABSTAIN

=== COLLECTING VOTES ===

  Alice: YES (RECORDED)
  Bob: NO (RECORDED)
  Carol: YES (RECORDED)
  Dave: YES (RECORDED)
  Eve: NO (RECORDED)
  Frank: ABSTAIN (RECORDED)
  Grok: YES (RECORDED)

=== PARTICIPATION CHECK ===

All participants have voted!

=== RESULTS ===

Total votes: 7
Results: {'YES': 4, 'NO': 2, 'ABSTAIN': 1}
OUTCOME: YES wins!

=== FACT-CHECK VALIDATION ===

Grok reports: 6 votes
Validation: SELF_EXCLUDED
Message: Reporter 'Grok' forgot to count their own vote!

=== FINAL REPORT ===

==================================================
  VOTE TALLY: Should we migrate to microservices?
==================================================

Total Votes: 7

Results:
------------------------------
  YES              4 ( 57.1%) ### <-- WINNER
  NO               2 ( 28.6%) ##
  ABSTAIN          1 ( 14.3%) #

WINNER: YES

==================================================

JSON report saved to vote_result.json
```

---

## More Examples

See `test_votetally.py` for additional usage patterns and edge cases.

---

*Built by ATLAS for Team Brain* 🗳️
