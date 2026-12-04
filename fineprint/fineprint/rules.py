"""The rule catalog: what fineprint looks for, and why it matters.

Every rule is plain data. A rule fires on a sentence when:
  1. its ``trigger`` regex matches,
  2. its optional ``context`` regex also matches somewhere in the sentence, and
  3. (for risk rules) the trigger is not negated ("we do NOT sell ...").

Protective clauses ("we will never sell your data") are captured by the
``good`` rules instead, so a negated risk becomes a credit, not a false alarm.

To add a rule, append a ``Rule`` below and a test case in tests/.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

HIGH, MEDIUM, LOW, GOOD = "high", "medium", "low", "good"
SEVERITIES = (HIGH, MEDIUM, LOW, GOOD)
PENALTY = {HIGH: 15, MEDIUM: 7, LOW: 3, GOOD: -4}  # negative = credit


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    title: str
    why: str
    trigger: re.Pattern
    context: re.Pattern | None = None
    negatable: bool = True
    tags: tuple = field(default_factory=tuple)


def _rx(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.IGNORECASE)


# Shared vocabulary -----------------------------------------------------------
AI = r"\b(?:A\.?I\.?|artificial intelligence|machine[- ]learning|ML|models?|neural|large language|LLMs?|generative|algorithms?|foundation model)\b"
YOUR_STUFF = r"\b(?:your|user|customer|member)s?'?\s+(?:content|data|information|inputs?|outputs?|prompts?|files?|messages?|conversations?|recordings?|photos?|images?|voice|works?|submissions?|materials?)\b|\buser[- ]generated\b|\bcontent you\b"
NEG = r"\b(?:not|never|no|won'?t|don'?t|doesn'?t|cannot|can'?t|neither|nor|without)\b"

RULES: tuple[Rule, ...] = (
    # --- High: rights over you or your work that are hard to take back -------
    Rule(
        "ai-training", HIGH,
        "Your content may be used to train AI",
        "The company can feed what you write, upload or say into machine-learning "
        "models. Once learned, it is practically impossible to remove.",
        # "train/fine-tune ... AI" within a short window, "AI training", or "improve our models"
        _rx(r"\b(?:train(?:s|ed|ing)?|fine[- ]?tun\w*)\b(?=[^.]{0,35}?" + AI + r")"
            r"|" + AI + r"\s+(?:(?:are|is|were|was|being)\s+)?(?:training|trained|fine[- ]?tun\w*)"
            r"|\b(?:improv|develop|build)\w*\s+(?:and \w+\s+)?(?:our|the|its|new|future)?\s*" + AI),
        _rx(AI), tags=("ai",),
    ),
    Rule(
        "perpetual-license", HIGH,
        "Perpetual or irrevocable license to your content",
        "You grant rights that never expire and cannot be withdrawn, even after you "
        "delete your account.",
        _rx(r"\b(?:perpetual|irrevocable|in perpetuity)\b"),
        _rx(r"\b(?:licen[cs]e|right|permission)s?\b"), negatable=False,
    ),
    Rule(
        "data-sale", HIGH,
        "Your personal data may be sold",
        "Your information can be sold or rented to other companies, which may "
        "combine it with other data about you.",
        _rx(r"\b(?:sell|sells|sold|sale of|rent|monetiz\w*)\b"),
        _rx(r"\b(?:personal|data|information|details|profiles?)\b"),
    ),
    Rule(
        "forced-arbitration", HIGH,
        "Forced arbitration / class-action waiver",
        "You give up the right to sue in court or join a class action. Disputes go "
        "to private arbitration chosen by the company.",
        _rx(r"\b(?:binding arbitration|arbitrat\w+|class[- ]action waiver|waive\w*[^.]{0,40}\b(?:jury|class))\b"),
        negatable=False,
    ),
    # --- Medium: broad, open-ended, or one-sided ------------------------------
    Rule(
        "ai-outputs-ownership", MEDIUM,
        "Company claims rights over AI outputs you generate",
        "Content you create with the product's AI features may belong to, or be "
        "freely reused by, the company.",
        _rx(r"\b(?:outputs?|generated content|generations?)\b"),
        _rx(r"\b(?:own|owns|ownership|licen[cs]e|rights?|reus\w*)\b"), tags=("ai",),
    ),
    Rule(
        "third-party-sharing", MEDIUM,
        "Data shared with third parties",
        "Your data can leave this company and go to partners, affiliates or "
        "advertisers, each with their own policies.",
        _rx(r"\b(?:share|shares|shared|sharing|disclose\w*|transfer\w*)\b"),
        _rx(r"\b(?:third[- ]part(?:y|ies)|partners?|affiliates?|advertis\w+|vendors?)\b"),
    ),
    Rule(
        "human-review", MEDIUM,
        "Humans may read or listen to your content",
        "Staff or contractors may review your private conversations, recordings or "
        "files, often to label AI training data.",
        _rx(r"\b(?:review\w*|read|listen\w*|annotat\w*|label\w*|access\w*)\b"),
        _rx(r"\b(?:employees?|staff|contractors?|human|reviewers?|personnel|annotators?)\b"),
    ),
    Rule(
        "biometrics", MEDIUM,
        "Biometric data collected",
        "Face geometry, voiceprints or fingerprints are permanent identifiers: you "
        "cannot change them if they leak.",
        _rx(r"\b(?:biometric\w*|face ?prints?|voice ?prints?|facial (?:geometry|recognition)|fingerprints?)\b"),
    ),
    Rule(
        "unilateral-changes", MEDIUM,
        "Terms can change without real notice",
        "The company can rewrite these terms at any time; continuing to use the "
        "service counts as acceptance.",
        _rx(r"\b(?:modify|change|update|amend|revise)\b"),
        _rx(r"\b(?:at any time|sole discretion|without (?:prior )?notice|from time to time|continued use)\b"),
    ),
    Rule(
        "retention-after-deletion", MEDIUM,
        "Data kept after you delete it",
        "Deleting your account or content may not actually erase it; copies can "
        "persist in backups or derived datasets.",
        _rx(r"\b(?:retain\w*|keep|kept|store\w*|preserv\w*)\b"),
        _rx(r"\b(?:after (?:you )?(?:delet|clos|terminat|cancel)\w*|indefinitely|backups?|even if you delete)\b"),
    ),
    Rule(
        "sublicense", MEDIUM,
        "Right to sublicense or make derivative works",
        "The company can pass your content to others or build new works from it "
        "without asking you again.",
        _rx(r"\b(?:sub-?licens\w*|derivative works?)\b"), negatable=False,
    ),
    # --- Low: vague or consent-by-default language ----------------------------
    Rule(
        "vague-purpose", LOW,
        "Open-ended purposes",
        "Phrases like 'for any purpose' or 'including but not limited to' leave "
        "room for uses you never anticipated.",
        _rx(r"\b(?:for any (?:lawful )?purpose|any other purpose|including,? but not limited to|business purposes)\b"),
        negatable=False,
    ),
    Rule(
        "implied-consent", LOW,
        "Consent by simply using the service",
        "You 'agree' just by using the product. No clear, active choice is asked of you.",
        _rx(r"\bby (?:using|accessing|continuing)\b"),
        _rx(r"\b(?:agree|consent|accept)\w*\b"), negatable=False,
    ),
    # --- Good: protections that work in your favor ----------------------------
    Rule(
        "no-ai-training", GOOD,
        "Promises not to train AI on your content",
        "An explicit commitment that your content stays out of model training.",
        _rx(NEG + r"[^.]{0,80}\b(?:train\w*|fine[- ]?tun\w*)\b"),
        _rx(AI + "|" + YOUR_STUFF), negatable=False, tags=("ai",),
    ),
    Rule(
        "opt-out", GOOD,
        "You can opt out",
        "A real switch to refuse a use of your data.",
        _rx(r"\b(?:opt[- ]?out|turn off|disable|withdraw (?:your )?consent|opt[- ]in)\b"),
        negatable=False,
    ),
    Rule(
        "no-sale", GOOD,
        "Promises not to sell your data",
        "An explicit commitment that your data is not sold.",
        _rx(NEG + r"[^.]{0,40}\b(?:sell|rent)\b"), negatable=False,
    ),
    Rule(
        "deletion-right", GOOD,
        "You can have your data deleted",
        "A clear path to erase your data, not just deactivate your account.",
        _rx(r"\b(?:request (?:the )?(?:deletion|erasure)|delete your (?:data|account|content|information)|right to (?:delete|erasure|be forgotten))\b"),
        negatable=False,
    ),
    Rule(
        "advance-notice", GOOD,
        "Advance notice before changes",
        "You are told ahead of time, so you can leave before new terms apply.",
        _rx(r"\b(?:notify|notice|inform|email)\w*\b[^.]{0,60}\b(?:\d+|thirty|fourteen|seven) days\b|\bin advance\b|\bbefore (?:the )?changes? take effect\b"),
        negatable=False,
    ),
)

BY_ID = {r.id: r for r in RULES}
NEGATION = _rx(NEG)
