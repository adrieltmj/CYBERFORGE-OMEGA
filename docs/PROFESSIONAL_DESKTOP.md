# Professional Desktop V4

Panels can now be detached as movable, resizable in-browser windows and docked back into their original layout zone. Tabs provide access to multiple opened panels. Move a floating window with its handle or the keyboard arrows; resize with the existing grip. In-zone ordering uses up/down buttons, and the layout reset restores the initial order. Window positions are constrained to the viewport and rechecked on resize. On narrow screens detached views fit the viewport. Panel contents are not recreated, preserving the current form state. Tabs, floating positions and ordering are session-local; existing dimension persistence is unchanged. This is not native OS window management or arbitrary cross-zone docking.

The V3 Linux CI initially failed because Playwright 1.51.1 does not support Ubuntu 26.04. The corrected matrix pins Ubuntu 24.04. A subsequent browser test exposed a decimal CSS pixel value; the test now accepts valid subpixel sizes. All existing scientific validation remains enabled. Browser tests also verify detachment, keyboard movement, docking, tab creation and order restoration. Physical Android and GPU remain separate validation gates.

Use the new branch for testing; the main branch and published release are unchanged.
