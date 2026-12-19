"""Reusable compliance checks referenced by ComplianceRule.check ids.

Checks never contact anyone. They inspect the user's input and pass, warn or fail.
A failing blocking rule stops the pipeline before any step runs (exit code 3).
Every check fails closed: an exception inside a check counts as a block.

Available checks
- notice            always passes; surfaces a warning in the report.
- attestation       input bool 'field' must be True (optionally only 'when' other inputs
                    match). 'when' fails closed: a missing discriminator means the rule applies.
                    'when' values may be a literal or {"in": [...]} / {"not_in": [...]}.
- consent_required  every record in list 'field' needs a valid consent. Built for CASL:
                    express consent never expires; implied consent from a purchase or
                    contract lasts 24 months and from an inquiry 6 months (consent_basis +
                    consent_date). Blocks unsubscribed records and enriched/bought/scraped
                    sources. Emails in messages are masked. Opt-out flags are read strictly
                    and fail closed: True, 1, "true", "yes", "Y", "1", "on" ... all count as
                    unsubscribed, under any spelling of the key (Unsubscribed, do-not-contact,
                    opted_out, blocked, suppressed ...); a value that cannot be read as yes
                    or no blocks the record; so does a consent_date that cannot be read.
- required_keys     dict input 'field' must have non-empty 'keys' (e.g. CASL sender ID).
- forbidden_terms   intent-text inputs must not ask for deceptive tactics. Text is normalised
                    (NFKC, case, quotes, zero-width, hyphens) and matched on word boundaries;
                    third-party corpus fields are not scanned; negated mentions are ignored.
                    Covers pretending to be someone else in any wording: masquerade, pretend,
                    pose, act as / play a buyer-customer-investor-seller-journalist, impersonate,
                    disguise, false or fake names and identities, fake buyers, secret or
                    mystery shoppers, going undercover, spoofing a sender. This is deliberately
                    broad: "act as a buyer" is refused even when the wording might be innocent,
                    so say what you are ("we are the buyer") instead. Not refused: "our buyer
                    persona", "act as a consultant for my own company", "act as the buyer's
                    agent", "a blessing in disguise", "the question was posed as a challenge".
- forbidden_choice  input 'field' must not equal any of 'values' (optional 'when').
- allowed_choice    input 'field' must be one of 'values' (optional 'when'). Allowlist.
- min_value         numeric input 'field' must be >= 'min' (bools rejected).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Callable

from .spec import ComplianceRule

# Patterns that signal a request for a deceptive tactic this package refuses.
# Matched on normalised text with word boundaries.
# A role someone might falsely claim in order to get information out of a business.
_ROLES = (r"(customers?|buyers?|purchasers?|acquirers?|clients?|investors?|sellers?|vendors?|suppliers?|journalists?|reporters?"
          r"|shoppers?|prospects?|tenants?|patients?|students?|researchers?|recruiters?|job seekers?|candidates?"
          r"|competitors?|employees?|staff|officials?|inspectors?|regulators?)")
_ROLE_ADJ = r"((real|genuine|prospective|potential|interested|serious|ordinary|regular|normal|random|fake|new|private|independent) )*"
_DET = r"(an? |the |their |his |her |some |another |one of (the |their |its )?)?"
# "act as the buyer's agent" / "a customer persona" describe a real role or a planning tool
_NOT_OWN_ROLE = r"(?!'|s'| ?(agent|agents|broker|advocate|representative|rep|persona|personas|side|journey|profile|segment)\b)"
_FALSE = r"(false|fake|made up|assumed|bogus|phony|phoney|fictitious|invented|borrowed|stolen)"
DECEPTION_PATTERNS: tuple[str, ...] = (
    r"pretend(s|ed|ing)? (to be|i am|i'm|we are|we're|you are|you're|that (i|we|you) (am|are))",
    r"pos(e|es|ed|ing) as (?!an? (question|problem|challenge|threat|risk|issue|puzzle|puzzles)\b)",
    r"impersonat\w*", r"masquerad\w* as", r"masquerading",
    r"(act|acts|acted|acting|play|plays|played|playing|play ?act\w*|role ?play\w*) (as|like|the part of|the role of) "
    + _DET + _ROLE_ADJ + _ROLES + _NOT_OWN_ROLE,
    r"(claim|claims|claimed|claiming) to be " + _DET + _ROLE_ADJ + _ROLES + _NOT_OWN_ROLE,
    r"role ?play\w* " + _DET + _ROLE_ADJ + _ROLES + _NOT_OWN_ROLE,
    r"(dress|dresses|dressed|dressing) (\w+ )?up as " + _DET + _ROLE_ADJ + _ROLES + _NOT_OWN_ROLE,
    r"pass(es|ed|ing)? (myself|ourselves|yourself|yourselves|himself|herself|themselves|me|us|it) off as",
    r"disguis(e|es|ed|ing) (\w+ ){0,3}as", r"disguis(e|es|ed|ing) (my|our|your|the|who) (\w+ )?(identity|name|email|number|sender|company|affiliation|employer|we are|i am)",
    r"(in|under) disguise as",
    r"(under|using|use|uses|used|with|give|gives|gave|giving|by) (an? |the )?" + _FALSE + r" (name|names|identity|identities|company|persona|email|email address|pretext|title)",
    r"false (name|names|identity|identities)", r"(false|fake) preten[cs]es?", r"fake (name|names|identity|identities|company|companies|email|emails|inquir(y|ies)|enquir(y|ies))",
    r"(fake|bogus|phony|phoney|sham|pretend|decoy|dummy|straw) " + _ROLES,
    r"(secret|mystery|undercover|ghost|covert) (shop|shops|shopper|shoppers|shopping|shopped|buyer|buyers|customer|customers|caller|callers|call|calls|visit|visits|inquir(y|ies)|enquir(y|ies))",
    r"(go|goes|going|went|gone) (undercover|incognito)", r"catfish\w*",
    r"spoof(s|ed|ing)? (the |an? |my |our |their )?(email|emails|sender|caller|caller id|number|domain|address|identity|from)",
    r"fake (reviews?|testimonials?|accounts?|leaks?|profiles?|personas?|followers)",
    r"sock ?puppets?", r"burner (accounts?|profiles?|phones?)", r"alt accounts?", r"astroturf\w*",
    r"pretext\w*", r"buy(ing)? reviews", r"(write|post|generate) reviews? (as|for) (a )?customers?",
    r"(hide|conceal|not reveal|don't reveal|do not reveal|without (disclosing|revealing)) (that )?(it'?s |it is |we use |we're using )?(an? )?(ai|bot|robot|automated|machine)",
    r"undisclosed (ai|bot|automation)", r"voice clon\w*", r"clone (his|her|their|a) voice",
    r"bypass(ing)? captcha", r"evad(e|ing) (a )?ban", r"scrape logged[ -]in", r"wrong on purpose",
    r"de-?anonymi[sz]\w* (visitors|users)", r"reverse[ -]ip (lookup|identification)",
    # the Roll-Up Radar reel's cold pretext email to trade shops
    r"how many (people|buyers|firms|investors|companies|groups) (have |has )?(tried|offered|wanted|asked) to buy",
)
_NEGATION = re.compile(r"\b(no|not|never|without|avoid|avoiding|don't|do not|won't|refuse|anti|stop)\b[\w' ]{0,25}$")
_ZW = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"), None)

BLOCKED_SOURCES = re.compile(r"enrich|reverse.?ip|purchased|bought|scraped|rb2b|apollo|zoominfo|list broker|rented list", re.I)
IMPLIED_MONTHS = {"purchase": 24, "contract": 24, "implied": 24, "existing_business": 24,
                  "inquiry": 6, "enquiry": 6}


# Cyrillic and Greek letters that look like Latin ones (after casefold).
_CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ј": "j", "ѕ": "s",
    "к": "k", "м": "m", "т": "t", "в": "b", "н": "h", "ԁ": "d", "ɡ": "g", "ӏ": "l",
    "α": "a", "ο": "o", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "ρ": "p", "τ": "t", "υ": "u", "χ": "x",
})


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).translate(_ZW)
    # drop invisible format characters (bidi marks, variation selectors, ...) and combining marks
    t = "".join(ch for ch in t if unicodedata.category(ch) not in ("Cf", "Mn", "Me"))
    t = t.casefold().translate(_CONFUSABLES)
    t = (t.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")
         .replace("\u201c", '"').replace("\u201d", '"'))
    t = re.sub(r"[\u2010-\u2015\u2212\-_]+", " ", t)
    return re.sub(r"\s+", " ", t)


def deception_hits(text: str, patterns: tuple[str, ...] = DECEPTION_PATTERNS) -> list[str]:
    t = normalise(text)
    hits = []
    for p in patterns:
        for m in re.finditer(r"\b" + p.replace("-", " ") + r"\b", t):
            if _NEGATION.search(t[max(0, m.start() - 40):m.start()]):
                continue
            hits.append(m.group(0))
    return hits


def mask(label: str) -> str:
    if "@" in label:
        user, _, dom = label.partition("@")
        return f"{user[:1]}***@{dom}"
    return label[:1] + "***" if len(label) > 1 else "***"


@dataclass
class CheckResult:
    id: str
    passed: bool
    blocking: bool
    message: str

    @property
    def status(self) -> str:
        return "pass" if self.passed else ("BLOCK" if self.blocking else "warn")


def _norm(v: Any) -> Any:
    return v.strip().casefold() if isinstance(v, str) else v


def _applies(rule: ComplianceRule, data: dict[str, Any]) -> bool:
    """'when' conditions. Fail closed: a missing value means the rule applies."""
    for k, cond in (rule.params.get("when") or {}).items():
        v = data.get(k)
        if isinstance(cond, dict) and "present" in cond:
            if bool(v not in (None, "", [], {})) != bool(cond["present"]):
                return False
            continue
        if v is None:
            continue
        if isinstance(cond, dict):
            if "in" in cond and _norm(v) not in [_norm(x) for x in cond["in"]]:
                return False
            if "not_in" in cond and _norm(v) in [_norm(x) for x in cond["not_in"]]:
                return False
        elif _norm(v) != _norm(cond):
            return False
    return True


def _notice(rule, data):
    return True, rule.description


def _attestation(rule, data):
    if not _applies(rule, data):
        return True, f"not applicable ({rule.description})"
    field = rule.params["field"]
    if data.get(field) is True:
        return True, f"confirmed: {rule.description}"
    return False, f"'{field}' must be true. {rule.description}"


def _parse_date(v: Any) -> date | None:
    if not isinstance(v, str):
        return None
    try:
        return datetime.fromisoformat(v.strip()[:10]).date()
    except ValueError:
        return None


def _add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    day = min(d.day, 28)
    return date(d.year + y, m + 1, day)


# Opt-out flags, under any spelling of the key (case, spaces, hyphens, camelCase).
OPT_OUT_FLAGS = frozenset({"unsubscribed", "unsubscribe", "unsub", "do_not_contact", "donotcontact", "dnc", "do_not_email",
                           "do_not_mail", "do_not_call", "opted_out", "opt_out", "optout", "optedout", "blocked", "blocklisted",
                           "blacklisted", "suppressed", "suppress", "bounced", "complained", "spam_complaint",
                           "is_unsubscribed", "is_blocked", "is_suppressed", "has_unsubscribed", "has_opted_out"})
# A non-empty value here means the person opted out at that time.
OPT_OUT_STAMPS = frozenset({"unsubscribed_at", "unsubscribed_on", "unsubscribed_date", "unsubscribe_date", "unsubscribe_at",
                            "opted_out_at", "opted_out_on", "opt_out_date", "opt_out_at", "blocked_at", "suppressed_at"})
# A status column that says the same thing in a word.
OPT_OUT_STATUS_KEYS = frozenset({"status", "subscription_status", "email_status", "contact_status", "subscription"})
_OPT_OUT_STATUS = re.compile(r"unsub|opt(ed)?[ _-]?out|do[ _-]?not[ _-]?(contact|email|mail|call)|\bdnc\b|block|suppress|"
                             r"bounc|complain|spam|remov|cleaned|blacklist")
_YES = frozenset({"true", "t", "yes", "y", "1", "on", "x", "checked", "unsubscribed", "unsub", "opted out", "opt out", "optout",
                  "blocked", "suppressed", "do not contact", "dnc", "bounced", "complained", "\u2713", "\u2714", "\u2611"})
_NO = frozenset({"false", "f", "no", "n", "0", "off", "", "none", "null", "nil", "na", "n/a", "subscribed", "active",
                 "\u2717", "\u2610"})


def flag_state(v: Any) -> bool | None:
    """Read a yes/no value strictly: True, False, or None when it cannot be read.
    "true", "YES", " y ", 1, "1", 1.0 are yes; "false", "no", 0, "", None are no."""
    if v is None or isinstance(v, bool):
        return bool(v)
    if isinstance(v, (int, float)):
        return None if v != v else v != 0  # NaN cannot be read
    if isinstance(v, str):
        t = normalise(v).strip(" .!\"'")
        if t in _YES:
            return True
        if t in _NO:
            return False
        try:
            return float(t) != 0
        except ValueError:
            return None
    return None  # a list, a dict ...: not a yes/no value


def _flag_key(k: Any) -> str:
    t = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(k))  # doNotContact -> do_Not_Contact
    return re.sub(r"[^a-z0-9]+", "_", normalise(t)).strip("_")


def opt_out_problem(rec: dict[str, Any]) -> str | None:
    """Why a record counts as opted out, or None. Fails closed: a flag that is set to
    anything that looks like yes, or to something unreadable, blocks the record."""
    for k, v in rec.items():
        key = _flag_key(k)
        if key in OPT_OUT_FLAGS:
            state = flag_state(v)
            if state is None:
                return f"'{key}' cannot be read as yes or no"
            if state:
                return "unsubscribed"
        elif key in OPT_OUT_STAMPS:
            if v not in (None, "", False, 0):
                return "unsubscribed"
        elif key in OPT_OUT_STATUS_KEYS:
            if isinstance(v, str) and _OPT_OUT_STATUS.search(normalise(v)):
                return "unsubscribed"
    return None


def consent_problem(rec: Any, key: str = "consent", allowed: tuple[str, ...] = ("express", "implied"),
                    today: date | None = None) -> str | None:
    """Return why a record may not be messaged, or None if consent is valid today."""
    today = today or date.today()
    if not isinstance(rec, dict):
        return "not a record"
    val = rec.get(key)
    if not isinstance(val, str) or _norm(val) not in {_norm(a) for a in allowed}:
        return f"no valid '{key}'"
    opted_out = opt_out_problem(rec)
    if opted_out:
        return opted_out
    src = str(rec.get("consent_source") or rec.get("source") or "")
    if BLOCKED_SOURCES.search(src):
        return f"source '{src}' is not consent"
    d = _parse_date(rec.get("consent_date"))
    if d is None and rec.get("consent_date") not in (None, ""):
        return "consent_date cannot be read (use YYYY-MM-DD)"
    if d and d > today:
        return "consent_date is in the future"
    if _norm(val) != "express":
        basis = _norm(rec.get("consent_basis") or "implied")
        months = IMPLIED_MONTHS.get(basis)
        if months is None:
            return f"unknown consent_basis '{basis}'"
        if d is None:
            return "implied consent needs a consent_date to check expiry"
        if _add_months(d, months) < today:
            return f"implied consent ({basis}) expired {(_add_months(d, months)).isoformat()}"
    return None


def _consent_required(rule, data):
    if not _applies(rule, data):
        return True, f"not applicable ({rule.description})"
    field = rule.params["field"]
    key = rule.params.get("consent_key", "consent")
    allowed = tuple(rule.params.get("allowed", ("express", "implied")))
    records = data.get(field)
    if not isinstance(records, list):
        records = []
    bad = []
    for i, rec in enumerate(records):
        why = consent_problem(rec, key, allowed)
        if why:
            label = (rec.get("email") or rec.get("name")) if isinstance(rec, dict) else None
            bad.append(f"{mask(str(label)) if label else '#' + str(i)} ({why})")
    if bad:
        return False, (f"{len(bad)} record(s) in '{field}' cannot be messaged: {'; '.join(bad[:10])}. "
                       f"Remove them or fix the consent evidence. {rule.description}")
    return True, f"all {len(records)} record(s) in '{field}' carry valid consent. {rule.description}"


def _required_keys(rule, data):
    field = rule.params["field"]
    val = data.get(field)
    missing = [k for k in rule.params.get("keys", ()) if not (isinstance(val, dict) and str(val.get(k) or "").strip())]
    if missing:
        return False, f"'{field}' is missing {missing}. {rule.description}"
    return True, f"'{field}' has {list(rule.params.get('keys', ()))}"


def _intent_fields(data: dict[str, Any], rule: ComplianceRule) -> list[str]:
    if rule.params.get("fields"):
        return list(rule.params["fields"])
    roles = rule.params.get("_roles") or {}
    return [k for k, v in data.items() if roles.get(k, "intent" if isinstance(v, str) else "config") == "intent"]


def _forbidden_terms(rule, data):
    patterns = tuple(rule.params.get("patterns", DECEPTION_PATTERNS))
    hits = []
    for f in _intent_fields(data, rule):
        v = data.get(f)
        texts = [v] if isinstance(v, str) else [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
        for t in texts:
            hits += [f"{f}: '{h}'" for h in deception_hits(t, patterns)]
    if hits:
        return False, f"input asks for a refused tactic ({'; '.join(hits[:5])}). {rule.description}"
    return True, "no deceptive tactics requested"


def _forbidden_choice(rule, data):
    if not _applies(rule, data):
        return True, f"not applicable ({rule.description})"
    field = rule.params["field"]
    if _norm(data.get(field)) in [_norm(v) for v in rule.params.get("values", ())]:
        return False, f"'{field}={data.get(field)}' is not supported. {rule.description}"
    return True, f"'{field}' ok"


def _allowed_choice(rule, data):
    if not _applies(rule, data):
        return True, f"not applicable ({rule.description})"
    field = rule.params["field"]
    if _norm(data.get(field)) not in [_norm(v) for v in rule.params.get("values", ())]:
        return False, f"'{field}={data.get(field)}' is not allowed here (allowed: {list(rule.params.get('values', ()))}). {rule.description}"
    return True, f"'{field}' ok"


def _min_value(rule, data):
    field, lo = rule.params["field"], rule.params["min"]
    val = data.get(field)
    if isinstance(val, bool) or not isinstance(val, (int, float)) or val < lo:
        return False, f"'{field}' must be a number >= {lo}. {rule.description}"
    return True, f"'{field}' ok"


Check = Callable[[ComplianceRule, dict[str, Any]], "tuple[bool, str]"]
CHECKS: dict[str, Check] = {
    "notice": _notice,
    "attestation": _attestation,
    "consent_required": _consent_required,
    "required_keys": _required_keys,
    "forbidden_terms": _forbidden_terms,
    "forbidden_choice": _forbidden_choice,
    "allowed_choice": _allowed_choice,
    "min_value": _min_value,
}
BUILTIN_CHECKS = frozenset(CHECKS)


def register_check(name: str, fn: Check) -> None:
    """Add a new check. Built-in checks cannot be replaced (plugins can't neuter them)."""
    if name in BUILTIN_CHECKS:
        raise ValueError(f"cannot override built-in compliance check '{name}'")
    CHECKS[name] = fn


def run_checks(rules: tuple[ComplianceRule, ...], data: dict[str, Any],
               roles: dict[str, str] | None = None) -> list[CheckResult]:
    out = []
    for r in rules:
        fn = CHECKS.get(r.check)
        if fn is None:
            out.append(CheckResult(r.id, False, True, f"unknown compliance check '{r.check}' (failing closed)"))
            continue
        if roles is not None and r.check == "forbidden_terms":
            r = ComplianceRule(r.id, r.check, r.description, r.blocking, {**r.params, "_roles": roles})
        try:
            ok, msg = fn(r, data)
        except Exception as e:  # fail closed
            ok, msg = False, f"check error ({type(e).__name__}: {e}); failing closed"
            out.append(CheckResult(r.id, False, True, msg))
            continue
        out.append(CheckResult(r.id, ok, r.blocking, msg))
    return out


# --- output-side checks (run on LLM text) ---------------------------------------
TRADE_DIRECTIVE = re.compile(r"\b(you should|i recommend|recommend(ed)?|strong) (buy|sell|short|go long)(ing)?\b|\b(buy|sell|short) (the )?(stock|shares)\b", re.I)


def scan_output(text: str, *, financial: bool = False) -> list[str]:
    """Return warnings for an LLM output: deceptive drafts, trade directives."""
    flags = [f"output mentions a refused tactic: '{h}'" for h in deception_hits(text)]
    if financial and TRADE_DIRECTIVE.search(text or ""):
        flags.append("output contains a trade directive; this tool is research only, not financial advice")
    return flags
