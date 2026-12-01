# Grounded or not

This checker compares a support answer with a policy document. It returns a verdict for each answer sentence, shows the matching policy sentence when there is one, and lists policy sentences the answer appears to omit. Use Python 3.10 or newer. The checker runs locally with the standard library and makes no network calls.

## Run it

```sh
python checker.py --demo
python checker.py examples/reference.txt examples/01-supported.txt
```

The demo checks every answer file in `examples/` against the same `reference.txt` and prints a table of claims, verdicts, and evidence. For your own text, pass two UTF-8 files in policy, answer order. That command also prints the possible omissions. In Python, call `check(reference, answer)` with two strings.

## Run the tests

```sh
python -m unittest
```

## How verdicts work

The checker splits both texts into sentences. It lowercases the words, drops common stopwords, strips a few common suffixes, and counts each distinct content word once. For each claim, it divides the number of shared words by the number of claim words and uses the reference sentence with the highest overlap. On a tie, it prefers supported evidence, then partial evidence, then contradicted evidence. Remaining ties follow document order.

| Verdict | Rule |
| --- | --- |
| `supported` | At least 85% overlap, all recognized amounts in the claim appear in the evidence, and the negation cues agree. |
| `partial` | At least 45% overlap, with too little overlap or numeric or negation agreement for a stronger verdict. |
| `not_supported` | Less than 45% overlap with every reference sentence, or no reference sentences. |
| `contradicted` | At least 85% overlap, with opposite negation cues or one distinct value on each side for the same unit and those values differ. |

The numeric check recognizes digits followed by seconds, minutes, hours, days, weeks, months, years, `%`, or `percent`. The negation check looks for cues such as “not,” “never,” and “without,” including common contractions. To find possible omissions, the checker runs the comparison in reverse and lists each reference sentence that gets no `supported` match.

I chose the cutoffs by hand to tolerate a few added words in an otherwise close match and reserve `partial` for claims with some shared wording. I checked them against the examples and unit tests. They still need validation on real support answers.

## Where it gets things wrong

- Synonyms can hide a valid match. The policy says refunds go to the original payment method. The example “Reimbursements use the same means of payment” conveys the same rule, but the checker returns `not_supported`. A test records this known false negative.
- A claim can drop a condition and still score `supported`. “Items can be returned within 30 days” matches “Unopened items can be returned within 30 days” because the score only counts the claim’s own words. The tests do not cover this case yet.
- Matching words can hide changes to meaning. The checker ignores word order, treats negation as a sentence-wide cue, and can miss a condition or confuse which action it applies to.
- The amount check does not interpret ranges, number words, or equivalent units such as `1 week` and `7 days`. Claims that need evidence from multiple policy sentences can also get missed.
- The omissions list covers the entire policy. Without the customer’s question, it can flag policy facts the answer had no reason to mention.

## How I checked it

I ran `python -m unittest`, ran `python checker.py --demo` over all seven example answer files, and ran the two-file CLI from a fresh local clone.

I also tried four hand-written probes. A negated claim scored `contradicted`, a compound claim joined by “and” scored `partial`, and an empty answer returned no claims and listed all three policy facts as possible omissions. The probes exposed the dropped-condition weakness. The checker marked the broader return claim `supported`.

## How it was built

I built this with Codex. Its first plan used exact sentence matching and would only pass its own examples. I pushed back and asked for word overlap with light stemming, number and negation checks, and an omissions list.

## One thing I would change

I’d build a labeled set of claims from several policies before changing the matching rules. I’d include valid paraphrases and near-miss changes to conditions, then measure how often the checker misses each kind. That would show whether the first improvement should be better word matching or better handling of conditions.
