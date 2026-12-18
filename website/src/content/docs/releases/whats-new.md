---
title: What's new
description: Every change to Sijill in plain language.
sidebar:
  order: 1
---

This page lists every change in plain language, newest first.

:::note[Merged is not released, released is not deployed]
A change listed here is in the code once its pull request is merged. A site runs it only after that site is
upgraded.
:::

## Next release

### Stamp on the SDCE letter formats

- The formats **Outgoing Letter - SDCE** and **Outgoing Letter - SDCE (English)** print the company stamp and the QR code of
  an approved letter, and a heading never stays alone at the end of a page. See
  [Letters](/reports/correspondence/letters/).

### Company stamp on letters (version 0.3.2)

- Approved outgoing letters can carry the company stamp. Its angle and place are set automatically, or by hand in the
  **Stamp** section or with **Adjust Stamp**, with a mouse or a finger. Earlier letters print as before. See
  [Letters](/reports/correspondence/letters/).

### Letters without email (version 0.3.1)

- The Sijill home page shows shortcuts to outgoing letters, incoming letters and templates, and a Correspondence card.
- Letters are registered by hand: each gets its number, and an incoming letter keeps its scanned copy and notes. The
  email buttons and the Incoming Emails list are gone from the letter screens.

### Correspondence in the sidebar and email (version 0.3.0)

- **Correspondence** has its own sidebar and its own tile on the desktop, and the Sijill and Correspondence icons now
  match the rest of the desk.
- **Incoming Emails** in the Correspondence sidebar lists the emails the company mailbox received. **Register as
  Incoming Letter** on an email makes a draft incoming letter from it, with its attachments. See
  [Letters](/reports/correspondence/letters/).

### Correspondence (version 0.2.0)

- New page **Correspondence** with **Outgoing Letter** and **Incoming Letter**, letter types for contracting work,
  Arabic and English templates you can edit, and a toolbar like a word processor.
- A letter gets its official number from a yearly series when it is first saved, and a Correspondence Manager approves
  it. Approved letters cannot be deleted, only cancelled. Deleting a draft can leave its number unused.
- Every approved letter prints a QR code that opens a page confirming the letter is genuine.
- Incoming letters can ask for a reply by a date, with reminders before and after it.
- Letters on the standard customer and supplier portal: a contact added under Portal Users signs in the usual way and
  sees the letters of their own company. Their invoices stay on ERPNext's own invoices page.
  See [Letters](/reports/correspondence/letters/).

### Documentation

- New section **ZATCA**: the Saudi VAT obligations behind the VAT return report, each with a link to its official
  ZATCA source.

### The Sijill page

- New page **Sijill** with the VAT reports and settings in its sidebar, on the apps screen and as a desktop icon.
  Every report added later appears there too.

### KSA VAT Return and KSA VAT Return Detail

- New report **KSA VAT Return**: the Saudi VAT return, fields 1 to 16, with amount, adjustment and VAT columns, and
  an A4 print view.
- New report **KSA VAT Return Detail**: the vouchers behind every amount, with invoice numbers, parties, tax IDs and
  totals, and Excel or PDF export.
- New form **KSA VAT Settings**: the Output VAT, Input VAT and VAT Settlement accounts of each company.
- Arabic translation of every label.
