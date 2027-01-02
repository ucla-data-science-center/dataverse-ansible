import importlib.util
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("preview", ROOT / "scripts/preview-homepage.py")
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
PAGE = preview.render()


def test_cards_link_to_this_site():
    links = re.findall(r'href="(/dataset\.xhtml\?persistentId=doi:[^"]+)"', PAGE)
    assert len(links) == 4 == len(set(links))
    assert "dataverse.ucla.edu/dataset" not in PAGE


def test_headings_and_search_label():
    assert len(re.findall(r"<h1\b", PAGE)) == 1
    assert 'for="ucla-search-input"' in PAGE and 'id="ucla-search-input"' in PAGE


def test_main_links_need_no_api_call():
    assert "fetch(" not in PAGE
    for href in ('/loginpage.xhtml', '/dataverse/ucla', 'getting-started.html', '/user/'):
        assert href in PAGE


def test_guide_version():
    assert "6.13.1" in PAGE and "6.11" not in PAGE
