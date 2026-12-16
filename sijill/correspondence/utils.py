# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Shared helpers for the Correspondence module (Outgoing Letter, Incoming Letter, Letter Template)."""

import html
import re
from html.entities import html5

import frappe
from frappe import _
from frappe.core.doctype.file.utils import extract_images_from_doc
from frappe.utils import escape_html, flt, fmt_money, formatdate, sanitize_html
from frappe.utils.html_utils import acceptable_elements

PARTY_NAME_FIELD = {
	"Customer": "customer_name",
	"Supplier": "supplier_name",
	"Employee": "employee_name",
}

# Placeholders a Letter Template may use, with the label shown in the help panel.
PLACEHOLDERS = {
	"party_name": "Party name (To / From)",
	"attention": "Attention",
	"letter_date": "Letter date",
	"subject": "Subject",
	"letter_type": "Letter type",
	"company": "Company",
	"project": "Project ID",
	"project_name": "Project name",
	"their_reference": "Their reference no.",
	"their_letter_date": "Their letter date",
	"currency": "Currency",
	"total_amount": "Total amount",
	"paid_amount": "Paid amount",
	"balance_amount": "Balance",
	"signatory_name": "Signatory name",
	"signatory_designation": "Signatory designation",
}

SAMPLE = {
	"party_name": "Example Contracting Co.",
	"attention": "Projects Manager",
	"subject": "Example subject",
	"project": "PROJ-0001",
	"project_name": "Example Project",
	"their_reference": "EX/2026/015",
	"currency": "SAR",
	"total_amount": 100000,
	"paid_amount": 75000,
	"signatory_name": "Signatory Name",
	"signatory_designation": "General Manager",
}


def set_company(doc):
	if not doc.company:
		doc.company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
			"Global Defaults", "default_company"
		)


FILE_URL_PREFIXES = ("/files/", "/private/files/", "/api/method/", "http://", "https://")


TAG_START = r"<(?=[A-Za-z/!?])"
HTML_ELEMENTS = acceptable_elements | {"html", "head", "body", "meta", "title", "style", "script", "svg"}


def has_html(value: str) -> bool:
	"""Whether a text holds an HTML element. "<DN50 and >DN80" and "<name@example.com>" are not one."""
	return any(name.lower() in HTML_ELEMENTS for name in re.findall(r"</?([A-Za-z][\w-]*)(?=[\s/>])", value))


def sanitize_text(value: str | None, less_than: str = "< ") -> str | None:
	"""Clean a text that may hold HTML, and keep every word of one that does not: in "Pipes <DN50 rejected" the "<"
	is a sign and not a tag, as is one that nothing closes at the end of an HTML text. It is written as `less_than`,
	which no browser reads as a tag: "< " in a one-line field, "&lt;" in a field that holds HTML."""
	if not value:
		return value
	end = value.rfind(">") + 1 if has_html(value) else 0
	value = value[:end] + re.sub(TAG_START, less_than, value[end:])
	if re.search(TAG_START, value):
		return sanitize_html(value, always_sanitize=True)
	return value


def unescape(value: str) -> str:
	"""Entities as Frappe writes them. "Terms&regulations;" is not "Terms®ulations;": Python also decodes the start of
	a word, so only a whole name counts."""

	def decode(match):
		name = match[1]
		return html.unescape(match[0]) if name[0] == "#" or f"{name};" in html5 else match[0]

	return re.sub(r"&(#\d{1,7}|#[xX][0-9A-Fa-f]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});", decode, value)


def plain_text(value: str | None, length: int) -> str:
	"""The words of a text without its HTML, cut to the length of a field."""
	text = unescape(re.sub(TAG_START + r"[^>]*>", "", value or ""))
	return re.sub(TAG_START, "< ", text).strip()[:length].strip()


def text_to_html(value: str | None) -> str | None:
	"""A text without HTML keeps its lines in a Text Editor field."""
	if not value or re.search(TAG_START, value):
		return value
	lines = [line.strip() for line in unescape(value).splitlines()]
	return "".join(f"<p>{escape_html(line)}</p>" for line in lines if line)


def sanitize_fields(doc):
	"""Frappe's own sanitiser skips attachments and any value that parses as JSON (a quoted string is valid JSON),
	and its Standard print format prints most fields as HTML. Letters are printed for our managers and for
	customers, so every text a user can write is always sanitised here."""
	for df in doc.meta.fields:
		value = doc.get(df.fieldname)
		if not value or not isinstance(value, str):
			continue
		if df.fieldtype == "Text Editor":
			# a pasted image is still a data: URL, which the sanitiser drops: save it as a file first, as Frappe does
			extract_images_from_doc(doc, df.fieldname)
			doc.set(df.fieldname, sanitize_html(doc.get(df.fieldname), always_sanitize=True))
		elif df.fieldtype in ("Data", "Small Text", "Select"):
			doc.set(df.fieldname, sanitize_text(value))
	validate_attachments(doc)


def validate_attachments(doc):
	for df in doc.meta.get("fields", {"fieldtype": "Attach"}):
		value = doc.get(df.fieldname)
		if value and (not value.startswith(FILE_URL_PREFIXES) or re.search(r'[<>"]', value)):
			frappe.throw(_("{0} is not a valid file address.").format(_(df.label)))


def validate_party(doc):
	"""Party Type is optional (a name may be typed), but when given it must be a Customer, Supplier or Employee
	that exists, and Party Name is taken from it when empty."""
	if doc.letter_party and not doc.letter_party_type:
		frappe.throw(_("Select a Party Type for the Party."))
	if not doc.letter_party_type:
		doc.letter_party = None
		return
	if doc.letter_party_type not in PARTY_NAME_FIELD:
		frappe.throw(
			_("Party Type must be one of: {0}").format(", ".join(_(d) for d in PARTY_NAME_FIELD)),
			title=_("Invalid Party Type"),
		)
	if not doc.letter_party:
		return
	name = frappe.db.get_value(
		doc.letter_party_type, doc.letter_party, PARTY_NAME_FIELD[doc.letter_party_type]
	)
	if name is None and not frappe.db.exists(doc.letter_party_type, doc.letter_party):
		frappe.throw(_("{0} {1} does not exist.").format(_(doc.letter_party_type), doc.letter_party))
	if not doc.party_name:
		doc.party_name = name or doc.letter_party


def _date(value):
	return formatdate(value) if value else ""


def _money(value, currency):
	"""A currency symbol may be stored as an HTML entity (SAR: "&#x20C1;"); the context holds plain text."""
	return html.unescape(fmt_money(value, currency=currency))


def get_template_context(letter: dict) -> dict:
	"""Values a template may use, all as plain display text (render_text escapes them for HTML). Only the fields
	listed in PLACEHOLDERS are exposed: a template never gets the document object or any other data."""
	# the letter comes from the browser: a list or dict in a link field would be used as a database filter
	letter = frappe._dict({k: v for k, v in (letter or {}).items() if not isinstance(v, list | dict)})
	currency = letter.currency or (
		letter.company and frappe.get_cached_value("Company", letter.company, "default_currency")
	)
	total, paid = flt(letter.total_amount), flt(letter.paid_amount)
	project_name = letter.project_name
	if letter.project and not project_name:
		project_name = letter.project
		if frappe.db.exists("Project", letter.project) and frappe.has_permission(
			"Project", "read", letter.project
		):
			project_name = frappe.db.get_value("Project", letter.project, "project_name")
	values = {
		"party_name": letter.party_name,
		"attention": letter.attention,
		"letter_date": _date(letter.letter_date),
		"subject": letter.subject,
		"letter_type": _(letter.letter_type) if letter.letter_type else "",
		"company": letter.company,
		"project": letter.project,
		"project_name": project_name,
		"their_reference": letter.their_reference,
		"their_letter_date": _date(letter.their_letter_date),
		"currency": currency,
		"total_amount": _money(total, currency) if letter.total_amount is not None else "",
		"paid_amount": _money(paid, currency) if letter.paid_amount is not None else "",
		"balance_amount": _money(total - paid, currency) if letter.total_amount is not None else "",
		"signatory_name": letter.signatory_name,
		"signatory_designation": letter.signatory_designation,
	}
	return {key: str(value) if value not in (None, "") else "" for key, value in values.items()}


def sample_letter(**overrides) -> dict:
	letter = dict(SAMPLE, letter_date=frappe.utils.nowdate(), their_letter_date=frappe.utils.nowdate())
	letter.update({k: v for k, v in overrides.items() if v not in (None, "")})
	return letter


# {{ name }}; the text editor may store the inner spaces as &nbsp;
PLACEHOLDER_RE = re.compile(r"\{\{(?:\s|&nbsp;)*(\w+)(?:\s|&nbsp;)*\}\}")


def render_text(text: str | None, context: dict, as_html: bool = True) -> str:
	"""Replace the known placeholders and nothing else. The text is never run as a Jinja template: Frappe's Jinja
	globals can read any record without a permission check, and this text comes from users."""
	if not text:
		return ""
	if re.search(r"\{\{|\{%|\{#", PLACEHOLDER_RE.sub("", text)):
		frappe.throw(_("Only placeholders such as {0} can be used in a template.").format("{{ party_name }}"))

	def value(match):
		key = match.group(1)
		if key not in PLACEHOLDERS:
			frappe.throw(_("Unknown placeholder: {0}").format(key))
		shown = context.get(key) or ""
		return escape_html(shown) if as_html else shown

	return PLACEHOLDER_RE.sub(value, text)
