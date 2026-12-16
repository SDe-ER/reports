# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Files of an email. Their names come from outside and are shown on the timeline of every document the email is
linked to, so each one gets a plain name: before it is written, and again when the email is registered as a letter."""

import html
import re
import shutil
from urllib.parse import quote

import frappe
from frappe.model.document import Document

COPY_ERRORS = (frappe.ValidationError, frappe.PermissionError, OSError)
NOT_PLAIN = re.compile(r"[<>\"'`\x00-\x1f]")


def plain_name(name: str) -> str:
	return NOT_PLAIN.sub("_", name)


class EmailFile(Document):
	"""Extends File (hooks: extend_doctype_class). Only the files of a Communication are treated."""

	def before_insert(self):
		of_email = self.attached_to_doctype == "Communication"
		if of_email and self.file_name:
			self.file_name = plain_name(self.file_name)
		super().before_insert()
		# Frappe stores the same bytes once, so the address may be that of an older file
		if of_email:
			give_plain_address(self)


def give_plain_address(file) -> bool:
	"""Point this File row to a copy with a plain name. Other rows may use the old file, so it stays."""
	if not NOT_PLAIN.search(file.file_url or ""):
		return False
	on_disk = not file.is_remote_file and file.exists_on_disk()
	source = file.get_full_path() if on_disk else None
	folder, name = plain_name(file.file_url).rsplit("/", 1)
	file.file_url = f"{folder}/{frappe.generate_hash(length=6)}_{name}"
	file.file_name = plain_name(file.file_name or name)
	if on_disk:
		shutil.copyfile(source, file.get_full_path())
	return True


def get_email_files(email) -> list:
	"""The files of an email, all with plain names; the email's text follows the names that changed."""
	files = []
	for name in frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Communication", "attached_to_name": email.name, "is_folder": 0},
		order_by="creation asc",
		pluck="name",
	):
		file = frappe.get_doc("File", name)
		old = file.file_url
		if give_plain_address(file):
			frappe.db.set_value("File", name, {"file_url": file.file_url, "file_name": file.file_name})
			for address in (quote(old), html.escape(old), old):
				email.content = (email.content or "").replace(address, quote(file.file_url))
		files.append(file)
	return files


def is_shown_in(file, content: str | None) -> bool:
	"""Whether the text shows this file, as the logo of a signature is shown."""
	text = html.unescape(content or "")
	return file.file_url in text or quote(file.file_url) in text


def mark_files_of_text(doc, fieldname: str):
	"""Frappe writes an email's text again after it saved the images embedded in it, and the text then no longer
	names them. Keep on each File that it came from the text."""
	for name in frappe.get_all(
		"File", filters={"attached_to_doctype": doc.doctype, "attached_to_name": doc.name}, pluck="name"
	):
		file = frappe.get_doc("File", name)
		if not file.attached_to_field and is_shown_in(file, doc.get(fieldname)):
			frappe.db.set_value("File", name, "attached_to_field", fieldname, update_modified=False)


def find_scanned_letter(files: list, content: str | None):
	"""The file that is the letter: a PDF first, then another document, then an image. An image shown inside the
	text is not the letter."""
	attached = [f for f in files if f.attached_to_field != "content" and not is_shown_in(f, content)]

	def order(file):
		name = file.file_url.lower()
		if name.endswith(".pdf"):
			return 0
		return 2 if name.endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".svg")) else 1

	return min(attached, key=order, default=None)


def copy_files_to_letter(files: list, letter, scanned_letter=None) -> list[str]:
	"""Copy the files under the user's own rights. One that cannot be copied (a file type the site does not allow, a
	file missing on disk) does not stop the letter: its name is returned."""
	copied, not_copied = set(), []
	for file in files:
		if file.file_url in copied:
			continue
		messages = len(frappe.local.message_log)
		frappe.db.savepoint("copy_email_file")
		try:
			file.create_attachment_copy(
				letter.doctype, letter.name, "attachment" if file is scanned_letter else None
			)
		except COPY_ERRORS:
			frappe.db.rollback(save_point="copy_email_file")
			del frappe.local.message_log[messages:]
			not_copied.append(file.file_name or file.file_url)
			continue
		copied.add(file.file_url)
		if file is scanned_letter:
			letter.db_set("attachment", file.file_url, update_modified=False)
	return not_copied
