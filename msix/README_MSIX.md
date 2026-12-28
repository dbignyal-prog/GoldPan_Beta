# Build without a Windows PC (GitHub Actions)

You can have GitHub build the Store package for you:

1. Copy this bundle into your repo (keep the folder structure) and commit it, including `.github/workflows/build-msix.yml` and `sample_docs/`.
2. Repo > Settings > Secrets and variables > Actions > **Variables** tab > New repository variable. Add these (they are not secret):
   - `STORE_IDENTITY_NAME` = the Package/Identity/Name from Partner Center
   - `STORE_PUBLISHER` = Package/Identity/Publisher (starts with `CN=`)
   - `STORE_PUBLISHER_DISPLAY_NAME` = Package/Properties/PublisherDisplayName
   - `STORE_DISPLAY_NAME` = the name you reserved (optional)
   - `STORE_VERSION` = 1.0.0.0 (optional; raise it for each update: 1.1.0.0, 1.2.0.0 ...)
3. Actions tab > **Build Microsoft Store package (MSIX)** > Run workflow.
4. When it is green, open the run, download the **store-package** artifact, unzip it, and upload the `.msix` in Partner Center.

The workflow also runs your app headless on `sample_docs` and fails if the results are wrong, so a broken build never reaches the Store.
What it cannot do: open the app window, or tell you whether Microsoft's certification will pass.
Add these lines to .gitignore: `msix_layout/`, `msix/store_ids.txt`, `installer_out/`, `selftest.csv`.

---

# Publishing Goldpan on the Microsoft Store (MSIX)

Why: Microsoft says apps installed from the Store never show the Windows SmartScreen "unrecognised app" warning, and MSIX packages are signed for you, so no certificate is needed.

Copy the contents of this kit into the top folder of your repo (next to goldpan.py): `build_msix.bat`, `msix\` and `store\`.
Add these lines to .gitignore: `msix_layout/`, `msix/store_ids.txt`, `installer_out/`.

## 1. Create the developer account (once)
- Go to storedeveloper.microsoft.com (type the address yourself) and choose Individual or Company. Individual accounts are free and need a personal Microsoft account plus ID and selfie verification. Check the company option and any fee at sign-up.
- The publisher name on the listing comes from this account.

## 2. Reserve the app name
Partner Center > Apps and games > New product > MSIX or PWA app. Reserve the name.

## 3. Copy the identity values
Open your app > Product management > Product identity. Copy `msix\store_ids.example.txt` to `msix\store_ids.txt` and paste in the Name, Publisher and Publisher display name exactly (case-sensitive). Keep VERSION as 1.0.0.0 for the first upload (four numbers, first not 0, last 0). Use 1.1.0.0, 1.2.0.0 ... for updates.

## 4. Build (on a Windows 10/11 PC)
- Install Python 3.12 (64-bit, tick "Add python.exe to PATH") and the Windows 10/11 SDK (it provides makeappx.exe; the signing tools for desktop apps include it).
- Optional: put your logo.png next to goldpan.py. Without it a placeholder "G" icon is generated.
- Double-click `build_msix.bat`. The package appears in `installer_out\`. First run takes several minutes.

## 5. Test it locally before submitting
- Turn on Developer Mode: Settings > System > For developers.
- Run `python msix\build_msix.py --register`, then open Goldpan from the Start menu. Turn Wi-Fi off and run your real receipts and PDFs.
- Remove the test install with `python msix\build_msix.py --unregister`.

## 6. Submit
Partner Center > your app > Start your submission:
- Pricing: Free. Age rating: answer the questionnaire.
- Packages: upload the .msix from `installer_out\`.
- Store listing: paste the text from `store\listing.md`; add screenshots (made-up receipts only) and your privacy policy link.
- Restricted capability (runFullTrust): paste the "Notes for certification" text from `store\listing.md`.
- Submit for certification. Review time varies; if it is rejected, the report says why. Send me the message and I'll help fix it.

## Troubleshooting
- "makeappx not found": install the Windows SDK, then run again.
- makeappx error about a file name or path: send me the first error line.
- Store rejects the identity: the values in store_ids.txt don't match Product identity exactly.
- Antivirus flags the build: PyInstaller apps are sometimes flagged. Keep the one-folder build, then report the false positive to Microsoft via its Defender security-intelligence submission page.
