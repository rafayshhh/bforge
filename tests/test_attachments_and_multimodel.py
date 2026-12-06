"""Tests for Document/Image attachment reading, multimodal provider calls, and Fact-Check/Research model switching."""

import zipfile
from unittest.mock import MagicMock, patch
from PySide6.QtWidgets import QApplication

from app.providers.nvidia import NvidiaProvider
from app.research.attachments import format_attachments_for_prompt, load_attachment
from app.ui.fact_check import FactCheckWidget
from app.ui.research import ResearchWidget


def _qapp():
    return QApplication.instance() or QApplication(["test_att", "-platform", "offscreen"])


def test_load_txt_and_image_attachments(tmp_path):
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("Solar panels convert photons into electricity.", encoding="utf-8")

    img_file = tmp_path / "diagram.png"
    img_file.write_bytes(b"\x89PNG\r\n\x1a\nfake_png_data")

    doc_att = load_attachment(str(txt_file))
    assert doc_att.kind == "document"
    assert "Solar panels" in doc_att.text_content

    img_att = load_attachment(str(img_file))
    assert img_att.kind == "image"
    assert img_att.mime_type == "image/png"
    assert img_att.image_bytes is not None

    prompt_txt, images = format_attachments_for_prompt([doc_att, img_att])
    assert "notes.txt" in prompt_txt
    assert "diagram.png" in prompt_txt
    assert len(images) == 1
    assert images[0][1] == "image/png"


def test_load_docx_attachment(tmp_path):
    docx_file = tmp_path / "paper.docx"
    xml_content = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body><w:p><w:r><w:t>Thesis abstract paragraph.</w:t></w:r></w:p></w:body>'
        '</w:document>'
    )
    with zipfile.ZipFile(docx_file, "w") as zf:
        zf.writestr("word/document.xml", xml_content)

    att = load_attachment(str(docx_file))
    assert att.kind == "document"
    assert "Thesis abstract paragraph." in att.text_content


def test_nvidia_multimodal_image_payload_and_fallback():
    prov = NvidiaProvider(api_key="nvapi-test")
    ok_resp = MagicMock(status_code=200)
    ok_resp.json.return_value = {"choices": [{"message": {"content": "Chart shows growth."}}], "usage": {}}

    with patch("app.providers.nvidia.requests.post", return_value=ok_resp) as post_mock:
        res = prov.generate("Describe image", images=[(b"abc", "image/png")])
        assert res.text == "Chart shows growth."
        sent_payload = post_mock.call_args.kwargs["json"]
        assert isinstance(sent_payload["messages"][0]["content"], list)


def test_fact_check_and_research_model_selectors(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test")
    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi_test")
    _qapp()

    fc = FactCheckWidget()
    idx_nv = fc.model_selector.provider_combo.findData("nvidia")
    assert idx_nv >= 0
    fc.model_selector.provider_combo.setCurrentIndex(idx_nv)
    assert fc.model_selector.selected_provider() == "nvidia"
    assert fc.model_selector.selected_model() in NvidiaProvider.CANDIDATE_MODELS
    fc.cleanup_threads()

    res = ResearchWidget()
    idx_nv2 = res.model_selector.provider_combo.findData("nvidia")
    assert idx_nv2 >= 0
    res.model_selector.provider_combo.setCurrentIndex(idx_nv2)
    assert res.model_selector.selected_provider() == "nvidia"
    res.cleanup_threads()
