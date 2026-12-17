app_name = "sijill"
app_title = "Sijill"
app_publisher = "SDCE"
app_description = (
	"Financial and operational reports for ERPNext, the Saudi VAT return and official correspondence"
)
app_email = "info@sdce.sa"
app_license = "gpl-3.0"

required_apps = ["erpnext"]

# NOTE: app_logo_url is intentionally NOT set: on a shared site the last installed app's
# app_logo_url replaces the navbar / login logo for every user. The Sijill logo is carried by the
# Desktop Icon (sijill/desktop_icon/sijill.json) and add_to_apps_screen.
add_to_apps_screen = [
	{
		"name": "sijill",
		"logo": "/assets/sijill/images/sijill-logo.svg",
		"title": "Sijill",
		"route": "/desk/sijill",
		"has_permission": "sijill.utils.has_app_permission",
	}
]

# Sijill's dual-tone module icons (sidebar headers and dock), drawn on the same grid and in the same two
# tones as Frappe's and ERPNext's, so the Sijill and Correspondence headers match the rest of the desk.
# Desktop tiles come from public/icons/desktop_icons/{solid,subtle}/, which Frappe finds by label.
app_include_icons = ["/assets/sijill/icons/module-icons.svg"]

before_install = "sijill.correspondence.setup.before_install"
after_install = "sijill.correspondence.setup.after_install"

# Font family and line spacing in the letter body editor (Outgoing Letter, Letter Template), and the dialog that
# places the company stamp on a letter.
doctype_js = {
	"Outgoing Letter": ["public/js/letter_editor.js", "public/js/letter_stamp.js"],
	"Letter Template": "public/js/letter_editor.js",
}

# Letters on the party and project dashboards.
override_doctype_dashboards = {
	"Customer": "sijill.correspondence.dashboard.customer",
	"Supplier": "sijill.correspondence.dashboard.supplier",
	"Employee": "sijill.correspondence.dashboard.employee",
	"Project": "sijill.correspondence.dashboard.project",
	"Contract": "sijill.correspondence.dashboard.contract",
}

# Letters on the standard customer and supplier portal (sijill/correspondence/portal.py). Invoices stay on
# ERPNext's own /invoices page.
website_route_rules = [
	{"from_route": "/letters", "to_route": "Outgoing Letter"},
	{"from_route": "/received-letters", "to_route": "Incoming Letter"},
]
# One entry per route (Portal Settings keeps one role per route), so no role: the lists show only the
# signed-in user's own parties' letters and are empty for anyone else.
standard_portal_menu_items = [
	{"title": "Letters from Us", "route": "/letters", "reference_doctype": "Outgoing Letter"},
	{"title": "Letters from You", "route": "/received-letters", "reference_doctype": "Incoming Letter"},
]
has_website_permission = {
	"Outgoing Letter": "sijill.correspondence.portal.has_website_permission",
	"Incoming Letter": "sijill.correspondence.portal.has_website_permission",
}

# The QR code and the company stamp on an approved letter's print.
jinja = {
	"methods": [
		"sijill.correspondence.verify.sijill_letter_qr",
		"sijill.correspondence.stamp.sijill_letter_stamp",
		"sijill.correspondence.stamp.sijill_stamp_placement",
	]
}

# The files of an email get plain names before they are written (sijill/correspondence/attachments.py).
extend_doctype_class = {"File": ["sijill.correspondence.attachments.EmailFile"]}

# An Outgoing Letter emailed from its form is marked Sent. The text of a received email is cleaned, because it
# shows on the timeline of every document the email is linked to.
doc_events = {
	"Communication": {
		"validate": "sijill.correspondence.incoming_email.clean_received_email",
		"after_insert": "sijill.correspondence.email.on_communication",
		"on_trash": [
			"sijill.correspondence.email.on_communication_deleted",
			"sijill.correspondence.incoming_email.on_email_deleted",
		],
	},
}

# Desk only: decode the boot copy of Currency symbols stored as "&#x20C1;" (see sijill/boot.py).
# Remove when upstream fixes frappe/frappe#48785 (docs/releases/KNOWN-ISSUES.md).
boot_session = "sijill.boot.unescape_currency_symbols"

fixtures = [
	{
		"dt": "Custom Field",
		"filters": [
			[
				"name",
				"in",
				[
					"Purchase Invoice-sijill_buyer_details_verified",
					"Journal Entry-sijill_buyer_details_verified",
				],
			]
		],
	}
]
