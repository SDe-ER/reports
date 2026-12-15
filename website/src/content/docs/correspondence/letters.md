---
title: Letters
description: Outgoing and incoming letters, templates, approval, official numbers, QR verification and the client portal.
sidebar:
  order: 1
---

The **Correspondence** page keeps the company's official letters: **Outgoing Letter** for letters you send and
**Incoming Letter** for letters you receive. Open it from the **Sijill** sidebar, the apps screen, or the search bar.

## Writing an outgoing letter

1. New **Outgoing Letter**: pick the company, the **Letter Type**, the language (Arabic or English) and the party.
2. Optional: pick a **Template**. Its text is copied into **Subject** and **Body**, where you can edit it. The template
   itself does not change. You can also write the letter from scratch.
3. Format the body with the toolbar: bold, alignment, lists, tables, font and line spacing.
4. Financial letters (clearance, claims, guarantees) show **Total**, **Paid** and **Balance**. These are fields on the
   letter only. No accounting entry is made.
5. Add **References** to earlier letters. They print as "Ref:" lines with the letter number.

## Approval and the official number

| State | Who | What happens |
|---|---|---|
| Draft | Correspondence User | The letter is saved with a draft name (OUT-DRAFT-…). No official number yet. |
| Awaiting Approval | Correspondence User sends it | Only a Correspondence Manager can approve or reject it. |
| Rejected | Correspondence Manager | No number is used. It can be corrected and sent again. |
| Approved | Correspondence Manager | The letter is submitted and gets its **Letter No.** from the **Official Number Series**. |
| Cancelled | Correspondence Manager | The letter keeps its number and is marked cancelled. |

The number is taken only at approval, so the series has no gaps. Approved and cancelled letters cannot be deleted.
Each series restarts every year when it contains `.YYYY.`, like a voucher book. Set the series format in the
**Official Number Series** field options (Customize Form or Document Naming Settings). Incoming letters work the
same way: the **Registration No.** is given only when the letter is registered.

## Printing, sending and verifying

- The **Outgoing Letter** print format follows the letter's language and the company letter head.
- **Send by email** from the letter: the letter is marked **Sent**.
- Every approved letter prints a QR code. It opens the page `/letter_verify`, which shows only the letter number,
  date, recipient, issuer and whether the letter is valid or was cancelled. The QR carries a random code, not the
  letter number.

## Incoming letters and replies

- Register the sender's number and date. Tick **Reply Required** and set the date a reply is due: a reminder goes to
  the letter's owner and the Correspondence Managers two days before that date and once when it passes.
- **Reply** creates an Outgoing Letter with "Re:" and the sender's reference. Once it is approved the incoming letter
  shows **Replied**.
- Letters can be linked to a **Project** and a **Contract**, and appear on the dashboards of the Project, Contract,
  Customer and Supplier.

## Templates and letter types

**Letter Type** is a list you can extend. **Letter Template** holds Arabic and English text with placeholders such as
`{{ party_name }}`; use **Preview** to see it with the letter head, and **Duplicate** to start a new one. Each type and
language can have one default template.

## Client portal

Turned off until **Correspondence Settings > Client Portal Enabled** is ticked.

- A customer or supplier opens `/client_portal`, enters an email address that is on file for them (on a linked
  Contact or the party's email field) and receives a one-time code by email.
- After sign-in they see their approved letters, with a PDF for outgoing letters.
- Customers also see the Sales Invoices that were **emailed to them from the system**, with the total, paid and
  outstanding amounts, a status (paid, partly paid, due, overdue) and the PDF in the print format chosen in the
  settings. The totals at the top are computed on the same invoices.
- The portal is read-only. Code requests and attempts are limited, and the answer is the same whether or not the
  email address is on file.
