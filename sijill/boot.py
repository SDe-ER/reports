# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Desk boot fix for currency symbols stored as HTML character references.

A site may store a symbol as a numeric character reference, for example the Saudi Riyal sign as
"&#x20C1;" instead of the character itself. Desk widgets that insert the formatted amount as text
(frappe.ui.stat_cards in the Customer and Supplier Overview, and the Project Costing tab of ERPNext)
then show the reference literally, while HTML places render the sign.

This hook changes only the copy of the Currency rows that frappe.boot.load_currency_docs sends to
the browser. The stored Currency record, server-side prints and PDFs and ZATCA XML are not changed. Prints built
in the browser (Query Report Print/PDF) use the boot copy and show the same sign as the character.

REMOVE THIS HOOK when the stored symbol is the plain character, or when Frappe renders the symbol
in text widgets (upstream issue frappe/frappe#48785; see docs/releases/KNOWN-ISSUES.md).
"""

import html
import re
import unicodedata

_NUMERIC_REFERENCE = re.compile(r"&#(?:[xX][0-9a-fA-F]+|[0-9]+);")
_MARKUP = frozenset("<>&\"'")


def _decode(match):
	"""Decode one numeric reference; keep it as written if the result is unsafe or not a real character."""
	char = html.unescape(match.group(0))
	if len(char) != 1 or char in _MARKUP or char == "�" or unicodedata.category(char) in ("Cc", "Cs"):
		return match.group(0)
	return char


def unescape_currency_symbols(bootinfo):
	"""boot_session hook: decode numeric character references in the boot copy of Currency symbols."""
	for doc in bootinfo.get("docs") or []:
		if doc.get("doctype") != ":Currency":
			continue
		symbol = doc.get("symbol")
		if symbol and "&#" in symbol:
			# HTML places insert the symbol unescaped, so a reference that decodes to "<", "&", a quote,
			# a control character or U+FFFD stays as written; every other reference is decoded.
			doc["symbol"] = _NUMERIC_REFERENCE.sub(_decode, symbol)
