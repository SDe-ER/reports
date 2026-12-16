# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

import json
import re
import unittest
from pathlib import Path

import frappe

from sijill import hooks
from sijill.utils import has_app_permission


class TestNavigation(unittest.TestCase):
	def test_workspace_links_resolve(self):
		workspace = frappe.get_doc("Workspace", "Sijill")
		self.assertEqual(workspace.module, "Sijill")
		self.assertTrue(workspace.public)
		for link in workspace.links:
			if link.type == "Link":
				self.assertTrue(frappe.db.exists(link.link_type, link.link_to), link.link_to)
		for shortcut in workspace.shortcuts:
			self.assertTrue(frappe.db.exists(shortcut.type, shortcut.link_to), shortcut.link_to)
		blocks = json.loads(workspace.content)
		names = {s.label for s in workspace.shortcuts}
		for block in blocks:
			if block["type"] == "shortcut":
				self.assertIn(block["data"]["shortcut_name"], names)

	def test_home_page_has_letter_shortcuts(self):
		workspace = frappe.get_doc("Workspace", "Sijill")
		shortcuts = {(s.type, s.link_to) for s in workspace.shortcuts}
		for doctype in ("Outgoing Letter", "Incoming Letter", "Letter Template"):
			self.assertIn(("DocType", doctype), shortcuts)
		cards = {
			block["data"].get("card_name")
			for block in json.loads(workspace.content)
			if block["type"] == "card"
		}
		self.assertIn("Correspondence", cards)
		self.assertIn("Correspondence", {link.label for link in workspace.links if link.type == "Card Break"})

	def test_sidebar_lists_every_report_and_the_settings(self):
		sidebar = frappe.get_doc("Sidebar", "Sijill")
		targets = {(item.link_type, item.link_to) for item in sidebar.items if item.type == "Link"}
		for report in frappe.get_all("Report", filters={"module": "Sijill"}, pluck="name"):
			self.assertIn(("Report", report), targets)
		self.assertIn(("DocType", "KSA VAT Settings"), targets)
		self.assertIn(("Workspace", "Sijill"), targets)
		for doctype in (
			"Outgoing Letter",
			"Incoming Letter",
			"Letter Template",
			"Letter Type",
		):
			self.assertIn(("DocType", doctype), targets)
		self.assertIn(("Workspace", "Correspondence"), targets)

	def test_correspondence_workspace_links_resolve(self):
		workspace = frappe.get_doc("Workspace", "Correspondence")
		self.assertEqual(workspace.module, "Correspondence")
		for link in workspace.links:
			if link.type == "Link":
				self.assertTrue(frappe.db.exists(link.link_type, link.link_to), link.link_to)
		for shortcut in workspace.shortcuts:
			if shortcut.type in ("DocType", "Report", "Page"):
				self.assertTrue(frappe.db.exists(shortcut.type, shortcut.link_to), shortcut.link_to)

	def test_app_permission(self):
		self.assertTrue(has_app_permission())

	def test_correspondence_sidebar_lists_letters_only(self):
		"""Letters are registered by hand with their scanned copy; email is not part of the letters screens."""
		sidebar = frappe.get_doc("Sidebar", "Correspondence")
		self.assertEqual(sidebar.module, "Correspondence")
		links = {(item.link_type, item.link_to) for item in sidebar.items if item.type == "Link"}
		for doctype in ("Outgoing Letter", "Incoming Letter", "Letter Template", "Letter Type"):
			self.assertIn(("DocType", doctype), links)
		self.assertIn(("Workspace", "Correspondence"), links)
		self.assertNotIn(("DocType", "Communication"), links)

	def test_no_email_buttons_on_the_letter_screens(self):
		self.assertNotIn("Communication", hooks.doctype_js)
		script = Path(
			frappe.get_app_path(
				"sijill", "correspondence", "doctype", "outgoing_letter", "outgoing_letter.js"
			)
		).read_text()
		self.assertNotIn("Send by Email", script)

	def test_letters_have_a_desktop_tile(self):
		"""Frappe imports shipped tiles only on a site that uses the icon grid, so the shipped row is
		checked as Sijill ships it, and its sidebar must exist for the tile to open."""
		path = Path(frappe.get_app_path("sijill", "desktop_icon", "correspondence.json"))
		icon = json.loads(path.read_text())
		self.assertEqual(
			(icon["doctype"], icon["name"], icon["app"]), ("Desktop Icon", "Correspondence", "sijill")
		)
		self.assertEqual((icon["link_type"], icon["link_to"]), ("Workspace Sidebar", "Correspondence"))
		self.assertTrue(frappe.db.exists("Sidebar", icon["link_to"]))

	def test_header_icons_come_from_the_registered_sprite(self):
		"""Each Sijill sidebar header names a dual-tone symbol that Sijill's own sprite carries, and the
		sprite is registered, so the header never falls back to a blank icon."""
		self.assertIn("/assets/sijill/icons/module-icons.svg", frappe.get_hooks("app_include_icons"))
		sprite = Path(frappe.get_app_path("sijill", "public", "icons", "module-icons.svg")).read_text()
		symbols = set(re.findall(r'<symbol[^>]*\bid="icon-([a-z0-9-]+)"', sprite))
		for name in ("Sijill", "Correspondence"):
			header = frappe.db.get_value("Sidebar", name, "header_icon")
			self.assertTrue(header.endswith("-duotone"), header)
			self.assertIn(header, symbols)

	def test_desktop_tiles_have_both_styles(self):
		"""Frappe picks a tile's picture by its label, in the user's Solid or Subtle style."""
		base = Path(frappe.get_app_path("sijill", "public", "icons", "desktop_icons"))
		for label in ("Sijill", "Correspondence"):
			for style in ("solid", "subtle"):
				self.assertTrue((base / style / f"{frappe.scrub(label)}.svg").exists(), (label, style))
