# Specious Coda-Bishop — Portfolio

**Live site:** [iamspecious.github.io/portfolio](https://iamspecious.github.io/portfolio)

Operations professional with over a decade across people operations, strategic HR, community management, and technical support — drawn to the places where things aren't quite working and the structural reason why. Also genuinely technically curious: working knowledge of network analysis, log review, and vulnerability scanning sits alongside the operations background. Tech writer and YouTube creator ([LoreBySpec](https://www.youtube.com/@lorebyspec)).

---

## Roadmap boards

The About tab has a "Now & next" board with four columns: Now building, Up next, Requested, and Recently shipped. It's filled from `roadmap.json` by `roadmap.js`, so updating it means editing that one file, not the HTML. Each item takes a `title`, and optionally a `note`, a `link` (a page, or a card on this site such as `#proj-sql-90`) and a `date`. Mark something that isn't on the site yet with `"notPublic": true`: it shows a "Not public yet" tag and no link. Change `updated` when you edit it. The "Suggest something" link opens a GitHub issue.

The Playbooks tab has its own board in the same format, read from `playbooks-roadmap.json`: Working on now, Requested, In the pipeline, and Shipped. `roadmap.js` draws any `.roadmap-board` element from the file named in its `data-src`, so another tab can get a board by adding that element and a JSON file.

## Projects

The live site organises projects by category (AI Tools, Engineering, Hardware, Research, Writing & Docs, Operations, Strategy, Consulting) with filter buttons in the Projects tab; a project can sit in more than one. Projects are listed newest first, with a toggle to flip to oldest first. Sorting uses each project's start date, never its latest dev log entry: every `project-block` in `index.html` carries a `data-date="YYYY-MM-DD"` for when the project began, and the page sorts by it (a block without one counts as newest). Give every new project a `data-date`, and don't change it when the project gets new work.

### AI Tools & Engineering

| Project | What it does | Status |
|---|---|---|
| [Digital Spec — Portfolio Front Door](https://iamspecious.github.io/portfolio) | Branching, visual-novel-style visitor guide built as an overlay on the static portfolio — routes visitors by what brought them (hiring, curious, browsing) and curates content via a tagged portfolio index. No AI: every path is pre-programmed. Collapses to a docked tab, never traps anyone | Live |
| [Portfolio Search](https://iamspecious.github.io/portfolio) | Header search bar, on every tab — type a tool ("PostHog"), a discipline ("writing," "HR"), or a project name and jump straight to every matching work role, case study, project, and document. Queries the same tagged portfolio index Digital Spec routes through. No backend, no AI, no fuzzy matching | Live |
| [Error Log Interpreter](https://iamspecious.github.io/portfolio/error-interpreter.html) | Paste a browser console error, build failure, or stack trace — get a plain-English breakdown that separates where the error surfaces from where it actually originated, with concrete steps and error-handling coaching | Live |
| [Debug Helper](https://iamspecious.github.io/portfolio/debug-helper.html) | Structured debugging coach for three modes: you have an error, code runs but does the wrong thing, or total silence — specifically addresses hidden failure cases like swallowed catch blocks and missing await | Live |
| [LoreBySpec Creator Tool](https://iamspecious.github.io/portfolio/creator-tool.html) | Two-mode content assistant for the YouTube channel: Video Ideas (paste a topic, get five titled angles with hooks) and Comment Reply (paste a viewer comment, get a drafted reply in a lore-nerd voice) | Live |
| [PostHog CSM Copilot](https://iamspecious.github.io/portfolio/posthog-cs-copilot.html) | Customer Success copilot for managing a 25–40 account portfolio: signal triage, response drafting, escalation strategy, and health assessment — encoded with PostHog's product suite, billing model, and customer type dynamics | In Progress |
| [PostHog CS Health Intelligence](./posthog-cs-health-intelligence/) | Research-backed prototype for the CS prioritisation gap: a structured account model and Python script that produces a ranked morning action list — signals individually surfaced with plain-English reasons and suggested actions, thresholds differentiated by customer type | Complete |
| [FAQ Chatbot](https://iamspecious.github.io/portfolio/faq-chatbot.html) | Paste docs, ask a question, get a grounded answer — or "not in our docs" when it's not there. No hallucination, no backend | Live |
| [Support Ticket Triage Tool](https://iamspecious.github.io/portfolio/support-triage.html) | Paste a customer message or error log, get a category, colour-coded urgency level, and a ready-to-send draft reply | Live |
| [KH Lore Consistency Checker](https://iamspecious.github.io/portfolio/lore-checker.html) | AI theory stress-tester for Kingdom Hearts canon — paste a theory, supply wiki links, get structured contradictions, weaknesses, and a verdict | In Progress |
| [Date Proposal Website](https://iamspecious.github.io/portfolio/date-proposal/) | Recreation and technical deconstruction of a viral date-proposal website — running No button, progressive preference questions, live restaurant/event/cinema discovery via three APIs, and a downloadable calendar invite | In Progress |
| Role Fit Watcher | Scheduled morning agent that pulls ~24 companies' public ATS feeds (Ashby, Greenhouse, Workable, Teamtailor), filters every posting on company/role/location gates, judges the survivors against a written fit matrix, dedups against a state file, and posts a reasoned digest of only the new, remote-from-Germany roles worth acting on. No scraping, no backend | Live (private) |
| Role-Fit Evaluator | Decision matrix for whether a role is worth the hours of curating a CV: scores a job description against a fixed profile across seven weighted dimensions behind a dealbreaker gate, and returns a verdict (Strong / Stretch / Weak / No-go) with the bridges to lead with and the real gaps. A five-tab spreadsheet engine plus a runbook | Internal tool |
| KH Description Optimizer | Rewrites old LoreBySpec video descriptions for YouTube search in one pass: a rewritten description, 3–5 lore-aware hashtags, and backend tags trimmed to YouTube's 500-character limit, with a built-in Kingdom Hearts lore dictionary. Runs as a Cowork artifact | Live (private) |
| YouTube A/B Testing Tool | Paste a video script, get three title and thumbnail variants built on different levers (Curiosity, Bold Claim, List/Authority), with thumbnail concept briefs and an over-promise flag. Runs as a Cowork artifact | Live (private) |
| KH Title & Thumbnail Audit | Visual audit of all 69 LoreBySpec videos against a 22-point rubric, turned into a redo list ranked by weakness × views, plus finished reference thumbnails for the priority videos | Complete |
| [LoreBySpec Thumbnail Maker](https://iamspecious.github.io/portfolio/thumbnail-maker/) | One-page browser tool for channel thumbnails: drop in a screenshot and an optional character cut-out, type 2–4 words, and download a 1280×720 PNG in the house style. 2.0 adds a halo around the character and a split-view layout. Images never leave your browser | Live |
| [HR Webhook Integration Layer](./hr-webhook-integration-layer/) | Webhook receiver and integration layer across HiBob, Ashby and Remote, built around the fact that the three platforms disagree about what a failed delivery means. Python (standard library), SQLite, and a sketched n8n workflow; written for Remote's sandbox, with documented-payload simulators for HiBob and Ashby | Complete |
| [SQL 90: learning Postgres in public](https://github.com/iamspecious/sql-90) | 90-day SQL challenge (Oct 2026 to Jan 2027) going from foundational SQL to complex Postgres queries for Support Engineer roles. Every query is my own, wrong attempts stay as written, with a weekly devlog, a mistake log, and a day-0 baseline | In Progress |
| [Books, Tech, Films and Anime by Spec](https://iamspecious.github.io/reads/) | A live site for what I read, play and watch. My Bluesky posts and Letterboxd diary file themselves into logs for each book, game, film and show, with covers and genres from free public sources (AniList, Wikidata, Open Library, Steam, Wikipedia) and a board of what's next. Jekyll and Python on GitHub Pages and Actions, built with Claude Code to house rules I set; [repo](https://github.com/iamspecious/reads) | Live |
| [Tarot Machine](./tarot-machine/) | First hardware build: a pocket tarot-draw gadget on an M5StickS3 (ESP32-S3), inspired by Finbarre Snarey's TAROTRON 2000. Press a button and it draws a random card from my own 78 meanings, shows 1-bit card art tinted by suit, and flips to the meaning with tap/hold controls on one button. Sound and voice are next | In Progress |

### Writing & Docs

Portfolio samples demonstrating technical writing across different audiences, domains, and registers.

| Project | What it does | Status |
|---|---|---|
| [Technical Writing Portfolio](https://iamspecious.github.io/portfolio/technical-writing-portfolio.html) | Four reference-quality playbooks across ops and HR systems: API troubleshooting (Zendesk→Slack), SQL missing data audit, EOR payroll explainer for non-technical stakeholders, and tiered support escalation logic | Complete |
| [SaaS Integration Failure Diagnostic Guide](https://iamspecious.github.io/portfolio/support-guide.html) | Support enablement document for Tier 1/2 agents covering webhook delivery failures, API authentication breakdowns, and HRIS sync errors — structured to reduce unnecessary escalations | Complete |
| [Cat API Documentation](https://iamspecious.github.io/portfolio/cat-api-documentation.html) | Professional API reference documentation covering authentication, parameters, response schema, error states, and pagination — structured to Stripe/Twilio standards | Complete |
| [Voice & Tone Guide](https://iamspecious.github.io/portfolio/voice-and-tone-guide.html) | Internal contributor guide defining voice, tone, and writing standards for technical documentation teams — principled definitions, tone-by-context frameworks, and a contributor checklist | Complete |
| [Voice Adaptation Showcase](https://iamspecious.github.io/portfolio/voice-adaptation-showcase) | The same how-to content written three times — calibrated to Apple, Mailchimp, and PostHog's documented voice principles — with reflections on what required the most deliberate adjustment in each | Complete |
| [PostHog First-Run Audit](https://iamspecious.github.io/portfolio/posthog-first-run-audit.html) | Field report from installing PostHog cold on this site as a genuine first-time user: seven findings documented live (a wizard with no exit, an ambiguous SDK label, an OAuth redirect with no success state), four GitHub issues and a docs PR filed | Complete |
| [Surviving Cancellation: A Crisis Playbook](https://iamspecious.github.io/portfolio/crisis-playbook/) | An open, living playbook (CC BY 4.0) for studios, open-source projects and community teams with no crisis procedure: a six-class incident taxonomy, a five-role command structure, eight response templates, and a printable [one-page quick reference](https://iamspecious.github.io/portfolio/crisis-playbook/one-page.html). [Markdown download](https://iamspecious.github.io/portfolio/crisis-playbook/crisis-playbook-v1.0.md) | Live (v1.0) |
| [People Practice Playbook, Vol. 1: Job Architecture and Levelling](https://iamspecious.github.io/portfolio/people-practice-playbook/) | An open, living playbook (CC BY-SA 4.0) for anyone stuck on job levels at a 50 to 500 person company. It starts with working out which problem you actually have, and leans on research where it exists and says so where it doesn't. [Markdown download](https://iamspecious.github.io/portfolio/people-practice-playbook/people-practice-playbook-v0.2.md) | Live (v0.2) |
| [People Practice Playbook, Vol. 2: Onboarding New Hires](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-2/) | An open, living playbook (CC BY-SA 4.0) for building onboarding from offer accepted to six months in. It covers what the research says, where it runs out, and what I'd do, with templates you can copy. [Markdown download](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-2/people-practice-playbook-vol2-v0.1.1.md) | Live (v0.1.1) |
| [People Practice Playbook, Vol. 3: Building HR Tools with AI](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-3/) | An open, living playbook (CC BY-SA 4.0) for anyone being asked to approve, fund or build an HR tool with AI. It explains vibe coding versus AI-assisted engineering, what building really costs, and the guardrails to put in place if you go ahead anyway. [Markdown download](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-3/people-practice-playbook-vol3-v0.1.1.md) | Live (v0.1.1) |
| [People Practice Playbook, Vol. 4: Safety Plans](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-4/) | An open, living playbook (CC BY-SA 4.0) on safety plans: what they are, why everyone should have one, what goes in one, and what HR, managers and employers of any size should do when someone comes to them, including around pregnancy, fertility and loss. Crisis and support services for Canada, the US, the UK, Ireland, Germany and Australia were checked against each service's own website or a government page. [Markdown download](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-4/people-practice-playbook-vol4-v0.3.1.md) | Live (v0.3.1) |
| [People Practice Playbook, Vol. 5: Menstruation and Menopause at Work](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-5/) | An open, living playbook (CC BY-SA 4.0) on supporting periods, perimenopause, menopause and related conditions at work. It covers what the evidence shows and where it runs out, the choices an organisation has to make, how to have the conversation, and how to make support work without anyone having to explain themselves. [Markdown download](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-5/people-practice-playbook-vol5-v0.1.1.md) | Live (v0.1.1) |
| [People Practice Playbook, Vol. 6: Pregnancy, Pregnancy Loss and Fertility at Work](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-6/) | An open, living playbook (CC BY-SA 4.0) on supporting fertility treatment, pregnancy and every way a pregnancy can end at work. It covers what the evidence shows and where it runs out, the choices an organisation has to make, how to have the conversation, and how to make support work without anyone having to explain themselves or be judged for how they feel. [Markdown download](https://iamspecious.github.io/portfolio/people-practice-playbook/vol-6/people-practice-playbook-vol6-v0.1.1.md) | Live (v0.1.1) |

### Research

| Project | What it does | Status |
|---|---|---|
| [PregVoice](https://iamspecious.github.io/portfolio/pregvoice.html) | Accessibility project: independent pregnancy test result reading for blind and visually impaired users via on-device ML, audio, and haptics | Research & Planning |

### Case Studies

Fourteen case studies in their own tab, sortable newest or oldest first. Four are narrative deep-dives into real engagements; ten are advisory cases, shorter write-ups of a question someone brought and the diagnosis behind the answer. Each one shows the diagnostic thinking, not just the outcome.

| Case Study | Context |
|---|---|
| Turning a Gmail Inbox Into an Actual Support System | Spec Solutions · Customer Support Operations · 2025 |
| Rebuilding a Denim Brand, Top to Tail | Customer Experience & Operations · Early-stage made-to-order denim brand · 2024–2025 |
| Diagnosing a Widget That Failed Four Different Ways | Stamped.io · Technical Support · 2020 |
| Keeping a €3M Project Aligned Across Borders, Without Authority | Learnovate Centre, Trinity College Dublin · Project Management · 2016–2017 |

**Advisory cases**

| Case Study | Context |
|---|---|
| The ladder question that wasn't about ladders | People Operations · Job Architecture · Oct–Nov 2026 |
| The metric that measures the wrong thing | People Operations · Metrics · Oct–Nov 2026 |
| Making AI usable in a function that handles personal data | People Operations · Data Privacy · AI Governance · Oct–Nov 2026 |
| Scoping an onboarding deck that didn't need a nationality | People Operations · Onboarding · Accessibility · Remote Work · Oct–Nov 2026 |
| Cross-border employment: the question behind the question | People Operations · Employment Law · Cross-border · Sep–Oct 2026 |
| Remote-first contracts and the flexibility that isn't there | Employment Law · Remote Work · Accessibility · Cross-border · Q3 2026 |
| The evidence gap at Director level | People Operations · Job Architecture · Career · Q3 2026 |
| Pre-employment conduct and the limits of the contract | Hiring · Employment Law · Q3 2026 |
| Assessment design: format decided before the goal | Hiring · Assessment Design · Q3 2026 |
| Correcting a circulating misconception | Hiring · Assessment Design · Q3 2026 |

### Consulting

Five consulting engagements covering sponsorship strategy, business relocation, leadership coaching, support ops optimisation, and niche market development — visible in the Projects tab on the live site.

---

## Dev Logs

Every AI tool and engineering project has a running dev log embedded directly in the portfolio: build notes recording decisions, dead ends, pivots, and constraints as they happened. The log is the artefact. Projects with their own folder (`date-proposal/`, `hr-webhook-integration-layer/`, `posthog-cs-health-intelligence/`, `tarot-machine/`) also keep a `DEVLOG.md` and `README.md` there.

**See the dev logs on the live site** → [iamspecious.github.io/portfolio](https://iamspecious.github.io/portfolio) (Projects tab)

---

## Stack

The site and its browser tools are static and client-side: no backend of my own, no database, no hosting cost.

- **Languages:** HTML, CSS, JavaScript; Python for the prototypes and the webhook layer; C++ (Arduino) for the Tarot Machine
- **AI:** Claude API (Anthropic): Haiku 4.5 by default, Sonnet 4.6 selectable in the UI
- **Claude calls from the browser:** a small Cloudflare Worker ([`proxy/worker.js`](./proxy/worker.js)) that only adds CORS headers; visitors supply their own API key
- **External APIs:** Foursquare (venues), Eventbrite (events), TMDB (films)
- **URL fetching:** Jina Reader (`r.jina.ai`) for client-side page fetching
- **Styling:** a 14 KB subset of Bootstrap 5.3's CSS ([`vendor/bootstrap-subset.css`](./vendor/bootstrap-subset.css)), cut down from 220 KB to the rules the page uses. Tabs are a few lines of the page's own JavaScript, so no framework JS loads
- **Analytics:** PostHog on the portfolio page
- **Hosting:** GitHub Pages (free, static)

The exceptions run outside the browser on purpose: the HR Webhook Integration Layer (Python, SQLite, n8n in Docker, run locally), the PostHog CS Health Intelligence prototype (a Python script), Role Fit Watcher (a scheduled agent), and the Tarot Machine (firmware on an ESP32-S3).

---

## How the site fits together

- **`index.html`** holds every tab: About, Work Experience, Case Studies, Projects, Working with Spec. Projects-tab blocks carry `data-date` (start date, for sorting) and `data-category` (filter buttons).
- **`portfolio-index.json`** is the tagged index of every work role, case study, project and document. Both Digital Spec and Portfolio Search read it. Tags come only from the controlled vocabulary in [`TAXONOMY.md`](./TAXONOMY.md).
- **`lanes.json`** defines Digital Spec's audience lanes as queries over those tags; **`front-door-config.json`** holds the dialogue that leads to them.
- **`portfolio-search.js`** searches titles, tags and summaries in the same index, plus a short synonym list.

Adding a project means: a block in `index.html` with an `id`, `data-date` and `data-category`; an entry in `portfolio-index.json` following the checklist in `TAXONOMY.md` §12; `keywords` for words a visitor might search that aren't in the title or summary (TAXONOMY.md §13); a row in this README; expected search words in `tools/search-lexicon.json`; and, for a standalone page, a description and Open Graph tags plus a back link to `index.html#<its card id>`.

**Dev logs** follow one format everywhere, on the site and in every `DEVLOG.md`: newest entry first, only the newest showing with older ones behind "show older entries", and dates as day month year (13 Nov 2026). To add an entry, write it anywhere in the log with a plain date (`2026-11-13 — what happened` on the site, `## Entry 012 — title` or `### 2026-11-13: title` in a DEVLOG.md), then run `python3 tools/devlogs.py`. It sorts, collapses and formats every log, and `tools/audit.py` fails if one drifts.

Every tab and item has a shareable link: `iamspecious.github.io/portfolio/#projects` opens the Projects tab, and `…/#proj-tarot-machine` opens the Tarot Machine card. The address bar updates as you browse, so you can copy a link from whatever is on screen.

## The JSON files, explained

JSON is a plain way to write lists and labels that programs can read. It can't hold comments, so here's what's inside each file. `null` means "nothing here", and `[]` is an empty list.

### `portfolio-index.json`: the list of work

One entry for each role, case study, project and document. The search and Digital Spec both read it, so a change here shows up in both.

- `id`: a short, unique name for the item.
- `schemaVersion`: which version of this layout it uses. Always 1 so far.
- `type`: `work`, `case-study`, `project` or `document`.
- `title`, `summary`: what people see on the card.
- `dateStart`, `dateEnd`: when it started and ended, as year and month. `present` means it's still going.
- `status`: how far along it is, such as `live` or `in-progress`. `null` for roles.
- `domains`, `evidence`, `context`, `tools`: tags: the subject, the skills it proves, the setting, and what was used. Only words listed in `TAXONOMY.md` are allowed.
- `keywords`: extra words people might search for. Optional.
- `anchor`: where it is. `#something` is a spot on the main page.
- `pageAnchor`: for an item with its own page: where its card is on the main page.
- `relatedIds`: other items worth seeing next.
- `audiencePin`, `audienceExclude`: forces an item into or out of a lane. `notes` must say why.
- `lensByAudience`: a different line about the item for each kind of visitor.
- `sectionsByLane`: which parts of a long case study to point each kind of visitor to.
- `notes`: notes for us. Visitors don't see them on the page, but the file is public.

### `lanes.json`: who sees what

A lane is one kind of visitor, such as someone hiring for customer support. Take `cs-support`:

- `label` and `description`: its name, and who it's for.
- `include`: show items with any of these subjects.
- `boost`: put items with these skills first. After that, newest comes first. That order is the same for every lane, and `front-door.js` sets it.
- `maxItems`: the most cards to show.
- `bucketCaps`: the most of one type. `_bucketCaps` at the top is the usual limit for every lane.

Names that start with `_` are settings or notes, not lanes.

### `front-door-config.json`: what Digital Spec says

- `startNode`: the first message.
- `nodes`: every message. Each has its `text`, and the `options`, which are the buttons. A button has a `label` and one place to go: `target` (another message), `lane` (a set of cards) or `action` (something else, such as closing the panel).
- `laneIntros`: what it says before showing a lane's cards.
- `buckets` and `bucketOrder`: the heading over each type of card, and the order they come in.
- `contacts`: the public email address and LinkedIn link.

### `tools/search-lexicon.json`: a test for the search

For each item, words a visitor might type to find it. `tools/audit.py` tries them all and tells you if one doesn't work. Visitors never use this file.

### `claude-prices.json`: what Claude costs

One line for each model the AI tools use. The label at the start is the model's exact name in code. `name` is its name on Anthropic's price page. `input` and `output` are US dollars per million tokens (a token is about four letters) for what we send and what comes back.

Six AI tools read this file each time they open. Don't edit the prices by hand: `tools/update-prices.py` copies them from Anthropic's page, and `.github/workflows/update-prices.yml` runs it once a day.

### `roadmap.json` and `playbooks-roadmap.json`

The boards on the About and Playbooks tabs. The start of this README explains them.

## Auditing

[`audits/`](./audits/) has the audit runbook and dated reports. Run these from the repo root:

- `python3 tools/audit.py` checks the index against the taxonomy and the page, the Digital Spec config and lanes, the search lexicon, local links, and this README.
- `python3 tools/build-playbooks.py` rebuilds the seven playbook pages from their markdown files. Edit the markdown, never the `index.html` in a playbook's folder. Needs [pandoc](https://pandoc.org/).
- `python3 tools/update-prices.py` checks the Claude prices against Anthropic's price page.
- `node tools/smoke-test.js` drives the page in a headless browser: every Digital Spec lane and card, a search for every item, and every filter. Serve the repo first with `python3 -m http.server 8765`.

---

## Background

**Writing:** Tech articles for Phandroid, Android Central, and Mobile Nations — reviews, guides, and feature coverage on consumer electronics and games.

**Consulting:** HR, operations, and business development. Employer of Record (EOR) solutions, market analysis, leadership coaching, support ops optimisation.

**Earlier:** Project Manager on a €3M EU-funded research project (Learnovate), Chief of People at Leaguepedia, Community Manager at Irish Tech Community.

**Contact:** work.specious@gmail.com
