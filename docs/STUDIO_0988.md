# OMEGA 0.98.8 — shared professional preferences and ergonomics

Base 739c8641f545ef0435bf6897fecdc440e9b6b880. Seven professional pages share static trusted preference
controls, injected through an exact server route allowlist. Legacy
cockpit and laboratory remain unchanged. Dark, light, system and
reinforced-contrast palettes; text size (15/17/19 px), touch targets
(44/52 px), reduced motion with system preference respected, access
links, skip links and Alt+Shift+P to toggle preferences outside editable
controls. Fixed browser localStorage key; enumerated values validated,
reset and same-origin tab synchronization. Storage failure falls back
to page-local settings; port/origin changes have separate preferences.
No scientific data, credentials, server state, API mutation or network
requests from the preference component. Existing CSP retained.
Charts with fixed dark colors retain a dark plotting surface in light
mode. Full WCAG compliance, browser/device rendering and packaging
not certified. Four tests authored, not executed. 104 operations retained.
Candidate 0.98.8, compilation deferred. Next: export and reproducibility.
