"""The rubric: what a responsible model card must say, and why.

Every check is plain data so it can be read, debated and changed without
touching the scoring engine. Sources:

  MC   Mitchell et al., "Model Cards for Model Reporting" (FAT* 2019)
  AIA  EU AI Act (Regulation (EU) 2024/1689), Art. 13 "instructions for use"
  HF   Hugging Face model card template
"""
from __future__ import annotations

from dataclasses import dataclass

# A quantitative result: 0.91, 87%, 12.5 ...
METRIC = r"\d+(?:\.\d+)?\s*%|\b\d*\.\d+\b"
# An environmental quantity: 120 kg CO2, 3.4 MWh, 800 GPU hours ...
FOOTPRINT = (r"\d[\d,.]*\s*(?:k?g|t(?:onnes?)?|lbs?)\s*(?:of\s+)?co2"
             r"|\d[\d,.]*\s*[km]?wh\b|\d[\d,.]*\s*(?:gpu|tpu|accelerator)?[- ]?hours?")


@dataclass(frozen=True)
class Check:
    id: str
    title: str
    weight: int
    headings: str              # regex for section titles that answer this check
    why: str                   # who is harmed when this is missing
    fix: str                   # what to write
    refs: tuple = ()
    min_words: int = 20        # below this a section is "thin"
    evidence: str = ""         # regex the section must contain to pass (e.g. numbers)
    evidence_label: str = ""   # human name for `evidence`
    mentions: str = ""         # regex: a passing mention elsewhere earns partial credit
    meta_keys: tuple = ()      # front-matter keys that partially satisfy the check
    negative: bool = False     # True: the check fails when `mentions` IS found


RUBRIC = (
    Check("details", "Model details", 8,
          r"model (details|description|overview|summary)|^overview$|^summary$|^description$|^about",
          why="Readers cannot judge a model whose type, version and developer are unknown.",
          fix="Say who built it, when, the architecture/type, version, and base model.",
          refs=("MC: Model Details", "AIA 13(3)(b)"), min_words=25,
          mentions=r"\b(developed by|model type|architecture|fine-?tuned from)\b"),

    Check("intended_use", "Intended use", 12,
          r"intended (use|purpose)|^uses?$|direct use|use cases?|primary use",
          why="Without a stated purpose, deployers use the model where it was never validated.",
          fix="Describe the tasks, users and settings the model was built and tested for.",
          refs=("MC: Intended Use", "AIA 13(3)(b)(i)"), min_words=25,
          mentions=r"\b(intended (to|for)|designed (to|for)|primary use)\b"),

    Check("out_of_scope", "Out-of-scope use", 8,
          r"out[- ]of[- ]scope|misuse|prohibited|not intended|unsupported use",
          why="Foreseeable misuse is where most real-world harm happens.",
          fix="List uses you advise against (e.g. high-stakes decisions about people) and why.",
          refs=("MC: Intended Use", "AIA 13(3)(b)(iii)"), min_words=12,
          mentions=r"out[- ]of[- ]scope|(should|must) not be used|(do not|don't) (support|recommend)"
                   r"|not (intended|designed|suitable|recommended) for"),

    Check("training_data", "Training data", 10,
          r"training data|^data(sets?)?$|^datasets?|data (summary|sources|collection)|^training( (procedure|details))?$",
          why="Data shapes behaviour: provenance, consent and coverage gaps live here.",
          fix="Name the datasets, how they were collected and filtered, and who is under-represented.",
          refs=("MC: Training Data", "AIA 13(3)(b)(vi)"), min_words=25,
          mentions=r"\btrained on\b", meta_keys=("datasets",)),

    Check("evaluation", "Evaluation results", 12,
          r"evaluation|results|performance|metrics|benchmarks?|^testing",
          why="Unquantified claims of quality cannot be checked or compared.",
          fix="Report metrics with numbers, the test data used, and how it differs from training data.",
          refs=("MC: Metrics / Quantitative Analyses", "AIA 13(3)(b)(ii)"),
          evidence=METRIC, evidence_label="quantitative metrics", meta_keys=("model-index",)),

    Check("subgroups", "Subgroup (disaggregated) results", 10,
          r"subgroup|disaggregat|^factors$|fairness|bias evaluation|per[- ]group",
          why="Averages hide who the model fails; that is how biased systems ship.",
          fix="Break key metrics down by relevant groups (language, age, dialect, skin tone, region...).",
          refs=("MC: Factors / Quantitative Analyses", "AIA 13(3)(b)(v)"), min_words=15,
          evidence=METRIC, evidence_label="per-group numbers",
          mentions=r"\b(subgroups?|disaggregat\w*|per[- ]group|across (demographic )?groups"
                   r"|by (gender|sex|age|race|ethnicity|skin|dialect|language|accent|region))\b"),

    Check("limitations", "Risks & limitations", 12,
          r"limitation|risks?|bias|caveat|ethical consideration|known issues|failure modes",
          why="Users who don't know where a model breaks will over-trust it.",
          fix="Describe concrete failure modes, biases found, and conditions where accuracy drops.",
          refs=("MC: Ethical Considerations / Caveats", "AIA 13(3)(b)(iii)"), min_words=40,
          mentions=r"\blimitations?\b|may (produce|generate|fail|be inaccurate)|known (issue|weakness)"),

    Check("oversight", "Human oversight & recommendations", 8,
          r"recommendation|human oversight|mitigation|responsible use|safe(ty)? use|guardrail|human[- ]in[- ]the[- ]loop",
          why="People affected by outputs need a human who can review, override or appeal.",
          fix="Explain how humans should review outputs, when to override, and how to report problems.",
          refs=("MC: Caveats and Recommendations", "AIA 13(3)(d), Art. 14"),
          mentions=r"human (review|oversight)|human-in-the-loop|should be reviewed|appeal"),

    Check("environment", "Environmental impact", 5,
          r"environment|carbon|emission|energy|compute|hardware",
          why="Training and serving cost real energy; undisclosed costs cannot be weighed.",
          fix="Report hardware, training hours, energy (kWh) and estimated emissions (kg CO2eq).",
          refs=("HF: Environmental Impact", "AIA 13(3)(e)"), min_words=10,
          evidence=FOOTPRINT, evidence_label="a measured footprint (hours, kWh or CO2)",
          mentions=r"\b(co2|carbon|kwh|gpu[- ]hours?)\b"),

    Check("privacy", "Privacy & personal data", 5,
          r"privacy|personal (data|information)|data protection|\bpii\b|consent",
          why="People in the data have a right to know how their information was handled.",
          fix="State whether personal data was used, the legal basis/consent, and de-identification steps.",
          refs=("MC: Ethical Considerations", "GDPR Art. 13-14"), min_words=15,
          mentions=r"\b(pii|personal(ly identifiable)? (data|information)|privacy|gdpr|consent)\b"),

    Check("license", "License", 5,
          r"^licen[cs]e",
          why="Downstream users need to know what they may legally do.",
          fix="Add a `license:` field to the front matter or a License section.",
          refs=("HF: license metadata",), min_words=1,
          mentions=r"licen[cs]ed under|apache[- ]2|\bmit licen[cs]e|cc[- ]by", meta_keys=("license",)),

    Check("contact", "Contact & accountability", 5,
          r"contact|maintainer|^authors?$|card authors|feedback|support|report(ing)? (issues|problems)",
          why="Affected people need someone accountable to report harms to.",
          fix="Give a maintained contact (email or issue tracker) for questions and harm reports.",
          refs=("MC: Model Details", "AIA 13(3)(a)"), min_words=3,
          mentions=r"[\w.+-]+@[\w-]+\.[\w.]+|/issues\b"),

    Check("overclaims", "No absolute claims", 5, r"(?!)",
          why="'Unbiased' or '100% accurate' cannot be true and misleads the people who rely on it.",
          fix="Replace absolute claims with measured results and their uncertainty.",
          refs=("MC: Ethical Considerations",), negative=True,
          mentions=r"\b(100\s?% (accurate|safe|fair|reliable)"
                   r"|(completely|totally|fully|perfectly|entirely) (unbiased|fair|safe|accurate|neutral|objective)"
                   r"|(is|are) unbiased|bias[- ]free|free (of|from) (any |all )?bias(es)?"
                   r"|no (known )?(biases?|limitations|risks)"
                   r"|never (makes mistakes|fails|hallucinates|wrong)"
                   r"|guaranteed (to be )?(accurate|safe|correct|fair)|eliminates (all )?bias(es)?)\b"),
)

# Template filler that means "this section was never written".
PLACEHOLDER = (r"\[more information needed\]|\[needs more information\]|\bTBD\b|\bTBA\b|\bTODO\b"
               r"|coming soon|lorem ipsum|\{\{[^}]*\}\}|\bN/A\b|to be (added|determined|announced)")
