# Known issues and temporary workarounds

## Currency symbol stored as an HTML character reference (since Sijill 0.1.6)

- Upstream issue: [frappe/frappe#48785](https://github.com/frappe/frappe/issues/48785).
- Problem: a Currency symbol saved as a numeric character reference (for example the Saudi Riyal sign `&#x20C1;`)
  shows literally in Desk widgets that insert amounts as text (Customer and Supplier Overview cards and charts,
  Project Costing tab). Grids, reports and prints show the sign.
- Workaround in Sijill: the `boot_session` hook `sijill.boot.unescape_currency_symbols` decodes numeric character
  references in the copy of the Currency rows sent to the browser. It changes nothing stored: the Currency record,
  server-side prints and PDFs and ZATCA XML stay as they are (Query Report prints are built in the browser from the
  boot copy and show the same sign). Each reference is decoded on its own; a reference that would
  decode to a markup character (`< > & " '`), a control character or an invalid code point stays as written.
- **Remove the hook** (`sijill/hooks.py` `boot_session`, `sijill/boot.py`, `sijill/tests/test_boot.py`) when the upstream
  issue is fixed in the Frappe version the site runs, or when the stored symbol is changed to the plain character.
