# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Client portal: a customer or supplier signs in with an email address that is on file for them and a one-time
code sent to it, then sees their own approved letters and, for a customer, the invoices that were emailed to
them, with a small balance summary. Everything after sign-in is read-only and scoped to the matched parties.

Security notes
- The portal is off until Correspondence Settings turns it on.
- Requests are rate limited per IP and per email address. The answer to a code request is the same whether or
  not the address is on file.
- Codes and session tokens are stored only as HMAC hashes, in the cache, and expire.
- The session lives in an HttpOnly cookie, never in a URL.
- Only submitted documents of the matched parties are returned. An invoice is shown only after it was emailed
  to the customer from the system (a sent Email Communication linked to the invoice), and the totals are
  computed on exactly the same invoices.
"""

import hashlib
import hmac
import re
import secrets

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, flt, get_url, getdate, today
from frappe.utils.password import get_encryption_key

COOKIE = "sijill_portal"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_REQUESTS_PER_EMAIL = 3
MAX_ATTEMPTS = 5
PARTY_TYPES = ("Customer", "Supplier")


# --- helpers -------------------------------------------------------------------------------------------------


def _settings():
	settings = frappe.get_cached_doc("Correspondence Settings")
	if not settings.portal_enabled:
		frappe.throw(_("The client portal is not available."), frappe.PermissionError)
	return settings


def _digest(value: str) -> str:
	return hmac.new(get_encryption_key().encode(), value.encode(), hashlib.sha256).hexdigest()


def _normalize(email) -> str:
	email = (email or "").strip().lower() if isinstance(email, str) else ""
	return email if len(email) <= 140 and EMAIL_RE.match(email) else ""


def find_parties(email: str) -> list[tuple[str, str]]:
	"""Enabled Customers and Suppliers that have this email address on file: on a linked Contact, or in the
	party's own email field."""
	email = _normalize(email)
	if not email:
		return []
	parties = set()
	contacts = frappe.get_all("Contact Email", filters={"email_id": email}, pluck="parent")
	if contacts:
		for link in frappe.get_all(
			"Dynamic Link",
			filters={
				"parenttype": "Contact",
				"parent": ("in", contacts),
				"link_doctype": ("in", PARTY_TYPES),
			},
			fields=["link_doctype", "link_name"],
		):
			parties.add((link.link_doctype, link.link_name))
	for party_type in PARTY_TYPES:
		if frappe.get_meta(party_type).has_field("email_id"):
			for name in frappe.get_all(party_type, filters={"email_id": email}, pluck="name"):
				parties.add((party_type, name))
	return sorted(
		(party_type, name)
		for party_type, name in parties
		if frappe.db.exists(party_type, name) and not frappe.db.get_value(party_type, name, "disabled")
	)


def _code_key(email):
	return f"sijill_portal_code:{_digest(email)}"


def _session_key(token):
	return f"sijill_portal_session:{_digest(token)}"


def get_session() -> dict | None:
	token = frappe.request.cookies.get(COOKIE) if getattr(frappe, "request", None) else None
	if not token or not isinstance(token, str) or len(token) > 128:
		return None
	return frappe.cache.get_value(_session_key(token))


def _require_session() -> dict:
	_settings()
	session = get_session()
	if not session or not session.get("parties"):
		frappe.throw(_("Please sign in again."), frappe.AuthenticationError)
	return session


def _party_names(session, party_type):
	return [name for pt, name in session["parties"] if pt == party_type]


# --- sign-in ---------------------------------------------------------------------------------------------------


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def request_code(email: str) -> dict:
	settings = _settings()
	email = _normalize(email)
	answer = {"message": _("If this email address is on file, a sign-in code has been sent to it.")}
	if not email:
		return answer
	counter_key = f"sijill_portal_requests:{_digest(email)}"
	requests = cint(frappe.cache.get_value(counter_key))
	if requests >= MAX_REQUESTS_PER_EMAIL:
		return answer
	frappe.cache.set_value(counter_key, requests + 1, expires_in_sec=15 * 60)
	parties = find_parties(email)
	if not parties:
		return answer
	code = f"{secrets.randbelow(1_000_000):06d}"
	minutes = cint(settings.code_valid_minutes) or 10
	frappe.cache.set_value(
		_code_key(email),
		{"code": _digest(f"{email}:{code}"), "attempts": 0},
		expires_in_sec=minutes * 60,
	)
	frappe.sendmail(
		recipients=[email],
		subject=_("Your sign-in code: {0}").format(code),
		message=_(
			"Your sign-in code for the client portal is <b>{0}</b>. It is valid for {1} minutes. "
			"If you did not ask for it, you can ignore this email."
		).format(code, minutes),
		now=True,
	)
	return answer


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60)
def verify_code(email: str, code: str) -> dict:
	settings = _settings()
	email = _normalize(email)
	code = (code or "").strip() if isinstance(code, str) else ""
	failure = _("The code is not correct or has expired. Ask for a new code.")
	key = _code_key(email) if email else None
	stored = frappe.cache.get_value(key) if key else None
	if not stored or not re.fullmatch(r"\d{6}", code):
		if stored:
			_count_attempt(key, stored)
		frappe.throw(failure, frappe.AuthenticationError)
	if not hmac.compare_digest(stored["code"], _digest(f"{email}:{code}")):
		_count_attempt(key, stored)
		frappe.throw(failure, frappe.AuthenticationError)
	frappe.cache.delete_value(key)
	parties = find_parties(email)
	if not parties:
		frappe.throw(failure, frappe.AuthenticationError)
	token = secrets.token_urlsafe(32)
	minutes = cint(settings.session_minutes) or 60
	frappe.cache.set_value(
		_session_key(token), {"email": email, "parties": parties}, expires_in_sec=minutes * 60
	)
	frappe.local.cookie_manager.set_cookie(
		COOKIE,
		token,
		max_age=minutes * 60,
		secure=get_url().startswith("https"),
		httponly=True,
		samesite="Strict",
	)
	return {"ok": True}


def _count_attempt(key, stored):
	stored["attempts"] = cint(stored.get("attempts")) + 1
	if stored["attempts"] >= MAX_ATTEMPTS:
		frappe.cache.delete_value(key)
	else:
		ttl = frappe.cache.ttl(frappe.cache.make_key(key))
		frappe.cache.set_value(key, stored, expires_in_sec=ttl if ttl and ttl > 0 else 60)


@frappe.whitelist(allow_guest=True, methods=["POST"])
def sign_out() -> dict:
	token = frappe.request.cookies.get(COOKIE) if getattr(frappe, "request", None) else None
	if token and isinstance(token, str) and len(token) <= 128:
		frappe.cache.delete_value(_session_key(token))
	frappe.local.cookie_manager.delete_cookie(COOKIE)
	return {"ok": True}


# --- data (read-only) ------------------------------------------------------------------------------------------


def sent_invoices(customers: list[str]) -> list[str]:
	"""Submitted Sales Invoices of these customers that were emailed from the system."""
	if not customers:
		return []
	invoices = frappe.get_all(
		"Sales Invoice", filters={"customer": ("in", customers), "docstatus": 1}, pluck="name"
	)
	if not invoices:
		return []
	sent = frappe.get_all(
		"Communication",
		filters={
			"reference_doctype": "Sales Invoice",
			"reference_name": ("in", invoices),
			"communication_medium": "Email",
			"sent_or_received": "Sent",
			"communication_type": "Communication",
		},
		pluck="reference_name",
		distinct=True,
	)
	return sorted(set(sent))


STATE_LABELS = {
	"paid": lambda: _("Paid", context="Client Portal"),
	"partly_paid": lambda: _("Partly Paid", context="Client Portal"),
	"due": lambda: _("Due", context="Client Portal"),
	"overdue": lambda: _("Overdue", context="Client Portal"),
	"credit_note": lambda: _("Credit Note", context="Client Portal"),
}


def payment_state(row, invoiced: float) -> str:
	"""From the standard Sales Invoice values only: outstanding_amount and due_date (no custom accounting).
	overdue: something is still owed after the due date; partly_paid: part paid, still within the due date;
	due: nothing paid yet, still within the due date; paid: nothing outstanding."""
	outstanding = flt(row.outstanding_amount)
	if row.is_return:
		return "credit_note"
	if outstanding <= 0:
		return "paid"
	if row.due_date and getdate(row.due_date) < getdate(today()):
		return "overdue"
	if outstanding < invoiced:
		return "partly_paid"
	return "due"


def get_invoices(customers: list[str]) -> tuple[list[dict], list[dict]]:
	names = sent_invoices(customers)
	if not names:
		return [], []
	rows = frappe.get_all(
		"Sales Invoice",
		filters={"name": ("in", names), "docstatus": 1},
		fields=[
			"name",
			"customer",
			"customer_name",
			"posting_date",
			"due_date",
			"currency",
			"grand_total",
			"rounded_total",
			"outstanding_amount",
			"is_return",
			"status",
		],
		order_by="posting_date desc, name desc",
	)
	totals = {}
	invoices = []
	for row in rows:
		invoiced = flt(row.rounded_total) or flt(row.grand_total)
		total = totals.setdefault(row.currency, {"currency": row.currency, "invoiced": 0, "outstanding": 0})
		total["invoiced"] += invoiced
		total["outstanding"] += flt(row.outstanding_amount)
		state = payment_state(row, invoiced)
		invoices.append(
			{
				"name": row.name,
				"party": row.customer_name or row.customer,
				"date": frappe.utils.formatdate(row.posting_date),
				"due_date": frappe.utils.formatdate(row.due_date) if row.due_date else "",
				"currency": row.currency,
				"total": invoiced,
				"paid": invoiced - flt(row.outstanding_amount),
				"outstanding": flt(row.outstanding_amount),
				"state": state,
				"state_label": STATE_LABELS[state](),
			}
		)
	for total in totals.values():
		total["paid"] = total["invoiced"] - total["outstanding"]
	return invoices, list(totals.values())


def get_letters(session) -> list[dict]:
	letters = []
	for party_type, name in session["parties"]:
		for row in frappe.get_all(
			"Outgoing Letter",
			filters={"letter_party_type": party_type, "letter_party": name, "docstatus": 1},
			fields=["name", "letter_no", "letter_date", "letter_type", "subject", "status", "party_name"],
		):
			letters.append(
				{
					"doctype": "Outgoing Letter",
					"name": row.name,
					"direction": _("From us", context="Client Portal"),
					"number": row.letter_no,
					"sort": str(row.letter_date),
					"date": frappe.utils.formatdate(row.letter_date),
					"type": _(row.letter_type, context="Letter Type"),
					"subject": row.subject,
					"status": _(row.status, context="Outgoing Letter"),
					"party": row.party_name,
					"pdf": True,
				}
			)
		for row in frappe.get_all(
			"Incoming Letter",
			filters={"letter_party_type": party_type, "letter_party": name, "docstatus": 1},
			fields=[
				"name",
				"their_reference_no",
				"received_on",
				"letter_type",
				"subject",
				"status",
				"party_name",
			],
		):
			letters.append(
				{
					"doctype": "Incoming Letter",
					"name": row.name,
					"direction": _("From you", context="Client Portal"),
					"number": row.their_reference_no or "",
					"sort": str(row.received_on),
					"date": frappe.utils.formatdate(row.received_on),
					"type": _(row.letter_type, context="Letter Type") if row.letter_type else "",
					"subject": row.subject,
					"status": _(row.status, context="Incoming Letter"),
					"party": row.party_name,
					"pdf": False,
				}
			)
	letters.sort(key=lambda r: r["sort"], reverse=True)
	for row in letters:
		row.pop("sort")
	return letters


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=120, seconds=60 * 60)
def get_portal_data() -> dict:
	settings = frappe.get_cached_doc("Correspondence Settings")
	session = _require_session()
	customers = _party_names(session, "Customer")
	data = {
		"parties": [
			{"type": _(pt), "name": frappe.db.get_value(pt, name, f"{pt.lower()}_name") or name}
			for pt, name in session["parties"]
		],
		"letters": get_letters(session),
		"show_invoices": bool(settings.show_invoices and customers),
	}
	if data["show_invoices"]:
		data["invoices"], data["totals"] = get_invoices(customers)
	return data


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=60, seconds=60 * 60)
def download_pdf(doctype: str, name: str):
	settings = frappe.get_cached_doc("Correspondence Settings")
	session = _require_session()
	if not isinstance(name, str) or not name:
		raise frappe.PermissionError
	if doctype == "Outgoing Letter":
		row = frappe.db.get_value(
			"Outgoing Letter",
			name,
			["docstatus", "letter_party_type", "letter_party", "letter_no"],
			as_dict=True,
		)
		if (
			not row
			or row.docstatus != 1
			or (row.letter_party_type, row.letter_party) not in {tuple(p) for p in session["parties"]}
		):
			raise frappe.PermissionError
		print_format, filename = "Outgoing Letter", row.letter_no
	elif doctype == "Sales Invoice":
		customers = _party_names(session, "Customer")
		if not settings.show_invoices or name not in sent_invoices(customers):
			raise frappe.PermissionError
		print_format, filename = settings.sales_invoice_print_format, name
	else:
		raise frappe.PermissionError

	frappe.flags.ignore_print_permissions = True
	try:
		pdf = frappe.get_print(doctype, name, print_format=print_format, as_pdf=True)
	finally:
		frappe.flags.ignore_print_permissions = False
	frappe.local.response.filename = f"{re.sub(r'[^A-Za-z0-9._-]+', '-', filename or name)}.pdf"
	frappe.local.response.filecontent = pdf
	frappe.local.response.type = "pdf"
