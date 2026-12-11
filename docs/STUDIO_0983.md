# OMEGA 0.98.3 — scientific plan editor

Base: d28de1191c4466ea368aabf7b574212792e85612.
New /editor workspace with catalogue-driven operation cards, JSON
parameter fields, explicit optional omission, numeric reference builder,
plan import by paste, deletion of stages, server-side DAG compilation,
dependency waves, critical-stage markers, credits and ordered JSON export.
Only registered ATLAS scientific-scope modules are offered.
POST /api/editor/compile validates node structure, signatures, references,
cycles, configured admission budget and report reservation. It returns
a deterministic graph and ordered plan, without execution or persistence.
Editing invalidates the previously validated output. No solver invocation,
remote dispatch, automatic saving, or claims of numeric validity.
No new dependencies. Five tests authored, not executed; browser UX and
tablet packaging remain unverified. 104 registered operations retained.
Studio candidate 0.98.3. Compilation deferred.
Next: scientific result visualization.
