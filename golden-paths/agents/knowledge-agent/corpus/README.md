# Synthetic corpus — partial, not acceptance-ready

The [manifest](manifest.json) pins four actual first-party sample PDFs by commit
and SHA-256. The approved reuse is MIT; the builder retains complete upstream
license text and unmodified HR notices. Financial derivatives rasterize only
the selected pages at 144 DPI. They have images and **no text layer**, so an
answer requires OCR rather than reading a hidden digital-text copy.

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

**Missing:** two synthetic Operations Office manuals/procedure guides, including
a substantive image and diagram. Investigated product-news DOCX, an empty memo
template, and a project-cost table do not meet that requirement. Native Word
creation did not execute because Office host sign-in was unavailable; it was
not retried or replaced with a local Office-generation workaround. Four PDFs
are not six files and do not establish Office/diagram ingestion acceptance.
