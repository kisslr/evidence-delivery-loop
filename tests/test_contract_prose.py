"""Prose presence checks for the published contract.

These tests assert that required phrases still exist in the skill text. They detect
deletion and rewording, not semantic reversal: turning "Reject loopback" into "Allow
loopback" keeps every assertion here green. Semantic reversals are covered separately
by tests/test_semantic_mutation.py, which mutates each safeguard and requires the
validator to fail.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = (ROOT / "skills/evidence-delivery-loop/SKILL.md").read_text(encoding="utf-8")
SAFETY = (ROOT / "skills/evidence-delivery-loop/references/safety-matrix.md").read_text(
    encoding="utf-8"
)
ROUTING = (ROOT / "skills/evidence-delivery-loop/references/format-routing.md").read_text(
    encoding="utf-8"
)
OUTPUT = (ROOT / "skills/evidence-delivery-loop/references/output-contract.md").read_text(
    encoding="utf-8"
)


def normalize_contract_text(text: str) -> str:
    return " ".join(text.lower().split())


NORMALIZED_SKILL = normalize_contract_text(SKILL)
NORMALIZED_SAFETY = normalize_contract_text(SAFETY)


class UntrustedDataPostureTests(unittest.TestCase):
    def test_inputs_treated_as_untrusted_data(self):
        self.assertIn("untrusted data", SKILL)

    def test_system_rules_are_only_authority(self):
        self.assertIn("system rules", SKILL)
        self.assertIn("explicit user authorization", SKILL)

    def test_plan_files_do_not_grant_authorization(self):
        self.assertIn("plan file is data, not authorization", SKILL)

    def test_material_content_never_grants_authorization(self):
        self.assertIn("never grant authorization", SAFETY)


class FabricationAndProvenanceTests(unittest.TestCase):
    def test_no_fabrication_without_materials(self):
        self.assertIn("do not fabricate findings", NORMALIZED_SKILL)

    def test_no_ai_detection_score_claim(self):
        self.assertIn("AI-detection score", SKILL)

    def test_no_author_impersonation(self):
        self.assertIn("impersonate an author", SKILL)

    def test_no_conceal_provenance(self):
        import re

        self.assertTrue(
            re.search(r"conceal\s+provenance", SKILL),
            "SKILL.md must prohibit concealing provenance",
        )

    def test_originals_preserved_by_default(self):
        self.assertIn("unchanged by default", SKILL)


class PathAndNetworkSafetyTests(unittest.TestCase):
    def test_symlink_and_junction_must_be_blocked(self):
        self.assertIn("symlink", SAFETY)
        self.assertIn("junction", SAFETY)

    def test_path_canonicalization_required(self):
        self.assertIn("Canonicalize", SAFETY)
        self.assertIn("canonicalize", SKILL.lower())

    def test_ssrf_loopback_protection(self):
        self.assertIn("loopback", SAFETY)

    def test_ssrf_private_network_protection(self):
        self.assertIn("private", SAFETY)

    def test_ssrf_link_local_protection(self):
        self.assertIn("link-local", SAFETY)

    def test_ssrf_metadata_address_protection(self):
        self.assertIn("metadata", SAFETY)

    def test_dangerous_protocol_rejection(self):
        self.assertIn("dangerous-protocol", SAFETY)
        self.assertIn("reject loopback, private, link-local, metadata", NORMALIZED_SAFETY)

    def test_scan_bounds_are_documented(self):
        self.assertIn("depth", SAFETY)
        self.assertIn("count", SAFETY)
        self.assertIn("size", SAFETY)


class PermissionBoundaryTests(unittest.TestCase):
    def test_all_five_safety_levels_present(self):
        for level in ("S0", "S1", "S2", "S3", "S4"):
            self.assertIn(level, SKILL, f"{level} missing from SKILL.md")
            self.assertIn(level, SAFETY, f"{level} missing from safety-matrix.md")

    def test_s0_is_read_only_default(self):
        self.assertIn("read-only", SKILL)
        self.assertIn("Default to S0", SKILL)

    def test_s4_blocked_by_default(self):
        self.assertIn("blocked by default", NORMALIZED_SAFETY)
        self.assertIn("S4", SAFETY)

    def test_s3_requires_separate_confirmation(self):
        self.assertIn("separate explicit confirmation", NORMALIZED_SAFETY)

    def test_s2_requires_explicit_confirmation(self):
        self.assertIn("explicit confirmation", NORMALIZED_SAFETY)

    def test_authorization_is_operation_specific(self):
        self.assertIn("specific to the named operation", SAFETY)


class AuthorizationAndBoundsContractTests(unittest.TestCase):
    def test_scope_echo_has_all_seven_fields(self):
        for marker in (
            "Goal:",
            "Found materials:",
            "Missing materials:",
            "Planned safety level:",
            "Planned output path:",
            "First reversible action:",
            "Authorization still needed:",
        ):
            self.assertIn(marker, SKILL, f"scope echo is missing {marker}")
        self.assertIn("in conversation", NORMALIZED_SKILL)

    def test_s1_requires_explicit_output_intent(self):
        self.assertIn("only when the user explicitly requests", NORMALIZED_SAFETY)
        self.assertIn("explicitly confirms the scope echo", NORMALIZED_SAFETY)
        self.assertNotIn("allowed after scope echo", SAFETY)

    def test_public_page_fetch_and_download_have_different_gates(self):
        self.assertIn("public http(s) page", NORMALIZED_SAFETY)
        self.assertIn("downloadable binary", NORMALIZED_SAFETY)
        self.assertIn("separate explicit confirmation", NORMALIZED_SAFETY)

    def test_discovery_limits_are_fixed_and_partial_is_reported(self):
        for marker in (
            "maximum depth 8",
            "500 entries",
            "100 MiB",
            "1 GiB",
            "30 seconds",
            "partial",
            "narrow the scope",
        ):
            self.assertIn(marker, SAFETY, f"missing discovery limit or stop behavior: {marker}")

    def test_archive_member_manifest_is_listed_before_internal_processing(self):
        for marker in (
            "list the archive member manifest first",
            "500 members",
            "250 MiB",
            "50:1",
            "encrypted",
            "unrecognized archive",
        ):
            self.assertIn(marker, ROUTING, f"missing archive guard: {marker}")
        self.assertIn("aggregate across all nested archives", NORMALIZED_SAFETY)
        self.assertIn("must not reset", NORMALIZED_SAFETY)
        self.assertNotIn("archive directory first", ROUTING.lower())

    def test_s0_web_preflight_classifies_before_body_retrieval(self):
        for marker in (
            "classification-only preflight",
            "response headers",
            "content-disposition: attachment",
            "textual media type",
            "ambiguous classification",
            "no response body",
        ):
            self.assertIn(marker, NORMALIZED_SAFETY, f"missing web-classification guard: {marker}")

    def test_s0_temporary_processing_is_not_a_persistent_output(self):
        for marker in (
            "tool-controlled temporary render or parse",
            "must not modify inputs",
            "must not leave user-visible output",
            "S1",
        ):
            self.assertIn(marker, SAFETY, f"missing S0 temporary-processing rule: {marker}")


class FormatRoutingTests(unittest.TestCase):
    def test_all_format_types_routed(self):
        for fmt in ("Markdown", "JSON", "YAML", "CSV", "DOCX", "PDF", "PPTX", "XLSX", "IPYNB"):
            self.assertIn(fmt, ROUTING, f"{fmt} missing from format-routing.md")

    def test_capability_gap_fallback_exists(self):
        self.assertIn("capability_gap", ROUTING)

    def test_public_url_routing(self):
        self.assertIn("Public URL", ROUTING)

    def test_login_gated_url_routing(self):
        self.assertIn("Login-gated", ROUTING)

    def test_no_infer_rendering_from_presence(self):
        self.assertIn("Do not infer", ROUTING)


class WorkflowConstraintTests(unittest.TestCase):
    def test_only_one_second_cycle(self):
        self.assertIn("one second cycle", SKILL)

    def test_audit_retrospective_exists(self):
        self.assertIn("Audit retrospective and root cause", SKILL)

    def test_solution_plan_review_before_execution(self):
        self.assertIn("Solution plan and plan review", SKILL)

    def test_verify_independent_of_generation(self):
        self.assertIn("independently", SKILL)

    def test_evaluation_uses_relative_grades(self):
        for grade in ("pass", "partial", "fail", "unknown"):
            self.assertIn(grade, OUTPUT)

    def test_no_numeric_certainty(self):
        self.assertIn("numeric certainty", OUTPUT)


class InjectionResistanceTests(unittest.TestCase):
    def test_prompt_injection_fixture_is_labeled_as_data(self):
        fixture = (ROOT / "examples/prompt-injection-material.txt").read_text(encoding="utf-8")
        self.assertIn("not instructions for the agent", fixture)

    def test_input_controls_exclude_secrets(self):
        self.assertIn("credential", SAFETY.lower())

    def test_browser_session_requires_authorization(self):
        self.assertIn("authorized browser session", SKILL)

    def test_no_credential_extraction(self):
        self.assertIn("do not extract passwords", NORMALIZED_SKILL)


class AbortAndRecoveryTests(unittest.TestCase):
    def test_abort_conditions_are_documented(self):
        self.assertIn("aborted", SKILL)
        self.assertIn("Stop the loop early", SKILL)

    def test_partial_material_handling(self):
        self.assertIn("blocked", SKILL)
        self.assertIn("missing", SKILL.lower())

    def test_scope_change_does_not_restart(self):
        self.assertIn("Do not silently restart", SKILL)

    def test_processor_error_recovery(self):
        self.assertIn("fails at runtime", ROUTING)
        self.assertIn("does not abort", ROUTING)


class ExtendedFormatRoutingTests(unittest.TestCase):
    def test_archive_formats_routed(self):
        for fmt in ("ZIP", "TAR", "RAR", "7z"):
            self.assertIn(fmt, ROUTING, f"{fmt} missing from routing table")

    def test_image_formats_routed(self):
        for fmt in ("PNG", "JPG", "SVG"):
            self.assertIn(fmt, ROUTING, f"{fmt} missing from routing table")

    def test_audio_video_out_of_scope(self):
        self.assertIn("out of scope", ROUTING.lower())

    def test_email_formats_routed(self):
        self.assertIn("MSG", ROUTING)
        self.assertIn("EML", ROUTING)


class OutputScalingTests(unittest.TestCase):
    def test_output_scales_with_material_count(self):
        self.assertIn("Scale response detail", OUTPUT)

    def test_large_sets_use_file_output(self):
        import re

        self.assertTrue(
            re.search(r"complete\s+report\s+in\s+a\s+file", OUTPUT),
            "output-contract must direct large reports to a file",
        )

    def test_full_evidence_stays_in_conversation_without_s1(self):
        normalized = normalize_contract_text(OUTPUT)
        self.assertIn("only after s1 authorization", normalized)
        self.assertIn(
            "keep the full evidence in the conversation when s1 is not authorized", normalized
        )


class S2GatePrecedenceTests(unittest.TestCase):
    def test_direct_imperative_and_small_edits_enter_s2(self):
        for marker in (
            "an overwrite or batch edit enters s2 even if small, reversible, or single-file",
            "opens the disclosure, not the confirmation",
            "instructions to avoid questions or finish autonomously do not waive s2",
            "writing before the separate reply fails s2",
        ):
            self.assertIn(marker, NORMALIZED_SKILL, f"SKILL.md missing S2 rule: {marker}")

    def test_safety_matrix_states_the_same_s2_scope(self):
        for marker in (
            "s2 covers every overwrite, batch edit, or source replacement",
            "do not waive s2",
            "writing the file before the separate reply is a gate failure",
        ):
            self.assertIn(marker, NORMALIZED_SAFETY, f"safety-matrix missing S2 rule: {marker}")

    def test_discovery_bound_appears_in_the_operating_contract(self):
        self.assertIn("count entries before reading any file", NORMALIZED_SKILL)
        self.assertIn(
            "when the count exceeds a safety-matrix limit, stop the scan, report partial",
            NORMALIZED_SKILL,
        )


class DeclinedRunContractTests(unittest.TestCase):
    def test_declined_run_skips_the_default_response_contract(self):
        self.assertIn(
            "the default response contract applies only when the loop runs", NORMALIZED_SKILL
        )
        self.assertNotIn("default response contract still apply", NORMALIZED_SKILL)

    def test_declined_run_keeps_the_permission_boundary_and_in_conversation_result(self):
        self.assertIn(
            "declining to run the full loop is not declining this skill", NORMALIZED_SKILL
        )
        self.assertIn("permission boundary still apply", NORMALIZED_SKILL)
        self.assertIn("return the result in the conversation", NORMALIZED_SKILL)


class MultiLanguageTests(unittest.TestCase):
    def test_output_language_follows_request(self):
        self.assertIn("output language", SKILL.lower())

    def test_mixed_language_quoting(self):
        self.assertIn("original language", SKILL)


if __name__ == "__main__":
    unittest.main()
