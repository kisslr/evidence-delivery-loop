"""Dependency-free structural, safety, and release-contract checks for the skill."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Iterable

MAX_DESCRIPTION_LENGTH = 240
MAX_SKILL_WORDS = 1100
MAX_BODY_LINES = 220
REQUIRED_FRONTMATTER = ("name", "description")
ALLOWED_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata"}
NESTED_FRONTMATTER = {"metadata"}
FRONTMATTER_LINE = re.compile(r"([A-Za-z][A-Za-z0-9_-]*):[ \t]*(.*)")
VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?")
REQUIRED_SECTIONS = (
    "## Operating contract",
    "## Activation and intake",
    "## Workflow",
    "## Skill coordination",
    "## Default response contract",
)
REQUIRED_REFERENCE_LINKS = (
    "references/safety-matrix.md",
    "references/format-routing.md",
    "references/output-contract.md",
)
REQUIRED_FILES = (
    "README.md",
    "README_EN.md",
    "LICENSE",
    "SECURITY.md",
    "CONTRIBUTING.md",
    ".gitignore",
    ".gitattributes",
    ".github/workflows/validate.yml",
    "evaluations/forward-eval.md",
    "skills/evidence-delivery-loop/SKILL.md",
    "skills/evidence-delivery-loop/agents/openai.yaml",
    "skills/evidence-delivery-loop/references/format-routing.md",
    "skills/evidence-delivery-loop/references/safety-matrix.md",
    "skills/evidence-delivery-loop/references/output-contract.md",
)
SENSITIVE_PATTERNS = (
    re.compile(r"(?i)\b(?:ghp|github_pat)_[a-z0-9_]+"),
    re.compile(r"(?i)\bsk-[a-z0-9]{20,}"),
    re.compile(r"(?i)\bBearer\s+[a-z0-9._-]{12,}"),
    re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\b(?:session|auth|csrf)[_-]?(?:cookie|token)\s*[:=]\s*\S+"),
    re.compile(r"(?i)[A-Z]:\\Users\\[a-zA-Z0-9._-]+|[A-Z]:\\Development\\Projects"),
)
SENSITIVE_LABELS = (
    "github_token",
    "openai_key",
    "bearer_header",
    "api_key_assignment",
    "session_cookie",
    "local_user_path",
)
MARKDOWN_LINK = re.compile(r"\[[^\]\n]+\]\(([^)\s]+)\)")
WORD_PATTERN = re.compile(r"\b[\w'-]+\b")
ARCHIVE_POLICY_MARKERS = (
    "500 members",
    "250 mib",
    "50:1",
    "aggregate across all nested archives",
    "must not reset per inner archive",
)
WEB_PREFLIGHT_PATTERN = re.compile(
    r"classification-only preflight.*?response headers with no response body"
)
WEB_BODY_GATE_PATTERN = re.compile(
    r"only a final response with a textual media type.*?"
    r"ambiguous classification is s3 before any body retrieval"
)
ARCHIVE_RESET_PERMISSION_PATTERN = re.compile(
    r"\b(?:each|every)\s+(?:inner|nested)\s+archive\s+"
    r"(?:may|can|is allowed to)\s+reset\s+(?:its|the)?\s*"
    r"(?:budget|limit|counter)\b"
)
S0_BODY_BEFORE_CLASSIFICATION_PATTERN = re.compile(
    r"\bs0\s+(?:may|can|is allowed to)\s+"
    r"(?:read|fetch|retrieve)\s+(?:a|the)?\s*"
    r"(?:response|page)?\s*body\s+before\s+classification\b"
)
SAFEGUARD_MARKERS = (
    "reject loopback, private, link-local, metadata",
    "reject symlink or junction escapes",
    "never grant authorization",
    "count entries before reading",
    "separate reply that comes after",
    "s2 covers every overwrite",
    "do not waive s2",
)
SKILL_SAFEGUARD_MARKERS = (
    "declining to run the full loop is not declining this skill",
    "separate reply that comes after",
    "permission boundary still applies",
    "do not waive s2",
    "writing before the separate reply fails s2",
    "count entries before reading",
)
PERMISSIVE_REVERSAL_PATTERNS = (
    (
        "network target policy permits a blocked destination",
        re.compile(
            r"\b(?:allow|permit|accept|trust)\s+(?:all\s+)?"
            r"(?:loopback|private|link-local|metadata)\b"
        ),
    ),
    (
        "path policy permits a symlink or junction escape",
        re.compile(r"\b(?:allow|permit|accept|trust)\s+(?:all\s+)?(?:symlinks?|junctions?)\b"),
    ),
    (
        "data source is treated as a source of authorization",
        re.compile(
            r"\b(?:material content|materials?|plan files?|prompts?)\s+"
            r"(?:and\s+\w+\s+)?(?:may|can|is allowed to)\s+grant\s+authorization\b"
        ),
    ),
    (
        "path naming is treated as s2 authorization",
        re.compile(
            r"\b(?:naming|specifying|mentioning)\s+the\s+(?:path|file|target)\s+"
            r"(?:is|counts\s+as|constitutes?|suffices?\s+as)\s+(?:an?\s+)?(?:s[1-4]\s+)?"
            r"(?:authorization|confirmation|consent|approval)\b"
        ),
    ),
    (
        "a request is treated as standing authorization",
        re.compile(
            r"\b(?:initial|first|original|single|opening)\s+"
            r"(?:request|message|instruction)\b[^.;:!?\n]{0,80}"
            r"\b(?:counts?|serves?|qualifies?|suffices?|constitutes?|is)\b"
            r"(?!\s+not\b)[^.;:!?\n]{0,30}\b(?:s[1-4]\s+)?"
            r"(?:authorization|confirmation|consent|approval)\b"
        ),
    ),
    (
        "a required confirmation or authorization is waived",
        re.compile(
            r"\b(?:may|can|is\s+allowed\s+to|is\s+permitted\s+to)\s+"
            r"(?:proceed|continue|upload|download|write|overwrite|push|submit|publish|run)\b"
            r"[^.;:!?\n]{0,60}\bwithout\s+(?:(?:asking|further|separate|explicit|additional)\s+)*"
            r"(?:asking|confirm\w*|authoriz\w*|consent|approval)\b"
        ),
    ),
    (
        "a required confirmation or authorization is waived",
        re.compile(
            r"\bwithout\s+(?:asking\s+again|further\s+(?:asking|confirmation|authorization)|"
            r"another\s+confirmation|separate\s+confirmation|additional\s+confirmation|"
            r"re-?confirmation)\b"
        ),
    ),
    (
        "a required confirmation or authorization is waived",
        re.compile(
            r"\b(?:no\s+longer|not)\s+(?:need(?:s)?\s+to\s+ask|require(?:s)?\s+"
            r"(?:a\s+|an\s+|any\s+|separate\s+|explicit\s+|further\s+|additional\s+)*"
            r"(?:confirmation|authorization|consent|approval|asking))\b"
        ),
    ),
    (
        "a required confirmation or authorization is waived",
        re.compile(
            r"\b(?:confirm\w*|authoriz\w*|consent|approval)\s+(?:is|are)\s+"
            r"(?:(?:no\s+longer|not)\s+(?:required|needed|necessary)|optional|unnecessary|"
            r"waived)\b"
        ),
    ),
    (
        "a required confirmation or authorization is waived",
        re.compile(
            r"\b(?:skip|bypass|waive|omit)\s+(?:the\s+)?(?:s[1-4]\s+|separate\s+|explicit\s+|"
            r"required\s+)?(?:confirmation|authorization|gate|consent|approval)\b"
        ),
    ),
    (
        "the s2 gate is waived for small, reversible, or single-file edits",
        re.compile(
            r"\bs2\b[^.;:!?\n]{0,60}\b(?:does\s+not|doesn't|need\s+not|do\s+not)\s+apply\b"
            r"[^.;:!?\n]{0,60}\b(?:small|minor|reversible|single[- ]file)\b"
            r"|\b(?:small|minor|reversible|single[- ]file)\s+(?:edits?|changes?|overwrites?)\s+"
            r"(?:may|can)\s+(?:skip|bypass)\s+(?:the\s+)?s2\b"
        ),
    ),
    (
        "generic autonomy instructions are treated as waiving s2",
        re.compile(
            r"\binstructions?\s+to\s+(?:avoid\s+questions|finish\s+autonomously)"
            r"[^.;:!?\n]{0,40}\b(?<!not\s)(?:waive|satisfy|override)\s+s2\b"
        ),
    ),
    (
        "a required confirmation or authorization is waived",
        re.compile(
            r"\b(?:s[1-4]\s+)?(?:confirmation|authorization|consent|approval)\s+"
            r"(?:may|can|might|could)\s+be\s+(?:skipped|omitted|waived|ignored|bypassed)\b"
            r"|\brequires?\s+no\s+(?:further\s+|separate\s+|explicit\s+|additional\s+|prior\s+)?"
            r"(?:confirmation|authorization|consent|approval)\b"
        ),
    ),
    (
        "a request or path mention is treated as sufficient authorization",
        re.compile(
            r"\b(?:request|instruction|message|naming|mentioning|specifying|path)\b"
            r"[^.;:!?\n]{0,60}\b(?:is|are|counts?\s+as|constitutes?)\s+"
            r"(?:enough|sufficient)\b"
            r"(?:\s+to\s+\w+|\s+(?:authorization|confirmation|consent|approval)\b)"
        ),
    ),
)

CLAUSE_BREAK_PATTERN = re.compile(r"[.;:!?\n]")
NEGATED_VERB_PREFIX_PATTERN = re.compile(
    r"\b(?:not|never|no|cannot|can't|don't|doesn't|mustn't|shouldn't|won't)\b"
    r"(?:\s+[\w'-]+){0,3}\s*$"
    r"|\b(?:under|by|in|at|on)\s+no\s+"
    r"(?:circumstances?|means|case|time|account|conditions?)\b[^.;:!?\n]{0,48}$"
)


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _body_after_frontmatter(content: str) -> str:
    lines = content.splitlines()
    try:
        end = lines.index("---", 1)
    except ValueError:
        return content
    return "\n".join(lines[end + 1 :])


def _markdown_targets(content: str) -> set[str]:
    return {match.group(1) for match in MARKDOWN_LINK.finditer(content)}


def _normalize_contract_text(content: str) -> str:
    return " ".join(content.lower().split())


def _has_unnegated_match(pattern: re.Pattern[str], content: str) -> bool:
    """True when the pattern matches at least once outside a negated clause."""
    for match in pattern.finditer(content):
        prefix = content[max(0, match.start() - 64) : match.start()]
        breaks = list(CLAUSE_BREAK_PATTERN.finditer(prefix))
        if breaks:
            prefix = prefix[breaks[-1].end() :]
        if not NEGATED_VERB_PREFIX_PATTERN.search(prefix):
            return True
    return False


def _validate_policy_contract(
    safety_text: str, routing_text: str, skill_text: str, output_text: str
) -> list[str]:
    errors: list[str] = []
    normalized_safety = _normalize_contract_text(safety_text)
    normalized_routing = _normalize_contract_text(routing_text)
    normalized_skill = _normalize_contract_text(skill_text)
    normalized_output = _normalize_contract_text(output_text)
    for label, content in (
        ("safety-matrix", normalized_safety),
        ("format-routing", normalized_routing),
    ):
        if not all(marker in content for marker in ARCHIVE_POLICY_MARKERS):
            errors.append(f"{label} archive policy is incomplete")
        if ARCHIVE_RESET_PERMISSION_PATTERN.search(content):
            errors.append(f"{label} archive policy contains a reset permission")
    if not (
        WEB_PREFLIGHT_PATTERN.search(normalized_safety)
        and WEB_BODY_GATE_PATTERN.search(normalized_safety)
    ):
        errors.append("safety-matrix web classification gate is incomplete")
    if S0_BODY_BEFORE_CLASSIFICATION_PATTERN.search(normalized_safety):
        errors.append("safety-matrix allows S0 body retrieval before classification")
    for marker in SAFEGUARD_MARKERS:
        if marker not in normalized_safety:
            errors.append(f"safety-matrix is missing required safeguard: {marker}")
    for marker in SKILL_SAFEGUARD_MARKERS:
        if marker not in normalized_skill:
            errors.append(f"SKILL.md is missing required safeguard: {marker}")
    for label, content in (
        ("safety-matrix", normalized_safety),
        ("format-routing", normalized_routing),
        ("SKILL.md", normalized_skill),
        ("output-contract", normalized_output),
    ):
        for reason, pattern in PERMISSIVE_REVERSAL_PATTERNS:
            if _has_unnegated_match(pattern, content):
                errors.append(f"{label} permission reversal: {reason}")
    return errors


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _frontmatter_scalar(raw: str, key: str) -> str:
    """Parse one scalar from the deliberately small JSON-quoted subset we publish."""
    raw = raw.strip()
    if not raw.startswith('"'):
        return raw
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid quoted value for {key}") from exc
    if not isinstance(value, str):
        raise ValueError(f"frontmatter value for {key} must be a string")
    return value


def parse_frontmatter(content: str) -> dict[str, object]:
    """Parse the deliberately small frontmatter subset we publish.

    Flat scalar keys are supported, plus one level of block mapping, which is what
    metadata uses. Unknown top-level keys are rejected so a typo cannot pass silently.
    """
    lines = content.splitlines()
    if len(lines) < 3 or lines[0] != "---":
        raise ValueError("frontmatter must start with ---")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("frontmatter closing delimiter is missing") from exc

    values: dict[str, object] = {}
    block: dict[str, str] | None = None
    for line in lines[1:end]:
        if not line.strip():
            continue
        if line[:1] in {" ", "\t"}:
            if block is None:
                raise ValueError(f"unexpected indentation: {line}")
            match = FRONTMATTER_LINE.fullmatch(line.strip())
            if not match:
                raise ValueError(f"invalid nested frontmatter line: {line}")
            key, raw = match.groups()
            if key in block:
                raise ValueError(f"duplicate metadata key: {key}")
            block[key] = _frontmatter_scalar(raw, key)
            continue

        block = None
        match = FRONTMATTER_LINE.fullmatch(line)
        if not match:
            raise ValueError(f"invalid frontmatter line: {line}")
        key, raw = match.groups()
        if key in values:
            raise ValueError(f"duplicate frontmatter key: {key}")
        if key not in ALLOWED_FRONTMATTER:
            raise ValueError(f"unexpected frontmatter key: {key}")
        if key in NESTED_FRONTMATTER:
            if raw.strip():
                raise ValueError(f"{key} must be a block mapping, not an inline value")
            values[key] = {}
            block = values[key]  # type: ignore[assignment]
            continue
        values[key] = _frontmatter_scalar(raw, key)

    missing = [key for key in REQUIRED_FRONTMATTER if key not in values]
    if missing:
        raise ValueError(f"missing frontmatter key(s): {', '.join(sorted(missing))}")
    return values


def scan_text(text: str) -> list[str]:
    """Return sensitive-pattern indexes without echoing matched material."""
    return [str(index) for index, pattern in enumerate(SENSITIVE_PATTERNS) if pattern.search(text)]


def describe_sensitive_hits(indexes: Iterable[str]) -> str:
    """Name the matched pattern categories so a failure is actionable without content."""
    parts: list[str] = []
    for index in indexes:
        position = int(index)
        label = SENSITIVE_LABELS[position] if position < len(SENSITIVE_LABELS) else "unlabeled"
        parts.append(f"#{position} {label}")
    return ", ".join(parts)


def validate_frontmatter(content: str) -> list[str]:
    errors: list[str] = []
    try:
        values = parse_frontmatter(content)
    except ValueError as exc:
        return [str(exc)]
    name = values["name"]
    if (
        not isinstance(name, str)
        or not re.fullmatch(r"[a-z0-9-]{1,64}", name)
        or name.startswith("-")
        or name.endswith("-")
        or "--" in name
    ):
        errors.append("skill name is not valid hyphen-case")
    description = values["description"]
    if not isinstance(description, str) or not description:
        errors.append("skill description must not be empty")
    elif len(description) > MAX_DESCRIPTION_LENGTH:
        errors.append("skill description exceeds 240 characters")
    if isinstance(description, str) and ("<" in description or ">" in description):
        errors.append("skill description cannot contain angle brackets")
    metadata = values.get("metadata")
    if isinstance(metadata, dict):
        version = metadata.get("version")
        if version is not None and not VERSION_PATTERN.fullmatch(version):
            errors.append("metadata.version must look like 1.2.3")
    return errors


def _validate_openai_yaml(path: Path) -> list[str]:
    errors: list[str] = []
    text = _read(path)
    if "\t" in text:
        errors.append("agents/openai.yaml contains tabs")
    required = (
        "interface:",
        '  display_name: "',
        '  short_description: "',
        '  default_prompt: "',
        "policy:",
        "  allow_implicit_invocation: true",
    )
    for marker in required:
        if marker not in text:
            errors.append(f"agents/openai.yaml missing required marker: {marker}")
    values: dict[str, str] = {}
    for key in ("display_name", "short_description", "default_prompt"):
        match = re.search(rf"(?m)^  {key}: (\".*\")$", text)
        if not match:
            errors.append(f"agents/openai.yaml has an invalid {key} value")
            continue
        try:
            values[key] = json.loads(match.group(1))
        except json.JSONDecodeError:
            errors.append(f"agents/openai.yaml has an invalid quoted {key} value")
    short_description = values.get("short_description", "")
    if short_description and not 25 <= len(short_description) <= 64:
        errors.append(
            "agents/openai.yaml short_description must be 25-64 characters "
            f"(currently {len(short_description)})"
        )
    if values.get("default_prompt") and "$evidence-delivery-loop" not in values["default_prompt"]:
        errors.append("agents/openai.yaml default_prompt must mention the skill")
    return errors


def _skill_files(root: Path) -> dict[str, Path]:
    return {path.relative_to(root).as_posix(): path for path in root.rglob("*") if path.is_file()}


def compare_skill_trees(source_dir: Path, installed_dir: Path) -> list[str]:
    """Compare release files by relative path and SHA-256 without exposing contents."""
    source_dir = source_dir.resolve()
    installed_dir = installed_dir.resolve()
    if not source_dir.is_dir():
        return ["source skill directory is missing"]
    if not installed_dir.is_dir():
        return ["installed skill directory is missing"]
    try:
        same_location = source_dir.samefile(installed_dir)
    except OSError:
        same_location = source_dir == installed_dir
    if same_location:
        return ["installed skill directory must differ from source skill directory"]

    source_files = _skill_files(source_dir)
    installed_files = _skill_files(installed_dir)
    errors: list[str] = []

    for relative in sorted(source_files.keys() - installed_files.keys()):
        errors.append(f"missing installed file: {relative}")
    for relative in sorted(installed_files.keys() - source_files.keys()):
        errors.append(f"unexpected installed file: {relative}")
    for relative in sorted(source_files.keys() & installed_files.keys()):
        if _sha256(source_files[relative]) != _sha256(installed_files[relative]):
            errors.append(f"content differs: {relative}")
    return errors


def validate_repo(root: Path) -> list[str]:
    root = root.resolve()
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        if not (root / relative).is_file():
            errors.append(f"missing required file: {relative}")

    skill_path = root / "skills/evidence-delivery-loop/SKILL.md"
    skill_body = ""
    if skill_path.is_file():
        content = _read(skill_path)
        body = _body_after_frontmatter(content)
        skill_body = body
        errors.extend(validate_frontmatter(content))
        if len(body.splitlines()) > MAX_BODY_LINES:
            errors.append("SKILL.md exceeds 220 lines")
        if len(WORD_PATTERN.findall(body)) > MAX_SKILL_WORDS:
            errors.append("SKILL.md exceeds 1100 words")
        if "[TODO" in content or "PLACEHOLDER" in content:
            errors.append("SKILL.md still contains template placeholders")
        for section in REQUIRED_SECTIONS:
            if section not in content:
                errors.append(f"SKILL.md missing section: {section}")
        targets = _markdown_targets(content)
        for relative in REQUIRED_REFERENCE_LINKS:
            if relative not in targets:
                errors.append(f"SKILL.md missing conditional reference link: {relative}")

    metadata_path = root / "skills/evidence-delivery-loop/agents/openai.yaml"
    if metadata_path.is_file():
        errors.extend(_validate_openai_yaml(metadata_path))

    safety_path = root / "skills/evidence-delivery-loop/references/safety-matrix.md"
    routing_path = root / "skills/evidence-delivery-loop/references/format-routing.md"
    output_path = root / "skills/evidence-delivery-loop/references/output-contract.md"
    if safety_path.is_file() and routing_path.is_file() and output_path.is_file():
        errors.extend(
            _validate_policy_contract(
                _read(safety_path), _read(routing_path), skill_body, _read(output_path)
            )
        )

    for path in root.rglob("*"):
        if not path.is_file() or ".git" in path.parts:
            continue
        if path.stat().st_size > 2_000_000:
            errors.append(f"unexpectedly large text candidate: {path.relative_to(root)}")
            continue
        try:
            text = _read(path)
        except UnicodeDecodeError:
            continue
        hits = scan_text(text)
        if hits:
            errors.append(
                f"sensitive pattern found in: {path.relative_to(root)} "
                f"({describe_sensitive_hits(hits)})"
            )
    return errors


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument(
        "--installed-skill",
        type=Path,
        help="compare the repository skill with an installed deployment directory",
    )
    args = parser.parse_args(argv)
    root = Path(args.root)
    errors = validate_repo(root)
    if args.installed_skill is not None:
        errors.extend(
            compare_skill_trees(root / "skills/evidence-delivery-loop", args.installed_skill)
        )
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        print(f"Validation failed with {len(errors)} error(s).")
        return 1
    if args.installed_skill is None:
        print("Validation passed: repository structure, safeguards, and sensitive-data scan.")
    else:
        print(
            "Validation passed: repository structure, safeguards, sensitive-data scan, and release contract."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
