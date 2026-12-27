# SynthKitchen Studio — MONTAGE Edition Design System

<!-- SynthKitchen Studio | design system | source signature: sks-design-system-v1 -->

## 1. Brand Identity & Legal Guardrails

- **Product Name:** `SynthKitchen Studio`
- **Edition:** `MONTAGE Edition`
- **Tagline:** `Create. Blend. Refine. Play.`
- **Affiliation:** Independent workstation UI built on top of `SoundMondo_Bridge`. Not affiliated with, endorsed by, or an official product of Yamaha Corporation.
- **Asset Rules:**
  - Original geometric wordmark / minimal vector mark only (inline SVG, monochrome/accent geometric key-wave motif).
  - Zero proprietary Yamaha logos, icons, product imagery, or copied panel graphics.
  - Zero bundled samples, preset captures, or converter binaries.
  - Visual direction is inspired by dark charcoal / brushed metallic-gray professional synthesizer workstations with restrained blue backlit button illumination.

---

## 2. Core Principles

1. **Workstation Ergonomics (Desktop-First):** Full-viewport-height shell (`100dvh`) with permanent left navigation rail and independent scrolling workspace. No horizontal global header above the sidebar.
2. **Every Pixel Works:** Compact spacing, clean horizontal seams, dense readable lists, and zero decorative filler cards or pulsing status badges.
3. **Truthful Hardware & Audio State:** Never simulate live meters, dB values, peak hold bars, MIDI connections, or DSP activity. Unimplemented features (`ESP`, live audio engine, `Sound Match`, `Editor`) are labeled explicitly as **Unavailable** or **Planned**.
4. **Architecture Accuracy:** Visually reflect real hardware capacity (`16 Parts` total, up to `8` simultaneously keyboard-controlled) while clearly distinguishing hardware capacity from current conversion coverage (`MODX AWM2 Parts 1–8` guarded gate; exact reviewed native SHA-256 captures).
5. **Local-First & Offline-Safe:** Zero external font CDNs, tracking scripts, or remote CSS dependencies. Respect `bridge.py`'s strict local-only route allowlist and `Referrer-Policy: no-referrer`.
6. **Zero Regression Contract:** Preserve every existing DOM ID, `builder.js` / `midi_preview.js` hook, sandboxed converter iframe, and the Node VM extraction pattern for the first `<script>` block in `index.html`.

---

## 3. Color Tokens

All UI surfaces use a calibrated dark charcoal / metallic-gray progression with restrained backlit-blue accents.

### Surfaces & Borders

| Token | Value | Usage |
| --- | --- | --- |
| `--bg-recess` | `#0d0f12` | Deep recessed wells, offline meter troughs, input tracks |
| `--bg-chassis` | `#121519` | Sidebar base bottom, structural outer frame |
| `--bg-sidebar-top` | `#1b1f26` | Sidebar vertical metallic sheen top |
| `--bg-workspace` | `#16191e` | Main scrolling workspace backdrop |
| `--bg-panel` | `#1d2128` | Standard module panels and section cards |
| `--bg-panel-elev` | `#232831` | Elevated cards, list rows hover, button fills |
| `--bg-control` | `#272d37` | Secondary interactive buttons, inputs, selects |
| `--bg-control-hover` | `#303744` | Hover state for neutral buttons/controls |
| `--border-subtle` | `#2b313c` | Internal row dividers and subtle rules |
| `--border-default` | `#353c49` | Panel frames, inputs, control outlines |
| `--border-strong` | `#434c5c` | Structural rail seam, active hover border |
| `--highlight-top` | `rgba(255, 255, 255, 0.055)` | Brushed metallic top inner bevel |

### Typography

| Token | Value | Usage |
| --- | --- | --- |
| `--text-primary` | `#edf1f7` | Headings, active labels, primary values |
| `--text-secondary` | `#b3bccb` | Body copy, descriptions, parameter names |
| `--text-muted` | `#7d8798` | Subtitles, indices, unavailable labels, hints |
| `--text-on-accent` | `#f5f9ff` | Label text on illuminated blue buttons |

### Blue Illumination & Semantic Status

| Token | Value | Usage |
| --- | --- | --- |
| `--accent-blue` | `#256fc4` | Primary active button & interactive emphasis |
| `--accent-blue-top` | `#2c7ed8` | Top bevel gradient stop on illuminated button |
| `--accent-blue-bottom` | `#1b569c` | Bottom gradient stop on illuminated button |
| `--accent-blue-edge` | `#529cf2` | Crisp outer/indicator accent hairline |
| `--accent-blue-text` | `#84beff` | Links, active metadata labels |
| `--accent-blue-soft` | `rgba(37, 111, 196, 0.16)` | Subtle selected row tint or info callout fill |
| `--focus-ring` | `rgba(82, 156, 242, 0.55)` | Keyboard `:focus-visible` outline |
| `--status-ok` | `#49b37d` | Confirmed / verified / actually connected state only |
| `--status-warn` | `#d6a34a` | Experimental, hardware test pending, caution notice |
| `--status-error` | `#dc6868` | Rejected input, checksum error, disconnected fault |
| `--status-off` | `#6b7585` | Unavailable, planned, or inactive hardware slot |

---

## 4. Typography

- **UI Sans:** `'Inter', 'SF Pro Text', 'Segoe UI', system-ui, -apple-system, sans-serif`
- **Technical Mono:** `'JetBrains Mono', 'SF Mono', 'Fira Code', ui-monospace, SFMono-Regular, monospace`
- **Scale:**
  - Brand wordmark: `14px` bold, tight tracking (`-0.01em`), edition tag `10px` uppercase (`0.1em` tracking).
  - View title (`<h1>` / view `<h2>`): `20px` semibold, `-0.02em` tracking.
  - Panel heading (`<h3>`): `13px` semibold, uppercase optional (`0.04em` tracking) for workstation section headers.
  - Body / row title: `13px` (`1.45` line height).
  - Compact metadata / hints: `11.5px` (`1.4` line height).
  - Numeric readouts / Part indices / slider values: `font-variant-numeric: tabular-nums`.

---

## 5. Layout & Shell Geometry

```
+----------------------+-------------------------------------------+
| [Logo] SynthKitchen  |  Workspace (ONLY scrollable region)       |
| MONTAGE Edition      |  overflow-y: auto; overflow-x: hidden     |
| Create.Blend.Refine. |                                           |
+----------------------+  Active View Content                      |
| 1. Home              |  (Home | Bridge | Designer | Sound Match  |
|----------------------|   | Editor | Library | Settings)          |
| 2. Bridge            |                                           |
|----------------------|                                           |
| 3. Designer          |                                           |
|----------------------|                                           |
| 4. Sound Match       |                                           |
|----------------------|                                           |
| 5. Editor            |                                           |
|----------------------|                                           |
| 6. Library           |                                           |
+----------------------+                                           |
| Settings             |                                           |
| MIDI: Not connected  |                                           |
| Audio: Unavailable   |                                           |
+----------------------+-------------------------------------------+
  232px fixed width        minmax(0, 1fr) flexible workspace
  Full 100dvh height       No global horizontal header above rail
```

### Strict Rules

- `html, body` lock viewport (`height: 100%; overflow: hidden`) so only `.workspace` scrolls.
- `.sidebar` is a full-height flex column (`height: 100%; min-height: 0`).
- `.sidebar-brand` is fixed (`flex: 0 0 auto`) at the top.
- `.sidebar-nav` uses `flex: 1 1 0; min-height: 0; display: grid; grid-template-rows: repeat(6, 1fr); gap: 0;`.
- Exactly **6 equal vertically expanding buttons** fill every available pixel between branding and bottom controls:
  1. `Home`
  2. `Bridge`
  3. `Designer`
  4. `Sound Match`
  5. `Editor`
  6. `Library`
- Every button spans `100%` width and `100%` of its grid row height; the **entire button surface is clickable**.
- `.sidebar-footer` is fixed (`flex: 0 0 auto`) at the bottom, housing:
  - Fixed `Settings` button (illuminated blue when Settings view is active).
  - Truthful Hardware / MIDI & Audio Engine status strip (clickable shortcut to `Settings`).
- Short desktop viewports (`max-height: 700px`): compact padding on brand, nav subtitles hidden when extremely tight (`max-height: 580px`) so all 6 buttons remain completely unclipped and readable.

- At widths up to 640px the rail narrows to 104px. The six labels remain visible, forms stack and the workspace scrolls independently. Short landscape screens use compact text controls.
- The footer mirrors Web MIDI permission and port selection. The model and Port 1 label describe the browser selection only. It cannot establish physical device identity or successful recall.

---

## 6. Interactive States & Component Patterns

### Illuminated Navigation Buttons
- **Default:** Dark charcoal gradient with subtle horizontal seam divider, crisp white-muted label, muted subtitle/status tag (`Planned` / `Unavailable` subtly tagged where applicable).
- **Hover:** Slightly lifted metallic gray fill with subtle blue tint on left indicator rail.
- **Active (`aria-current="page"`):** Backlit workstation blue vertical gradient (`--accent-blue-top` → `--accent-blue-bottom`), `3px` crisp left edge bar (`--accent-blue-edge`), subtle inner top highlight, high-contrast `#f5f9ff` label text.
- **Focus-visible:** Clean `2px` inset blue focus ring inside the button surface (never clipped by `overflow: hidden`).

### Status Badges (Truthful States Only)
- `SUPPORTED` — muted blue-gray chip.
- `EXPERIMENTAL` — subtle amber tint (`--status-warn`), used for guarded Sync & draft mixer.
- `PLANNED` — neutral dark gray outline (`--status-off`), used for Sound Match & Editor.
- `UNAVAILABLE` — neutral recessed well (`--status-off`), used for ESP / live audio engine / meters.

### Forms, Lists & Action Rows
- Dense horizontal list rows (`#sounds li`, `#collection li`) with clear title + model/ID metadata on the left and aligned action controls on the right.
- Primary action buttons use the calibrated workstation blue; destructive/secondary actions (`Clear all`, `Remove`, `Disconnect`) remain neutral metallic charcoal with clear hover border contrast.
- Disabled controls (`Sync` on unsupported models, unavailable actions) use reduced opacity (`0.48`) and `cursor: not-allowed` with truthful `title` hints.

### Sound Designer & MIDI Controls
- `#designer-panel` displays part strips inside `.designer-grid` with crisp tabular `output` readouts and blue-accented range faders (`accent-color: var(--accent-blue)`).
- `#midi-panel` resides canonically inside the **Settings** view so hardware port setup, capture, readback, and safety guards stay grouped in one controlled location; when `midi_preview.js` programmatically sets `panel.open = true` during Sync/Audition flows, the shell navigation script switches smoothly to `Settings` so audition controls are always visible.

---

## 7. Technical Integration Contract

Because unmodified `bridge.py` serves only `/`, `/builder.js`, `/midi_preview.js`, `/forge`, `/forge-merge`, and `/api/*`:
- All CSS lives inline inside `<style>` in `index.html`.
- The **first** `<script>` tag (bare `<script>` with no attributes) contains the original core Bridge script so existing Node VM tests (`html.match(/<script>([\s\S]*?)<\/script>/)[1]`) continue to match cleanly without pulling in shell DOM dependencies.
- Independent shell navigation logic lives in a **second** `<script id="shell-nav-script">` placed after `builder.js` and `midi_preview.js`.

### Preserved DOM IDs
`forge`, `merge-frame`, `midi-panel`, `midi-status`, `midi-connect`, `midi-disconnect`, `midi-in`, `midi-out`, `search`, `user-id`, `find`, `preview`, `preview-title`, `performance-search`, `performance-id`, `status`, `sounds`, `prev`, `next`, `library-builder`, `library-title`, `collection-name`, `local-syx`, `export-library`, `clear-library`, `library-status`, `collection`, `designer-panel`, `designer-title`, `designer-content`, `designer-status`.

---

## 8. Accessibility & Motion

- Landmarks: `<aside>` / `<nav aria-label="Workspace navigation">` sidebar, `<main class="workspace">` content region.
- Selected navigation button exposes `aria-current="page"`.
- Live regions preserved verbatim (`#status`, `#library-status`, `#designer-status`, `#midi-status`, dynamically created `role="status"` elements).
- All interactive transitions honor `@media (prefers-reduced-motion: reduce)`.
