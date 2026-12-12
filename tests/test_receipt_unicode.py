"""Font embedding and shaping evidence for the supported receipt languages."""

from pathlib import Path
import os
import re
from shutil import which
import subprocess

import pytest

from app.core.receipt_pdf import ReceiptRenderError, render_receipt

NAMES = (
    ("english", "Example Student"),
    ("hindi", "परीक्षा विद्यार्थी"),
    ("marathi", "श्रद्धा ज्ञानेश्वर"),
    ("kannada", "ಶ್ರೇಯಾ ವಿದ್ಯಾರ್ಥಿ"),
)
EXTRACTOR = which("pdftotext") or str(
    Path(os.environ.get("ProgramFiles", "/nonexistent")) / "Git" / "mingw64" / "bin" / "pdftotext.exe"
)


@pytest.mark.parametrize(("language", "name"), NAMES)
def test_receipt_embeds_shaped_font_and_preserves_original_text(language, name, tmp_path):
    pdf = render_receipt(["HostelSphere Pay", "Student: " + name,
                          "DEMONSTRATION RECEIPT — SIMULATED PAYMENT — NO REAL MONEY TRANSFERRED."])
    assert pdf.startswith(b"%PDF-1.4")
    assert b"/Encoding /Identity-H" in pdf and b"/FontFile2" in pdf
    assert b"/WinAnsiEncoding" not in pdf
    assert b"<0000> Tj" not in pdf
    font = {"hindi": b"/NotoSansDevanagari-Regular", "marathi": b"/NotoSansDevanagari-Regular",
            "kannada": b"/NotoSansKannada-Regular", "english": b"/NotoSans-Regular"}[language]
    assert font in pdf
    texts = [bytes.fromhex(value.decode()).decode("utf-16") for value in re.findall(rb"/ActualText <([\da-f]+)>", pdf)]
    assert "Student: " + name in texts
    (tmp_path / (language + ".pdf")).write_bytes(pdf)


@pytest.mark.skipif(not Path(EXTRACTOR).is_file(), reason="No independent PDF text extractor installed.")
@pytest.mark.parametrize(("language", "name"), NAMES)
def test_extractor_keeps_complete_name(language, name, tmp_path):
    source = tmp_path / (language + ".pdf")
    source.write_bytes(render_receipt(["Student: " + name]))
    result = subprocess.run([EXTRACTOR, "-enc", "UTF-8", str(source), "-"], check=True, capture_output=True, timeout=5)
    assert "Student: " + name in result.stdout.decode("utf-8")


def test_unsupported_codepoint_does_not_generate_a_placeholder_receipt():
    with pytest.raises(ReceiptRenderError):
        render_receipt(["Student: \U0010ffff"])
