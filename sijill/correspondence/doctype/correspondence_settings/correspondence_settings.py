# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sijill.correspondence.stamp import MAX_IMAGE_BYTES, make_print_image, validate_ranges


class CorrespondenceSettings(Document):
	def validate(self):
		validate_ranges(self, prefix="default_")
		if self.company_stamp and self.has_value_changed("company_stamp"):
			self.validate_company_stamp()

	def validate_company_stamp(self):
		"""The stamp is printed for people who cannot open this file, so whoever sets it must be able to read it."""
		files = [
			frappe.get_doc("File", name)
			for name in frappe.get_all(
				"File", filters={"file_url": self.company_stamp, "is_private": 1}, pluck="name"
			)
		]
		if not files:
			frappe.throw(_("Upload the company stamp as a private file."))
		file = next((file for file in files if file.has_permission("read")), None)
		if not file:
			frappe.throw(_("You do not have access to this file."), frappe.PermissionError)
		content = file.get_content()
		if len(content) > MAX_IMAGE_BYTES:
			frappe.throw(_("The company stamp must be smaller than {0} MB.").format(MAX_IMAGE_BYTES >> 20))
		try:
			make_print_image(content)
		except Exception:
			frappe.throw(_("The company stamp must be a PNG or JPEG image of a normal size and shape."))
