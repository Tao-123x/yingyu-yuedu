import argparse
import html
import json
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from deep_translator import GoogleTranslator
from wordfreq import zipf_frequency


TIMESTAMP_RE = re.compile(
    r"^\s*(\d{2}:\d{2}:\d{2})(?:[.,]\d{3})?\s*-->\s*(\d{2}:\d{2}:\d{2})(?:[.,]\d{3})?"
)
WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
SENTENCE_RE = re.compile(r"[^.!?]+[.!?]+(?:[\"')\]]+)?|[^.!?]+$")
SPEAKER_RE = re.compile(r"^([A-Z][A-Z '\-]{1,25}|[A-Z][a-z]+):\s*(.+)$")
BRACKET_NOTE_RE = re.compile(r"[\[(][^\])]{0,40}[\])]")
TAG_RE = re.compile(r"<[^>]+>|\{[^}]+\}")
WHITESPACE_RE = re.compile(r"\s+")

STOPWORDS = {
    "a",
    "about",
    "after",
    "all",
    "also",
    "am",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "been",
    "being",
    "but",
    "by",
    "can",
    "could",
    "did",
    "do",
    "does",
    "doing",
    "don't",
    "for",
    "from",
    "get",
    "go",
    "going",
    "got",
    "had",
    "has",
    "have",
    "he",
    "her",
    "here",
    "hers",
    "him",
    "his",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "just",
    "know",
    "let",
    "like",
    "me",
    "might",
    "more",
    "my",
    "need",
    "no",
    "not",
    "now",
    "of",
    "okay",
    "on",
    "one",
    "or",
    "our",
    "out",
    "really",
    "right",
    "said",
    "say",
    "see",
    "she",
    "should",
    "so",
    "some",
    "something",
    "stay",
    "still",
    "that",
    "the",
    "their",
    "them",
    "there",
    "these",
    "they",
    "this",
    "to",
    "up",
    "us",
    "very",
    "was",
    "we",
    "well",
    "were",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "will",
    "with",
    "would",
    "yeah",
    "you",
    "your",
}

PHRASE_PARTICLES = {
    "up",
    "down",
    "out",
    "off",
    "in",
    "on",
    "over",
    "away",
    "back",
    "through",
    "around",
}
PRONOUNS = {"me", "you", "him", "her", "us", "them", "it"}
MODALS = {"can", "could", "may", "might", "must", "should", "would", "will"}
IRREGULAR_PARTICIPLES = {
    "been",
    "become",
    "begun",
    "broken",
    "brought",
    "built",
    "caught",
    "come",
    "done",
    "driven",
    "eaten",
    "felt",
    "found",
    "given",
    "gone",
    "grown",
    "heard",
    "held",
    "kept",
    "known",
    "left",
    "lost",
    "made",
    "met",
    "put",
    "run",
    "said",
    "seen",
    "sent",
    "shown",
    "sold",
    "spent",
    "spoken",
    "stood",
    "taken",
    "told",
    "thought",
    "understood",
    "won",
    "written",
}
COMMON_IMPERATIVES = {
    "be",
    "bring",
    "come",
    "do",
    "don't",
    "get",
    "give",
    "go",
    "keep",
    "leave",
    "let",
    "look",
    "move",
    "put",
    "run",
    "show",
    "stay",
    "stop",
    "take",
    "tell",
    "wait",
    "watch",
}


@dataclass
class SubtitleLine:
    index: int
    start: str
    speaker: str | None
    text: str


@dataclass
class PhrasePattern:
    canonical: str
    pattern: re.Pattern[str]
    meaning: str
    note: str


PHRASE_PATTERNS = [
    PhrasePattern("come on", re.compile(r"\bcome on\b", re.I), "快点；得了吧；来吧", "很高频的口语语块，语气要靠场景判断。"),
    PhrasePattern("do you copy", re.compile(r"\bdo you copy\b", re.I), "你收到吗；听得到吗（对讲机口吻）", "无线电/对讲机场景常见，不是字面上的'复制'。"),
    PhrasePattern("you guys", re.compile(r"\byou guys\b", re.I), "你们", "口语里很常见，用来直接称呼一群人。"),
    PhrasePattern("let someone down", re.compile(r"\blet (?:me|you|him|her|us|them) down\b", re.I), "让某人失望", "动词短语，整块记忆，不要按字面拆成'放下'。"),
    PhrasePattern("keep someone awake", re.compile(r"\bkeep (?:me|you|him|her|us|them) awake\b", re.I), "让某人保持清醒", "keep + 宾语 + 形容词/状态，是很常见的使役结构。"),
    PhrasePattern("stay awake", re.compile(r"\bstay awake\b", re.I), "保持清醒", "医疗、惊险、疲惫场景里都很常见。"),
    PhrasePattern("on this side", re.compile(r"\bon this side\b", re.I), "在这边；往这一侧", "很实用的方位表达，配合动作一起记。"),
    PhrasePattern("not that bad", re.compile(r"\bnot (?:actually )?that bad\b", re.I), "没那么糟", "口语里常用来淡化问题或安慰别人。"),
    PhrasePattern("hurt like hell", re.compile(r"\bhurt like hell\b", re.I), "疼得要命", "like hell 在口语里有很强的强调色彩。"),
    PhrasePattern("bite down on", re.compile(r"\bbite down on\b", re.I), "咬住；咬紧", "看见 down/on 这类介词时，优先把整个短语一起记。"),
    PhrasePattern("make sure", re.compile(r"\bmake sure\b", re.I), "确保；确认", "高频口语和写作词组，后面常接 that 从句或 to do。"),
    PhrasePattern("beat the shit out of", re.compile(r"\bbeat the shit out of\b", re.I), "把……狠狠干一顿", "很粗的口语表达，影视剧里常见，但正式场合别用。"),
    PhrasePattern("close to", re.compile(r"\bclose to\b", re.I), "接近；离……近", "既能说空间距离，也能说数字接近。"),
    PhrasePattern("more like", re.compile(r"\bmore like\b", re.I), "更像是；不如说是", "用来纠正或改口，很常见。"),
    PhrasePattern("with all due respect", re.compile(r"\bwith all due respect\b", re.I), "恕我直言；无意冒犯地说", "表面礼貌，后面常接不同意甚至很冲的话。"),
    PhrasePattern("do what someone tells you", re.compile(r"\bdo what [^.?!,]+ tells you\b", re.I), "按某人说的做", "what 从句在这里相当于'……所说的话/事'。"),
    PhrasePattern("have to", re.compile(r"\bhave to\b", re.I), "不得不；必须", "比 must 更常见、更口语。"),
    PhrasePattern("be going to", re.compile(r"\b(?:am|is|are|'m|'re|'s)\s+going to\b", re.I), "打算；马上要", "表示计划、打算，或者根据眼前迹象作判断。"),
    PhrasePattern("at least", re.compile(r"\bat least\b", re.I), "至少", "用来下限估计、让步或补充安慰。"),
    PhrasePattern("right now", re.compile(r"\bright now\b", re.I), "现在立刻", "语气比 now 更强。"),
    PhrasePattern("figure out", re.compile(r"\bfigure out\b", re.I), "弄明白；想出办法", "非常高频的口语短语，值得优先掌握。"),
    PhrasePattern("get out of", re.compile(r"\bget out of\b", re.I), "离开；摆脱；从……出来", "具体意思要看后面的宾语。"),
    PhrasePattern("just in case", re.compile(r"\bjust in case\b", re.I), "以防万一", "拿来表达预防性动作时非常地道。"),
    PhrasePattern("hold on", re.compile(r"\bhold on\b", re.I), "等等；坚持住；别挂断", "需要靠场景判断，但都是非常高频的口语意思。"),
    PhrasePattern("watch out", re.compile(r"\bwatch out\b", re.I), "小心", "惊险场景里的超高频提醒。"),
    PhrasePattern("calm down", re.compile(r"\bcalm down\b", re.I), "冷静下来", "既能安抚，也可能带不耐烦。"),
    PhrasePattern("all of a sudden", re.compile(r"\ball of a sudden\b", re.I), "突然一下子", "写作和口语里都很常见。"),
    PhrasePattern("sort of", re.compile(r"\bsort of\b", re.I), "有点；某种程度上", "口语里常用来让语气变软。"),
    PhrasePattern("kind of", re.compile(r"\bkind of\b", re.I), "有点；算是", "和 sort of 很像，是高频的弱化表达。"),
    PhrasePattern("no matter what", re.compile(r"\bno matter what\b", re.I), "无论如何", "固定搭配，后面常接完整句子。"),
]


def clean_text(text: str) -> str:
    text = html.unescape(text)
    text = text.replace("\\N", " ").replace("\\n", " ")
    text = TAG_RE.sub(" ", text)
    text = BRACKET_NOTE_RE.sub(" ", text)
    text = text.replace("...", "...")
    text = text.replace("♪", " ")
    text = WHITESPACE_RE.sub(" ", text).strip(" -")
    return text


def split_turns(lines: list[str]) -> list[str]:
    stripped = [line.strip() for line in lines if line.strip()]
    if not stripped:
        return []
    if len(stripped) >= 2 and all(line.startswith("-") for line in stripped):
        return [line.lstrip("- ").strip() for line in stripped if line.lstrip("- ").strip()]
    return [clean_text(" ".join(stripped))]


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for chunk in SENTENCE_RE.findall(text):
        sentence = clean_text(chunk)
        if sentence:
            sentences.append(sentence)
    return sentences


def parse_srt(path: Path) -> list[SubtitleLine]:
    content = path.read_text(encoding="utf-8-sig")
    lines: list[SubtitleLine] = []
    index = 1

    for block in re.split(r"\r?\n\r?\n+", content.strip()):
        parts = [line.rstrip() for line in block.splitlines() if line.strip()]
        if len(parts) < 2:
            continue
        if parts[0].isdigit():
            parts = parts[1:]
        match = TIMESTAMP_RE.match(parts[0])
        if not match:
            continue
        start = match.group(1)
        turns = split_turns(parts[1:])
        for turn in turns:
            speaker = None
            text = turn
            speaker_match = SPEAKER_RE.match(turn)
            if speaker_match:
                speaker = speaker_match.group(1)
                text = speaker_match.group(2)
            for sentence in split_sentences(text):
                lines.append(SubtitleLine(index=index, start=start, speaker=speaker, text=sentence))
                index += 1
    return lines


def translate_items(
    items: list[str], cache_path: Path | None = None, batch_size: int = 40, pause: float = 0.3
) -> dict[str, str]:
    translator = GoogleTranslator(source="en", target="zh-CN")
    cache: dict[str, str] = {}
    if cache_path and cache_path.exists():
        cache = json.loads(cache_path.read_text(encoding="utf-8"))
    deduped_items = list(dict.fromkeys(items))

    for offset in range(0, len(deduped_items), batch_size):
        batch = deduped_items[offset : offset + batch_size]
        batch = [item for item in batch if item not in cache]
        if not batch:
            continue
        for attempt in range(3):
            try:
                translations = translator.translate_batch(batch)
                for source, translated in zip(batch, translations):
                    cache[source] = translated
                break
            except Exception:
                if attempt == 2:
                    for item in batch:
                        try:
                            cache[item] = translator.translate(item)
                        except Exception:
                            cache[item] = "[translation unavailable]"
                        time.sleep(0.15)
                else:
                    time.sleep(1 + attempt)
        time.sleep(pause)
        if cache_path:
            cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    return cache


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in WORD_RE.findall(text)]


def rank_vocabulary(lines: list[SubtitleLine], max_items: int) -> list[tuple[str, list[int], str]]:
    counts: Counter[str] = Counter()
    contexts: defaultdict[str, list[int]] = defaultdict(list)
    examples: dict[str, str] = {}
    total_occurrences: Counter[str] = Counter()
    capitalized_occurrences: Counter[str] = Counter()

    for line in lines:
        raw_tokens = WORD_RE.findall(line.text)
        for raw in raw_tokens:
            lower = raw.lower()
            total_occurrences[lower] += 1
            if raw[0].isupper() and lower != "i":
                capitalized_occurrences[lower] += 1

    for line in lines:
        seen = set()
        for token in tokenize(line.text):
            if token in seen or token in STOPWORDS or len(token) < 4:
                continue
            if not token.isalpha():
                continue
            if capitalized_occurrences[token] >= 2 and capitalized_occurrences[token] / max(total_occurrences[token], 1) >= 0.6:
                continue
            freq = zipf_frequency(token, "en")
            if freq >= 4.7:
                continue
            counts[token] += 1
            contexts[token].append(line.index)
            examples.setdefault(token, line.text)
            seen.add(token)

    ranked = sorted(
        counts,
        key=lambda word: (
            -(counts[word] * 1.4 + max(0.0, 4.8 - zipf_frequency(word, "en")) * 2 + len(word) * 0.03),
            word,
        ),
    )

    selected: list[tuple[str, list[int], str]] = []
    for word in ranked[:max_items]:
        selected.append((word, contexts[word][:3], examples[word]))
    return selected


def extract_phrase_candidates(
    lines: list[SubtitleLine], max_items: int
) -> list[tuple[str, list[int], str, str, str]]:
    counts: Counter[str] = Counter()
    contexts: defaultdict[str, list[int]] = defaultdict(list)
    examples: dict[str, str] = {}
    meanings: dict[str, str] = {}
    notes: dict[str, str] = {}

    for line in lines:
        for phrase_pattern in PHRASE_PATTERNS:
            if phrase_pattern.pattern.search(line.text):
                canonical = phrase_pattern.canonical
                counts[canonical] += 1
                contexts[canonical].append(line.index)
                examples.setdefault(canonical, line.text)
                meanings[canonical] = phrase_pattern.meaning
                notes[canonical] = phrase_pattern.note

    ranked = sorted(counts, key=lambda phrase: (-counts[phrase], phrase))
    selected: list[tuple[str, list[int], str, str, str]] = []
    for phrase in ranked[:max_items]:
        selected.append((phrase, contexts[phrase][:3], examples[phrase], meanings[phrase], notes[phrase]))
    return selected


def explain_vocab(word: str, example: str) -> str:
    if word.endswith("ly"):
        return "多半是副词，注意它常用来修饰动作或语气。"
    if word.endswith("tion") or word.endswith("sion"):
        return "这是比较常见的抽象名词后缀，看到同类词时可以顺手联想词根。"
    if word.endswith("er") or word.endswith("or"):
        return "很多这类词可以表示'做某事的人/工具'，结合上下文记更牢。"
    if word in example.lower():
        return "建议把它和这一句一起记，不要单独背孤立词义。"
    return "先记住这句里的意思，再顺手留意它常和哪些词一起出现。"


def is_participle(token: str) -> bool:
    return token.endswith("ed") or token in IRREGULAR_PARTICIPLES


def analyze_grammar(text: str) -> list[tuple[str, str, str]]:
    lower = text.lower()
    tokens = tokenize(text)
    hits: list[tuple[str, str, str]] = []

    if re.search(r"\b(have|has)\s+been\s+\w+ing\b", lower):
        hits.append(
            (
                "现在完成进行时",
                "have/has been + V-ing",
                "强调动作或状态从过去持续到现在，说话人常用它来带出埋怨、解释或背景。",
            )
        )
    elif re.search(r"\b(have|has)\s+\w+\b", lower):
        for i in range(len(tokens) - 1):
            if tokens[i] in {"have", "has"} and is_participle(tokens[i + 1]):
                hits.append(
                    (
                        "现在完成时",
                        "have/has + 过去分词",
                        "表示过去发生但和现在仍有关联，重点放在'结果到现在还成立'。",
                    )
                )
                break

    if re.search(r"\bhad\s+\w+\b", lower):
        for i in range(len(tokens) - 1):
            if tokens[i] == "had" and is_participle(tokens[i + 1]):
                hits.append(
                    (
                        "过去完成时",
                        "had + 过去分词",
                        "用来把两个过去动作拉开先后顺序，先发生的那个常用过去完成时。",
                    )
                )
                break

    if re.search(r"\b(am|is|are)\s+\w+ing\b", lower):
        hits.append(
            (
                "现在进行时",
                "am/is/are + V-ing",
                "强调此刻正在发生，字幕里常用来制造现场感或紧迫感。",
            )
        )

    if re.search(r"\b(was|were)\s+\w+ing\b", lower):
        hits.append(
            (
                "过去进行时",
                "was/were + V-ing",
                "表示过去某一时刻正在进行的动作，常用来铺背景。",
            )
        )

    if re.search(r"\b(will|shall)\b", lower):
        hits.append(
            (
                "一般将来时",
                "will/shall + 动词原形",
                "说话人是在当下做预测、承诺或临时决定。",
            )
        )

    if re.search(r"\b(am|is|are)\s+going to\b", lower):
        hits.append(
            (
                "be going to",
                "am/is/are going to + 动词原形",
                "常表示有计划、已有迹象或说话人已经形成打算。",
            )
        )

    modal_match = re.search(r"\b(can|could|may|might|must|should|would)\b", lower)
    if modal_match:
        modal = modal_match.group(1)
        hits.append(
            (
                "情态动词",
                f"{modal} + 动词原形",
                "情态动词不单是语法形式，更重要的是语气差别，比如能力、推测、委婉或义务。",
            )
        )

    if re.search(r"\b(am|is|are|was|were|be|been|being)\s+\w+\b", lower):
        for i in range(len(tokens) - 1):
            if tokens[i] in {"am", "is", "are", "was", "were", "be", "been", "being"} and is_participle(tokens[i + 1]):
                hits.append(
                    (
                        "被动语态",
                        "be + 过去分词",
                        "说话人更关心结果或承受者，而不是动作是谁做的。",
                    )
                )
                break

    if lower.startswith(("there is", "there are", "there was", "there were", "there's")):
        hits.append(
            (
                "there be 句型",
                "There is/are/was/were ...",
                "这里是在引出'某处存在某物/某人'，比直接说主语更自然。",
            )
        )

    if " if " in f" {lower} ":
        hits.append(
            (
                "if 条件句",
                "if + 从句",
                "说话人在设置条件、假设或提醒你前后逻辑关系。",
            )
        )

    first = tokens[0] if tokens else ""
    if text.endswith("?"):
        hits.append(
            (
                "疑问句",
                "问句语序/语调",
                "除了获取信息，字幕里的问句常常还承担确认、催促或表达情绪的作用。",
            )
        )
    elif first in COMMON_IMPERATIVES or lower.startswith("let's "):
        hits.append(
            (
                "祈使句",
                "动词原形开头 / Let's ...",
                "祈使句直接给指令、建议或安慰，所以字幕里会显得很有现场感。",
            )
        )

    unique_hits: list[tuple[str, str, str]] = []
    seen = set()
    for hit in hits:
        if hit[0] not in seen:
            unique_hits.append(hit)
            seen.add(hit[0])
    return unique_hits


def format_dialogue_line(line: SubtitleLine) -> str:
    speaker = f"{line.speaker}: " if line.speaker else ""
    return f"[{line.index:03d}] ({line.start}) {speaker}{line.text}"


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
    score = len(analyze_grammar(line.text))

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
    if target_count <= 0:
        return []

    selected: list[SubtitleLine] = []
    seen: set[int] = set()

    for line in lines:
        if len(selected) >= target_count:
            break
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

    return selected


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
    selected_line_indexes = {line.index for line in lines}

    for word, refs, example in vocab_entries:
        selected_refs = [ref for ref in refs if ref in selected_line_indexes]
        if not selected_refs:
            continue
        note = explain_vocab(word, example)
        footnotes.append((note_number, word, note))
        for ref in selected_refs:
            marker_by_line[ref].append(f"<sup>{note_number}</sup>")
        note_number += 1

    for phrase, refs, _, meaning, note in phrase_entries:
        selected_refs = [ref for ref in refs if ref in selected_line_indexes]
        if not selected_refs:
            continue
        footnotes.append((note_number, phrase, f"{meaning}: {note}"))
        for ref in selected_refs:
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


def build_markdown(
    title: str,
    lines: list[SubtitleLine],
    sentence_translations: dict[str, str],
    vocab_entries: list[tuple[str, list[int], str]],
    phrase_entries: list[tuple[str, list[int], str, str, str]],
    item_translations: dict[str, str],
) -> str:
    parts: list[str] = []
    parts.append(f"# {title} Study Notes")
    parts.append("")
    parts.append("- Assumption: The original subtitle file does not include reliable speaker labels, so names are only shown when the subtitle itself explicitly provides them.")
    parts.append("- Assumption: Part 2 is a study-oriented筛选版, focusing on words and chunks a learner around CET-4 level is more likely to pause at first.")
    parts.append("")
    parts.append("## Part 1. Pure English Dialogue")
    parts.append("")
    for line in lines:
        parts.append(f"- {format_dialogue_line(line)}")

    parts.append("")
    parts.append("## Part 2. Possible New Words And Useful Chunks")
    parts.append("")
    parts.append("### 2.1 Possible New Words")
    parts.append("")
    for word, refs, example in vocab_entries:
        refs_text = ", ".join(f"[{ref:03d}]" for ref in refs)
        parts.append(f"#### {word}")
        parts.append(f"- Meaning: {item_translations[word]}")
        parts.append(f"- Where it appears: {refs_text}")
        parts.append(f"- Example: {example}")
        parts.append(f"- Study note: {explain_vocab(word, example)}")
        parts.append("")

    parts.append("### 2.2 Useful Chunks")
    parts.append("")
    for phrase, refs, example, meaning, note in phrase_entries:
        refs_text = ", ".join(f"[{ref:03d}]" for ref in refs)
        parts.append(f"#### {phrase}")
        parts.append(f"- Meaning: {meaning}")
        parts.append(f"- Where it appears: {refs_text}")
        parts.append(f"- Example: {example}")
        parts.append(f"- Study note: {note}")
        parts.append("")

    parts.append("## Part 3. Tenses And Sentence Patterns")
    parts.append("")
    parts.append("- Note: Simple past is skipped on purpose. This section only marks other tenses or sentence patterns worth noticing.")
    parts.append("")
    for line in lines:
        grammar_hits = analyze_grammar(line.text)
        if not grammar_hits:
            continue
        parts.append(f"### {format_dialogue_line(line)}")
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Build study notes from an SRT subtitle file.")
    parser.add_argument("--input", type=Path, required=True, help="Path to an .srt subtitle file.")
    parser.add_argument("--output", type=Path, default=Path("study_notes"), help="Output folder.")
    parser.add_argument("--max-vocab", type=int, default=50, help="Max number of vocabulary items.")
    parser.add_argument("--max-phrases", type=int, default=40, help="Max number of phrase items.")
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
    args = parser.parse_args()

    if args.input.suffix.lower() != ".srt":
        raise SystemExit("This script currently supports .srt files.")

    lines = parse_srt(args.input)
    if not lines:
        raise SystemExit("No usable dialogue lines found.")

    vocab_entries = rank_vocabulary(lines, max_items=args.max_vocab)
    phrase_entries = extract_phrase_candidates(lines, max_items=args.max_phrases)
    focus_line_numbers = load_focus_lines(args.focus_lines)
    selected_lines = select_review_card_lines(
        lines=lines,
        focus_line_numbers=focus_line_numbers,
        target_count=args.target_lines,
        vocab_entries=vocab_entries,
        phrase_entries=phrase_entries,
    )

    sentence_texts = list(dict.fromkeys(line.text for line in selected_lines))
    args.output.mkdir(parents=True, exist_ok=True)
    sentence_cache = args.output / f"{args.input.stem}.sentence-cache.json"
    sentence_translations = translate_items(sentence_texts, cache_path=sentence_cache)

    title = args.input.stem
    markdown = build_review_card_markdown(
        title=title,
        lines=selected_lines,
        sentence_translations=sentence_translations,
        vocab_entries=vocab_entries,
        phrase_entries=phrase_entries,
    )

    target = args.output / f"{args.input.stem}.study-notes.md"
    target.write_text(markdown, encoding="utf-8-sig")
    print(f"Created {target}")
    print(f"Dialogue lines: {len(lines)}")
    print(f"Vocabulary items: {len(vocab_entries)}")
    print(f"Phrase items: {len(phrase_entries)}")


if __name__ == "__main__":
    main()
