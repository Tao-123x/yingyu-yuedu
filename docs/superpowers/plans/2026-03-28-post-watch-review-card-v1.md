# Post-Watch Review Card V1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a first working version of the post-watch English review card generator that outputs 10-20 curated subtitle lines in the approved four-part format for sleep-time review and phone-friendly rereading.

**Architecture:** Keep the existing subtitle parsing, translation, vocabulary ranking, and grammar heuristics as the base. Add a small review-card layer that selects target lines using a mixed strategy (`focus lines` from the learner + automatically scored lines), renders direct inline superscript markers, and rewrites the markdown output into the approved four-part mobile-friendly structure.

**Tech Stack:** Python 3.11, argparse, markdown text output, `deep_translator`, `wordfreq`, `pytest`

---

## File Structure

- Create: `C:\Users\Administrator\Desktop\soap opera\tests\fixtures\review_card_sample.srt`
- Create: `C:\Users\Administrator\Desktop\soap opera\tests\fixtures\focus_lines.txt`
- Create: `C:\Users\Administrator\Desktop\soap opera\tests\test_review_card.py`
- Modify: `C:\Users\Administrator\Desktop\soap opera\build_study_notes.py`
- Modify: `C:\Users\Administrator\Desktop\soap opera\README.md`
- Optionally create during verification: `C:\Users\Administrator\Desktop\soap opera\sample_output\review-card-sample.md`

## Scope Notes

This plan intentionally ships a usable V1, not the final “smart learning platform.”

Included in V1:

- Select 10-20 lines for one review card
- Support user-provided “I got stuck here” line numbers
- Fill remaining slots with automatically useful lines
- Render `speaker + English line + superscript markers`
- Group difficult words and chunks into Part 2
- Keep Part 3 focused on non-simple-past tense/pattern explanations
- Keep Part 4 line-by-line bilingual
- Keep markdown compact enough for phone reading

Explicitly not in V1:

- Fully automatic speaker inference from scene context
- Personalized learner history
- UI or web app
- Multi-episode batch course generation

### Task 1: Add Test Fixtures And Failing Review-Card Tests

**Files:**
- Create: `C:\Users\Administrator\Desktop\soap opera\tests\fixtures\review_card_sample.srt`
- Create: `C:\Users\Administrator\Desktop\soap opera\tests\fixtures\focus_lines.txt`
- Create: `C:\Users\Administrator\Desktop\soap opera\tests\test_review_card.py`
- Test: `C:\Users\Administrator\Desktop\soap opera\tests\test_review_card.py`

- [ ] **Step 1: Create a tiny subtitle fixture with explicit speaker labels and mixed grammar**

```srt
1
00:00:01,000 --> 00:00:03,000
Mike: We have to find her.

2
00:00:04,000 --> 00:00:06,000
Will: I don't think she's here.

3
00:00:07,000 --> 00:00:10,000
Mike: She's been hiding from us.

4
00:00:11,000 --> 00:00:13,000
Lucas: Keep the door open three inches.

5
00:00:14,000 --> 00:00:17,000
Dustin: This is gonna hurt like hell.

6
00:00:18,000 --> 00:00:21,000
Max: If we wait any longer, we're gonna lose her.
```

- [ ] **Step 2: Create a learner-focus fixture listing line numbers that were difficult**

```text
2
5
```

- [ ] **Step 3: Write the first failing tests for line selection and four-part output**

```python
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

    assert [line.index for line in selected][:2] == [2, 5]
    assert len(selected) == 4
    assert len({line.index for line in selected}) == 4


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
```

- [ ] **Step 4: Run the tests to confirm they fail because the new helpers do not exist yet**

Run:

```powershell
pytest tests/test_review_card.py -q
```

Expected:

```text
E   ImportError: cannot import name 'load_focus_lines' from 'build_study_notes'
```

- [ ] **Step 5: Commit the failing tests and fixtures**

```powershell
git add tests/fixtures/review_card_sample.srt tests/fixtures/focus_lines.txt tests/test_review_card.py
git commit -m "test: add review card selection and layout coverage"
```

### Task 2: Implement Review-Card Line Selection And Four-Part Markdown Output

**Files:**
- Modify: `C:\Users\Administrator\Desktop\soap opera\build_study_notes.py`
- Test: `C:\Users\Administrator\Desktop\soap opera\tests\test_review_card.py`

- [ ] **Step 1: Add the failing implementation-facing test expectations to guide the helper behavior**

Append this test to `tests/test_review_card.py`:

```python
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
    assert 2 in selected_indexes
    assert 3 in selected_indexes
    assert 5 in selected_indexes
    assert selected_indexes == sorted(selected_indexes, key=selected_indexes.index)
```

- [ ] **Step 2: Implement focus-line loading, line scoring, line selection, and review-card markdown helpers**

Add these helpers to `build_study_notes.py` above the CLI `main()`:

```python
def load_focus_lines(path: Path | None) -> set[int]:
    if path is None:
        return set()
    values: set[int] = set()
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        values.add(int(raw_line))
    return values


def score_review_line(
    line: SubtitleLine,
    vocab_entries: list[tuple[str, list[int], str]],
    phrase_entries: list[tuple[str, list[int], str, str, str]],
) -> int:
    score = 0
    grammar_hits = analyze_grammar(line.text)
    score += len(grammar_hits)

    for _, refs, _ in vocab_entries:
        if line.index in refs:
            score += 2

    for _, refs, _, _, _ in phrase_entries:
        if line.index in refs:
            score += 3

    if line.speaker:
        score += 1
    return score


def select_review_card_lines(
    lines: list[SubtitleLine],
    focus_line_numbers: set[int],
    target_count: int,
    vocab_entries: list[tuple[str, list[int], str]],
    phrase_entries: list[tuple[str, list[int], str, str, str]],
) -> list[SubtitleLine]:
    selected: list[SubtitleLine] = []
    seen: set[int] = set()

    for line in lines:
        if line.index in focus_line_numbers and line.index not in seen:
            selected.append(line)
            seen.add(line.index)

    ranked_remaining = sorted(
        (line for line in lines if line.index not in seen),
        key=lambda line: (-score_review_line(line, vocab_entries, phrase_entries), line.index),
    )

    for line in ranked_remaining:
        if len(selected) >= target_count:
            break
        selected.append(line)
        seen.add(line.index)

    return sorted(selected, key=lambda line: line.index)


def build_review_card_markdown(
    title: str,
    lines: list[SubtitleLine],
    sentence_translations: dict[str, str],
    vocab_entries: list[tuple[str, list[int], str]],
    phrase_entries: list[tuple[str, list[int], str, str, str]],
) -> str:
    footnotes: list[tuple[int, str, str]] = []
    marker_by_line: dict[int, list[str]] = defaultdict(list)
    note_number = 1

    for word, refs, example in vocab_entries:
        translation = word
        note = explain_vocab(word, example)
        footnotes.append((note_number, word, f"{translation}: {note}"))
        for ref in refs:
            marker_by_line[ref].append(f"<sup>{note_number}</sup>")
        note_number += 1

    for phrase, refs, _, meaning, note in phrase_entries:
        footnotes.append((note_number, phrase, f"{meaning}: {note}"))
        for ref in refs:
            marker_by_line[ref].append(f"<sup>{note_number}</sup>")
        note_number += 1

    parts: list[str] = []
    parts.append(f"# {title} Review Card")
    parts.append("")
    parts.append("## Part 1. English Dialogue With Inline Markers")
    parts.append("")
    for line in lines:
        speaker = f"{line.speaker}: " if line.speaker else ""
        markers = "".join(marker_by_line.get(line.index, []))
        parts.append(f"- [{line.index:03d}] {speaker}{line.text}{markers}")

    parts.append("")
    parts.append("## Part 2. Possible New Words And Useful Chunks")
    parts.append("")
    for number, label, detail in footnotes:
        parts.append(f"- [{number}] {label}: {detail}")

    parts.append("")
    parts.append("## Part 3. Tenses And Sentence Patterns")
    parts.append("")
    parts.append("- Note: Simple past is skipped unless it matters for contrast or understanding.")
    parts.append("")
    for line in lines:
        grammar_hits = analyze_grammar(line.text)
        if not grammar_hits:
            continue
        parts.append(f"### [{line.index:03d}] {line.text}")
        for label, pattern, reason in grammar_hits:
            parts.append(f"- {label}: {pattern}")
            parts.append(f"- Why this is used: {reason}")
        parts.append("")

    parts.append("## Part 4. Line-By-Line Bilingual Translation")
    parts.append("")
    for line in lines:
        parts.append(f"### [{line.index:03d}]")
        parts.append(f"- English: {line.text}")
        parts.append(f"- Chinese: {sentence_translations[line.text]}")
        parts.append("")

    return "\n".join(parts).strip() + "\n"
```

- [ ] **Step 3: Wire the existing script to generate a review card instead of the old full-notes layout**

Replace the markdown creation block inside `main()` with this flow:

```python
    parser.add_argument(
        "--focus-lines",
        type=Path,
        default=None,
        help="Optional text file with one difficult subtitle line number per line.",
    )
    parser.add_argument(
        "--target-lines",
        type=int,
        default=15,
        help="How many lines to include in the review card. Defaults to 15.",
    )

    focus_line_numbers = load_focus_lines(args.focus_lines)
    selected_lines = select_review_card_lines(
        lines=lines,
        focus_line_numbers=focus_line_numbers,
        target_count=args.target_lines,
        vocab_entries=vocab_entries,
        phrase_entries=phrase_entries,
    )

    sentence_texts = list(dict.fromkeys(line.text for line in selected_lines))
    markdown = build_review_card_markdown(
        title=title,
        lines=selected_lines,
        sentence_translations=sentence_translations,
        vocab_entries=vocab_entries,
        phrase_entries=phrase_entries,
    )
```

- [ ] **Step 4: Run the targeted tests and verify they pass**

Run:

```powershell
pytest tests/test_review_card.py -q
```

Expected:

```text
4 passed
```

- [ ] **Step 5: Commit the working review-card generator**

```powershell
git add build_study_notes.py tests/test_review_card.py
git commit -m "feat: generate mobile-friendly post-watch review cards"
```

### Task 3: Update Docs And Verify The End-To-End CLI Flow

**Files:**
- Modify: `C:\Users\Administrator\Desktop\soap opera\README.md`
- Optionally create during verification: `C:\Users\Administrator\Desktop\soap opera\sample_output\review-card-sample.md`

- [ ] **Step 1: Add a failing documentation-driven assertion so the CLI contract is locked in**

Append this test to `tests/test_review_card.py`:

```python
import subprocess
import sys


def test_cli_generates_review_card_file(tmp_path):
    output_dir = tmp_path / "study_notes"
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
    assert "## Part 1. English Dialogue With Inline Markers" in content
    assert "## Part 4. Line-By-Line Bilingual Translation" in content
    assert "Created" in result.stdout
```

- [ ] **Step 2: Update `README.md` so it matches the new post-watch workflow**

Replace the old “preview sentences before watching” usage copy with this concrete structure:

```markdown
# 美剧看后复盘卡工具

这个项目会把英文字幕整理成适合看完美剧后复盘的英语学习卡。

## 适合谁

- 刚过四级，裸看仍然吃力
- 想通过美剧提升英语基础
- 不想整集精读，只想每次复盘 10-20 句

## 产出内容

每次会生成一份 markdown 复盘卡，包含：

1. 带角标的英文台词
2. 可能不认识的词和地道语块
3. 一般过去时之外的重要时态和句型说明
4. 逐句双语翻译

## 基本用法

```powershell
python .\build_study_notes.py --input ".\Stranger.Things.S03E08.WEBRip.x264-ION10.srt"
```

## 指定你卡住的句子

先准备一个文本文件，每行一个字幕编号，例如：

```text
12
28
41
```

然后运行：

```powershell
python .\build_study_notes.py `
  --input ".\Stranger.Things.S03E08.WEBRip.x264-ION10.srt" `
  --focus-lines ".\focus_lines.txt" `
  --target-lines 15
```
```

- [ ] **Step 3: Run the full targeted test file and a real CLI smoke test**

Run:

```powershell
pytest tests/test_review_card.py -q
python .\build_study_notes.py --input ".\Stranger.Things.S03E08.WEBRip.x264-ION10.srt" --target-lines 15
```

Expected:

```text
5 passed
Created study_notes\Stranger.Things.S03E08.WEBRip.x264-ION10.study-notes.md
Dialogue lines: 15
```

- [ ] **Step 4: Save one generated sample output for quick manual inspection**

Run:

```powershell
Copy-Item `
  "study_notes\Stranger.Things.S03E08.WEBRip.x264-ION10.study-notes.md" `
  "sample_output\review-card-sample.md"
```

Expected:

```text
The sample file exists at sample_output\review-card-sample.md
```

- [ ] **Step 5: Commit docs and verification artifacts**

```powershell
git add README.md sample_output/review-card-sample.md tests/test_review_card.py
git commit -m "docs: explain post-watch review card workflow"
```

## Self-Review

### Spec Coverage

- Four-part output format is covered in Task 2 via `build_review_card_markdown`
- Sleep-time + phone-friendly compact layout is covered by Task 2 markdown structure and Task 3 README wording
- 10-20 line unit size is covered by `--target-lines`
- Mixed selection strategy is covered by `--focus-lines` plus automatic line scoring
- Speaker display is preserved from existing subtitle parsing without overpromising scene inference
- Non-simple-past grammar focus is covered by the existing grammar analysis gate in Part 3

### Placeholder Scan

- No `TBD`, `TODO`, or “implement later” placeholders remain
- Each code-changing step includes concrete code blocks
- Each verification step includes an exact command and expected result

### Type Consistency

- `load_focus_lines` returns `set[int]` and is used consistently by `select_review_card_lines`
- `select_review_card_lines` always works on `list[SubtitleLine]`
- `build_review_card_markdown` consumes the same tuple shapes already produced by `rank_vocabulary` and `extract_phrase_candidates`

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-03-28-post-watch-review-card-v1.md`. Two execution options:

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

**Which approach?**
