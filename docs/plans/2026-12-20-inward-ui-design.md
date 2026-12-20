# Inward · One header, nine page themes

Design proposal · 20 December 2026 · [View all nine designs](../images/frontend/inward-theme-studies.png) · [Open the responsive sketches locally](../images/frontend/inward-theme-studies.html)

A reader opens a passage on a phone in morning light, checks a citation on a laptop, and comes back to the same paragraph. Keep the paper, type, controls and navigation familiar throughout. Give each destination its own view of the lake or mountains above the work.

## Put “Star on GitHub” in one place

Place one **☆ Star on GitHub** link at the upper right of every Inward page. A visitor should find it on arrival without scrolling, opening a drawer or waiting for the server. Use the existing Home link as the reference. Give the primary task on each page the stronger, filled green control.

Today Home moves the star to the left on small screens. The workspace puts it after the navigation links, inside a drawer on phones. The static reader, API-only workbench and public server startup screen each have a separate header that omits it.

| Context | Proposed first row | Detail |
| --- | --- | --- |
| Home | Pause or resume, then the star at the right edge | Keep both over the painting. Keep the large lotus and Inward title in the introduction. |
| Desktop workspace | Lotus and Inward on the left, star on the right | Move the wordmark out of the sidebar. Start the sidebar below the header with Home, followed by Explore, Ask and local-only Manage. Keep API docs in the sidebar. |
| Phone or tablet workspace | Menu, lotus and Inward, star | Reuse the existing mobile bar. Remove the extra star from the drawer. |
| Static reader | Lotus and Inward, Read, Collections, star | Move the two tabs to a second row when space runs out. Keep the reader self-contained. |
| API-only workbench | Lotus and Inward, API docs, star | Let API docs wrap below the first row on small screens. |
| Waiting, retry or error | Same wordmark and star as the destination | The link works before content, artwork or API data arrives. Keep the retry action with its message. |

Use a 64 px minimum row with 44 px touch targets. Keep the desktop header visible during scrolling. Let the phone header scroll away with a long passage so readers keep the available height. At the narrowest widths, shorten the visible text to **☆ GitHub** only when needed. Keep the accessible name “Star on GitHub (opens in a new tab)” at every width.

Use the same pale paper background, fine outline, bronze star and green text everywhere. Give keyboard focus a clear ring and hover a darker outline. The link opens the [repository](https://github.com/HimanshuBhardwaj2398/meditation-assistant) in a new tab. The visitor chooses whether to star it there. Skip the live count and any local “starred” state.

## Give each page a recognizable view

Use the two existing paintings, `bodhi-lake.webp` and `foothills.webp`. Home shows the whole scene. Inner pages use a still detail at the right of a shallow heading, fading to a lightly tinted paper background under the text. The scene and the paper tint change together. Only Home moves, with its existing pause and reduced-motion behavior.

| Destination | Scene and tint | What should stand out |
| --- | --- | --- |
| Home · `/` | Bodhi tree and lake at dawn · warm parchment | Explore, Ask and local Manage, followed by today’s practice. |
| Read the teachings · `/reader` | Pine trees along the near slope · sage | A quiet reading column, with title, source and translator together. Collapse the index on phones. |
| Library overview · `/statistics` | Full mountain range and sun · sand | Collection totals and recent texts. Align counts for scanning. |
| Ask the texts · `/ask` | Sunlight reflected in still water · pale jade | The question field, privacy note and cited answer. Use “Ask the texts” for both the heading and navigation. Avoid repeating it above the field. |
| Compare searches · `/retrieval` | Two overlapping ridges · blue grey | Keep the question and settings together. Align the two result lists by rank and stack them on phones. |
| Document library · `/library` | Broad canopy · olive | Filters and matching titles. Document detail keeps the library tint, a back link and the document title. |
| Add a document · `/ingest` | A single hanging twig · young leaf green | Web address or PDF first, optional details below, one clear import action. |
| Processing queue · `/queue` | Shoreline grasses · straw | Pending, in progress and failed groups with a clear next action. Keep status labels visible. |
| Check documents · `/validation` | Exposed stone on the ridge · pale granite | Lead with which document needs attention and why. Keep the checks and samples close by. |

The static reader’s **Read** and **Collections** views inherit the reading and overview scenes. The API-only `/workbench/` shares the reading scene. Old `/chat` links go to Ask. A redirected bookmark takes its destination’s theme and preserves its query parameters.

## Keep the rest consistent

- **Type and space.** Keep the lotus, green ink, warm paper and Georgia titles from Home. Use system sans for controls and monospace for references. Use one title per view, one short supporting line where useful, and 65–75 characters per line for prose. Align the title, first field and content to a common gutter.
- **Actions and states.** Keep primary buttons, focus rings, selected rows and links consistently green. Use weight or a marker as well as color for selection. Keep success, warning and error meanings independent of page tints. Use the same verbs in navigation, page titles and browser titles where they refer to the same task.
- **At small widths.** Let titles wrap on clear paper. Reduce or drop the decorative crop before shrinking the type. Keep the question, passage or first form control near the top. Leave artwork out of the reading column, forms and results.
- **While content changes.** Reserve space for the heading during loading. Empty results should explain how to change a filter or choose another collection. On failure keep entered text and show a retry next to the affected task. On success lead with the result or next action.

## Implementation order

1. **Unify the link and first row.** Extract the existing `GitHubLink` from `console/src/Workspace.tsx` into a small shared component. Move its common styling out of `home.css`. Use it in the workspace, Home, `main.tsx` startup fallback, `reader.tsx` masthead and standalone workbench. Keep the link in the React parent for embedded tools. Remove the navigation copy. Account for the new row in sidebar, sticky index, focus scrolling and iframe heights.
2. **Share the heading rules.** Consolidate duplicated `.archive-heading` sizing and typography in `console/identity.css`, already read by React and Streamlit. Define each scene there by a stable page key, image reference, crop and paper tint. Keep primary actions and status colors in the shared palette. The workspace, static reader and local tools can use different copy for the same scene.
3. **Apply the themes.** Use an explicit scene key on each visible heading, including the static reader and the public overview. Pass that key through `views/components/workspace.py` for local headings and include only the requested artwork in the embedded view. Keep the single Streamlit session and saved search drafts intact. Use plain paper as the fallback if an image fails.
4. **Check the three builds.** Review the local workspace, public Pages build and static reader, plus the API-only entry. Use the existing console tests and builds, then verify the layout and interactions below in a browser.

## Acceptance checks

- [ ] At 320, 390, 768 and 1440 px, and at 200% zoom, every destination opens with one visible, keyboard-reachable GitHub link. No menu is needed. Check short laptop screens and both sides of the workspace’s 68rem breakpoint.
- [ ] The star still works during server startup, timeouts, empty collections and failed loads. It opens the same repository on every page. Returning leaves the current passage, form, draft or comparison intact.
- [ ] The menu, pause control, reader tabs and API docs stay clear of the star. Opening a drawer or citation dialog keeps focus inside it until dismissed. The header never obscures focused text or introduces a second page scrollbar.
- [ ] Check long titles, a missing image and reduced motion. Verify text contrast over the darkest part of each crop. Aim for at least 4.5 to 1 for normal text and 3 to 1 for controls and large text.
- [ ] Compare both Library overview implementations side by side. Visit a document detail and return. Public navigation still omits Manage, and the static reader still loads without the API.
