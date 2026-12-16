# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Files of an email. Their names come from outside and are shown on the timeline of every document the email is
linked to, so each one gets a plain name: before it is written, and again when the email is registered as a letter."""

import html
import os
import re
import shutil
from pathlib import Path
from urllib.parse import quote, unquote

import frappe
from bs4 import BeautifulSoup
from frappe.model.document import Document

MAX_STEM_BYTES = 180  # a file name on disk holds 255 bytes
LETTER_KINDS = (
	(".pdf",),
	(".doc", ".docx", ".odt", ".rtf", ".txt", ".xls", ".xlsx", ".ods"),
	(".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".heic"),
)
COPY_ERRORS = (frappe.ValidationError, frappe.PermissionError, OSError)
NOT_PLAIN = re.compile(r"[<>\"'`\x00-\x1f]")


def plain_name(name: str) -> str:
	return NOT_PLAIN.sub("_", name)


class EmailFile(Document):
	"""Extends File (hooks: extend_doctype_class). Only the files of a received email are treated."""

	def before_insert(self):
		# an image embedded in the text is saved before the email itself, so "not found" counts as received
		received = self.attached_to_doctype == "Communication" and (
			frappe.db.get_value("Communication", self.attached_to_name, "sent_or_received") != "Sent"
		)
		if received and self.file_name:
			self.file_name = plain_name(self.file_name)
		super().before_insert()
		# Frappe stores the same bytes once, so the address may be that of an older file
		if received:
			give_plain_address(self)


def give_plain_address(file) -> bool:
	"""Give this File row a plain name, and an address without special characters: a copy of a file on disk, because
	other rows may use the old one, or the same link with those characters encoded. Returns whether it changed."""
	changed = bool(NOT_PLAIN.search(file.file_name or ""))
	if changed:
		file.file_name = plain_name(file.file_name)
	if not NOT_PLAIN.search(file.file_url or ""):
		return changed
	if file.is_remote_file:
		file.file_url = NOT_PLAIN.sub(lambda match: quote(match[0], safe=""), file.file_url)
		return True
	source = file.get_full_path() if file.exists_on_disk() else None
	if source and (known := find_plain_copy(file)):
		file.file_url = known
		return True
	folder, name = plain_name(file.file_url).rsplit("/", 1)
	stem, extension = os.path.splitext(name)
	stem = stem.encode()[:MAX_STEM_BYTES].decode(errors="ignore")
	file.file_url = f"{folder}/{frappe.generate_hash(length=6)}_{stem}{extension[:20]}"
	if source:
		target = file.get_full_path()
		shutil.copyfile(source, target)
		frappe.db.after_rollback.add(lambda: Path(target).unlink(missing_ok=True))
	return True


def find_plain_copy(file) -> str | None:
	"""The address of the same bytes under a plain name, such as a signature's logo that came before."""
	if not file.content_hash:
		return None
	for name in frappe.get_all(
		"File", filters={"content_hash": file.content_hash, "is_private": file.is_private}, pluck="name"
	):
		other = frappe.get_doc("File", name)
		if other.file_url and not NOT_PLAIN.search(other.file_url) and other.exists_on_disk():
			return other.file_url
	return None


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
			for address in {quote(old), html.escape(old), old} if old != file.file_url else ():
				email.content = (email.content or "").replace(address, quote(file.file_url))
		files.append(file)
	return files


def get_shown_images(content: str | None) -> set[str]:
	"""The addresses of the images a text shows, such as the logo of a signature. A link to a file is not one."""
	images = BeautifulSoup(content or "", "html.parser").find_all("img")
	return {unquote((image.get("src") or "").split("?")[0]) for image in images}


def mark_files_of_text(doc, fieldname: str):
	"""Frappe writes an email's text again after it saved the images embedded in it, and the text then no longer
	names them. Keep on each File that it came from the text."""
	shown = get_shown_images(doc.get(fieldname))
	for file in frappe.get_all(
		"File",
		filters={"attached_to_doctype": doc.doctype, "attached_to_name": doc.name},
		fields=["name", "file_url", "attached_to_field"],
	):
		if not file.attached_to_field and file.file_url in shown:
			frappe.db.set_value("File", file.name, "attached_to_field", fieldname, update_modified=False)


def find_scanned_letter(files: list, content: str | None):
	"""The file that is the letter: a PDF first, then another document, then an image, then anything else. An image
	shown inside the text is not the letter."""
	shown = get_shown_images(content)
	attached = [f for f in files if f.attached_to_field != "content" and f.file_url not in shown]

	def order(file):
		extension = os.path.splitext(file.file_url.lower())[1]
		return next((i for i, kind in enumerate(LETTER_KINDS) if extension in kind), len(LETTER_KINDS))

	return min(attached, key=order, default=None)


def copy_files_to_letter(files: list, letter, scanned_letter=None) -> list[str]:
	"""Copy the files under the user's own rights. One that cannot be copied (a file type the site does not allow, a
	file missing on disk) does not stop the letter: its name is returned."""
	copied, not_copied = set(), []
	# the Scanned Letter first: another file may have the same address
	for file in sorted(files, key=lambda f: f is not scanned_letter):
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
