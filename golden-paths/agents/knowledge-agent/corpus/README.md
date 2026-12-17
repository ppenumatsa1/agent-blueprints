# Synthetic source corpus — live ingestion unverified

The [manifest](manifest.json) pins six actual first-party source files by commit
and SHA-256: two HR PDFs, two Finance PDFs and two Operations DOCX files.
Approved reuse is MIT; the builder retains complete upstream license texts and
original Office/HR notices. Financial derivatives rasterize only selected
pages at 144 DPI. They have images and **no text layer**, requiring OCR rather
than a hidden digital-text copy.

From the project root, after restoring dev dependencies:

```powershell
python tools\build_corpus.py --output C:\private\knowledge-corpus
```

The output directory must be outside public source and is never uploaded by
this command. Existing differing files are not overwritten. Source URLs are
immutable, downloads are bounded, hashes are checked, and redirects are refused.
Use pinned PyMuPDF from the lock: rendering-version changes can change PDF bytes.

The invoice and bank statement were structurally and visually inspected. Source
invoice page 1 has two detected tables; statement pages 2–3 have two and one
respectively. The bank statement explicitly identifies all data as fictitious.
HR page 2 in each original identifies demonstration-only generated information.
Decorative HR images do **not** satisfy substantive Operations imagery.

The licensed SQL Server EPM sample manual contains seven actual screenshots.
Its Registered Servers figure diagrams a demo Development/Production/SOX
hierarchy; another image illustrates the data-source Properties action.
This is a **hierarchical diagram**, not an architecture or flow diagram.
Its historical SQL instructions are test content, not current operational
guidance. The separate fictional Contoso Wi-Fi guide contains ordered
instructions, placeholder credentials and a four-hour session limit, but
**no images**. Operations image/diagram coverage comes from the EPM manual;
it is not falsely attributed to both files. Original duplicated Wi-Fi step
numbering is preserved.

The builder checks actual Office text, image counts and the visually inspected
hierarchy image digest using entity-safe XML parsing. It does not create or
edit Word documents. Reusing these approved, immutable licensed samples is
distinct from the earlier unavailable native Word-creation operation.

Six source fixtures are not a live pass: all six uploads, native Content
Understanding extraction, chunk/figure relationships, per-user ACLs and cited
answers still require real service observations.
