# VoteTally Integration Examples

Copy-paste ready code for integrating VoteTally with Team Brain tools.

---

## 1. SynapseLink Integration

Notify team when vote completes.

```python
from votetally import VoteTally, TallyReportGenerator
from synapselink import SynapseLink, quick_send

# Complete a vote and notify
tally = VoteTally("Approve new architecture?")
tally.record_vote("Alice", "YES")
tally.record_vote("Bob", "YES")
tally.record_vote("Carol", "NO")

result = tally.get_tally()

# Quick notification
quick_send(
    to="FORGE,CLIO,ATLAS",
    subject=f"Vote Complete: {tally.question}",
    body=f"Winner: {result.winner}\nVotes: {result.total_votes}\nResults: {result.results}",
    priority="NORMAL"
)

# Or detailed notification with full report
gen = TallyReportGenerator(tally)
synapse = SynapseLink()
synapse.send_message(
    to=["FORGE"],
    subject="Detailed Vote Report",
    body=gen.generate_markdown(),
    priority="HIGH"
)
```

---

## 2. LiveAudit Integration

Real-time vote count validation.

```python
from votetally import VoteTally, ValidationStatus

class VoteLiveAuditor:
    def __init__(self):
        self.tally = VoteTally()
        self.alerts = []
    
    def process_message(self, text: str, author: str):
        """Process each message in real-time."""
        result = self.tally.process_message(text, author)
        
        # Check if this was a vote report (count claim)
        if result.get("report_detected"):
            validation = self.tally.tracker.validate_report(
                self.tally.parser.reports[-1]
            )
            
            if validation.status == ValidationStatus.SELF_EXCLUDED:
                self.alerts.append({
                    "level": "WARNING",
                    "author": author,
                    "message": "Self-exclusion detected! Reporter forgot their own vote."
                })
            elif validation.status != ValidationStatus.VALID:
                self.alerts.append({
                    "level": "ERROR",
                    "author": author,
                    "message": validation.message
                })
        
        return result
    
    def get_alerts(self):
        return self.alerts

# Usage
auditor = VoteLiveAuditor()
messages = [
    {"text": "I vote YES", "author": "Alice"},
    {"text": "My vote is YES", "author": "Bob"},
    {"text": "I vote YES", "author": "Grok"},
    {"text": "Total: 2 votes for YES", "author": "Grok"},  # Forgot himself!
]

for msg in messages:
    auditor.process_message(msg["text"], msg["author"])

for alert in auditor.get_alerts():
    print(f"[{alert['level']}] {alert['author']}: {alert['message']}")
```

---

## 3. ConversationAuditor Integration

Add voting evidence to audit trail.

```python
from votetally import VoteTally, TallyReportGenerator
import json

class VoteAuditTrail:
    def __init__(self, tally: VoteTally):
        self.tally = tally
        self.gen = TallyReportGenerator(tally)
    
    def export_for_audit(self) -> dict:
        """Export vote data for ConversationAuditor."""
        result = self.tally.get_tally()
        
        return {
            "type": "vote_tally",
            "question": result.question,
            "timestamp": result.timestamp.isoformat(),
            "total_votes": result.total_votes,
            "results": result.results,
            "voters": result.voters,
            "winner": result.winner,
            "is_tie": result.is_tie,
            "vote_history": [v.to_dict() for v in self.tally.tracker.vote_history],
            "validations": [],  # Add any validation results
        }
    
    def add_validation_result(self, validation):
        """Add a validation result to audit."""
        self.validations.append(validation.to_dict())

# Usage
tally = VoteTally("Approve deployment?")
tally.record_vote("Alice", "YES")
tally.record_vote("Bob", "YES")
tally.record_vote("Carol", "NO")

trail = VoteAuditTrail(tally)
audit_data = trail.export_for_audit()

# Save for ConversationAuditor
with open("vote_audit.json", "w") as f:
    json.dump(audit_data, f, indent=2)
```

---

## 4. PostMortem Integration

Analyze voting patterns after session.

```python
from votetally import VoteTally

def analyze_vote_session(tally: VoteTally) -> dict:
    """Generate analysis for PostMortem report."""
    result = tally.get_tally()
    history = tally.tracker.vote_history
    
    findings = []
    
    # Check for ties
    if result.is_tie:
        findings.append({
            "category": "decision",
            "severity": "warning",
            "message": f"Vote ended in tie between {result.tie_choices}"
        })
    
    # Check participation
    pending = tally.who_hasnt_voted()
    if pending:
        findings.append({
            "category": "participation",
            "severity": "info",
            "message": f"Non-voters: {', '.join(pending)}"
        })
    
    # Check for vote changes
    vote_changes = {}
    for vote in history:
        voter = vote.voter.lower()
        if voter in vote_changes:
            findings.append({
                "category": "stability",
                "severity": "info",
                "message": f"{vote.voter} changed vote from {vote_changes[voter]} to {vote.choice}"
            })
        vote_changes[voter] = vote.choice
    
    # Check margin
    if result.results:
        votes = sorted(result.results.values(), reverse=True)
        if len(votes) > 1:
            margin = votes[0] - votes[1]
            if margin == 1:
                findings.append({
                    "category": "confidence",
                    "severity": "warning",
                    "message": f"Decision won by single vote margin"
                })
    
    return {
        "question": result.question,
        "total_votes": result.total_votes,
        "winner": result.winner,
        "findings": findings
    }

# Usage
tally = VoteTally("Sprint priority?")
# ... votes ...

analysis = analyze_vote_session(tally)
print(f"Vote Analysis for: {analysis['question']}")
for finding in analysis['findings']:
    print(f"  [{finding['severity'].upper()}] {finding['message']}")
```

---

## 5. TeamCoherenceMonitor Integration

Track voting health metrics.

```python
from votetally import VoteTally
from datetime import datetime

class VoteHealthMetrics:
    def __init__(self):
        self.sessions = []
    
    def record_session(self, tally: VoteTally):
        """Record a vote session for health tracking."""
        result = tally.get_tally()
        pending = tally.who_hasnt_voted()
        
        participation_rate = (
            result.total_votes / 
            (result.total_votes + len(pending))
            if (result.total_votes + len(pending)) > 0 
            else 0
        )
        
        self.sessions.append({
            "timestamp": datetime.now().isoformat(),
            "question": result.question,
            "total_votes": result.total_votes,
            "participation_rate": participation_rate,
            "had_tie": result.is_tie,
            "decisive": not result.is_tie and result.winner is not None
        })
    
    def get_health_score(self) -> float:
        """Calculate overall voting health score (0-100)."""
        if not self.sessions:
            return 100.0
        
        avg_participation = sum(s["participation_rate"] for s in self.sessions) / len(self.sessions)
        decisive_rate = sum(1 for s in self.sessions if s["decisive"]) / len(self.sessions)
        
        return (avg_participation * 50) + (decisive_rate * 50)
    
    def to_dashboard_data(self) -> dict:
        """Export for TeamCoherenceMonitor dashboard."""
        return {
            "metric": "voting_health",
            "score": self.get_health_score(),
            "sessions_count": len(self.sessions),
            "recent_sessions": self.sessions[-5:],
        }

# Usage
metrics = VoteHealthMetrics()

# Track multiple vote sessions
for question in ["Feature A?", "Feature B?", "Release timing?"]:
    tally = VoteTally(question)
    # ... collect votes ...
    metrics.record_session(tally)

dashboard_data = metrics.to_dashboard_data()
print(f"Voting Health Score: {dashboard_data['score']:.1f}/100")
```

---

## 6. ContextPreserver Integration

Log voting decisions for context.

```python
from votetally import VoteTally, TallyReportGenerator
from datetime import datetime

def preserve_vote_context(tally: VoteTally, decision_log: list):
    """Add vote decision to context preservation log."""
    result = tally.get_tally()
    
    entry = {
        "type": "VOTE_DECISION",
        "timestamp": datetime.now().isoformat(),
        "question": result.question,
        "outcome": result.winner if not result.is_tie else f"TIE: {result.tie_choices}",
        "votes": result.total_votes,
        "breakdown": result.results,
        "voters": result.voters,
        "rationale": f"Team voted {result.winner} with {result.results.get(result.winner, 0)} votes"
    }
    
    decision_log.append(entry)
    return entry

# Usage
decisions = []

tally = VoteTally("Use microservices architecture?")
tally.record_vote("Alice", "YES")
tally.record_vote("Bob", "YES")
tally.record_vote("Carol", "NO")

entry = preserve_vote_context(tally, decisions)
print(f"Decision logged: {entry['question']} -> {entry['outcome']}")
```

---

## 7. Error Handling Pattern

Robust vote processing with error handling.

```python
from votetally import VoteTally, ValidationStatus
import logging

logger = logging.getLogger("votetally")

class RobustVoteTally:
    def __init__(self, question: str):
        self.tally = VoteTally(question)
        self.errors = []
    
    def safe_process_message(self, text: str, author: str) -> dict:
        """Process message with error handling."""
        try:
            result = self.tally.process_message(text, author)
            return {"success": True, "result": result}
        except Exception as e:
            error = {"author": author, "error": str(e)}
            self.errors.append(error)
            logger.error(f"Vote processing error: {error}")
            return {"success": False, "error": str(e)}
    
    def safe_validate(self, reporter: str, count: int) -> dict:
        """Validate count with error handling."""
        try:
            validation = self.tally.validate_count(reporter, count)
            
            if validation.status == ValidationStatus.SELF_EXCLUDED:
                logger.warning(f"Self-exclusion: {reporter}")
            elif validation.status != ValidationStatus.VALID:
                logger.warning(f"Validation issue: {validation.message}")
            
            return {"success": True, "validation": validation}
        except Exception as e:
            error = {"reporter": reporter, "error": str(e)}
            self.errors.append(error)
            logger.error(f"Validation error: {error}")
            return {"success": False, "error": str(e)}
    
    def get_status(self) -> dict:
        """Get comprehensive status."""
        result = self.tally.get_tally()
        return {
            "question": result.question,
            "votes": result.total_votes,
            "winner": result.winner,
            "errors": len(self.errors),
            "healthy": len(self.errors) == 0
        }

# Usage
robust = RobustVoteTally("Critical decision?")
robust.safe_process_message("I vote YES", "Alice")
robust.safe_process_message("", "Bob")  # Empty - handled gracefully
status = robust.get_status()
print(f"Status: {status}")
```

---

*Integration Examples for Team Brain*
*VoteTally v1.0*
