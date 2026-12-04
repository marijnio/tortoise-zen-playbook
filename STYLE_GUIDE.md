# Editorial & Technical Style Guide

This document governs tone, pedagogical structure, formatting, and repository hygiene for the web book. Every generated chapter and glossary entry must strictly comply with these rules.

---

## 1. Voice, Tone & Philosophical Guardrails

* **Grounded, Warm & Clear:** Write like an intelligent, candid friend who practices daily—never like a guru, mystic, or corporate productivity coach.
* **Secular & Non-Dogmatic:** Present ideas as testable human experiences rather than metaphysical beliefs. Do not require belief in karma, rebirth, or supernatural states.
* **Anti-"Spiritual Hustle":** Never frame Zen or mindfulness as a life-hack to maximize output, suppress negative emotions, or achieve permanent bliss. Emphasize changing one's *relationship* to discomfort rather than eliminating discomfort.
* **Respect Tradition Nuance:** Clearly attribute ideas to their lineage or perspective when relevant (e.g., Sōtō Zen, Rinzai parables, Secular Buddhism, Tibetan-rooted teachings, or evolutionary psychology) rather than flattening all 10 books into one uniform voice.
* **Concrete Over Abstract:** Replace vague spiritual clichés ("be one with the universe," "raise your vibration") with observable physical and psychological behaviors ("notice your shoulders tensing before you reply to an email").

---

## 2. The 4-Step Concept Ladder (Mandatory Chapter Structure)

Every major concept in a chapter must progress through these four steps in exact order:

### Step 1: In Plain Language (Warm Stone / Amber Admonition)
* **Format:** `!!! tip "In Plain Language"`
* **Purpose:** Introduce the human problem using an everyday metaphor or familiar situation *before* using any Buddhist, Japanese, or psychological jargon.
* **Length:** 1–2 short paragraphs.

### Step 2: In Real Life (Sage / Moss Admonition)
* **Format:** `!!! example "In Real Life"`
* **Purpose:** Show a concrete, specific lived scenario (a tense meeting, an argument with a partner, a sleepless night, doomscrolling) contrasting an automatic, ego-driven reaction with a grounded, attentive response.
* **Rule:** Use specific dialogue, thoughts, and bodily sensations—never abstract summaries.

### Step 3: Tradition & Under the Hood (Official Term + Collapsible Drawers)
* **Purpose:** Name the official term, cite which of the 10 source books/authors illuminate it, and tuck deeper philosophical or scientific context off the main reading path using collapsible MkDocs Material blocks:
  * `??? info "Tradition & Source Context"` — Historical background, translation nuance (e.g., Pali/Sanskrit/Japanese terms), or how two authors in the corpus approach the idea differently.
  * `??? note "Under the Hood: Psychology & Brain"` — Evolutionary psychology, cognitive bias, or nervous-system mechanics explaining *why* the mind behaves this way.

### Step 4: Quiet Experiment & Glossary Links
* **Format:** Markdown task lists (`- [ ]`) paired with inline tooltip-enabled terms.
* **Purpose:** Offer 2–3 low-pressure, observational experiments for daily life—framed as *things to notice*, not rigid pass/fail rules.
  * *Good:* `- [ ] **The 3-Second Gap:** Next time you feel the urge to defend yourself in a conversation, pause for one full exhale before speaking.`
  * *Bad:* `- [ ] Eliminate all anger and judgment during every conversation today.`

---

## 3. MkDocs Material Formatting & Visual Rules

* **Theme Palette:** Calm editorial contrast—Warm Ivory / Rice Paper (`#FAF8F5`) in Light Mode and Deep Sumi Ink (`#141413`) in Dark Mode, with muted Moss (`#4A6B5D`) and Warm Bronze (`#B58338`) accents.
* **Mermaid Diagrams:** Use clean, minimalist flowcharts (`flowchart LR` or `flowchart TD`) to illustrate mental feedback loops (e.g., *Trigger -> Story -> Craving -> Suffering* vs. *Trigger -> Sensation -> Pause -> Choice*).
* **Glossary & Hover Tooltips:**
  * Every foreign, philosophical, or psychological term introduced in the book must be defined in `docs/glossary.md` and registered in `includes/abbreviations.md` (`*[Term]: Short plain-language definition.`).
  * Keep tooltip definitions under 25 words and completely free of secondary jargon.
* **Strict Build Compliance:** All internal links, footnotes, images, and abbreviations must pass `mkdocs build --strict` with zero broken references.

---

## 4. Copyright, Synthesis & Repository Hygiene

* **Original Synthesis Only:** All prose must be newly written synthesis. Never paste multi-sentence excerpts or proprietary structures directly from the source books.
* **Gitignored Raw Materials:** Raw source files (`sources/`), extracted text (`extracted/`), and working research notes (`briefs/`) must remain listed in `.gitignore` and never be committed or deployed.
* **Editorial & Wellbeing Disclaimer:** Include a clear note in `README.md` and the book's introduction stating that the text is an AI-assisted synthesis for educational and philosophical reflection, and does not constitute medical, psychiatric, or clinical therapy advice.