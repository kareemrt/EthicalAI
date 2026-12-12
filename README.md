# EthicalAI
Different projects using AI for ethical-focused goals.

## Projects

| Project | Problem it tackles | Stack |
|---|---|---|
| [**fairlens**](fairlens/) | Automated hiring, lending and screening tools can discriminate at scale. fairlens audits their decisions for adverse impact (four-fifths rule, NYC LL144 impact ratios, equal opportunity) and produces a readable PASS / WARN / FAIL report or a CI gate. | Python, standard library only |

## Repository layout

```text
EthicalAI/
├── README.md        ← you are here: index of projects
└── fairlens/        ← bias audit for automated decisions (see its README)
```

Each project is self-contained in its own folder with its own README, examples and tests.
