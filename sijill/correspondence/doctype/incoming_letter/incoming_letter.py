# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.mapper import get_mapped_doc

from sijill.correspondence.incoming_email import add_to_timeline, is_on_timeline
from sijill.correspondence.utils import sanitize_fields, set_company, validate_party


class IncomingLetter(Document):
	def before_insert(self):
		"""Amend copies every field, also the no-copy ones: a new letter is not answered or closed yet."""
		self.reply_letter = None
		self.closed = 0
		# an email has one active letter: it may have been registered again after this one was cancelled
		if self.communication and frappe.db.exists(
			"Incoming Letter", {"communication": self.communication, "docstatus": ("<", 2)}
		):
			self.communication = None

	def after_insert(self):
		"""The email of the letter this one amends shows on this letter's timeline too."""
		if self.amended_from and self.communication and self.may_take_email_of_amended_letter():
			add_to_timeline(frappe.get_doc("Communication", self.communication), self.name)

	def may_take_email_of_amended_letter(self):
		return is_on_timeline(self.communication, self.amended_from) and frappe.has_permission(
			"Incoming Letter", "read", self.amended_from
		)

	def validate_communication(self):
		"""The timeline shows the whole email, so a letter takes only an email the user may read, or the one of the
		letter it amends."""
		if not self.communication or not self.has_value_changed("communication"):
			return
		if self.amended_from and self.may_take_email_of_amended_letter():
			return
		if not frappe.has_permission("Communication", "read", self.communication):
			frappe.throw(
				_("{0} {1} does not exist or you do not have access to it.").format(
					_("Communication"), self.communication
				),
				frappe.PermissionError,
			)

	def validate(self):
		self.validate_communication()
		sanitize_fields(self)
		set_company(self)
		validate_party(self)
		if self.letter_type and frappe.db.get_value("Letter Type", self.letter_type, "disabled"):
			frappe.throw(_("Letter Type {0} is disabled.").format(_(self.letter_type)))
		if not self.reply_required:
			self.reply_due_date = None
		self.set_status()

	def before_update_after_submit(self):
		# written by the Outgoing Letter that answers this one, so a form opened before that must not clear it
		self.reply_letter = frappe.db.get_value(self.doctype, self.name, "reply_letter")
		if not self.reply_required:
			self.reply_due_date = None
		self.set_status()

	def on_trash(self):
		"""A registered letter keeps its number for good: it can be cancelled, never deleted."""
		if self.docstatus != 0:
			frappe.throw(
				_("Letter {0} is registered and keeps its number. Cancel it instead of deleting it.").format(
					self.name
				),
				frappe.PermissionError,
			)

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


@frappe.whitelist(methods=["POST"])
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
				],
			}
		},
		target_doc,
		postprocess,
	)


def get_list_context(context=None):
	"""The /received-letters portal page (see sijill.correspondence.portal)."""
	from sijill.correspondence.portal import list_context

	return list_context("Incoming Letter")
