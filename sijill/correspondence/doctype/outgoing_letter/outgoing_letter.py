# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import json

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import make_autoname
from frappe.utils import flt, now_datetime

from sijill.correspondence.utils import (
	get_template_context,
	render_text,
	set_company,
	validate_party,
)

REFERENCE_DATE_FIELD = {"Outgoing Letter": "letter_date", "Incoming Letter": "received_on"}
# the number printed on a Ref: line: our official number, or the sender's number on their letter
REFERENCE_NO_FIELD = {"Outgoing Letter": "letter_no", "Incoming Letter": "their_reference_no"}


class OutgoingLetter(Document):
	def validate(self):
		set_company(self)
		validate_party(self)
		self.validate_letter_type()
		self.validate_reply_to()
		self.set_reference_details()
		self.set_amounts()
		self.set_status()

	def before_submit(self):
		"""The official number is taken only now, on approval, so drafts and rejected letters never use one and
		the series has no gaps. The counter moves in the same transaction as the submit."""
		if not self.letter_no:
			self.letter_no = make_autoname(self.naming_series, doc=self)
		if not self.verification_token:
			self.verification_token = frappe.generate_hash(length=32)

	def on_trash(self):
		"""An approved letter keeps its number for good: it can be cancelled, never deleted."""
		if self.docstatus != 0 or self.letter_no:
			frappe.throw(
				_("Letter {0} was approved and keeps its number. Cancel it instead of deleting it.").format(
					self.letter_no or self.name
				),
				frappe.PermissionError,
			)

	def before_update_after_submit(self):
		if self.sent_via and not self.sent_on:
			self.sent_on = now_datetime()
		self.set_status()

	def on_submit(self):
		self.set_status(update=True)
		self.update_incoming_letter()

	def on_cancel(self):
		self.set_status(update=True)
		self.update_incoming_letter(cancelled=True)

	def validate_letter_type(self):
		if frappe.db.get_value("Letter Type", self.letter_type, "disabled"):
			frappe.throw(_("Letter Type {0} is disabled.").format(_(self.letter_type)))
		self.has_amounts = frappe.db.get_value("Letter Type", self.letter_type, "has_amounts") or 0

	def validate_reply_to(self):
		if not self.in_reply_to:
			return
		incoming = frappe.db.get_value(
			"Incoming Letter",
			self.in_reply_to,
			["docstatus", "company", "their_reference_no", "their_letter_date"],
			as_dict=True,
		)
		if not incoming or incoming.docstatus == 2:
			frappe.throw(_("Incoming Letter {0} is cancelled or does not exist.").format(self.in_reply_to))
		if incoming.company != self.company:
			frappe.throw(_("Incoming Letter {0} belongs to another company.").format(self.in_reply_to))
		self.their_reference = incoming.their_reference_no
		self.their_letter_date = incoming.their_letter_date

	def set_reference_details(self):
		for row in self.references:
			if row.reference_doctype not in REFERENCE_DATE_FIELD:
				frappe.throw(
					_("Row {0}: a reference must be an Outgoing or Incoming Letter.").format(row.idx)
				)
			if row.reference_doctype == self.doctype and row.reference_name == self.name:
				frappe.throw(_("Row {0}: a letter cannot refer to itself.").format(row.idx))
			ref = frappe.db.get_value(
				row.reference_doctype,
				row.reference_name,
				[
					"subject",
					REFERENCE_DATE_FIELD[row.reference_doctype],
					REFERENCE_NO_FIELD[row.reference_doctype],
					"docstatus",
					"company",
				],
				as_dict=True,
			)
			if not ref or ref.docstatus == 2:
				frappe.throw(
					_("Row {0}: {1} {2} is cancelled or does not exist.").format(
						row.idx, _(row.reference_doctype), row.reference_name
					)
				)
			if ref.company != self.company:
				frappe.throw(
					_("Row {0}: {1} belongs to another company.").format(row.idx, row.reference_name)
				)
			frappe.has_permission(row.reference_doctype, "read", row.reference_name, throw=True)
			row.reference_subject = ref.subject
			row.reference_date = ref.get(REFERENCE_DATE_FIELD[row.reference_doctype])
			row.reference_no = ref.get(REFERENCE_NO_FIELD[row.reference_doctype]) or row.reference_name

	def set_amounts(self):
		"""Amounts are document fields only (clearances, claims): no ledger entry is ever made."""
		if not self.has_amounts:
			self.total_amount = self.paid_amount = self.balance_amount = 0
			return
		if not self.currency:
			self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		for field in ("total_amount", "paid_amount"):
			if flt(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be negative.").format(_(self.meta.get_label(field))))
		self.balance_amount = flt(self.total_amount) - flt(self.paid_amount)

	def get_status(self):
		if self.docstatus == 0:
			return "Draft"
		if self.docstatus == 2:
			return "Cancelled"
		if self.archived:
			return "Archived"
		if self.sent_via or self.sent_on:
			return "Sent"
		return "Issued"

	def set_status(self, update=False):
		status = self.get_status()
		if update:
			self.db_set("status", status, update_modified=False)
		else:
			self.status = status

	def update_incoming_letter(self, cancelled=False):
		if not self.in_reply_to:
			return
		incoming = frappe.get_doc("Incoming Letter", self.in_reply_to)
		if incoming.docstatus != 1:
			return
		if cancelled:
			if incoming.reply_letter != self.name:
				return
			other = frappe.db.get_value(
				"Outgoing Letter",
				{"in_reply_to": incoming.name, "docstatus": 1, "name": ("!=", self.name)},
				"name",
				order_by="letter_date desc, creation desc",
			)
			incoming.db_set("reply_letter", other, update_modified=False)
		elif not incoming.reply_letter:
			incoming.db_set("reply_letter", self.name, update_modified=False)
		incoming.set_status(update=True)


def _parse(letter):
	if isinstance(letter, str):
		letter = json.loads(letter)
	return letter or {}


@frappe.whitelist()
def render_letter_template(template: str, letter: str | dict | None = None) -> dict:
	"""Render a Letter Template with the values of the letter being written. Returns the text only: the caller
	copies it into the letter, where it can be edited. The template is never changed."""
	frappe.has_permission("Letter Template", "read", template, throw=True)
	tpl = frappe.get_doc("Letter Template", template)
	if tpl.disabled:
		frappe.throw(_("Letter Template {0} is disabled.").format(template))
	context = get_template_context(_parse(letter))
	return {"subject": render_text(tpl.subject, context), "body": render_text(tpl.body, context)}


@frappe.whitelist()
def get_default_template(letter_type: str, language: str) -> str | None:
	frappe.has_permission("Letter Template", "read", throw=True)
	return frappe.db.get_value(
		"Letter Template",
		{"letter_type": letter_type, "language": language, "is_default": 1, "disabled": 0},
		"name",
	)
