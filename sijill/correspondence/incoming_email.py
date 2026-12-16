# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Register a received email as an Incoming Letter.

Mail that reaches the company's mailbox lands as a standard Communication (Email Account, incoming). The user
picks the emails that are real letters and registers each one: a draft Incoming Letter is made with the sender,
subject, date, text and attachments of the email, and the email is linked to the letter, so it shows on the
letter's timeline. Nothing is sent and the email itself is not changed beyond that link.
"""

import frappe
from frappe import _
from frappe.utils import getdate

from sijill.correspondence.utils import PARTY_NAME_FIELD

SUBJECT_LENGTH = 140


@frappe.whitelist(methods=["POST"])
def make_incoming_letter(communication: str) -> str:
	"""Return the draft Incoming Letter made from a received email, or the letter already made from it."""
	frappe.has_permission("Incoming Letter", "create", throw=True)
	email = frappe.get_doc("Communication", communication)
	email.check_permission("read")
	if (
		email.communication_type != "Communication"
		or email.communication_medium != "Email"
		or email.sent_or_received != "Received"
	):
		frappe.throw(_("Only a received email can be registered as an incoming letter."))

	existing = frappe.db.get_value(
		"Incoming Letter", {"communication": email.name, "docstatus": ("<", 2)}, "name"
	)
	if existing:
		return existing

	files = frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Communication", "attached_to_name": email.name, "is_folder": 0},
		fields=["file_url", "file_name", "is_private"],
		order_by="creation asc",
	)
	party_type, party = find_party(email.sender)
	letter = frappe.get_doc(
		{
			"doctype": "Incoming Letter",
			"communication": email.name,
			"received_on": getdate(email.communication_date or email.creation),
			"subject": (email.subject or _("No subject"))[:SUBJECT_LENGTH],
			"letter_party_type": party_type,
			"letter_party": party,
			"party_name": (email.sender_full_name or email.sender or "")[:SUBJECT_LENGTH] or None,
			"summary": email.content,
			"attachment": files[0].file_url if files else None,
		}
	)
	letter.insert()

	# Frappe already attaches the file named in the Attach field when the letter is saved; copy the rest once.
	for f in files:
		if frappe.db.exists(
			"File",
			{
				"attached_to_doctype": "Incoming Letter",
				"attached_to_name": letter.name,
				"file_url": f.file_url,
			},
		):
			continue
		frappe.get_doc(
			{
				"doctype": "File",
				"file_url": f.file_url,
				"file_name": f.file_name,
				"is_private": f.is_private,
				"attached_to_doctype": "Incoming Letter",
				"attached_to_name": letter.name,
			}
		).insert(ignore_permissions=True)

	# The user may register a letter from an email they can read but not edit: only the timeline link is written.
	email.add_link("Incoming Letter", letter.name, autosave=True)
	return letter.name


def find_party(sender: str | None) -> tuple[str | None, str | None]:
	"""The Customer, Supplier or Employee whose contact holds the sender's address, when exactly one does."""
	if not sender:
		return None, None
	contacts = frappe.get_all("Contact Email", filters={"email_id": sender}, pluck="parent")
	matches = set()
	if contacts:
		for row in frappe.get_all(
			"Dynamic Link",
			filters={
				"parenttype": "Contact",
				"parent": ("in", contacts),
				"link_doctype": ("in", list(PARTY_NAME_FIELD)),
			},
			fields=["link_doctype", "link_name"],
		):
			matches.add((row.link_doctype, row.link_name))
	for field in ("company_email", "personal_email", "prefered_email"):
		for name in frappe.get_all("Employee", filters={field: sender}, pluck="name"):
			matches.add(("Employee", name))
	if len(matches) == 1:
		return matches.pop()
	return None, None
