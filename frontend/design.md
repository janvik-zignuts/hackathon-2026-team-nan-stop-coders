# Verviq AI — Design System

Version 2.0 · Matches the "Verviq AI" design artifact, version `1798245026-74ee` (2026-12-26)

## 1. Purpose and scope

This file describes the design in the **Verviq AI design artifact** (link in `CLAUDE.md`, "Sources of truth"). The artifact decides how a screen looks. This file holds what the artifact cannot show: tokens, component rules, states and accessibility.

- Read the artifact's current version before any UI work. If it differs from this file, follow the artifact and update this file in the same change.
- Match the artifact's layout, wording, colours and hierarchy. Fluid layouts and accessible behaviour matter more than copying exact pixels.
- Its "Common components" page lists the shared components with their variants. Look there before you build a new one.
- One wording differs on purpose: the artifact says "Jobs", the product says "Positions". "Job description" stays, as the name of the document.
- The artifact has two sizes for each screen: web at 1440px and phone at 390px. Every width between them, and down to 320px, must work too.

The look is friendly and calm: white canvas, one deep teal for actions, warm yellow and coral for emphasis, rounded shapes and clear type. This is a product UI for organisations, the super admin and candidates.

Target WCAG 2.2 Level AA for complete pages and processes. This document is a design and engineering contract, not a certification.

## 2. Design principles

- White surfaces. Teal means "you can act on this". Yellow marks the current place or a highlight. Coral is decoration only.
- Build hierarchy with type size, weight and space. No gradients, glow, glass or decorative shadows.
- One main action for each view. Everything else is outline, soft or ghost.
- Use semantic HTML first. Preserve browser zoom, text selection and familiar keyboard behavior.
- Keep status meaning consistent. Pair color with text; never use color alone.
- Light mode only. Do not enable a dark theme until it is separately tokenized and audited.

## 3. Typography

One family: **Nunito**, loaded with `next/font` in `src/app/layout.tsx`. Three weights: 400 for text, 700 for labels, links and emphasis, 800 for headings and buttons. `globals.css` maps Tailwind's `font-medium` and `font-semibold` to 700, so nothing in between appears.

| Role                   | Phone           | Web            | Weight    | How                               |
| ---------------------- | --------------- | -------------- | --------- | --------------------------------- |
| Display (brand panel)  | 1.625rem / 1.1  | 2.75rem / 1.1  | 800       | `text-display-sm lg:text-display` |
| Landing title          | 2.5rem / 1.06   | 3.75rem / 1.06 | 800       | `text-hero-sm md:text-hero`       |
| Landing section title  | 1.875rem / 1.12 | 2.5rem / 1.12  | 800       | `text-section-sm md:text-section` |
| Page title (`h1`)      | 1.875rem / 1.15 | 2.25rem / 1.15 | 800       | plain `<h1>`                      |
| Section (`h2`)         | 1.375rem / 1.25 | 1.5rem / 1.25  | 800       | plain `<h2>`                      |
| Subsection (`h3`)      | 1.25rem / 1.3   | 1.25rem / 1.3  | 800       | plain `<h3>`                      |
| Large text             | 1.125rem / 1.5  | 1.125rem / 1.5 | 400       | `text-lg`                         |
| Body                   | 1rem / 1.5      | 1rem / 1.5     | 400       | default                           |
| Label                  | 1rem / 1.5      | 1rem / 1.5     | 700       | `FieldLabel`                      |
| Button                 | 1rem / 1.2      | 1rem / 1.2     | 800       | `Button`                          |
| Supporting text, badge | 0.875rem / 1.5  | 0.875rem / 1.5 | 400 / 700 | `text-sm`                         |

Display and `h1` use -0.02em letter spacing. The landing title uses -0.03em. Headings are styled by element in `globals.css`, so do not repeat size classes on them, except on the landing page.

Use sentence case and left alignment for prose. Use `tabular-nums` for timers, scores and money. Keep reading lines around 45–75 characters. Use one logical `h1` per page and ordered heading levels. Never go below 14px. Avoid fixed-height text containers and ellipsis for essential content. Allow user text spacing overrides and 200% text resize.

## 4. Color tokens and contrast

Tokens live in `src/styles/globals.css`. In components use the Tailwind class, such as `bg-primary` or `text-muted-foreground`. Never write a hex value in a component.

| Token                                             | Hex                                         | CSS variable                                                | Name in the artifact                   | Purpose                                                         |
| ------------------------------------------------- | ------------------------------------------- | ----------------------------------------------------------- | -------------------------------------- | --------------------------------------------------------------- |
| primary                                           | #0B6B63                                     | `--primary`, `--ring`                                       | `--primary`                            | Main actions, links, focus, brand panel                         |
| primary-hover                                     | #08544E                                     | `--primary-hover`                                           | `--pressed`                            | Hover and active on primary                                     |
| background, surface                               | #FFFFFF                                     | `--background`, `--card`, `--popover`                       | `--bg`                                 | Canvas, cards, fields, menus                                    |
| text                                              | #10302D                                     | `--foreground`                                              | `--fg`                                 | Main text                                                       |
| text-muted                                        | #456360                                     | `--muted-foreground`                                        | `--mfg`                                | Secondary text, placeholders                                    |
| muted                                             | #E8F5F2                                     | `--muted`, `--accent`                                       | `--muted`                              | Quiet panels, hover rows, neutral badges                        |
| disabled                                          | #ECEEEE / #5C6362, border #D3D7D7           | `--disabled` / `--disabled-foreground`, `--disabled-border` | none                                   | Disabled buttons                                                |
| mint                                              | #D9F1EC                                     | `--secondary`                                               | `--mint`                               | Soft buttons, selected options, mint cards                      |
| border                                            | #CDE3DF                                     | `--border`                                                  | `--border`                             | Decorative separators and card edges only                       |
| border-control                                    | #668783                                     | `--input`                                                   | `--input`                              | Edges of fields, checkboxes and outline buttons                 |
| sun                                               | #FFD45E                                     | `--sun`                                                     | `--sun`                                | Highlight button, avatar initials, art                          |
| sun-hover                                         | #F5C53F                                     | `--sun-hover`                                               | `--sun-pressed`                        | Hover on sun                                                    |
| sun-soft                                          | #FFE9A8                                     | `--sun-soft`                                                | `--sun-soft`                           | Current menu item, highlight card and badge                     |
| sun-foreground                                    | #3D2C00                                     | `--sun-foreground`                                          | `--sun-fg`                             | Text on any sun colour                                          |
| coral, coral-soft                                 | #FF9D7A, #FFDCCF                            | `--coral`, `--coral-soft`                                   | the same                               | Decoration and tinted cards; text on coral-soft is `foreground` |
| success                                           | #DCF2E3 / #17603A                           | `--success` / `--success-foreground`                        | `--success-soft` / `--success`         | Completed, valid                                                |
| warning                                           | #FFEEC4 / #7D4600                           | `--warning` / `--warning-foreground`                        | `--warning-soft` / `--warning`         | Pending, needs attention                                        |
| danger                                            | #FCE9E6 / #B3261E                           | `--danger` / `--danger-foreground`                          | `--destructive-soft` / `--destructive` | Failed, rejected, error messages                                |
| destructive                                       | #B3261E                                     | `--destructive`                                             | `--destructive`                        | Destructive buttons, field errors                               |
| logo-accent                                       | #F5B91F                                     | `--logo-accent`                                             | none                                   | Middle bar of the logo on white only                            |
| code, code-header                                 | #10302D, #1B433E                            | `--code`, `--code-header`                                   | `--ed`                                 | Dark code viewer and its header; plain code is white            |
| code-keyword, -string, -function, -comment, -line | #FFD45E, #FFB59A, #9FE3D6, #A9C4BF, #9DBAB5 | `--code-…`                                                  | `.ck`, `.cs`, `.cf`, `.cc`, `.ln`      | Parts of the code and its line numbers. Only on `code`          |

The `--art-*` variables in `globals.css` hold the skin, hair and mouth colours of the three interviewers, and the lavender top (#C9A7EB) of the first one, which stays visible when the room turns teal. Use them only in that illustration. The people of the group discussion have their own (`--art-nandini-*` to `--art-sana-*`), in line with the 3D scene, and `--stage` (#0A4B47) is the room around their table.

For status colours, the plain name is the background and `-foreground` is its text.

### Contrast acceptance

WCAG 1.4.3: normal text >=4.5:1; large text >=3:1 (24 CSS px regular or 18.67 CSS px bold). 1.4.11: essential non-text indicators and boundaries >=3:1 against adjacent colors.

Calculated with WCAG sRGB relative luminance, rounded to two decimals. Ratios are for these exact opaque pairs only.

| Foreground             | Background            | Ratio |
| ---------------------- | --------------------- | ----: |
| #FFFFFF                | #0B6B63 primary       |  6.37 |
| #FFFFFF                | #08544E primary-hover |  8.79 |
| #10302D text           | #FFFFFF               | 14.16 |
| #10302D text           | #E8F5F2 muted         | 12.66 |
| #10302D text           | #D9F1EC mint          | 11.97 |
| #10302D text           | #FFDCCF coral-soft    | 11.05 |
| #456360 text-muted     | #FFFFFF               |  6.55 |
| #456360 text-muted     | #E8F5F2 muted         |  5.85 |
| #0B6B63 primary        | #E8F5F2 muted         |  5.69 |
| #0B6B63 primary        | #D9F1EC mint          |  5.38 |
| #3D2C00 sun-foreground | #FFD45E sun           |  9.52 |
| #3D2C00 sun-foreground | #FFE9A8 sun-soft      | 11.21 |
| #17603A                | #DCF2E3 success       |  6.44 |
| #7D4600                | #FFEEC4 warning       |  6.65 |
| #B3261E                | #FCE9E6 danger        |  5.58 |
| #B3261E destructive    | #FFFFFF               |  6.54 |
| #668783 border-control | #FFFFFF               |  3.92 |
| #668783 border-control | #E8F5F2 muted         |  3.50 |
| #FFFFFF                | #10302D code          | 14.16 |
| #FFD45E code-keyword   | #10302D code          | 10.00 |
| #FFB59A code-string    | #10302D code          |  8.31 |
| #9FE3D6 code-function  | #10302D code          |  9.73 |
| #A9C4BF code-comment   | #10302D code          |  7.65 |
| #9DBAB5 code-line      | #10302D code          |  6.83 |

Never put white text on sun, coral, mint or a status background. `border` (1.34 on white) may never be the only edge of a control. Links in prose are underlined. Color is not the only indicator of links, selection or errors.

## 5. CSS foundation

`src/styles/globals.css` is the only place for tokens. It maps them to the shadcn variable names and to Tailwind with `@theme`. Extend it there; do not add a second token file.

- Focus: a 2px `ring` outline with a 2px offset on every focusable element. On teal, use white (`outline-primary-foreground`).
- Motion: keep it short and purposeful. Everything stops within 5 seconds, except the speaking wave, the picture of `FileDrop` while a file is being read (the "Stop reading" button ends it), the rows of the resume list while AI reads them, the 3D picture while AI prepares a part of an opening (`AiWorkingArt`) and the landing page's header logo, hero interviewers and interview room, and the mouth, sound rings, voice bars, breathing and waiting dots of the candidate's interview room, and the 3D table of the group discussion, which loop with no pause button. All animation is off with `prefers-reduced-motion`.
- Scrolling: Lenis smooths the mouse wheel on every page (`src/providers/smoothScroll.tsx`). Touch and keyboard scrolling stay native. Dialogs, menus and areas that scroll by themselves keep their own.
- The super admin screens have no entrance animation (`AppShell`'s `hasEntrances`), so a page does not move as its data arrives.
- Entrances: GSAP, through `src/lib/motion`. `AppShell` fades in each block of a page once, as it comes into view, so a screen needs no animation code. Add `REVEAL_GROUP` to a layout whose children should follow one another. `ProgressBar` grows, `ScoreRing` draws itself and `HeroBand` has its own entrance.
- Switching a filter: about a third of a second. The highlight of `FilterPills` slides to the new choice, and position cards glide to their new place (`useFlip`).
- Use CSS transitions for hover and state changes. Never hide something for an entrance without `useAnimateInView` or `useRevealOnScroll`: they handle reduced motion and printing.
- Landing page: content rises into place once as it scrolls into view, and each picture plays once. Everything is visible without JavaScript and with reduced motion.
- The logo's bars rise once when it appears, and bounce when the pointer is over it. On the full-page loader (`BrandLoader`) they move until the page is ready. In the landing header and footer (`isLive`) they keep moving.
- Landing "Pick a field": the interviewers take turns every 6 seconds. The turn waits while the pointer or keyboard focus is in the room. The speaker has sound rings and a voice wave, the others breathe and show listening dots, and the field picture floats. With reduced motion nothing moves and nobody takes turns by itself. The selected field stays in place. Under the room, three step cards light up in turn, 2 seconds each.
- Landing rounds: a wheel of the score weights and three round cards light up in turn, 2 seconds each.
- Landing report: on teal. A light runs along the score blocks, the key words of the quote are marked again and again, and the three decisions pulse in turn.
- Landing candidates: six white cards on sun, icons float. Plans: the fitting plan is filled teal and stays in place; every plan has a register button. Questions: each is its own card, the open one has a teal edge; a floating picture sits under the title.
- Landing end: the closing call is a teal card on white with the interviewers, and the footer is light, so they read as two blocks. A floating back-to-top button appears after 400px, whose solid arrow fills with the accent colour from the bottom up as the page is read and a "Back to top" tooltip.
- Landing hero: the speech bubble moves between the three interviewers every 3 seconds, and the one who has it talks. The auth illustration's voice bars pulse for under 3 seconds.
- Candidate's interview room (`src/features/interview/components/roomView.tsx`): the interviewers rise once from behind the table. The one who leads grows forward in half a second. While they speak, the mouth moves, sound rings spread and the five bars follow the real volume of the voice. Listeners breathe, thinking shows three dots, and a lost interviewer fades. The room is teal while an interviewer speaks, `muted` otherwise and `sun-soft` during a pause, with a change of 450ms. The chat and the sharing bar slide in for 250ms, the captions open and close in 300ms by their height, so the room above follows smoothly, and the room glides aside with the chat (transform only). The video of the candidate's own camera is never animated, hidden or removed during the call.
- Test forced colors: controls keep a visible border.

## 6. Layout and geometry

- Spacing: 4, 8, 12, 16, 24, 32, 48, 64px. Card padding 24px (20px on phones). Section gaps 32px (24px on phones). Form field gap 24px; label to field 6px.
- Radii: chip 8px (`rounded-sm`), menu item 12px (`rounded-md`), field, note and menu 16px (`rounded-lg`), card and dialog 28px (`rounded-xl`). Buttons, pills, badges and menu links are fully round (`rounded-full`).
- Heights: button 44px, field 48px, checkbox 24px in a 44px row.
- 1px borders. Shadows only on menus, popovers and dialogs.
- Mobile first: one column by default. Add columns when the content fits, not for a device name.
- Workspace: a 264px side menu and the main area, which fills the rest of the screen with no maximum width (the artifact stops it at 1232px; the team chose full width). Below 768px the side menu becomes a drawer, opened from the header. A header (`AppHeader`) sits above the main area, with the profile menu at its right end. Credits are not shown until the backend has them, although the UI artifact still draws them.
- From 820px (the `panel:` breakpoint) workspace screens get more padding and wider columns.
- A main column with a side column (`SplitLayout`) stacks below 1024px, because the side menu already takes 264px.
- **Auth pages** (`src/features/auth/components/authLayout.tsx`): brand panel and form side by side from 1024px. Below that, a short brand panel sits above the form. The form is at most 440px wide. The illustration hides on very short screens, so the form stays in reach. The logo links to the home page. A back button (`BackButton`, the arrow alone on phones) sits at the top of the form column: to the home page on log in, to log in on forgot password. The artifact does not show this button.
- **Landing page** (`src/features/landing/`): at most 1240px wide, 40px at the sides (20px on phones), 92px above and below each section (56px on phones). The menu becomes a Menu button below 1024px.
- Registration: after the form, a "Check your email" message says where the invite link was sent. The link is never shown on screen, and the password page opens only from the email. If the email could not be sent, the form stays filled in with an error. This differs from the artifact, which opens the password page by itself.
- **Free credits:** every organisation starts on the Free plan, and the API adds its credits when the owner sets a password. The register page says so in a `Note`, with the number from `GET /plans` (never written in the code). The owner sees where they stand under the title of the dashboard (`CreditsNoticeSection`): mint while free credits are left, `sun-soft` with "Buy credits" when none are left, or the notice of an unpaid order instead. The Overview tab of Payments shows the same words with three `Steps` (`CreditFlowPanel`). Both disappear once bought credits are running. Other team members do not see them, because only the owner can read the billing.
- Dashboard: "Candidates by status" and a block of three `StatPanel` widgets (two side by side, the completion rate across both) sit in one row of equal height, and stack when the main area is narrower than 896px (`@container`). This differs from the artifact, whose three stacked cards leave a gap under the status card.
- **Opening setup** (`/openings/new`): the artifact shows these steps inside a campaign (`JobAdd`, `JobSkills`, `JobRounds`, `JobTask`, `JobReview`). In the product they belong to the opening, and a campaign only chooses an opening that is ready and shows its copy read only. Not in the artifact yet: the pop-up to choose an opening, "Update from opening", an opening that is not prepared, and people who wait for it. A work task offers all five ways to hand in (`HandInFields`). They are already in Rounds, with the text for the candidates (`RoundTaskFields`), because the API saves the two only together; both can stay empty until the next step. In "Questions and tasks" the same choice comes first, and "Number of coding problems" (Automatic, 1, 2 or 3) goes with the request to AI. **Code** opens the first coding problem at once (`CodeProblems`, 3 at most): its languages, the starting code in `CodeEditor`, examples and hidden tests. The artifact does not show these fields yet. **Project** asks for a kit and shows its files (`ProjectEditor`, from `JobTask`): starter files, hidden tests and solution, each with a file list beside `CodeEditor`. It is off while the API says that projects cannot run. "Add a group discussion" adds the discussion with AI people (`AiDiscussionFields`, from "Start with an AI group discussion" in `JobSections`): one topic, 2 to 5 AI people, a moderator and the time of the discussion. It has no skills, whole-round time or pass mark to choose. The API saves it in an AI interview round, so a short interview always follows and the page picks the skills for it. It differs from the artifact, which has it inside the interview sections and also offers a topic for each person. A saved round of the older kind, for several candidates with each other (`JobDiscussion`), cannot be added any more, and "Use AI people instead" changes it with its topic and background: the API refuses to finalise an opening that has one.
- **Candidate report** (`src/features/reports/`): follows the artifact's "Interview report" screens, with the waiting and failed pages of the organisation panel's report. It differs where the API does: "Move forward" replaces "Shortlist", an email always goes out with a decision that has one (no checkbox), a selection or rejection is final, "Print or save as PDF" uses the browser, and answers open on request because each opening is written in the candidate's history. These states are not in the artifact yet: rate first, out of date, being updated, no answers, data removed, checking a noted moment.
- **Reports** (`/reports`, `ReportListSection`): the artifact's `RepList`. The API has no list of reports, so it lists everyone who is in a round or was, and reads the report of each row on screen. That is why the filters are "All", "Not decided" and "Decided", and why "Newest report" and "To review" are left out. "Compare candidates" stays in the results of a campaign, because the API compares people of one position.
- **Before the interview** (`src/features/interview/components/`): five steps, Welcome, Rules, Photo, Devices and Start. Without a camera, or for someone who comes back to a running interview, there is no Photo step. Each step opens with `StepHero` (teal band, "Step 1 of 5 · Welcome", the words that matter in yellow) and ends with `StepFooter` (what comes next, Back and Continue), which stays at the bottom while the page scrolls. The `Steps` pills show from 820px. The first entry shows a pop-up about full screen. Differences from the artifact's `Proc…` screens: the first step is new, the photo is only a trial on the candidate's own screen and can be skipped, because the API takes no photo here, there is no photo of an ID, sharing the screen is not needed to start, and there is one warning for leaving, not three.
- **Look around the room** (`roomScan.tsx`): comes after joining, because the server looks at the camera inside the call, and only when joining returns `scan`. The four parts (left side, behind you, right side, your desk) move by time and do not show what was found. There is no "Scan again", because the API has one look. What was noticed shows as a notice in the room until the interviewer comes.
- **Interview room**: exactly one screen high (`h-dvh`), and only the middle scrolls, so the controls are always in reach. The interviewers are the 2D drawings, not the artifact's 3D stage. The stage is at least 350px high on tall screens, 200px on others and 112px on a phone on its side. The candidate's own picture is 200px wide, 20px from the corner, and an 88px square where the room is narrower than 768px. The chat is 408px wide beside the room from 1024px, and covers the page below that. The time is a pill with a ring that empties, the digits and "left of 20 min" (only the ring and the digits on phones). It is `muted`, turns `warning` for the last 5 minutes (the last quarter of a call under 20 minutes) and `danger` for the last one, and shows a pause sign on `sun-soft` while the time stands still. The group discussion has the same one for its own minutes. Captions are 128px high (148px on phones) and at most 860px wide. The newest one fills that area in white, and earlier ones are a scroll up and paler. The candidate's name is yellow there, everyone else's mint. The one who speaks has a lighter name plate. Controls are round, 52px (44px on phones), with a tooltip, and sit together on a `muted` tray from 1024px. An area that scrolls inside the room uses `scrollbar-slim`. The current question shows its number without a total, because follow-up questions change it. The question text is an addition to the artifact. There is no Pause button: the interview pauses only when the candidate leaves the page, and that screen has a button to go on.
- **Group discussion** (`src/features/interview/components/discussionView.tsx`): the first part of the same call, exactly one screen high. The stage takes the height that is left and never scrolls. It shows the table in 3D (`discussion/discuss3d.js`, copied from the artifact and loaded only when a table is shown) or as 2D tiles. Without WebGL only the tiles are there and the choice disappears. The "Whole table / My seat" and "2D / 3D" choices are in the bar from 1024px and in the lower left corner of the stage below that. Captions are on from the start. A name turns yellow with voice bars while that person speaks, the candidate's own picture gets a yellow border when they are asked, and a red banner with "Unmute" shows when they are needed or heard while on mute. The microphone is never turned on for them. Every AI person is called "AI", also in 2D. Differences from the artifact: a camera button when video is recorded, a line with the candidate's side when one is assigned, texts for connecting and lost connections, an "End the call" button in the pause dialog, and its words about the recording, which goes on during a pause. When the time reaches 0:00, a pop-up that nobody can close says "Your time is finished" and that the HR team will get back to them (`DiscussionTimeUp`). The moderator has 20 seconds to say goodbye, then the page ends the call. The last screen says "Your discussion time is finished". The artifact does not show this yet. In older calls with an interview after the discussion there is no such pop-up.
- **Coding questions and work tasks** (`src/features/candidatePortal/components/session/`): the attempt's `kind` decides which room opens. A coding question of a test shows the problem and the editor: side by side on wide screens, as tabs on phones. It has no run button, because the backend never runs the code of a test. A work task shows its brief beside the fields it asks for. When it asks for code, the editor has the tests and the "own input" below it, and pills switch between the problems when there are several. Each problem keeps its code, language and results, and only one can run at a time. The answers in the report show the code and the hidden tests of each problem (`CodeTestResults`). A task with a project adds the file list, the editor, the tests and the preview. The timer stays in the bar at the top of the page. This differs from the artifact, because the API has no matching data: a test question does not run code, there is no "Submit problem" button for one problem (answers save by themselves and the whole test is submitted once) and there are no difficulty, topic or hints. The artifact does not show the "own input" test, the work task or the project room yet.
- **Code editor**: use `CodeEditor` from `src/components/codeEditor.tsx` (CodeMirror 6, loaded only when it is shown). It takes its colours from the tokens. It only edits: code runs on the backend, never in the browser.
- **Interview on a candidate's page** (`src/features/voiceInterviews`; screens say “Interview”, never “Voice interview”): the side column holds the invitation. Its link, its code and the page where the candidate types the code show there, each with its own Copy button, for people who may invite and while the candidate can still use them. Without rounds, the card has a button to set them up in the opening. With rounds, the page of someone who was added to an opening has the same actions and results as a campaign candidate, and never sends the reader to a campaign. “Enable proctoring” is in the forms on this page that make a link: “Move forward” to the interview, the first interview time and a new link. The pop-up that creates them shows them too. The results sit under the details: the recordings, then one of "Assessment", "What was said" and "Notes about the call". Levels are words (Strong, Adequate, Limited, Not shown), never numbers, and notes are never called proof. The artifact has no board for these states.
- Support 320 CSS px width and 400% zoom without loss or two-dimensional scrolling, except for data tables. Keep table scrolling local and keyboard accessible.
- Use logical CSS properties for RTL readiness; test long names, translated strings and large text.

## 7. Component contracts

### Brand

Use `Logo` from `src/components/logo.tsx`: `tone="default"` on white, `tone="onPrimary"` on teal. Never redraw it or change its colours. The name is always "Verviq AI".

### Buttons and links

`Button` variants match the artifact: `default` (teal), `sun` (highlight, at most one in a view), `outline`, `secondary` (mint), `ghost`, `destructive`, `link`. The default height is 44px; use `sm` only inside tables and toolbars. In a form on a page, the submit button is full width; in a pop-up it sits in the footer beside Cancel. While it works, show its pending label and block a second submit.
Use native buttons for actions and anchors for navigation. Explicit type=button for non-submit actions. Icon-only buttons need accessible names and visible tooltips on hover AND focus. Avoid nested interactive elements. Aim for 44x44 CSS px targets; the WCAG 2.5.8 AA minimum is 24x24 CSS px. Do not rely on hover.

A disabled button is grey (`disabled` tokens) in every variant, including while it works; `ghost` and `link` stay without a background. Grey differs from the artifact, which draws disabled buttons in `muted`.
A row action that takes something away uses the `outline-destructive` variant.

### Badges, notes and cards

Badge: round, 14px bold; `secondary` is neutral, `success`, `warning` and `danger` carry status, `sun` highlights. Labels of API values have one home each: stages and sources in `src/lib/candidateStage.ts`, kinds of round in `src/lib/roundKind.ts`, interviewer roles in `src/lib/interviewerRole.ts`. Do not write them again in a feature. For a value that comes from the API, use `getStageDisplay` or `labelOf`, so one that the app does not know yet shows as plain words. `Note` (`src/components/note.tsx`): a `muted` box with a 16px radius for side information. Card: white with a border, or a `secondary`, `sun-soft`, `coral-soft` or `muted` fill without one.

### Forms

Shared controls, so that no feature builds its own:

- Text input: `TextInput` (`src/components/textInput.tsx`). Props for `label`, `hideLabel`, `description`, `error`, `startIcon`, `endAction`, and `value` with `onValueChange` and `debounceMs` (300 for a search). A controlled `type="search"` field has its own animated "Clear search" button, which empties it at once. In a react-hook-form form use `TextField` (`components/form/textField.tsx`), which is built on it.
- Search: `SearchInput` (`src/components/searchInput.tsx`), for every search field. It brings the icon, the clear button, the 300 ms pause, the 200 character limit and the width. Give it `label`, `placeholder`, `value` and `onValueChange`, and in a row of filters `containerClassName="flex-1 basis-64"`. Do not build a search from `TextInput`, and do not debounce its value again.
- Dropdown: `SelectField` (`src/components/selectField.tsx`). Props for `label`, `options`, `value`, `onValueChange`, `placeholder`, `error`. One choice by default; with `multiple`, the value is a list. The menu opens below the field, as wide as the field, no taller than 20rem before it scrolls, with 44px rows, and marks the chosen ones with a tick.
- Date: `TextInput` or `TextField` with `type="date"` or `type="datetime-local"` (`src/components/dateInput.tsx`). The date can be typed, and the button in the field opens the app's `Calendar` in place of the browser's: round 40px days, the chosen one teal, today `sun-soft`, dropdowns for month and year, then "Today" and "Clear" (or a time and "Done"). It keeps to `min` and `max`. A tap in the field on a phone opens the phone's own picker. The UI artifact shows no open calendar, so this is the reference.

Use visible labels linked to controls; placeholders are examples, not labels. Use native input types, autocomplete and inputmode where appropriate. Group related fields with fieldset/legend. Set `required` on every required field: its label then shows a red star (`FieldLabel`, hidden from screen readers, which hear "required" from the field). An optional field has a plain label. Provide concise instructions before input. On validation, retain entered values, identify errors in text, associate with aria-describedby and aria-invalid, and move focus to the first field with an error. Fields validate on change, on blur and on submit (`mode: 'all'`). Provide correction suggestions. Handle server errors, duplicate submissions, pending state and retries; do not disable submit without explaining why.
Password fields always have an eye button inside the field that shows and hides the password. A new password has 8 to 128 characters, the API's limits, with a line of small text under the field that counts down to it and turns into a green tick. Never block paste or password managers.

### Buttons and submitting

Buttons and checkboxes use the pointer cursor, and the not-allowed cursor when disabled. While a form submits, its fields and buttons are disabled: wrap them in `FormFields` (`components/form/formFields.tsx`).

### Navigation

Use header, nav, main and footer landmarks; label multiple navs. Provide skip-to-content link. Indicate the current page with aria-current=page and a filled `sun-soft` pill. Use descriptive link names. The main menu is `AppSidebar` (`components/layout/appSidebar.tsx`): a floating panel 264px wide, 12px from the edges with 28px corners, which collapses to icons with tooltips (remembered, also ⌘B or Ctrl+B) and opens as a drawer below 768px. It holds the logo, the menu and an organisation's credits. When an organisation has no credits left, its owner sees every entry except Payments with a lock icon at the end, and a “Purchase credits” tooltip on hover and keyboard focus; the entry then leads to the page that buys credits. This state is not in the UI artifact yet. Entries that belong together sit under a named group that opens and closes (`group` in `lib/rbac/routes.ts`), such as Organisation management for the super admin; collapsed to icons, the menu shows the group's entries directly. The header (`components/layout/appHeader.tsx`) floats in the same style and stays in view: it has the same inset and corners and holds the profile menu (name with the organisation below it; My account, Log out), and on phones also the logo, credits and menu button. This floating style differs from the artifact's flat sidebar. The sidebar logo's bars move continuously, an agreed exception to the 5 second motion rule, and stay still under reduced motion. Each menu entry has a 20px Lucide icon before its label, hidden from assistive technology (`features/auth/components/navIcons.ts`). Its parts animate once, in under 1.5 seconds, on hover and keyboard focus (on touch screens, when its page is current), for example windows lighting up or chart bars drawing (`styles/navIcons.css`). Nothing loops, and icons stay still under reduced motion. On client-side navigation update document title and manage focus to main heading or equivalent. Mobile menu has an accessible name, expanded state, Escape dismissal and focus return.

### Waiting and result screens

A screen that is only waiting, or only reporting a result, is centred: a `StatusArt` graphic (`src/components/statusArt.tsx`), a heading, one line of text, then a `LinearProgress` while waiting or the actions after. After 5 seconds of waiting, say that it is taking longer than usual.

While AI prepares the skills, the rounds or the questions of an opening, `AiWorkingArt` (`src/components/aiWorkingArt.tsx`) replaces `StatusArt`: AI reads a page, pieces of text leave it and cards circle around it in 3D. It is made with CSS only, stops when the app no longer checks for the result, and is still with reduced motion. The artifact does not show this state yet.

### Dialogs and overlays

Pop-ups use `Modal` (`src/components/modal.tsx`): `title`, `description`, `icon`, `size` (`sm`, `md`, `lg`), `showCloseButton` and `closeOnOutsideClick` (off), with the content as children. Actions go in `ModalFooter`, `ModalCancel` first: side by side at the end, stacked on a phone. Pass `isBusy` while saving, which keeps the pop-up open. Cross, Cancel and Escape never validate a field; `Modal` handles this, so a form does nothing. To ask before an action use `ConfirmDialog`. Close and Cancel are outlined buttons. The backdrop is 40% black with a light blur; pop-ups slide up with a fade in 250ms and slide down in 200ms, with no animation under reduced motion, and keep their content while leaving.
Prefer native dialog with showModal() or a tested accessible primitive. Provide accessible title, initial focus appropriate to content, contained tab order, Escape close where appropriate, visible close/cancel, inert background and focus restoration. For destructive confirmation focus the safe action first; name the item and consequence. Avoid nested dialogs. Tooltips are supplemental, dismissible, hoverable and persistent while needed; never hide essential instructions in them.

### Tabs, menus and disclosures

Use native details for simple disclosures where appropriate. For true tabs use tablist/tab/tabpanel, selected state, roving focus and arrow-key behavior per APG. Use menu semantics only for application menus with the full keyboard model; ordinary navigation is a list of links. Use `SelectField` for selection (see Forms). Follow APG combobox pattern for searchable selection; test keyboard, empty results, loading and screen readers.

The campaign pages (Campaigns, All candidates, Messages, Deletion requests) share a row of links that looks like tabs (`CampaignTabs`), above the page title. "Deletion requests" is for the owner, and shows how many people wait. The two candidate types are a slim strip under the title. This differs from the artifact, which has a "See all candidates" button and two large cards at the bottom of the list, and does not show messages or deletion requests.

### Feedback and status

Success, warning, danger and info use semantic background/text pairs. Include icon plus text, not color alone. Use role=status or polite live regions for non-urgent asynchronous updates; reserve role=alert for urgent messages. Do not announce every keystroke or timer tick. Toasts must not be the sole location of critical information; provide persistent errors and a dismiss control. Show a toast only with `notify` (`src/lib/notify.ts`): `success`, `info`, `warning` or `danger`. Each has its status colours, an icon and a close button, and shows at the top right; warnings and dangers stay for 8 seconds. Do not import `toast` from `sonner` in a feature. Loading skeletons are decorative and hidden from assistive tech; expose loading state with aria-busy and a concise status. Respect reduced motion.

### Tables and charts

A page whose API is not ready shows `ComingSoon` (`src/components/comingSoon.tsx`): its title, a clock, “Coming soon”, one sentence on what the page will do and, where there is one, a button to the page that works today. Never show sample data. This state is not in the UI artifact yet.

Build every data table with `DataTable` (`src/components/dataTable.tsx`): pass columns and data. It holds the look, the shimmer rows and the error and empty states, so a feature does not write table markup.
The first load shows shimmer rows. On admin lists a later search, filter or page change shows them again, as many as were on screen; elsewhere the current rows stay, dimmed, under a `LinearProgress` bar (`src/components/linearProgress.tsx`). `EmptyState` is centred, with an icon that hints at what is missing.
Row actions sit in a last column headed "Actions", built with `RowActions` and `RowAction` (`src/components/rowActions.tsx`): outlined buttons with an icon and a text label, red for an action that takes something away.
Where the actions would push a table sideways, put them behind one "⋯" button with `RowMenu` and `RowMenuItem` (same file), and mark the column `isActions`. `stackWhenNarrow` shows each row as a labelled card when the table's area is narrower than 896px. Every paged list, including one in a panel or a dialog, shows `PageControls` with the row range and a choice of 10, 20, 30 or 40 rows. The page and size live in the URL (`usePagination`), or in `useLocalPagination` for a panel or a dialog. `PageControls` (`src/components/pageControls.tsx`) puts the row range and the page size on the left, and round page buttons between two arrows on the right: `1 … 4 5 6 … 20`, with the current page as a `sun-soft` pill. Where its area is narrower than 448px it shows “Page 2 of 9” between 44px arrows instead, and a list with one page has no page buttons. The UI artifact has no pagination yet, so this is the reference. The organisations list puts its actions behind the "⋯" menu (this differs from the artifact, which shows buttons in the row), and uses cards and the page size bar. A details page has a header card, a row of `StatPanel` figures and then tabs, with the open tab in the URL. Every screen loads with a skeleton of its own shape, built from `components/skeletons.tsx` and used for both the route fallback and the pending query.
Use semantic table, caption and scoped headers. Sort controls are buttons with aria-sort on the sorted header. Provide accessible names for row actions. Keep mobile tables scrollable or provide equivalent labeled cards; preserve all data. Charts need a text summary and accessible data table, distinct markers/labels and sufficient contrast; do not rely on color alone.

### Shared components for the workspace

Named after the artifact's "Common components" page, in `src/components/`:

| Need                     | Component                                                                                                                                                                                                                                                                       |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Page title, teal opening | `PageHeader`, `HeroBand`; a nested page gets its back button in the header from `lib/navigation/getParentPage.ts`                                                                                                                                                               |
| Card, one large number   | `Panel` (`tone`: default, mint, sun, coral, muted), `StatPanel`                                                                                                                                                                                                                 |
| Progress and scores      | `ProgressBar`, `BarList`, `ScoreRing`, `LevelBars`, `Steps`                                                                                                                                                                                                                     |
| Choices                  | `FilterPills`, `PillButton`, `OptionCard`, `PercentStepper`, `SelectBox`                                                                                                                                                                                                        |
| Text pieces              | `Chip` (tones default, success, sun, warning; with `onRemove` it is 36px tall with a 28px remove button), `Initials`, `KeyValueList`, `LineList`                                                                                                                                |
| Rows of data             | `DataTable`, `RowActions`                                                                                                                                                                                                                                                       |
| Tabs of a page           | `PageTabsList` inside `Tabs`, with the open tab in the URL. The owner's Payments page ("Billing" in the artifact) has Overview, Invoices, Orders and Credit history; the artifact shows them under each other, with the billing details, which are now only on the payment page |
| Upload                   | `FileDrop`; `isReading` highlights it in mint and animates its picture, and `lookingFor` (also on its own, `LookingFor`) adds four labels that light up in turn                                                                                                                 |
| Loading, error, empty    | `AsyncContent`, `EmptyState`                                                                                                                                                                                                                                                    |
| Pictures                 | `Illustration`, with its files in `public/illustrations`                                                                                                                                                                                                                        |

## 8. Interview-specific flows and edge cases

- **Before session:** explain duration, format, recording, data use and permissions before requesting camera/microphone access. Offer device selection, permission-denied guidance, retry and accessible alternatives where feasible. Never start recording silently.
- **Live session:** show question text, current step, recording/mute state and clearly labeled controls. Provide keyboard access, visible focus and accessible names. Support captions/transcripts for relevant audio/video; provide equivalent alternatives where required. Do not rely on audio cues alone.
- **Timing:** communicate limits in advance; offer adjustment, extension or untimed accommodation where applicable under WCAG 2.2.1. Explain exceptions if timing is essential. Warn before expiry, provide accessible extension controls when required, and avoid constant screen reader announcements. Pause where product rules permit.
- **Interruption:** handle network loss, device removal, permission revocation, reconnect, refresh, expired session and partial upload. Show persistent state, save progress where possible, prevent duplicate submissions, and explain whether recording is active. Never claim a save succeeded before confirmation.
- **Question and answer:** support long questions, multiline answers, keyboard input, copy/paste where permitted, IME composition and screen readers. Do not hijack browser shortcuts. Warn before leaving with unsaved work; provide save/retry and avoid data loss.
- **Completion:** confirm final submission when irreversible; show pending processing, success and failure separately. Provide a clear recovery path. Report generation may be delayed; avoid endless spinners.
- **Feedback and scores:** label score scale and meaning, show textual explanations, distinguish missing data from zero, and avoid implying certainty from automated evaluation. Provide accessible alternatives to charts. Protect sensitive interview content from accidental exposure.
- **Scheduling:** show timezone explicitly, handle DST, past dates, conflicts, rescheduling and cancellation. Use accessible date input or keyboard-operable picker with text entry.
- **Destructive actions:** identify affected records, confirm irreversible deletion, offer undo where possible, and handle partial failure.
- **Empty/error states:** distinguish no data, filtered-out data, offline, unauthorized and server failure. Offer a relevant next action; do not expose internal errors.
- **Privacy:** avoid sensitive content in URLs, notifications, logs and analytics; clearly communicate recording and retention controls. This is a product requirement, not a substitute for legal review.

## 9. Accessibility implementation requirements

- WCAG 2.2 AA: keyboard operation, no keyboard trap, logical focus order, visible focus, focus not entirely obscured, meaningful names/roles/states, status messages and error identification.
- Use native HTML first; ARIA adds semantics, not keyboard behavior. Never hide a focusable element with aria-hidden. Decorative icons use aria-hidden=true.
- Support 200% text resize, 320px reflow, text spacing overrides (line height 1.5, paragraph spacing 2em, letter spacing .12em, word spacing .16em) without clipping.
- Respect reduced motion and forced colors. Avoid flashing; meet WCAG flash thresholds. Provide pause/stop controls for applicable moving or auto-updating content.
- Support pointer cancellation, alternatives to dragging, and visible label text included in accessible names. Avoid motion-only interactions.
- Provide meaningful alt text for informative images, empty alt for decorative images, captions and audio descriptions or alternatives as required for media.
- Test authentication against WCAG 3.3.8: allow password managers and paste; provide accessible alternatives to cognitive tests. Avoid redundant entry within a process where required.
- Set document language and mark language changes. Use clear, concise language. Ensure all functionality works with keyboard, touch and assistive technology.
- Test target sizes, focus visibility, contrast, hover content and responsive behavior in actual component states. WCAG conformance applies to full pages and complete processes, not isolated tokens.

## 10. Suggested code organization

Adapt to the existing framework; do not create duplicate systems.

```text
src/
  styles/globals.css    # tokens, heading styles, keyframes
  components/
    ui/                 # shadcn primitives: button, input, badge, dialog, table
    form/               # text field, password field, submit button, form error
    layout/             # app shell
    logo.tsx            # and other shared components
  features/<name>/      # screens built from the shared components
```

Component API should expose variants, sizes, disabled/loading states, accessible labels and native attributes. Prefer composition over page-specific overrides. Document states and examples in a component catalog. Keep one source of truth for tokens; review changes with contrast tests.

## 11. Verification and release checklist

- [ ] All semantic token pairings tested with unrounded contrast calculations.
- [ ] Every component has default, hover, focus, active, selected, disabled, loading and error states where applicable.
- [ ] Keyboard-only walkthrough of login, scheduling, interview, report and settings.
- [ ] Screen reader checks with NVDA + Firefox/Chrome and VoiceOver + Safari; test mobile with TalkBack/VoiceOver where supported.
- [ ] Automated axe-core or equivalent checks in component and end-to-end tests; investigate all findings. Automation does not establish conformance.
- [ ] Zoom 200% text and 400% page; 320px viewport, text spacing overrides, long content and localization.
- [ ] Reduced motion, forced colors, high contrast, touch target sizes, orientation and sticky overlays.
- [ ] Permission denial, offline/reconnect, expired session, time limits, unsaved changes and retry paths.
- [ ] Manual review with disabled users where possible; document issues, owners and remediation before release.

## 12. References

- [WCAG 2.2 normative standard](https://www.w3.org/TR/WCAG22/)
- [Understanding WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/)
- [ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/)
- [Keyboard interface practices](https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface/)
- [Modal dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)
- [Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html)
- [Nunito](https://fonts.google.com/specimen/Nunito)
