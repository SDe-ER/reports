# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

from unittest.mock import patch

import frappe
from erpnext.tests.utils import ERPNextTestSuite

from sijill import hooks
from sijill.correspondence.incoming_email import clean_received_email, make_incoming_letter
from sijill.correspondence.setup import make_defaults
from sijill.sijill.report.ksa_vat_return.test_ksa_vat_return import (
	COMPANY,
	CUSTOMER,
	make_company,
	make_parties,
)
from sijill.tests.test_correspondence import USER, make_user

SENDER = "letters@example-client.com"


def make_email(sent_or_received="Received", sender=SENDER, attach=True, **values):
	email = frappe.get_doc(
		{
			"doctype": "Communication",
			"communication_type": "Communication",
			"communication_medium": "Email",
			"sent_or_received": sent_or_received,
			"subject": "Handover of block B",
			"sender": sender,
			"sender_full_name": "Client Projects Office",
			"content": "<p>Please receive block B on Sunday.</p><script>alert(1)</script>",
			"communication_date": "2026-12-10 09:30:00",
			**values,
		}
	).insert(ignore_permissions=True)
	if attach:
		attach_file(email, "handover.txt", b"signed handover")
	return email


def attach_file(email, file_name, content, **values):
	return frappe.get_doc(
		{
			"doctype": "File",
			"file_name": file_name,
			"content": content,
			"is_private": 1,
			"attached_to_doctype": "Communication",
			"attached_to_name": email.name,
			**values,
		}
	).insert(ignore_permissions=True)


def make_contact(email_id, link_doctype, link_name):
	frappe.get_doc(
		{
			"doctype": "Contact",
			"first_name": "Client",
			"email_ids": [{"email_id": email_id, "is_primary": 1}],
			"links": [{"link_doctype": link_doctype, "link_name": link_name}],
		}
	).insert(ignore_permissions=True)


class TestIncomingEmail(ERPNextTestSuite):
	def setUp(self):
		make_company()
		make_defaults()
		make_parties()
		# A letter from an email takes the default company, as every letter does.
		frappe.defaults.set_user_default("company", COMPANY)
		self.addCleanup(frappe.defaults.clear_user_default, "company")

	def test_received_email_becomes_a_draft_letter(self):
		make_contact(SENDER, "Customer", CUSTOMER)
		email = make_email()
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))

		self.assertEqual(letter.docstatus, 0)
		self.assertEqual(letter.company, COMPANY)
		self.assertEqual(str(letter.received_on), "2026-12-10")
		self.assertEqual(letter.subject, "Handover of block B")
		self.assertEqual((letter.letter_party_type, letter.letter_party), ("Customer", CUSTOMER))
		self.assertEqual(letter.party_name, "Client Projects Office")
		self.assertEqual(letter.communication, email.name)
		self.assertIn("block B on Sunday", letter.summary)
		self.assertNotIn("<script", letter.summary)

		files = frappe.get_all(
			"File",
			filters={"attached_to_doctype": "Incoming Letter", "attached_to_name": letter.name},
			pluck="file_url",
		)
		self.assertEqual(len(files), 1)
		self.assertEqual(letter.attachment, files[0])

		links = frappe.get_doc("Communication", email.name).timeline_links
		self.assertIn(("Incoming Letter", letter.name), {(l.link_doctype, l.link_name) for l in links})

	def test_registering_twice_gives_the_same_letter(self):
		email = make_email(attach=False)
		first = make_incoming_letter(email.name)
		self.assertEqual(make_incoming_letter(email.name), first)
		self.assertEqual(frappe.db.count("Incoming Letter", {"communication": email.name}), 1)

	def test_unknown_or_shared_sender_is_typed_not_guessed(self):
		email = make_email(sender="nobody@example.org", attach=False)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertFalse(letter.letter_party_type)
		self.assertEqual(letter.party_name, "Client Projects Office")
		self.assertIsNone(letter.attachment)

	def test_sent_email_is_refused(self):
		email = make_email(sent_or_received="Sent", attach=False)
		self.assertRaises(frappe.ValidationError, make_incoming_letter, email.name)

	def test_user_without_letter_rights_is_refused(self):
		email = make_email(attach=False)
		make_user("no.letters@example.com", "Accounts User")
		with self.set_user("no.letters@example.com"):
			self.assertRaises(frappe.PermissionError, make_incoming_letter, email.name)

	def test_correspondence_user_needs_to_read_the_email(self):
		"""The mailbox's emails stay as private as Frappe keeps them: a letter user who cannot open the email
		cannot register it."""
		email = make_email(attach=False)
		make_user(USER, "Correspondence User")
		with self.set_user(USER):
			self.assertRaises(frappe.PermissionError, make_incoming_letter, email.name)

	def test_shared_sender_is_not_guessed(self):
		make_contact("shared@example.org", "Customer", CUSTOMER)
		supplier = frappe.db.get_value("Supplier", {}, "name")
		make_contact("shared@example.org", "Supplier", supplier)
		email = make_email(sender="shared@example.org", attach=False)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertFalse(letter.letter_party_type)
		self.assertFalse(letter.letter_party)

	def test_stored_text_is_cleaned_when_the_email_is_registered(self):
		email = make_email(attach=False)
		raw = "<p>ok</p><img src=x onerror='void(0)'>"
		frappe.db.set_value(
			"Communication", email.name, {"content": raw, "subject": raw, "sender_full_name": raw}
		)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		email.reload()
		for text in (email.content, email.subject, email.sender_full_name, letter.summary, letter.subject):
			self.assertIn("ok", text)
			self.assertNotIn("onerror", text)

	def test_received_email_is_cleaned_before_it_is_stored(self):
		self.assertEqual(
			frappe.get_hooks("doc_events")["Communication"]["validate"],
			["sijill.correspondence.incoming_email.clean_received_email"],
		)
		email = frappe.get_doc(
			{
				"doctype": "Communication",
				"sent_or_received": "Received",
				"subject": "Pipes < 50 mm & fittings",
				"content": "<p>ok</p><img src=x onerror='void(0)'>",
			}
		)
		clean_received_email(email)
		self.assertIn("<p>ok</p>", email.content)
		self.assertNotIn("onerror", email.content)
		self.assertEqual(email.subject, "Pipes < 50 mm & fittings")

	def test_registering_does_not_save_the_email_again(self):
		"""A saved received email reopens the document it belongs to, checks its addresses again and may get our
		signature, so only the link and the text are written."""
		email = make_email(attach=False)
		frappe.db.set_value("Communication", email.name, "cc", "Site Team")
		with patch("frappe.core.doctype.communication.communication.Communication.on_update") as on_update:
			make_incoming_letter(email.name)
		on_update.assert_not_called()
		email.reload()
		self.assertEqual(email.cc, "Site Team")
		self.assertEqual(
			[
				(l.link_doctype, l.parentfield)
				for l in email.timeline_links
				if l.link_doctype == "Incoming Letter"
			],
			[("Incoming Letter", "timeline_links")],
		)

	def test_scanned_letter_is_the_attachment_not_the_logo(self):
		email = make_email(attach=False)
		logo = attach_file(email, "logo.txt", b"logo in the signature")
		attach_file(email, "drawing.txt", b"a drawing")
		# a PDF by name is enough here; a linked address keeps the file out of the PDF checks
		pdf = attach_file(email, "letter.pdf", None, file_url="https://files.example.com/letter.pdf")
		frappe.db.set_value("Communication", email.name, "content", f'<p>ok</p><img src="{logo.unique_url}">')
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.attachment, pdf.file_url)
		self.assertEqual(
			frappe.db.count(
				"File", {"attached_to_doctype": "Incoming Letter", "attached_to_name": letter.name}
			),
			3,
		)
		# the image opens for the letter's readers too, not only for the mailbox's users
		email.reload()
		for text in (letter.summary, email.content):
			self.assertIn(logo.file_url, text)
			self.assertNotIn("fid=", text)

	def test_only_an_inline_image_leaves_the_scanned_letter_empty(self):
		email = make_email(attach=False)
		logo = attach_file(email, "only logo.txt", b"another logo")
		frappe.db.set_value("Communication", email.name, "content", f'<p>ok</p><img src="{logo.unique_url}">')
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertFalse(letter.attachment)

	def test_draft_opens_without_company_or_sender_name(self):
		email = make_email(attach=False)
		frappe.db.set_value("Communication", email.name, {"sender": None, "sender_full_name": None})
		with patch("sijill.correspondence.doctype.incoming_letter.incoming_letter.set_company"):
			letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertFalse(letter.company)
		self.assertFalse(letter.party_name)
		with patch("sijill.correspondence.doctype.incoming_letter.incoming_letter.set_company"):
			self.assertRaises(frappe.MandatoryError, letter.submit)

	def test_two_users_cannot_register_the_same_email_together(self):
		email = make_email(attach=False)
		with patch.object(frappe.db, "get_value", wraps=frappe.db.get_value) as get_value:
			make_incoming_letter(email.name)
		locked = [call.args[0] for call in get_value.call_args_list if call.kwargs.get("for_update")]
		self.assertEqual(locked[:2], ["Communication", "Incoming Letter"])

	def test_mailbox_user_registers_with_attachments(self):
		"""The files are copied under the user's own rights."""
		email = make_email()
		attach_file(email, "second.txt", b"second file")
		make_user("mailbox.letters@example.com", "Correspondence User")
		make_user("mailbox.letters@example.com", "Inbox User")
		with self.set_user("mailbox.letters@example.com"):
			frappe.defaults.set_user_default("company", COMPANY)
			name = make_incoming_letter(email.name)
		self.assertEqual(
			frappe.db.count("File", {"attached_to_doctype": "Incoming Letter", "attached_to_name": name}), 2
		)

	def test_button_is_on_the_email_form(self):
		self.assertEqual(hooks.doctype_js["Communication"], "public/js/communication.js")
