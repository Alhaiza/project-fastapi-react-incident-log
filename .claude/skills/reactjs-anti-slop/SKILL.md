---
name: reactjs-anti-slop
description: Anti-AI-slop discipline layer for React UI output — pre-emit self-critique, honest copy, no redrawn UI chrome, mandatory 4-viewport responsive check, roman headers, full interaction-state coverage, and a pre-handoff slop checklist. Adapted from the Hallmark design skill (github.com/Nutlope/hallmark), stripped of its free-form token/macrostructure generation since this project's tokens and component hierarchy are already locked by `design/[platform]/[theme]/DESIGN.md` and `reactjs-slicing-ui`.
---

## Skill: Anti-Slop Discipline

### Overview

This skill does not replace `reactjs-slicing-ui` or `reactjs-design-system` — it runs **alongside** them as a quality gate. Where those skills say *which token/folder/pattern* to use, this skill says *how to avoid the generic, templated "AI-slop" look* while staying inside those constraints.

Unlike the original Hallmark skill, this adaptation does **not**:
- invent new design tokens or `:root` palettes per build (tokens come only from the active `DESIGN.md` chain — see `reactjs-slicing-ui`)
- pick from a macrostructure catalog (layout composition comes only from the patterns already defined in `DESIGN.md` — card/panel/form/table)
- write a `.hallmark/log.json` project-memory file or a CSS stamp comment

It keeps the parts of Hallmark that are about **execution discipline**, not token/structure invention.

---

### When to Use

| Situation | Action |
|-----------|--------|
| About to emit a new page or component from `reactjs-slicing-ui` | Run Step 1 (pre-emit critique) before writing JSX |
| Component has interactive states (button, input, card action, nav item) | Apply the 8-state coverage rule (Step 3) |
| Writing any copy — headings, stat numbers, testimonials, labels | Apply the honest-copy rule (Step 2) |
| Building a marketing/mock/browser/phone preview | Apply the no-redrawn-chrome rule (Step 4) |
| Before marking any UI task done | Run the Slop Checklist (Step 6) |
| Building multiple pages/sections in the same session | Apply the diversification rule (Step 5) |

---

### Step 1 — Pre-emit Self-Critique (6 axes)

Before emitting a component or page, silently score the planned output 1–5 on each axis. If any axis scores below 3, revise before writing code — do not ship a first draft that fails its own critique.

| Axis | Question |
|------|----------|
| Philosophy | Does this composition serve the actual content/brief, or is it a generic filler layout? |
| Hierarchy | Is there one clear focal point per section, not three competing CTAs? |
| Execution | Does every element trace back to a real `DESIGN.md` token/pattern (see `reactjs-slicing-ui`)? |
| Specificity | Is copy/data specific to this domain, or could it be pasted into any other app unchanged? |
| Restraint | Are there unnecessary decorative elements (extra gradients, redundant icons, filler badges) that add no information? |
| Variety | Does this differ structurally from the last 1-2 sections/pages built in this session (see Step 5)? |

---

### Step 2 — Honest Copy (No Fabricated Data)

Never invent:
- Percentages, counts, or metrics not provided by the user/spec/API (`"+247% growth"`, `"10,000+ users"`)
- Testimonials, customer names, or quotes
- Fake review counts, star ratings, or "as seen in" logos

When real data isn't available yet:
- Use an explicit placeholder pattern (`—`, `N/A`, or a labeled skeleton/loading state), never a plausible-looking fake number
- Or restructure the section to not require a number at all

---

### Step 3 — Interaction-State Coverage

Any interactive primitive or module (button, input, card action, nav item, menu item) must have all applicable states styled through the active `DESIGN.md` tokens — not just default + hover:

`default · hover · focus-visible · active · disabled · loading · error · success`

Not every component needs all eight (a static badge has none; a form input needs default/focus/disabled/error at minimum) — but do not stop at `default` + `hover` when the component is form/action-bearing. Reuse shadcn's built-in state variants (`data-[state=]`, `aria-*`, `disabled:`) rather than hand-rolling new ones — see `reactjs-slicing-ui` Step 1c.

Do not animate `:focus-visible` ring appearance/disappearance — it must be instant for accessibility.

---

### Step 4 — No Redrawn UI Chrome

Do not fabricate fake OS/browser/app chrome to "frame" content:
- No hand-drawn browser tab bars, traffic-light buttons, or address bars around screenshots/mockups
- No fake phone bezels/notches around mobile previews unless the user explicitly asked for a device-frame mockup
- No fake code-editor window chrome around code blocks

If a frame is genuinely needed (e.g. a marketing device-mockup section), use a real image asset or existing wrapper component, not a hand-built CSS replica.

---

### Step 5 — Structural Diversification (within existing patterns)

Within one session, do not reuse the identical section rhythm back-to-back (e.g. every section = heading + 3-column icon grid). Vary which `DESIGN.md`-defined composition pattern each section uses (card grid vs. split panel vs. table/list vs. stat row), and vary emphasis (image-left vs. image-right, single-column vs. two-column) — without introducing patterns that don't exist in `DESIGN.md`.

This is a weaker, token-safe version of Hallmark's "macrostructure catalog" — diversify by *choosing among already-approved patterns*, never by inventing a new one ad hoc.

---

### Step 6 — Pre-Handoff Slop Checklist

Run before marking any UI task complete (in addition to the composition/token-conflict checks in `reactjs-slicing-ui` Steps 2.5, 7, 8):

- [ ] No hardcoded/fabricated metrics, testimonials, or counts (Step 2)
- [ ] All headings are roman weight — no `italic` on `h1`–`h6` (emphasis via font-weight/color/underline only)
- [ ] Every interactive element covers its required states, not just default/hover (Step 3)
- [ ] No hand-drawn browser/phone/IDE chrome (Step 4)
- [ ] Verified/reasoned through layout at 320px, 375px, 414px, and 768px widths — no clipped text, no overlapping elements, no two-line clickable text that should be one line
- [ ] No two consecutive sections/pages in this session share the same layout rhythm (Step 5)
- [ ] Every color/spacing/radius value traces to a `DESIGN.md` token — zero raw hex/px (already required by `reactjs-slicing-ui` Step 7, re-verify here)

Do not report the task as done until every box is true.
