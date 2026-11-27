# DESIGN.md — CV Screening Workspace

## 1. Product and visual direction
Build a credible recruitment workspace for reviewing CVs against job descriptions (JDs). The primary user is a recruiter who needs to understand evidence, compare candidates and make a human decision. The interface must feel like a mature business application, not an AI demo or a marketing landing page.

Default language: Vietnamese. Use natural, concise labels with correct diacritics. Keep technical identifiers in English. Default to light mode; do not introduce dark mode unless requested.

Visual references: Linear for navigation and hierarchy, Ashby and Workable for recruiting workflows, Stripe for data tables. These are conceptual references, not instructions to clone their branding. If local reference screenshots exist, inspect them first.

## 2. Design tokens
Use centralized theme variables or the framework's equivalent. Reuse existing compatible tokens rather than creating competing themes.

| Token | Value | Purpose |
|---|---|---|
| Canvas | #F7F8FA | Application background |
| Surface | #FFFFFF | Main content |
| Text | #17212F | Primary text |
| Muted | #5F6B7A | Secondary text |
| Border | #E1E5EA | Dividers and boundaries |
| Accent | #2457C5 | Primary action and selected state |
| Accent subtle | #EDF3FF | Selected backgrounds |
| Success | #166534 | Positive evidence / completed state |
| Warning | #92400E | Missing or uncertain evidence |
| Error | #B91C1C | Actual errors |

Typography: Inter or a system sans-serif with full Vietnamese support. Verify diacritics; use a suitable fallback such as Noto Sans. Body 14px, secondary 13px, page title 24px/600, section title 16–18px/600. Use tabular numerals for scores. Line height 1.5 for body text. Avoid oversized headings and excessive bold text.

Spacing: 4, 8, 12, 16, 24, 32, 48px. Radius: 6px controls, 8px panels, pill only for meaningful compact statuses. Use 1px borders; shadows only for floating overlays. Controls typically 36–40px tall, with larger touch targets on mobile. Use one consistent icon family, 16–20px, only when useful.

## 3. Application shell
Desktop: approximately 224px sidebar, flexible main area, 24–32px page padding. Use a restrained top bar only when needed for breadcrumbs or context. Sidebar labels: Tổng quan (only if useful), Vị trí tuyển dụng, Ứng viên, and Cài đặt (only if implemented). Active navigation uses a subtle background and clear text, not a gradient. Avoid duplicating navigation or inventing routes.

On narrow screens collapse navigation, stack detail panels, and allow tables to scroll horizontally or present a purposeful compact alternative. Never hide essential evidence or actions. Do not force fixed desktop widths.

## 4. Screen specifications
These are target designs; expose only capabilities actually supported by the application.

### Job descriptions / Vị trí tuyển dụng
Use a page heading, one primary action (Tạo vị trí), and a searchable list or table. Show title, relevant dates and candidate count only when available. A job detail page should display JD text, extracted requirements, required/preferred distinctions if supported, and its candidate list. Make the active JD obvious before scoring. Do not invent requirements from the job title.

### Upload / Tải CV lên
Use a focused workflow: choose JD → upload CV → review extracted content if supported → analyze. Show accepted formats, actual size limits, selected filenames, remove/retry controls and real processing states. Use a restrained dashed upload area; avoid decorative illustrations. Do not advertise DOCX, batch upload or drag-and-drop unless supported. Never show fake progress percentages.

### Candidate list / Ứng viên
Prefer a data table over a grid of candidate cards. Columns may include name or filename, job, match score, analysis status, updated date and a detail action. Provide search, filtering and sorting only if functional. Show the active job context, number of results and clear empty states. Use 44–52px rows, subtle separators and accessible row actions. Avoid unnecessary avatars. Do not imply scores from different JDs are directly comparable.

### Candidate detail / Chi tiết ứng viên
This is the primary screen. Desktop target: two columns, roughly 55% CV/document content and 45% analysis, adjusted to available width. Header: candidate name or filename, associated JD, processing status and back navigation. Keep the source document or extracted text easy to inspect. Use tabs only when they simplify navigation. On mobile stack summary and evidence with clear navigation to the source.

Analysis panel: overall match score (if available), short explanation, requirement-by-requirement evidence, missing/uncertain information, and score breakdown if the backend provides one. Prefer a simple number and thin horizontal bar over circular gauges. Example labels: Điểm phù hợp với JD, Kỹ năng phù hợp, Chưa tìm thấy bằng chứng, Cần xác minh. Show actual excerpts or source references where available. Do not fabricate evidence, weights, explanations or scores. Distinguish a missing skill from a skill not detected in the CV.

### Comparison / So sánh ứng viên (optional)
Only compare candidates against the same JD and compatible scoring version. Prefer aligned rows for criteria and columns for candidates, with evidence links. No automatic hire/reject recommendations. Do not build this feature solely because it appears in this document.

### Overview / Tổng quan (optional)
Use only actionable metrics from real data, such as pending analyses and recent jobs. Prefer plain metrics and a recent activity table. No decorative charts, fabricated trends or redundant KPI cards.

## 5. Scoring, trust and privacy
Scores represent CV-to-JD matching, not candidate quality or probability of hiring success. Display the actual score scale and methodology when available. Do not silently normalize or invent thresholds. Use neutral score styling by default; reserve red for errors and green for confirmed evidence, not human worth. A failed analysis must never appear as a score of zero. Show uncertainty and limitations, including extraction failures. Keep a human reviewer responsible for hiring decisions. Do not use protected characteristics or proxies as scoring criteria. Avoid displaying unnecessary personal information; use synthetic data in screenshots and demos. Do not expose raw CVs in public URLs, logs or third-party services without authorization.

## 6. Interaction and accessibility
Provide meaningful loading, empty, error, partial-result and success states. Preserve user input on recoverable errors. Use inline validation, visible keyboard focus, semantic labels, keyboard-operable controls, accessible tables and sufficient contrast (WCAG AA target). Never communicate status through color alone. Avoid motion except brief functional transitions; respect reduced-motion preferences. Confirm destructive actions. Use realistic Vietnamese copy, not lorem ipsum or marketing slogans.

## 7. Anti-generic rules
- No purple-blue decorative gradients, glow, glassmorphism, oversized hero sections or AI sparkle motifs.
- No card around every section, nested card stacks, gratuitous badges, huge radii or decorative icon tiles.
- No charts without a user question they answer; no invented statistics.
- Do not turn every page into the same three-column dashboard template.
- Use whitespace, alignment, dividers and typography before adding containers.
- Do not ban cards or rounded corners when they serve a genuine functional purpose.

## 8. Visual acceptance criteria
Review the rendered interface at approximately 1440px, 1024px and 390px widths where possible. Check hierarchy, alignment, typography, Vietnamese text wrapping, table density, overflow, focus, loading and error states. The main task must be immediately identifiable. Compare with existing pages and any provided references. Fix visible inconsistencies before completion. If browser inspection is unavailable, explicitly report that visual verification remains outstanding.
