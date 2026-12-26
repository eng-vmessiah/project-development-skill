r"""Deterministic navigation guard for the PD reference index.

The main PD skill keeps progressive disclosure: ``SKILL.md`` points to
``references/INDEX.md`` with a visible Markdown link and the index lists every
reference file exactly once as a visible list-item link.  Lines inside HTML
comments or fenced code blocks, inline code spans and incidental prose are not
navigation and must be ignored.  This test module is pure stdlib + pytest: no
git, no network, no timestamps.

Narrow visible-link contract (deliberately not a CommonMark parser):

* A candidate inline link is ``[label](destination)`` outside inline code
  spans and outside HTML comments and fenced code blocks.
* An unescaped ``!`` immediately before ``[`` makes it an image, not a link;
  an escaped bang (``\!``) leaves the following link visible.
* Backslash parity before ``[`` decides escaping: odd escapes the bracket and
  even leaves the link active.
* Leading indentation of four or more columns (a tab advances to the next
  four-column stop) marks an indented code line and hides links on it.  State
  transitions for an already open fence or comment run before this skip, so an
  indented comment closer still closes the comment, while indented lines inside
  an open fence or comment never open new state.
* Nested brackets, reference-style links, HTML tags and other CommonMark
  constructs are out of scope.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = REPO_ROOT / "skills" / "pd"
REFERENCES_DIR = SKILL_DIR / "references"
INDEX_NAME = "INDEX.md"
SKILL_INDEX_POINTER = "references/INDEX.md"

INDEX_ENTRY_RE = re.compile(r"^- \[([^\]\n]*)\]\(([^)\n]*)\)")
FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")

DEFAULT_POINTER = (
    "Reference navigation: start at "
    "[`references/INDEX.md`](references/INDEX.md) — map.\n"
)
VISIBLE_INDEX = "- [Alpha](alpha.md)\n- [Beta](beta.md)\n"


def _escaped(text: str, index: int) -> bool:
    """Return True when the character at ``index`` has odd backslash parity."""
    backslashes = 0
    probe = index - 1
    while probe >= 0 and text[probe] == "\\":
        backslashes += 1
        probe -= 1
    return backslashes % 2 == 1


def _indentation_columns(line: str) -> int:
    """Return leading indentation width, expanding tabs to four-column stops."""
    columns = 0
    for char in line:
        if char == " ":
            columns += 1
        elif char == "\t":
            columns += 4 - (columns % 4)
        else:
            break
    return columns


def _visible_lines(text: str) -> list[str]:
    """Return lines outside fenced code blocks and HTML comments.

    The original line count is preserved so line-number assertions stay
    meaningful.  This is a bounded scanner, not a general Markdown parser.
    State transitions for an already open fence or comment run before the
    conservative indentation skip: an indented comment closer still closes the
    comment, while indented lines inside an open fence or comment never open
    new state.
    """
    lines: list[str] = []
    fence_char = ""
    fence_len = 0
    in_comment = False
    for raw in text.splitlines():
        line = raw
        if fence_char:
            closing = re.match(
                rf"^ {{0,3}}{re.escape(fence_char)}{{{fence_len},}}\s*$", line
            )
            if closing:
                fence_char = ""
                fence_len = 0
            lines.append("")
            continue
        if in_comment:
            comment_end = line.find("-->")
            if comment_end == -1:
                lines.append("")
                continue
            line = line[comment_end + 3:]
            in_comment = False
            if _indentation_columns(raw) >= 4:
                lines.append("")
                continue
        if _indentation_columns(line) >= 4:
            lines.append("")
            continue
        fence = FENCE_OPEN_RE.match(line)
        if fence:
            fence_char = fence.group(1)[0]
            fence_len = len(fence.group(1))
            lines.append("")
            continue
        visible: list[str] = []
        rest = line
        while True:
            comment_start = rest.find("<!--")
            if comment_start == -1:
                visible.append(rest)
                break
            visible.append(rest[:comment_start])
            remainder = rest[comment_start + 4:]
            comment_end = remainder.find("-->")
            if comment_end == -1:
                in_comment = True
                break
            rest = remainder[comment_end + 3:]
        lines.append("".join(visible))
    return lines


def _links_on_line(line: str) -> list[tuple[str, str]]:
    """Return ``(label, raw destination)`` pairs, skipping code and images.

    Narrow inline contract: backtick code spans are skipped; an opening ``[``
    escaped by an odd number of backslashes is ignored; an unescaped ``!``
    directly before ``[`` marks an image and is ignored (an escaped bang
    leaves a normal link).
    """
    links: list[tuple[str, str]] = []
    index = 0
    length = len(line)
    while index < length:
        char = line[index]
        if char == "`":
            run_end = index
            while run_end < length and line[run_end] == "`":
                run_end += 1
            ticks = line[index:run_end]
            close = line.find(ticks, run_end)
            index = run_end if close == -1 else close + len(ticks)
            continue
        if char == "[":
            is_image = (
                index > 0
                and line[index - 1] == "!"
                and not _escaped(line, index - 1)
            )
            if _escaped(line, index) or is_image:
                if is_image:
                    label_end = line.find("]", index + 1)
                    if (
                        label_end != -1
                        and label_end + 1 < length
                        and line[label_end + 1] == "("
                    ):
                        destination_end = line.find(")", label_end + 2)
                        if destination_end != -1:
                            index = destination_end + 1
                            continue
                index += 1
                continue
            label_end = line.find("]", index + 1)
            if (
                label_end != -1
                and label_end + 1 < length
                and line[label_end + 1] == "("
            ):
                destination_end = line.find(")", label_end + 2)
                if destination_end != -1:
                    links.append(
                        (
                            line[index + 1:label_end],
                            line[label_end + 2:destination_end],
                        )
                    )
                    index = destination_end + 1
                    continue
        index += 1
    return links


def _destination(raw: str) -> str:
    stripped = raw.strip()
    return stripped.split()[0].strip("<>") if stripped else ""


def _has_visible_pointer(skill_text: str) -> bool:
    return any(
        _destination(raw) == SKILL_INDEX_POINTER
        for line in _visible_lines(skill_text)
        for _label, raw in _links_on_line(line)
    )


def _index_entry_destinations(index_text: str) -> list[str]:
    destinations: list[str] = []
    for line in _visible_lines(index_text):
        match = INDEX_ENTRY_RE.match(line)
        if match:
            destinations.append(match.group(2))
    return destinations


def _references_inventory(refs_dir: Path) -> list[str]:
    """Return reference markdown files, excluding the canonical index itself."""
    if not refs_dir.is_dir():
        return []
    return sorted(
        path.name
        for path in refs_dir.glob("*.md")
        if path.is_file() and path.name != INDEX_NAME
    )


def check_navigation(skill_dir: Path) -> list[str]:
    """Return a deterministic list of navigation errors for one skill directory."""
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    refs_dir = skill_dir / "references"
    index_path = refs_dir / INDEX_NAME

    if not skill_md.is_file():
        return ["SKILL.md: missing"]
    if not _has_visible_pointer(skill_md.read_text(encoding="utf-8")):
        errors.append(f"SKILL.md: missing pointer to {SKILL_INDEX_POINTER}")

    if not index_path.is_file():
        errors.append(f"references/{INDEX_NAME}: missing canonical index")
        return sorted(errors)

    inventory = _references_inventory(refs_dir)
    inventory_set = set(inventory)
    refs_root = refs_dir.resolve()
    index_resolved = index_path.resolve()
    linked: set[str] = set()

    for raw in _index_entry_destinations(index_path.read_text(encoding="utf-8")):
        destination = _destination(raw)
        if not destination:
            errors.append(f"references/{INDEX_NAME}: invalid target: {raw!r}")
            continue
        if (
            destination.startswith(("#", "/", "mailto:", "//"))
            or SCHEME_RE.match(destination)
        ):
            errors.append(
                f"references/{INDEX_NAME}: not a relative path: {destination}"
            )
            continue

        path_part, _, _fragment = destination.partition("#")
        if not path_part:
            errors.append(f"references/{INDEX_NAME}: invalid target: {destination}")
            continue

        try:
            resolved = (refs_dir / path_part).resolve()
            relative = resolved.relative_to(refs_root).as_posix()
        except (OSError, ValueError):
            errors.append(
                f"references/{INDEX_NAME}: escapes references directory: {destination}"
            )
            continue

        if resolved == index_resolved:
            errors.append(
                f"references/{INDEX_NAME}: links to index itself: {destination}"
            )
            continue
        if not resolved.is_file():
            errors.append(
                f"references/{INDEX_NAME}: missing target: {destination}"
            )
            continue
        if relative not in inventory_set:
            errors.append(
                f"references/{INDEX_NAME}: not a reference file: {destination}"
            )
            continue
        if relative in linked:
            errors.append(
                f"references/{INDEX_NAME}: duplicate reference: {relative}"
            )
        linked.add(relative)

    for name in inventory:
        if name not in linked:
            errors.append(f"references/{INDEX_NAME}: missing reference: {name}")

    return sorted(errors)


def _make_skill(
    tmp_path: Path,
    *,
    skill_text: str = DEFAULT_POINTER,
    index_text: str | None = None,
    references: tuple[str, ...] = ("alpha.md", "beta.md"),
) -> Path:
    skill_dir = tmp_path / "pd"
    refs_dir = skill_dir / "references"
    refs_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(skill_text, encoding="utf-8")
    for name in references:
        (refs_dir / name).write_text(f"# {name}\n", encoding="utf-8")
    if index_text is not None:
        (refs_dir / INDEX_NAME).write_text(index_text, encoding="utf-8")
    return skill_dir


def test_pd_reference_index_is_complete() -> None:
    inventory = _references_inventory(REFERENCES_DIR)
    assert len(inventory) >= 36, "expected at least the 36 baseline references"
    assert check_navigation(SKILL_DIR) == []


def test_skill_pointer_is_short_and_near_top() -> None:
    lines = _visible_lines((SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"))
    matches = [
        number
        for number, line in enumerate(lines)
        if any(
            _destination(raw) == SKILL_INDEX_POINTER
            for _label, raw in _links_on_line(line)
        )
    ]
    assert len(matches) == 1
    assert matches[0] < 40


def test_helper_accepts_complete_index(tmp_path: Path) -> None:
    index = "- [Alpha](alpha.md) — first.\n- [Beta](beta.md) — second.\n"
    skill_dir = _make_skill(tmp_path, index_text=index)
    assert check_navigation(skill_dir) == []


def test_helper_ignores_incidental_prose_and_bare_names(tmp_path: Path) -> None:
    index = "- [Alpha](alpha.md)\n\nbeta.md is mentioned in prose, not as a link.\n"
    skill_dir = _make_skill(tmp_path, index_text=index)
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: missing reference: beta.md"
    ]


def test_helper_fails_when_new_reference_is_omitted(tmp_path: Path) -> None:
    index = "- [Alpha](alpha.md)\n- [Beta](beta.md)\n"
    skill_dir = _make_skill(tmp_path, index_text=index)
    assert check_navigation(skill_dir) == []
    (skill_dir / "references" / "gamma.md").write_text("# gamma\n", encoding="utf-8")
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: missing reference: gamma.md"
    ]


def test_helper_reports_duplicate_reference(tmp_path: Path) -> None:
    index = "- [Alpha](alpha.md)\n- [Alpha again](alpha.md)\n- [Beta](beta.md)\n"
    skill_dir = _make_skill(tmp_path, index_text=index)
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: duplicate reference: alpha.md"
    ]


def test_helper_reports_missing_target(tmp_path: Path) -> None:
    index = "- [Alpha](alpha.md)\n- [Beta](beta.md)\n- [Ghost](ghost.md)\n"
    skill_dir = _make_skill(tmp_path, index_text=index)
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: missing target: ghost.md"
    ]


def test_helper_rejects_invalid_and_non_relative_targets(tmp_path: Path) -> None:
    index = (
        "- [Alpha](alpha.md)\n"
        "- [Beta](beta.md)\n"
        "- [Absolute](/absolute/alpha.md)\n"
        "- [Web](https://example.test/alpha.md)\n"
        "- [Empty]()\n"
    )
    skill_dir = _make_skill(tmp_path, index_text=index)
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: invalid target: ''",
        "references/INDEX.md: not a relative path: /absolute/alpha.md",
        "references/INDEX.md: not a relative path: https://example.test/alpha.md",
    ]


def test_helper_rejects_traversal_outside_references(tmp_path: Path) -> None:
    index = "- [Alpha](alpha.md)\n- [Outside](../outside.md)\n"
    skill_dir = _make_skill(
        tmp_path, index_text=index, references=("alpha.md",)
    )
    (skill_dir / "outside.md").write_text("# outside\n", encoding="utf-8")
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: escapes references directory: ../outside.md"
    ]


def test_helper_requires_skill_pointer(tmp_path: Path) -> None:
    index = "- [Alpha](alpha.md)\n- [Beta](beta.md)\n"
    skill_dir = _make_skill(
        tmp_path,
        skill_text="Start with INDEX.md for reference navigation.\n",
        index_text=index,
    )
    assert check_navigation(skill_dir) == [
        "SKILL.md: missing pointer to references/INDEX.md"
    ]


def test_helper_accepts_pointer_with_backticked_link_label(tmp_path: Path) -> None:
    skill_text = (
        "Reference navigation: start at "
        "[`references/INDEX.md`](references/INDEX.md) — one-line map.\n"
    )
    skill_dir = _make_skill(tmp_path, skill_text=skill_text, index_text=VISIBLE_INDEX)
    assert check_navigation(skill_dir) == []


def test_helper_rejects_skill_pointer_only_in_html_comment(tmp_path: Path) -> None:
    cases = (
        "<!-- Reference navigation: start at "
        "[`references/INDEX.md`](references/INDEX.md) -->\n",
        "<!--\n[`references/INDEX.md`](references/INDEX.md)\n-->\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_rejects_skill_pointer_only_in_fenced_code(tmp_path: Path) -> None:
    cases = (
        "```markdown\n[`references/INDEX.md`](references/INDEX.md)\n```\n",
        "~~~\nStart at [references/INDEX.md](references/INDEX.md)\n~~~\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_rejects_skill_pointer_only_in_inline_code_or_prose(
    tmp_path: Path,
) -> None:
    cases = (
        "Use `[references/INDEX.md](references/INDEX.md)` to navigate.\n",
        "Use `references/INDEX.md` to navigate.\n",
        "Use references/INDEX.md to navigate.\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_rejects_wrong_or_malformed_pointer_target(tmp_path: Path) -> None:
    cases = (
        "Start at [`references/INDEX.md`](references/OTHER.md).\n",
        "Start at [`references/INDEX.md`](references/INDEX.md.\n",
        "Start at [references/INDEX.md]().\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_rejects_index_entry_only_in_html_comment(tmp_path: Path) -> None:
    cases = (
        "- [Alpha](alpha.md)\n<!-- - [Beta](beta.md) -->\n",
        "- [Alpha](alpha.md)\n<!--\n- [Beta](beta.md)\n-->\n",
        "- [Alpha](alpha.md) <!-- [Beta](beta.md) -->\n",
    )
    for number, index in enumerate(cases):
        skill_dir = _make_skill(tmp_path / str(number), index_text=index)
        assert check_navigation(skill_dir) == [
            "references/INDEX.md: missing reference: beta.md"
        ]


def test_helper_rejects_index_entry_only_in_fenced_code(tmp_path: Path) -> None:
    cases = (
        "- [Alpha](alpha.md)\n```\n- [Beta](beta.md)\n```\n",
        "- [Alpha](alpha.md)\n~~~markdown\n- [Beta](beta.md)\n~~~\n",
    )
    for number, index in enumerate(cases):
        skill_dir = _make_skill(tmp_path / str(number), index_text=index)
        assert check_navigation(skill_dir) == [
            "references/INDEX.md: missing reference: beta.md"
        ]


def test_helper_rejects_index_entry_in_inline_code_or_prose(tmp_path: Path) -> None:
    cases = (
        "- [Alpha](alpha.md)\nExample: `[Beta](beta.md)`\n",
        "- [Alpha](alpha.md)\nSee [Beta](beta.md) for details.\n",
        "- [Alpha](alpha.md)\n  - [Beta](beta.md)\n",
    )
    for number, index in enumerate(cases):
        skill_dir = _make_skill(tmp_path / str(number), index_text=index)
        assert check_navigation(skill_dir) == [
            "references/INDEX.md: missing reference: beta.md"
        ]


def test_helper_rejects_index_entry_with_wrong_target_named_in_label(
    tmp_path: Path,
) -> None:
    index = "- [alpha.md](other.md)\n- [Beta](beta.md)\n"
    skill_dir = _make_skill(tmp_path, index_text=index)
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: missing reference: alpha.md",
        "references/INDEX.md: missing target: other.md",
    ]


def test_helper_excludes_index_from_reference_inventory(tmp_path: Path) -> None:
    skill_dir = _make_skill(tmp_path, index_text="# Reference index\n", references=())
    assert _references_inventory(skill_dir / "references") == []
    assert check_navigation(skill_dir) == []


def test_helper_reports_missing_index(tmp_path: Path) -> None:
    skill_dir = _make_skill(tmp_path, index_text=None)
    assert check_navigation(skill_dir) == [
        "references/INDEX.md: missing canonical index"
    ]


def test_helper_rejects_pointer_used_as_image(tmp_path: Path) -> None:
    """An unescaped bang before ``[`` makes an image, not a pointer."""
    cases = (
        "Start at ![references/INDEX.md](references/INDEX.md).\n",
        "Start at ![map](references/INDEX.md).\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_rejects_pointer_with_escaped_opening_bracket(
    tmp_path: Path,
) -> None:
    """Odd backslash parity escapes ``[``; it must not count as a link."""
    cases = (
        "Start at \\[references/INDEX.md](references/INDEX.md).\n",
        "Start at \\\\\\[references/INDEX.md](references/INDEX.md).\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_rejects_four_space_and_tab_indented_pointer(
    tmp_path: Path,
) -> None:
    """Four spaces or a leading tab form an indented code line."""
    cases = (
        "    [references/INDEX.md](references/INDEX.md)\n",
        "\t[references/INDEX.md](references/INDEX.md)\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_rejects_mixed_indentation_pointer(tmp_path: Path) -> None:
    """Mixed leading whitespace reaching column four is conservatively code."""
    cases = (
        " \t[references/INDEX.md](references/INDEX.md)\n",
        "  \t[references/INDEX.md](references/INDEX.md)\n",
        "   \t[references/INDEX.md](references/INDEX.md)\n",
        "\t [references/INDEX.md](references/INDEX.md)\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == [
            "SKILL.md: missing pointer to references/INDEX.md"
        ]


def test_helper_accepts_visible_pointer_variants(tmp_path: Path) -> None:
    """Ordinary, backticked, escaped-bang and even-parity pointers stay visible."""
    cases = (
        "Reference navigation: [references/INDEX.md](references/INDEX.md).\n",
        "Reference navigation: [`references/INDEX.md`](references/INDEX.md).\n",
        "Reference navigation: \\![references/INDEX.md](references/INDEX.md).\n",
        "Reference navigation: \\\\[references/INDEX.md](references/INDEX.md).\n",
        "   [references/INDEX.md](references/INDEX.md)\n",
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == []


def test_helper_rejects_noncanonical_index_bullet_variants(
    tmp_path: Path,
) -> None:
    """Only the canonical ``- [label](target)`` bullet counts as an entry."""
    cases = (
        "* [Alpha](alpha.md)\n- [Beta](beta.md)\n",
        "+ [Alpha](alpha.md)\n- [Beta](beta.md)\n",
        "1. [Alpha](alpha.md)\n- [Beta](beta.md)\n",
        "-  [Alpha](alpha.md)\n- [Beta](beta.md)\n",
        "-[Alpha](alpha.md)\n- [Beta](beta.md)\n",
    )
    for number, index in enumerate(cases):
        skill_dir = _make_skill(tmp_path / str(number), index_text=index)
        assert check_navigation(skill_dir) == [
            "references/INDEX.md: missing reference: alpha.md"
        ]


def test_helper_keeps_pointer_after_comment_closes_on_indented_line(
    tmp_path: Path,
) -> None:
    skill_text = (
        "<!--\n"
        "    hidden comment line -->\n"
        "[references/INDEX.md](references/INDEX.md)\n"
    )
    skill_dir = _make_skill(tmp_path, skill_text=skill_text, index_text=VISIBLE_INDEX)
    assert check_navigation(skill_dir) == []


def test_helper_keeps_pointer_after_closed_comment_or_fence(
    tmp_path: Path,
) -> None:
    cases = (
        "<!-- hidden -->\n[`references/INDEX.md`](references/INDEX.md)\n",
        (
            "```\n[hidden](references/OTHER.md)\n```\n"
            "[references/INDEX.md](references/INDEX.md)\n"
        ),
        (
            "~~~markdown\nhidden\n   ~~~\n"
            "[references/INDEX.md](references/INDEX.md)\n"
        ),
    )
    for number, skill_text in enumerate(cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == []


def test_helper_indented_content_inside_fence_or_comment_keeps_state(
    tmp_path: Path,
) -> None:
    visible_cases = (
        # An indented comment opener inside a fence is code, not a comment.
        (
            "```\n"
            "    <!--\n"
            "```\n"
            "[references/INDEX.md](references/INDEX.md)\n"
        ),
        # An indented fence opener inside a comment is text, not a fence.
        (
            "<!--\n"
            "    ```\n"
            "-->\n"
            "[references/INDEX.md](references/INDEX.md)\n"
        ),
    )
    for number, skill_text in enumerate(visible_cases):
        skill_dir = _make_skill(
            tmp_path / str(number), skill_text=skill_text, index_text=VISIBLE_INDEX
        )
        assert check_navigation(skill_dir) == []

    hidden = (
        "```\n"
        "    ```\n"
        "[references/INDEX.md](references/INDEX.md)\n"
        "```\n"
    )
    skill_dir = _make_skill(
        tmp_path / "hidden", skill_text=hidden, index_text=VISIBLE_INDEX
    )
    assert check_navigation(skill_dir) == [
        "SKILL.md: missing pointer to references/INDEX.md"
    ]


def test_visible_lines_preserves_line_count() -> None:
    text = (
        "# heading\n"
        "<!--\n"
        "    hidden -->\n"
        "```\n"
        "    [references/INDEX.md](references/INDEX.md)\n"
        "```\n"
        "    [references/INDEX.md](references/INDEX.md)\n"
        "[references/INDEX.md](references/INDEX.md)\n"
    )
    visible = _visible_lines(text)
    assert len(visible) == len(text.splitlines()) == 8
    assert visible[0] == "# heading"
    assert visible[7] == "[references/INDEX.md](references/INDEX.md)"
