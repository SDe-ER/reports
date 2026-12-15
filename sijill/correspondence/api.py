# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Read-only data for a Correspondence home page (Frappe Builder or Desk). Every query goes through
frappe.get_list, so the caller sees only the letters their roles and User Permissions allow. Nothing is written."""

import frappe
from frappe import _

OUT_FIELDS = [
	"name",
	"letter_no",
	"workflow_state",
	"letter_date",
	"letter_type",
	"party_name",
	"subject",
	"status",
]
IN_FIELDS = [
	"name",
	"registration_no",
	"received_on",
	"letter_type",
	"party_name",
	"subject",
	"their_reference_no",
	"status",
	"reply_due_date",
]


def _counts(doctype, field):
	rows = frappe.get_list(doctype, fields=[field, "count(name) as count"], group_by=field)
	return {row[field]: row["count"] for row in rows}


@frappe.whitelist(methods=["GET"])
def get_summary(limit: int = 10) -> dict:
	if frappe.session.user == "Guest":
		frappe.throw(_("Please log in."), frappe.PermissionError)
	limit = max(1, min(int(limit or 10), 50))
	result = {}
	if frappe.has_permission("Outgoing Letter", "read"):
		result["outgoing"] = {
			"by_status": _counts("Outgoing Letter", "status"),
			"by_type": _counts("Outgoing Letter", "letter_type"),
			"latest": frappe.get_list(
				"Outgoing Letter", fields=OUT_FIELDS, order_by="creation desc", limit_page_length=limit
			),
		}
	if frappe.has_permission("Incoming Letter", "read"):
		result["incoming"] = {
			"by_status": _counts("Incoming Letter", "status"),
			"latest": frappe.get_list(
				"Incoming Letter", fields=IN_FIELDS, order_by="creation desc", limit_page_length=limit
			),
			"awaiting_reply": frappe.get_list(
				"Incoming Letter",
				filters={"status": "Received"},
				fields=IN_FIELDS,
				order_by="reply_due_date asc, received_on asc",
				limit_page_length=limit,
			),
		}
	return result
