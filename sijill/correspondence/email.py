# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Mark an Outgoing Letter as sent when the user sends it by email from the letter (Communication composer)."""

import frappe
from frappe.utils import now_datetime, time_diff_in_seconds

UNDO_SECONDS = 30  # the composer offers Undo for 10 seconds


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


def on_communication_deleted(doc, method=None):
	"""Undo in the email composer deletes the queued email and then the Communication: the letter is not sent then.
	An older Communication, or one whose email is still in the queue list, was really sent: nothing changes."""
	if (
		doc.reference_doctype != "Outgoing Letter"
		or not doc.reference_name
		or doc.communication_medium != "Email"
		or doc.sent_or_received != "Sent"
		or time_diff_in_seconds(now_datetime(), doc.creation) > UNDO_SECONDS
		or frappe.db.exists("Email Queue", {"communication": doc.name})
		or not frappe.db.exists("Outgoing Letter", doc.reference_name)
	):
		return
	letter = frappe.get_doc("Outgoing Letter", doc.reference_name)
	# only the delivery record this email made
	if (
		letter.docstatus != 1
		or letter.sent_via != "Email"
		or not letter.sent_on
		or time_diff_in_seconds(letter.sent_on, doc.creation) < 0
	):
		return
	# another email of this letter that went out is its delivery
	other = frappe.db.get_value(
		"Communication",
		{
			"reference_doctype": "Outgoing Letter",
			"reference_name": letter.name,
			"communication_medium": "Email",
			"sent_or_received": "Sent",
			"name": ("!=", doc.name),
			"creation": (">=", doc.creation),
		},
		["creation", "recipients"],
		as_dict=True,
		order_by="creation asc",
	)
	values = {"sent_via": "Email" if other else None, "sent_on": other.creation if other else None}
	if letter.received_by == (doc.recipients or "")[:140]:
		values["received_by"] = (other.recipients or "")[:140] if other else None
	letter.db_set(values, update_modified=False)
	letter.set_status(update=True)
