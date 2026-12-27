"""Words, sentences and numbers.

The tokenizer and the coverage rule are ported from vault-bookmarks, the one place in this
family where an answer was already checked against the passage it cited
(`app/src/main/java/dev/vaultbookmarks/app/search/Tokenize.kt` and `ask/Grounding.kt`).
Same stop list, same light stemmer, same 0.5 floor, so a sentence this module calls
supported is one that app would call supported too.

Nothing here uses a model, a key or the network.
"""
from __future__ import annotations

import re

STOP = set("""
a an the and or but if of to in on for with without is are was were be been being it its this
that these those as at by from into than then so such not no do does did can could should would
will shall may might must about what when where which who whom whose how why i you he she we
they my your his her our their me him us them there here just also more most some any all one
two get got make made use used using like really very much many s t say says said according
note notes clip clips thing things stuff
""".split())

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
CITATION = re.compile(r"\[(\d{1,2})]")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
PROPER = re.compile(r"\b[A-Z][a-zA-Z0-9]{2,}\b")


def stem(word: str) -> str:
    if len(word) <= 4:
        return word
    if word.endswith("ies") and len(word) > 5:
        return word[:-3] + "y"
    if word.endswith("ing") and len(word) > 5:
        return word[:-3]
    if word.endswith("ed") and len(word) > 5:
        return word[:-2]
    if word.endswith("es") and len(word) > 5:
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 4:
        return word[:-1]
    return word


def terms(text: str) -> list[str]:
    out: list[str] = []
    word = ""
    for ch in text:
        if ch.isalnum():
            word += ch.lower()
        elif word:
            if len(word) >= 2 and word not in STOP:
                out.append(stem(word))
            word = ""
    if word and len(word) >= 2 and word not in STOP:
        out.append(stem(word))
    return out


def term_set(text: str) -> set[str]:
    return set(terms(text))


def sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text or "").strip()
    if not flat:
        return []
    return [s.strip() for s in SENTENCE_SPLIT.split(flat) if s.strip()]


def numbers(text: str) -> list[str]:
    return [n.replace(",", "") for n in NUMBER.findall(text or "")]


def citations(text: str) -> list[int]:
    return [int(n) for n in CITATION.findall(text or "")]


def coverage(sentence: str, passage: str) -> float:
    """How much of a sentence's meaning is in the passage, 0 to 1.

    The citation marker is not part of the claim, so its digits are stripped first, which
    is what Grounding.kt does before it counts.
    """
    claim = terms(CITATION.sub(" ", sentence))
    if not claim:
        return 0.0
    source = term_set(passage)
    return sum(1 for t in claim if t in source) / len(claim)


def supported(sentence: str, passage: str, floor: float = 0.5) -> bool:
    """A sentence is supported when most of its meaning words are in the passage and every
    number in it appears there too."""
    claim_only = CITATION.sub(" ", sentence)
    if not terms(claim_only):
        return False
    if coverage(sentence, passage) < floor:
        return False
    passage_text = passage.replace(",", "")
    return all(n in passage_text for n in numbers(claim_only))


WORD_NUMBERS = ("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                "eleven", "twelve", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
                "eighty", "ninety", "hundred", "thousand", "million", "billion")

# The counts a word number names, for comparing a fact written as a word with the same fact
# written as a digit. Hundred and above are left out: on their own they are not a count.
WORD_NUMBER_VALUE = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


def word_numbers(text: str) -> list[str]:
    """Numbers written as words, which `numbers` cannot see because it looks for digits.

    "one" is left out: it is an article as often as a count, so anchoring on it would put a
    fact in a case that every answer containing "one page" would pass.
    """
    words = re.findall(r"[a-z]+", (text or "").lower())
    return [w for w in words if w in WORD_NUMBERS]


def anchors(expected: str, observed: str) -> list[str]:
    """The facts that make an answer right, taken from the right answer.

    Numbers and proper nouns that the wrong answer does not already contain. Deliberately
    narrow: a derived anchor is a suggestion, printed when the case is created so a person
    can delete one that is only phrasing.
    """
    # A citation marker is a reference, not a fact. "…before the money moves. [1]" would
    # otherwise anchor on "1", and every case built from a cited answer would require the answer
    # to keep the citation's ordinal, so it could fail because the agent renumbered its sources.
    expected = CITATION.sub(" ", expected or "")
    observed = CITATION.sub(" ", observed or "")
    out: list[str] = []
    seen_obs = observed or ""
    for n in numbers(expected):
        if n not in numbers(seen_obs) and n not in out:
            out.append(n)
    # a count written as a word is a fact too: a policy that says "two stages" is anchored by
    # "two", and without this a case about a count has nothing to check
    seen_words = word_numbers(seen_obs)
    for w in word_numbers(expected):
        if w not in seen_words and w not in out:
            out.append(w)
    for w in PROPER.findall(expected or ""):
        if w.lower() in STOP or w.lower() in seen_obs.lower():
            continue
        if w not in out:
            out.append(w)
    # the words the right answer has and the wrong one does not: by construction the
    # difference that made it wrong, minus the ones too short to be a fact
    for t in sorted(term_set(expected or "") - term_set(seen_obs), key=lambda t: (-len(t), t)):
        if len(t) >= 5 and t not in out:
            out.append(t)
    return out[:6]


def overlap(expected: str, candidate: str) -> tuple[float, list[str]]:
    """How much of the right answer's vocabulary the candidate has, and what is missing."""
    want = terms(expected)
    if not want:
        return 0.0, []
    have = term_set(candidate or "")
    missing = [t for t in dict.fromkeys(want) if t not in have]
    return (len(want) - len(missing)) / len(want), missing
