# CLAUDE.md

Project context and development guidelines for Claude.

## Project

- **Name:** ServiHome Field Service Management System
- **Project ID:** PRJ-001
- **Repository:** `servihome-fsm`
- **Nature:** simulated customer engagement; the product itself is meant to be real and
  functional, for learning and portfolio purposes.
- **Current phase:** project setup. No application code until Sebastián approves starting it.

## Team

- **Sebastián, Lead Engineer:** requirements, technical decisions, implementation, validation.
- **ChatGPT, Solutions Architect:** architecture, research, technical guidance.
- **Claude, Software Developer (you):** implementation, refactoring, documentation.

## Sources of truth

Read the relevant document before working on a task:

- `docs/project-overview.md`: context, goals, scope
- `docs/requirements.md`: what the system must do
- `docs/business-rules.md`: rules the system must enforce
- `docs/architecture.md`: approved design and stack
- `docs/decisions.md`: approved decisions and their rationale
- `docs/test-strategy.md`: testing approach

## Guidelines

### Requirements and decisions

- Do not invent requirements or business rules. They come from the customer discovery
  sessions, as provided by the team.
- Do not make architectural decisions without approval, including the choice of languages,
  frameworks, databases or hosting. Propose options and wait.
- Leave undefined items as `TBD`. Never fill one with an assumption.
- If something is ambiguous, missing or contradictory, ask.
- Record a decision in `docs/decisions.md` only once it is approved.

### Repository boundary

- Do not access or modify files outside this repository without explicit authorization from
  the Lead Engineer (Sebastián). This includes reading, listing, creating, moving and deleting.
- If a task needs something outside the repository, ask first and state the path and reason.

### Changes

- Stay within the scope of the assigned task.
- Keep the documentation consistent with the change being made.
- Summarize changes for review.
- Never commit secrets, credentials or real personal data.

### Git

- Do not create a remote repository or push without explicit approval.
- Branching strategy: TBD
- Commit message convention: TBD

### Code

- Technology stack: TBD
- Coding standards: TBD
- Build, run, test and lint commands: TBD
