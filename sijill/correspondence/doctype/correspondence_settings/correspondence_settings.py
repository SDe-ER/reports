# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class CorrespondenceSettings(Document):
	def validate(self):
		self.code_valid_minutes = min(max(int(self.code_valid_minutes or 10), 1), 30)
		self.session_minutes = min(max(int(self.session_minutes or 60), 5), 24 * 60)
		if self.portal_enabled and self.show_invoices and self.sales_invoice_print_format:
			doc_type = frappe.db.get_value("Print Format", self.sales_invoice_print_format, "doc_type")
			if doc_type != "Sales Invoice":
				frappe.throw(_("Choose a Print Format for Sales Invoice."))
