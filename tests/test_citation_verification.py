import unittest

from platform_local.citation_verification import Fact, SourceFact, resolve_citation, verify_citation


class CitationVerificationTests(unittest.TestCase):
    def test_checks_exact_record_field_and_value(self):
        claim = Fact("PK-804", "received_quantity", "42")
        evidence = [
            SourceFact("S10", Fact("PK-408", "received_quantity", "42")),
            SourceFact("S11", Fact("PK-804", "ordered_quantity", "42")),
            SourceFact("S12", claim),
        ]
        self.assertEqual(verify_citation("S12", claim, evidence), "verified")
        for label in ("S10", "S11", "S99"):
            with self.subTest(label=label):
                self.assertEqual(verify_citation(label, claim, evidence), "unsupported_citation")
        wrong_value = Fact("PK-804", "received_quantity", "43")
        self.assertEqual(verify_citation("S12", wrong_value, evidence), "unsupported_citation")

    def test_agreement_verifies_but_unresolved_conflicts_require_review(self):
        claim = Fact("PK-804", "received_quantity", "42")
        evidence = [SourceFact("S12", claim), SourceFact("S13", claim)]
        self.assertEqual(verify_citation("S13", claim, evidence), "verified")
        evidence.append(SourceFact("S14", Fact("PK-804", "received_quantity", "43")))
        self.assertEqual(verify_citation("S13", claim, evidence), "conflicting_evidence")

    def test_missing_and_malformed_outputs_require_review(self):
        claim = Fact("PK-804", "received_quantity", "42")
        self.assertEqual(verify_citation("S12", claim, []), "missing_evidence")
        for label in (None, "", "UNKNOWN", "42", "[S12]", "S12\nS13", "12"):
            with self.subTest(label=label):
                self.assertEqual(verify_citation(label, claim, []), "invalid_citation")

    def test_arabic_value_is_preserved_verbatim(self):
        claim = Fact("PK-804", "inspection_status", "ختم تالف")
        evidence = [SourceFact("S12", claim)]
        self.assertEqual(verify_citation("S12", claim, evidence), "verified")
        wrong_value = Fact("PK-804", "inspection_status", "ختم سليم")
        self.assertEqual(verify_citation("S12", wrong_value, evidence), "unsupported_citation")

    def test_resolver_uses_only_the_matching_record_and_field(self):
        claim = Fact("PK-804", "inspection_status", "ختم تالف")
        evidence = [
            SourceFact("S10", Fact("PK-408", "inspection_status", "ختم تالف")),
            SourceFact("S11", Fact("PK-804", "packing_status", "ختم تالف")),
            SourceFact("S12", claim),
            SourceFact("S12", claim),
        ]
        self.assertEqual(resolve_citation(claim, iter(evidence)), "S12")

    def test_resolver_abstains_when_the_support_is_missing_or_ambiguous(self):
        claim = Fact("PK-804", "received_quantity", "42")
        supported = SourceFact("S12", claim)
        conflicting = SourceFact("S13", Fact("PK-804", "received_quantity", "43"))
        for evidence in (
            [],
            [conflicting],
            [supported, conflicting],
            [supported, SourceFact("S14", claim)],
            [SourceFact("S١٢", claim)],
        ):
            with self.subTest(evidence=evidence):
                self.assertIsNone(resolve_citation(claim, evidence))
