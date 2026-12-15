# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import re
from unittest.mock import MagicMock, patch

import frappe
from erpnext.tests.utils import ERPNextTestSuite
from frappe.model.workflow import WorkflowTransitionError, apply_workflow
from frappe.utils import add_days, nowdate

from sijill.correspondence import api, portal, reminders, verify
from sijill.correspondence.doctype.incoming_letter.incoming_letter import make_reply
from sijill.correspondence.doctype.outgoing_letter.outgoing_letter import render_letter_template
from sijill.correspondence.setup import WORKFLOW, make_defaults
from sijill.sijill.report.ksa_vat_return.test_ksa_vat_return import (
	COMPANY,
	CUSTOMER,
	make_company,
	make_item,
	make_parties,
	make_sales_invoice,
	make_vat_accounts,
)

CLIENT_EMAIL = "client.portal@example.com"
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


def serial(letter_no):
	return int(letter_no.rsplit("-", 1)[1])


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

	def test_number_is_given_on_approval_without_gaps(self):
		first = make_letter()
		second = make_letter()
		rejected = make_letter()
		for letter in (first, second, rejected):
			self.assertTrue(letter.name.startswith("OUT-DRAFT-"))
			self.assertFalse(letter.letter_no)

		# approved out of order: the number follows the approval, not the draft
		second = approve(second)
		first = approve(first)
		self.assertEqual(serial(first.letter_no), serial(second.letter_no) + 1)

		# a rejected letter never takes a number
		apply_workflow(rejected.as_dict(), "Send for Approval")
		rejected = frappe.get_doc("Outgoing Letter", apply_workflow(rejected.as_dict(), "Reject").name)
		self.assertEqual(rejected.workflow_state, "Rejected")
		self.assertFalse(rejected.letter_no)

		third = approve(make_letter())
		self.assertEqual(serial(third.letter_no), serial(first.letter_no) + 1)
		self.assertEqual(third.status, "Issued")
		self.assertEqual(third.workflow_state, "Approved")

	def test_from_scratch_letter_uses_the_same_series(self):
		template = frappe.db.get_value("Letter Template", {"letter_type": "Letter", "language": "English"})
		templated = make_letter(letter_template=template)
		if template:
			templated.body = render_letter_template(template, templated.as_dict())["body"]
			templated.save()
		templated = approve(templated)
		scratch = approve(make_letter(body="<p>No template at all.</p>"))
		self.assertEqual(templated.letter_no.rsplit("-", 1)[0], scratch.letter_no.rsplit("-", 1)[0])
		self.assertEqual(serial(scratch.letter_no), serial(templated.letter_no) + 1)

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

	def test_incoming_letter_is_numbered_on_registration(self):
		draft = make_incoming(submit=False)
		self.assertTrue(draft.name.startswith("IN-DRAFT-"))
		self.assertFalse(draft.registration_no)
		frappe.delete_doc("Incoming Letter", draft.name)
		first = make_incoming()
		second = make_incoming()
		self.assertTrue(first.registration_no)
		self.assertEqual(serial(second.registration_no), serial(first.registration_no) + 1)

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
		self.assertNotIn(letter.letter_no, verify.verification_url(letter.verification_token))
		self.assertTrue(
			verify.sijill_letter_qr(letter.verification_token).startswith("data:image/svg+xml;base64,")
		)

		found = verify.get_verified_letter(letter.verification_token)
		self.assertEqual(found["letter_no"], letter.letter_no)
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
		self.assertEqual(letter.references[1].reference_no, earlier.letter_no)
		self.assertEqual(letter.references[1].reference_subject, earlier.subject)

		draft = make_letter()
		self.assertRaises(
			frappe.ValidationError,
			make_letter,
			references=[{"reference_doctype": "Outgoing Letter", "reference_name": "OUT-DRAFT-MISSING"}],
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

	def test_reply_reminders(self):
		make_user(MANAGER, "Correspondence Manager")
		incoming = make_incoming(reply_required=1, reply_due_date=add_days(nowdate(), 1))

		def logs():
			return frappe.db.count(
				"Notification Log",
				{"for_user": MANAGER, "document_type": "Incoming Letter", "document_name": incoming.name},
			)

		reminders.send_reply_reminders()
		self.assertEqual(frappe.db.get_value("Incoming Letter", incoming.name, "reminder_stage"), "Due Soon")
		self.assertEqual(logs(), 1)
		reminders.send_reply_reminders()
		self.assertEqual(logs(), 1)

		frappe.db.set_value("Incoming Letter", incoming.name, "reply_due_date", add_days(nowdate(), -1))
		reminders.send_reply_reminders()
		self.assertEqual(frappe.db.get_value("Incoming Letter", incoming.name, "reminder_stage"), "Overdue")
		self.assertEqual(logs(), 2)

		# a new due date starts the reminders again
		incoming.reload()
		incoming.reply_due_date = add_days(nowdate(), 10)
		incoming.save()
		self.assertFalse(incoming.reminder_stage)

		# a replied letter is not reminded
		reply = make_reply(incoming.name)
		reply.body = "<p>Reply.</p>"
		reply.insert()
		approve(reply)
		frappe.db.set_value("Incoming Letter", incoming.name, "reply_due_date", add_days(nowdate(), -1))
		reminders.send_reply_reminders()
		self.assertEqual(logs(), 2)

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

	def test_summary_is_read_only(self):
		approve(make_letter())
		make_incoming()
		summary = api.get_summary(limit=5)
		self.assertIn("Issued", summary["outgoing"]["by_status"])
		self.assertIn("Received", summary["incoming"]["by_status"])
		self.assertTrue(summary["outgoing"]["latest"][0]["letter_no"])
		with self.set_user("Guest"):
			self.assertRaises(frappe.PermissionError, api.get_summary)


class TestClientPortal(ERPNextTestSuite):
	def setUp(self):
		make_company()
		make_defaults()
		make_vat_accounts()
		make_parties()
		make_item()
		make_contact()
		frappe.db.set_single_value(
			"Correspondence Settings",
			{
				"portal_enabled": 1,
				"show_invoices": 1,
				"sales_invoice_print_format": frappe.db.get_value(
					"Print Format", {"doc_type": "Sales Invoice"}
				),
				"code_valid_minutes": 10,
				"session_minutes": 60,
			},
		)
		frappe.clear_document_cache("Correspondence Settings", "Correspondence Settings")
		frappe.cache.delete_value(f"sijill_portal_requests:{portal._digest(CLIENT_EMAIL)}")
		frappe.cache.delete_value(portal._code_key(CLIENT_EMAIL))

	def request_code(self, email=CLIENT_EMAIL):
		with patch("frappe.sendmail") as sendmail:
			answer = portal.request_code(email)
		code = None
		if sendmail.called:
			code = re.search(r"(\d{6})", sendmail.call_args.kwargs["subject"]).group(1)
		return answer, code

	def test_portal_is_off_until_enabled(self):
		frappe.db.set_single_value("Correspondence Settings", "portal_enabled", 0)
		frappe.clear_document_cache("Correspondence Settings", "Correspondence Settings")
		self.assertRaises(frappe.PermissionError, portal.request_code, CLIENT_EMAIL)

	def test_find_parties(self):
		self.assertIn(("Customer", CUSTOMER), portal.find_parties("  Client.Portal@Example.com "))
		self.assertEqual(portal.find_parties("nobody@example.com"), [])
		self.assertEqual(portal.find_parties("not an email"), [])

	def test_same_answer_whether_or_not_the_email_is_on_file(self):
		known, code = self.request_code()
		unknown, no_code = self.request_code("nobody@example.com")
		self.assertEqual(known, unknown)
		self.assertTrue(code)
		self.assertIsNone(no_code)
		stored = frappe.cache.get_value(portal._code_key(CLIENT_EMAIL))
		self.assertNotIn(code, str(stored))

	def test_requests_per_email_are_limited(self):
		for _i in range(portal.MAX_REQUESTS_PER_EMAIL):
			self.assertTrue(self.request_code()[1])
		self.assertIsNone(self.request_code()[1])

	def test_wrong_codes_lock_the_code(self):
		_answer, code = self.request_code()
		wrong = f"{(int(code) + 1) % 1_000_000:06d}"
		for _i in range(portal.MAX_ATTEMPTS):
			self.assertRaises(frappe.AuthenticationError, portal.verify_code, CLIENT_EMAIL, wrong)
		self.assertRaises(frappe.AuthenticationError, portal.verify_code, CLIENT_EMAIL, code)

	def test_sign_in_and_see_only_own_sent_documents(self):
		_answer, code = self.request_code()
		cookies = MagicMock()
		with patch.object(frappe.local, "cookie_manager", cookies, create=True):
			self.assertEqual(portal.verify_code(CLIENT_EMAIL, code), {"ok": True})
		args = cookies.set_cookie.call_args
		self.assertEqual(args.args[0], portal.COOKIE)
		self.assertTrue(args.kwargs["httponly"])
		session = frappe.cache.get_value(portal._session_key(args.args[1]))
		self.assertIn(("Customer", CUSTOMER), [tuple(p) for p in session["parties"]])
		# the code works once only
		self.assertRaises(frappe.AuthenticationError, portal.verify_code, CLIENT_EMAIL, code)

		own = approve(make_letter(letter_party_type="Customer", letter_party=CUSTOMER, party_name=None))
		own_draft = make_letter(letter_party_type="Customer", letter_party=CUSTOMER, party_name=None)
		other = approve(make_letter())
		emailed = make_sales_invoice(rate=1000)
		not_emailed = make_sales_invoice(rate=500)
		frappe.get_doc(
			{
				"doctype": "Communication",
				"communication_type": "Communication",
				"communication_medium": "Email",
				"sent_or_received": "Sent",
				"subject": emailed.name,
				"recipients": CLIENT_EMAIL,
				"reference_doctype": "Sales Invoice",
				"reference_name": emailed.name,
			}
		).insert(ignore_permissions=True)

		with patch("sijill.correspondence.portal.get_session", return_value=session):
			data = portal.get_portal_data()
			self.assertRaises(frappe.PermissionError, portal.download_pdf, "Outgoing Letter", other.name)
			self.assertRaises(frappe.PermissionError, portal.download_pdf, "Sales Invoice", not_emailed.name)
			self.assertRaises(frappe.PermissionError, portal.download_pdf, "Customer", CUSTOMER)

		letters = {row["name"] for row in data["letters"]}
		self.assertIn(own.name, letters)
		self.assertNotIn(own_draft.name, letters)
		self.assertNotIn(other.name, letters)

		invoices = {row["name"]: row for row in data["invoices"]}
		self.assertIn(emailed.name, invoices)
		self.assertNotIn(not_emailed.name, invoices)
		row = invoices[emailed.name]
		self.assertEqual(row["state"], "due")
		self.assertEqual(row["paid"], 0)
		self.assertEqual(row["outstanding"], row["total"])
		# the totals are on the emailed invoices only
		total = next(t for t in data["totals"] if t["currency"] == emailed.currency)
		self.assertEqual(
			total["invoiced"], sum(r["total"] for r in data["invoices"] if r["currency"] == emailed.currency)
		)
		self.assertEqual(total["paid"], total["invoiced"] - total["outstanding"])

		with patch("sijill.correspondence.portal.get_session", return_value=None):
			self.assertRaises(frappe.AuthenticationError, portal.get_portal_data)

	def test_payment_state(self):
		today = nowdate()
		row = lambda **v: frappe._dict({"outstanding_amount": 0, "due_date": today, "is_return": 0, **v})  # noqa: E731
		self.assertEqual(portal.payment_state(row(), 100), "paid")
		self.assertEqual(portal.payment_state(row(outstanding_amount=100), 100), "due")
		self.assertEqual(portal.payment_state(row(outstanding_amount=40), 100), "partly_paid")
		self.assertEqual(
			portal.payment_state(row(outstanding_amount=40, due_date=add_days(today, -1)), 100), "overdue"
		)
		self.assertEqual(portal.payment_state(row(outstanding_amount=-100, is_return=1), -100), "credit_note")


def make_contact():
	if frappe.db.exists("Contact Email", {"email_id": CLIENT_EMAIL}):
		return
	frappe.get_doc(
		{
			"doctype": "Contact",
			"first_name": "Portal Client",
			"email_ids": [{"email_id": CLIENT_EMAIL, "is_primary": 1}],
			"links": [{"link_doctype": "Customer", "link_name": CUSTOMER}],
		}
	).insert(ignore_permissions=True)
