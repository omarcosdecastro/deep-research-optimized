# Author: Marcos de Castro
# X/Twitter: @oMarcosdeCastro
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Bounded pt-BR/English statement review. No I/O, external model or truth score.

Canonical implementation in Deep Research. Standalone consumers bundle the
same file and test byte parity. Keep the accepted grammar deliberately narrow.
"""
from __future__ import annotations

import re
import unicodedata
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from paraphrase import paraphrase
    from technical_edge import technical_review
finally:
    sys.path.pop(0)
from typing import NamedTuple

MAX_STATEMENT = 1000
# Only verbs with an explicit active/past, passive and infinitive mapping.
# Object order matters. A reversed assertion may coexist with the original.
VERBS = {
    "found": ("fundou", "fundad", "fundar", "founded", "found"),
    "acquire": ("adquiriu", "adquirid", "adquirir", "acquired", "acquire"),
    "buy": ("comprou", "comprad", "comprar", "bought", "buy"),
    "sell": ("vendeu", "vendid", "vender", "sold", "sell"),
    "finance": ("financiou", "financiad", "financiar", "financed", "finance"),
    "approve": ("aprovou", "aprovad", "aprovar", "approved", "approve"),
    "reject": ("rejeitou", "rejeitad", "rejeitar", "rejected", "reject"),
    "hire": ("contratou", "contratad", "contratar", "hired", "hire"),
    "create": ("criou", "criad", "criar", "created", "create"),
    "visit": ("visitou", "visitad", "visitar", "visited", "visit"),
    "publish": ("publicou", "publicad", "publicar", "published", "publish"),
    "develop": ("desenvolveu", "desenvolvid", "desenvolver", "developed", "develop"),
}
FORMS = {}
for key, (pt, stem, infinitive, en, base) in VERBS.items():
    for form in (pt, en):
        FORMS[form] = (key, False, False, False)
    for form in ("não " + pt, "nunca " + pt, "did not " + base, "didn't " + base, "never " + en):
        FORMS[form] = (key, True, False, False)
    for form in ("pode ter " + stem + "o", "teria " + stem + "o", "poderia " + infinitive,
                 "may have " + en, "might have " + en, "could have " + en):
        FORMS[form] = (key, False, False, True)
    for negative in (False, True):
        for agent in ("por", "pelo", "pela"):
            for ending in ("a", "o"):
                form = ("não " if negative else "") + "foi " + stem + ending + " " + agent
                FORMS[form] = (key, negative, True, False)
        form = ("was not " if negative else "was ") + en + " by"
        FORMS[form] = (key, negative, True, False)

# Present and past are separate scopes. Directional technical relations
# are common in software audits. No inference about the reverse edge.
for key, pt, infinitive, en, base in (
    ("support", "suporta", "suportar", "supports", "support"),
    ("require", "requer", "requerer", "requires", "require"),
    ("use", "usa", "usar", "uses", "use"),
    ("own", "possui", "possuir", "owns", "own"),
    ("depend", "depende de", "depender de", "depends on", "depend on"),
):
    for form in (pt, en):
        FORMS[form] = (key, False, False, False)
    for form in ("não " + pt, "does not " + base, "doesn't " + base):
        FORMS[form] = (key, True, False, False)
    for form in ("may " + base, "might " + base, "pode " + infinitive):
        FORMS[form] = (key, False, False, True)

for form, predicate in (("suportam", "support"), ("support", "support"), ("utiliza", "use"), ("é compatível com", "support"),
                        ("oferece suporte a", "support"), ("exige", "require")):
    FORMS[form] = (predicate, False, False, False)
    FORMS["não " + form] = (predicate, True, False, False)

YEAR = re.compile(r" (?:em|in) ([12][0-9]{3})$")
TREND = re.compile(r"(.+?) ((?:não |nunca )?(?:subiu|aumentou|cresceu|caiu|diminuiu|recuou)|rose|increased|grew|fell|decreased|"
                   r"(?:did not|didn't) (?:rise|increase|fall|decrease))"
                   r"(?: (by|em|para|to))? ([0-9]+(?:[.,][0-9]+)?) ?(%|percent|por cento|pontos percentuais|percentage points)")
BLOCK = set("não nunca nem sem not never no neither nor without if se and or e ou but mas que that only apenas".split())
BREAK = re.compile(r"[!?。！？;]|(?<!\d)\.(?!\d)|\.(?=\s|$)")


class Fact(NamedTuple):
    subject: str
    predicate: str
    target: str
    negative: bool
    tentative: bool
    year: str
    value: str = ""


def clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).replace("’", "'").split())


# Preserve protocol versions, module names and case-sensitive identifiers.
IDENTIFIER = re.compile(r"[A-Za-z][\w-]*(?:[./][\w-]+)+|[a-z][\w]*_[\w]+")
NOUN = re.compile(r"(?:[A-Z][\w.-]* (?:permissions|volumes)|(?:permissões|volumes) do [A-Z][\w.-]*|"
                  r"(?:[\w-]+ ){0,3}(?:cryptography|encryption)|criptografia de chave (?:pública|privada)|"
                  r"(?:o módulo |the )?[\w.]+ module|(?:o )?módulo [\w.]+)", re.I)


def name(text: str) -> str:
    # Keep recognized names and short noun phrases separate from other clauses.
    words = text.split()
    if len(words) > 1 and words[0].casefold() in {"a", "o", "the", "um", "uma", "an"}:
        words = words[1:]
    noun = " ".join(words)
    if noun.casefold() in {"it", "this", "that", "he", "she", "they", "isso", "ele", "ela", "eles", "elas"}:
        return ""
    if re.fullmatch(r"(?:[Aa]s funções [a-zçãáéíóú]+ do [A-Z][\w ]+|[A-Z][\w ]+ [a-z]+ functions)", noun):
        return noun.removeprefix("As ").removeprefix("as ")
    if re.fullmatch(r"[A-Z][\w -]+ com [a-zçãó]+ no [A-Z][\w -]+", noun):
        return noun
    if noun in {"client", "server", "module", "cliente", "servidor", "módulo"}:
        return noun
    if IDENTIFIER.fullmatch(noun) or re.fullmatch(r"[a-z]+[0-9]+", noun):
        return noun
    if NOUN.fullmatch(noun) and not set(noun.casefold().split()) & BLOCK:
        return noun
    if not words or len(words) > 9:
        return ""
    # Keep qualified noun phrases intact. Never drop limiting terms or
    # conflate a product variant with its parent.
    if (len(words) >= 2 and not set(noun.casefold().split()) & (BLOCK - {"sem"})
            and re.fullmatch(r"[\w./ -]+", noun)
            and not re.search(r"\b(?:uses?|usa|utiliza|suporta|supports?|requires?|requer|is|are|was|were|foi|é|may|can|pode|only|exceto|except|só)\b", noun, re.I)
            and not re.search(r"\b(?:não|not|never|without|unless|if|quando|when|provided|caso|desde|até|until|in|em|por|by|for|para|with|com)\b", noun, re.I)
            and not re.search(r"\b(?:and|e)\b", noun)):
        return noun
    if not words[0][0].isupper():
        return ""
    version = ""
    if len(words) > 1 and re.fullmatch(r"v?[0-9]+(?:\.[0-9]+){0,3}", words[-1]):
        version = " " + words.pop()
    if any(w.casefold() in BLOCK or not re.fullmatch(r"[\w'-]+", w)
           or not (w[0].isupper() or w in {"da", "de", "do", "of", "dos", "das"})
           for w in words):
        return ""
    return " ".join(words) + version


def decimal_key(value: str) -> str:
    whole, _, fraction = value.replace(",", ".").partition(".")
    return (whole.lstrip("0") or "0") + "." + fraction.rstrip("0")


def _core(text: str) -> str:
    """Reduce only affirmative framing and tightly delimited supplementary clauses."""
    text = re.sub(r"^(?:Yes|Sim|For example|Por exemplo|Atualmente|Currently|Além disso|In addition), ", "", text)
    # Negative quantifiers remain negative. Strip only an explicit consequence.
    text = re.sub(r" (não (?:usa|utiliza)) qualquer ([^,]+), assim, .+$", r" \1 \2", text)
    if re.search(r"\b(?:temporarily|temporariamente|exclusivo|optional|opcionalmente|allegedly|supostamente|"
                 r"unless|except|if|provided|without|but|exceto|salvo|caso|se|sem|mas|"
                 r"restricted|limited|exclusively|desde que|exclusivamente|restrito|só|only|never|not|"
                 r"no longer|apenas|somente|não|nunca|however|porém|until|até|when|quando|instead|rather)\b",
                 text, re.I):
        return text
    text = re.sub(r"^Já no dia [0-9]{1,2} de [a-zç]+, ", "", text)
    text = re.sub(r"^In [A-Z][a-z]+ ([12][0-9]{3}), (.+)$", r"\2 in \1", text)
    text = re.sub(r"\b(?:currently|now|sempre|always) (supports|uses|requires|usa|utiliza) ", r"\1 ", text)
    text = re.sub(r"^([A-Z][\w ]+) é independente de [a-z]+ e oferece suporte a ([^,]+), incluindo .+$",
                  r"\1 suporta \2", text)
    if re.search(r" (?:acquired|adquiriu|comprou|bought) ", text):
        text = re.sub(r" por (?:aproximadamente )?(?:US\$ |R\$ )?[0-9].*$", "", text)
        text = re.sub(r", (?:a|an) [a-z -]{1,60}( in [12][0-9]{3})?$", r"\1", text)
    if re.search(r" (?:uses|usa|utiliza) ", text):
        text = re.sub(r" with [\w-]+ certificates$", "", text)
        text = re.sub(r" (?:and includes|e inclui|para consultas|para [a-zçãéí]+[aie]r|to [a-z]+) .+$", "", text)
        text = re.sub(r" \([A-Z][A-Za-z -]{1,89}(?:, um tipo de [\w ]+)?\)$", "", text)
        text = re.sub(r" \([A-Z][^()]{1,90}\) (?:logic(?: .*)?|para .+|to .+)$", "", text)
        text = re.sub(r"^(\w+) (?:suporta|supports) [a-zãç]+ (?:e usa|and uses) ([a-z]+_\w+); .+$", r"\1 uses \2", text)
        text = re.sub(r"(?:, que exige | - which requires ).+$", "", text)
        text = re.sub(r" (?:para (?:armazenamento|proteger)|for (?:database|storage)|to secure) .+$", "", text)
    return text


def parse_fact(text: str, *, evidence: bool = False) -> Fact | None:
    text = clean(text)
    if len(text) > MAX_STATEMENT:
        return None
    text = text.removesuffix(".")
    if evidence:
        text = _core(text)
        text = re.sub(r" em relação ao ano anterior$", "", text)
        text = re.sub(r" \(from the ([0-9]{4}) annual level to the ([0-9]{4}) annual level\), the same as previously estimated$", "", text)
    text = re.sub(r"^(?:Em|In) ([12][0-9]{3}),? (.+)$", r"\2 in \1", text)
    year = YEAR.search(text)
    when = year[1] if year else ""
    if year:
        text = text[:year.start()]
    if match := TREND.fullmatch(text):
        metric, verb, mode, value, unit = match.groups()
        if (not re.fullmatch(r"[\w -]{1,100}", metric)
                or set(metric.casefold().split()) & BLOCK):
            return None
        action = verb.split()[-1]
        negative = action != verb
        direction = "up" if action in {"subiu", "aumentou", "cresceu", "grew", "rose", "increased", "rise", "increase"} else "down"
        basis = "level" if mode in {"para", "to"} else "change"
        unit = "%" if unit in {"%", "percent", "por cento"} else "pp"
        # Do not guess whether a comma or period indicates a thousands group.
        if re.search(r"[.,][0-9]{3}$", value):
            return None
        return Fact(metric.casefold(), direction, basis + unit, negative, False, when,
                    decimal_key(value))
    words = text.split()
    if len(words) > 20:
        return None
    for i in range(1, len(words)):
        for j in range(min(i + 4, len(words) - 1), i, -1):
            form = FORMS.get(" ".join(words[i:j]))
            if not form:
                continue
            pred, negative, passive, tentative = form
            left, right = name(" ".join(words[:i])), name(" ".join(words[j:]))
            if pred == "require" and not right:
                target = " ".join(words[j:])
                bound = re.fullmatch(r"(.+ [0-9]+(?:\.[0-9]+){1,3}) (?:or newer|ou mais recente)", target)
                if bound and name(bound[1]):
                    right = name(bound[1]) + "+"
            if left and right and left != right:
                if passive:
                    left, right = right, left
                return Fact(left, pred, right, negative, tentative, when)
    return None


def list_member(claim: Fact, text: str) -> Fact | None:
    """Project one explicit member of a positive enumeration onto its own relation."""
    text = clean(text).removesuffix(".")
    if re.search(r"\b(?:only|not|never|não|nunca|exceto|except|if|se|unless|without|apenas|somente)\b", text, re.I):
        return None
    match = re.fullmatch(r"(.+?) (?:foi fundad[ao](?: em ([12][0-9]{3}))? por|was founded by) (.+)", text)
    if match:
        target, year, members = match.groups()
        members = re.split(r", (?:que eram |antigos |who were )", members)[0]
        subject, predicate, target, year = claim.subject, "found", name(target), year or ""
        candidate = subject
    else:
        match = re.fullmatch(r"(?:Atualmente, )?(.+?) (?:currently support|oferecem suporte a|supports|é compatível com|oferece suporte a) (.+)", text)
        if not match:
            return None
        subject, members = match.groups()
        subject, predicate, target, year = name(subject), "support", claim.target, ""
        candidate = target
    if not subject or not target or subject == target:
        return None
    if predicate == "support":
        options = re.fullmatch(r"(.{1,80} (?:via|over) )([A-Z0-9/]+(?:, [A-Z0-9/]+)* (?:or|ou) [A-Z0-9/]+)", members)
        if options:
            choices = re.split(r", | or | ou ", options[2])
            if candidate in [options[1] + value for value in choices]:
                return Fact(subject, predicate, target, False, False, year)
            return None
    items = re.split(r", (?:and )?| e | and ", members)
    if len(items) < 2 or not all(name(item) for item in items):
        return None
    if candidate in [name(item) for item in items]:
        return Fact(subject, predicate, target, False, False, year)
    return None


def _direct(statement: str, passage: str) -> tuple[str, str]:
    # Bind any parenthetical identifiers in the assertion before reducing
    # explanatory clauses. Dropping a replacement acronym changes the claim.
    if "(" in statement and clean(statement) != clean(passage):
        return "UNVERIFIED", "check_parenthetical"
    claim, cited = parse_fact(statement), parse_fact(passage, evidence=True)
    if claim and not cited and len(passage) <= MAX_STATEMENT:
        cited = list_member(claim, passage)
    if not claim or not cited:
        return technical_review(statement, passage)
    if claim.target != cited.target and claim.predicate == cited.predicate == "support":
        cited = list_member(claim, passage) or cited
    if (claim.subject, claim.target) != (cited.subject, cited.target):
        if claim.predicate in {"support", "use"} and technical_review(statement, passage)[0] == "SUPPORTED":
            return "SUPPORTED", "technical_edge"
        if (claim.subject, claim.target) == (cited.target, cited.subject) and claim.predicate == cited.predicate:
            return "UNSUPPORTED", "reversed_roles"
        if claim.subject == cited.subject and claim.value and cited.value:
            return "UNVERIFIED", "measurement_basis"
        return "UNSUPPORTED", "different_endpoints"
    if claim.year != cited.year and not (not claim.year and cited.year and claim.predicate in {"acquire", "buy"} and not cited.negative and not claim.negative):
        return "UNVERIFIED", "time_scope"
    if claim.predicate != cited.predicate and not (claim.value and cited.value):
        return "UNSUPPORTED", "different_predicate"
    if claim.value and (claim.negative or cited.negative):
        if (claim.predicate, claim.value) != (cited.predicate, cited.value):
            return "UNVERIFIED", "negated_measurement"
    if (claim.tentative or cited.tentative) and claim.negative != cited.negative:
        return "UNVERIFIED", "modal_scope"
    if claim.negative != cited.negative:
        return "CONTRADICTED", "negation"
    if cited.tentative and not claim.tentative:
        return "PARTIAL", "weaker_evidence"
    if claim.predicate != cited.predicate:
        return "CONTRADICTED", "opposite_trend"
    if claim.value != cited.value:
        return "CONTRADICTED", "different_value"
    return "SUPPORTED", "aligned"


def compare(statement: str, passage: str) -> tuple[str, str]:
    verdict, reason = _direct(statement, passage)
    if reason in {"outside_grammar", "different_endpoints", "different_predicate"} and paraphrase(statement, passage):
        return "SUPPORTED", "paraphrase"
    return verdict, reason


def assess(statement: str, quote: str, source: str, *, pending: bool = False) -> dict[str, str]:
    """Assess one quote at its unique location. Fail closed on clipped evidence."""
    def result(verdict, reason):
        return {"verdict": verdict, "reason": reason}

    if not statement.strip() or len(statement) > MAX_STATEMENT:
        return result("UNVERIFIED", "statement_required")
    if len(quote) > MAX_STATEMENT:
        return result("UNVERIFIED", "passage_too_long")
    start = source.find(quote)
    if start < 0 or not quote.strip():
        return result("UNVERIFIED", "missing_quote")
    if source.find(quote, start + 1) >= 0:
        return result("UNVERIFIED", "ambiguous_location")
    end = start + len(quote)
    # An exact excerpt can omit a negation, date, condition or attribution.
    before = source[max(0, start - 256):start]
    after = source[end:end + 256]
    left = BREAK.split(before)[-1].strip()
    right = "" if quote.endswith((".", "!", "?")) else BREAK.split(after)[0].strip()
    if (left or right or after.lstrip().startswith(("?", "？", ";"))
            or (start >= 256 and not before.strip())
            or (len(source) - end >= 256 and not after.strip())):
        return result("UNVERIFIED", "clipped_context")
    if quote.endswith(".") and after and not after[0].isspace():
        return result("UNVERIFIED", "clipped_context")
    verdict, reason = compare(statement, quote)
    if verdict in ("SUPPORTED", "CONTRADICTED") or (pending and reason == "outside_grammar"):
        following = clean(after.lstrip(". "))
        if re.match(r"(?i)(?:but|however|except|unless|correction|retracted|mas|porém|contudo|"
                    r"exceto|salvo|correção|errata|retratação|isso é falso|this is false|somente|"
                    r"apenas|ressalva|only|caveat|limited to|limitad[oa] a|"
                    r"(?:this|that|the) (?:claim|result|statement) (?:is|was) (?:false|retracted|withdrawn)|"
                    r"(?:a|essa|esta) (?:afirmação|alegação) (?:é|foi) (?:falsa|retirada))\b", following):
            return result("UNVERIFIED", "nearby_caveat")
        # Avoid approving one side of a nearby explicit correction.
        for sentence in (BREAK.split(before)[-2:-1] + BREAK.split(following)[:1]):
            if compare(quote, sentence)[0] == "CONTRADICTED":
                return result("UNVERIFIED", "nearby_conflict")
    return result(verdict, reason)
