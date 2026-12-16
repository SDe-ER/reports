# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from erpnext.tests.utils import ERPNextTestSuite

from sijill import hooks
from sijill.correspondence.incoming_email import make_incoming_letter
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
		frappe.get_doc(
			{
				"doctype": "File",
				"file_name": "handover.txt",
				"content": b"signed handover",
				"is_private": 1,
				"attached_to_doctype": "Communication",
				"attached_to_name": email.name,
			}
		).insert(ignore_permissions=True)
	return email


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
		frappe.defaults.set_user_default("Company", COMPANY)
		self.addCleanup(frappe.defaults.clear_user_default, "Company")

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

	def test_button_is_on_the_email_form(self):
		self.assertEqual(hooks.doctype_js["Communication"], "public/js/communication.js")
