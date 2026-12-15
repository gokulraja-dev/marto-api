"""Image upload size limit (15 MB per image) across product, seller logo and gallery uploads."""

# ruff: noqa: F811

import io
from pathlib import Path

import pytest
from PIL import Image
from test_checkout_stock import _register, buyer, make_product, seller  # noqa: F401

from app.utils import storage

MB = 1024 * 1024
LIMIT = 15 * MB


def _img(fmt="PNG", size=(8, 8)):
    buf = io.BytesIO()
    Image.new("RGB", size, "green").save(buf, fmt)
    return buf.getvalue()


def _padded(total: int, fmt="PNG") -> bytes:
    """A valid image whose byte length is exactly `total` (bytes after the image end are ignored)."""
    base = _img(fmt)
    return base + b"\0" * (total - len(base))


@pytest.fixture(autouse=True)
def _tmp_media(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "MEDIA_ROOT", tmp_path)  # never write into the real media dir
    return tmp_path


def test_limit_constant_is_15_mb():
    assert storage.MAX_IMAGE_SIZE == LIMIT


# (field, url-builder, files-kwarg-builder)
def _targets(client, seller):
    p = make_product(client, seller)
    return {
        "product": (f"/products/{p['id']}/images", "files"),
        "logo": ("/sellers/me/logo", "file"),
        "gallery": ("/sellers/me/images", "files"),
    }


@pytest.mark.parametrize("kind", ["product", "logo", "gallery"])
@pytest.mark.parametrize(
    "size,expected",
    [(14 * MB, 201), (LIMIT, 201), (LIMIT + 1, 413), (16 * MB, 413)],
    ids=["14MB", "exactly15MB", "15MB+1byte", "16MB"],
)
def test_size_boundaries(client, seller, kind, size, expected):
    url, field = _targets(client, seller)[kind]
    r = client.post(
        url, headers=seller["h"], files=[(field, ("a.png", _padded(size), "image/png"))]
    )
    if expected == 201:
        assert r.status_code in (200, 201), r.text
    else:
        assert r.status_code == 413, r.text
        assert r.json()["detail"] == "Image size must not exceed 15 MB"


def test_original_bytes_stored_untouched(client, seller, _tmp_media):
    data = _padded(LIMIT)
    url, field = _targets(client, seller)["logo"]
    r = client.post(url, headers=seller["h"], files=[(field, ("a.png", data, "image/png"))])
    assert r.status_code in (200, 201), r.text
    stored = [p for p in Path(_tmp_media).rglob("*") if p.is_file()]
    assert len(stored) == 1 and stored[0].read_bytes() == data  # no recompression or resize


@pytest.mark.parametrize("kind", ["product", "logo", "gallery"])
def test_invalid_types_still_rejected(client, seller, kind):
    url, field = _targets(client, seller)[kind]
    bad = {
        "text": b"not an image at all",
        "gif": _img("GIF"),
        "claims_png_but_text": b"MZ\x90\x00" + b"x" * 1000,
        "empty": b"",
    }
    for name, data in bad.items():
        r = client.post(url, headers=seller["h"], files=[(field, (f"{name}.png", data, "image/png"))])
        assert r.status_code == 400, (name, r.status_code, r.text)
    # A rejected upload must leave nothing behind.
    assert not [p for p in storage.MEDIA_ROOT.rglob("*") if p.is_file()]


def test_gif_message_names_allowed_formats(client, seller):
    url, field = _targets(client, seller)["logo"]
    r = client.post(url, headers=seller["h"], files=[(field, ("a.gif", _img("GIF"), "image/gif"))])
    assert r.status_code == 400
    assert r.json()["detail"] == "Only JPEG, PNG and WebP images are allowed"


@pytest.mark.parametrize("fmt", ["JPEG", "WEBP"])
def test_jpeg_and_webp_still_accepted(client, seller, fmt):
    url, field = _targets(client, seller)["logo"]
    r = client.post(url, headers=seller["h"], files=[(field, ("a.img", _img(fmt), "image/x"))])
    assert r.status_code in (200, 201), r.text


def test_pixel_limit_still_enforced_even_for_small_files(client, seller):
    # 5001 x 5001 = 25,010,001 px (> 25,000,000) but a flat-colour PNG is tiny.
    big = _img("PNG", (5001, 5001))
    assert len(big) < LIMIT
    url, field = _targets(client, seller)["logo"]
    r = client.post(url, headers=seller["h"], files=[(field, ("a.png", big, "image/png"))])
    assert r.status_code == 400 and r.json()["detail"] == "Image dimensions are too large"


def test_multi_file_gallery_all_at_limit(client, seller):
    url, field = _targets(client, seller)["gallery"]
    files = [(field, (f"{i}.png", _padded(LIMIT), "image/png")) for i in range(2)]
    r = client.post(url, headers=seller["h"], files=files)
    assert r.status_code in (200, 201), r.text
    assert len(r.json()) == 2
