# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""The company stamp on approved letters. The image is a private file of Correspondence Settings: the print holds its
bytes (a data URI) and never its address. Whether a print carries the stamp is decided from the saved letter, because
Frappe's print page renders the copy of the letter that the browser sends."""

import base64

import frappe
from frappe import _
from frappe.utils import cint, flt

SETTINGS = "Correspondence Settings"
STAMP_ROLES = ("Correspondence Manager", "System Manager")
STAMP_FIELDS = ("show_stamp", "stamp_size_mm", "stamp_x_mm", "stamp_y_mm", "stamp_rotation")
# the same limits are drawn by the dialog (public/js/letter_stamp.js)
STAMP_RANGES = {
	"stamp_size_mm": (20, 60),
	"stamp_x_mm": (-80, 80),
	"stamp_y_mm": (-80, 80),
	"stamp_rotation": (-180, 180),
}
IMAGE_SIGNATURES = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def validate_ranges(doc, prefix: str = ""):
	for field, (low, high) in STAMP_RANGES.items():
		value = flt(doc.get(prefix + field))
		if not low <= value <= high:
			frappe.throw(
				_("{0} must be between {1} and {2}.").format(_(doc.meta.get_label(prefix + field)), low, high)
			)


def get_defaults() -> dict:
	settings = frappe.get_cached_doc(SETTINGS)
	values = {field: flt(settings.get(f"default_{field}")) for field in STAMP_RANGES}
	return {"show_stamp": cint(settings.default_show_stamp), **values}


def set_placement(letter):
	"""A new letter takes the placement of the Settings. No size means that nobody chose a placement, so a letter from
	before the stamp keeps printing as it did until a manager places the stamp on it."""
	if not flt(letter.stamp_size_mm):
		if not letter.is_new() and not any(flt(letter.get(field)) for field in STAMP_FIELDS):
			return
		for field, value in get_defaults().items():
			if not flt(letter.get(field)) and (field != "show_stamp" or letter.is_new()):
				letter.set(field, value)
	validate_ranges(letter)


def get_image_type(content) -> str | None:
	if not isinstance(content, bytes):
		return None
	return next((kind for kind, start in IMAGE_SIGNATURES.items() if content.startswith(start)), None)


def get_company_stamp() -> str:
	"""The stamp of the Settings as a data URI. For server code only: callers decide who may see it."""
	file_url = frappe.get_cached_doc(SETTINGS).company_stamp
	name = file_url and frappe.db.get_value(
		"File", {"file_url": file_url, "attached_to_doctype": SETTINGS, "is_private": 1}
	)
	if not name:
		return ""
	try:
		content = frappe.get_doc("File", name).get_content()
	except Exception:
		# a letter still prints when the file is gone
		frappe.log_error(title="Company stamp cannot be read")
		return ""
	kind = get_image_type(content)
	return f"data:{kind};base64,{base64.b64encode(content).decode()}" if kind else ""


def get_print_override() -> dict:
	"""Placement used for one print instead of the saved one. Only server code can set the flag: a request cannot."""
	return frappe.flags.sijill_stamp_override or {}


def sijill_letter_stamp(doc) -> str:
	"""The stamp to print on this letter (Jinja: sijill_letter_stamp), or "" when it carries none."""
	name = doc.get("name")
	if not name or not isinstance(name, str) or cint(doc.get("docstatus")) != 1:
		return ""
	saved = frappe.db.get_value("Outgoing Letter", name, ["docstatus", "show_stamp"], as_dict=True)
	if not saved or saved.docstatus != 1:
		return ""
	return get_company_stamp() if get_print_override().get("show_stamp", saved.show_stamp) else ""


def _get_letter(name: str):
	frappe.only_for(STAMP_ROLES)
	letter = frappe.get_doc("Outgoing Letter", name)
	letter.check_permission("write")
	if letter.docstatus == 2:
		frappe.throw(_("Letter {0} is cancelled.").format(letter.name))
	return letter


@frappe.whitelist(methods=["GET"])
def get_stamp_defaults() -> dict:
	frappe.only_for(STAMP_ROLES)
	return get_defaults()


@frappe.whitelist(methods=["GET"])
def get_stamp_preview(name: str) -> dict:
	"""What the Adjust Stamp dialog draws: the letter's own print without the stamp, and the stamp beside it."""
	from frappe.www.printview import get_html_and_style

	letter = _get_letter(name)
	frappe.flags.sijill_stamp_override = {"show_stamp": 0}
	try:
		printed = get_html_and_style(
			letter.doctype,
			name=letter.name,
			print_format="Outgoing Letter",
			settings={"allow_print_for_draft": 1},
		)
	finally:
		frappe.flags.sijill_stamp_override = None
	defaults = get_defaults()
	placed = flt(letter.stamp_size_mm)
	return {
		"html": printed["html"],
		"style": printed["style"],
		"stamp": get_company_stamp(),
		"defaults": defaults,
		# a letter that was never given a placement starts from the defaults
		"placement": {field: flt(letter.get(field)) for field in STAMP_FIELDS} if placed else defaults,
	}


@frappe.whitelist(methods=["POST"])
def set_stamp_position(name: str, show: int, x: float, y: float, rotation: float, size: float):
	"""Place the stamp on a draft or approved letter. Nothing else in the letter changes, and the change is kept in the
	letter's history."""
	letter = _get_letter(name)
	letter.update(
		{
			"show_stamp": 1 if cint(show) else 0,
			"stamp_size_mm": flt(size),
			"stamp_x_mm": flt(x),
			"stamp_y_mm": flt(y),
			"stamp_rotation": flt(rotation),
		}
	)
	validate_ranges(letter)
	# a letter it cites may have been cancelled since the approval
	letter.flags.ignore_links = letter.docstatus == 1
	letter.save(ignore_version=False)
