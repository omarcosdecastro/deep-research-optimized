# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Positive-only, directional inferences from bounded grammatical constructions."""
import re
import unicodedata

# Each construction binds the actor and the object explicitly. A symmetric
# similarity score cannot distinguish an acquisition from its inverse.
FORMS = {
    "found": (
        r"founded|co-founded|fundou|fundaram|cofundou|(?:é|foi) (?:o |a )?(?:co)?fundador[a]? d[aeo]|"
        r"(?:is|was) (?:the |a )?(?:co-?)?founder of",
        r"(?:was|is) (?:co-)?founded by|foi (?:co)?fundad[ao] (?:por|pel[ao])|"
        r"teve como fundador[a]?|tem como fundador[a]?",
    ),
    "acquire": (
        r"acquired|bought|purchased|adquiriu|comprou|concluiu a aquisição d[aeo]|"
        r"(?:has )?completed (?:its |the )?acquisition of",
        r"was (?:acquired|purchased|bought) by|foi (?:adquirid[ao]|comprad[ao]) (?:por|pel[ao])",
    ),
    "create": (
        r"created|criou|criaram|(?:is|was) the creator of|(?:é|foi) [oa] criador[a]? d[aeo]",
        r"was created by|foi criad[ao] (?:por|pel[ao])",
    ),
    "develop": (r"developed|desenvolveu|desenvolveram", r"was developed by|foi desenvolvid[ao] (?:por|pel[ao])"),
    "use": (
        r"uses|utilizes|makes use of|usa|utiliza|faz uso d[aeo]|emprega",
        r"is (?:used|utilized) by|é (?:usad[ao]|utilizad[ao]) (?:por|pel[ao])",
    ),
    "require": (
        r"requires|needs|depends on|requer|exige|precisa d[aeo]|depende d[aeo]|necessita d[aeo]",
        r"is (?:required by|necessary for|a prerequisite for|a dependency of)|"
        r"é (?:necessári[ao] para|exigid[ao] por|um pré-requisito para|uma dependência d[aeo])",
    ),
    "support": (
        r"supports|provides support for|offers support for|has support for|suporta|"
        r"(?:oferece|dá|tem) suporte (?:a|ao|à|para)|é compatível com",
        r"is supported by|é suportad[ao] (?:por|pel[ao])|"
        r"está entre (?:as|os) [\w-]+ (?:suportadas|suportados) (?:por|pel[ao])",
    ),
    "write": (
        r"wrote|authored|escreveu|(?:é|foi) [oa] autor[a]? d[aeo]|(?:is|was) the author of",
        r"was (?:written|authored) by|foi escrit[ao] (?:por|pel[ao])|é de autoria d[aeo]",
    ),
    "publish": (
        r"published|publicou",
        r"was published by|foi publicad[ao] (?:por|pel[ao])",
    ),
    "headquarters": (
        r"is headquartered in|has its headquarters in|tem sede em|está sediad[ao] em",
        r"is home to the headquarters of|abriga a sede d[aeo]",
    ),
    "fund": (
        r"financed|funded|financiou|provided funding for|deu financiamento (?:a|ao|à)",
        r"was (?:financed|funded) by|received funding from|foi financiad[ao] (?:por|pel[ao])|"
        r"recebeu financiamento d[aeo]",
    ),
    "include": (r"includes|contains|inclui|contém", r"is (?:included in|part of)|faz parte d[aeo]"),
}
PATTERNS = [(kind, reverse, re.compile(r" (?:%s) " % pattern, re.I))
            for kind, forms in FORMS.items() for reverse, pattern in enumerate(forms)]
RISK = re.compile(
    r"\b(?:não|nem|nunca|sem|somente|apenas|só|exceto|se|quando|mas|pode|poderia|teria|"
    r"deve|talvez|alega|planeja|pretende|segundo|supostamente|dependerá|antes|após|até|"
    r"not|never|neither|nor|unless|only|if|except|without|until|when|but|may|might|must|"
    r"could|should|can|would|will|allegedly|reportedly|plans|claims|denies|pending|"
    r"or|ou|rather than|instead of|em vez de|dependendo|depending|excluding|excepting|salvo|porém|embora|desde|although|however|no longer|no more|"
    r"proposed|expected|subject to|provided(?! funding for )|formerly|previously|before|after|since)\b|[?!;“”\u200b]",
    re.I)
SEP = re.compile(r",\s*(?:(?:and|e) )?| (?:and|e) ")
YEAR = r"(?:19|20)[0-9]{2}"


def term(value):
    value = re.sub(r"^(?:the|o|a|os|as|um|uma|an) ", "", value.strip(), flags=re.I)
    if (not re.fullmatch(r"[\w+#./-]+(?: [\w+#./-]+){0,11}", value)
            or re.search(r"\b(?:e|and|or|ou|que|that|which|no longer|as well as)\b", value, re.I)
            or value.casefold() in {"it", "this", "that", "ele", "ela", "isso", "they"}):
        return ""
    # Keep acronyms and version numbers distinguishable.
    return value


def unpack(text, evidence):
    text = " ".join(unicodedata.normalize("NFC", text).split()).removesuffix(".")
    if not evidence and re.search(r"\b(?:co-?found\w*|cofund\w*)\b", text, re.I):
        return set()
    if not text or len(text) > 1000 or RISK.search(text) or re.search(r"\.(?: |$)", text):
        return set()
    years = re.findall(rf"\b{YEAR}\b", text)
    if len(years) > 1:
        return set()
    year = years[0] if years else ""
    if year:
        text = re.sub(rf"^(?:In|Em) {year},? | (?:in|em) {year}$", "", text)
        text = re.sub(rf" (?:in|em) {year} (by|por) ", r" \1 ", text)
        if year in text:
            return set()
    if evidence:
        text = re.sub(r"^(?:Sim|Yes|Atualmente|Currently), ", "", text)
        text = re.sub(r"\s+\([A-Z]{2,8}\)(?= (?:supports|uses|oferece|usa|requires) )", "", text)
        text = re.sub(r" (?:currently|atualmente) (supports|uses|oferece|usa) ", r" \1 ", text)
        # Reduced passives in an appositive still bind the named subject.
        text = re.sub(r"^([\w-]+), (created|developed|founded|funded|written|published) by ([\w -]+), (?:is|has) [\w -]+$",
                      r"\1 was \2 by \3", text)
        text = re.sub(r"^([\w-]+), ((?:criad|desenvolvid|fundad|financiad|escrit|publicad)[oa]) por ([\w -]+), (?:é|tem) [\w -]+$",
                      r"\1 foi \2 por \3", text)
        # A possessive names the project, not the founder.
        text = re.sub(r"^(.+?)(?:'s|’s) (?:co-?)?founder (?:is|was) (.+)$", r"\2 founded \1", text)
        text = re.sub(r"^(?:O|A) (?:co)?fundador[a]? d[aeo] (.+?) (?:é|foi) (.+)$", r"\2 fundou \1", text)
        # Derive use from an implementation language in one direction only.
        text = re.sub(r" (?:is written in|é escrit[ao] em) ", " uses ", text)
        nominal = re.fullmatch(
            r"(?:The )?(acquisition|creation|founding) of (.+?) by (.+?) (?:took place|occurred)|"
            r"(?:A )?(aquisição|criação|fundação) d[aeo] (.+?) por (.+?) (?:ocorreu|aconteceu)", text, re.I)
        if nominal:
            action, obj, actor = nominal.groups()[:3] if nominal[1] else nominal.groups()[3:]
            verb = {"acquisition": "acquired", "aquisição": "adquiriu", "creation": "created",
                    "criação": "criou", "founding": "founded", "fundação": "fundou"}.get(action.lower())
            if not verb:
                return set()
            text = f"{actor} {verb} {obj}"
    matches = [(k, rev, m) for k, rev, pat in PATTERNS for m in pat.finditer(text)]
    # In "was acquired by", the inner active verb is not a second event.
    if len(matches) == 2:
        matches = [item for item in matches if not any(
            other[0] == item[0] and other[2].start() < item[2].start()
            and item[2].end() <= other[2].end() for other in matches)]
    if len(matches) != 1:
        return set()
    kind, rev, match = matches[0]
    left, right = text[:match.start()], text[match.end():]
    if rev:
        left, right = right, left
    actors, objects = [left], [right]
    if evidence:
        if kind in {"found", "create", "develop"}:
            actors = SEP.split(left) if re.search(r" (?:and|e) ", left) else [left]
            if len(actors) > 1 and not all(re.fullmatch(r"[A-ZÀ-Ý][\w-]*(?: [A-ZÀ-Ý][\w-]*)*", a) for a in actors):
                return set()
        if kind in {"support", "include", "use", "require"}:
            objects = alternatives(right, kind)
    if len(actors) * len(objects) > 32:
        return set()
    return {(a, kind, b, year) for a in map(term, actors) for b in map(term, objects)
            if a and b and a != b}


def alternatives(text, kind):
    """Project explicit named members, never invent a missing list member."""
    results = [text]
    if kind == "use":
        results.append(re.sub(r"^your ", "", text))
    if kind == "require":
        results.append(re.split(r" (?:such as|como) ", text, maxsplit=1)[0])
    if kind in {"support", "include"}:
        parts = re.split(r",? (?:including|such as|incluindo|como) |: ", text, maxsplit=1)
        head, examples = parts[0], parts[1] if len(parts) == 2 else ""
        members = SEP.split(examples or head)
        if all(re.fullmatch(r"[A-ZÀ-Ý0-9][\w+#./-]*(?: [A-ZÀ-Ý0-9][\w+#./-]*)*", m) for m in members):
            results.extend(members)
        if examples:
            results.append(head)
        if m := re.fullmatch(r"(?:two |three )?(?:primary )?([\w-]+) types: (.+)", text):
            results.extend(f"{part} {m[1]}" for part in SEP.split(m[2]))
        if m := re.fullmatch(r"(?:dois |três )?tipos (?:principais )?de ([\w-]+): (.+)", text):
            results.extend(f"{m[1]} {part}" for part in SEP.split(m[2]))
    return results


def paraphrase(statement, passage):
    wanted = unpack(statement, False)
    if len(wanted) != 1:
        return False
    actor, kind, target, year = wanted.pop()
    for a, predicate, b, observed_year in unpack(passage, True):
        if year != observed_year and (year or kind != "acquire"):
            continue
        if (actor, kind, target) == (a, predicate, b):
            return True
    return False
