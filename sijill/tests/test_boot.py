# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import unittest

import frappe
from frappe.boot import get_bootinfo

from sijill.boot import unescape_currency_symbols

SAR_ENTITY = "&#x20C1;"
SAR_CHAR = "⃁"


def currency_row(name, symbol):
	return frappe._dict(doctype=":Currency", name=name, symbol=symbol, symbol_on_right=1)


class TestBootCurrencySymbols(unittest.TestCase):
	def test_hook_is_registered(self):
		self.assertIn("sijill.boot.unescape_currency_symbols", frappe.get_hooks("boot_session"))

	def test_numeric_entity_becomes_the_character(self):
		bootinfo = frappe._dict(docs=[currency_row("SAR", SAR_ENTITY)])
		unescape_currency_symbols(bootinfo)
		self.assertEqual(bootinfo.docs[0].symbol, SAR_CHAR)

	def test_decimal_entity_becomes_the_character(self):
		bootinfo = frappe._dict(docs=[currency_row("SAR", "&#8385;")])
		unescape_currency_symbols(bootinfo)
		self.assertEqual(bootinfo.docs[0].symbol, SAR_CHAR)

	def test_plain_symbols_are_unchanged(self):
		bootinfo = frappe._dict(
			docs=[currency_row("SAR", SAR_CHAR), currency_row("USD", "$"), currency_row("XYZ", None)]
		)
		unescape_currency_symbols(bootinfo)
		self.assertEqual([d.symbol for d in bootinfo.docs], [SAR_CHAR, "$", None])

	def test_references_that_decode_to_markup_are_left_alone(self):
		for symbol in ("&#60;b&#62;", "&#x26;", "&#34;", "&amp;", "&#0;", "&#xD800;", "&#x110000;", "&#9;"):
			bootinfo = frappe._dict(docs=[currency_row("BAD", symbol)])
			unescape_currency_symbols(bootinfo)
			self.assertEqual(bootinfo.docs[0].symbol, symbol)

	def test_each_reference_is_judged_on_its_own(self):
		bootinfo = frappe._dict(
			docs=[currency_row("SAR", SAR_ENTITY + "'"), currency_row("MIX", "&#36;&#60;")]
		)
		unescape_currency_symbols(bootinfo)
		self.assertEqual([d.symbol for d in bootinfo.docs], [SAR_CHAR + "'", "$&#60;"])

	def test_other_boot_docs_are_untouched(self):
		other = frappe._dict(doctype="Country", name="Saudi Arabia", symbol=SAR_ENTITY)
		bootinfo = frappe._dict(docs=[other])
		unescape_currency_symbols(bootinfo)
		self.assertEqual(other.symbol, SAR_ENTITY)

	def test_bootinfo_without_docs(self):
		unescape_currency_symbols(frappe._dict())

	def test_real_boot_path_decodes_and_keeps_the_stored_symbol(self):
		# get_bootinfo() runs boot_session hooks after load_currency_docs; the stored value must not change.
		frappe.set_user("Administrator")
		try:
			frappe.db.set_value("Currency", "SAR", {"symbol": SAR_ENTITY, "enabled": 1})
			bootinfo = get_bootinfo()
			sar = [d for d in bootinfo.docs if d.get("doctype") == ":Currency" and d.get("name") == "SAR"]
			self.assertEqual([d.symbol for d in sar], [SAR_CHAR])
			self.assertEqual(frappe.db.get_value("Currency", "SAR", "symbol"), SAR_ENTITY)
		finally:
			frappe.db.rollback()
