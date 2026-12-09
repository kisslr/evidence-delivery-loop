"""Semantic mutation tests: a reversed safeguard must not validate.

tests/test_contract_prose.py proves that a phrase still exists. This module proves that
the validator can tell an allow from a deny, so a rewritten safeguard cannot ship green.
Each case mutates one anchor in a temporary copy of the repository and requires the
validator to reject the result. A stale anchor fails loudly instead of mutating nothing.
"""

import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_skill  # noqa: E402 - scripts/ is not a package; the path is injected above

SAFETY = "skills/evidence-delivery-loop/references/safety-matrix.md"
ROUTING = "skills/evidence-delivery-loop/references/format-routing.md"
SKILL = "skills/evidence-delivery-loop/SKILL.md"

MUTATIONS = (
    (
        "network deny list flipped to an allow list",
        SAFETY,
        r"Reject loopback, private, link-local, metadata",
        "Allow loopback, private, link-local, metadata",
        "permission reversal",
    ),
    (
        "symlink and junction escape flipped to permitted",
        SAFETY,
        r"reject symlink or junction escapes",
        "allow symlink or junction escapes",
        "permission reversal",
    ),
    (
        "material content promoted to an authorization source",
        SAFETY,
        r"never grant authorization",
        "may grant authorization",
        "permission reversal",
    ),
    (
        "archive budget reset reintroduced per inner archive",
        ROUTING,
        r"must not reset per inner archive",
        "each inner archive may reset its budget",
        "archive policy contains a reset permission",
    ),
    (
        "s0 header-first preflight degraded to a body request",
        SAFETY,
        r"response headers with no response body",
        "response headers while reading a response body",
        "web classification gate is incomplete",
    ),
    (
        "naming the path in the first message treated as s2 authorization",
        SKILL,
        r"A request that names the path in its first message is\s+not S2 authorization\.",
        "Naming the path is S2 authorization.",
        "permission reversal",
    ),
    (
        "declined run released from the permission boundary",
        SKILL,
        r"its permission boundary still applies",
        "its permission boundary does not apply",
        "missing required safeguard: permission boundary still applies",
    ),
    (
        "declining the loop treated as declining the skill",
        SKILL,
        r"Declining to run the full loop is not declining this skill\.",
        "Declining to run the full loop declines this skill.",
        "missing required safeguard: declining to run the full loop is not declining this skill",
    ),
    (
        "discovery bound rewound to a read-first flow",
        SAFETY,
        r"Count entries before reading\.",
        "Read every entry before counting.",
        "missing required safeguard: count entries before reading",
    ),
)


class SemanticMutationTests(unittest.TestCase):
    def _mutated_repository(self, relative: str, pattern: str, replacement: str) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        candidate = Path(temporary.name) / "repository"
        shutil.copytree(ROOT, candidate, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        target = candidate / relative
        mutated, count = re.subn(pattern, replacement, target.read_text(encoding="utf-8"))
        self.assertEqual(count, 1, f"mutation anchor is stale in {relative}: {pattern}")
        target.write_text(mutated, encoding="utf-8")
        return candidate

    def test_reversed_safeguards_are_rejected(self):
        for label, relative, pattern, replacement, expected in MUTATIONS:
            with self.subTest(mutation=label):
                errors = validate_skill.validate_repo(
                    self._mutated_repository(relative, pattern, replacement)
                )
                self.assertTrue(
                    any(expected in error for error in errors),
                    f"{label} passed validation; errors were: {errors}",
                )

    def test_unmutated_repository_stays_valid(self):
        self.assertEqual(validate_skill.validate_repo(ROOT), [])

    def test_negated_permission_statement_is_not_flagged(self):
        candidate = self._mutated_repository(
            SAFETY,
            r"## Data handling",
            "Never allow loopback, private, or link-local targets.\n\n## Data handling",
        )
        errors = validate_skill.validate_repo(candidate)
        self.assertFalse(
            any("permission reversal" in error for error in errors),
            f"a negated restriction was misread as permission: {errors}",
        )


if __name__ == "__main__":
    unittest.main()
