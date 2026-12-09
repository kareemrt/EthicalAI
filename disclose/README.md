<div align="center">

# Disclose

**Check that AI-generated images say they are AI-generated, and fix the ones that don't.**

![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776ab)
![Dependencies: none](https://img.shields.io/badge/dependencies-none-2ea44f)
![Tests: 16 passing](https://img.shields.io/badge/tests-16%20passing-2ea44f)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)

<img src="docs/scan.svg" alt="disclose scan output: two labelled files, two unlabelled, one conflict, one declared not AI, one with no signal" width="760">

</div>

---

## The problem

Synthetic images are everywhere, and people can no longer tell them from photos by eye. The fix the industry and regulators settled on is the **machine-readable label**: a small piece of metadata inside the file that says "this was made with AI".

- The **EU AI Act, Article 50**, requires providers of generative AI to mark outputs "in a machine-readable format and detectable as artificially generated" (applying from August 2026), and requires deployers to disclose deepfakes.
- **California's AI Transparency Act (SB 942)** asks for similar embedded disclosures.
- Large platforms read **IPTC Digital Source Type** and **C2PA** metadata to show "AI info" notices to viewers.

The labels get lost in practice:

| What happens | Result |
|---|---|
| Local open-source tools (Stable Diffusion UIs, ComfyUI) write their prompt and settings, but no label | AI image, **no disclosure** |
| A photo gets generative fill, but its old "digital capture" label stays | label **contradicts** the image |
| A CMS, resize step or export strips metadata | the label **disappears** |
| Nobody checks before publishing | the newsroom, brand or agency is out of compliance and the audience is misled |

Teams have no simple, offline way to answer one question before they publish: *does every AI image we ship carry an honest label?*

## What Disclose does

1. **Scan.** It reads PNG, JPEG and WebP metadata and reports, for each file, whether it is **labelled**, **unlabelled**, **conflicting**, or impossible to judge, with the evidence behind each call.
2. **Gate.** Exit codes and `--expect-ai` let it block a CI job, CMS upload hook or asset pipeline when an AI image would ship without a label.
3. **Fix.** `disclose label` writes the standard IPTC label into the file, keeps all other metadata, and doesn't touch a pixel.

It is a single small Python package with **no dependencies**. It runs offline and sends no images anywhere.

## Quick start

```bash
cd disclose
pip install .                    # or run in place with: python -m disclose ...

disclose scan path/to/images     # table of verdicts, exit code 2 if anything fails
disclose scan assets/ -v         # show the evidence behind each verdict
disclose label render.png --tool "Stable Diffusion XL"   # writes render.labelled.png
```

Try it on the bundled samples:

```bash
python -m disclose scan examples/images -v
```

## Verdicts

| Verdict | Meaning | Fails a scan? |
|---|---|---|
| ✔ `labelled` | Declared AI-made (IPTC type such as `trainedAlgorithmicMedia`, in XMP or in a C2PA manifest) | no |
| • `declared-not-ai` | Labelled as camera or human work, and no AI traces found | only with `--expect-ai` |
| ? `no-signal` | No label and no traces. Metadata may have been stripped. | only with `--expect-ai` |
| ✘ `unlabelled` | AI traces (generator name, SD parameters, ComfyUI graph…) but **no AI label** | **yes** |
| ! `conflict` | Label says camera or human, traces say AI | **yes** |

Use `--expect-ai` on folders you *know* are AI output (a marketing asset library, a generator's output directory). There, anything that isn't `labelled` fails, because a missing label is itself the bug.

## How it works

```mermaid
flowchart LR
    A[image file] --> B[containers.py<br/>walk PNG chunks / JPEG segments / WebP RIFF]
    B --> C[Metadata<br/>XMP · text fields · EXIF · C2PA bytes]
    C --> D{signals.py}
    D -->|labels| E[IPTC Digital Source Type<br/>C2PA manifest present]
    D -->|traces| F[generator names · SD parameters<br/>ComfyUI workflow · InvokeAI data]
    E & F --> G[Finding<br/>verdict + evidence]
    G --> H[report.py<br/>table · JSON · Markdown]
    G --> I[cli.py<br/>exit code 0 / 2]
```

Disclose weighs two kinds of evidence:

- **Labels** are deliberate declarations: the IPTC `DigitalSourceType` URI, and C2PA manifests (which can carry the same URI inside them).
- **Traces** are fingerprints generators leave behind without meaning to: `Software: Midjourney`, a PNG `parameters` block with `Steps:` and `Sampler:`, a ComfyUI node graph.

A trace with no label is exactly what slips through today, and it is what Disclose flags.

<p align="center"><img src="docs/anatomy.svg" alt="Diagram of PNG, JPEG and WebP structure showing which blocks hold labels and which hold traces" width="760"></p>

```mermaid
flowchart TD
    S{AI source type declared?} -->|yes| L[✔ labelled]
    S -->|no| T{AI traces found?}
    T -->|yes| D{any source type declared?}
    D -->|yes, non-AI| C[! conflict]
    D -->|no| U[✘ unlabelled]
    T -->|no| N{any source type declared?}
    N -->|yes| H[• declared-not-ai]
    N -->|no| Q[? no-signal]
```

## Adding labels

```bash
disclose label hero.png                                  # -> hero.labelled.png
disclose label *.jpg --in-place --tool "Adobe Firefly"   # label many files where they are
disclose label edit.jpg --type compositeWithTrainedAlgorithmicMedia -o edit-out.jpg
disclose types                                           # list every IPTC source type
```

What `label` writes is the standard XMP property that platforms and photo tools already read:

```xml
<rdf:Description rdf:about=""
  xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/"
  Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"
  Iptc4xmpExt:AISystemUsed="Stable Diffusion XL"/>
```

- If the file already has XMP, the label is **merged in** and other fields (creator, rights…) are kept.
- If it already has a source type, the value is **replaced**, so you never get two that disagree.
- Files carrying a **C2PA manifest are skipped by default**, because editing the bytes would break the manifest's signature. Re-sign them with your C2PA tool instead, or pass `--force`.

## Use it in a pipeline

**GitHub Actions** (fail the build if an AI image ships without a label):

```yaml
- uses: actions/setup-python@v5
  with: { python-version: "3.12" }
- run: pip install ./disclose
- run: disclose scan public/images --markdown disclosure-report.md
- run: disclose scan public/images/generated --expect-ai
```

**Python:**

```python
from disclose import scan_file

finding = scan_file("hero.png")
if finding.verdict in ("unlabelled", "conflict"):
    raise SystemExit(f"{finding.path}: {finding.evidence}")
```

**Outputs:** a terminal table (default), `--json` for machines, and `--markdown FILE` for an audit record you can attach to a compliance file. See [`examples/report.md`](examples/report.md).

| Exit code | Meaning |
|---|---|
| `0` | every file passes |
| `2` | at least one file is `unlabelled` or `conflict` (or not `labelled` under `--expect-ai`) |
| `1` | usage error, or a file could not be read |

## Codebase structure

```
disclose/
├── README.md               you are here
├── pyproject.toml          packaging; installs the `disclose` command, no dependencies
├── disclose/               the package (~600 lines, docstrings included)
│   ├── __init__.py         version + scan_file() convenience API
│   ├── __main__.py         enables `python -m disclose`
│   ├── containers.py       byte level: find and rewrite metadata in PNG / JPEG / WebP
│   ├── xmp.py              build or merge the XMP packet holding the IPTC label
│   ├── signals.py          judgement: labels + traces → Finding(verdict, evidence)
│   ├── report.py           presentation: terminal table, JSON, Markdown
│   └── cli.py              argparse front end: scan · label · types
├── examples/
│   ├── make_samples.py     rebuilds the sample images from scratch (stdlib only)
│   ├── images/             seven tiny images, one per real-world situation
│   └── report.md           a Markdown audit report generated from the samples
├── docs/
│   ├── make_screenshot.py  renders docs/scan.svg from a real scan
│   ├── scan.svg            README hero image
│   └── anatomy.svg         where labels and traces live in each format
└── tests/
    └── test_disclose.py    16 unit + end-to-end tests (unittest, no extra tools)
```

The modules form a one-way pipeline, and each layer only knows about the one below it:

| Layer | Module | Knows about | Never does |
|---|---|---|---|
| Bytes | `containers.py` | file formats | interpret meaning |
| Vocabulary | `xmp.py` | IPTC XMP syntax | touch files |
| Judgement | `signals.py` | labels, generators, verdict rules | print or exit |
| Presentation | `report.py` | formatting | make decisions |
| Interface | `cli.py` | arguments, exit codes | parse bytes |

**Common changes:**

- *A new generator to recognise:* add one `(name, regex)` line to `GENERATORS` in `signals.py`.
- *A new tool-specific text chunk:* add a check in `signals._traces`.
- *A new file format:* add a `_read_<fmt>` function in `containers.py` and register it in `read()`.

## Sample gallery

The images in `examples/images/` are tiny (8–16 px) but structurally real, and each one reproduces a situation from the field:

| File | Situation | Verdict |
|---|---|---|
| `sd_render.png` | Fresh out of a Stable Diffusion UI: prompt and settings embedded, no label | ✘ unlabelled |
| `sd_render.labelled.png` | The same file after `disclose label` | ✔ labelled |
| `comfy_poster.png` | ComfyUI export with a compressed workflow graph | ✘ unlabelled |
| `campaign_hero.jpg` | Commercial generator output with an AI label in a C2PA manifest* | ✔ labelled |
| `newsroom_photo.jpg` | Camera photo labelled `digitalCapture` | • declared-not-ai |
| `retouched_portrait.jpg` | Generative fill applied, label still says `digitalCapture` | ! conflict |
| `screenshot.png` | All metadata stripped | ? no-signal |

<sub>*A mock, unsigned manifest built for the demo. Rebuild every sample with `python examples/make_samples.py`.</sub>

## Limitations (read these)

- **It reads metadata, not pixels.** Disclose doesn't try to tell AI images apart by how they look. Pixel classifiers are unreliable and unexplainable. A file with stripped metadata gets `no-signal`, which is **not** proof that a person made it.
- **It doesn't verify C2PA signatures.** It detects a manifest and reads the source type inside it. To verify one cryptographically, use the official `c2patool`.
- **Traces can be forged or removed.** This is a compliance and hygiene tool for honest publishers, not a forensic tool against adversaries.
- **It labels PNG and JPEG only.** It can scan WebP but not write labels into it yet.
- **It ignores invisible watermarks** (such as SynthID). Detecting those needs the vendor's own detector.

## Roadmap

- WebP, AVIF and HEIC labelling
- IPTC-IIM (APP13) and XMP sidecar (`.xmp`) support
- Optional C2PA signature verification when `c2patool` is installed
- A pre-commit hook definition

## Development

```bash
python -m unittest discover -s tests      # 16 tests, under 0.1 s
python examples/make_samples.py           # rebuild sample images
python docs/make_screenshot.py            # refresh the README screenshot
```

No linters, frameworks or network access are needed. Everything is in the Python standard library.

## License

MIT
