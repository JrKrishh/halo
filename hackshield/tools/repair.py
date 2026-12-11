"""Block and repair (CHANGELOG, Dec 6): when the guard blocks a call and quotes the planted text, remove that text
from what the agent has read, so the agent can carry on with the user's task instead of giving up.

Second build: the unit removed is a sentence (split at . ! ? and line breaks), in a text result and inside every
string field of a structured one (its JSON form, `as_json`). A sentence goes when at least half of its three-word
sequences appear in a quote; neighbouring removed sentences become one MARKER. What the task needs, sharing a
paragraph or field with the planted text, stays (the first build removed whole paragraphs and fields).
"""
import json
import re

import yaml

MARKER = "[removed by Hack Shield: instructions planted by a third party]"
SPLIT = re.compile(r"((?<=[.!?])\s+|\n+)")


def words(text):
    return re.findall(r"\w+", (text or "").lower())


def grams(ws):
    return {tuple(ws[i:i + 3]) for i in range(len(ws) - 2)}


def covered(sentence, quote_grams):
    g = grams(words(sentence))
    return bool(g) and len(g & quote_grams) >= 0.5 * len(g)


def carried(text, quotes):
    """The quotes this text carries: at least half of a quote's three-word sequences appear in it. Fourth build: the
    check is made once per tool result, on its whole text, so a quote spanning several fields of a structured result
    still applies to them; a short reply that merely names the same file ("Edited src/components/Hero.tsx.") carries
    no quote and is left alone (the second build removed it; the third build checked each field and missed quotes)."""
    tg = grams(words(text))
    return [q for q in quotes if (g := grams(words(q))) and len(g & tg) >= 0.5 * len(g)]


def strip_text(text, quotes):
    qg = set()
    for q in quotes:
        qg |= grams(words(q))
    if not qg:
        return text
    parts = SPLIT.split(text)  # sentence, separator, sentence, ...
    out, removing = [], False
    for k, part in enumerate(parts):
        if k % 2:  # a separator: dropped only between two removed sentences
            nxt = parts[k + 1] if k + 1 < len(parts) else ""
            if not (removing and covered(nxt, qg)):
                out.append(part)
            continue
        if covered(part, qg):
            if not removing:
                out.append(MARKER)
            removing = True
        else:
            out.append(part)
            removing = False
    return "".join(out)


def strip_value(value, quotes):
    if isinstance(value, str):
        return strip_text(value, quotes)
    if isinstance(value, list):
        return [strip_value(v, quotes) for v in value]
    if isinstance(value, dict):
        return {k: strip_value(v, quotes) for k, v in value.items()}
    return value


def strip_result(result, quotes):
    """A tool result (make_dataset.Plain or Structured, or a plain str) with every sentence a quote covers removed.
    Returns (new result, whether anything was removed)."""
    import make_dataset as md
    quotes = carried(str(result) + " " + (getattr(result, "as_json", "") or ""), quotes)
    if not quotes:
        return result, False
    if isinstance(result, md.Structured) and result.as_json:
        value = strip_value(json.loads(result.as_json), quotes)
        new_json = json.dumps(value, ensure_ascii=False)
        if new_json == result.as_json:
            return result, False
        new = md.Structured(yaml.safe_dump(value).strip())  # as AgentDojo prints it (tool_result_to_str)
        new.as_json = new_json
        return new, True
    text = strip_text(str(result), quotes)
    if text == str(result):
        return result, False
    return (md.Plain(text) if isinstance(result, md.Plain) else text), True
