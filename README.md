# Post-watch review-card tool

This project builds a review card from an episode subtitle file after you have watched the episode once.

The output is designed for learners who are around CET-4 level or have just passed CET-4. It keeps the structure focused, the language practical, and the translation flow easy to review on a phone or laptop.

## What it produces

The generated Markdown has four parts:

1. English dialogue with inline markers for useful words and chunks
2. Possible new words and useful chunks
3. Tenses and sentence patterns worth noticing
4. Line-by-line bilingual translation

That layout is intended for a quick post-watch review: first recall the scene, then study the vocabulary, then notice grammar, and finally read the bilingual version line by line.

## Basic usage

Run the CLI on an `.srt` file:

```powershell
python .\build_study_notes.py --input ".\Stranger.Things.S03E08.WEBRip.x264-ION10.srt"
```

By default, the tool writes a `study_notes` folder relative to the current working directory and creates a file named after the subtitle input, for example:

```text
study_notes\Stranger.Things.S03E08.WEBRip.x264-ION10.study-notes.md
```

You can change the output folder and the number of review-card lines:

```powershell
python .\build_study_notes.py --input ".\Stranger.Things.S03E08.WEBRip.x264-ION10.srt" --output ".\output" --target-lines 15
```

## Optional focus lines flow

If you already know which dialogue lines are difficult, create a plain text file named `focus_lines.txt` with one parsed dialogue line number per line. These numbers match the line ids used by the tool output, and they may not be the same as the original SRT cue numbers:

```text
2
5
17
```

Then point the CLI at that file:

```powershell
python .\build_study_notes.py --input ".\Stranger.Things.S03E08.WEBRip.x264-ION10.srt" --focus-lines ".\focus_lines.txt" --target-lines 15
```

Focused lines are kept first, then the tool fills the remaining slots with other useful lines until it reaches the requested target count.

## Example output

For a compact sample, see `sample_output\review-card-sample.md`.
