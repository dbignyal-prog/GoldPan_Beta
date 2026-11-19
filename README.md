# Goldpan_03_Beta

Fast, **offline** data extraction from receipts and bank statements.
Point it at a folder of pictures or PDFs, list the columns you want, and get **one row per file** -
ready to export to CSV or Excel.

Built by [Applied AI Mates](https://appliedaimates.au) - workflow automation for accounting and professional services firms.

> **Beta.** It works well on clean, labelled documents; always check the rows it flags yellow.

<!-- Add a screenshot here: ![Goldpan screenshot](docs/screenshot.png) -->

## Why it's different

- **Private by design.** Everything runs on your computer. Nothing is uploaded, and the code is open so you can check.
- **Fast.** Text-based PDFs are read directly (milliseconds). Photos and scanned PDFs use a lightweight OCR engine on your CPU.
- **Simple.** No templates to train. Type the column names you want.

## Quick start (from source)

Requires Python 3.10+.

```bash
python3 -m pip install -r requirements.txt
python3 goldpan.py
```

1. Choose a folder of images / PDFs (`.png .jpg .jpeg .bmp .tif .tiff .webp .pdf`).
2. Type the columns you want, one per line.
3. Press **Run**, then **Export CSV / XLSX**.

## Choosing columns

| You type | What happens |
|---|---|
| `Merchant`, `Date`, `Total`, `GST`, `ABN`, `BSB`, `Account Number`, `Statement Period`, `Opening Balance`, `Closing Balance` | Built-in smart fields (not case-sensitive) |
| Any other name, e.g. `Invoice No` | Finds that label on the page and takes the text after it (or on the next line) |
| `Reference No \| \d{6,}` | Finds the label, and the value must match your regular expression |

Rows are highlighted yellow and marked **Review** when a field is empty or OCR confidence is low.
One row is produced per file, so for multi-transaction bank statements you get header-level fields
(account, period, balances) rather than one row per transaction.

## Build a Windows installer (free)

Pushing a version tag builds `Goldpan_03_Beta-Setup-<version>.exe` with GitHub Actions
(PyInstaller + [Inno Setup](https://jrsoftware.org/isinfo.php)) and attaches it to a GitHub Release:

```bash
git tag v0.3.0-beta && git push --tags
```

Add a `logo.png` next to `goldpan.py` to show your logo in the app header.
Manual build: see `.github/workflows/build-windows.yml`.

## Extending

`run_ui(extension)` accepts an optional add-on object with `status()`, `actions` and `about_text()`
to show a status banner and buttons. The open-source app doesn't use it.

## Licence

Apache License 2.0 - see [LICENSE](LICENSE) and [NOTICE](NOTICE).
Third-party components are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

"Applied AI Mates" and the Goldpan name and logo are trademarks of Applied AI Mates.
The Apache licence covers the code, not these marks: forks should use their own name and branding.

## Contributing

Issues and pull requests are welcome. Real-world sample documents (with personal details removed)
that extract badly are the most useful thing you can report.

## Contact

[appliedaimates.au](https://appliedaimates.au) - info@appliedaimates.au
