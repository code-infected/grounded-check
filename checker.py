"""Check answer sentences against a policy document using word overlap."""

import argparse
import re
import textwrap
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


SUPPORTED_THRESHOLD = 0.85
PARTIAL_THRESHOLD = 0.45
STOPWORDS = frozenset(
    "a an and are as at be been being by can could did do does for from had "
    "has have i in is it its may of on or our should that the their them they "
    "this to us was we were will with would you your".split()
)
NEGATION_WORDS = frozenset({"cannot", "never", "no", "not", "without"})
DURATION_UNITS = ("second", "minute", "hour", "day", "week", "month", "year")
AMOUNT = re.compile(
    r"(?<![\w.,])([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)\s*(percent|"
    + "|".join(unit + "s?" for unit in DURATION_UNITS)
    + r")(?![a-z])"
)


@dataclass(frozen=True)
class ClaimResult:
    claim: str
    verdict: str
    evidence: str | None


@dataclass(frozen=True)
class CheckResult:
    claims: tuple[ClaimResult, ...]
    omitted_facts: tuple[str, ...]


@dataclass(frozen=True)
class Sentence:
    text: str
    words: frozenset[str]
    amounts: dict[str, set[Decimal]]
    negated: bool


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    for suffix in ("ing", "ed"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            stem = word[:-len(suffix)]
            if stem[-1] == stem[-2] and stem[-1] in "bgmnprt":
                return stem[:-1]
            return stem
    return word


def _sentences(text: str) -> list[Sentence]:
    sentences = []
    for part in re.split(r"(?<=[.!?])\s+|\n[ \t]*\n", text.strip()):
        if not part:
            continue
        normalized = part.lower().replace("’", "'")
        normalized = re.sub(r"\b(?:can't|won't|shan't)\b", "not", normalized)
        normalized = re.sub(r"n't\b", " not", normalized)
        normalized = re.sub(r"(?<=[0-9])\s*%", " percent", normalized)
        raw_words = re.findall(r"[a-z]+(?:'[a-z]+)?", normalized)
        words = frozenset(
            _stem(word)
            for word in raw_words
            if word not in NEGATION_WORDS and word not in STOPWORDS
        )
        negated = any(word in NEGATION_WORDS for word in raw_words)
        amounts = {}
        for value, unit in AMOUNT.findall(normalized):
            amounts.setdefault(unit.rstrip("s"), set()).add(Decimal(value.replace(",", "")))
        sentences.append(Sentence(" ".join(part.split()), words, amounts, negated))
    return sentences


def _best_match(claim: Sentence, candidates: list[Sentence]) -> ClaimResult:
    best = ClaimResult(claim.text, "not_supported", None)
    best_rank = (0.0, 0)
    for candidate in candidates:
        shared_words = claim.words & candidate.words
        score = len(shared_words) / len(claim.words) if claim.words else 0.0
        if score < PARTIAL_THRESHOLD:
            continue

        amounts_supported = all(
            values.issubset(candidate.amounts.get(unit, ()))
            for unit, values in claim.amounts.items()
        )
        amount_conflict = any(
            len(values) == len(candidate_values) == 1 and values.isdisjoint(candidate_values)
            for unit, values in claim.amounts.items()
            if (candidate_values := candidate.amounts.get(unit))
        )
        negation_conflict = claim.negated != candidate.negated
        strongly_matched = score >= SUPPORTED_THRESHOLD
        if strongly_matched and (amount_conflict or negation_conflict):
            verdict, priority = "contradicted", 1
        elif strongly_matched and amounts_supported and not negation_conflict:
            verdict, priority = "supported", 3
        else:
            verdict, priority = "partial", 2

        # On equal word overlap, prefer consistent evidence to conflicting evidence.
        rank = (score, priority)
        if rank > best_rank:
            best = ClaimResult(claim.text, verdict, candidate.text)
            best_rank = rank
    return best


def check(reference: str, answer: str) -> CheckResult:
    """Return per-claim verdicts and reference facts the answer appears to omit."""
    facts = _sentences(reference)
    claims = _sentences(answer)
    return CheckResult(
        claims=tuple(_best_match(claim, facts) for claim in claims),
        omitted_facts=tuple(
            fact.text for fact in facts if _best_match(fact, claims).verdict != "supported"
        ),
    )


def _print_claims(claims: tuple[ClaimResult, ...]) -> None:
    print(f"{'Claim':48} | {'Verdict':13} | Evidence")
    print(f"{'-' * 48}-+-{'-' * 13}-+-{'-' * 48}")
    for result in claims:
        cells = (
            textwrap.wrap(result.claim, width=48),
            [result.verdict],
            textwrap.wrap(result.evidence or "-", width=48),
        )
        for row in range(max(map(len, cells))):
            claim, verdict, evidence = (cell[row] if row < len(cell) else "" for cell in cells)
            print(f"{claim:48} | {verdict:13} | {evidence}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", nargs="?", type=Path, help="UTF-8 policy text file")
    parser.add_argument("answer", nargs="?", type=Path, help="UTF-8 answer text file")
    parser.add_argument("--demo", action="store_true", help="check all bundled example answers")
    args = parser.parse_args()

    try:
        if args.demo:
            if args.reference or args.answer:
                parser.error("--demo takes no reference or answer paths")
            examples = Path(__file__).resolve().parent / "examples"
            reference_path = examples / "reference.txt"
            reference = reference_path.read_text(encoding="utf-8")
            claims = tuple(
                claim
                for path in sorted(examples.glob("*.txt"))
                if path != reference_path
                for claim in check(reference, path.read_text(encoding="utf-8")).claims
            )
            _print_claims(claims)
            return

        if args.reference is None or args.answer is None:
            parser.error("provide both a reference file and an answer file, or use --demo")
        result = check(
            args.reference.read_text(encoding="utf-8"), args.answer.read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError) as error:
        parser.error(str(error))

    _print_claims(result.claims)
    print("\nReference facts the answer appears to omit")
    for fact in result.omitted_facts:
        print(f"- {fact}")
    if not result.omitted_facts:
        print("None detected.")


if __name__ == "__main__":
    main()
