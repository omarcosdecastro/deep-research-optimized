# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Conservative fallback for technical statements outside the named-entity grammar."""
import re
import unicodedata


def technical_edge(text: str) -> tuple[str, str, bool, list[str]] | None:
    """Extract one asserted software edge. Preserve order, polarity and qualifiers."""
    text = " ".join(unicodedata.normalize("NFC", text).split()).removesuffix(".")
    if re.search(r"[?!;]|\b(?:may|might|could|should|unless|if|only|except|without|provided|"
                 r"pode|poderia|talvez|exceto|salvo|se|só|somente|apenas|mas|but|until|até|"
                 r"never|nunca|não só|when|quando|desde que|rather|instead|no longer)\b", text, re.I):
        return None
    text = re.sub(r"^(?:Yes|Sim|Atualmente|Currently), ", "", text)
    match = re.fullmatch(r"([\w ./-]{1,95}?) (?:currently )?(?:(não|does not) )?"
                         r"(usa|utiliza|uses?|requires?|requer|supports?|suporta|oferece suporte a|é compatível com) (.+)", text)
    if not match:
        return None
    subject, neg, verb, obj = match.groups()
    if re.search(r"\b(?:and|or|e|ou|not|não|that|que|it|isso|this|no|nem|nunca)\b", subject, re.I):
        return None
    subject = re.sub(r"^(?:[OA]|The) ", "", subject)
    if not subject or subject.casefold() in {"it", "this", "he", "she", "ele", "ela"}:
        return None
    predicate = "use" if verb in ("usa", "utiliza", "uses", "use") else "support"
    if verb in {"require", "requires", "requer"}:
        predicate = "require"
    obj = obj.split(", portanto ", 1)[0]
    if re.search(r"\b(?:não|not|no|nem|neither|nor|uses?|supports?|usa|utiliza|suporta)\b", obj, re.I):
        return None
    options = [obj]
    if not neg and predicate == "use":
        # Keep direct objects intact, excluding explicit purpose adjuncts.
        primary = re.split(r" (?:para [a-zçãéí]+[aie]r|to [a-z]+) ", obj, maxsplit=1)[0]
        options.append(primary)
    if not neg and predicate == "support":
        main = re.split(r", (?:including|incluindo) ", obj, maxsplit=1)[0]
        options.append(main)
        if re.fullmatch(r"[\w.-]+(?:, [\w.-]+)*(?:,? (?:and|e) [\w.-]+)", obj):
            options.extend(re.split(r",? (?:and|e) |, ", obj))
    return subject, predicate, bool(neg), options


def technical_review(statement: str, passage: str) -> tuple[str, str]:
    expected, observed = technical_edge(statement), technical_edge(passage)
    if expected and observed and expected[:2] == observed[:2]:
        wanted = expected[3][0]
        if wanted in observed[3]:
            if expected[2] != observed[2]:
                return "CONTRADICTED", "negation"
            return "SUPPORTED", "technical_edge"
    return "UNVERIFIED", "outside_grammar"
