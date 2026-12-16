# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

from pathlib import Path
from unittest.mock import patch

import frappe
from erpnext.tests.utils import ERPNextTestSuite

from sijill import hooks
from sijill.correspondence.incoming_email import clean_received_email, find_party, make_incoming_letter
from sijill.correspondence.setup import make_defaults
from sijill.correspondence.utils import sanitize_text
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
		# a site without any default company: neither the user's own nor the one for everybody
		frappe.defaults.clear_default(key="company")
		frappe.defaults.clear_user_default("company")
		frappe.db.set_single_value("Global Defaults", "default_company", None)
		self.addCleanup(frappe.clear_cache)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertFalse(letter.company)
		self.assertFalse(letter.party_name)
		self.assertRaises(frappe.MandatoryError, letter.submit)

	def test_two_users_cannot_register_the_same_email_together(self):
		email = make_email(attach=False)
		with patch.object(frappe.db, "get_value", wraps=frappe.db.get_value) as get_value:
			make_incoming_letter(email.name)
		locked = [call.args[0] for call in get_value.call_args_list if call.kwargs.get("for_update")]
		self.assertEqual(locked[:2], ["Communication", "Incoming Letter"])

	def test_mailbox_user_registers_with_attachments(self):
		"""The files are copied under the user's own rights."""
		account = frappe.get_doc(
			{
				"doctype": "Email Account",
				"email_account_name": "_Test Letters Mailbox",
				"email_id": "letters.mailbox@example.com",
			}
		).insert(ignore_permissions=True)
		email = make_email(email_account=account.name)
		attach_file(email, "second.txt", b"second file")
		make_user("mailbox.letters@example.com", "Correspondence User")
		make_user("mailbox.letters@example.com", "Inbox User")
		# Frappe lets a user read the emails of the mailboxes linked to them
		user = frappe.get_doc("User", "mailbox.letters@example.com")
		user.append("user_emails", {"email_account": account.name})
		user.save(ignore_permissions=True)
		with self.set_user("mailbox.letters@example.com"):
			frappe.defaults.set_user_default("company", COMPANY)
			name = make_incoming_letter(email.name)
		self.assertEqual(
			frappe.db.count("File", {"attached_to_doctype": "Incoming Letter", "attached_to_name": name}), 2
		)

	def test_files_of_an_email_get_plain_names(self):
		email = make_email(attach=False)
		pdf = attach_file(email, 'Offer "Block B" <final>.txt', b"an offer")
		self.assertNotRegex(pdf.file_url, r"[<>\"']")
		self.assertNotRegex(pdf.file_name, r"[<>\"']")
		self.assertTrue(pdf.exists_on_disk())
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.attachment, pdf.file_url)

	def test_files_stored_before_are_renamed_when_the_email_is_registered(self):
		"""Another document may use the old file, so it stays as it is."""
		email = make_email(attach=False)
		old = frappe.get_doc(
			{"doctype": "File", "file_name": 'Old "plan" <1>.txt', "content": b"an old plan", "is_private": 1}
		).insert(ignore_permissions=True)
		self.assertIn('"', old.file_url)
		attach_file(email, "letter.txt", b"the letter")
		frappe.get_doc(
			{
				"doctype": "File",
				"file_url": old.file_url,
				"is_private": 1,
				"attached_to_doctype": "User",
				"attached_to_name": "Administrator",
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value(
			"File", old.name, {"attached_to_doctype": "Communication", "attached_to_name": email.name}
		)
		letter = make_incoming_letter(email.name)
		for doctype, name in (("Communication", email.name), ("Incoming Letter", letter)):
			files = frappe.get_all(
				"File", {"attached_to_doctype": doctype, "attached_to_name": name}, pluck="name"
			)
			self.assertEqual(len(files), 2)
			for file in (frappe.get_doc("File", f) for f in files):
				self.assertNotRegex(file.file_url, r"[<>\"']")
				self.assertTrue(file.exists_on_disk())
		self.assertTrue(old.exists_on_disk())

	def test_files_of_a_sent_email_keep_their_names(self):
		email = make_email(sent_or_received="Sent", attach=False)
		file = attach_file(email, "Owner's copy.txt", b"sent with our own email")
		self.assertIn("Owner's copy", file.file_url)

	def test_link_to_a_file_still_opens_the_same_address(self):
		email = make_email(attach=False)
		file = attach_file(email, None, None, file_url='https://files.example.com/Plan "B".pdf')
		self.assertEqual(file.file_url, "https://files.example.com/Plan %22B%22.pdf")
		letter = make_incoming_letter(email.name)
		copy = frappe.db.get_value(
			"File", {"attached_to_doctype": "Incoming Letter", "attached_to_name": letter}, "file_url"
		)
		self.assertEqual(copy, file.file_url)

	def test_apostrophe_in_a_received_file_name_stays(self):
		file = attach_file(make_email(attach=False), "Owner's plan.txt", b"received with an apostrophe")
		self.assertIn("Owner's plan", file.file_url)

	def test_long_names_fit_on_disk(self):
		old = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": '"' + "ح" * 120 + ".txt",
				"content": b"long name",
				"is_private": 1,
			}
		).insert(ignore_permissions=True)
		file = attach_file(make_email(attach=False), "other name.txt", b"long name")
		self.assertNotEqual(file.file_url, old.file_url)
		self.assertTrue(file.exists_on_disk())

	def test_a_letter_already_registered_needs_read_permission(self):
		email = make_email(attach=False)
		letter = make_incoming_letter(email.name)
		check = frappe.has_permission

		def denied(doctype, ptype="read", doc=None, **kwargs):
			if doc == letter:
				raise frappe.PermissionError
			return check(doctype, ptype, doc, **kwargs)

		with patch("frappe.has_permission", side_effect=denied):
			self.assertRaises(frappe.PermissionError, make_incoming_letter, email.name)

	def test_same_bytes_as_an_older_file_still_get_a_plain_name(self):
		frappe.get_doc(
			{"doctype": "File", "file_name": 'Same "bytes".txt', "content": b"same bytes", "is_private": 1}
		).insert(ignore_permissions=True)
		file = attach_file(make_email(attach=False), "same.txt", b"same bytes")
		self.assertNotIn('"', file.file_url)
		self.assertTrue(file.exists_on_disk())

	def test_text_is_cleaned_after_every_other_change(self):
		email = make_email(attach=False)
		logo = attach_file(email, "last step.txt", b"last step logo")
		raw = f'<!-- note --><p onclick="void(0)">ok</p><img src="{logo.unique_url}">'
		frappe.db.set_value("Communication", email.name, "content", raw)
		steps = []
		module = "sijill.correspondence.incoming_email."
		for name in (
			"extract_images",
			"get_email_files",
			"open_images_to_letter_readers",
			"clean_shown_fields",
		):
			step = frappe.get_attr(module + name)
			patcher = patch(
				module + name, side_effect=lambda *a, name=name, step=step: (steps.append(name), step(*a))[1]
			)
			patcher.start()
			self.addCleanup(patcher.stop)
		make_incoming_letter(email.name)
		self.assertEqual(steps[-1], "clean_shown_fields")
		email.reload()
		self.assertNotIn("onclick", email.content)
		self.assertEqual(email.content, sanitize_text(email.content))

	def test_image_embedded_in_the_text_is_not_the_scanned_letter(self):
		"""Frappe takes the text from the email again after it saved the image, and the text then loses it."""
		pixel = (
			"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
		)
		email = make_email(attach=False, content=f'<p>ok</p><img src="data:image/png;base64,{pixel}">')
		self.assertIn("/private/files/", email.content)
		email.content = "<p>ok</p>"
		email.save(ignore_permissions=True)
		self.assertFalse(
			frappe.db.get_value("Incoming Letter", make_incoming_letter(email.name), "attachment")
		)

	def test_documents_and_images_come_before_other_files(self):
		email = make_email(attach=False)
		attach_file(email, "signature.p7s", b"a signature")
		plan = attach_file(email, "letter.txt", b"the letter itself")
		content = f'<p>See <a href="{plan.unique_url}">letter.txt</a></p>'
		frappe.db.set_value("Communication", email.name, "content", content)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.attachment, plan.file_url)

	def test_same_file_twice_is_still_the_scanned_letter(self):
		email = make_email(attach=False)
		first = attach_file(email, "twice.txt", b"attached twice")
		frappe.db.set_value("File", first.name, "attached_to_field", "content")
		second = attach_file(email, "twice.txt", b"attached twice")
		self.assertEqual(first.file_url, second.file_url)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.attachment, second.file_url)

	def test_ampersand_in_a_plain_subject_stays(self):
		email = make_email(attach=False, subject="Terms&regulations, Drawings&notes")
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.subject, "Terms&regulations, Drawings&notes")

	def test_amended_letter_shows_the_email(self):
		email = make_email(attach=False)
		first = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		first.submit()
		first.cancel()
		amended = frappe.copy_doc(first, ignore_no_copy=False)
		amended.update({"amended_from": first.name, "communication": email.name, "docstatus": 0})
		amended.insert()
		self.assertEqual(amended.communication, email.name)
		links = frappe.get_doc("Communication", email.name).timeline_links
		self.assertIn(("Incoming Letter", amended.name), {(l.link_doctype, l.link_name) for l in links})

	def test_long_subject_with_html_is_cut_as_plain_text(self):
		email = make_email(attach=False, subject="<b>" + "A & B " * 30 + "</b>")
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.subject, ("A & B " * 30)[:140].strip())

	def test_plain_text_email_keeps_its_lines(self):
		email = make_email(attach=False, content="First line\n\nPipes < 50 mm & fittings")
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.summary, "<p>First line</p><p>Pipes &lt; 50 mm &amp; fittings</p>")

	def test_party_the_user_cannot_read_is_not_shown(self):
		make_contact("hidden@example.org", "Customer", CUSTOMER)
		self.assertEqual(find_party("hidden@example.org"), ("Customer", CUSTOMER))
		make_user(USER, "Correspondence User")
		with self.set_user(USER), patch("frappe.has_permission", return_value=False) as allowed:
			self.assertEqual(find_party("hidden@example.org"), (None, None))
		allowed.assert_called_once_with("Customer", "read", CUSTOMER)

	def test_a_file_that_cannot_be_copied_does_not_stop_the_letter(self):
		email = make_email()
		missing = attach_file(email, "missing.txt", b"missing on disk")
		Path(missing.get_full_path()).unlink()
		frappe.clear_messages()
		letter = make_incoming_letter(email.name)
		files = frappe.get_all(
			"File", {"attached_to_doctype": "Incoming Letter", "attached_to_name": letter}, pluck="file_name"
		)
		self.assertEqual(len(files), 1)
		self.assertEqual(len(frappe.local.message_log), 1)
		self.assertIn("missing", str(frappe.local.message_log[0]))

	def test_amended_letter_leaves_the_email_to_the_active_letter(self):
		email = make_email(attach=False)
		first = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		first.submit()
		first.cancel()
		second = make_incoming_letter(email.name)
		self.assertNotEqual(second, first.name)
		amended = frappe.copy_doc(first, ignore_no_copy=False)
		amended.update({"amended_from": first.name, "communication": email.name, "docstatus": 0})
		amended.insert()
		self.assertFalse(amended.communication)
		self.assertEqual(make_incoming_letter(email.name), second)

	def test_less_than_sign_before_a_word_keeps_the_text(self):
		"""Nothing closes the "<", or a later ">" does: neither makes it HTML."""
		for text in (
			"Pipes <DN50 rejected, replace by Sunday",
			"Pipes <DN50 rejected, >DN80 accepted",
			"Write to <site.office@example.com> by Sunday",
		):
			kept = text.replace("<", "< ")
			for stored_before in (False, True):
				with self.subTest(text=text, stored_before=stored_before):
					email = make_email(attach=False, subject=text, content=text, sender_full_name=text)
					if stored_before:
						frappe.db.set_value(
							"Communication",
							email.name,
							{"subject": text, "content": text, "sender_full_name": text},
						)
					else:
						self.assertEqual(email.subject, kept)
						self.assertEqual(email.sender_full_name, kept)
						self.assertEqual(email.content, text.replace("<", "&lt;"))
					letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
					email.reload()
					self.assertEqual(email.subject, kept)
					self.assertEqual(email.content, text.replace("<", "&lt;"))
					self.assertEqual(letter.subject, kept)
					self.assertEqual(letter.party_name, kept)
					self.assertEqual(
						frappe.utils.strip_html(letter.summary).strip(), email.content.replace(">", "&gt;")
					)

	def test_less_than_sign_at_the_end_of_an_html_text_keeps_the_text(self):
		text = "<p>Dear Sirs</p>Pipes <DN50 rejected, replace by Sunday"
		email = make_email(attach=False, content=text)
		self.assertEqual(email.content, "<p>Dear Sirs</p>Pipes &lt;DN50 rejected, replace by Sunday")
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertIn("rejected, replace by Sunday", letter.summary)

	def test_text_that_is_kept_holds_no_tag(self):
		for text in ("a <b", "a <unknown x='1'>", "<!-- a", "</a", "<p>ok</p><img src=x onerror=void(0) "):
			for less_than in ("< ", "&lt;"):
				with self.subTest(text=text, less_than=less_than):
					cleaned = sanitize_text(text, less_than)
					self.assertNotRegex(cleaned.replace("<p>ok</p>", ""), r"<[A-Za-z/!?]")
					self.assertEqual(sanitize_text(cleaned, less_than), cleaned)

	def test_letter_cannot_take_an_email_its_user_may_not_read(self):
		"""The field is read-only on the form only: the API can fill it in."""
		email = make_email(attach=False)
		make_user(USER, "Correspondence User")
		values = {
			"doctype": "Incoming Letter",
			"company": COMPANY,
			"party_name": "Client Projects Office",
			"subject": "A letter",
			"received_on": "2026-12-10",
		}
		with self.set_user(USER):
			self.assertRaises(
				frappe.PermissionError, frappe.get_doc({**values, "communication": email.name}).insert
			)
			letter = frappe.get_doc(values).insert()
			letter.communication = email.name
			self.assertRaises(frappe.PermissionError, letter.save)

	def test_amending_does_not_open_an_email_that_was_never_registered(self):
		email = make_email(attach=False)
		letter = frappe.get_doc(
			{
				"doctype": "Incoming Letter",
				"company": COMPANY,
				"party_name": "Client Projects Office",
				"subject": "A letter",
				"received_on": "2026-12-10",
			}
		).insert()
		letter.submit()
		letter.cancel()
		# a letter written before the check existed
		frappe.db.set_value("Incoming Letter", letter.name, "communication", email.name)
		letter.reload()
		amended = frappe.copy_doc(letter, ignore_no_copy=False)
		amended.update({"amended_from": letter.name, "communication": email.name, "docstatus": 0})
		amended.insert()
		links = frappe.get_doc("Communication", email.name).timeline_links
		self.assertNotIn("Incoming Letter", {l.link_doctype for l in links})

		make_user(USER, "Correspondence User")
		amended.delete()
		with self.set_user(USER):
			again = frappe.copy_doc(letter, ignore_no_copy=False)
			again.update({"amended_from": letter.name, "communication": email.name, "docstatus": 0})
			self.assertRaises(frappe.PermissionError, again.insert)

	def test_letter_user_amends_a_registered_email(self):
		"""The user reads the letter but not the mailbox, and the amended letter keeps its email."""
		email = make_email(attach=False)
		first = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		first.submit()
		first.cancel()
		make_user(USER, "Correspondence User")
		with self.set_user(USER):
			amended = frappe.copy_doc(first, ignore_no_copy=False)
			amended.update({"amended_from": first.name, "communication": email.name, "docstatus": 0})
			amended.insert()
		self.assertEqual(amended.communication, email.name)
		links = frappe.get_doc("Communication", email.name).timeline_links
		self.assertIn(("Incoming Letter", amended.name), {(l.link_doctype, l.link_name) for l in links})

	def test_registration_starts_again_after_a_deadlock(self):
		module = "sijill.correspondence.incoming_email."
		with (
			patch(module + "register_email", side_effect=[frappe.QueryDeadlockError, "IN-1"]) as register,
			patch.object(frappe.db, "rollback") as rollback,
		):
			self.assertEqual(make_incoming_letter("an email"), "IN-1")
		self.assertEqual(register.call_count, 2)
		rollback.assert_called_once_with()

	def test_image_both_shown_and_attached_is_the_scanned_letter(self):
		email = make_email(attach=False)
		shown = attach_file(email, "scan.txt", b"shown and attached")
		attached = attach_file(email, "scan.txt", b"shown and attached")
		self.assertEqual(shown.file_url, attached.file_url)
		frappe.db.set_value(
			"Communication", email.name, "content", f'<p>ok</p><img src="{shown.unique_url}">'
		)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.attachment, attached.file_url)

	def test_same_logo_shown_twice_is_not_the_scanned_letter(self):
		for named in (True, False):
			with self.subTest(named=named):
				email = make_email(attach=False)
				logos = [attach_file(email, f"image00{i}.txt", b"the same logo twice") for i in (1, 2)]
				self.assertEqual(logos[0].file_url, logos[1].file_url)
				images = "".join(f'<img src="{f.unique_url if named else f.file_url}">' for f in logos)
				frappe.db.set_value("Communication", email.name, "content", f"<p>ok</p>{images}")
				letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
				self.assertFalse(letter.attachment)

	def test_encoded_link_is_not_encoded_again_in_the_text(self):
		email = make_email(attach=False)
		file = attach_file(email, None, None, file_url="https://files.example.com/Plan.pdf")
		old = "https://files.example.com/Plan <B>.pdf"
		frappe.db.set_value("File", file.name, "file_url", old)
		content = f'<p><a href="{frappe.utils.escape_html(old)}">Plan</a></p>'
		frappe.db.set_value("Communication", email.name, "content", content)
		make_incoming_letter(email.name)
		email.reload()
		self.assertIn("https://files.example.com/Plan %3CB%3E.pdf", email.content)

	def test_no_embedded_image_is_left_for_a_public_file(self):
		"""Frappe saves what is left after this hook as a public file."""
		email = frappe.get_doc({"doctype": "Communication", "sent_or_received": "Received", "subject": "a"})
		email.content = '<p>ok</p><img src="data:image/png;base64,AAAA">'
		with (
			patch("sijill.correspondence.incoming_email.extract_images"),
			patch("sijill.correspondence.incoming_email.clean_shown_fields"),
		):
			clean_received_email(email)
		self.assertNotRegex(email.content, r"src=.data:")

	def test_other_kinds_of_files_are_never_the_scanned_letter(self):
		email = make_email(attach=False)
		attach_file(email, None, None, file_url="https://files.example.com/invite.ics")
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertFalse(letter.attachment)

	def test_address_with_a_query_is_still_a_document(self):
		email = make_email(attach=False)
		pdf = attach_file(email, None, None, file_url="https://files.example.com/letter.pdf?v=1.2#page")
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.attachment, pdf.file_url)

	def test_half_an_entity_is_not_decoded(self):
		email = make_email(attach=False, subject="Terms&regulations; &amp; Drawings")
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		self.assertEqual(letter.subject, "Terms&regulations; & Drawings")

	def test_making_a_file_public_keeps_plain_addresses_on_the_email(self):
		other = frappe.get_doc(
			{"doctype": "File", "file_name": 'Shared "x".txt', "content": b"shared bytes", "is_private": 1}
		).insert(ignore_permissions=True)
		file = attach_file(make_email(attach=False), "shared.txt", b"shared bytes")
		other.is_private = 0
		other.save(ignore_permissions=True)
		file.reload()
		self.assertNotIn('"', file.file_url)
		self.assertTrue(file.file_url.startswith("/files/"))
		self.assertTrue(file.exists_on_disk())

	def test_deleted_email_leaves_the_cancelled_letter(self):
		email = make_email(attach=False)
		letter = frappe.get_doc("Incoming Letter", make_incoming_letter(email.name))
		letter.submit()
		letter.cancel()
		frappe.delete_doc("Communication", email.name, ignore_permissions=True)
		self.assertFalse(frappe.db.get_value("Incoming Letter", letter.name, "communication"))

	def test_button_is_on_the_email_form(self):
		self.assertEqual(hooks.doctype_js["Communication"], "public/js/communication.js")
