"""Reproduce six pinned source fixtures; this does not prove live native ingestion."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

import pymupdf
from defusedxml.ElementTree import fromstring

LIMIT = 20 * 1024 * 1024
MANIFEST = Path(__file__).resolve().parent.parent / "corpus" / "manifest.json"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> None:
        return None


def fetch(url: str) -> bytes:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "raw.githubusercontent.com"
        or parsed.query
        or parsed.fragment
        or not re.fullmatch(
            r"/(?:Azure-Samples/[^/]+|microsoft/(?:agent-academy|sql-server-samples))/"
            r"[0-9a-f]{40}/.+",
            parsed.path,
        )
    ):
        raise ValueError("Only immutable, approved first-party sample URLs are allowed.")
    request = Request(url)  # noqa: S310 - exact HTTPS origin/path above, no redirects.
    with build_opener(NoRedirect()).open(request, timeout=60) as response:
        result = response.read(LIMIT + 1)
    if len(result) > LIMIT:
        raise ValueError("Source exceeds the approved fixture size.")
    return result


def raster(source: bytes, pages: list[int]) -> bytes:
    with pymupdf.open(stream=source, filetype="pdf") as original, pymupdf.open() as output:
        for number in pages:
            page = original[number - 1]
            image = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
            target = output.new_page(width=page.rect.width, height=page.rect.height)
            target.insert_image(target.rect, stream=image.tobytes("png"))
        result: bytes = output.tobytes(garbage=4, deflate=True, no_new_id=True)
    with pymupdf.open(stream=result, filetype="pdf") as scanned:
        if any(page.get_text().strip() or not page.get_images() for page in scanned):
            raise ValueError("Scan-only verification failed.")
    return result


def write_exact(path: Path, content: bytes) -> None:
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError(f"Existing output differs; refusing overwrite: {path.name}")
        return
    with path.open("xb") as target:
        target.write(content)


def verify_office(
    source: bytes, *, images: int, text: list[str], image_sha256: dict[str, str]
) -> None:
    with ZipFile(BytesIO(source)) as archive:
        names = archive.namelist()
        if any(name.lower().endswith("vbaproject.bin") for name in names):
            raise ValueError("Macro-enabled fixtures are not approved.")
        document = archive.getinfo("word/document.xml")
        if document.file_size > LIMIT:
            raise ValueError("Office XML exceeds the fixture size bound.")
        root = fromstring(archive.read(document))
        body = "\n".join(
            "".join(paragraph.itertext())
            for paragraph in root.iter(
                "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
            )
        )
        media = [
            name for name in names if name.startswith("word/media/") and not name.endswith("/")
        ]
        if len(media) != images or any(snippet not in body for snippet in text):
            raise ValueError("Office image count or verified procedure text differs.")
        for name, digest in image_sha256.items():
            if name not in media or archive.getinfo(name).file_size > LIMIT:
                raise ValueError("Verified Office figure is absent or exceeds the size bound.")
            if hashlib.sha256(archive.read(name)).hexdigest() != digest:
                raise ValueError("Verified Office figure integrity differs.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if len(manifest["documents"]) != manifest["required_document_count"] or manifest["missing"]:
        raise ValueError("The required source corpus is incomplete.")
    args.output.mkdir(parents=True, exist_ok=True)
    notices: dict[str, bytes] = {}
    for entry in manifest["documents"]:
        source = fetch(entry["source"])
        if hashlib.sha256(source).hexdigest() != entry["source_sha256"]:
            raise ValueError(f"Upstream integrity mismatch: {entry['name']}")
        if entry["transform"] == "raster-144dpi":
            result = raster(source, entry["source_pages"])
        elif entry["transform"] == "unchanged":
            result = source
        else:
            raise ValueError("Unsupported fixture transformation.")
        if hashlib.sha256(result).hexdigest() != entry["output_sha256"]:
            raise ValueError(f"Output integrity mismatch: {entry['name']}")
        name = entry["name"]
        if Path(name).name != name or "\\" in name or not name.endswith((".pdf", ".docx")):
            raise ValueError("Invalid fixture name.")
        if name.endswith(".docx"):
            verify_office(result, **entry["office_verification"])
        license_url = entry["license_url"]
        if license_url not in notices:
            notices[license_url] = fetch(license_url)
        write_exact(args.output / name, result)
        print(f"verified {name}")
    for index, (url, notice) in enumerate(sorted(notices.items()), start=1):
        write_exact(
            args.output / f"SOURCE-LICENSE-{index}.txt",
            f"Source: {url}\n\n".encode() + notice,
        )
    write_exact(args.output / "manifest.json", MANIFEST.read_bytes())
    print("Six source fixtures verified; SharePoint upload and native ingestion remain unverified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
