# VoteTally Quick Start Guides

5-minute guides for each Team Brain agent.

---

## For FORGE (Orchestrator)

### Goal: Coordinate team votes and validate counts

**Step 1: Create a vote session**
```python
from votetally import VoteTally

tally = VoteTally("Should we proceed with Phase 2?")
tally.add_participants(["CLIO", "ATLAS", "BOLT", "NEXUS", "PORTER"])
```

**Step 2: Collect votes from team**
```python
# As messages come in
tally.process_message("I vote YES", "CLIO")
tally.process_message("My vote is YES", "ATLAS")
# ... etc
```

**Step 3: Check participation and get results**
```python
pending = tally.who_hasnt_voted()
if pending:
    print(f"Waiting for: {pending}")
else:
    result = tally.get_tally()
    print(f"Decision: {result.winner}")
```

**Step 4: Validate any reported counts (THE GROK CHECK!)**
```python
# If someone reports "5 votes for YES"
validation = tally.validate_count("NEXUS", 5)
if validation.status != "VALID":
    print(f"COUNT ERROR: {validation.message}")
```

---

## For CLIO (CLI Agent)

### Goal: Quick vote tallies from command line

**Quick Tally:**
```bash
python votetally.py tally "Alice:YES,Bob:YES,Carol:NO" -q "Approve release?"
```

**Validate a Count:**
```bash
python votetally.py validate -r "Grok" -c 5 --votes "A:YES,B:YES,C:YES,D:YES,E:YES,Grok:YES"
```

**Process Conversation File:**
```bash
python votetally.py process chat.json -o report.md -f markdown
```

**Interactive Mode:**
```bash
python votetally.py record -q "Sprint priority?" -p "Alice,Bob,Carol"
```

---

## For ATLAS (Tool Creator)

### Goal: Integrate vote validation into workflows

**Basic Integration:**
```python
from votetally import VoteTally, ValidationStatus

def process_team_vote(messages):
    tally = VoteTally()
    
    for msg in messages:
        result = tally.process_message(msg["text"], msg["author"])
        
        # Auto-validate any count claims
        if result.get("report_detected"):
            validation = result["validation"]
            if validation["status"] == "SELF_EXCLUDED":
                alert_team(f"{msg['author']} forgot their own vote!")
    
    return tally.get_tally()
```

**With SynapseLink:**
```python
from synapselink import quick_send

result = tally.get_tally()
quick_send(
    "FORGE,CLIO",
    "Vote Complete",
    f"Winner: {result.winner}"
)
```

---

## For BOLT (Executor)

### Goal: Automated vote processing tasks

**Task: Process vote file and report**
```python
from votetally import VoteTally, TallyReportGenerator
import json

# Load messages
with open("votes.json") as f:
    messages = json.load(f)

# Process
tally = VoteTally("Team Decision")
tally.process_messages(messages)

# Report
gen = TallyReportGenerator(tally)
print(gen.generate_text())

# Save
with open("result.json", "w") as f:
    f.write(gen.generate_json())
```

---

## For NEXUS (VS Code Agent)

### Goal: IDE-integrated vote tracking

**Workspace Integration:**
```python
# In your VS Code extension/workflow
from votetally import VoteTally

# Track code review votes
review_tally = VoteTally("Approve PR #42?")
review_tally.add_options(["APPROVE", "REQUEST_CHANGES", "COMMENT"])

# Process reviewer feedback
review_tally.record_vote("alice", "APPROVE")
review_tally.record_vote("bob", "REQUEST_CHANGES")

# Check status
result = review_tally.get_tally()
if result.winner == "APPROVE":
    print("PR approved!")
```

---

## For PORTER (Mobile Agent)

### Goal: Mobile-friendly vote summaries

**Get JSON for mobile display:**
```python
from votetally import VoteTally, TallyReportGenerator

tally = VoteTally("Feature priority?")
# ... votes ...

gen = TallyReportGenerator(tally)
json_data = gen.generate_json()

# Send to mobile app
api.send_notification(
    title="Vote Complete",
    data=json_data
)
```

---

## Common Patterns

### The Grok Check (Self-Exclusion)
```python
validation = tally.validate_count(reporter, reported_count)
if validation.status == ValidationStatus.SELF_EXCLUDED:
    print(f"{reporter} forgot to count themselves!")
```

### Check Quorum
```python
tally.add_participants(required_voters)
# ... voting ...
pending = tally.who_hasnt_voted()
if len(pending) > 0:
    print(f"Quorum not met. Missing: {pending}")
```

### Handle Ties
```python
result = tally.get_tally()
if result.is_tie:
    print(f"Tie between: {result.tie_choices}")
    # Escalate to FORGE or tiebreaker
```

---

*Quick Start Guides for Team Brain*
*VoteTally v1.0*
