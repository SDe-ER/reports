# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

"""Show Outgoing and Incoming Letters on the Customer, Supplier, Employee, Project and Contract dashboards."""

from frappe import _

LETTERS = ["Outgoing Letter", "Incoming Letter"]


def _add(data, party_type=None):
	data = dict(data or {})
	if party_type:
		fieldnames = dict(data.get("non_standard_fieldnames") or {})
		for doctype in LETTERS:
			fieldnames[doctype] = "letter_party"
		data["non_standard_fieldnames"] = fieldnames
		dynamic = dict(data.get("dynamic_links") or {})
		dynamic["letter_party"] = [party_type, "letter_party_type"]
		data["dynamic_links"] = dynamic
	transactions = list(data.get("transactions") or [])
	transactions.append({"label": _("Correspondence"), "items": LETTERS})
	data["transactions"] = transactions
	return data


def customer(data):
	return _add(data, "Customer")


def supplier(data):
	return _add(data, "Supplier")


def employee(data):
	return _add(data, "Employee")


def project(data):
	return _add(data)


def contract(data):
	data = _add(data)
	fieldnames = dict(data.get("non_standard_fieldnames") or {})
	for doctype in LETTERS:
		fieldnames[doctype] = "contract"
	data["non_standard_fieldnames"] = fieldnames
	return data
