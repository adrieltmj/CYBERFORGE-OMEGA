# OMEGA 0.98.10 — professional studio acceptance preparation

Base c623fd0393b05299c94553da7f7b1e402a32849b. Eight professional workspaces. Fix unsafe-for-solver
example inputs in ATLAS DAG and performance examples (dot=8 rather
than 11, within polynomial x limit). Project editor protects unsaved
changes when switching experiments or loading older revisions and
locks form fields during requests. Preserve draft on save failure;
after confirmed save, retain its new head even if a subsequent reload
fails. Add focusable main landmark on professional dashboard.
New acceptance CLI: python python/omega_studio_check.py --static-only
or omit flag for disposable loopback end-to-end checks. Static markup
inventory, duplicate IDs, labels, navigation, shared preferences and
absence of linked assets. Four runtime scenarios: all routes, editor
to project to calculation to visualization to export, AI/COSMOS/ATLAS
reference cases, rejected inputs without storage changes. Four tests
authored, not executed. Static source review is not browser rendering,
WCAG certification or industrial readiness. 104 operations unchanged.
Studio development milestones complete; candidate 0.98.10. CI and
builds deferred. Next: 0.99 industrial quality assurance.
