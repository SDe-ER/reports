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

before_install = "sijill.correspondence.setup.before_install"
after_install = "sijill.correspondence.setup.after_install"

# Font family and line spacing in the letter body editor (Outgoing Letter, Letter Template).
doctype_js = {
	"Outgoing Letter": "public/js/letter_editor.js",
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

# Reply reminders for incoming letters that need an answer.
scheduler_events = {"daily": ["sijill.correspondence.reminders.send_reply_reminders"]}

# The QR code on an approved letter's print.
jinja = {"methods": ["sijill.correspondence.verify.sijill_letter_qr"]}

# An Outgoing Letter emailed from its form is marked Sent.
doc_events = {
	"Communication": {"after_insert": "sijill.correspondence.email.on_communication"},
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
