# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""QR code on approved letters and the public page it opens. The QR carries a random token, never the letter
number, and the page shows only the number, date, recipient, issuer and whether the letter is valid."""

import base64
import io
import re

import frappe
from frappe.utils import get_url

TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
VERIFY_ROUTE = "letter_verify"


def verification_url(token: str) -> str:
	return get_url(f"/{VERIFY_ROUTE}?token={token}")


def sijill_letter_qr(token: str | None) -> str:
	"""A data URI of an SVG QR code that opens the verification page (Jinja: sijill_letter_qr)."""
	if not token or not TOKEN_RE.match(token):
		return ""
	import pyqrcode

	stream = io.BytesIO()
	pyqrcode.create(verification_url(token), error="M").svg(stream, scale=3, xmldecl=False, svgns=True)
	return "data:image/svg+xml;base64," + base64.b64encode(stream.getvalue()).decode()


def get_verified_letter(token: str | None) -> dict | None:
	"""Read-only lookup for the public page: approved (or later cancelled) letters only, a few fields."""
	if not token or not isinstance(token, str) or not TOKEN_RE.match(token):
		return None
	row = frappe.db.get_value(
		"Outgoing Letter",
		{"verification_token": token, "docstatus": ("in", (1, 2))},
		["letter_no", "letter_date", "party_name", "company", "docstatus"],
		as_dict=True,
	)
	if not row:
		return None
	return {
		"letter_no": row.letter_no,
		"letter_date": frappe.utils.formatdate(row.letter_date),
		"party_name": row.party_name,
		"issuer": frappe.db.get_value("Company", row.company, "company_name") or row.company,
		"valid": row.docstatus == 1,
	}
