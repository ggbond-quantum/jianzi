# JIANZI Project Documentation

This file is the documentation index for the repository. README files and
assets live in `READMEs/`; the durable project documents live in `docs/`.
Session runtime state lives in `.osp/` (gitignored: `state.md`, `plan.md`,
`kanban.md`, `docs/index.jsonl`, and the `context/` digests). Personal research and design
input lives in `docs/intent/` (gitignored). Source-code policy is in the
repository-root `AGENTS.md`; product requirements are in
[`docs/prd/`](../docs/prd/index.md); the current architecture is in
[`docs/sad/`](../docs/sad/index.md).

## Document types

| Type | Location | Naming | Form |
|---|---|---|---|
| SAD | `docs/sad/` | Fixed (`index.md` + twelve chapters + `views/data-and-state.md`) | Living directory; front-matter `type: sad`, `version`, `applies_to`; updated in place |
| PRD | `docs/prd/` | Fixed six files (`index` / `business` / `features` / `user-flows` / `roadmap` / `structure`) | Living directory; front-matter `type: prd`, `version`, `applies_to`, `id` |
| ADR | `docs/adr/` | Sequential `0001`–`0015` | Single file; text frozen once accepted; never renamed or moved |
| Spec | `docs/spec/` | `<yyyy-mm-dd>-<title>.md` | Single file; five change notes (GUI split, blank-glyph substitution, 936 codepage, component editing, deferred review findings) |
| CONTEXT | `docs/CONTEXT.md` | Fixed | Domain glossary (Term / Definition / Avoid); not a dated document |
| Architecture scan digest | `.osp/context/architecture.md` | Generated | Directory-level L0 structure analysis, not architectural truth |

Naming: lowercase ASCII hyphenated slugs. The historical `docs/adr/CONTEXT.md`
is a pre-existing glossary and was not moved or renamed in this pass; the
glossary at the root `docs/CONTEXT.md` is authoritative. Engineering
implementation details live in `docs/sad/` and `docs/spec/`.

## Software Architecture Document (SAD)

[`docs/sad/`](../docs/sad/index.md) is the top-level architectural truth for the current
version. It uses the arc42 twelve-section skeleton plus OSP deep-dive views,
Markdown + Mermaid, and minimal front-matter `type: sad`, `version`,
`applies_to`. It is a synthesis, not a decision source.

Document hierarchy:

```text
SAD (current architecture) → ADR (latest decisions, docs/adr/0001–0015) / change-TRD (docs/trd/)
  → Spec (acceptance, docs/spec/) → PRD (product, docs/prd/) / AGENTS.md (repository policy)
```

On conflict, the latest accepted architecture decision wins:
[`docs/sad/09_architecture_decisions.md`](../docs/sad/09_architecture_decisions.md)
resolves `supersedes` to the chain tail; editing the SAD text alone cannot
override an ADR.

- **Architecture-relevant change**: update the affected SAD views and the
  decision log during write-back; add a change TRD when the technical
  requirements are non-trivial.
- **Trivial change**: do not edit the SAD; record "no architecture change" in
  the release notes.
- **Release check**: `python scripts/osp_sad_check.py` verifies every SAD file
  has `type: sad`, the same `version`/`applies_to`, and that the pair matches
  the target version (root `VERSION` → `scripts/version.py` → plugin version).
  Then run `python scripts/osp_docs_index.py rebuild` and `check`.
- **front-matter convention**: `version` and `applies_to` in both the PRD and
  the SAD use the bare version number (currently `0.1.0`); the product name
  goes in the body, satisfying the checker's `applies_to == version`
  constraint.
- **Not a gate**: the SAD is not a `primary_doc` and does not participate in
  the commit / merge / evidence / done gates.

### Release checklist (SAD)

1. Keep the versions in `pyproject.toml` and `uv.lock` in sync.
2. Set `version` and `applies_to` in every `docs/sad/**.md` to the same version.
3. Run `python scripts/osp_sad_check.py`; it must print `sad: OK`.
4. Run `uv run pytest`, then `python scripts/osp_docs_index.py rebuild` and
   `check`.
5. Run `uv run python tools/make_test_page.py --ttf <font> --mapping <char_to_unicode.json> --out-dir <dir>`.
6. Record the evidence; for a trivial change, record "no architecture change"
   and leave the SAD alone.

## Read-on-demand — who reads what

- **Product / client** → `docs/prd/index.md` → `business.md` + `roadmap.md`
- **Guqin players / score makers** → `README.md` / `READMEs/zh/README-zh.md` + `docs/prd/user-flows.md`
- **Architect** → `docs/sad/` + `docs/adr/` + `docs/CONTEXT.md`
- **Engineer** → `docs/sad/08_crosscutting_concepts.md` + the relevant ADR + `docs/spec/`; implementation lives in `src/jianzipu/`
- **Reviewer** → `docs/sad/` views + the current Spec's acceptance criteria + the `tools/make_test_page.py` gate result
- **Style-library maintainer** → `docs/adr/0001`–`0003` + `docs/sad/06_runtime_view.md` + `AGENTS.md`

## Completeness checklist

- [x] **PRD six files**: `docs/prd/index.md`, `business.md`, `features.md`, `user-flows.md`, `roadmap.md`, `structure.md` (status: review, pending client review)
- [x] **SAD 14 files**: `docs/sad/index.md` + chapters `01`–`12` + the deep-dive view `docs/sad/views/data-and-state.md` (14 markdown files in total)
- [x] **CONTEXT**: `docs/CONTEXT.md` (domain glossary; the historical `docs/adr/CONTEXT.md` is retained unchanged)
- [x] **ADR**: `docs/adr/0001`–`0015`, 15 documents, all accepted (0013–0015 accepted 2026-12-14)
- [x] **Spec**: five change notes in `docs/spec/` (2026-10-20; 2026-10-30 ×2; 2026-12-08 ×2)
- [x] **Docs index**: this file, `READMEs/README.md`; the machine index `.osp/docs/index.jsonl` is rebuilt and checked, 37 entries

## Follow-ups (out of scope for this pass)

- Installer and font downloads (PRD M3), LICENSE (Q2), other component
  transforms (PRD M4), and style packages / input method (Q7) are pending
  client decisions.
