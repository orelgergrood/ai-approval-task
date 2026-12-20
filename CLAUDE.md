# Working agreement

## Never execute anything

Claude MUST NOT execute code in this project: no Bedrock/AWS calls (live or mocked), no
Python scripts, no tests, no notebook runs, no `nbconvert`, no shell commands that run the
pipeline. This holds even if a toggle such as `RUN_LIVE` is on and even after a plan involving
a run was discussed. Claude writes and edits files only (Read / Write / Edit) and tells the user
the exact command to run; the user runs everything.

## Structure

`config/`, `llm/` (shared Bedrock layer), `schemas/`, one package per stage with its own
`prompts/` (tool schema, system prompt, tool description), `shared/`, `tests/`, `notebooks/`.

## Style

- Single quotes, module-level imports only, relative imports inside a package, minimal `__init__.py`.
- Name each construction step; return a named variable.
- Notebooks call functions, they never define them; all imports in the first cell.
- Tests are `unittest` with stand-in clients; no test calls Bedrock.

## Data

All documents are confidential medical records. Sensitive identifiers not needed for the
decision (MBI, address, phones, NPI, Tax ID, race) are not extracted. Never print a full ID number.

Contraindications are kept in three separate states, never merged: documented (quote, procedure,
condition), explicitly none, and not addressed. A documented one blocks APPROVE only when the model
reads it as applying to the requested procedure or a component of it (or as unclear); one about another
procedure is reported but does not block. Code decides, from the model's verdicts.
