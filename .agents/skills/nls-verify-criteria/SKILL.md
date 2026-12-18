---
name: nls-verify-criteria
description: Compare approved acceptance criteria against an implementation (diff and tests) and produce an evidence-based verification matrix in both directions. Use after implementation when asked to verify a change against its acceptance criteria.
---

# Verify implementation against acceptance criteria

Independently check whether an implementation meets acceptance criteria that were
written from the specification. You are a reviewer, not the implementer.

## Rules

- Run in a fresh session. Do not rely on the implementing session's reasoning, plans or
  summaries. Judge only from criteria, code and tests.
- Do NOT modify code, tests or criteria. Report only.
- Do not reinterpret criteria to make them fit the implementation. If a criterion is
  ambiguous, report it as ambiguous.
- Every status needs evidence. "Related code exists" or "tests exist" is not evidence.
  A criterion is Met only if code demonstrably produces the Then outcome, and ideally a
  test asserts it.

## Inputs

1. Approved acceptance criteria, pasted by the developer or fetched via a connector).
   If no approved criteria exist, stop and say so. Do not generate them from the code.
2. The diff: `git diff main...HEAD` (or the base branch the developer names). For
   cross-repo changes, the diff in each affected repo.
3. Tests in the diff and existing tests covering affected code.
4. CI results, if the developer provides them.

## Procedure

1. Read the criteria first, before reading the diff.
2. Read the diff and list the observable behavior changes it introduces.
3. **Forward check:** for each criterion, determine status and evidence.
4. **Reverse check:** for each behavior change in the diff, determine whether a
   criterion covers it. Uncovered behavior is either scope creep or a missing
   criterion; report it, do not judge which.
5. For each Met criterion, check whether a test asserts the Then outcome. Note
   criteria that are met in code but untested.
6. Collect all `[test env]` and `[manual]` items into a tester checklist.
7. Write the report (format below). Put problems first.

## Statuses

- ✅ **Met**: code produces the outcome; evidence given.
- ⚠️ **Partial**: some cases handled, others not; say which.
- ❌ **Not met**: code does not produce the outcome, or produces a different one.
- 🔍 **Not verifiable from code**: requires test env or manual check.
- ❓ **Ambiguous criterion**: cannot be judged as written; say what is unclear.

## Evidence format

Use `path/to/file.py:123` for code and `test_module::test_name` for tests. Quote at
most one or two lines of code when needed to show the point.

## Output format

```markdown
## Verification: <TICKET-KEY>

Summary: <n> met, <n> partial, <n> not met, <n> need test env, <n> ambiguous,
<n> uncovered behavior changes

### Needs attention
<Not met, partial, ambiguous and uncovered items, most important first>

### Forward check: criteria → implementation
| Criterion | Status | Evidence | Asserted by test |
|---|---|---|---|
| AC1: Slow upstream request times out | ✅ | `client.py:142` | `test_client::test_returns_504_on_timeout` |
| AC2: Invalid timeout configuration fails loudly | ⚠️ | Missing value handled at `config.py:30`; non-numeric value not handled | no |
| AC3: <short name> | 🔍 | Requires real slow upstream | n/a |

### Reverse check: implementation → criteria
| Behavior change in diff | Location | Covered by |
|---|---|---|
| New default timeout applied when setting is missing | `config.py:58` | none: intended? |

### Tester checklist (test env / manual)
- [ ] AC3: <criterion, rephrased as a check the tester can perform>
```

## Notes

- If the diff is large, verify per component and say which parts were checked.
- If you could not read part of the diff or a referenced file, say so explicitly. An
  unchecked criterion must never appear as Met.
