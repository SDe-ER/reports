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
NOT_PLAIN = re.compile(r"[<>\"\x00-\x1f]")


def plain_name(name: str) -> str:
	return NOT_PLAIN.sub("_", name)


class EmailFile(Document):
	"""Extends File (hooks: extend_doctype_class). Only the files of an email are treated."""

	def before_insert(self):
		of_email = self.attached_to_doctype == "Communication"
		if of_email and self.file_name:
			self.file_name = plain_name(self.file_name)
		super().before_insert()
		# Frappe stores the same bytes once, so the address may be that of an older file
		if of_email:
			give_plain_address(self)

	def handle_is_private_changed(self):
		"""Frappe then gives every row with the same bytes the address of this one."""
		super().handle_is_private_changed()
		if self.is_remote_file or not NOT_PLAIN.search(self.file_url or ""):
			return
		if self.attached_to_doctype == "Communication":
			give_plain_address(self)
		if self.content_hash:
			for name in frappe.get_all(
				"File",
				filters={
					"content_hash": self.content_hash,
					"attached_to_doctype": "Communication",
					"name": ("!=", self.name),
				},
				pluck="name",
			):
				save_plain_address(name)


def give_plain_address(file) -> bool:
	"""Give this File row a plain name, and an address without special characters: a copy of a file on disk, because
	other rows may use the old one. An address without a file here (a link, or a file that is missing) only gets those
	characters encoded, so it still says where the file is. Returns whether the row changed."""
	changed = bool(NOT_PLAIN.search(file.file_name or ""))
	if changed:
		file.file_name = plain_name(file.file_name)
	if not NOT_PLAIN.search(file.file_url or ""):
		return changed
	if file.is_remote_file or not file.exists_on_disk():
		file.file_url = NOT_PLAIN.sub(lambda match: quote(match[0]), file.file_url)
		return True
	folder, name = file.file_url.rsplit("/", 1)
	if known := find_plain_copy(file, folder):
		file.file_url = known
		return True
	source = file.get_full_path()
	stem, extension = os.path.splitext(plain_name(name))
	stem = stem.encode()[:MAX_STEM_BYTES].decode(errors="ignore")
	file.file_url = f"{folder}/{frappe.generate_hash(length=6)}_{stem}{extension[:20]}"
	target = file.get_full_path()
	shutil.copyfile(source, target)
	frappe.db.after_rollback.add(lambda: Path(target).unlink(missing_ok=True))
	return True


def save_plain_address(name: str):
	file = frappe.get_doc("File", name)
	if give_plain_address(file):
		frappe.db.set_value("File", name, {"file_url": file.file_url, "file_name": file.file_name})
	return file


def find_plain_copy(file, folder: str) -> str | None:
	"""The address of the same bytes in this folder under a plain name, such as a signature's logo that came before."""
	if not file.content_hash:
		return None
	for name in frappe.get_all("File", filters={"content_hash": file.content_hash}, pluck="name"):
		other = frappe.get_doc("File", name)
		address = other.file_url or ""
		if address.rsplit("/", 1)[0] == folder and not NOT_PLAIN.search(address) and other.exists_on_disk():
			return address
	return None


def get_email_files(email) -> list:
	"""The files of an email, all with plain names; the email's text follows the addresses that changed."""
	files = []
	for row in frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Communication", "attached_to_name": email.name, "is_folder": 0},
		fields=["name", "file_url"],
		order_by="creation asc",
	):
		file = save_plain_address(row.name)
		if file.file_url != row.file_url:
			# the address of a link or a missing file is already encoded
			encoded = file.is_remote_file or not file.exists_on_disk()
			new = file.file_url if encoded else quote(file.file_url)
			for address in (quote(row.file_url), html.escape(row.file_url), row.file_url):
				email.content = (email.content or "").replace(address, new)
		files.append(file)
	return files


def get_shown_images(content: str | None) -> list[tuple[str, str | None]]:
	"""The images a text shows, such as the logo of a signature: the address of each and the File row it names, if
	any. A link to a file is not one."""
	shown = []
	for image in BeautifulSoup(content or "", "html.parser").find_all("img"):
		address, _, query = (image.get("src") or "").partition("?")
		row = re.search(r"\bfid=(\w+)", query)
		shown.append((unquote(address), row[1] if row else None))
	return shown


def split_files(files: list, content: str | None) -> tuple[list, list]:
	"""The files the text shows, and the attached ones. Files with the same bytes have one address, so each image of
	the text stands for one row: the one it names, or else the first one left with its address."""
	shown = [f for f in files if f.attached_to_field == "content"]
	left = shown + [f for f in files if f not in shown]
	by_address = []
	for address, row in get_shown_images(content):
		named = next((f for f in files if f.name == row), None)
		if not named:
			by_address.append(address)
		elif named in left:
			left.remove(named)
			shown.append(named)
	for address in by_address:
		if file := next((f for f in left if f.file_url == address), None):
			left.remove(file)
			shown.append(file)
	return shown, [f for f in files if f not in shown]


def mark_files_of_text(email):
	"""Frappe writes an email's text again after it saved the images embedded in it, and the text then no longer
	names them. Keep on each File that it came from the text."""
	files = frappe.get_all(
		"File",
		filters={"attached_to_doctype": "Communication", "attached_to_name": email.name},
		fields=["name", "file_url", "attached_to_field"],
		order_by="creation asc",
	)
	for file in split_files(files, email.content)[0]:
		if not file.attached_to_field:
			frappe.db.set_value("File", file.name, "attached_to_field", "content", update_modified=False)


def find_scanned_letter(files: list, content: str | None):
	"""The file that is the letter: a PDF first, then another document, then an image. An image shown inside the text
	is not the letter, and neither is a file of another kind, such as a digital signature or an invitation."""

	def kind(file):
		extension = os.path.splitext(re.split(r"[?#]", file.file_url.lower())[0])[1]
		return next((i for i, kind in enumerate(LETTER_KINDS) if extension in kind), None)

	letters = [f for f in split_files(files, content)[1] if kind(f) is not None]
	return min(letters, key=kind, default=None)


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
			copy = file.create_attachment_copy(
				letter.doctype, letter.name, "attachment" if file is scanned_letter else None
			)
		except COPY_ERRORS:
			frappe.db.rollback(save_point="copy_email_file")
			del frappe.local.message_log[messages:]
			not_copied.append(file.file_name or file.file_url)
			continue
		copied.add(file.file_url)
		if copy.file_url != file.file_url:  # Frappe decodes the address of a new File
			copy.db_set("file_url", file.file_url, update_modified=False)
		if file is scanned_letter:
			letter.db_set("attachment", file.file_url, update_modified=False)
	return not_copied
