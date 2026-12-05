# Secular Zen OS Playbook

![A calm tortoise resting beside a steaming teacup in 1990s black-and-white manga ink style](docs/assets/tortoise-zen.png)

A practical, secular synthesis of Zen Buddhism, contemplative practice, and modern cognitive and evolutionary psychology—built with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/) as an everyday operating system for meeting thoughts, emotions, relationships, work, and uncertainty.

> **Published site target:** [marijnio.github.io/tortoise-zen-playbook](https://marijnio.github.io/tortoise-zen-playbook/) *(configured in `mkdocs.yml`)*  
> **Universal EPUB target:** [secular-zen-os.epub](https://marijnio.github.io/tortoise-zen-playbook/downloads/secular-zen-os.epub) *(generated automatically alongside GitHub Pages)*

This project is an original synthesis rather than a religious manual or productivity hack. It reframes contemplative ideas and modern psychology as testable, grounded human practices—without requiring metaphysical belief or promising permanent bliss.

---

## Pedagogy & Reading Experience

Every core concept across all twelve chapters follows the **4-Step Concept Ladder** defined in [`STYLE_GUIDE.md`](STYLE_GUIDE.md):

1. **In Plain Language** — Introduces the human friction using an everyday metaphor before any specialist vocabulary appears.
2. **In Real Life** — Contrasts an automatic, reactive habit with a grounded response using concrete thoughts, dialogue, and physical sensations.
3. **Tradition & Under the Hood** — Names the formal concept, situates it within relevant contemplative traditions, and tucks historical context plus cognitive/neuroscience mechanics into collapsible drawers.
4. **Quiet Experiment & Glossary Links** — Offers 2–3 low-pressure observational prompts (`- [ ]`) for ordinary weekdays alongside inline hover tooltips.

### Built-In Web Book Features
- **Calm Editorial Palette:** Warm Ivory / Rice Paper (`#FAF8F5`) in Light Mode and Deep Sumi Ink (`#141413`) in Dark Mode, paired with Muted Moss (`#4A6B5D`) and Warm Bronze (`#B58338`) accents.
- **Auto-Linked Hover Tooltips:** 45 Japanese, Pali/Sanskrit, Tibetan, Taoist, and psychology terms are defined in [`includes/abbreviations.md`](includes/abbreviations.md) (each under 25 words and free of secondary jargon) and auto-appended across every chapter.
- **Visual Feedback Diagrams:** Minimalist Mermaid `flowchart` diagrams illustrating reactive vs. grounded loops in every chapter.

---

## Table of Contents

- [Home: Everyday Clarity Without the Dogma](docs/index.md)

### Part I: Seeing Clearly (Perception & Non-Judgment)
1. [Beginner's Mind & Unlearning](docs/part-1/ch01-beginners-mind.md)
2. [Breaking Rigid Thinking & Paradox](docs/part-1/ch02-paradox-and-rigid-thinking.md)

### Part II: Secular Grounding (Practice Over Dogma)
3. [Agnostic Practice & Living Now](docs/part-2/ch03-agnostic-practice.md)
4. [Non-Duality & The Illusion of Control](docs/part-2/ch04-non-duality-and-control.md)

### Part III: The Mind's Wiring (Thoughts, Craving & Biology)
5. [Evolutionary Traps & Craving](docs/part-3/ch05-evolutionary-traps.md)
6. [Opening the Hand of Thought](docs/part-3/ch06-opening-the-hand-of-thought.md)

### Part IV: Friction & Difficulty (Relationships, Work & Breakdown)
7. [Everyday Reactivity in Love & Work](docs/part-4/ch07-everyday-reactivity.md)
8. [When Things Fall Apart: Groundlessness & Fear](docs/part-4/ch08-when-things-fall-apart.md)
9. [The Anti-Guru Reality Check](docs/part-4/ch09-anti-guru-reality-check.md)

### Part V: Compassionate Action & Daily Rhythm
10. [Ethical Clarity & Deep Listening](docs/part-5/ch10-ethical-clarity-and-listening.md)
11. [Working with Narrative & Self-Deception](docs/part-5/ch11-narrative-and-self-deception.md)
12. [The Unified Daily & Weekly Practice Loop](docs/part-5/ch12-unified-practice-loop.md)

- [Plain-Language Glossary (45 Terms)](docs/glossary.md)

---

## Repository Structure

```text
.
├── mkdocs.yml                  # MkDocs Material configuration, extensions, and navigation
├── STYLE_GUIDE.md              # Editorial voice, 4-Step Ladder, visual, and hygiene rules
├── scripts/
│   └── build_epub.py           # Universal EPUB 3 + NCX builder (portrait diagrams & cover)
├── includes/
│   └── abbreviations.md        # 45 plain-language tooltip definitions (<25 words each)
└── docs/
    ├── index.md                # Web-book introduction, architecture map, and disclaimer
    ├── glossary.md             # Alphabetical 45-term reference linked to chapters
    ├── assets/
    │   └── tortoise-zen.png    # 90s black-and-white manga tortoise illustration
    ├── stylesheets/
    │   └── extra.css           # Light/Dark editorial palette and custom ladder styling
    ├── part-1/                 # Chapters 1–2: Seeing Clearly
    ├── part-2/                 # Chapters 3–4: Secular Grounding
    ├── part-3/                 # Chapters 5–6: The Mind's Wiring
    ├── part-4/                 # Chapters 7–9: Friction & Difficulty
    └── part-5/                 # Chapters 10–12: Compassionate Action & Daily Rhythm
```

---

## Getting Started

### 1. Create a Virtual Environment & Install MkDocs Material

Using `uv` (recommended):

```bash
uv venv .venv
uv pip install --python .venv/bin/python mkdocs-material
```

Or with standard `python3`:

```bash
python3 -m venv .venv
.venv/bin/pip install mkdocs-material
```

### 2. Preview Locally

```bash
.venv/bin/mkdocs serve
```

Open the local URL printed in your terminal (typically `http://127.0.0.1:8000`) to browse with live reload.

### 3. Build & Verify (Strict Mode)

```bash
.venv/bin/mkdocs build --strict
```

All internal links, glossary abbreviations, admonitions, task lists, and Mermaid blocks must pass with zero warnings.

### 4. Build the Universal EPUB (Optional)

Install `Pillow` in `.venv` and `@mermaid-js/mermaid-cli` (`mmdc`) for portrait diagram rendering:

```bash
uv pip install --python .venv/bin/python pillow
npm install --prefix /tmp/mermaid-cli @mermaid-js/mermaid-cli@11
.venv/bin/python scripts/build_epub.py --output site/downloads/secular-zen-os.epub --mmdc /tmp/mermaid-cli/node_modules/.bin/mmdc
```

### 5. Deploy to GitHub Pages (Optional)

```bash
.venv/bin/mkdocs gh-deploy --strict
```

---

## Copyright, Originality & Editorial Standards

All prose in this repository is newly written original synthesis governed by [`STYLE_GUIDE.md`](STYLE_GUIDE.md). Local build artifacts and working directories (`site/`, `.venv/`, etc.) are excluded via `.gitignore`.

---

## Editorial & Wellbeing Disclaimer

> **Note:** This text is an AI-assisted editorial synthesis created for educational and philosophical reflection. It does not constitute medical, psychiatric, or clinical therapy advice, and is not a substitute for professional mental health care.
