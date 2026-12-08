"""Pages must work without internet: every stylesheet, script and font comes from the app."""

import re


def test_pages_load_no_external_assets_and_every_asset_exists(make_client, migrated):
    client = make_client("admin")
    html = client.get("/").get_data(as_text=True)
    refs = re.findall(r'<(?:link|script)[^>]+(?:href|src)="([^"]+)"', html)
    assert refs, "the page should load Bootstrap and HTMX"
    assert not [r for r in refs if "://" in r or r.startswith("//")], refs
    for ref in refs:
        assert client.get(ref).status_code == 200, ref


def test_icon_fonts_referenced_by_the_icon_css_exist(make_client, migrated):
    client = make_client()
    base = "/static/vendor/bootstrap-icons-1.11.3/"
    css = client.get(base + "bootstrap-icons.min.css").get_data(as_text=True)
    fonts = re.findall(r'url\("([^"?]+)', css)
    assert fonts
    for font in fonts:
        assert client.get(base + font).status_code == 200, font
