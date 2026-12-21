import hashlib
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile

from defusedxml.common import EntitiesForbidden

from tools.build_corpus import fetch, verify_office


class CorpusBoundaryTests(unittest.TestCase):
    def archive(self, *, xml: str | None = None, macro: bool = False) -> bytes:
        output = BytesIO()
        with ZipFile(output, "w") as archive:
            archive.writestr(
                "word/document.xml",
                xml
                or (
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                    'wordprocessingml/2006/main"><w:body><w:p><w:r>'
                    "<w:t>Verified procedure</w:t></w:r></w:p></w:body></w:document>"
                ),
            )
            archive.writestr("word/media/image1.png", b"synthetic-image")
            if macro:
                archive.writestr("word/vbaProject.bin", b"not-approved")
        return output.getvalue()

    def test_office_feature_validation_detects_missing_or_changed_visuals_and_text(self) -> None:
        digest = hashlib.sha256(b"synthetic-image").hexdigest()
        verify_office(
            self.archive(),
            images=1,
            text=["Verified procedure"],
            image_sha256={"word/media/image1.png": digest},
        )
        for images, text, hashes in (
            (0, ["Verified procedure"], {}),
            (1, ["Absent procedure"], {}),
            (1, ["Verified procedure"], {"word/media/image1.png": "wrong-digest"}),
        ):
            with self.subTest(images=images, text=text), self.assertRaises(ValueError):
                verify_office(self.archive(), images=images, text=text, image_sha256=hashes)

    def test_macro_and_entity_expansion_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Macro-enabled"):
            verify_office(self.archive(macro=True), images=1, text=[], image_sha256={})
        xml = '<!DOCTYPE x [<!ENTITY x "untrusted">]><x>&x;</x>'
        with self.assertRaises(EntitiesForbidden):
            verify_office(self.archive(xml=xml), images=1, text=[], image_sha256={})

    @patch("tools.build_corpus.build_opener")
    def test_unapproved_or_mutable_sources_never_reach_network(self, opener: object) -> None:
        for url in (
            "https://raw.githubusercontent.com/microsoft/agent-academy/main/example.docx",
            "https://raw.githubusercontent.com/unapproved/repo/" + "a" * 40 + "/file.docx",
            "https://raw.githubusercontent.com.attacker.invalid/Azure-Samples/repo/"
            + "a" * 40
            + "/file.pdf",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                fetch(url)
        opener.assert_not_called()
