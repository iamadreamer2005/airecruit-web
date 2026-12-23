---
name: impeccable
description: The missing design vocabulary for agents (distilled from pbakaus/impeccable). Named design passes, enforced anti-patterns, and design-system respect for impeccable frontend design. Use when designing, auditing, or polishing any UI.
---

# Impeccable ??? The Missing Design Vocabulary for Agents

> Distilled from pbakaus/impeccable (github.com/pbakaus/impeccable, impeccable.style). The original ships 22 command skills; this is the operational core, condensed for offline use.

## Core Beliefs

1. **Respect the design system.** Inherit the project's tokens, components, and conventions instead of overwriting them. New work fits the system, not the model's defaults. Before touching a pixel, scan the codebase: tokens (colors, font sizes, spacing), component inventory, and any DESIGN.md brand rules.
2. **Context before aesthetics.** Read project context first (PRODUCT.md ??? what the product is and who it's for; DESIGN.md ??? brand surfaces vs product surfaces) before making design choices. A dashboard for accountants and a landing page for a game studio get different treatments from the same prompt.
3. **Lifecycle, not one-shot "improve".** Use distinct named passes for different jobs. Never polish a layout you haven't audited; polish compounds broken hierarchy.
4. **Anti-patterns are enforced, not suggested.** Generic AI layouts are the fastest way to make a shipped product look unfinished. Refuse the defaults.

## Named Passes (the command vocabulary)

| Command | Purpose |
| --- | --- |
| `craft` | Build new UI from scratch, matched to the existing system |
| `shape` | Information architecture and layout structure |
| `arrange` | Spatial organization, alignment, rhythm, grouping |
| `typeset` | Typography: hierarchy, scale, measure, pairing |
| `colorize` | Color: palette, contrast, semantic color discipline |
| `audit` | Find problems: hierarchy gaps, UX breaks, visual noise ??? diagnose before fixing |
| `polish` | Finishing passes: spacing, alignment, states, details that make it feel finished |
| `harden` | Make it production-solid: states, edge cases, empty/loading/error, responsive, a11y |
| `bolder` / `quieter` | Two halves of voice. Loud or restrained, never neutral. Push the design's personality up or down |
| `distill` | Cut. Remove decoration that doesn't earn its place; reduce to essentials |
| `animate` | Motion with restraint and purpose (see motion rules) |
| `delight` | Add crafted micro-interactions where they genuinely reward |
| `normalize` | Make inconsistent patterns consistent across surfaces |
| `optimize` | Performance and rendering quality |
| `extract` | Pull reusable components/tokens out of repeated markup |
| `clarify` | Make copy and labels precise and human |
| `critique` | Score the interface against heuristics and personas |
| `onboard` | Design first-run and empty-state experiences |
| `overdrive` | Push a single dramatic moment (hero, signature interaction) |
| `adapt` | Responsive adaptation across breakpoints |
| `teach-impeccable` | Write PRODUCT.md / DESIGN.md context for a project |
| `frontend-design` | The core design-language skill (anthropics-derived): color & contrast, interaction, motion, responsive, spatial, typography, UX writing |

## Workflow Discipline

1. **Read context first** (PRODUCT.md, DESIGN.md, existing tokens/components). If neither context file exists and you're asked for a design pass, offer to run the `teach` pass first.
2. **Audit before polishing.** Find hierarchy and UX gaps first; polishing a broken layout wastes tokens.
3. **One pass per request** unless asked for a full lifecycle. Name the pass you're running.
4. **Match the register.** Brand surfaces (landing, marketing) and product surfaces (dashboards, tools) are routed differently. Never let marketing garnish leak into a data-dense tool.

## Enforced Anti-Patterns (the bans)

- **No glassmorphism as a default.** Frosted-glass cards are not a design system. Use solid surfaces, 1px borders, and subtle elevation.
- **No gradient text.** Headlines are solid ink; gradients cheapen type and hurt contrast.
- **No side-stripe borders.** The colored 3px left bar on cards/lists is a clich?? ??? use full-bleed borders or nothing.
- **No generic AI cards everywhere.** Not everything is a card. Use `border-t` / `divide-y` / negative space to group data.
- **No neon/outer glows, no purple-blue "AI" gradients, no drop-shadow on text.**
- **No centered hero + 3-equal-column feature rows by default.**
- **No pure black (`#000`), no default shadows on everything ??? use tinted, diffused shadows sparingly.**
- **No `transition: all`; no `scale(0)` entrances; no `ease-in` on UI; nothing over 300ms for interface motion** (see emil-design-eng for the motion framework).
- **No unexplained dark mode or light mode switch** ??? match the existing system.

## Polish & Harden Checklist

- [ ] Every interactive element has hover, focus, active, and disabled states; `:active` gives tactile feedback (scale 0.97-0.98).
- [ ] Empty states, loading states, and error states exist and are composed, not afterthoughts.
- [ ] Type scale is a deliberate system: display / title / body / caption with tight tracking on display.
- [ ] One accent color, saturation < 80%, used consistently; semantic colors (success/warn/danger) reserved for meaning.
- [ ] Numbers in data contexts use tabular or mono figures.
- [ ] Spacing follows a token scale; alignment is mathematically exact.
- [ ] Motion: transform/opacity only, custom easings, < 300ms, `prefers-reduced-motion` respected, hovers gated to `(hover: hover) and (pointer: fine)`.
- [ ] Responsive collapse is strict: asymmetric desktop layouts fall back to single-column on mobile without horizontal scroll.
- [ ] Contrast passes for body text and accents; focus-visible rings exist for keyboard users.