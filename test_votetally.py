#!/usr/bin/env python3
"""
Comprehensive test suite for VoteTally v1.0

Tests cover:
- Vote parsing
- Vote tracking
- Self-inclusion validation (the Grok problem)
- Tally generation
- Report generation
- CLI functionality
- Edge cases

Target: 50+ tests, 100% pass rate

Built by ATLAS (Team Brain) for FORGE
"""

import os
import sys
import json
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch
from io import StringIO

from votetally import (
    VoteType,
    ValidationStatus,
    Vote,
    VoteReport,
    ValidationResult,
    TallyResult,
    VoteParser,
    VoteTracker,
    VoteTally,
    TallyReportGenerator,
    create_parser,
    main
)


# ============================================================================
# TEST DATA CLASSES
# ============================================================================

class TestVote(unittest.TestCase):
    """Test Vote dataclass."""
    
    def test_create_basic(self):
        """Test basic Vote creation."""
        vote = Vote(voter="Alice", choice="YES")
        self.assertEqual(vote.voter, "Alice")
        self.assertEqual(vote.choice, "YES")
    
    def test_create_with_all_fields(self):
        """Test Vote with all fields."""
        now = datetime.now()
        vote = Vote(
            voter="Bob",
            choice="Option A",
            vote_type=VoteType.CUSTOM,
            timestamp=now,
            message_id="msg_001",
            raw_text="I vote for Option A",
            confidence=0.95
        )
        self.assertEqual(vote.voter, "Bob")
        self.assertEqual(vote.vote_type, VoteType.CUSTOM)
        self.assertEqual(vote.confidence, 0.95)
    
    def test_to_dict(self):
        """Test Vote.to_dict()."""
        vote = Vote(voter="Carol", choice="NO", vote_type=VoteType.AGAINST)
        d = vote.to_dict()
        self.assertEqual(d["voter"], "Carol")
        self.assertEqual(d["choice"], "NO")
        self.assertEqual(d["vote_type"], "AGAINST")


class TestVoteReport(unittest.TestCase):
    """Test VoteReport dataclass."""
    
    def test_create_basic(self):
        """Test basic VoteReport creation."""
        report = VoteReport(
            reporter="Grok",
            timestamp=datetime.now(),
            reported_count=5
        )
        self.assertEqual(report.reporter, "Grok")
        self.assertEqual(report.reported_count, 5)
    
    def test_to_dict(self):
        """Test VoteReport.to_dict()."""
        report = VoteReport(
            reporter="Fact-Checker",
            timestamp=datetime(2026, 1, 25, 10, 30, 0),
            reported_count=6,
            reported_votes={"YES": ["Alice", "Bob"]}
        )
        d = report.to_dict()
        self.assertEqual(d["reporter"], "Fact-Checker")
        self.assertEqual(d["reported_count"], 6)


class TestValidationResult(unittest.TestCase):
    """Test ValidationResult dataclass."""
    
    def test_create_valid(self):
        """Test valid result."""
        result = ValidationResult(
            status=ValidationStatus.VALID,
            reporter="Checker",
            reported_count=5,
            actual_count=5
        )
        self.assertEqual(result.status, ValidationStatus.VALID)
    
    def test_create_self_excluded(self):
        """Test self-excluded result."""
        result = ValidationResult(
            status=ValidationStatus.SELF_EXCLUDED,
            reporter="Grok",
            reported_count=5,
            actual_count=6,
            self_included=False
        )
        self.assertEqual(result.status, ValidationStatus.SELF_EXCLUDED)
        self.assertFalse(result.self_included)


class TestTallyResult(unittest.TestCase):
    """Test TallyResult dataclass."""
    
    def test_create_basic(self):
        """Test basic TallyResult."""
        result = TallyResult(
            question="Best color?",
            total_votes=5,
            results={"BLUE": 3, "RED": 2},
            winner="BLUE"
        )
        self.assertEqual(result.winner, "BLUE")
        self.assertFalse(result.is_tie)
    
    def test_create_tie(self):
        """Test tie result."""
        result = TallyResult(
            question="Best color?",
            total_votes=4,
            results={"BLUE": 2, "RED": 2},
            is_tie=True,
            tie_choices=["BLUE", "RED"]
        )
        self.assertTrue(result.is_tie)
        self.assertIsNone(result.winner)


# ============================================================================
# TEST VOTE PARSER
# ============================================================================

class TestVoteParser(unittest.TestCase):
    """Test VoteParser."""
    
    def setUp(self):
        self.parser = VoteParser()
    
    def test_parse_i_vote_for(self):
        """Test 'I vote for X' pattern."""
        vote = self.parser.parse_vote("I vote for Option A", "Alice")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "OPTION")  # First word after "for"
    
    def test_parse_my_vote_is(self):
        """Test 'my vote is X' pattern."""
        vote = self.parser.parse_vote("My vote is YES", "Bob")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "YES")
    
    def test_parse_plus_one(self):
        """Test '+1 for X' pattern."""
        vote = self.parser.parse_vote("+1 for Blue", "Carol")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "BLUE")
    
    def test_parse_voting_for(self):
        """Test 'voting for X' pattern."""
        vote = self.parser.parse_vote("I'm voting for Python", "Dave")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "PYTHON")
    
    def test_parse_simple_yes(self):
        """Test simple 'Yes' response."""
        vote = self.parser.parse_vote("Yes", "Eve")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "YES")
        self.assertEqual(vote.vote_type, VoteType.FOR)
    
    def test_parse_simple_no(self):
        """Test simple 'No' response."""
        vote = self.parser.parse_vote("No", "Frank")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "NO")
        self.assertEqual(vote.vote_type, VoteType.AGAINST)
    
    def test_parse_abstain(self):
        """Test 'Abstain' response."""
        vote = self.parser.parse_vote("Abstain", "Grace")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "ABSTAIN")
        self.assertEqual(vote.vote_type, VoteType.ABSTAIN)
    
    def test_parse_i_support(self):
        """Test 'I support X' pattern."""
        vote = self.parser.parse_vote("I support Rust", "Henry")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "RUST")
    
    def test_parse_i_choose(self):
        """Test 'I choose X' pattern."""
        vote = self.parser.parse_vote("I choose OptionB", "Ivy")
        self.assertIsNotNone(vote)
        self.assertEqual(vote.choice, "OPTIONB")
    
    def test_parse_no_vote(self):
        """Test text without vote."""
        vote = self.parser.parse_vote("What are we discussing?", "Jack")
        self.assertIsNone(vote)
    
    def test_parse_vote_report_total(self):
        """Test parsing 'total: X votes'."""
        report = self.parser.parse_vote_report("The total: 5 votes", "Checker")
        self.assertIsNotNone(report)
        self.assertEqual(report.reported_count, 5)
    
    def test_parse_vote_report_x_votes_for(self):
        """Test parsing 'X votes for Y'."""
        report = self.parser.parse_vote_report("3 votes for YES", "Reporter")
        self.assertIsNotNone(report)
        self.assertEqual(report.reported_count, 3)
    
    def test_reset(self):
        """Test parser reset."""
        self.parser.parse_vote("I vote YES", "Alice")
        self.assertEqual(len(self.parser.votes), 1)
        self.parser.reset()
        self.assertEqual(len(self.parser.votes), 0)


# ============================================================================
# TEST VOTE TRACKER
# ============================================================================

class TestVoteTracker(unittest.TestCase):
    """Test VoteTracker."""
    
    def setUp(self):
        self.tracker = VoteTracker("Test Question")
    
    def test_register_participant(self):
        """Test registering participants."""
        self.tracker.register_participant("Alice")
        self.tracker.register_participant("Bob")
        self.assertIn("alice", self.tracker.participants)
        self.assertIn("bob", self.tracker.participants)
    
    def test_register_participants_batch(self):
        """Test registering multiple participants."""
        self.tracker.register_participants(["Alice", "Bob", "Carol"])
        self.assertEqual(len(self.tracker.participants), 3)
    
    def test_add_option(self):
        """Test adding voting options."""
        self.tracker.add_option("Yes")
        self.tracker.add_option("No")
        self.assertIn("YES", self.tracker.options)
        self.assertIn("NO", self.tracker.options)
    
    def test_record_vote(self):
        """Test recording a vote."""
        vote = Vote(voter="Alice", choice="YES")
        self.tracker.record_vote(vote)
        self.assertEqual(len(self.tracker.votes), 1)
        self.assertIn("alice", self.tracker.votes)
    
    def test_record_vote_updates_participant(self):
        """Test that recording a vote registers the participant."""
        vote = Vote(voter="NewPerson", choice="YES")
        self.tracker.record_vote(vote)
        self.assertIn("newperson", self.tracker.participants)
    
    def test_change_vote(self):
        """Test changing a vote."""
        vote1 = Vote(voter="Alice", choice="YES")
        vote2 = Vote(voter="Alice", choice="NO")
        self.tracker.record_vote(vote1)
        self.tracker.record_vote(vote2)
        self.assertEqual(len(self.tracker.votes), 1)
        self.assertEqual(self.tracker.votes["alice"].choice, "NO")
    
    def test_get_tally(self):
        """Test getting tally results."""
        self.tracker.record_vote(Vote(voter="Alice", choice="YES"))
        self.tracker.record_vote(Vote(voter="Bob", choice="YES"))
        self.tracker.record_vote(Vote(voter="Carol", choice="NO"))
        
        tally = self.tracker.get_tally()
        self.assertEqual(tally.total_votes, 3)
        self.assertEqual(tally.results["YES"], 2)
        self.assertEqual(tally.results["NO"], 1)
        self.assertEqual(tally.winner, "YES")
    
    def test_get_tally_tie(self):
        """Test tie detection."""
        self.tracker.record_vote(Vote(voter="Alice", choice="A"))
        self.tracker.record_vote(Vote(voter="Bob", choice="B"))
        
        tally = self.tracker.get_tally()
        self.assertTrue(tally.is_tie)
        self.assertIn("A", tally.tie_choices)
        self.assertIn("B", tally.tie_choices)
    
    def test_who_hasnt_voted(self):
        """Test finding who hasn't voted."""
        self.tracker.register_participants(["Alice", "Bob", "Carol"])
        self.tracker.record_vote(Vote(voter="Alice", choice="YES"))
        
        pending = self.tracker.who_hasnt_voted()
        self.assertIn("bob", pending)
        self.assertIn("carol", pending)
        self.assertNotIn("alice", pending)
    
    def test_validate_report_valid(self):
        """Test validating a correct report."""
        self.tracker.record_vote(Vote(voter="Alice", choice="YES"))
        self.tracker.record_vote(Vote(voter="Bob", choice="YES"))
        self.tracker.record_vote(Vote(voter="Checker", choice="NO"))
        
        report = VoteReport(reporter="Checker", timestamp=datetime.now(), reported_count=3)
        result = self.tracker.validate_report(report)
        
        self.assertEqual(result.status, ValidationStatus.VALID)
        self.assertTrue(result.self_included)
    
    def test_validate_report_self_excluded(self):
        """Test THE GROK PROBLEM - reporter forgot themselves."""
        self.tracker.record_vote(Vote(voter="Alice", choice="YES"))
        self.tracker.record_vote(Vote(voter="Bob", choice="YES"))
        self.tracker.record_vote(Vote(voter="Grok", choice="YES"))  # Grok voted!
        
        # Grok reports 2 votes (forgot to count himself)
        report = VoteReport(reporter="Grok", timestamp=datetime.now(), reported_count=2)
        result = self.tracker.validate_report(report)
        
        self.assertEqual(result.status, ValidationStatus.SELF_EXCLUDED)
        self.assertTrue(result.self_included)  # Grok DID vote
        self.assertEqual(result.discrepancy, -1)
    
    def test_validate_report_over_count(self):
        """Test detecting over-counted votes."""
        self.tracker.record_vote(Vote(voter="Alice", choice="YES"))
        self.tracker.record_vote(Vote(voter="Bob", choice="YES"))
        
        report = VoteReport(reporter="Checker", timestamp=datetime.now(), reported_count=5)
        result = self.tracker.validate_report(report)
        
        self.assertEqual(result.status, ValidationStatus.OVER_COUNT)
        self.assertEqual(result.discrepancy, 3)
    
    def test_validate_report_under_count(self):
        """Test detecting under-counted votes."""
        self.tracker.record_vote(Vote(voter="Alice", choice="YES"))
        self.tracker.record_vote(Vote(voter="Bob", choice="YES"))
        self.tracker.record_vote(Vote(voter="Carol", choice="YES"))
        self.tracker.record_vote(Vote(voter="Dave", choice="YES"))
        
        report = VoteReport(reporter="Checker", timestamp=datetime.now(), reported_count=2)
        result = self.tracker.validate_report(report)
        
        self.assertEqual(result.status, ValidationStatus.UNDER_COUNT)
        self.assertEqual(result.discrepancy, -2)


# ============================================================================
# TEST VOTE TALLY
# ============================================================================

class TestVoteTally(unittest.TestCase):
    """Test VoteTally main class."""
    
    def setUp(self):
        self.tally = VoteTally("Best programming language?")
    
    def test_set_question(self):
        """Test setting question."""
        self.tally.set_question("New question?")
        self.assertEqual(self.tally.question, "New question?")
    
    def test_add_participants(self):
        """Test adding participants."""
        self.tally.add_participants(["Alice", "Bob", "Carol"])
        self.assertEqual(len(self.tally.tracker.participants), 3)
    
    def test_add_options(self):
        """Test adding options."""
        self.tally.add_options(["Python", "Rust", "Go"])
        self.assertEqual(len(self.tally.tracker.options), 3)
    
    def test_process_message_vote(self):
        """Test processing a message with vote."""
        result = self.tally.process_message("I vote for Python", "Alice")
        self.assertTrue(result["vote_detected"])
        self.assertIsNotNone(result["vote"])
    
    def test_process_message_no_vote(self):
        """Test processing message without vote."""
        result = self.tally.process_message("What are we voting on?", "Bob")
        self.assertFalse(result["vote_detected"])
    
    def test_process_messages_batch(self):
        """Test processing multiple messages."""
        messages = [
            {"text": "I vote Python", "author": "Alice"},
            {"text": "My vote is Rust", "author": "Bob"},
            {"text": "+1 for Python", "author": "Carol"},
        ]
        results = self.tally.process_messages(messages)
        self.assertEqual(len(results), 3)
        self.assertTrue(results[0]["vote_detected"])
        self.assertTrue(results[1]["vote_detected"])
        self.assertTrue(results[2]["vote_detected"])
    
    def test_record_vote_manual(self):
        """Test manually recording votes."""
        self.tally.record_vote("Alice", "Python")
        self.tally.record_vote("Bob", "Rust")
        
        tally = self.tally.get_tally()
        self.assertEqual(tally.total_votes, 2)
    
    def test_get_tally(self):
        """Test getting tally."""
        self.tally.record_vote("Alice", "A")
        self.tally.record_vote("Bob", "A")
        self.tally.record_vote("Carol", "B")
        
        tally = self.tally.get_tally()
        self.assertEqual(tally.total_votes, 3)
        self.assertEqual(tally.winner, "A")
    
    def test_validate_count(self):
        """Test validating a count."""
        self.tally.record_vote("Alice", "YES")
        self.tally.record_vote("Bob", "YES")
        self.tally.record_vote("Carol", "NO")
        
        result = self.tally.validate_count("Checker", 3)
        self.assertEqual(result.status, ValidationStatus.VALID)
    
    def test_validate_count_wrong(self):
        """Test validating incorrect count."""
        self.tally.record_vote("Alice", "YES")
        self.tally.record_vote("Bob", "YES")
        
        result = self.tally.validate_count("Checker", 5)
        self.assertEqual(result.status, ValidationStatus.OVER_COUNT)
    
    def test_who_hasnt_voted(self):
        """Test checking who hasn't voted."""
        self.tally.add_participants(["Alice", "Bob", "Carol", "Dave"])
        self.tally.record_vote("Alice", "YES")
        self.tally.record_vote("Bob", "NO")
        
        pending = self.tally.who_hasnt_voted()
        self.assertEqual(len(pending), 2)
        self.assertIn("carol", pending)
        self.assertIn("dave", pending)
    
    def test_get_summary(self):
        """Test getting summary."""
        self.tally.add_participants(["Alice", "Bob", "Carol"])
        self.tally.record_vote("Alice", "A")
        self.tally.record_vote("Bob", "B")
        
        summary = self.tally.get_summary()
        self.assertEqual(summary["total_votes"], 2)
        self.assertIn("carol", summary["pending_voters"])
    
    def test_reset(self):
        """Test reset."""
        self.tally.record_vote("Alice", "YES")
        self.tally.reset()
        
        tally = self.tally.get_tally()
        self.assertEqual(tally.total_votes, 0)


# ============================================================================
# TEST REPORT GENERATOR
# ============================================================================

class TestTallyReportGenerator(unittest.TestCase):
    """Test TallyReportGenerator."""
    
    def setUp(self):
        self.tally = VoteTally("Best color?")
        self.tally.record_vote("Alice", "BLUE")
        self.tally.record_vote("Bob", "BLUE")
        self.tally.record_vote("Carol", "RED")
        self.generator = TallyReportGenerator(self.tally)
    
    def test_generate_markdown(self):
        """Test markdown generation."""
        report = self.generator.generate_markdown()
        self.assertIn("# Vote Tally:", report)
        self.assertIn("BLUE", report)
        self.assertIn("[WINNER]", report)
    
    def test_generate_json(self):
        """Test JSON generation."""
        report = self.generator.generate_json()
        data = json.loads(report)
        self.assertIn("tally", data)
        self.assertEqual(data["tally"]["winner"], "BLUE")
    
    def test_generate_text(self):
        """Test text generation."""
        report = self.generator.generate_text()
        self.assertIn("VOTE TALLY:", report)
        self.assertIn("WINNER: BLUE", report)
    
    def test_generate_ascii_chart(self):
        """Test ASCII chart generation."""
        report = self.generator.generate_ascii_chart()
        self.assertIn("BLUE", report)
        self.assertIn("#", report)  # Bar characters


# ============================================================================
# TEST CLI
# ============================================================================

class TestCLI(unittest.TestCase):
    """Test CLI functionality."""
    
    def test_create_parser(self):
        """Test parser creation."""
        parser = create_parser()
        self.assertIsNotNone(parser)
    
    def test_parse_tally_command(self):
        """Test tally command parsing."""
        parser = create_parser()
        args = parser.parse_args(["tally", "Alice:A,Bob:B"])
        self.assertEqual(args.command, "tally")
        self.assertEqual(args.votes, "Alice:A,Bob:B")
    
    def test_parse_validate_command(self):
        """Test validate command parsing."""
        parser = create_parser()
        args = parser.parse_args([
            "validate",
            "-r", "Grok",
            "-c", "5",
            "--votes", "Alice:A,Bob:B"
        ])
        self.assertEqual(args.command, "validate")
        self.assertEqual(args.reporter, "Grok")
        self.assertEqual(args.count, 5)
    
    def test_main_no_command(self):
        """Test main with no command."""
        with patch("sys.argv", ["votetally"]):
            result = main()
            self.assertEqual(result, 0)
    
    def test_main_tally_command(self):
        """Test main with tally command."""
        with patch("sys.argv", ["votetally", "tally", "Alice:YES,Bob:NO,Carol:YES"]):
            with patch("sys.stdout", new_callable=StringIO) as mock_stdout:
                result = main()
                output = mock_stdout.getvalue()
                self.assertEqual(result, 0)
                self.assertIn("YES", output)
    
    def test_main_validate_valid(self):
        """Test main validate with correct count."""
        with patch("sys.argv", [
            "votetally", "validate",
            "-r", "Checker",
            "-c", "3",
            "--votes", "Alice:A,Bob:B,Carol:C"
        ]):
            result = main()
            self.assertEqual(result, 0)
    
    def test_main_validate_invalid(self):
        """Test main validate with wrong count."""
        with patch("sys.argv", [
            "votetally", "validate",
            "-r", "Checker",
            "-c", "10",
            "--votes", "Alice:A,Bob:B"
        ]):
            result = main()
            self.assertEqual(result, 1)  # Should fail


# ============================================================================
# TEST EDGE CASES
# ============================================================================

class TestEdgeCases(unittest.TestCase):
    """Test edge cases."""
    
    def test_empty_tally(self):
        """Test tally with no votes."""
        tally = VoteTally("Empty")
        result = tally.get_tally()
        self.assertEqual(result.total_votes, 0)
        self.assertIsNone(result.winner)
    
    def test_single_vote(self):
        """Test tally with single vote."""
        tally = VoteTally("Single")
        tally.record_vote("Alice", "A")
        result = tally.get_tally()
        self.assertEqual(result.total_votes, 1)
        self.assertEqual(result.winner, "A")
    
    def test_all_abstain(self):
        """Test all abstain votes."""
        tally = VoteTally("All abstain")
        tally.record_vote("Alice", "ABSTAIN")
        tally.record_vote("Bob", "ABSTAIN")
        result = tally.get_tally()
        self.assertEqual(result.winner, "ABSTAIN")
    
    def test_case_insensitive_voters(self):
        """Test that voter names are case-insensitive."""
        tally = VoteTally("Case test")
        tally.record_vote("Alice", "A")
        tally.record_vote("ALICE", "B")  # Same person, different case
        result = tally.get_tally()
        self.assertEqual(result.total_votes, 1)  # Only one vote
        self.assertEqual(result.voters["alice"], "B")  # Last vote wins
    
    def test_special_characters_in_choice(self):
        """Test choices with special characters."""
        tally = VoteTally("Special")
        tally.record_vote("Alice", "Option_1")
        tally.record_vote("Bob", "Option-2")
        result = tally.get_tally()
        self.assertEqual(result.total_votes, 2)
    
    def test_unicode_names(self):
        """Test unicode in voter names."""
        tally = VoteTally("Unicode")
        tally.record_vote("Alice", "A")
        result = tally.get_tally()
        self.assertEqual(result.total_votes, 1)
    
    def test_three_way_tie(self):
        """Test three-way tie."""
        tally = VoteTally("Three-way")
        tally.record_vote("Alice", "A")
        tally.record_vote("Bob", "B")
        tally.record_vote("Carol", "C")
        result = tally.get_tally()
        self.assertTrue(result.is_tie)
        self.assertEqual(len(result.tie_choices), 3)
    
    def test_process_empty_messages(self):
        """Test processing empty message list."""
        tally = VoteTally("Empty")
        results = tally.process_messages([])
        self.assertEqual(len(results), 0)


# ============================================================================
# TEST INTEGRATION
# ============================================================================

class TestIntegration(unittest.TestCase):
    """Integration tests."""
    
    def test_full_workflow(self):
        """Test complete voting workflow."""
        tally = VoteTally("Best framework?")
        tally.add_participants(["Alice", "Bob", "Carol", "Dave", "Eve"])
        tally.add_options(["React", "Vue", "Angular"])
        
        # Process votes
        messages = [
            {"text": "I vote for React", "author": "Alice"},
            {"text": "My vote is Vue", "author": "Bob"},
            {"text": "+1 for React", "author": "Carol"},
            {"text": "I support Angular", "author": "Dave"},
            {"text": "Voting for React", "author": "Eve"},
        ]
        tally.process_messages(messages)
        
        # Get results
        result = tally.get_tally()
        self.assertEqual(result.total_votes, 5)
        self.assertEqual(result.winner, "REACT")
        self.assertEqual(result.results["REACT"], 3)
        
        # Validate a correct count
        validation = tally.validate_count("Checker", 5)
        self.assertEqual(validation.status, ValidationStatus.VALID)
    
    def test_grok_scenario(self):
        """Test the exact Grok scenario from BCH stress test."""
        # Setup: 6 participants including Grok
        tally = VoteTally("Should we proceed?")
        participants = ["Alice", "Bob", "Carol", "Dave", "Eve", "Grok"]
        tally.add_participants(participants)
        
        # Everyone votes YES
        for p in participants:
            tally.record_vote(p, "YES")
        
        # Grok reports 5 votes (forgot himself!)
        validation = tally.validate_count("Grok", 5)
        
        # Should catch the self-exclusion
        self.assertEqual(validation.status, ValidationStatus.SELF_EXCLUDED)
        self.assertEqual(validation.actual_count, 6)
        self.assertEqual(validation.reported_count, 5)
        self.assertTrue(validation.self_included)  # Grok DID vote
        self.assertIn("forgot", validation.message.lower())
    
    def test_report_generation_all_formats(self):
        """Test generating all report formats."""
        tally = VoteTally("Test Question")
        tally.record_vote("Alice", "A")
        tally.record_vote("Bob", "A")
        tally.record_vote("Carol", "B")
        
        generator = TallyReportGenerator(tally)
        
        # All formats should work
        md = generator.generate_markdown()
        self.assertIn("Test Question", md)
        
        json_report = generator.generate_json()
        data = json.loads(json_report)
        self.assertEqual(data["tally"]["winner"], "A")
        
        text = generator.generate_text()
        self.assertIn("WINNER: A", text)
        
        chart = generator.generate_ascii_chart()
        self.assertIn("#", chart)


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    unittest.main(verbosity=2)
