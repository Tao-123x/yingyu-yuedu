import subprocess
import sys
import json
from pathlib import Path

from build_study_notes import (
    build_review_card_markdown,
    load_focus_lines,
    parse_srt,
    select_review_card_lines,
)


FIXTURES = Path("tests/fixtures")


def test_load_focus_lines_reads_line_numbers():
    focus = load_focus_lines(FIXTURES / "focus_lines.txt")
    assert focus == {2, 5}


def test_select_review_card_lines_keeps_focus_lines_and_order():
    lines = parse_srt(FIXTURES / "review_card_sample.srt")
    selected = select_review_card_lines(
        lines=lines,
        focus_line_numbers={2, 5},
        target_count=4,
        vocab_entries=[],
        phrase_entries=[],
    )

    assert [line.index for line in selected] == [2, 5, 4, 6]
    assert len(selected) == 4
    assert len({line.index for line in selected}) == 4


def test_select_review_card_lines_caps_focus_lines_to_target_count():
    lines = parse_srt(FIXTURES / "review_card_sample.srt")

    selected = select_review_card_lines(
        lines=lines,
        focus_line_numbers={2, 5},
        target_count=1,
        vocab_entries=[],
        phrase_entries=[],
    )

    assert [line.index for line in selected] == [2]


def test_select_review_card_lines_returns_empty_when_target_count_is_zero():
    lines = parse_srt(FIXTURES / "review_card_sample.srt")

    selected = select_review_card_lines(
        lines=lines,
        focus_line_numbers={2, 5},
        target_count=0,
        vocab_entries=[],
        phrase_entries=[],
    )

    assert selected == []


def test_select_review_card_lines_fills_remaining_slots_with_useful_lines():
    lines = parse_srt(FIXTURES / "review_card_sample.srt")
    phrase_entries = [
        (
            "hurt like hell",
            [5],
            "This is gonna hurt like hell.",
            "疼得要命",
            "口语里表示程度很强，不是字面上的地狱。",
        )
    ]
    vocab_entries = [("hiding", [3], "She's been hiding from us.")]

    selected = select_review_card_lines(
        lines=lines,
        focus_line_numbers={2},
        target_count=4,
        vocab_entries=vocab_entries,
        phrase_entries=phrase_entries,
    )

    selected_indexes = [line.index for line in selected]
    assert selected_indexes == [2, 5, 3, 4]


def test_build_review_card_markdown_uses_four_part_mobile_friendly_layout():
    lines = parse_srt(FIXTURES / "review_card_sample.srt")
    selected = [line for line in lines if line.index in {2, 3, 4, 5}]
    sentence_translations = {
        line.text: f"中译: {line.text}" for line in selected
    }
    markdown = build_review_card_markdown(
        title="review_card_sample",
        lines=selected,
        sentence_translations=sentence_translations,
        vocab_entries=[("hiding", [3], "She's been hiding from us.")],
        phrase_entries=[
            (
                "hurt like hell",
                [5],
                "This is gonna hurt like hell.",
                "疼得要命",
                "口语里表示程度很强，不是字面上的地狱。",
            )
        ],
    )

    assert "## Part 1. English Dialogue With Inline Markers" in markdown
    assert "## Part 2. Possible New Words And Useful Chunks" in markdown
    assert "## Part 3. Tenses And Sentence Patterns" in markdown
    assert "## Part 4. Line-By-Line Bilingual Translation" in markdown
    assert "Dustin: This is gonna hurt like hell" in markdown
    assert "<sup>1</sup>" in markdown
    assert "### [005]" in markdown


def test_build_review_card_markdown_excludes_unselected_part2_entries():
    lines = parse_srt(FIXTURES / "review_card_sample.srt")
    selected = [line for line in lines if line.index in {2, 3, 4, 5}]
    sentence_translations = {line.text: f"ZH: {line.text}" for line in selected}

    markdown = build_review_card_markdown(
        title="review_card_sample",
        lines=selected,
        sentence_translations=sentence_translations,
        vocab_entries=[
            ("hiding", [3], "She's been hiding from us."),
            ("longer", [6], "If we wait any longer, we're gonna lose her."),
        ],
        phrase_entries=[
            (
                "hurt like hell",
                [5],
                "This is gonna hurt like hell.",
                "very painful",
                "Strong informal emphasis.",
            ),
            (
                "have to",
                [1],
                "We have to find her.",
                "must",
                "Common spoken chunk.",
            ),
        ],
    )

    assert "- [1] hiding: " in markdown
    assert "hiding: hiding:" not in markdown
    assert "longer" not in markdown
    assert "have to" not in markdown


def test_cli_generates_review_card_file(tmp_path):
    output_dir = tmp_path / "study_notes"
    cache_path = output_dir / "review_card_sample.sentence-cache.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(
            {
                "I don't think she's here.": "ZH: I don't think she's here.",
                "This is gonna hurt like hell.": "ZH: This is gonna hurt like hell.",
                "We have to find her.": "ZH: We have to find her.",
                "Keep the door open three inches.": "ZH: Keep the door open three inches.",
                "If we wait any longer, we're gonna lose her.": "ZH: If we wait any longer, we're gonna lose her.",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    result = subprocess.run(
        [
            sys.executable,
            "build_study_notes.py",
            "--input",
            str(FIXTURES / "review_card_sample.srt"),
            "--output",
            str(output_dir),
            "--focus-lines",
            str(FIXTURES / "focus_lines.txt"),
            "--target-lines",
            "4",
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    target = output_dir / "review_card_sample.study-notes.md"
    assert target.exists()
    content = target.read_text(encoding="utf-8-sig")
    lines = content.splitlines()
    part1_start = lines.index("## Part 1. English Dialogue With Inline Markers")
    part1_entries = []
    for line in lines[part1_start + 2 :]:
        if not line.startswith("- ["):
            break
        part1_entries.append(line)

    assert "## Part 1. English Dialogue With Inline Markers" in content
    assert "## Part 4. Line-By-Line Bilingual Translation" in content
    assert len(part1_entries) == 4
    assert [entry.split("]")[0][3:] for entry in part1_entries] == ["002", "005", "001", "004"]
    assert "Created" in result.stdout
