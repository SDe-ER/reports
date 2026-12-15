# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Mark an Outgoing Letter as sent when the user sends it by email from the letter (Communication composer)."""

import frappe
from frappe.utils import now_datetime


def on_communication(doc, method=None):
	if (
		doc.reference_doctype != "Outgoing Letter"
		or not doc.reference_name
		or doc.communication_medium != "Email"
		or doc.sent_or_received != "Sent"
	):
		return
	letter = frappe.get_doc("Outgoing Letter", doc.reference_name)
	# a letter already delivered keeps its delivery record; a later email is only a copy
	if letter.docstatus != 1 or letter.sent_via or letter.sent_on:
		return
	letter.db_set(
		{
			"sent_via": "Email",
			"sent_on": now_datetime(),
			"received_by": letter.received_by or (doc.recipients or "")[:140],
		},
		update_modified=False,
	)
	letter.set_status(update=True)
