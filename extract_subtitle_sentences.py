import argparse
import html
import re
from pathlib import Path


TIMESTAMP_RE = re.compile(
    r"^\s*\d{2}:\d{2}:\d{2}(?:[.,]\d{3})?\s*-->\s*\d{2}:\d{2}:\d{2}(?:[.,]\d{3})?"
)
SRT_INDEX_RE = re.compile(r"^\d+$")
VTT_HEADER_RE = re.compile(r"^(WEBVTT|NOTE|STYLE|REGION)\b", re.IGNORECASE)
ASS_TAG_RE = re.compile(r"\{[^}]*\}")
HTML_TAG_RE = re.compile(r"<[^>]+>")
BRACKET_NOTE_RE = re.compile(r"[\[(][^\])]{0,40}[\])]")
MUSIC_RE = re.compile(r"[♪♫]+")
SPEAKER_RE = re.compile(r"^(?:[A-Z][A-Z '\-]{1,25}|[A-Z][a-z]+):\s+")
WHITESPACE_RE = re.compile(r"\s+")
COMPLETED_SENTENCE_RE = re.compile(r"(.+?[.!?]+(?:[\"')\]]+)?)\s+")


def clean_text(text: str) -> str:
    text = html.unescape(text)
    text = text.replace("\\N", " ").replace("\\n", " ")
    text = ASS_TAG_RE.sub(" ", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = BRACKET_NOTE_RE.sub(" ", text)
    text = MUSIC_RE.sub(" ", text)
    text = SPEAKER_RE.sub("", text.strip())
    text = text.replace("...", "…")
    text = WHITESPACE_RE.sub(" ", text).strip(" -\u200b")
    return text


def parse_srt(content: str) -> list[str]:
    cues: list[str] = []
    for block in re.split(r"\r?\n\r?\n+", content.strip()):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if lines and SRT_INDEX_RE.match(lines[0]):
            lines = lines[1:]
        if lines and TIMESTAMP_RE.match(lines[0]):
            lines = lines[1:]
        text = clean_text(" ".join(lines))
        if text:
            cues.append(text)
    return cues


def parse_vtt(content: str) -> list[str]:
    cues: list[str] = []
    for block in re.split(r"\r?\n\r?\n+", content.strip()):
        lines = [line.strip("\ufeff ").rstrip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        if VTT_HEADER_RE.match(lines[0]):
            continue
        if "-->" in lines[0]:
            lines = lines[1:]
        elif len(lines) > 1 and "-->" in lines[1]:
            lines = lines[2:]
        text = clean_text(" ".join(lines))
        if text:
            cues.append(text)
    return cues


def parse_ass(content: str) -> list[str]:
    cues: list[str] = []
    for line in content.splitlines():
        if not line.startswith("Dialogue:"):
            continue
        parts = line.split(",", 9)
        if len(parts) < 10:
            continue
        text = clean_text(parts[9])
        if text:
            cues.append(text)
    return cues


def load_cues(path: Path) -> list[str]:
    content = path.read_text(encoding="utf-8-sig")
    suffix = path.suffix.lower()
    if suffix == ".srt":
        return parse_srt(content)
    if suffix == ".vtt":
        return parse_vtt(content)
    if suffix in {".ass", ".ssa"}:
        return parse_ass(content)
    raise ValueError(f"Unsupported subtitle format: {path.suffix}")


def cues_to_sentences(cues: list[str], min_words: int) -> list[str]:
    sentences: list[str] = []
    buffer = ""

    for cue in cues:
        if buffer:
            joiner = "" if buffer.endswith((" ", "-", "—")) else " "
            buffer = f"{buffer}{joiner}{cue}".strip()
        else:
            buffer = cue

        while True:
            match = COMPLETED_SENTENCE_RE.match(buffer + " ")
            if not match:
                break
            sentence = finalize_sentence(match.group(1))
            if should_keep(sentence, min_words):
                sentences.append(sentence)
            buffer = buffer[match.end():].strip()

    leftover = finalize_sentence(buffer)
    if should_keep(leftover, min_words):
        sentences.append(leftover)

    deduped: list[str] = []
    for sentence in sentences:
        if not deduped or deduped[-1] != sentence:
            deduped.append(sentence)
    return deduped


def finalize_sentence(text: str) -> str:
    text = text.replace("…", "...")
    text = WHITESPACE_RE.sub(" ", text).strip(" -")
    return text


def should_keep(text: str, min_words: int) -> bool:
    if not text:
        return False
    if not re.search(r"[A-Za-z]", text):
        return False
    words = re.findall(r"[A-Za-z0-9']+", text)
    return len(words) >= min_words


def output_name(path: Path) -> str:
    return f"{path.stem}.sentences.txt"


def process_file(path: Path, output_dir: Path, min_words: int) -> tuple[Path, int]:
    cues = load_cues(path)
    sentences = cues_to_sentences(cues, min_words=min_words)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / output_name(path)
    target.write_text(
        "\n".join(f"{index}. {sentence}" for index, sentence in enumerate(sentences, start=1)),
        encoding="utf-8",
    )
    return target, len(sentences)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract readable English sentence lists from subtitle files."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("subtitles"),
        help="Subtitle file or folder. Defaults to ./subtitles",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output"),
        help="Output folder. Defaults to ./output",
    )
    parser.add_argument(
        "--min-words",
        type=int,
        default=2,
        help="Skip fragments shorter than this many words. Defaults to 2.",
    )
    args = parser.parse_args()

    source = args.input
    if not source.exists():
        raise SystemExit(f"Input path not found: {source}")

    if source.is_file():
        files = [source]
    else:
        files = sorted(
            file
            for file in source.iterdir()
            if file.suffix.lower() in {".srt", ".vtt", ".ass", ".ssa"}
        )

    if not files:
        raise SystemExit("No subtitle files found. Put .srt/.vtt/.ass files into the input folder.")

    for file in files:
        target, count = process_file(file, args.output, args.min_words)
        print(f"{file.name} -> {target} ({count} sentences)")


if __name__ == "__main__":
    main()
