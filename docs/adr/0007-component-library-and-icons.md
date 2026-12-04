# ADR-0007: Component library and icons (resolves SI-03)

- **Status:** Accepted (delegated)
- **Date:** 2026-12-03
- **Phase:** 1
- **Approval:** not required (delegated, Document 08 section 10); consistent with D-017 and AM-07, which you approved
- **Related:** SI-03; Doc 02 s4.1; Doc 05 s2, s3.1, s3.3; D-017; AM-07

## Context
Doc 02 lists "shadcn/ui where suitable"; Doc 05 forbids Lucide icons, default heavy shadows, excessive rounding and default skeleton loaders. shadcn/ui's generator copies component source that imports `lucide-react` and uses default radii and shadows. You decided to keep the Design Constitution unchanged (D-017).

## Decision
1. **Phase 1 uses no component library and no icon library.** The only UI is a shell, three pages, a link set and one button, built with semantic HTML and Tailwind utilities over project tokens.
2. **Tokens, not defaults.** `src/styles/index.css` clears Tailwind's default colour, text-size, radius and shadow scales (`--color-*: initial`, etc.) and defines only: neutral surfaces, one accent, three status colours, two font stacks (system fonts), radii of 0/2/4 px and no shadows. A utility such as `bg-blue-500` or `shadow-lg` therefore does not exist and cannot be used by accident.
3. **shadcn/ui is not installed and its CLI is not run.** When a later phase needs an accessible primitive (dialog, menu, tabs, combobox), use Radix UI primitives (or an equivalent headless library) directly, styled with the tokens, and record it in that phase's report. If shadcn/ui source is ever copied, its `lucide-react` imports, shadows, radii and skeletons must be removed in the same change.
4. **Icons:** none. Use text and semantic controls (Doc 05 allows this). If an icon becomes necessary, choose one consistent non-Lucide set by ADR first.

## Alternatives considered
- Install shadcn/ui and replace Lucide with another icon set: adds a dependency chain and the removal work for components Phase 1 does not use.
- Install shadcn/ui as-is: violates Doc 05.
- A different full component library (MUI, Chakra): strong visual defaults that fight the Design Constitution.

## Consequences
Smaller dependency surface and strict tokens now. Later phases build a few primitives themselves or wrap Radix. Dark mode is not provided (Doc 05 allows a dark surface only if justified); `color-scheme` is fixed to light.

## Verification
`npm run build` output contains no default palette classes (checked: zero matches for `color-blue`, `color-red-`, `shadow-lg` in the built CSS; TE-015). No `lucide` package is in `frontend/package.json`.

## Affected artifacts
`frontend/src/styles/index.css`, `frontend/package.json`, SI-03 (resolved), AM-07 (implemented), tracker Phase 1.
