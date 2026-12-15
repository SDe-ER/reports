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
	"""Undo in the email composer deletes the Communication before the email goes out: the letter is not sent then.
	An older Communication was really sent, so deleting it changes nothing."""
	if (
		doc.reference_doctype != "Outgoing Letter"
		or not doc.reference_name
		or doc.communication_medium != "Email"
		or doc.sent_or_received != "Sent"
		or time_diff_in_seconds(now_datetime(), doc.creation) > UNDO_SECONDS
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
	letter.db_set({"sent_via": None, "sent_on": None, "received_by": None}, update_modified=False)
	letter.set_status(update=True)
