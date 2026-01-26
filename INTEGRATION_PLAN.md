# VoteTally Integration Plan

How VoteTally integrates with Team Brain agents and tools.

---

## Integration Overview

VoteTally is designed to work seamlessly with Team Brain's multi-agent coordination ecosystem.

### Primary Integration Points

| Tool | Integration Type | Purpose |
|------|-----------------|---------|
| SynapseLink | Notification | Report vote results to team |
| LiveAudit | Real-time | Validate counts during voting |
| ConversationAuditor | Post-session | Audit voting accuracy |
| PostMortem | Analysis | Analyze voting patterns |
| TeamCoherenceMonitor | Dashboard | Track voting participation |

---

## Agent-Specific Integration

### FORGE (Orchestrator)

**Use Case:** Team decision coordination

```python
# FORGE coordinates a team vote
from votetally import VoteTally, TallyReportGenerator
from synapselink import quick_send

def coordinate_vote(question, participants):
    tally = VoteTally(question)
    tally.add_participants(participants)
    
    # Collect votes from agents
    # ...
    
    # Report results
    result = tally.get_tally()
    quick_send(
        participants,
        f"Vote Complete: {question}",
        f"Winner: {result.winner}\nVotes: {result.results}"
    )
    return result
```

### CLIO (CLI Agent)

**Use Case:** Command-line vote management

```bash
# Quick tally from CLI
python votetally.py tally "Alice:A,Bob:B,Carol:A" -f text

# Validate a reported count
python votetally.py validate -r "Grok" -c 5 --votes "Alice:A,Bob:A,Carol:A,Dave:A,Eve:A,Grok:A"
```

### ATLAS (Tool Creator)

**Use Case:** Integration into automated workflows

```python
# Auto-validate any vote counts in messages
from votetally import VoteTally
from liveaudit import LiveAudit

def validate_vote_claims(messages, tally):
    """Validate vote count claims in real-time."""
    for msg in messages:
        # Check for count claims
        tally.process_message(msg["text"], msg["author"])
        
        # Auto-validate if message contains count
        if "total" in msg["text"].lower():
            # Extract and validate count
            pass
```

### BOLT (Executor)

**Use Case:** Automated vote processing

```python
# Process vote file and generate report
from votetally import VoteTally, TallyReportGenerator
import json

def process_vote_file(filepath, output_path):
    with open(filepath) as f:
        messages = json.load(f)
    
    tally = VoteTally()
    tally.process_messages(messages)
    
    gen = TallyReportGenerator(tally)
    with open(output_path, "w") as f:
        f.write(gen.generate_markdown())
```

---

## Tool Integration Patterns

### Pattern 1: Real-Time Validation (LiveAudit)

```python
from votetally import VoteTally, ValidationStatus

class VoteAuditIntegration:
    def __init__(self, tally: VoteTally, audit_callback):
        self.tally = tally
        self.audit_callback = audit_callback
    
    def on_count_reported(self, reporter, count):
        validation = self.tally.validate_count(reporter, count)
        
        if validation.status == ValidationStatus.SELF_EXCLUDED:
            self.audit_callback(
                level="WARNING",
                message=f"{reporter} forgot their own vote!"
            )
        elif validation.status != ValidationStatus.VALID:
            self.audit_callback(
                level="ERROR", 
                message=validation.message
            )
```

### Pattern 2: Synapse Notification

```python
from votetally import VoteTally, TallyReportGenerator
from synapselink import SynapseLink

def notify_vote_complete(tally: VoteTally, recipients: list):
    result = tally.get_tally()
    gen = TallyReportGenerator(tally)
    
    synapse = SynapseLink()
    synapse.send_message(
        to=recipients,
        subject=f"Vote Complete: {result.question}",
        body=gen.generate_text(),
        priority="NORMAL"
    )
```

### Pattern 3: PostMortem Analysis

```python
from votetally import VoteTally
from postmortem import PostMortem

def analyze_voting_session(tally: VoteTally):
    pm = PostMortem()
    
    # Analyze participation
    pending = tally.who_hasnt_voted()
    if pending:
        pm.add_finding(
            category="participation",
            severity="info",
            message=f"Non-voters: {pending}"
        )
    
    # Analyze result
    result = tally.get_tally()
    if result.is_tie:
        pm.add_finding(
            category="decision",
            severity="warning",
            message=f"Vote ended in tie: {result.tie_choices}"
        )
    
    return pm.generate_report()
```

---

## Data Flow

```
Messages → VoteTally → Results
                 ↓
         Validation ←→ LiveAudit (real-time)
                 ↓
         Reports → SynapseLink (notification)
                 ↓
         Export → PostMortem (analysis)
```

---

## Configuration

VoteTally works out-of-the-box with no configuration required.

For advanced integration:

```python
# Custom validation rules
class CustomVoteTally(VoteTally):
    def validate_count(self, reporter, count):
        result = super().validate_count(reporter, count)
        
        # Custom business logic
        if self.question.startswith("CRITICAL:"):
            # Stricter validation for critical votes
            if result.discrepancy != 0:
                result.status = ValidationStatus.UNDER_COUNT
        
        return result
```

---

## Best Practices

1. **Always validate counts** - Use `validate_count()` for any reported totals
2. **Track participation** - Use `who_hasnt_voted()` for quorum checks
3. **Generate audit trails** - Export JSON reports for compliance
4. **Real-time monitoring** - Integrate with LiveAudit for live sessions
5. **Notify stakeholders** - Use SynapseLink for result distribution

---

*Integration Plan for Team Brain*
*VoteTally v1.0*
