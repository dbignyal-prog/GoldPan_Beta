# Microsoft Store listing - draft text (copy into Partner Center)

Edit anything that doesn't match how you want to present the tool. Keep claims modest and true.

## App name
Goldpan_03_Beta
(Tip: app names are hard to change later. Consider reserving a plain product name such as "Goldpan" if it is free, and keeping "03 Beta" as a build label only.)

## Short description
Fast, offline data extraction from receipts and bank statements into a table you can export.

## Description
Goldpan reads a folder of receipt photos, scanned documents and PDFs and pulls out the details you ask for, one row per file. Everything runs on your computer. Your documents are never uploaded.

How it works:
1. Choose a folder of pictures or PDFs.
2. Type the columns you want, one per line (for example Merchant, Date, Total, GST, ABN).
3. Press Run, review the table, then export to CSV or Excel.

Built-in smart fields cover common receipt and bank-statement details such as merchant, date, total, GST, ABN, BSB, account number, statement period and opening and closing balances. Any other column name is matched by its label on the page, and you can add your own pattern for tricky fields.

Rows are highlighted when a field is missing or the text was hard to read, so you know exactly what to check.

This is a beta. Text recognition can make mistakes, so please check the results before relying on them. Goldpan is not accounting, tax or legal advice.

Built by Applied AI Mates, workflow automation for accounting and professional services firms. Open source under the Apache 2.0 licence.

## Features (one line each)
- Reads photos, scans and PDFs, one row per file
- Runs entirely offline: nothing leaves your computer
- Type the columns you want; built-in fields for receipts and bank statements
- Flags uncertain rows so you know what to check
- Exports to CSV and Excel

## Search terms (up to 7)
receipt scanner, OCR, bank statement, invoice data extraction, accounting, bookkeeping, PDF to Excel

## Suggested category
Business (or Productivity)

## What's new in this version
First public beta.

## Contact and links
- Website: https://appliedaimates.au
- Support email: info@appliedaimates.au
- Privacy policy URL: (publish store/privacy-policy.md on your website and paste the link here)
- Source code and licence: your repository link, Apache License 2.0

## Age rating questionnaire
Answer "No" to the content questions (no violence, no user-generated content, no online interaction, no purchases). Answer honestly if your situation differs.

## Screenshots
Partner Center lists the exact image sizes it needs. Prepare at least one screenshot of the app showing a results table, made with made-up receipts. Never show real client documents.

## Notes for certification (paste into the "Notes for certification" box)
Goldpan is an offline desktop app, packaged as MSIX with the runFullTrust capability. Full trust is needed because it reads pictures and PDFs from any folder the user chooses and writes CSV/XLSX exports to any location the user chooses, and it bundles its own OCR engine and PDF reader. It needs no account or sign-in and makes no network connections; the only link is a button that opens the publisher's website in the browser.

How to test: launch the app, click Browse and pick a folder containing a few receipt images or PDFs, leave the default columns (Merchant, Date, Total, GST, ABN), press Run, and a table appears with one row per file. Then click Export CSV / XLSX to save the table. A small sample folder is available at: (paste a link to a few made-up sample receipts on your website).
