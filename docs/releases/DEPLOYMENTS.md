# Deployments

Public record of the Sijill versions deployed to the SDCE Production site. Versions, tags, commits and dates only;
the operational record (backups, images, checks) is kept in the private SDCE workspace.

| Version | Tag | Commit | Deployed (UTC) | Notes |
|---|---|---|---|---|
| 0.3.2 | [v0.3.2](https://github.com/SDe-ER/reports/releases/tag/v0.3.2) | `310fc77` | 2026-12-17 12:25 | Company stamp on approved outgoing letters, with automatic or manual placement; Correspondence Settings (migrate, adds columns only). |
| 0.3.1 | [v0.3.1](https://github.com/SDe-ER/reports/releases/tag/v0.3.1) | `1f2593e` | 2026-12-17 12:25 | Letter shortcuts on the Sijill home page; email taken off the letter screens. Deployed together with 0.3.2. |
| 0.3.0 | [v0.3.0](https://github.com/SDe-ER/reports/releases/tag/v0.3.0) | `d80e3f0` | 2026-12-16 19:18 | Correspondence sidebar and icons; register received emails as Incoming Letters (migrate) |
| 0.2.0 | [v0.2.0](https://github.com/SDe-ER/reports/releases/tag/v0.2.0) | `4f027eb` | 2026-12-16 05:28 | Correspondence module; upgrade from 0.1.6 (migrate). |
| 0.1.6 | [v0.1.6](https://github.com/SDe-ER/reports/releases/tag/v0.1.6) | `641fb3f` | 2026-12-02 09:00 | Desk shows the Saudi Riyal sign in the Customer/Supplier Overview and Project Costing cards (boot copy of the Currency symbol decoded; stored symbol, server prints, PDFs and ZATCA XML unchanged; see KNOWN-ISSUES.md, frappe/frappe#48785). No schema or patch change (migrate). |
| 0.1.5 (unchanged) | [v0.1.5](https://github.com/SDe-ER/reports/releases/tag/v0.1.5) | `6c5d1ab` | 2026-12-02 05:34 | Same Sijill code redeployed with the platform upgrade frappe 16.62.0, erpnext 16.61.0, hrms 16.60.1, ksa_compliance 0.63.1 (migrate). CI of v0.1.5 passed on frappe v16.62.0 / erpnext v16.61.0. |
| 0.1.5 | [v0.1.5](https://github.com/SDe-ER/reports/releases/tag/v0.1.5) | `6c5d1ab` | 2026-11-24 08:00 | VAT return built from invoices from a cutoff date (KSA VAT Settings); purchase data rules; report VAT Documents Requiring Completion; Custom Field fixture. Upgrade from 0.1.4 (migrate). |
| 0.1.4 | [v0.1.4](https://github.com/SDe-ER/reports/releases/tag/v0.1.4) | `a0e8d02` | 2026-11-23 23:50 | Bank name from the Bank Account's Bank on entries without a party; field 14 label "between SAR ±15,000" (en + ar). Upgrade from 0.1.3 (migrate). |
| 0.1.3 | [v0.1.3](https://github.com/SDe-ER/reports/releases/tag/v0.1.3) | `1a7e827` | 2026-11-23 22:29 | Effective VAT rate for "Actual" VAT rows (fields 7/10 and 1/3), bank name on entries without a party, print greys. Upgrade from 0.1.2 (migrate). |
| 0.1.2 | [v0.1.2](https://github.com/SDe-ER/reports/releases/tag/v0.1.2) | `2dab957` | 2026-11-23 18:03 | Sijill workspace, sidebar, desktop icon and apps-screen entry; standard print layout of the VAT return. Upgrade from 0.1.1 (migrate). |
| 0.1.1 | [v0.1.1](https://github.com/SDe-ER/reports/releases/tag/v0.1.1) | `0ad7e9c` | 2026-11-23 13:11 | VAT charged by the bank on its fees reported in field 7. Upgrade from 0.1.0 (migrate). |
| 0.1.0 | [v0.1.0](https://github.com/SDe-ER/reports/releases/tag/v0.1.0) | `08856d9` | 2026-11-23 11:13 | First install (`install-app sijill`). |

Rollback of an upgrade returns to the previous version's code only; data entered after the deployment is kept.
