# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Letters on Frappe's standard portal. A customer's or supplier's contact is added under Portal Users on the
Customer or Supplier (standard ERPNext), signs in the usual way (a password, or a link sent to their email when
System Settings > Login with email link is on) and sees the approved letters of their own parties:

- /letters: the letters we sent them, each opening in the approved letter print.
- /received-letters: the letters they sent us that we registered.

Their invoices are on ERPNext's own /invoices page. Everything here is read-only."""

import frappe
from erpnext.controllers.website_list_for_contact import get_parents_for_user
from frappe import _

PARTY_TYPES = ("Customer", "Supplier")
DATE_FIELD = {"Outgoing Letter": "letter_date", "Incoming Letter": "received_on"}
ROW_FIELDS = {
	"Outgoing Letter": ["name", "letter_date", "letter_type", "subject", "status", "party_name"],
	"Incoming Letter": [
		"name",
		"received_on",
		"their_reference_no",
		"letter_type",
		"subject",
		"status",
		"party_name",
	],
}


def get_user_parties(user: str | None = None) -> list[tuple[str, str]]:
	"""The Customers and Suppliers that list this user under Portal Users."""
	user = user or frappe.session.user
	if not user or user == "Guest":
		return []
	return [
		(party_type, name) for party_type in PARTY_TYPES for name in get_parents_for_user(party_type, user)
	]


def has_website_permission(doc, ptype, user, verbose=False):
	"""A portal user may read and print the approved letters we sent to their own parties, nothing else. An Incoming
	Letter holds our own notes on their letter (summary, reply date), so it is listed but never opened."""
	if doc.doctype != "Outgoing Letter" or ptype not in ("read", "print") or doc.docstatus != 1:
		return False
	return (doc.letter_party_type, doc.letter_party) in set(get_user_parties(user))


def get_letter_list(
	doctype, txt=None, filters=None, limit_start=0, limit_page_length=20, order_by=None, **kwargs
):
	parties = {}
	for party_type, name in get_user_parties():
		parties.setdefault(party_type, []).append(name)
	date_field = DATE_FIELD[doctype]
	rows = []
	for party_type, names in parties.items():
		rows += frappe.get_all(
			doctype,
			filters={"docstatus": 1, "letter_party_type": party_type, "letter_party": ("in", names)},
			or_filters=[["subject", "like", f"%{txt}%"], ["name", "like", f"%{txt}%"]] if txt else None,
			fields=ROW_FIELDS[doctype],
		)
	rows.sort(key=lambda row: (str(row.get(date_field) or ""), row.name), reverse=True)
	start = int(limit_start or 0)
	return rows[start : start + int(limit_page_length or 20)]


def list_context(doctype: str) -> dict:
	return {
		"title": _("Letters from Us") if doctype == "Outgoing Letter" else _("Letters from You"),
		"get_list": get_letter_list,
		"row_template": "templates/includes/sijill_letter_row.html",
		"no_breadcrumbs": True,
		"show_search": True,
	}
