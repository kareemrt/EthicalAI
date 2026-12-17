"""The rule catalogue — data, not logic.

Every rule says what it catches, why it matters, what to write instead and,
where a swap is always safe, the replacement `invite --fix` applies.
Add a rule by appending to RULES; the engine needs no changes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

SOURCES = {
    "gaucher": "Gaucher, Friesen & Kay (2011), 'Evidence that gendered wording in job "
               "advertisements exists and sustains gender inequality', JPSP 101(1)",
    "adea": "29 CFR 1625.4 — EEOC: help-wanted notices must not deter workers aged 40+",
    "ada": "ADA Title I; 29 CFR 1630.2(n) — essential functions & reasonable accommodation",
    "origin": "Title VII; EEOC Enforcement Guidance on National Origin Discrimination (2016)",
    "pay": "Pay-transparency laws (e.g. CO, CA, WA, NY, IL) and EU Directive 2023/970",
    "skills": "Skills-based hiring: degree requirements exclude most US workers without changing performance",
}


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    severity: str  # high | medium | low
    pattern: re.Pattern
    why: str
    suggest: str
    replace: dict[str, str] | str | None = None  # str = always; dict = per matched word
    source: str = ""


def _rule(id, category, severity, pattern, why, suggest, replace=None, source=""):
    return Rule(id, category, severity, re.compile(pattern, re.I), why, suggest, replace, source)


def _words(table: dict[str, str | None], plurals: bool = False) -> tuple[str, dict[str, str]]:
    """Build an alternation pattern + replacement map from {word: replacement}."""
    table = dict(table)
    if plurals:
        table.update({k + "s": (v + "s" if v else None) for k, v in list(table.items())})
    pattern = r"\b(" + "|".join(sorted(map(re.escape, table), key=len, reverse=True)) + r")\b"
    return pattern, {k: v for k, v in table.items() if v}


_GENDERED, _GENDERED_FIX = _words({
    "salesman": "salesperson", "salesmen": "salespeople", "chairman": "chair",
    "foreman": "supervisor", "foremen": "supervisors", "manpower": "staffing",
    "man-hours": "person-hours", "craftsman": "craftsperson", "craftsmen": "craftspeople",
    "spokesman": "spokesperson", "businessman": "businessperson", "middleman": "intermediary",
    "cameraman": "camera operator", "workmanship": "quality of work", "guys": None,
})

_HERO, _HERO_FIX = _words({
    "rockstar": "expert", "rock star": "expert", "ninja": "expert", "guru": "expert",
    "wizard": "expert", "superstar": "standout", "unicorn": None, "jedi": None,
}, plurals=True)

# Order matters: earlier rules win when matches overlap ("he or she" before "he").
RULES: list[Rule] = [
    # ── Age ────────────────────────────────────────────────────────────────
    _rule("age.young", "age", "high", r"\b(young(er)?|youthful)\b",
          "States a preference for younger people.",
          "Describe the work, not the worker: 'curious', 'eager to learn'.", source="adea"),
    _rule("age.digital-native", "age", "high", r"\bdigital natives?\b",
          "A generational label that reads as 'under 35'.",
          "Name the skill: 'comfortable with modern digital tools'.",
          "comfortable with modern digital tools", "adea"),
    _rule("age.recent-grad", "age", "high", r"\brecent (college |university )?grad(uate)?s?\b",
          "The EEOC names 'recent college graduate' as deterring older applicants.",
          "Say 'early-career' or state the experience range you need.", source="adea"),
    _rule("age.energetic", "age", "medium", r"\b(high[- ])?energetic\b|\bfresh (blood|faces?)\b",
          "Common age-coded shorthand.", "Use 'motivated' or 'enthusiastic'.", source="adea"),
    _rule("age.max-experience", "age", "medium",
          r"\b(no more than|maximum( of)?|max\.?|at most) \d+ years'?( of)? experience\b",
          "An experience ceiling screens out older applicants.",
          "State the minimum skills required; drop the ceiling.", source="adea"),
    # ── National origin ────────────────────────────────────────────────────
    _rule("origin.native-speaker", "origin", "high",
          r"\bnative[- ](english[- ])?speak(er|ers|ing)\b|\bnative english\b",
          "Native-speaker requirements exclude by national origin; the job needs fluency.",
          "Write 'fluent in English (written and spoken)'.", source="origin"),
    _rule("origin.accent", "origin", "high", r"\b(no|without an?|neutral) (foreign )?accents?\b",
          "Accent requirements are rarely job-related and target national origin.",
          "Describe the standard: 'communicates clearly with customers'.", source="origin"),
    _rule("origin.citizens-only", "origin", "medium",
          r"\b(u\.?s\.? )?citizens? only\b|\bmust be an? (u\.?s\.? )?citizen\b",
          "Citizenship-only rules are lawful only where a law or contract requires them.",
          "If not legally required: 'must be authorized to work in <country>'.", source="origin"),
    # ── Gendered language ──────────────────────────────────────────────────
    _rule("gender.they", "gender", "medium", r"\b(he|she) ?(or|/) ?(she|he)\b|\bs/he\b",
          "Binary phrasing is clunky and leaves people out.", "Use 'they'.", "they"),
    _rule("gender.their", "gender", "medium", r"\b(his|her) ?(or|/) ?(his|her)\b",
          "Binary phrasing is clunky and leaves people out.", "Use 'their'.", "their"),
    _rule("gender.them", "gender", "medium", r"\b(him|her) ?(or|/) ?(him|her)\b",
          "Binary phrasing is clunky and leaves people out.", "Use 'them'.", "them"),
    _rule("gender.pronoun", "gender", "medium", r"\b(he|him|his|she|her|hers)\b",
          "A gendered pronoun for the future hire assumes who they will be.",
          "Address the reader ('you will…') or use 'they'."),
    _rule("gender.title", "gender", "medium", _GENDERED,
          "Gendered titles and terms signal who belongs.",
          "Use the neutral form (salesperson, chair, supervisor, team).", _GENDERED_FIX),
    # ── Disability ─────────────────────────────────────────────────────────
    _rule("ability.physical", "disability", "medium",
          r"\bmust be able to (stand|walk|see|hear|speak|climb|kneel|bend|type)\b"
          r"|\bable[- ]bodied\b|\bphysically fit\b|\bperfect (vision|hearing|health)\b",
          "Physical requirements that are not essential functions exclude disabled applicants.",
          "Describe the task and add 'with or without reasonable accommodation'.", source="ada"),
    _rule("ability.lifting", "disability", "low", r"\blift(ing)? (up to )?\d+\s*(lbs?|pounds|kg|kilos?)\b",
          "Fine if essential — but say so, and offer accommodation.",
          "'Move 20 kg packages, with or without reasonable accommodation.'", source="ada"),
    _rule("ability.license", "disability", "low", r"\bdriver'?s licen[cs]e\b",
          "Excludes people who cannot drive when driving is not core to the job.",
          "Require it only if driving is essential; else 'reliable way to reach sites'.", source="ada"),
    _rule("ability.idiom", "disability", "low", r"\b(crazy|insane|lame|sanity check|tone[- ]deaf)\b",
          "Casual ableist idioms.", "Say what you mean: 'intense', 'quick check', 'unaware'."),
    # ── Culture signals ────────────────────────────────────────────────────
    _rule("culture.hero", "culture", "medium", _HERO,
          "Hero jargon says nothing about the job and reads as an exclusive in-group.",
          "Name the level: 'expert', 'senior', 'experienced'.", _HERO_FIX),
    _rule("culture.bro", "culture", "medium",
          r"\bwork hard,? play hard\b|\bcrush(ing)? it\b|\b(beer|kegs?|ping[- ]?pong|foosball|bros?)\b"
          r"|\bhustle\b|\bkiller\b",
          "Party and hustle cues signal long hours and a narrow in-group; they deter caregivers.",
          "List real benefits: flexible hours, parental leave, learning budget."),
    _rule("culture.fit", "culture", "medium", r"\bculture fit\b|\bfit (in )?(with )?our culture\b",
          "'Culture fit' is a common route for affinity bias.",
          "List the values you hire for, or say 'culture add'."),
    _rule("culture.overwork", "culture", "low",
          r"\bwe('re| are) (like )?a family\b|\bwhatever it takes\b|\bthick skin\b|\b24/7\b",
          "Can imply unpaid overtime or tolerance of poor treatment.",
          "Be concrete about workload: core hours, on-call rota, overtime pay."),
    _rule("culture.vague-pace", "culture", "low", r"\bfast[- ]paced\b|\bhigh[- ]pressure\b",
          "Intensity with no information.", "Say what it means: release cadence, response times, hours."),
]

# ── Gender-coded vocabulary (Gaucher et al. 2011, Appendix A) — prefix stems ──
MASCULINE = (
    "active adventurous aggress ambitio analy assert athlet autonom battle boast challeng "
    "champion compet confident courag decid decision decisive defend determin domina dominant "
    "driven fearless fight force greedy head-strong headstrong hierarch hostil impulsive "
    "independen individual intellect lead logic masculine objective opinion outspoken persist "
    "principle reckless self-confiden self-relian self-sufficien stubborn superior unreasonab"
).split()

FEMININE = (
    "agree affectionate child cheer collab commit communal compassion connect considerate "
    "cooperat co-operat depend emotiona empath enthusias feel flatterable gentle honest "
    "inclusive interpersona interdependen inter-persona inter-dependen kind kinship loyal "
    "modesty nag nurtur pleasant polite quiet respon sensitiv share sharing submissive support "
    "sympath tender together trust understand warm whin yield"
).split()

# Gentler alternatives for the masculine-coded stems people use most.
ALTERNATIVES = {
    "aggress": "proactive", "ambitio": "motivated", "assert": "clear and direct",
    "battle": "proven", "challeng": "stretching", "champion": "advocate for",
    "compet": "high-performing", "confident": "capable", "decisive": "clear-thinking",
    "determin": "dedicated", "domina": "well-established", "driven": "motivated",
    "fearless": "open to new ideas", "fight": "work toward", "headstrong": "committed",
    "independen": "self-directed", "outspoken": "open", "superior": "excellent",
}

# ── Structural checks (see checks.py) ─────────────────────────────────────
PAY_RANGE = re.compile(
    r"[$€£¥₹]\s?\d|\b(?!401k)\d{2,3}\s?k\b|\b\d[\d,.]*\s?(usd|eur|gbp|cad|aud)\b"
    r"|\b\d[\d,.]*\s?(per|/|an?) ?(hour|hr|year|yr|annum|month)\b", re.I)
PAY_VAGUE = re.compile(r"\bcompetitive (salary|pay|compensation)\b|\b(doe|depending on experience)\b", re.I)
EEO = re.compile(r"equal (employment )?opportunit|all qualified applicants|without regard to", re.I)
ACCOMMODATION = re.compile(r"accommodat|adjustments? (to|during|for) (the|our|your)? ?(interview|hiring|application)", re.I)
DEGREE = re.compile(r"\b(bachelor'?s|master'?s|ph\.?d|b\.?s\.?c?|degree)\b", re.I)
DEGREE_REQUIRED = re.compile(r"\b(required|requires|must|mandatory)\b", re.I)
DEGREE_FLEX = re.compile(r"equivalent|or (relevant |comparable )?experience|preferred|not required", re.I)
REQ_HEADING = re.compile(
    r"^\W*(requirements|qualifications|what you('ll)? (need|bring)|must[- ]haves?|you (have|are|bring)"
    r"|who you are|skills)\b", re.I)
BULLET = re.compile(r"^\s*([-*•·▪◦]|\d+[.)])\s+")
MAX_REQUIREMENTS = 8
