# Changelog

All notable changes to Sijill are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Two more print formats for Outgoing Letter, kept in the app: "Outgoing Letter - SDCE" follows the letter's language and
  "Outgoing Letter - SDCE (English)" prints the English fields of a site that has them. On migrate they replace formats
  of the same names made on the site.

### Fixed
- Both formats draw the company stamp and the verification QR code of an approved letter. They had only an empty box for a
  hand-made stamp. Show Stamp, the angle and the shifts are those of the letter. The stamp takes its own room, so it
  never covers the text, its label, the QR code, the CC line or the footer: a shift up stops under the text and a shift
  sideways at the margin or the QR code.
- Both formats keep a bold heading on the page of the text after it, and the last lines of the letter on the page of the
  stamp.

## [0.3.2] - 2026-12-17

### Added
- Company stamp on Outgoing Letters. Correspondence Settings (new, for Correspondence Managers and System Managers)
  holds the stamp image as a private file, and whether new letters show it.
- Outgoing Letter has a Stamp section: Show Stamp, and Manual Stamp Placement with an angle and a shift in millimetres.
  Without manual placement the angle and the place follow the last three digits of the letter number. A Correspondence
  Manager can change these five fields on a draft and on an approved letter, and nothing else of an approved letter
  changes. Every change is in the letter's history. Correspondence Users see the values but cannot change them.
- Adjust Stamp on the letter opens its print with the stamp on it: drag it and turn it with a mouse or a finger. It
  writes the same manual placement fields.
- The Outgoing Letter print draws the stamp, 44 mm wide, over the stamp cell of approved letters only, without adding
  a page. The print holds a picture of the stamp at print size, never the stored file or its address. The public
  verification page does not show the stamp.

### Changed
- An approved letter is always printed as it was saved. A changed copy sent to the print page is not printed.
- A letter keeps its placement, not the image: replacing the image in the Settings changes the stamp on every letter that
  shows it. Letters written while there is no image do not ask for the stamp. One image serves the whole site.
- A site that customised the permissions of Outgoing Letter (Role Permissions Manager) must add level 1 there: write
  for the managers, read for Correspondence Users.
- Letters from before 0.3.2 carry no stamp and print as before, until a manager places the stamp on them.

## [0.3.1] - 2026-12-16

### Fixed
- The Sijill home page shows the letters too: a Correspondence row of shortcuts (Outgoing Letter, Incoming Letter,
  Letter Template) and a Correspondence card with the letter lists, beside Saudi VAT. The workspace file's `modified`
  moves forward so sites that already have Sijill pick it up on migrate.

### Changed
- Letters are registered by hand, with their number and, for incoming letters, the scanned letter and notes. Email is
  taken off the letter screens: no Send by Email on an Outgoing Letter, no Incoming Emails in the Correspondence
  sidebar, and no Register as Incoming Letter button on emails. Letters already linked to an email keep that link.

## [0.3.0] - 2026-12-16

### Added
- Correspondence has its own Sidebar (Correspondence module) and Desktop Icon, so letters open in their own section of
  the desk. The sidebar lists Outgoing and Incoming Letter, Incoming Emails, Letter Template and Letter Type.
- Dual-tone module icons for the Sijill and Correspondence sidebar headers (`public/icons/module-icons.svg`, registered
  with `app_include_icons`), on the same grid and tones as Frappe's and ERPNext's, and Solid and Subtle desktop tiles
  for both.
- Incoming Emails: received emails (standard Communication, without Spam and Trash) listed in the Correspondence
  sidebar. Register as Incoming Letter on a received email makes a draft Incoming Letter with the sender, subject,
  date, text and attachments, finds the sender's Customer, Supplier or Employee when exactly one contact matches, and
  links the email to the letter's timeline. Registering the same email again returns the same letter. The user needs to
  create Incoming Letters and to read the email under Frappe's own email rights. The PDF of the email, or else its
  first document or image, becomes the Scanned Letter; images inside the text do not. Company and From stay empty for
  the user to fill in when the email and the defaults do not give them.
- The text of received emails is always cleaned, and the files of emails get plain file names, when they are stored and when they
  are registered. A "<" that is not HTML, as in "Pipes <DN50", stays with the words after it. A file that cannot be copied to the letter is named in a message and does not stop the registration.
- Images embedded in the text of a received email are saved as private files, so a person who may not read the email does
  not see them on another document's timeline.
- Incoming Letter: read-only field Source Email (link to the Communication). A letter takes only an email that the user
  may read, or the registered email of the letter it amends.

## [0.2.0] - 2026-12-15

### Added
- Correspondence module: Outgoing Letter and Incoming Letter (submittable), with the master Letter Type (25 letter
  types for contracting, extendable), Letter Template (Arabic and English, placeholders, preview with the letter head,
  one default per type and language, Duplicate). Two roles: Correspondence User and Correspondence Manager. Built
  on standard Frappe and ERPNext features wherever one does the job.
- Approval workflow "Outgoing Letter Approval" (standard Workflow): Draft, Awaiting Approval, Rejected, Approved,
  Cancelled.
- Official numbers from a standard Naming Series, like a voucher book: the letter's number is its name, given when
  it is saved and restarting every year (`OUT-.YYYY.-.####` and `IN-.YYYY.-.####` by default; change the format in
  Document Naming Settings). A letter written without a template is numbered the same way. Approved and cancelled
  letters cannot be deleted, only cancelled, and keep their number.
- Templates are optional. Choosing one copies its text into the letter, where it stays editable; the template never
  changes. Placeholder values are HTML-escaped. Only the listed placeholders are replaced: template text is never run
  as code, so it cannot read other records.
- Reply to an Incoming Letter: a new Outgoing Letter with "Re:", the sender's reference and a link back. The
  Incoming Letter shows Replied and its reply. References print as "Ref:" lines with the letter number.
- Amounts on financial letters (clearance, claims): total, paid and balance as document fields only. No GL entry. They are in the company's currency.
- Print format "Outgoing Letter" in the approved SDCE print design (the same CSS as the CARD app's print formats),
  Arabic or English by the letter's language, with a QR code on approved letters.
- QR verification: a random token (not the letter number) opens the public page `/letter_verify`, which shows only
  the number, date, recipient, issuer and whether the letter is valid or was cancelled.
- Incoming Letter: "Reply Required" with a due date. Two standard Notifications (created on install, editable)
  alert the owner and the Correspondence Managers in the app two days before the date and the day after it, while
  the letter still waits for a reply.
- Links to Project and Contract on both letters, with the letters shown on the Project, Contract, Customer and
  Supplier dashboards.
- Send by email from the letter (standard email composer); the letter is marked Sent. Correspondence Users can also mark
  a letter as sent, attach the signed copy and archive it, without the right to submit letters.
- Word-like editor toolbar on letters and templates: font and line spacing added to the standard editor.
- Letters on the standard customer and supplier portal: a contact added under Portal Users on the Customer or
  Supplier signs in the standard way (a password, or a link by email when System Settings > Login with email link is
  on) and sees `/letters` (approved letters we sent them, each opening in the letter print) and `/received-letters`
  (letters they sent us). Read-only. Their invoices are on ERPNext's own `/invoices` page.
- Read-only API `sijill.correspondence.api.get_summary` for a Correspondence home page.
- Arabic translations for all new labels.

## [0.1.6] - 2026-12-02

### Fixed
- Desk: a Currency symbol stored as an HTML character reference (the Saudi Riyal sign `&#x20C1;`) no longer shows as
  literal text in the Customer and Supplier Overview cards and charts and in the Project Costing tab. A `boot_session`
  hook decodes the symbol only in the copy sent to the browser; the stored Currency, server-side prints and PDFs and ZATCA XML are
  unchanged. Temporary: remove it when [frappe/frappe#48785](https://github.com/frappe/frappe/issues/48785) is fixed
  (see [docs/releases/KNOWN-ISSUES.md](docs/releases/KNOWN-ISSUES.md)).

## [0.1.5] - 2026-11-24

### Added
- KSA VAT Settings: the date field "Output VAT from Sales Invoices only, from date". Empty: the rules are off and
  the return works as in earlier versions. From that date the KSA VAT Return is built from invoices. Output VAT is counted only from Sales Invoices (also credit and
  debit notes); another voucher with output VAT is left out and listed with the code
  OUTPUT_VAT_BY_JOURNAL_ENTRY (Journal Entry) or OUTPUT_VAT_SOURCE_NOT_ALLOWED, plus OUTPUT_REDUCTION_EXCLUDED when it
  reduces output VAT. Input VAT is counted only from Purchase Invoices and Journal Entries
  (INPUT_VAT_SOURCE_NOT_ALLOWED for other vouchers) that pass four rules: a supplier with a name, a real supplier invoice
  number (not empty, not a placeholder such as 0, - or N/A, not the voucher number) that is not used twice by the same
  supplier (compared without case and spaces; every copy is excluded; Journal Entries count only when they debit input
  VAT; Purchase Invoice returns are exempt from the duplicate check), a valid supplier VAT number (15 digits, starts and ends with 3)
  and the new check "Buyer details verified on supplier invoice". A missing attachment is only a warning. An excluded
  voucher that reduces input VAT also gets REDUCTION_EXCLUDED. Before the date nothing is left out; missing data is
  only listed as "Included (warning)".
- Report "VAT Documents Requiring Completion": one row per voucher that is excluded, warned about or (optionally) not
  reported, with the failed rules in English and Arabic and a link to the voucher.
- Custom Field "Buyer details verified on supplier invoice" on Purchase Invoice and Journal Entry (fixture).

### Changed
- KSA VAT Return Detail lists only the vouchers counted in the return, with invoice number, party name and tax ID on
  every row (a marker where data is missing). The filter "Show Excluded Entries" is removed; a button opens the new
  report.

## [0.1.4] - 2026-11-24

### Fixed
- KSA VAT Return field 14 label: corrections from previous periods "between SAR ±15,000" (was ±5,000), per ZATCA
  "Guideline for Tax Invoicing and Records under VAT Provisions", Version 3 (May 2026), section 10.4 and Implementing
  Regulations Article 63.
- KSA VAT Return Detail: a Journal Entry linked to a Bank Account shows the Bank's name; 0.1.3 showed the Bank Account's
  account holder (the company).

## [0.1.3] - 2026-11-24

### Fixed
- Invoices whose VAT row is an "Actual" amount (Item Wise Tax Detail stores rate 0) are reported as standard rated at
  the VAT account's Tax Rate (or the rate implied by the amounts, snapped to 15% / 5% within 0.5 points) instead of
  zero rated: their amounts move from field 10 (or 3) to field 7 (or 1). Fields 12, 13 and 16 do not change. A line is
  zero rated only when it carries no VAT. An item is counted once per effective rate, also when it has a rate row and an
  "Actual" row on the VAT accounts.
- KSA VAT Return Detail: a Journal Entry without a customer or supplier shows the Bank Account name, else the name of its
  bank or cash account, as party name; no tax ID is shown for it.
- Reclassification Journal Entries (Dr Output VAT / Cr revenue; Dr expense / Cr Input VAT) net against the original
  entry in the return; a test covers it.

### Changed
- KSA VAT Return print: the table header is #f3f3f3 and the table text #171717 (section-heading rows and the No column included),
  with the grey heading/total row fills and #d1d8dd borders, also when the site Print Style sets other colours with
  `!important` (rules scoped to the report's own classes; the site Print Style and Letter Heads
  are not changed). The label / value block no longer repeats the company, which stays on the line above the title.
  A test checks the colours, the scoping and the block.

## [0.1.2] - 2026-11-23

### Added
- **Sijill workspace**: a page of its own named Sijill (سِجِلّ) with the two VAT reports and KSA VAT Settings, a
  sidebar, an apps-screen entry and a desktop icon. Every new report is added to it; a test checks the sidebar lists
  every Sijill report.

### Changed
- KSA VAT Return print follows the standard print layout: small company line, title over a grey rule, a
  label / value block (company, VAT registration number, period, issue date), bordered grey table with section and
  total rows, and Prepared / Reviewed / Approved signature lines. The site Letter Head adds the logo, header and footer.
- `app_logo_url` removed from hooks so the app never replaces the site's own navbar / login logo.

## [0.1.1] - 2026-11-23

### Fixed
- VAT that a bank charges on its fees (Dr Input VAT, Cr Bank) is reported in field 7 again. Only entries that
  reduce a VAT account against bank or cash (paying the authority, receiving a refund) are excluded as settlements.
- The Arabic catalogue no longer re-translates strings that Frappe, ERPNext or HRMS already translate (for
  example "No", "Amount", "Voucher No"). Report-specific wording uses the translation context
  "KSA VAT Return", so the rest of the site keeps its own Arabic labels. A test blocks such overrides.
  "VAT Amount" and "VAT Registration Number" (translated by ksa_compliance) use the same context; the test now
  checks every installed app. (This fix is already in the v0.1.0 tag; the 0.1.0 notes did not list it.)

## [0.1.0] - 2026-11-23

### Added
- **KSA VAT Return**: the Saudi VAT return, fields 1 to 16, with Amount, Adjustment and VAT Amount columns, links
  from every amount to its transactions, and an A4 print view.
- **KSA VAT Return Detail**: the vouchers behind every amount (voucher, supplier / customer invoice number, party,
  tax ID, taxable amount, VAT, total including VAT, VAT account), with Excel / PDF export and "Show Excluded
  Entries".
- **KSA VAT Settings**: per company Output VAT, Input VAT and VAT Settlement accounts.
- Arabic translation of every label.
- Documentation site in English and Arabic: https://sde-er.github.io/reports/

### Fixed
- VAT payments and refunds booked through a VAT account against a bank or cash account are not reported as sales
  or purchase adjustments.
- A VAT journal entry on a VAT account without a Tax Rate stays in the standard rated field.

### Impact
- New DocTypes `KSA VAT Settings` and `KSA VAT Account`, two new reports. Read only: no change to existing
  documents, ledger entries or permissions.
- Rollback: `bench --site <site> uninstall-app sijill` removes the reports and settings only.

[Unreleased]: https://github.com/SDe-ER/reports/compare/v0.1.5...HEAD
[0.1.5]: https://github.com/SDe-ER/reports/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/SDe-ER/reports/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/SDe-ER/reports/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/SDe-ER/reports/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/SDe-ER/reports/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/SDe-ER/reports/releases/tag/v0.1.0
