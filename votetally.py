#!/usr/bin/env python3
"""
VoteTally v1.0 - Automated Vote Aggregation with Self-Inclusion Validation

Parses vote statements from messages, tracks who voted for whom, validates
self-inclusion in vote counts, and generates accurate tallies for group decisions.

REQUESTED BY: FORGE (Tool Request #12)
BUILT BY: ATLAS (Team Brain)

THE PROBLEM:
During BCH stress test, Grok (designated fact-checker) reported 5 votes when
there were actually 6 - he forgot to count his own vote. Manual vote counting
in group settings is error-prone.

THE SOLUTION:
VoteTally automatically parses votes, tracks voters, validates that vote
reporters include themselves, and generates accurate, auditable tallies.

Zero dependencies - Python standard library only.
"""

import os
import sys
import json
import re
import argparse
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple, Set
from collections import defaultdict
from dataclasses import dataclass, field, asdict
from pathlib import Path
from enum import Enum


# ============================================================================
# ENUMS AND CONSTANTS
# ============================================================================

class VoteType(Enum):
    """Types of votes."""
    FOR = "FOR"
    AGAINST = "AGAINST"
    ABSTAIN = "ABSTAIN"
    CUSTOM = "CUSTOM"  # For named options like "Option A", "Option B"


class ValidationStatus(Enum):
    """Validation result status."""
    VALID = "VALID"
    SELF_EXCLUDED = "SELF_EXCLUDED"  # Reporter forgot themselves
    OVER_COUNT = "OVER_COUNT"  # More votes reported than actual
    UNDER_COUNT = "UNDER_COUNT"  # Fewer votes reported than actual
    UNKNOWN_VOTERS = "UNKNOWN_VOTERS"  # Reporter mentioned unknown voters


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class Vote:
    """Represents a single vote."""
    voter: str
    choice: str
    vote_type: VoteType = VoteType.CUSTOM
    timestamp: datetime = field(default_factory=datetime.now)
    message_id: str = ""
    raw_text: str = ""
    confidence: float = 1.0  # 0.0 to 1.0, how confident the parse is
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "voter": self.voter,
            "choice": self.choice,
            "vote_type": self.vote_type.value,
            "timestamp": self.timestamp.isoformat(),
            "message_id": self.message_id,
            "raw_text": self.raw_text[:200] if self.raw_text else "",
            "confidence": self.confidence
        }


@dataclass
class VoteReport:
    """A report of votes made by a participant (e.g., fact-checker's count)."""
    reporter: str
    timestamp: datetime
    reported_count: int
    reported_votes: Dict[str, List[str]] = field(default_factory=dict)  # choice -> [voters]
    raw_text: str = ""
    message_id: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "reporter": self.reporter,
            "timestamp": self.timestamp.isoformat(),
            "reported_count": self.reported_count,
            "reported_votes": self.reported_votes,
            "raw_text": self.raw_text[:200] if self.raw_text else "",
            "message_id": self.message_id
        }


@dataclass
class ValidationResult:
    """Result of validating a vote report."""
    status: ValidationStatus
    reporter: str
    reported_count: int
    actual_count: int
    missing_voters: List[str] = field(default_factory=list)
    extra_voters: List[str] = field(default_factory=list)
    self_included: bool = True
    discrepancy: int = 0
    message: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "reporter": self.reporter,
            "reported_count": self.reported_count,
            "actual_count": self.actual_count,
            "missing_voters": self.missing_voters,
            "extra_voters": self.extra_voters,
            "self_included": self.self_included,
            "discrepancy": self.discrepancy,
            "message": self.message
        }


@dataclass
class TallyResult:
    """Final tally results."""
    question: str
    total_votes: int
    results: Dict[str, int] = field(default_factory=dict)  # choice -> count
    voters: Dict[str, str] = field(default_factory=dict)  # voter -> choice
    winner: Optional[str] = None
    is_tie: bool = False
    tie_choices: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "question": self.question,
            "total_votes": self.total_votes,
            "results": self.results,
            "voters": self.voters,
            "winner": self.winner,
            "is_tie": self.is_tie,
            "tie_choices": self.tie_choices,
            "timestamp": self.timestamp.isoformat()
        }


# ============================================================================
# VOTE PARSER
# ============================================================================

class VoteParser:
    """Parse vote statements from text messages."""
    
    # Vote patterns (ordered by specificity)
    # These patterns are designed to avoid false positives
    VOTE_PATTERNS = [
        # "I vote for X" / "my vote is X" / "my vote goes to X"
        (r"(?:I|my)\s+vote\s+(?:is|goes?\s+to|for)\s+['\"]?([A-Za-z][A-Za-z0-9_]*)['\"]?", "choice", 0.95),
        
        # "I vote X" (without preposition) - must not be followed by question words
        (r"I\s+vote\s+['\"]?([A-Za-z][A-Za-z0-9_]+)['\"]?(?!\s*\?)", "choice", 0.9),
        
        # "+1 for X" / "+1 X"
        (r"\+1\s+(?:for\s+)?['\"]?([A-Za-z][A-Za-z0-9_]*)['\"]?", "choice", 0.9),
        
        # "voting for X" (must have "for")
        (r"voting\s+for\s+['\"]?([A-Za-z][A-Za-z0-9_]*)['\"]?", "choice", 0.9),
        
        # "I'm for X" / "I am for X" (X must be at least 2 chars to avoid "on")
        (r"I(?:'m|\s+am)\s+for\s+['\"]?([A-Za-z][A-Za-z0-9_]+)['\"]?", "choice", 0.85),
        
        # "X has my vote"
        (r"['\"]?([A-Za-z][A-Za-z0-9_]*)['\"]?\s+has\s+my\s+vote", "choice", 0.85),
        
        # "I support X"
        (r"I\s+support\s+['\"]?([A-Za-z][A-Za-z0-9_]*)['\"]?", "choice", 0.8),
        
        # "I choose X" / "I pick X"
        (r"I\s+(?:choose|pick|select)\s+['\"]?([A-Za-z][A-Za-z0-9_]*)['\"]?", "choice", 0.85),
        
        # "Yes" / "No" / "Abstain" standalone (exact match only)
        (r"^(yes|no|abstain|aye|nay)[\s!.]*$", "simple", 0.7),
        
        # "I agree" / "I disagree" (standalone statements)
        (r"^I\s+(agree|disagree)[\s!.]*$", "agree", 0.75),
    ]
    
    # Vote count report patterns
    COUNT_PATTERNS = [
        # "X votes for Y" / "X people voted for Y"
        r"(\d+)\s+(?:votes?|people|participants?)\s+(?:for|voted\s+for)\s+['\"]?(\w+)['\"]?",
        
        # "Y has X votes" / "Y received X votes"
        r"['\"]?(\w+)['\"]?\s+(?:has|received|got)\s+(\d+)\s+votes?",
        
        # "Total: X votes"
        r"total[:\s]+(\d+)\s+votes?",
        
        # "Count: X"
        r"(?:count|tally)[:\s]+(\d+)",
    ]
    
    # Voter list patterns
    VOTER_LIST_PATTERNS = [
        # "Voters: A, B, C"
        r"voters?[:\s]+([A-Za-z,\s@]+)",
        
        # "A, B, and C voted for X"
        r"([A-Za-z,\s@]+)\s+voted\s+for\s+['\"]?(\w+)['\"]?",
        
        # "@A @B @C"
        r"(@\w+(?:\s+@\w+)*)",
    ]
    
    def __init__(self):
        self.votes: List[Vote] = []
        self.reports: List[VoteReport] = []
    
    def parse_vote(self, text: str, voter: str, message_id: str = "") -> Optional[Vote]:
        """Parse a vote from text."""
        text_lower = text.lower().strip()
        
        for pattern, pattern_type, confidence in self.VOTE_PATTERNS:
            match = re.search(pattern, text_lower, re.IGNORECASE)
            if match:
                if pattern_type == "choice":
                    choice = match.group(1).upper()
                elif pattern_type == "simple":
                    choice = match.group(1).upper()
                    # Normalize
                    if choice in ("YES", "AYE"):
                        choice = "YES"
                    elif choice in ("NO", "NAY"):
                        choice = "NO"
                elif pattern_type == "agree":
                    agree = match.group(1).lower()
                    choice = "YES" if agree == "agree" else "NO"
                else:
                    continue
                
                # Determine vote type
                if choice in ("YES", "FOR", "AYE"):
                    vote_type = VoteType.FOR
                elif choice in ("NO", "AGAINST", "NAY"):
                    vote_type = VoteType.AGAINST
                elif choice == "ABSTAIN":
                    vote_type = VoteType.ABSTAIN
                else:
                    vote_type = VoteType.CUSTOM
                
                vote = Vote(
                    voter=voter,
                    choice=choice,
                    vote_type=vote_type,
                    timestamp=datetime.now(),
                    message_id=message_id,
                    raw_text=text,
                    confidence=confidence
                )
                self.votes.append(vote)
                return vote
        
        return None
    
    def parse_vote_report(self, text: str, reporter: str, message_id: str = "") -> Optional[VoteReport]:
        """Parse a vote count report from text."""
        text_lower = text.lower()
        
        total_count = 0
        reported_votes: Dict[str, List[str]] = defaultdict(list)
        
        # Look for total counts
        for pattern in self.COUNT_PATTERNS:
            match = re.search(pattern, text_lower)
            if match:
                groups = match.groups()
                if len(groups) == 1:
                    # Just a total
                    total_count = int(groups[0])
                elif len(groups) == 2:
                    # Count and choice or choice and count
                    try:
                        count = int(groups[0])
                        choice = groups[1].upper()
                    except ValueError:
                        choice = groups[0].upper()
                        count = int(groups[1])
                    reported_votes[choice] = ["?" * count]  # Placeholder voters
                    total_count += count
        
        # Look for voter lists
        for pattern in self.VOTER_LIST_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                voters_text = match.group(1)
                # Parse voter names
                voters = self._parse_voter_list(voters_text)
                if not total_count:
                    total_count = len(voters)
        
        if total_count > 0:
            report = VoteReport(
                reporter=reporter,
                timestamp=datetime.now(),
                reported_count=total_count,
                reported_votes=dict(reported_votes),
                raw_text=text,
                message_id=message_id
            )
            self.reports.append(report)
            return report
        
        return None
    
    def _parse_voter_list(self, text: str) -> List[str]:
        """Parse a list of voter names from text."""
        # Handle @ mentions
        mentions = re.findall(r"@(\w+)", text)
        if mentions:
            return mentions
        
        # Handle comma-separated lists
        # Remove "and"
        text = re.sub(r"\band\b", ",", text, flags=re.IGNORECASE)
        parts = [p.strip() for p in text.split(",")]
        return [p for p in parts if p and len(p) > 1]
    
    def reset(self) -> None:
        """Reset parser state."""
        self.votes = []
        self.reports = []


# ============================================================================
# VOTE TRACKER
# ============================================================================

class VoteTracker:
    """Track votes and validate reports."""
    
    def __init__(self, question: str = ""):
        self.question = question
        self.votes: Dict[str, Vote] = {}  # voter -> Vote
        self.vote_history: List[Vote] = []  # All votes in order
        self.participants: Set[str] = set()  # Known participants
        self.options: Set[str] = set()  # Valid options
    
    def register_participant(self, participant: str) -> None:
        """Register a participant who can vote."""
        self.participants.add(participant.lower())
    
    def register_participants(self, participants: List[str]) -> None:
        """Register multiple participants."""
        for p in participants:
            self.register_participant(p)
    
    def add_option(self, option: str) -> None:
        """Add a valid voting option."""
        self.options.add(option.upper())
    
    def add_options(self, options: List[str]) -> None:
        """Add multiple voting options."""
        for o in options:
            self.add_option(o)
    
    def record_vote(self, vote: Vote) -> bool:
        """Record a vote. Returns True if this is a new/changed vote."""
        voter_key = vote.voter.lower()
        
        # Track participant
        self.participants.add(voter_key)
        
        # Track option
        self.options.add(vote.choice.upper())
        
        # Check for existing vote
        existing = self.votes.get(voter_key)
        
        # Record vote
        self.votes[voter_key] = vote
        self.vote_history.append(vote)
        
        # Return True if new or changed
        return existing is None or existing.choice != vote.choice
    
    def get_tally(self) -> TallyResult:
        """Get the current vote tally."""
        results: Dict[str, int] = defaultdict(int)
        voters: Dict[str, str] = {}
        
        for voter, vote in self.votes.items():
            results[vote.choice] += 1
            voters[voter] = vote.choice
        
        # Find winner
        max_votes = max(results.values()) if results else 0
        winners = [choice for choice, count in results.items() if count == max_votes]
        
        is_tie = len(winners) > 1
        winner = winners[0] if len(winners) == 1 else None
        
        return TallyResult(
            question=self.question,
            total_votes=len(self.votes),
            results=dict(results),
            voters=voters,
            winner=winner,
            is_tie=is_tie,
            tie_choices=winners if is_tie else []
        )
    
    def validate_report(self, report: VoteReport) -> ValidationResult:
        """Validate a vote report against actual votes."""
        actual_count = len(self.votes)
        reporter_key = report.reporter.lower()
        
        # Check if reporter voted
        reporter_voted = reporter_key in self.votes
        
        # Check reported count vs actual
        discrepancy = report.reported_count - actual_count
        
        # Determine status
        if discrepancy == 0:
            # Count is correct
            status = ValidationStatus.VALID
            message = "Vote count is accurate."
        elif discrepancy > 0:
            status = ValidationStatus.OVER_COUNT
            message = f"Reported {report.reported_count} votes but only {actual_count} actual votes ({discrepancy} over)."
        else:
            # Under-count - check for self-exclusion
            if reporter_voted and discrepancy == -1:
                # Reporter DID vote but reported one less - classic self-exclusion!
                status = ValidationStatus.SELF_EXCLUDED
                message = f"Reporter '{report.reporter}' forgot to count their own vote!"
            else:
                status = ValidationStatus.UNDER_COUNT
                message = f"Reported {report.reported_count} votes but {actual_count} actual votes ({-discrepancy} under)."
        
        # Find missing/extra voters if we have detailed report
        missing_voters = []
        extra_voters = []
        
        if report.reported_votes:
            reported_voters = set()
            for voters_list in report.reported_votes.values():
                for v in voters_list:
                    if v != "?":  # Skip placeholders
                        reported_voters.add(v.lower())
            
            actual_voters = set(self.votes.keys())
            
            missing_voters = list(actual_voters - reported_voters)
            extra_voters = list(reported_voters - actual_voters)
            
            if extra_voters:
                status = ValidationStatus.UNKNOWN_VOTERS
                message = f"Report includes unknown voters: {', '.join(extra_voters)}"
        
        return ValidationResult(
            status=status,
            reporter=report.reporter,
            reported_count=report.reported_count,
            actual_count=actual_count,
            missing_voters=missing_voters,
            extra_voters=extra_voters,
            self_included=reporter_voted,
            discrepancy=discrepancy,
            message=message
        )
    
    def who_hasnt_voted(self) -> List[str]:
        """Get list of registered participants who haven't voted."""
        voted = set(self.votes.keys())
        return [p for p in self.participants if p not in voted]
    
    def reset(self) -> None:
        """Reset the tracker."""
        self.votes = {}
        self.vote_history = []


# ============================================================================
# MAIN VOTE TALLY CLASS
# ============================================================================

class VoteTally:
    """Main class for vote tallying and validation."""
    
    def __init__(self, question: str = ""):
        self.parser = VoteParser()
        self.tracker = VoteTracker(question)
        self.question = question
    
    def set_question(self, question: str) -> None:
        """Set the vote question/topic."""
        self.question = question
        self.tracker.question = question
    
    def add_participants(self, participants: List[str]) -> None:
        """Register participants who can vote."""
        self.tracker.register_participants(participants)
    
    def add_options(self, options: List[str]) -> None:
        """Add valid voting options."""
        self.tracker.add_options(options)
    
    def process_message(self, text: str, author: str, message_id: str = "") -> Dict[str, Any]:
        """Process a message for votes and reports."""
        result = {
            "author": author,
            "message_id": message_id,
            "vote_detected": False,
            "report_detected": False,
            "vote": None,
            "report": None,
            "validation": None
        }
        
        # Try to parse as a vote
        vote = self.parser.parse_vote(text, author, message_id)
        if vote:
            self.tracker.record_vote(vote)
            result["vote_detected"] = True
            result["vote"] = vote.to_dict()
        
        # Try to parse as a vote report
        report = self.parser.parse_vote_report(text, author, message_id)
        if report:
            result["report_detected"] = True
            result["report"] = report.to_dict()
            
            # Validate the report
            validation = self.tracker.validate_report(report)
            result["validation"] = validation.to_dict()
        
        return result
    
    def process_messages(self, messages: List[Dict[str, str]]) -> List[Dict[str, Any]]:
        """Process multiple messages. Each message should have 'text' and 'author' keys."""
        results = []
        for i, msg in enumerate(messages):
            text = msg.get("text", msg.get("content", ""))
            author = msg.get("author", msg.get("from", msg.get("sender", f"User_{i}")))
            message_id = msg.get("id", msg.get("message_id", str(i)))
            
            result = self.process_message(text, author, message_id)
            results.append(result)
        
        return results
    
    def record_vote(self, voter: str, choice: str) -> Vote:
        """Manually record a vote."""
        vote = Vote(
            voter=voter,
            choice=choice.upper(),
            vote_type=VoteType.CUSTOM,
            timestamp=datetime.now()
        )
        self.tracker.record_vote(vote)
        return vote
    
    def get_tally(self) -> TallyResult:
        """Get the current vote tally."""
        return self.tracker.get_tally()
    
    def validate_count(self, reporter: str, reported_count: int) -> ValidationResult:
        """Validate a reported vote count."""
        report = VoteReport(
            reporter=reporter,
            timestamp=datetime.now(),
            reported_count=reported_count
        )
        return self.tracker.validate_report(report)
    
    def who_hasnt_voted(self) -> List[str]:
        """Get list of participants who haven't voted."""
        return self.tracker.who_hasnt_voted()
    
    def get_votes(self) -> Dict[str, Vote]:
        """Get all recorded votes."""
        return self.tracker.votes
    
    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of the vote status."""
        tally = self.get_tally()
        return {
            "question": self.question,
            "total_votes": tally.total_votes,
            "results": tally.results,
            "winner": tally.winner,
            "is_tie": tally.is_tie,
            "tie_choices": tally.tie_choices,
            "pending_voters": self.who_hasnt_voted(),
            "all_options": list(self.tracker.options)
        }
    
    def reset(self) -> None:
        """Reset all state."""
        self.parser.reset()
        self.tracker.reset()
        self.question = ""


# ============================================================================
# REPORT GENERATOR
# ============================================================================

class TallyReportGenerator:
    """Generate tally reports in various formats."""
    
    def __init__(self, tally: VoteTally):
        self.tally = tally
    
    def generate_markdown(self) -> str:
        """Generate markdown report."""
        result = self.tally.get_tally()
        lines = []
        
        # Header
        lines.append(f"# Vote Tally: {result.question or 'Untitled'}")
        lines.append("")
        lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"**Total Votes:** {result.total_votes}")
        lines.append("")
        
        # Results
        lines.append("## Results")
        lines.append("")
        lines.append("| Option | Votes | Percentage |")
        lines.append("|--------|-------|------------|")
        
        for option in sorted(result.results.keys(), key=lambda x: -result.results[x]):
            count = result.results[option]
            pct = (count / result.total_votes * 100) if result.total_votes > 0 else 0
            marker = " [WINNER]" if option == result.winner else ""
            lines.append(f"| {option}{marker} | {count} | {pct:.1f}% |")
        
        lines.append("")
        
        # Winner/Tie
        if result.is_tie:
            lines.append(f"**Result:** TIE between {', '.join(result.tie_choices)}")
        elif result.winner:
            lines.append(f"**Winner:** {result.winner}")
        lines.append("")
        
        # Voter breakdown
        lines.append("## Voters")
        lines.append("")
        for voter, choice in sorted(result.voters.items()):
            lines.append(f"- **{voter}**: {choice}")
        lines.append("")
        
        # Pending voters
        pending = self.tally.who_hasnt_voted()
        if pending:
            lines.append("## Pending Voters")
            lines.append("")
            for voter in pending:
                lines.append(f"- {voter}")
            lines.append("")
        
        # Footer
        lines.append("---")
        lines.append("*Generated by VoteTally v1.0*")
        
        return "\n".join(lines)
    
    def generate_json(self) -> str:
        """Generate JSON report."""
        result = self.tally.get_tally()
        report = {
            "generated_at": datetime.now().isoformat(),
            "tally": result.to_dict(),
            "pending_voters": self.tally.who_hasnt_voted(),
            "vote_history": [v.to_dict() for v in self.tally.tracker.vote_history]
        }
        return json.dumps(report, indent=2)
    
    def generate_text(self) -> str:
        """Generate plain text report."""
        result = self.tally.get_tally()
        lines = []
        sep = "=" * 50
        
        lines.append(sep)
        lines.append(f"  VOTE TALLY: {result.question or 'Untitled'}")
        lines.append(sep)
        lines.append("")
        lines.append(f"Total Votes: {result.total_votes}")
        lines.append("")
        lines.append("Results:")
        lines.append("-" * 30)
        
        for option in sorted(result.results.keys(), key=lambda x: -result.results[x]):
            count = result.results[option]
            pct = (count / result.total_votes * 100) if result.total_votes > 0 else 0
            bar = "#" * int(pct / 5)
            marker = " <-- WINNER" if option == result.winner else ""
            lines.append(f"  {option:15s} {count:3d} ({pct:5.1f}%) {bar}{marker}")
        
        lines.append("")
        
        if result.is_tie:
            lines.append(f"RESULT: TIE between {', '.join(result.tie_choices)}")
        elif result.winner:
            lines.append(f"WINNER: {result.winner}")
        
        lines.append("")
        lines.append(sep)
        
        return "\n".join(lines)
    
    def generate_ascii_chart(self) -> str:
        """Generate ASCII bar chart."""
        result = self.tally.get_tally()
        lines = []
        
        max_count = max(result.results.values()) if result.results else 1
        bar_width = 30
        
        lines.append(f"Vote Tally: {result.question or 'Untitled'}")
        lines.append("")
        
        for option in sorted(result.results.keys(), key=lambda x: -result.results[x]):
            count = result.results[option]
            bar_length = int((count / max_count) * bar_width) if max_count > 0 else 0
            bar = "[" + "#" * bar_length + " " * (bar_width - bar_length) + "]"
            marker = "*" if option == result.winner else " "
            lines.append(f"{marker} {option:12s} {bar} {count}")
        
        lines.append("")
        lines.append(f"Total: {result.total_votes} votes")
        
        return "\n".join(lines)


# ============================================================================
# CLI
# ============================================================================

def create_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="votetally",
        description="Automated vote aggregation with self-inclusion validation.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Interactive vote recording
  python votetally.py record -q "Best color?" -p "Alice,Bob,Carol"

  # Process a conversation file
  python votetally.py process conversation.json -o tally.md

  # Validate a vote count
  python votetally.py validate -r "Grok" -c 5 --votes "Alice:A,Bob:B,Carol:A"

  # Quick tally from votes
  python votetally.py tally "Alice:A,Bob:B,Carol:A,Dave:A"

Built by ATLAS (Team Brain) for FORGE
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Record command
    record_parser = subparsers.add_parser("record", help="Interactive vote recording")
    record_parser.add_argument("-q", "--question", help="Vote question/topic")
    record_parser.add_argument("-p", "--participants", help="Comma-separated participant list")
    record_parser.add_argument("-o", "--options", help="Comma-separated voting options")
    
    # Process command
    process_parser = subparsers.add_parser("process", help="Process conversation file")
    process_parser.add_argument("input_file", help="JSON file with messages")
    process_parser.add_argument("-o", "--output", help="Output file path")
    process_parser.add_argument("-f", "--format", choices=["markdown", "json", "text"],
                                default="markdown", help="Output format")
    
    # Validate command
    validate_parser = subparsers.add_parser("validate", help="Validate a vote count")
    validate_parser.add_argument("-r", "--reporter", required=True, help="Who reported the count")
    validate_parser.add_argument("-c", "--count", type=int, required=True, help="Reported count")
    validate_parser.add_argument("--votes", required=True, 
                                 help="Actual votes as 'voter:choice,voter:choice,...'")
    
    # Tally command
    tally_parser = subparsers.add_parser("tally", help="Quick tally from votes")
    tally_parser.add_argument("votes", help="Votes as 'voter:choice,voter:choice,...'")
    tally_parser.add_argument("-q", "--question", default="Vote", help="Question/topic")
    tally_parser.add_argument("-f", "--format", choices=["markdown", "json", "text", "chart"],
                              default="text", help="Output format")
    
    return parser


def main() -> int:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 0
    
    tally = VoteTally()
    
    if args.command == "record":
        # Interactive recording
        if args.question:
            tally.set_question(args.question)
        else:
            question = input("Vote question: ")
            tally.set_question(question)
        
        if args.participants:
            participants = [p.strip() for p in args.participants.split(",")]
            tally.add_participants(participants)
        
        if args.options:
            options = [o.strip() for o in args.options.split(",")]
            tally.add_options(options)
        
        print(f"\nRecording votes for: {tally.question}")
        print("Enter votes as 'voter: choice' or 'done' to finish\n")
        
        while True:
            try:
                line = input("> ")
            except EOFError:
                break
            
            if line.lower() in ("done", "quit", "exit", "q"):
                break
            
            if ":" in line:
                parts = line.split(":", 1)
                voter = parts[0].strip()
                choice = parts[1].strip()
                tally.record_vote(voter, choice)
                print(f"  Recorded: {voter} -> {choice}")
            else:
                print("  Format: voter: choice")
        
        # Show results
        reporter = TallyReportGenerator(tally)
        print("\n" + reporter.generate_text())
        
        return 0
    
    elif args.command == "process":
        # Process conversation file
        if not os.path.exists(args.input_file):
            print(f"Error: File not found: {args.input_file}", file=sys.stderr)
            return 1
        
        with open(args.input_file, "r", encoding="utf-8") as f:
            messages = json.load(f)
        
        # Process messages
        if isinstance(messages, dict):
            messages = messages.get("messages", messages.get("conversation", [messages]))
        
        results = tally.process_messages(messages)
        
        # Generate report
        reporter = TallyReportGenerator(tally)
        
        if args.format == "markdown":
            report = reporter.generate_markdown()
        elif args.format == "json":
            report = reporter.generate_json()
        else:
            report = reporter.generate_text()
        
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(report)
            print(f"Report saved to: {args.output}")
        else:
            print(report)
        
        # Show any validation issues
        for r in results:
            if r.get("validation") and r["validation"]["status"] != "VALID":
                print(f"\n[WARNING] {r['validation']['message']}")
        
        return 0
    
    elif args.command == "validate":
        # Validate a vote count
        
        # Parse votes
        vote_pairs = args.votes.split(",")
        for pair in vote_pairs:
            if ":" in pair:
                voter, choice = pair.split(":", 1)
                tally.record_vote(voter.strip(), choice.strip())
        
        # Validate
        result = tally.validate_count(args.reporter, args.count)
        
        print(f"\nValidation Result: {result.status.value}")
        print(f"Reporter: {result.reporter}")
        print(f"Reported Count: {result.reported_count}")
        print(f"Actual Count: {result.actual_count}")
        print(f"Self Included: {result.self_included}")
        print(f"Message: {result.message}")
        
        if result.status != ValidationStatus.VALID:
            return 1
        
        return 0
    
    elif args.command == "tally":
        # Quick tally
        tally.set_question(args.question)
        
        vote_pairs = args.votes.split(",")
        for pair in vote_pairs:
            if ":" in pair:
                voter, choice = pair.split(":", 1)
                tally.record_vote(voter.strip(), choice.strip())
        
        # Generate report
        reporter = TallyReportGenerator(tally)
        
        if args.format == "markdown":
            print(reporter.generate_markdown())
        elif args.format == "json":
            print(reporter.generate_json())
        elif args.format == "chart":
            print(reporter.generate_ascii_chart())
        else:
            print(reporter.generate_text())
        
        return 0
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
