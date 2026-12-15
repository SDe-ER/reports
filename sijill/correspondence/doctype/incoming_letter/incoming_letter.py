# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc
from frappe.model.naming import make_autoname

from sijill.correspondence.utils import set_company, validate_party


class IncomingLetter(Document):
	def validate(self):
		set_company(self)
		validate_party(self)
		if self.letter_type and frappe.db.get_value("Letter Type", self.letter_type, "disabled"):
			frappe.throw(_("Letter Type {0} is disabled.").format(_(self.letter_type)))
		self.reset_reminder()
		self.set_status()

	def before_submit(self):
		"""Like a voucher book: the registration number is taken only when the letter is registered, in the same
		transaction, so drafts never use one and the series has no gaps."""
		if not self.registration_no:
			self.registration_no = make_autoname(self.naming_series, doc=self)

	def before_update_after_submit(self):
		self.reset_reminder()
		self.set_status()

	def on_trash(self):
		"""A registered letter keeps its number for good: it can be cancelled, never deleted."""
		if self.docstatus != 0 or self.registration_no:
			frappe.throw(
				_("Letter {0} is registered and keeps its number. Cancel it instead of deleting it.").format(
					self.registration_no or self.name
				),
				frappe.PermissionError,
			)

	def reset_reminder(self):
		"""A new due date (or no reply needed any more) starts the reminders again."""
		if not self.reply_required:
			self.reply_due_date = None
		before = self.get_doc_before_save()
		if not before or before.reply_due_date != self.reply_due_date or not self.reply_required:
			self.reminder_stage = None

	def on_submit(self):
		self.set_status(update=True)

	def on_cancel(self):
		self.set_status(update=True)

	def get_status(self):
		if self.docstatus == 0:
			return "Draft"
		if self.docstatus == 2:
			return "Cancelled"
		if self.closed:
			return "Closed"
		if self.reply_letter:
			return "Replied"
		return "Received"

	def set_status(self, update=False):
		status = self.get_status()
		if update:
			self.db_set("status", status, update_modified=False)
		else:
			self.status = status


@frappe.whitelist()
def make_reply(source_name: str, target_doc=None):
	"""A new Outgoing Letter that answers this letter: same party, company and project, subject "Re: ...",
	their reference and date, and a link back."""

	def postprocess(source, target):
		target.in_reply_to = source.name
		target.their_reference = source.their_reference_no
		target.their_letter_date = source.their_letter_date
		if frappe.db.exists("Letter Type", "Reply to Letter"):
			target.letter_type = "Reply to Letter"
		lang = "ar" if target.language == "Arabic" else "en"
		target.subject = _("Re: {0}", lang=lang).format(source.subject)

	return get_mapped_doc(
		"Incoming Letter",
		source_name,
		{
			"Incoming Letter": {
				"doctype": "Outgoing Letter",
				"validation": {"docstatus": ["=", 1]},
				"field_no_map": [
					"naming_series",
					"registration_no",
					"status",
					"letter_type",
					"subject",
					"summary",
					"attachment",
					"amended_from",
					"closed",
					"reply_letter",
					"reply_required",
					"reply_due_date",
					"reminder_stage",
				],
			}
		},
		target_doc,
		postprocess,
	)
