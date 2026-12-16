# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Register a received email as an Incoming Letter.

Mail that reaches the company's mailbox lands as a standard Communication (Email Account, incoming). The user
picks the emails that are real letters and registers each one: a draft Incoming Letter is made with the sender,
subject, date, text and attachments of the email, and the email is linked to the letter, so it shows on the
letter's timeline. Nothing is sent. Of the email itself only that link and its cleaned text are written: it is
not saved again, because Frappe treats a saved received email as one that has just arrived.
"""

import re

import frappe
from frappe import _
from frappe.core.doctype.file.utils import extract_images_from_html
from frappe.utils import escape_html, getdate

from sijill.correspondence.attachments import (
	copy_files_to_letter,
	find_scanned_letter,
	get_email_files,
	mark_files_of_text,
)
from sijill.correspondence.utils import PARTY_NAME_FIELD, plain_text, sanitize_text, text_to_html

SUBJECT_LENGTH = 140
SHOWN_FIELDS = ("subject", "sender_full_name", "content")  # what a document's timeline shows of an email


def clean_received_email(doc, method=None):
	"""Communication validate: an email comes from outside, so its text is always cleaned."""
	if doc.sent_or_received != "Received":
		return
	extract_images(doc)
	clean_shown_fields(doc)
	if "data:" in (doc.content or ""):
		# an address that the cleaning wrote in its usual form: Frappe would save it as a public file
		extract_images(doc)
		clean_shown_fields(doc)
		# still one left: no email program writes that, so Frappe gets no image to save
		doc.content = re.sub(r"(src\s*=\s*[\"'])(?=data:)", r"\1#", doc.content or "", flags=re.IGNORECASE)
	if "/files/" in (doc.content or ""):
		mark_files_of_text(doc)


def extract_images(doc):
	"""An embedded image is still a data: URL, which the sanitiser drops: save it as a file first, as Frappe does.
	Frappe makes it public for a Communication; an image a company received may be a scan, so it is private here."""
	if doc.content:
		doc.content = extract_images_from_html(doc, doc.content, is_private=True)


def clean_shown_fields(doc):
	"""Always the last step: nothing may change these texts after it."""
	doc.subject = sanitize_text(doc.subject)
	doc.sender_full_name = sanitize_text(doc.sender_full_name)
	doc.content = sanitize_text(doc.content, less_than="&lt;")
	if not doc.subject:
		doc.subject = "No Subject"  # as Frappe names an email without one; the field is required
	if not doc.sender_full_name:
		doc.sender_full_name = plain_text(doc.sender, SUBJECT_LENGTH) or None


@frappe.whitelist(methods=["POST"])
def make_incoming_letter(communication: str) -> str:
	"""Return the draft Incoming Letter made from a received email, or the letter already made from it."""
	try:
		return register_email(communication)
	except frappe.QueryDeadlockError:
		# two users registered two emails at the same moment, and the database stopped one of them: start again
		frappe.db.rollback()
		return register_email(communication)


def register_email(communication: str) -> str:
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
		frappe.has_permission("Incoming Letter", "read", existing, throw=True)
		return existing

	# also for an email that was stored before this version
	extract_images(email)
	files = get_email_files(email)
	clean_shown_fields(email)
	scanned_letter = find_scanned_letter(files, email.content)  # while the images still name their files
	open_images_to_letter_readers(email)
	clean_shown_fields(email)

	party_type, party = find_party(email.sender)
	letter = frappe.get_doc(
		{
			"doctype": "Incoming Letter",
			"communication": email.name,
			"received_on": getdate(email.communication_date or email.creation),
			"subject": plain_text(email.subject, SUBJECT_LENGTH) or _("No subject"),
			"letter_party_type": party_type,
			"letter_party": party,
			"party_name": plain_text(email.sender_full_name or email.sender, SUBJECT_LENGTH) or None,
			"summary": text_to_html(email.content),
		}
	)
	# Without a default company or a sender the draft still opens: the user fills the field in before saving it.
	letter.insert(ignore_mandatory=True)

	not_copied = copy_files_to_letter(files, letter, scanned_letter)
	if not_copied:
		frappe.msgprint(
			_("These files of the email were not copied to the letter: {0}").format(
				", ".join(escape_html(name) for name in not_copied)
			)
		)

	link_email(email, letter.name)
	return letter.name


def open_images_to_letter_readers(email):
	"""Frappe's image address names the email's own File row, which only the mailbox's users may open. Without it
	Frappe looks for any copy the reader may open, such as the one on the letter."""
	email.content = re.sub(
		r"(/private/files/[^\"<>?/]+)\?fid=[0-9A-Za-z]+(?![\w-])", r"\1", email.content or ""
	)


def link_email(email, letter: str):
	"""Show the email on the letter's timeline. Only the link row and the cleaned text are written."""
	add_to_timeline(email, letter)
	frappe.db.set_value("Communication", email.name, {field: email.get(field) for field in SHOWN_FIELDS})


def add_to_timeline(email, letter: str):
	email.add_link("Incoming Letter", letter)
	email.timeline_links[-1].db_insert()


def find_party(sender: str | None) -> tuple[str | None, str | None]:
	"""The Customer, Supplier or Employee whose contact holds the sender's address, when exactly one does and the
	user may read it."""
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
		party_type, party = matches.pop()
		if frappe.has_permission(party_type, "read", party):
			return party_type, party
	return None, None


def is_on_timeline(email: str, letter: str) -> bool:
	"""Whether this email was registered as this letter. The letter's own field is no proof: anyone who may write the
	letter can fill it in through the API."""
	return bool(
		frappe.db.exists(
			"Communication Link",
			{
				"parenttype": "Communication",
				"parent": email,
				"link_doctype": "Incoming Letter",
				"link_name": letter,
			},
		)
	)


def on_email_deleted(doc, method=None):
	"""Communication on_trash: a cancelled letter does not keep its email from being deleted, and an amendment of it
	must not name an email that is gone."""
	frappe.db.set_value("Incoming Letter", {"communication": doc.name, "docstatus": 2}, "communication", None)
