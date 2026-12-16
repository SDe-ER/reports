# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from erpnext.tests.utils import ERPNextTestSuite
from frappe.model.workflow import WorkflowTransitionError, apply_workflow
from frappe.utils import add_days, nowdate
from frappe.www.printview import validate_print_permission

from sijill import hooks
from sijill.correspondence import api, portal, verify
from sijill.correspondence.doctype.incoming_letter.incoming_letter import make_reply
from sijill.correspondence.doctype.letter_template.letter_template import preview
from sijill.correspondence.doctype.outgoing_letter.outgoing_letter import (
	archive,
	attach_signed_copy,
	mark_sent,
	render_letter_template,
)
from sijill.correspondence.setup import REPLY_DUE_SOON, REPLY_OVERDUE, WORKFLOW, make_defaults
from sijill.sijill.report.ksa_vat_return.test_ksa_vat_return import (
	COMPANY,
	CUSTOMER,
	make_company,
	make_parties,
)

PORTAL_USER = "portal.client@example.com"
USER = "correspondence.user@example.com"
MANAGER = "correspondence.manager@example.com"


def make_user(email, role):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{"doctype": "User", "email": email, "first_name": role, "send_welcome_email": 0}
		).insert(ignore_permissions=True)
	frappe.get_doc("User", email).add_roles(role)


def make_letter(**values):
	letter = frappe.get_doc(
		{
			"doctype": "Outgoing Letter",
			"company": COMPANY,
			"letter_type": "Letter",
			"language": "English",
			"party_name": "Test Party",
			"subject": "Test subject",
			"body": "<p>Written from scratch, no template.</p>",
			**values,
		}
	)
	letter.insert()
	return letter


def make_incoming(submit=True, **values):
	letter = frappe.get_doc(
		{
			"doctype": "Incoming Letter",
			"company": COMPANY,
			"party_name": "Test Sender",
			"subject": "Their letter",
			"their_reference_no": "THEIR/77",
			**values,
		}
	)
	letter.insert()
	if submit:
		letter.submit()
	return letter


def approve(letter):
	return frappe.get_doc("Outgoing Letter", apply_workflow(letter.as_dict(), "Approve").name)


def serial(name):
	return int(name.rsplit("-", 1)[1])


class TestCorrespondence(ERPNextTestSuite):
	def setUp(self):
		make_company()
		make_defaults()

	# --- approval and official numbering ---------------------------------------------------------------------

	def test_workflow_exists(self):
		workflow = frappe.get_doc("Workflow", WORKFLOW)
		self.assertTrue(workflow.is_active)
		self.assertEqual(workflow.document_type, "Outgoing Letter")
		transitions = {(t.state, t.action, t.next_state, t.allowed) for t in workflow.transitions}
		self.assertIn(("Draft", "Send for Approval", "Awaiting Approval", "Correspondence User"), transitions)
		self.assertIn(("Awaiting Approval", "Approve", "Approved", "Correspondence Manager"), transitions)
		self.assertNotIn(("Awaiting Approval", "Approve", "Approved", "Correspondence User"), transitions)

	def test_number_is_given_from_the_series_like_a_voucher_book(self):
		first = make_letter()
		second = make_letter()
		for letter in (first, second):
			self.assertRegex(letter.name, r"^OUT-\d{4}-\d{4}$")
		self.assertEqual(serial(second.name), serial(first.name) + 1)

		# approval keeps the number the letter was saved with
		approved = approve(first)
		self.assertEqual(approved.name, first.name)
		self.assertEqual(approved.status, "Issued")
		self.assertEqual(approved.workflow_state, "Approved")

		# a rejected letter keeps its number too, like a voided voucher
		apply_workflow(second.as_dict(), "Send for Approval")
		rejected = frappe.get_doc("Outgoing Letter", apply_workflow(second.as_dict(), "Reject").name)
		self.assertEqual(rejected.workflow_state, "Rejected")
		self.assertEqual(rejected.name, second.name)

	def test_from_scratch_letter_uses_the_same_series(self):
		template = frappe.db.get_value("Letter Template", {"letter_type": "Letter", "language": "English"})
		templated = make_letter(letter_template=template)
		if template:
			templated.body = render_letter_template(template, templated.as_dict())["body"]
			templated.save()
		scratch = make_letter(body="<p>No template at all.</p>")
		self.assertEqual(templated.name.rsplit("-", 1)[0], scratch.name.rsplit("-", 1)[0])
		self.assertEqual(serial(scratch.name), serial(templated.name) + 1)

	def test_correspondence_user_cannot_approve(self):
		make_user(USER, "Correspondence User")
		letter = make_letter()
		with self.set_user(USER):
			self.assertRaises(WorkflowTransitionError, apply_workflow, letter.as_dict(), "Approve")
			apply_workflow(letter.as_dict(), "Send for Approval")
		self.assertEqual(frappe.db.get_value("Outgoing Letter", letter.name, "docstatus"), 0)

	def test_approved_letter_is_never_deleted(self):
		letter = approve(make_letter())
		self.assertRaises(
			(frappe.ValidationError, frappe.PermissionError),
			frappe.delete_doc,
			"Outgoing Letter",
			letter.name,
		)
		letter = frappe.get_doc("Outgoing Letter", apply_workflow(letter.as_dict(), "Cancel").name)
		self.assertEqual(letter.status, "Cancelled")
		self.assertRaises(frappe.PermissionError, frappe.delete_doc, "Outgoing Letter", letter.name)
		self.assertTrue(frappe.db.exists("Outgoing Letter", letter.name))

		draft = make_letter()
		frappe.delete_doc("Outgoing Letter", draft.name)
		self.assertFalse(frappe.db.exists("Outgoing Letter", draft.name))

	def test_incoming_letter_is_numbered_from_its_series(self):
		first = make_incoming(submit=False)
		second = make_incoming()
		self.assertRegex(first.name, r"^IN-\d{4}-\d{4}$")
		self.assertEqual(serial(second.name), serial(first.name) + 1)

	def test_registered_incoming_letter_is_never_deleted(self):
		incoming = make_incoming()
		self.assertRaises(
			(frappe.ValidationError, frappe.PermissionError),
			frappe.delete_doc,
			"Incoming Letter",
			incoming.name,
		)
		incoming.cancel()
		self.assertRaises(frappe.PermissionError, frappe.delete_doc, "Incoming Letter", incoming.name)

	# --- verification -------------------------------------------------------------------------------------------

	def test_verification_token_and_page(self):
		draft = make_letter()
		self.assertFalse(draft.verification_token)
		self.assertEqual(verify.sijill_letter_qr(draft.verification_token), "")

		letter = approve(make_letter(party_name="Verified Party"))
		self.assertRegex(letter.verification_token, r"^[0-9a-f]{32}$")
		self.assertNotIn(letter.name, verify.verification_url(letter.verification_token))
		self.assertTrue(
			verify.sijill_letter_qr(letter.verification_token).startswith("data:image/svg+xml;base64,")
		)

		found = verify.get_verified_letter(letter.verification_token)
		self.assertEqual(found["letter_no"], letter.name)
		self.assertEqual(found["party_name"], "Verified Party")
		self.assertTrue(found["valid"])
		self.assertEqual(set(found), {"letter_no", "letter_date", "party_name", "issuer", "valid"})

		apply_workflow(letter.as_dict(), "Cancel")
		self.assertFalse(verify.get_verified_letter(letter.verification_token)["valid"])
		self.assertIsNone(verify.get_verified_letter("0" * 32))
		self.assertIsNone(verify.get_verified_letter(letter.name))
		self.assertIsNone(verify.get_verified_letter(None))

	# --- replies and references ---------------------------------------------------------------------------------

	def test_reply_to_incoming_letter(self):
		incoming = make_incoming(subject="Request for site access")
		self.assertEqual(incoming.status, "Received")
		reply = make_reply(incoming.name)
		self.assertEqual(reply.in_reply_to, incoming.name)
		self.assertEqual(reply.their_reference, "THEIR/77")
		self.assertIn("Request for site access", reply.subject)
		reply.body = "<p>Approved.</p>"
		reply.insert()
		reply = approve(reply)
		incoming.reload()
		self.assertEqual(incoming.status, "Replied")
		self.assertEqual(incoming.reply_letter, reply.name)

		apply_workflow(reply.as_dict(), "Cancel")
		incoming.reload()
		self.assertEqual(incoming.status, "Received")
		self.assertFalse(incoming.reply_letter)

	def test_reply_to_letter_of_another_company_is_rejected(self):
		incoming = make_incoming(company="_Test Company")
		self.assertRaises(frappe.ValidationError, make_letter, in_reply_to=incoming.name)

	def test_references_print_the_letter_numbers(self):
		incoming = make_incoming()
		earlier = approve(make_letter())
		letter = make_letter(
			references=[
				{"reference_doctype": "Incoming Letter", "reference_name": incoming.name},
				{"reference_doctype": "Outgoing Letter", "reference_name": earlier.name},
			]
		)
		self.assertEqual(letter.references[0].reference_no, "THEIR/77")
		self.assertEqual(letter.references[1].reference_no, earlier.name)
		self.assertEqual(letter.references[1].reference_subject, earlier.subject)

		draft = make_letter()
		self.assertRaises(
			frappe.ValidationError,
			make_letter,
			references=[{"reference_doctype": "Outgoing Letter", "reference_name": "OUT-MISSING"}],
		)
		draft.append("references", {"reference_doctype": "Outgoing Letter", "reference_name": draft.name})
		self.assertRaises(frappe.ValidationError, draft.save)

	# --- amounts, parties, templates ----------------------------------------------------------------------------

	def test_amounts_are_document_fields_only(self):
		letter = make_letter(letter_type="Financial Clearance", total_amount=1000, paid_amount=400)
		self.assertEqual(letter.balance_amount, 600)
		self.assertEqual(letter.currency, frappe.get_cached_value("Company", COMPANY, "default_currency"))
		self.assertRaises(
			frappe.ValidationError, make_letter, letter_type="Financial Clearance", paid_amount=-1
		)
		plain = make_letter(total_amount=1000, paid_amount=400)
		self.assertEqual((plain.total_amount, plain.paid_amount, plain.balance_amount), (0, 0, 0))
		approve(letter)
		self.assertFalse(frappe.db.exists("GL Entry", {"voucher_no": letter.name}))

	def test_party_validation(self):
		make_parties()
		letter = make_letter(letter_party_type="Customer", letter_party=CUSTOMER, party_name=None)
		self.assertEqual(letter.party_name, frappe.db.get_value("Customer", CUSTOMER, "customer_name"))
		self.assertRaises(frappe.ValidationError, make_letter, letter_party=CUSTOMER)
		self.assertRaises(
			frappe.ValidationError, make_letter, letter_party_type="Customer", letter_party="No Such Customer"
		)

	def test_template_renders_escaped_and_never_changes(self):
		template = frappe.get_doc(
			{
				"doctype": "Letter Template",
				"template_name": "_Test Escaping Template",
				"letter_type": "Letter",
				"language": "English",
				"subject": "About {{ subject }}",
				"body": "<p>Dear {{ party_name }}</p>",
			}
		).insert()
		result = render_letter_template(
			template.name, {"party_name": "<script>x</script>", "subject": "Site"}
		)
		self.assertEqual(result["subject"], "About Site")
		self.assertIn("&lt;script&gt;", result["body"])
		self.assertNotIn("<script>", result["body"])
		self.assertEqual(frappe.db.get_value("Letter Template", template.name, "body"), template.body)

		broken = frappe.get_doc(
			{
				"doctype": "Letter Template",
				"template_name": "_Test Broken Template",
				"letter_type": "Letter",
				"language": "English",
				"body": "<p>{% if %}</p>",
			}
		)
		self.assertRaises(frappe.ValidationError, broken.insert)

	def test_template_text_is_never_run_as_code(self):
		make_user(USER, "Correspondence User")
		attacks = (
			"{{ frappe.db.sql('select 1') }}",
			"{{ frappe.get_all('User') }}",
			"{{ party_name.__class__ }}",
			"{% for u in frappe.get_all('User') %}{{ u.name }}{% endfor %}",
			"{{&nbsp;frappe.session.user&nbsp;}}",
			"{# x #}",
			"{{ unknown_name }}",
		)
		with self.set_user(USER):
			for text in attacks:
				self.assertRaises(frappe.ValidationError, preview, body=text)
				self.assertRaises(frappe.ValidationError, preview, body="<p>x</p>", subject=text)
			self.assertIn("Example Contracting Co.", preview(body="<p>{{&nbsp;party_name }}</p>"))
		for field in ("subject", "body"):
			template = frappe.get_doc(
				{
					"doctype": "Letter Template",
					"template_name": f"_Test Code In {field}",
					"letter_type": "Letter",
					"language": "English",
					"body": "<p>x</p>",
					field: attacks[0],
				}
			)
			self.assertRaises(frappe.ValidationError, template.insert)

	def test_letter_text_is_always_sanitised(self):
		# a quoted string is valid JSON, which Frappe's own sanitiser skips
		payload = "\"<p>ok</p><img src=x onerror='alert(1)'><script>alert(2)</script>\""
		letter = make_letter(body=payload)
		incoming = make_incoming(summary=payload)
		template = frappe.get_doc(
			{
				"doctype": "Letter Template",
				"template_name": "_Test Sanitised Template",
				"letter_type": "Letter",
				"language": "English",
				"body": payload,
			}
		).insert()
		for text in (letter.body, incoming.summary, template.body, approve(letter).body):
			self.assertIn("<p>ok</p>", text)
			self.assertNotIn("onerror", text)
			self.assertNotIn("<script", text)
		self.assertNotIn("onerror", preview(body=payload))

	def test_plain_fields_and_attachments_print_no_code(self):
		payload = "\"x<img src=x onerror='alert(1)'>\""
		incoming = make_incoming(subject=payload)
		letter = make_letter(subject=payload, cc=payload, attention=payload, in_reply_to=incoming.name)
		self.assertEqual(make_letter(subject="Pipes < 50 mm & fittings").subject, "Pipes < 50 mm & fittings")
		approve(letter)
		for doctype, name in (("Incoming Letter", incoming.name), ("Outgoing Letter", letter.name)):
			self.assertNotIn("onerror", frappe.get_print(doctype, name, print_format="Standard"))
		for attachment in ("x<img src=x onerror='alert(1)'>", "javascript:alert(1)", '/files/a"b.png'):
			self.assertRaises(frappe.ValidationError, make_incoming, attachment=attachment)

	def test_pasted_image_is_kept_as_a_file(self):
		png = (
			"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
		)
		letter = make_letter(body=f'<p>See:</p><img src="data:image/png;base64,{png}">')
		self.assertIn('src="/private/files/', letter.body)
		self.assertTrue(
			frappe.db.exists("File", {"attached_to_doctype": letter.doctype, "attached_to_name": letter.name})
		)

	def test_series_of_an_amended_letter_prints_no_code(self):
		first = make_incoming()
		first.cancel()
		amended = frappe.copy_doc(first)
		amended.docstatus = 0
		amended.amended_from = first.name
		amended.naming_series = "\"x<img src=x onerror='alert(1)'>\""
		amended.insert()
		self.assertNotIn("onerror", amended.naming_series)
		self.assertNotIn(
			"onerror", frappe.get_print("Incoming Letter", amended.name, print_format="Standard")
		)

	def test_template_values_cannot_query_projects(self):
		make_user(USER, "Correspondence User")
		project = frappe.get_doc(
			{"doctype": "Project", "project_name": "_Test Secret Project", "company": COMPANY}
		).insert()
		template = "Payment Claim - English"
		with self.set_user(USER):
			self.assertFalse(frappe.has_permission("Project", "read", project.name))
			for value in ({"name": project.name}, [["name", "=", project.name]]):
				result = render_letter_template(template, {"project": value, "currency": "SAR"})
				self.assertNotIn("Secret", result["subject"] + result["body"])
			result = render_letter_template(template, {"project": project.name, "currency": "SAR"})
			self.assertNotIn("Secret", result["subject"] + result["body"])
			self.assertIn(project.name, result["subject"])
		result = render_letter_template(template, {"project": project.name, "currency": "SAR"})
		self.assertIn("_Test Secret Project", result["subject"])

	def test_placeholder_value_is_not_rendered_again(self):
		template = frappe.db.get_value("Letter Template", {"letter_type": "Letter", "language": "English"})
		result = render_letter_template(template, {"party_name": "{{ company }}", "company": COMPANY})
		self.assertIn("Dear {{ company }}", result["body"])

	def test_subject_is_plain_text(self):
		template = frappe.get_doc(
			{
				"doctype": "Letter Template",
				"template_name": "_Test Subject Template",
				"letter_type": "Letter",
				"language": "English",
				"subject": "Claim - {{ party_name }}",
				"body": "<p>{{ party_name }}</p>",
			}
		).insert()
		result = render_letter_template(template.name, {"party_name": "Roads & Bridges"})
		self.assertEqual(result["subject"], "Claim - Roads & Bridges")
		self.assertEqual(result["body"], "<p>Roads &amp; Bridges</p>")

	def test_letter_head_follows_the_company(self):
		names = []
		for company in (COMPANY, "_Test Company"):
			name = f"_Test Letter Head {company}"
			if not frappe.db.exists("Letter Head", name):
				frappe.get_doc(
					{"doctype": "Letter Head", "letter_head_name": name, "source": "HTML", "content": "x"}
				).insert()
			frappe.db.set_value("Company", company, "default_letter_head", name)
			frappe.clear_document_cache("Company", company)
			names.append(name)
		letter = make_letter()
		self.assertEqual(letter.letter_head, names[0])
		letter.company = "_Test Company"
		letter.save()
		self.assertEqual(letter.letter_head, names[1])
		self.assertEqual(make_letter(letter_head=names[1]).letter_head, names[1])

		# the letters above ignored the site's default letter head, which Frappe fills in; an amendment keeps its own
		site_default = frappe.defaults.get_user_default("letter_head")
		self.assertNotIn(site_default, (None, names[0]))
		first = approve(make_letter())
		first.db_set("letter_head", site_default)
		first.reload()
		amended = frappe.copy_doc(apply_workflow(first.as_dict(), "Cancel"))
		amended.update({"docstatus": 0, "amended_from": first.name})
		amended.insert()
		self.assertEqual(amended.letter_head, site_default)

	def test_cancelled_letter_can_be_amended(self):
		# the Desk's Amend, like copy_doc, copies the no-copy fields too
		first = approve(make_letter())
		mark_sent(first.name, "Courier")
		first.reload()
		amended = frappe.copy_doc(apply_workflow(first.as_dict(), "Cancel"))
		amended.update({"docstatus": 0, "amended_from": first.name})
		amended.insert()
		self.assertEqual((amended.status, amended.workflow_state), ("Draft", "Draft"))
		self.assertFalse(amended.verification_token or amended.sent_via or amended.sent_on)
		amended = approve(amended)
		self.assertEqual(amended.status, "Issued")
		self.assertNotEqual(amended.verification_token, first.verification_token)

	def test_one_default_template_per_type_and_language(self):
		names = []
		for i in range(2):
			names.append(
				frappe.get_doc(
					{
						"doctype": "Letter Template",
						"template_name": f"_Test Default Template {i}",
						"letter_type": "Acknowledgement",
						"language": "English",
						"is_default": 1,
						"body": "<p>{{ party_name }}</p>",
					}
				)
				.insert()
				.name
			)
		defaults = frappe.get_all(
			"Letter Template",
			filters={"letter_type": "Acknowledgement", "language": "English", "is_default": 1},
			pluck="name",
		)
		self.assertEqual(defaults, [names[1]])

	# --- reminders ----------------------------------------------------------------------------------------------

	def test_reply_reminders_are_standard_notifications(self):
		due_soon = make_incoming(reply_required=1, reply_due_date=add_days(nowdate(), 2))
		overdue = make_incoming(reply_required=1, reply_due_date=add_days(nowdate(), -1))
		draft = make_incoming(submit=False, reply_required=1, reply_due_date=add_days(nowdate(), 2))

		soon = frappe.get_doc("Notification", REPLY_DUE_SOON)
		late = frappe.get_doc("Notification", REPLY_OVERDUE)
		self.assertEqual((soon.event, soon.days_in_advance), ("Days Before", 2))
		self.assertEqual((late.event, late.days_in_advance), ("Days After", 1))
		for notification in (soon, late):
			self.assertEqual(notification.channel, "System Notification")
			self.assertEqual(notification.date_changed, "reply_due_date")
			self.assertEqual(
				{r.receiver_by_document_field or r.receiver_by_role for r in notification.recipients},
				{"owner", "Correspondence Manager"},
			)

		def due(notification):
			return {doc.name for doc in notification.get_documents_for_today()}

		self.assertIn(due_soon.name, due(soon))
		self.assertNotIn(draft.name, due(soon))
		self.assertIn(overdue.name, due(late))

		# a replied letter is not reminded
		reply = make_reply(overdue.name)
		reply.body = "<p>Reply.</p>"
		reply.insert()
		approve(reply)
		self.assertNotIn(overdue.name, due(late))

	# --- email and summary ----------------------------------------------------------------------------------------

	def test_email_from_letter_marks_it_sent(self):
		letter = approve(make_letter())
		frappe.get_doc(
			{
				"doctype": "Communication",
				"communication_type": "Communication",
				"communication_medium": "Email",
				"sent_or_received": "Sent",
				"subject": letter.subject,
				"recipients": "party@example.com",
				"reference_doctype": "Outgoing Letter",
				"reference_name": letter.name,
			}
		).insert(ignore_permissions=True)
		letter.reload()
		self.assertEqual(letter.status, "Sent")
		self.assertEqual(letter.sent_via, "Email")
		self.assertEqual(letter.received_by, "party@example.com")

	def test_email_copy_keeps_the_delivery_record(self):
		letter = approve(make_letter())
		mark_sent(letter.name, "By Hand", "2026-12-01 10:00:00", "Ahmed")
		frappe.get_doc(
			{
				"doctype": "Communication",
				"communication_type": "Communication",
				"communication_medium": "Email",
				"sent_or_received": "Sent",
				"subject": letter.subject,
				"recipients": "colleague@example.com",
				"reference_doctype": "Outgoing Letter",
				"reference_name": letter.name,
			}
		).insert(ignore_permissions=True)
		letter.reload()
		self.assertEqual((letter.sent_via, letter.received_by), ("By Hand", "Ahmed"))
		self.assertEqual(str(letter.sent_on), "2026-12-01 10:00:00")

	def test_undone_email_is_not_a_delivery(self):
		letter = approve(make_letter())
		email = frappe.get_doc(
			{
				"doctype": "Communication",
				"communication_type": "Communication",
				"communication_medium": "Email",
				"sent_or_received": "Sent",
				"subject": letter.subject,
				"recipients": "wrong@example.com",
				"reference_doctype": "Outgoing Letter",
				"reference_name": letter.name,
			}
		).insert(ignore_permissions=True)
		letter.reload()
		self.assertEqual(letter.status, "Sent")
		second = frappe.copy_doc(email)
		second.recipients = "right@example.com"
		second.insert(ignore_permissions=True)
		email.delete(ignore_permissions=True)
		letter.reload()
		self.assertEqual((letter.status, letter.received_by), ("Sent", "right@example.com"))
		second.delete(ignore_permissions=True)
		letter.reload()
		self.assertEqual((letter.status, letter.sent_via, letter.sent_on), ("Issued", None, None))
		self.assertIsNone(letter.received_by)

	def test_cited_letter_can_be_cancelled(self):
		first = approve(make_letter())
		second = approve(
			make_letter(references=[{"reference_doctype": "Outgoing Letter", "reference_name": first.name}])
		)
		apply_workflow(first.as_dict(), "Cancel")
		self.assertEqual(frappe.db.get_value("Outgoing Letter", first.name, "status"), "Cancelled")
		# the letter that cites it is still delivered and filed
		mark_sent(second.name, "Courier")
		archive(second.name)
		self.assertEqual(frappe.db.get_value("Outgoing Letter", second.name, "status"), "Archived")

	def test_print_shows_paid_and_balance_only_when_paid(self):
		certificate = make_letter(letter_type="Salary Certificate", total_amount=10000)
		clearance = make_letter(letter_type="Financial Clearance", total_amount=1000, paid_amount=400)
		printed = frappe.get_print("Outgoing Letter", certificate.name, print_format="Outgoing Letter")
		self.assertEqual(printed.count('<td class="k">'), 1)
		printed = frappe.get_print("Outgoing Letter", clearance.name, print_format="Outgoing Letter")
		self.assertEqual(printed.count('<td class="k">'), 3)

	def test_correspondence_user_records_the_delivery(self):
		make_user(USER, "Correspondence User")
		draft = make_letter()
		letter = approve(make_letter())
		hidden = frappe.get_doc(
			{"doctype": "File", "file_name": "hidden.txt", "content": "hidden letter copy", "is_private": 1}
		).insert()
		with self.set_user(USER):
			self.assertFalse(frappe.has_permission("Outgoing Letter", "submit", letter.name))
			mark_sent(letter.name, "Courier")
			own = frappe.get_doc(
				{"doctype": "File", "file_name": "signed.txt", "content": "signed copy", "is_private": 1}
			).insert()
			attach_signed_copy(letter.name, own.file_url)
			self.assertRaises(frappe.PermissionError, attach_signed_copy, letter.name, hidden.file_url)
			self.assertRaises(
				frappe.PermissionError, attach_signed_copy, letter.name, "/private/files/no.txt"
			)
			self.assertRaises(frappe.ValidationError, mark_sent, letter.name, "Pigeon")
			self.assertRaises(frappe.ValidationError, mark_sent, draft.name, "Courier")
			archive(letter.name)
		letter.reload()
		self.assertEqual((letter.status, letter.sent_via, letter.docstatus), ("Archived", "Courier", 1))
		self.assertEqual(letter.signed_copy, own.file_url)
		with self.set_user("Guest"):
			self.assertRaises(frappe.PermissionError, archive, letter.name)

	def test_open_incoming_letter_does_not_lose_the_reply(self):
		incoming = make_incoming()
		open_form = frappe.get_doc("Incoming Letter", incoming.name)
		reply = make_reply(incoming.name)
		reply.body = "<p>Reply.</p>"
		reply.insert()
		approve(reply)
		open_form.reply_required = 1
		open_form.reply_due_date = add_days(nowdate(), 5)
		open_form.save()
		open_form.reload()
		self.assertEqual((open_form.status, open_form.reply_letter), ("Replied", reply.name))

	def test_awaiting_reply_lists_only_letters_that_need_one(self):
		make_incoming()
		overdue = make_incoming(reply_required=1, reply_due_date="2020-01-01")
		rows = api.get_summary(limit=50)["incoming"]["awaiting_reply"]
		self.assertEqual(rows[0].name, overdue.name)
		self.assertTrue(all(row.reply_due_date for row in rows))

	def test_summary_is_read_only(self):
		approve(make_letter())
		make_incoming()
		summary = api.get_summary(limit=5)
		self.assertIn("Issued", summary["outgoing"]["by_status"])
		self.assertIn("Received", summary["incoming"]["by_status"])
		self.assertTrue(summary["outgoing"]["latest"][0]["name"])
		with self.set_user("Guest"):
			self.assertRaises(frappe.PermissionError, api.get_summary)


class TestLetterPortal(ERPNextTestSuite):
	def setUp(self):
		make_company()
		make_defaults()
		make_parties()
		make_portal_user()

	def test_routes_and_menu(self):
		self.assertIn({"from_route": "/letters", "to_route": "Outgoing Letter"}, hooks.website_route_rules)
		self.assertIn(
			{"from_route": "/received-letters", "to_route": "Incoming Letter"}, hooks.website_route_rules
		)
		self.assertEqual(
			{item["route"] for item in hooks.standard_portal_menu_items}, {"/letters", "/received-letters"}
		)
		for doctype in ("Outgoing Letter", "Incoming Letter"):
			context = portal.list_context(doctype)
			self.assertIs(context["get_list"], portal.get_letter_list)

	def test_portal_user_sees_only_own_registered_letters(self):
		own = approve(make_letter(letter_party_type="Customer", letter_party=CUSTOMER, party_name=None))
		own_draft = make_letter(letter_party_type="Customer", letter_party=CUSTOMER, party_name=None)
		other = approve(make_letter())
		theirs = make_incoming(letter_party_type="Customer", letter_party=CUSTOMER, party_name=None)
		not_theirs = make_incoming()

		with self.set_user(PORTAL_USER):
			self.assertEqual(portal.get_user_parties(), [("Customer", CUSTOMER)])
			outgoing = {row.name for row in portal.get_letter_list("Outgoing Letter")}
			self.assertIn(own.name, outgoing)
			self.assertNotIn(own_draft.name, outgoing)
			self.assertNotIn(other.name, outgoing)
			incoming = {row.name for row in portal.get_letter_list("Incoming Letter")}
			self.assertIn(theirs.name, incoming)
			self.assertNotIn(not_theirs.name, incoming)

			self.assertTrue(portal.has_website_permission(own, "read", PORTAL_USER))
			# their own letter is listed, but our record of it (summary, reply date) never opens
			self.assertFalse(portal.has_website_permission(theirs, "read", PORTAL_USER))
			self.assertRaises(frappe.PermissionError, validate_print_permission, theirs)
			self.assertFalse(portal.has_website_permission(own, "write", PORTAL_USER))
			self.assertFalse(portal.has_website_permission(own_draft, "read", PORTAL_USER))
			self.assertFalse(portal.has_website_permission(other, "read", PORTAL_USER))

			# the approved letter print opens for its own party only
			validate_print_permission(own)
			self.assertRaises(frappe.PermissionError, validate_print_permission, other)

		with self.set_user("Guest"):
			self.assertEqual(portal.get_user_parties(), [])
			self.assertEqual(portal.get_letter_list("Outgoing Letter"), [])


def make_portal_user():
	if not frappe.db.exists("User", PORTAL_USER):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": PORTAL_USER,
				"first_name": "Portal Client",
				"user_type": "Website User",
				"send_welcome_email": 0,
			}
		).insert(ignore_permissions=True)
	customer = frappe.get_doc("Customer", CUSTOMER)
	if PORTAL_USER not in {row.user for row in customer.get("portal_users") or []}:
		customer.append("portal_users", {"user": PORTAL_USER})
		customer.save(ignore_permissions=True)
