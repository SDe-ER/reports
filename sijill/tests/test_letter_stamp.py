# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import base64
import io
import re
from unittest.mock import patch

import frappe
from erpnext.tests.utils import ERPNextTestSuite
from frappe.model.workflow import apply_workflow
from frappe.utils import flt, get_html_for_route
from frappe.www.printview import get_html_and_style
from PIL import Image

from sijill import hooks
from sijill.correspondence import stamp, verify
from sijill.correspondence.doctype.outgoing_letter.outgoing_letter import mark_sent
from sijill.correspondence.setup import make_defaults
from sijill.sijill.report.ksa_vat_return.test_ksa_vat_return import make_company
from sijill.tests.test_correspondence import MANAGER, USER, approve, make_letter, make_user

SETTINGS = "Correspondence Settings"
DEFAULTS = {
	"show_stamp": 1,
	"stamp_size_mm": 38,
	"stamp_x_mm": 0,
	"stamp_y_mm": 0,
	"stamp_rotation": -8,
}


def make_image(color, kind="PNG"):
	"""A generated square: no real stamp is ever part of the tests."""
	stream = io.BytesIO()
	Image.new("RGB", (40, 40), color).save(stream, kind)
	return stream.getvalue()


def make_file(content, name="dummy-stamp.png", is_private=1):
	return frappe.get_doc(
		{"doctype": "File", "file_name": name, "content": content, "is_private": is_private}
	).insert()


def placement(letter):
	return {field: flt(letter.get(field)) for field in stamp.STAMP_FIELDS}


def print_letter(letter):
	return frappe.get_print("Outgoing Letter", letter.name, print_format="Outgoing Letter")


class TestLetterStamp(ERPNextTestSuite):
	def setUp(self):
		make_company()
		make_defaults()
		make_user(USER, "Correspondence User")
		make_user(MANAGER, "Correspondence Manager")
		self.image = make_image("purple")
		self.data_uri = (
			"data:image/png;base64," + base64.b64encode(stamp.make_print_image(self.image)).decode()
		)
		self.settings = frappe.get_doc(SETTINGS)
		self.settings.update({f"default_{field}": value for field, value in DEFAULTS.items()})
		self.settings.company_stamp = make_file(self.image).file_url
		self.settings.save()

	def make_old_letter(self, submit=True):
		"""A letter as the migration leaves it: the new columns hold zero."""
		letter = make_letter()
		letter = approve(letter) if submit else letter
		frappe.db.set_value("Outgoing Letter", letter.name, dict.fromkeys(stamp.STAMP_FIELDS, 0))
		return frappe.get_doc("Outgoing Letter", letter.name)

	# --- settings ---------------------------------------------------------------------------------------------------

	def test_settings_are_for_managers_only(self):
		meta = frappe.get_meta(SETTINGS)
		self.assertTrue(meta.issingle)
		self.assertEqual({p.role for p in meta.permissions}, {"System Manager", "Correspondence Manager"})
		for user, allowed in ((USER, False), ("Guest", False), (MANAGER, True)):
			with self.set_user(user):
				self.assertEqual(bool(frappe.has_permission(SETTINGS, "read")), allowed)
				self.assertEqual(bool(frappe.has_permission(SETTINGS, "write")), allowed)

	def test_stamp_file_is_private_and_closed_to_users(self):
		name = frappe.db.get_value(
			"File", {"file_url": self.settings.company_stamp, "attached_to_doctype": SETTINGS}
		)
		file = frappe.get_doc("File", name)
		self.assertTrue(file.is_private)
		with self.set_user(USER):
			self.assertFalse(file.has_permission("read"))
		with self.set_user(MANAGER):
			self.assertTrue(file.has_permission("read"))

	def test_settings_accept_only_a_private_image_the_user_can_read(self):
		public = make_file(make_image("red"), "public.png", is_private=0)
		text = make_file(b"not an image", "text.png")
		hidden = make_file(make_image("blue"), "hidden.png")
		for url in (
			public.file_url,
			text.file_url,
			"/private/files/missing.png",
			"https://example.com/a.png",
		):
			settings = frappe.get_doc(SETTINGS)
			settings.company_stamp = url
			self.assertRaises(frappe.ValidationError, settings.save)
		with self.set_user(MANAGER):
			settings = frappe.get_doc(SETTINGS)
			settings.company_stamp = hidden.file_url
			self.assertRaises(frappe.PermissionError, settings.save)
		jpeg = make_file(make_image("green", "JPEG"), "dummy.jpg")
		settings = frappe.get_doc(SETTINGS)
		settings.company_stamp = jpeg.file_url
		settings.save()
		self.assertTrue(stamp.get_company_stamp().startswith("data:image/png;base64,"))
		broken = make_file(stamp.IMAGE_SIGNATURES["image/png"] + b"broken", "broken.png")
		settings.company_stamp = broken.file_url
		self.assertRaises(frappe.ValidationError, settings.save)

	def test_print_holds_another_image_than_the_file(self):
		"""Whoever prints a letter gets a picture of the stamp, never the bytes of the private file."""
		for width in (40, stamp.PRINT_WIDTH_PX, 1400):
			stream = io.BytesIO()
			Image.new("RGBA", (width, width // 2), (90, 0, 90, 128)).save(stream, "PNG")
			printed = Image.open(io.BytesIO(stamp.make_print_image(stream.getvalue())))
			self.assertNotEqual(printed.width, width)
			self.assertLessEqual(printed.width, stamp.PRINT_WIDTH_PX)
			self.assertAlmostEqual(printed.width / printed.height, 2, delta=0.01)
			self.assertEqual(printed.mode, "RGBA")
		self.assertNotIn(base64.b64encode(self.image).decode(), print_letter(approve(make_letter())))
		for size in ((1, 8000), (6000, 5000)):
			stream = io.BytesIO()
			Image.new("1", size).save(stream, "PNG")
			self.assertRaises(ValueError, stamp.make_print_image, stream.getvalue())

	# --- defaults and limits ------------------------------------------------------------------------------------------

	def test_new_letter_takes_the_defaults(self):
		self.assertEqual(placement(make_letter()), DEFAULTS)
		with self.set_user(USER):
			self.assertEqual(placement(make_letter()), DEFAULTS)
		chosen = make_letter(show_stamp=0, stamp_size_mm=30, stamp_x_mm=5, stamp_y_mm=-5, stamp_rotation=0)
		self.assertEqual(list(placement(chosen).values()), [0, 30, 5, -5, 0])

	def test_letters_from_before_stay_without_a_stamp(self):
		for field in stamp.STAMP_FIELDS:
			self.assertFalse(flt(frappe.get_meta("Outgoing Letter").get_field(field).default))
		draft = self.make_old_letter(submit=False)
		draft.subject = "Edited later"
		draft.save()
		self.assertEqual(set(placement(draft).values()), {0})
		self.assertNotIn("data:image/png", print_letter(approve(draft)))

		letter = self.make_old_letter()
		mark_sent(letter.name, "Courier")
		letter.reload()
		self.assertEqual(set(placement(letter).values()), {0})
		printed = print_letter(letter)
		self.assertNotIn("data:image/png", printed)
		self.assertNotIn('class="stamp', printed)

	def test_the_new_columns_start_at_zero(self):
		"""The migration only adds columns: the letters already there get no stamp and no new time of change."""
		columns = {c.name: c for c in frappe.db.get_table_columns_description("tabOutgoing Letter")}
		for field in stamp.STAMP_FIELDS:
			self.assertEqual(flt(columns[field].default), 0)

	def test_ranges(self):
		letter = approve(make_letter())
		for field, (low, high) in stamp.STAMP_RANGES.items():
			for value in (low - 1, high + 1, float("nan")):
				self.assertRaises(
					frappe.ValidationError,
					make_letter,
					**{"stamp_size_mm": 38, "show_stamp": 1, field: value},
				)
				args = {
					"stamp_size_mm": 38,
					"stamp_x_mm": 0,
					"stamp_y_mm": 0,
					"stamp_rotation": 0,
					field: value,
				}
				self.assertRaises(frappe.ValidationError, self.place, letter.name, **args)
			for value in (low, high):
				self.place(letter.name, **{"stamp_size_mm": 38, field: value})
				letter.reload()
				self.assertEqual(letter.get(field), value)
			settings = frappe.get_doc(SETTINGS)
			settings.set(f"default_{field}", high + 1)
			self.assertRaises(frappe.ValidationError, settings.save)

	def place(self, name, show=1, stamp_size_mm=38, stamp_x_mm=0, stamp_y_mm=0, stamp_rotation=0):
		stamp.set_stamp_position(
			name, show=show, x=stamp_x_mm, y=stamp_y_mm, rotation=stamp_rotation, size=stamp_size_mm
		)

	# --- who may place the stamp --------------------------------------------------------------------------------------

	def test_fields_are_on_their_own_permission_level(self):
		meta = frappe.get_meta("Outgoing Letter")
		self.assertEqual({df.fieldname for df in meta.fields if df.permlevel}, set(stamp.STAMP_FIELDS))
		for field in stamp.STAMP_FIELDS:
			df = meta.get_field(field)
			self.assertEqual((df.permlevel, df.allow_on_submit, df.print_hide), (1, 1, 1))
		levels = {(p.role, p.read, p.write) for p in meta.permissions if p.permlevel == 1}
		self.assertEqual(
			levels,
			{
				("System Manager", 1, 1),
				("Correspondence Manager", 1, 1),
				("Correspondence User", 1, 0),
			},
		)

	def test_only_the_stamp_fields_were_opened_after_approval(self):
		meta = frappe.get_meta("Outgoing Letter")
		self.assertEqual(
			{df.fieldname for df in meta.fields if df.allow_on_submit},
			{"status", "workflow_state", "sent_via", "sent_on", "received_by", "signed_copy", "archived"}
			| set(stamp.STAMP_FIELDS),
		)

	def test_correspondence_user_cannot_place_the_stamp(self):
		draft, approved = make_letter(), approve(make_letter())
		with self.set_user(USER):
			letter = frappe.get_doc("Outgoing Letter", draft.name)
			letter.update({"stamp_x_mm": 40, "show_stamp": 0})
			letter.save()
			for name in (draft.name, approved.name):
				self.assertRaises(frappe.PermissionError, self.place, name)
				self.assertRaises(frappe.PermissionError, stamp.get_stamp_preview, name)
			self.assertRaises(frappe.PermissionError, stamp.get_stamp_defaults)
		for letter in (draft, approved):
			letter.reload()
			self.assertEqual(placement(letter), DEFAULTS)
		with self.set_user("Guest"):
			self.assertRaises(frappe.PermissionError, self.place, approved.name)
			self.assertRaises(frappe.PermissionError, stamp.get_stamp_preview, approved.name)

	def test_manager_places_the_stamp_on_an_approved_letter(self):
		letter = approve(make_letter())
		before = letter.as_dict()
		with self.set_user(MANAGER):
			self.place(letter.name, stamp_size_mm=42.5, stamp_x_mm=-12, stamp_y_mm=3.5, stamp_rotation=15)
		letter.reload()
		self.assertEqual(list(placement(letter).values()), [1, 42.5, -12, 3.5, 15])
		after = letter.as_dict()
		changed = {key for key in before if before[key] != after[key]}
		self.assertEqual(changed - {"modified", "modified_by"}, set(stamp.STAMP_FIELDS) - {"show_stamp"})

		# the history names the user and the old and new values
		version = frappe.get_last_doc("Version", {"ref_doctype": "Outgoing Letter", "docname": letter.name})
		self.assertEqual(version.owner, MANAGER)
		self.assertIn("stamp_x_mm", {row[0] for row in frappe.parse_json(version.data)["changed"]})

		with self.set_user(MANAGER):
			edited = frappe.get_doc("Outgoing Letter", letter.name)
			edited.subject = "Changed after approval"
			self.assertRaises(frappe.UpdateAfterSubmitError, edited.save)

	def test_stamp_moves_on_a_letter_that_cites_a_cancelled_one(self):
		first = approve(make_letter())
		second = approve(
			make_letter(references=[{"reference_doctype": "Outgoing Letter", "reference_name": first.name}])
		)
		apply_workflow(first.as_dict(), "Cancel")
		self.place(second.name, stamp_x_mm=9)
		self.assertEqual(frappe.db.get_value("Outgoing Letter", second.name, "stamp_x_mm"), 9)
		self.assertRaises(frappe.ValidationError, self.place, first.name)

	def test_methods_declare_their_http_method(self):
		for method, verb in (
			(stamp.set_stamp_position, "POST"),
			(stamp.get_stamp_preview, "GET"),
			(stamp.get_stamp_defaults, "GET"),
		):
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[method], [verb])
			self.assertNotIn(method, frappe.guest_methods)

	# --- print --------------------------------------------------------------------------------------------------------

	def test_stamp_prints_only_on_an_approved_letter(self):
		for language, direction in (("Arabic", "rtl"), ("English", "ltr")):
			draft = make_letter(
				language=language,
				stamp_size_mm=30,
				show_stamp=1,
				stamp_x_mm=5.5,
				stamp_y_mm=-4,
				stamp_rotation=12,
			)
			self.assertNotIn(self.data_uri, print_letter(draft))

			letter = approve(draft)
			printed = print_letter(letter)
			self.assertIn(f'class="cpf {direction}"', printed)
			self.assertEqual(printed.count(self.data_uri), 1)
			self.assertIn("width: 30.00mm", printed)
			self.assertIn("translate(5.50mm, -4.00mm) rotate(12.00deg)", printed)
			# inside the stamp cell, the last one of the signature table
			cell = re.search(r'<table class="sign">.*?</table>', printed, re.S)[0].split("<td>")[-1]
			self.assertIn(self.data_uri, cell)

			self.place(letter.name, show=0)
			self.assertNotIn(self.data_uri, print_letter(letter))
			self.place(letter.name, show=1)
			self.assertIn(self.data_uri, print_letter(letter))
			apply_workflow(frappe.get_doc("Outgoing Letter", letter.name).as_dict(), "Cancel")
			self.assertNotIn(self.data_uri, print_letter(letter))

	def test_print_never_holds_the_address_of_the_file(self):
		printed = print_letter(approve(make_letter()))
		self.assertIn(self.data_uri, printed)
		self.assertNotIn(self.settings.company_stamp, printed)
		self.assertNotIn(self.settings.company_stamp.rsplit("/", 1)[1], printed)

	def test_letter_prints_without_a_stamp_in_the_settings(self):
		letter = approve(make_letter())
		self.settings.reload()
		self.settings.company_stamp = None
		self.settings.save()
		self.assertNotIn('class="stamp', print_letter(letter))

		# a letter approved while there was no stamp does not get one when the image is added
		later = approve(make_letter())
		self.assertEqual(placement(later), {**DEFAULTS, "show_stamp": 0})
		self.settings.reload()
		self.settings.company_stamp = make_file(self.image).file_url
		self.settings.save()
		self.assertNotIn(self.data_uri, print_letter(later))
		self.assertIn(self.data_uri, print_letter(letter))

	def test_letter_prints_when_the_stamp_file_is_gone(self):
		letter = approve(make_letter())
		frappe.db.delete("File", {"file_url": self.settings.company_stamp})
		with patch.object(frappe, "log_error") as log_error:
			self.assertNotIn('class="stamp', print_letter(letter))
		self.assertNotIn(self.settings.company_stamp, frappe.as_json(frappe.local.message_log))
		self.assertTrue(log_error.call_args.kwargs["defer_insert"])

	def test_only_a_letter_being_printed_carries_the_stamp(self):
		letter = approve(make_letter())
		for doc in (letter, letter.as_dict(), {"name": letter.name, "docstatus": 1}):
			self.assertEqual(stamp.sijill_letter_stamp(doc), "")
		letter.run_method("before_print")
		self.assertEqual(stamp.sijill_letter_stamp(letter), self.data_uri)

	def test_placing_needs_the_permission_level_of_the_fields(self):
		letter = approve(make_letter())
		with self.set_user(MANAGER), patch.object(type(letter), "get_permlevel_access", return_value=[0]):
			self.assertRaises(frappe.PermissionError, self.place, letter.name, stamp_x_mm=9)

	def test_copy_sent_by_the_browser_cannot_borrow_the_stamp(self):
		"""The print page posts the letter itself, so its values are not proof of anything."""
		draft = make_letter()
		plain = self.make_old_letter()
		stamped = approve(make_letter(subject="The approved subject"))

		def printed(letter, **values):
			doc = frappe.as_json({**letter.as_dict(), **values})
			return get_html_and_style(doc, print_format="Outgoing Letter")["html"]

		with self.set_user(USER):
			self.assertNotIn(self.data_uri, printed(draft, docstatus=1, show_stamp=1))
			self.assertNotIn(self.data_uri, printed(plain, show_stamp=1, stamp_size_mm=38))
			self.assertNotIn(self.data_uri, printed(stamped, docstatus=0, subject="Forged subject"))
			html = printed(stamped, subject="Forged subject", stamp_x_mm=70)
		self.assertIn(self.data_uri, html)
		self.assertIn("The approved subject", html)
		self.assertNotIn("Forged subject", html)
		self.assertNotIn("70.00mm", html)

	def test_preview_shows_the_letter_and_the_stamp_apart(self):
		for letter in (make_letter(stamp_size_mm=33, show_stamp=1), approve(make_letter(stamp_size_mm=33))):
			with self.set_user(MANAGER):
				preview = stamp.get_stamp_preview(letter.name)
			self.assertEqual(preview["stamp"], self.data_uri)
			self.assertNotIn(self.data_uri, preview["html"])
			self.assertIn('<table class="sign">', preview["html"])
			self.assertEqual(preview["placement"]["stamp_size_mm"], 33)
			self.assertEqual(preview["defaults"], DEFAULTS)
			self.assertNotIn(self.settings.company_stamp, frappe.as_json(preview))
		self.assertFalse(frappe.flags.sijill_stamp_override)
		# a letter from before starts the dialog from the defaults
		self.assertEqual(stamp.get_stamp_preview(self.make_old_letter().name)["placement"], DEFAULTS)

	def test_verification_page_has_no_stamp(self):
		letter = approve(make_letter())
		self.assertEqual(
			set(verify.get_verified_letter(letter.verification_token)),
			{"letter_no", "letter_date", "party_name", "issuer", "valid"},
		)
		self.addCleanup(setattr, frappe.local, "request", getattr(frappe.local, "request", None))
		self.addCleanup(frappe.form_dict.pop, "token", None)
		frappe.form_dict.token = letter.verification_token
		with self.set_user("Guest"):
			page = get_html_for_route("/letter_verify")
		self.assertIn(letter.name, page)
		self.assertNotIn("data:image/png", page)
		self.assertNotIn(self.settings.company_stamp, page)

	def test_form_loads_the_dialog(self):
		self.assertIn("public/js/letter_stamp.js", hooks.doctype_js["Outgoing Letter"])
