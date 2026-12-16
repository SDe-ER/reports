# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Register a received email as an Incoming Letter.

Mail that reaches the company's mailbox lands as a standard Communication (Email Account, incoming). The user
picks the emails that are real letters and registers each one: a draft Incoming Letter is made with the sender,
subject, date, text and attachments of the email, and the email is linked to the letter, so it shows on the
letter's timeline. Nothing is sent. Of the email itself only that link and its cleaned text are written: it is
not saved again, because Frappe treats a saved received email as one that has just arrived.
"""

import html
import re

import frappe
from frappe import _
from frappe.core.doctype.file.utils import extract_images_from_doc
from frappe.utils import getdate

from sijill.correspondence.utils import PARTY_NAME_FIELD, sanitize_text

SUBJECT_LENGTH = 140
SHOWN_FIELDS = ("subject", "sender_full_name", "content")  # what a document's timeline shows of an email


def clean_received_email(doc, method=None):
	"""Communication validate: an email comes from outside, so its text is always cleaned."""
	if doc.sent_or_received != "Received":
		return
	if doc.content:
		# an embedded image is still a data: URL, which the sanitiser drops: save it as a file first, as Frappe does
		extract_images_from_doc(doc, "content")
	for field in SHOWN_FIELDS:
		doc.set(field, sanitize_text(doc.get(field)))
	if not doc.subject:
		doc.subject = "No Subject"  # as Frappe names an email without one; the field is required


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

	# Two users may press the button together: the second waits here, then reads the letter the first one made.
	frappe.db.get_value("Communication", email.name, "name", for_update=True)
	existing = frappe.db.get_value(
		"Incoming Letter", {"communication": email.name, "docstatus": ("<", 2)}, "name", for_update=True
	)
	if existing:
		return existing

	# also for an email that was stored before this version
	clean_received_email(email)
	email.content = open_images_to_letter_readers(email.content)
	files = [
		frappe.get_doc("File", name)
		for name in frappe.get_all(
			"File",
			filters={"attached_to_doctype": "Communication", "attached_to_name": email.name, "is_folder": 0},
			order_by="creation asc",
			pluck="name",
		)
	]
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
			"attachment": find_scanned_letter(files, email.content),
		}
	)
	# Without a default company or a sender the draft still opens: the user fills the field in before saving it.
	letter.insert(ignore_mandatory=True)

	# Frappe already attaches the file named in the Attach field when the letter is saved; copy the rest once.
	for file in files:
		if not frappe.db.exists(
			"File",
			{
				"attached_to_doctype": "Incoming Letter",
				"attached_to_name": letter.name,
				"file_url": file.file_url,
			},
		):
			file.create_attachment_copy("Incoming Letter", letter.name)

	link_email(email, letter.name)
	return letter.name


def open_images_to_letter_readers(content: str | None) -> str | None:
	"""Frappe's image address names the email's own File row, which only the mailbox's users may open. Without it
	Frappe looks for any copy the reader may open, such as the one on the letter."""
	return re.sub(r"(/private/files/[^\s\"'<>?]+)\?fid=[\w-]+", r"\1", content or "") or content


def find_scanned_letter(files: list, content: str | None) -> str | None:
	"""The attachment that is the letter: a PDF first, then any other file. An image shown inside the text, such as
	the logo of a signature, is not the letter."""
	text = html.unescape(content or "")
	attached = [f for f in files if f.file_url not in text and f.unique_url.split("?")[0] not in text]
	pdfs = [f for f in attached if f.file_url.lower().endswith(".pdf")]
	return next((f.file_url for f in pdfs + attached), None)


def link_email(email, letter: str):
	"""Show the email on the letter's timeline. Only the link row and the cleaned text are written."""
	email.add_link("Incoming Letter", letter)
	email.timeline_links[-1].db_insert()
	frappe.db.set_value("Communication", email.name, {field: email.get(field) for field in SHOWN_FIELDS})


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
