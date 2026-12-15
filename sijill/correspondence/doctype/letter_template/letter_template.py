# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import sanitize_html

from sijill.correspondence.utils import (
	PLACEHOLDERS,
	get_template_context,
	render_text,
	sample_letter,
	sanitize_body,
	set_company,
)


class LetterTemplate(Document):
	def validate(self):
		sanitize_body(self, "body")
		self.validate_renders()

	def on_update(self):
		if self.is_default and not self.disabled:
			# one default per letter type and language
			for name in frappe.get_all(
				"Letter Template",
				filters={
					"letter_type": self.letter_type,
					"language": self.language,
					"is_default": 1,
					"name": ("!=", self.name),
				},
				pluck="name",
			):
				frappe.db.set_value("Letter Template", name, "is_default", 0)

	def validate_renders(self):
		"""Catch a broken placeholder when the template is saved, not when a letter is written."""
		context = get_template_context(sample_letter(letter_type=self.letter_type))
		for field in ("subject", "body"):
			try:
				render_text(self.get(field), context, as_html=field == "body")
			except Exception as e:
				frappe.throw(
					_("{0} cannot be rendered: {1}").format(
						_(self.meta.get_label(field)), frappe.utils.cstr(e)
					),
					title=_("Invalid Template"),
				)


@frappe.whitelist(methods=["GET"])
def get_placeholders() -> dict:
	return {key: _(label) for key, label in PLACEHOLDERS.items()}


@frappe.whitelist(methods=["POST"])
def preview(
	body: str | None = None,
	subject: str | None = None,
	letter_type: str | None = None,
	language: str | None = None,
	company: str | None = None,
	party_type: str | None = None,
	party: str | None = None,
) -> str:
	"""HTML preview of a template as it would print: the Outgoing Letter print format with the company's
	Letter Head, filled with a chosen party's name or sample values. Nothing is saved."""
	frappe.has_permission("Letter Template", "read", throw=True)
	letter = frappe.new_doc("Outgoing Letter")
	letter.update(
		{
			"letter_type": letter_type,
			"language": language or "Arabic",
			"company": company,
			"letter_date": frappe.utils.nowdate(),
		}
	)
	set_company(letter)
	values = sample_letter(company=letter.company, letter_type=letter_type)
	if party_type and party:
		from sijill.correspondence.utils import PARTY_NAME_FIELD

		if party_type in PARTY_NAME_FIELD:
			frappe.has_permission(party_type, "read", party, throw=True)
			values["party_name"] = (
				frappe.db.get_value(party_type, party, PARTY_NAME_FIELD[party_type]) or party
			)
	context = get_template_context(values)
	letter.update(
		{
			"party_name": values["party_name"],
			"attention": values["attention"],
			"subject": render_text(subject, context, as_html=False) or values["subject"],
			"body": sanitize_html(render_text(body, context), always_sanitize=True),
			"has_amounts": frappe.db.get_value("Letter Type", letter_type, "has_amounts")
			if letter_type
			else 0,
			"currency": values["currency"],
			"total_amount": values["total_amount"],
			"paid_amount": values["paid_amount"],
			"balance_amount": values["total_amount"] - values["paid_amount"],
			"signatory_name": values["signatory_name"],
			"signatory_designation": values["signatory_designation"],
		}
	)
	letter.name = _("Preview")
	letter_head = (
		frappe.get_cached_value("Company", letter.company, "default_letter_head") if letter.company else None
	)
	return frappe.get_print(
		"Outgoing Letter", doc=letter, print_format="Outgoing Letter", letterhead=letter_head
	)
