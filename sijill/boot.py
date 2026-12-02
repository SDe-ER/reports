# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Desk boot fix for currency symbols stored as HTML character references.

A site may store a symbol as a numeric character reference, for example the Saudi Riyal sign as
"&#x20C1;" instead of the character itself. Desk widgets that insert the formatted amount as text
(frappe.ui.stat_cards in the Customer and Supplier Overview, and the Project Costing tab of ERPNext)
then show the reference literally, while HTML places render the sign.

This hook changes only the copy of the Currency rows that frappe.boot.load_currency_docs sends to
the browser. The stored Currency record, server-side prints, PDFs and ZATCA XML are not changed.

REMOVE THIS HOOK when the stored symbol is the plain character, or when Frappe renders the symbol
in text widgets (upstream issue frappe/frappe#48785; see docs/releases/KNOWN-ISSUES.md).
"""

import html
import re

_NUMERIC_REFERENCE = re.compile(r"&#(?:[xX][0-9a-fA-F]+|[0-9]+);")
_MARKUP = frozenset("<>&\"'")


def unescape_currency_symbols(bootinfo):
	"""boot_session hook: decode numeric character references in the boot copy of Currency symbols."""
	for doc in bootinfo.get("docs") or []:
		if doc.get("doctype") != ":Currency":
			continue
		symbol = doc.get("symbol")
		if not symbol or "&#" not in symbol:
			continue
		decoded = _NUMERIC_REFERENCE.sub(lambda match: html.unescape(match.group(0)), symbol)
		# Keep the stored text if decoding would produce markup characters: HTML places insert the
		# symbol unescaped, so a decoded "<" or "&" must never reach them.
		if _MARKUP.isdisjoint(decoded):
			doc["symbol"] = decoded
