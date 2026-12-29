"""Recovered from t02_drug_identity_adjudication.py. No project I/O at import."""
import re


def configure(*, neutral, tokens, aliases, salts, blind, reversal, combo):
    """Supply authorized rule sets before classification, once per process."""
    global NEUTRAL, AGENT_TOKENS, ALIAS_EVID, SALT, BLIND, REVERSAL, COMBO
    NEUTRAL, AGENT_TOKENS, ALIAS_EVID, SALT = neutral, tokens, aliases, salts
    BLIND, REVERSAL, COMBO = blind, reversal, combo

def is_neutral(tok):
    return tok in NEUTRAL or re.fullmatch(r"\d+([.,]\d+)?(MG|MGS|G|MCG|ML)?", tok) is not None or re.fullmatch(r"\d{5,}", tok) is not None


def residual(s, agent):
    rest = " " + s + " "
    for a in sorted(AGENT_TOKENS[agent], key=len, reverse=True):
        rest = re.sub(rf"(?<= ){re.escape(a)}(?= )", " ", rest)
    return [t for t in rest.split() if t]


def classify(s, tier, agent, agents_found):
    if tier == "X" or (agents_found and ";" in agents_found):
        return "COMBINATION_OR_MULTI_AGENT", "excluded", "string names >=2 study agents", ""
    if tier == "BL" or BLIND.search(s):
        if "PLACEBO" in s:
            return "PLACEBO_OR_PLACEBO_CONTROLLED", "excluded", "placebo token; exposure to active agent unknown", ""
        return "BLINDED_TRIAL_PRODUCT", "excluded", "blinded/investigational token; exposure unknown", ""
    if REVERSAL.search(s):
        return "AMBIGUOUS_NOT_AN_EXPOSURE", "excluded", "string refers to reversal/antidote/lab test/intolerance, not product exposure", ""
    if COMBO.search(s):
        return "COMBINATION_LABEL", "excluded", "combination connector token", ""
    res = residual(s, agent)
    bad = [t for t in res if not is_neutral(t)]
    if bad:
        return "UNRESOLVED_IDENTITY", "excluded", "residual tokens outside controlled vocabulary", " ".join(bad)
    toks = set(s.split())
    has_generic = any(re.search(rf"(^| ){re.escape(a)}( |$)", s) for a, v in ALIAS_EVID.items() if v[0] == agent and v[1].startswith(("generic", "prodrug")))
    has_brand = any(re.search(rf"(^| ){re.escape(a)}( |$)", s) for a, v in ALIAS_EVID.items() if v[0] == agent and "brand" in v[1])
    has_salt = bool(toks & SALT)
    if has_generic and has_salt:
        cls = "VERIFIED_SALT"
    elif has_generic:
        cls = "VERIFIED_EXACT_INGREDIENT"
    elif has_brand:
        cls = "VERIFIED_BRAND"
    else:
        cls = "VERIFIED_SALT" if has_salt else "VERIFIED_EXACT_INGREDIENT"
    return cls, "include (token grammar; pending human sign-off)", "all residual tokens identity-neutral", ""
