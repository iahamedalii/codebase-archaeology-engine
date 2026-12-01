# 05 — UI/UX & Design Constitution

**Project:** GitHub Codebase Archaeology Engine  
**Status:** Approved design direction; implementation may refine details within these principles.  
**Purpose:** Establish the design system, navigation, page/workspace structure, interaction rules, graph experience and accessibility standards without prescribing every pixel before implementation.

## 1. Product interface principles

- Minimal, refined, monochromatic or near-monochromatic visual system.
- Typography, spacing, hierarchy and content clarity do most of the work.
- A restrained accent color is allowed for meaningful status and selection; no rainbow graph palette.
- Desktop-first because repository graph and analysis workspace are information-dense; responsive behavior remains required.
- Functional, evidence-based UI. No fake demo metrics, testimonials, decorative terminal windows, arbitrary feature cards or unnecessary marketing sections.
- Progressive disclosure: show overview and next action; expand technical detail when requested.
- Use consistent tokens for spacing, type, borders, focus, status and layout.
- Do not turn the product into a crowded dashboard. A repository is the primary workspace.
- UI should make analysis uncertainty, coverage and exclusions visible rather than presenting findings as certainty.

## 2. Explicit design prohibitions unless user approves a change

- Emojis as interface decoration.
- Glassmorphism/liquid glass.
- Neon, bright/fatiguing colors, harsh gradients or pastel-heavy palettes.
- Generic purple/black AI SaaS styling.
- Default heavy shadows.
- Excessive rounded corners or pills.
- Lucide icons (the project's chosen visual direction excludes Lucide; if an icon is needed, choose a consistent alternative or use text/semantic controls).
- Dot-grid backgrounds.
- Generic feature-card grids as the default layout.
- Unnecessary hover animation or motion.
- Skeleton loaders as the default loading treatment.
- Pricing tables, fake social proof, decorative privacy/legal blocks, cluttered dashboard widgets, arbitrary badges or redundant icons.
- Overly government-site-like presentation or boilerplate AI SaaS layouts.

These are design constraints, not a prohibition on useful borders, panels, tables, cards, loading states or accessibility affordances.

## 3. Design system

### 3.1 Palette
- Base: neutral backgrounds and surfaces (white/off-white or a restrained dark surface only if justified by accessibility and user preference).
- Text: high-contrast neutral text; secondary text must remain readable.
- Border: thin neutral dividers, used to define structure not decorate.
- Accent: one restrained accent for active selection, links, focus and limited action emphasis.
- Status: semantic success/warning/error/info colors with accessible contrast; do not use status color as the sole signal.
- Graph nodes: primarily neutral; semantic node type may use restrained distinctions (shape, label or muted tint), and selected/focused node is clearly marked.

### 3.2 Typography and spacing
- Choose typography during implementation after testing in the actual UI; avoid multiple ornamental fonts.
- Establish a small type scale for page title, section heading, body, secondary, metadata and code.
- Use consistent spacing tokens and density rules; large gaps only where they establish hierarchy.
- Code, paths, identifiers and commit hashes use a legible monospace treatment.
- Avoid overly small text; support browser zoom and responsive reflow.

### 3.3 Components
- Inputs, buttons, tables, menus, tabs, panels, graph controls and dialogs share tokenized styles.
- Button styles communicate action hierarchy: primary action is rare; destructive action is visually distinct and confirmed.
- Inline status is preferred over decorative badge proliferation.
- Tooltips must not contain essential information inaccessible otherwise.
- Components support keyboard focus, disabled/loading state and error state.

## 4. Navigation model

### 4.1 Global shell
- Compact top-level shell for product identity, account/session and current repository/workspace context.
- No unrelated global AI chat.
- Authentication pages are simple and separate from the analysis workspace.

### 4.2 Repository workspace

```mermaid
flowchart LR
 A[Repository workspace] --> B[Overview]
 A --> C[Structure]
 A --> D[Dependency Graph]
 A --> E[Symbols]
 A --> F[Architecture]
 A --> G[Findings]
 A --> H[History]
 A --> I[Search]
 A --> J[AI Assistant]
```

These may be contextual views or a compact navigation rail/tabs depending on implementation. Avoid a large multi-level menu. Navigation preserves the selected analysis, revision and filters where sensible.

## 5. Entry and authentication experience

- Landing page explains the product in concise terms and presents the primary repository-analysis action.
- Public repository preview and registered-user workflows are differentiated clearly without coercive signup or fake promises.
- Login options Google and GitHub through Supabase Auth; GitHub App connection is presented separately as repository access.
- User understands whether a repository is public, private, connected, temporarily processed or saved.
- Permission request explains why access is needed and requests only the approved scopes.
- Anonymous preview displays limits and expiry/retention information.

## 6. Repository picker and submission

- Repository picker supports connected GitHub repositories with search/filter and explicit installation/account context.
- Public URL input is separate from private repo picker and validates safely.
- Revision selector offers default branch, branch, tag and commit where supported.
- Advanced configuration is collapsed and only contains supported controls (e.g., bounded history, exclusions); no arbitrary command input.
- Submission displays relevant limit/coverage choices, not a misleading promise of full analysis.
- Duplicate submission prevention and disabled state while request is pending.

## 7. Processing view

- Display job state and meaningful stages, not fabricated progress percentages.
- States: queued, acquiring, inventory, parsing, analysis, persistence, graph projection/validation, cleanup, completed, partial/degraded, failed, cancellation requested and cancelled.
- Progress is stage-based and can show a percentage only when backed by measurement.
- Show cancel action while permitted, with clear consequences.
- Failure view provides safe explanation, correlation ID if appropriate, retry action only when safe, and a link to details/coverage.
- A refreshed page or reopened analysis resumes from persisted status.

## 8. Overview

- Repository identity, owner/name, source mode, resolved commit, branch/tag, analysis date and engine version.
- High-level structure and language distribution with caveats.
- Coverage summary, exclusions and parser support.
- Key relationships and meaningful navigation to graph/symbols/findings.
- Metrics are definitions-backed and avoid vanity statistics.
- No default generic grid of oversized cards; use compact summary, structured sections and direct links.

## 9. Structure and file explorer

- Tree/list with directory context, language/filter, exclusion/coverage indicators.
- File details include path, size, extracted symbols, imports/dependencies and source excerpts where permitted.
- Excluded/unsupported files remain discoverable in coverage report, not silently hidden.
- Paths are displayed safely and normalized; no path traversal behavior.
- Contextual links to graph, symbol, dependency and finding views.

## 10. Dependency graph

### 10.1 Graph goals
- Explore relationships without overwhelming the user.
- Initial graph is bounded and focused; do not render every repository node by default.
- Graph controls: scope, node/edge type filters, expand neighbors, depth limit, focus, search, reset, selection and zoom.
- A node selection opens contextual details in a side panel or equivalent compact area: name/path, type, dependencies, reverse dependencies, symbols, findings and evidence.
- Expand/collapse or neighborhood exploration is server-bounded.
- Node labels, selection and keyboard navigation are supported where library permits.
- Graph can be represented by a table/list alternative for accessibility and smaller screens.
- Graph data communicates analysis scope and limitations.

### 10.2 Graph color and visual encoding
- Neutral default nodes.
- Minimal type distinctions; avoid assigning a unique bright color to every category.
- Selected/focused nodes and relationships are visually emphasized using contrast, outline, label or restrained accent.
- Cycle/boundary findings use semantic, accessible indicators and textual explanations.
- Color is not the only signal.

### 10.3 Graph interactions
- Focus a node; expand immediate neighbors; collapse; filter; highlight path; inspect relationship evidence; jump to file/symbol; navigate to finding.
- Expansion must not produce uncontrolled graph growth.
- Persist meaningful UI state per analysis if it improves navigation, but do not persist private source excerpts or unnecessary interaction history.

## 11. Symbols and search

- Search supports file path, symbol name/qualified name, finding, dependency and supported facets.
- Results include type, path, source location, analysis scope and evidence.
- Symbol view shows containment, signature if extracted, dependencies/references and source location.
- Search query validation, result limit, pagination and empty/error states are consistent.
- Search never crosses analysis or account boundaries.

## 12. Architecture and findings

- Architecture view presents inferred groups/boundaries as hypotheses with evidence, not as ground truth.
- User can inspect evidence and the method/heuristic used.
- Findings are filterable by type and severity/impact heuristic (only if defined), with uncertainty and limitations.
- Cycle, unused candidate and boundary-crossing findings include links to involved files/symbols/graph.
- Avoid a warning-count dashboard that overstates the certainty of static analysis.

## 13. History

- Show the selected analysis commit and bounded historical range.
- Timeline/change view links commits to files/symbols/dependency changes where supported.
- History coverage and truncation are explicit.
- Commit messages and author data are treated as untrusted text; display safely.
- Compare two analysis runs/snapshots only when comparison contracts are implemented; identify differing engine/config versions.

## 14. AI Assistant

- Contextual assistant panel/page within the selected repository analysis.
- Conversation remains scoped to analysis ID and resolved commit.
- Answer includes evidence references, file/symbol links and limitation notices.
- UI does not portray AI answers as authoritative static facts.
- User can inspect which sources/context were used where useful.
- Show model/provider failure, usage limits and retry behavior without leaking internal provider payloads.
- Do not permit arbitrary tools, shell execution or unbounded repository access through the chat UI.

## 15. Saved analyses, versioning and account

- Repository list or recent analysis view is compact and purposeful.
- Saved run shows commit, timestamp, configuration/engine version, coverage and status.
- Reopening a result is distinct from re-analysis.
- Explicit re-analysis action and confirmation where it consumes quota.
- Disconnection, deletion and retention settings are clear.
- Account settings remain minimal: identity, GitHub installation, usage, privacy/deletion and app preferences.

## 16. Responsive and accessibility requirements

- Keyboard navigation and visible focus.
- Semantic headings, landmarks, labels, tables and controls.
- Screen-reader names for graph controls and node selection; graph alternatives.
- WCAG 2.2 AA contrast targets for text and controls where applicable.
- No color-only status, no inaccessible hover-only actions.
- Reduced-motion support; avoid motion that is not functional.
- Responsive layouts for narrow screens; graph may switch to list or simplified mode.
- Zoom to 200% without losing essential controls or content.
- Error messages identify the field/problem and preserve entered values where safe.

## 17. UI states and content rules

Every major view defines loading, empty, success, partial, error, unauthorized, unavailable and stale states where applicable. Loading indicators are chosen based on actual work; skeletons are not automatic. Use honest wording, exact revision/coverage context and non-technical explanation alongside detailed diagnostics. Never invent metrics, test status or analysis completeness.

## 18. Acceptance checklist

- [ ] Product remains minimal, monochromatic and restrained.
- [ ] No prohibited decorative patterns without approval.
- [ ] Workspace navigation is compact and contextual.
- [ ] Repository identity, revision and coverage are always clear.
- [ ] Processing status is truthful and cancellation observable.
- [ ] Graph is bounded, navigable and has a textual alternative.
- [ ] Finding confidence/limitations are visible.
- [ ] Search and detail views cross-link contextually.
- [ ] AI is scoped, grounded and not a global chatbot.
- [ ] Reopening saved results does not imply new analysis.
- [ ] Responsive/keyboard/screen-reader/contrast checks are documented.
- [ ] Empty, partial, failed, unavailable and unauthorized states are implemented.

## 19. Design change process

The builder may refine component spacing, type, layout and interaction within these principles. It must not silently change the visual constitution, add prohibited decoration, introduce unrelated pages/features, or make the workspace more cluttered. A substantial design-system change requires rationale, screenshots or evidence and approval.
