---
name: nls-acceptance-criteria
description: Write Given-When-Then acceptance criteria for a Jira ticket from the ticket, linked Confluence specs and domain docs, BEFORE implementation. Use when asked to create or refine acceptance criteria for a ticket.
---

# Acceptance criteria from specification

Produce acceptance criteria that describe what the system **should** do, derived from the
specification, so they can later be compared against an independent implementation.

## Independence rules (most important)

The criteria must not be derived from an implementation of this ticket.

- Do NOT read: git diffs, feature branches, implementation plans, `.github/exploration/`
  files, or earlier agent output for this ticket.
- Work against the main branch only. If the working tree has uncommitted changes or is
  on a feature branch, stop and tell the developer.
- Existing code on main may be read ONLY to locate affected components and understand
  current behavior. Current behavior is not a requirement: anything learned only from
  code is tagged `[code: confirm intended]`.

## Inputs

1. The implementation ticket pasted by the developer or fetched via a connector.
2. Linked or relevant documentation. If no connector is available, ask the developer
   to paste the relevant sections. Do not guess what the documentation says.
3. Documentation in repo, if present.
4. Repo context: `AGENTS.md` and linked instruction files.

## Procedure

1. Read the ticket. Classify the change:
   - **Behavioral**: changes something a user, client system or operator can observe.
   - **Technical with observable effect**: auth, deployment, performance, logging, config.
   - **Invisible**: refactoring, dependency update, tooling migration.
2. Collect intended behavior from documentation. Note conflicts between
   ticket and documentation; do not resolve them yourself.
3. Use repo documentation and main-branch code to identify affected components and
   cross-repo effects.
4. Write criteria (format below):
   - Behavioral and technical-observable: Given-When-Then.
   - Invisible changes: invariants instead (e.g. "existing test suite passes unchanged",
     "public API unchanged", "CI including e2e is green").
   - Technical changes may combine both: GWT for observable behavior, plus a short
     verification checklist for mechanics (config, wiring, deployment).
5. List edge cases as **candidates** for the developer to select from (boundary values,
   empty/null, permissions, invalid input, failure of a dependency, cross-repo effects).
   Do not add them as committed criteria.
6. List open questions where sources are silent or contradict each other.
7. STOP. Present the result for review. Do not implement anything and do not create
   implementation plans.
8. After the developer approves, format the approved criteria.

## Writing rules

- **Behavior, not implementation.** Every Then must be observable from outside the code:
  API response, database state, file output, QGIS layer or UI state, log entry, exit code.
  Bad: "Then `validate_geometry()` is called." Good: "Then the response is 400 and the
  feature is not saved."
- One observable outcome per Then. Use And for closely related outcomes only.
- Concrete values over vague wording ("lifecycle = 2", not "a suitable value").
- Do not invent business rules. If unknown, it is an open question.
- Aim for 1-5 criteria. More suggests the ticket should be split or criteria are too
  granular.
- Write in the language of the ticket.

## Tags

Each criterion gets a source tag and a verification-level tag.

Source: `[ticket]`, `[external-link: <page title>]`, `[repo-documentation: <file path>]`,
`[code: confirm intended]`, `[assumption]`

Verification level: `[unit]`, `[integration/CI]`, `[test env]`, `[manual]`

`[test env]` and `[manual]` items are expected for anything that cannot run locally.
They become the tester's checklist.

## Output format

```markdown
## Acceptance criteria: <TICKET-KEY> <title>

Change type: behavioral | technical | invisible | mixed

### AC1: <short name>
Given <precondition>
When <action>
Then <observable outcome>
[source] [verification level]

### AC2: ...

### Verification checklist (technical changes only)
- [ ] <mechanic to verify> [verification level]

### Edge case candidates (select or discard)
- <candidate>: <why it might matter>

### Open questions
- <question>, sources: <what each source says, or "not specified">
```

## Example (technical change with observable effect)

```markdown
### AC1: Slow upstream request times out
Given the upstream service takes longer than the configured timeout to respond
When a client calls GET /api/v1/features
Then the service returns 504 within the timeout plus one second
[ticket] [test env]

### AC2: Invalid timeout configuration fails loudly
Given the timeout setting is missing or not a positive number
When the service starts
Then startup fails with a clear error in the log and no default value is silently applied
[assumption] [test env]

### Verification checklist
- [ ] Timeout value comes from configuration, not hardcoded [integration/CI]
- [ ] Smoke test in test env: point the service at a slow stub, then curl the endpoint [manual]
```
