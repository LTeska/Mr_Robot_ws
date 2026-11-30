"""Original synthetic image fixtures; no external sources or simulator."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import struct
import zlib

import pytest
from PIL import Image, ImageFile
from PIL.PngImagePlugin import PngInfo

from mr_robot_art import SourceApproval
from mr_robot_art.image_ingestion import (
    MAX_DIMENSION, MAX_ENCODED_BYTES, MAX_METADATA_ITEM_BYTES, MAX_PIXELS,
    decode_approved_image,
)
from mr_robot_interfaces import ContractError


def encoded(fmt="PNG", mode="RGB", size=(3, 2), **kwargs):
    image = Image.new(mode, size)
    if mode == "RGB" and size == (3, 2):
        image.putdata([(12, 30, 44), (68, 90, 120), (180, 40, 90),
                       (255, 240, 10), (0, 60, 210), (230, 200, 170)])
    stream = BytesIO()
    image.save(stream, fmt, **kwargs)
    return stream.getvalue()


def approved(tmp_path, data):
    (tmp_path / "source.bin").write_bytes(data)
    return SourceApproval("source.bin", sha256(data).hexdigest(), len(data), "raster", True)


def decode(tmp_path, data):
    return decode_approved_image(bundle_root=tmp_path, approval=approved(tmp_path, data))


def chunk(kind, payload):
    return (struct.pack(">I", len(payload)) + kind + payload
            + struct.pack(">I", zlib.crc32(payload, zlib.crc32(kind))))


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
@pytest.mark.parametrize("orientation", range(1, 9))
def test_orientation(tmp_path, fmt, orientation):
    exif = Image.Exif()
    exif[274] = orientation
    data = encoded(fmt, exif=exif)
    result = decode(tmp_path, data)
    with Image.open(BytesIO(data)) as image:
        # Independent Pillow transpose oracle for exact decoded RGB, including JPEG losses.
        transposes = [None, Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.ROTATE_180,
                      Image.Transpose.FLIP_TOP_BOTTOM, Image.Transpose.TRANSPOSE,
                      Image.Transpose.ROTATE_270, Image.Transpose.TRANSVERSE,
                      Image.Transpose.ROTATE_90]
        reference = image.convert("RGB")
        op = transposes[orientation - 1]
        if op is not None:
            reference = reference.transpose(op)
        assert result.rgb == reference.tobytes()
        assert (result.width, result.height) == reference.size
    a, b, c, d, e, f = result.encoded_to_normalized
    assert {(a*x+b*y+c, d*x+e*y+f) for y in range(2) for x in range(3)} == {
        (x, y) for y in range(result.height) for x in range(result.width)}
    assert result.source.sha256 == sha256(data).hexdigest()
    assert result.processing_record()["normalized_rgb_sha256"] == sha256(result.rgb).hexdigest()


@pytest.mark.parametrize("mode", ["1", "L", "LA", "P", "RGB", "RGBA"])
def test_supported_png_modes(tmp_path, mode):
    data = encoded(mode=mode)
    result = decode(tmp_path, data)
    assert len(result.rgb) == 18
    assert result.orientation == 1
    assert result == decode(tmp_path, data)


def test_white_alpha(tmp_path):
    image = Image.new("RGBA", (3, 1))
    image.putdata([(0, 40, 80, 0), (0, 40, 80, 128), (0, 40, 80, 255)])
    buf = BytesIO()
    image.save(buf, "PNG")
    assert decode(tmp_path, buf.getvalue()).rgb == bytes([255,255,255,127,147,167,0,40,80])


def test_palette_transparency(tmp_path):
    image = Image.new("P", (2, 1))
    image.putpalette([0, 0, 0, 0, 100, 200] + [0] * 762)
    image.putdata([0, 1])
    buf = BytesIO()
    image.save(buf, "PNG", transparency=bytes([0, 128]))
    assert decode(tmp_path, buf.getvalue()).rgb == bytes([255,255,255,127,177,227])



def indexed_png(chunks, depth=1):
    """Construct a one-pixel PNG with exact palette and transparency lengths."""
    header = struct.pack(">IIBBBBB", 1, 1, depth, 3, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + b"".join(chunk(kind, payload) for kind, payload in chunks)
            + chunk(b"IDAT", zlib.compress(b"\x00\x00")) + chunk(b"IEND", b""))


@pytest.mark.parametrize("palette, alpha, expected", [
    (b"\x00\x00\x00", b"\x00", bytes([255, 255, 255])),
    (bytes(6), b"\x80", bytes([127, 127, 127])),
    (bytes(6), b"\xff\x00", bytes(3)),
])
def test_indexed_transparency_valid_lengths(tmp_path, palette, alpha, expected):
    data = indexed_png([(b"PLTE", palette), (b"tRNS", alpha)])
    assert decode(tmp_path, data).rgb == expected


@pytest.mark.parametrize("chunks, message", [
    ([(b"tRNS", b"\x00"), (b"PLTE", bytes(6))], "invalid PNG transparency"),
    ([(b"PLTE", bytes(3)), (b"tRNS", bytes(2))], "invalid PNG transparency"),
    ([(b"PLTE", bytes(6)), (b"tRNS", b"")], "invalid PNG transparency"),
    ([(b"PLTE", bytes(4))], "invalid PNG palette"),
    ([(b"PLTE", bytes(9))], "palette exceeds indexed bit depth"),
    ([(b"PLTE", b"")], "invalid PNG palette"),
    ([(b"PLTE", bytes(6)), (b"PLTE", bytes(6))], "duplicate PNG chunk"),
])
def test_indexed_palette_rejected_before_decoder(tmp_path, monkeypatch, chunks, message):
    def forbidden(*args, **kwargs):
        pytest.fail("malformed palette reached Pillow")

    monkeypatch.setattr(Image, "open", forbidden)
    with pytest.raises(ContractError, match=message):
        decode(tmp_path, indexed_png(chunks))


def test_rgb_palette_after_transparency_rejected(tmp_path, monkeypatch):
    original = encoded()
    data = (original[:33] + chunk(b"tRNS", bytes(6))
            + chunk(b"PLTE", bytes(3)) + original[33:])

    def forbidden(*args, **kwargs):
        pytest.fail("misordered palette reached Pillow")

    monkeypatch.setattr(Image, "open", forbidden)
    with pytest.raises(ContractError, match="invalid PNG palette"):
        decode(tmp_path, data)

@pytest.mark.parametrize("fmt", ["GIF", "BMP", "TIFF", "PPM"])
def test_format_rejected(tmp_path, fmt):
    with pytest.raises(ContractError, match="only PNG and JPEG"):
        decode(tmp_path, encoded(fmt))


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
@pytest.mark.parametrize("mutation", ["truncate", "trailing", "short"])
def test_malformed(tmp_path, fmt, mutation):
    data = encoded(fmt)
    altered = {"truncate": data[:-2], "trailing": data+b"x", "short": data[:8]}[mutation]
    with pytest.raises(ContractError):
        decode(tmp_path, altered)


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
@pytest.mark.parametrize("orientation", [0, 9])
def test_invalid_orientation(tmp_path, fmt, orientation):
    exif = Image.Exif()
    exif[274] = orientation
    with pytest.raises(ContractError, match="orientation"):
        decode(tmp_path, encoded(fmt, exif=exif))


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_dimensions(tmp_path, fmt):
    for size in [(MAX_DIMENSION+1, 1), (513, 512)]:
        with pytest.raises(ContractError, match="dimensions"):
            decode(tmp_path, encoded(fmt, size=size))
    assert decode(tmp_path, encoded(fmt, size=(512, 512))).width == 512
    assert MAX_PIXELS == 512*512


def test_progressive_jpeg(tmp_path):
    assert decode(tmp_path, encoded("JPEG", progressive=True)).format == "JPEG"


def test_grayscale_jpeg(tmp_path):
    assert decode(tmp_path, encoded("JPEG", mode="L")).rgb == bytes(18)


def test_unsupported_sample_modes(tmp_path):
    for data in [encoded(mode="I;16"), encoded("JPEG", mode="CMYK")]:
        with pytest.raises(ContractError):
            decode(tmp_path, data)


def test_metadata_restrictions(tmp_path):
    info = PngInfo()
    info.add_text("comment", "synthetic", zip=True)
    for data in [encoded(pnginfo=info), encoded(icc_profile=b"fake"),
                 encoded("JPEG", icc_profile=b"fake")]:
        with pytest.raises(ContractError, match="allowlist"):
            decode(tmp_path, data)


def test_apng_rejected(tmp_path):
    data = encoded(save_all=True, append_images=[Image.new("RGB", (3,2), "red")])
    with pytest.raises(ContractError, match="allowlist"):
        decode(tmp_path, data)


def test_oversize_exif_rejected(tmp_path):
    data = encoded()
    data = data[:33] + chunk(b"eXIf", b"x"*(MAX_METADATA_ITEM_BYTES+1)) + data[33:]
    with pytest.raises(ContractError, match="metadata exceeds"):
        decode(tmp_path, data)


def test_invalid_png_crc(tmp_path):
    data = bytearray(encoded())
    data[29] ^= 1
    with pytest.raises(ContractError, match="CRC"):
        decode(tmp_path, bytes(data))


@pytest.mark.parametrize("raw", [b"", b"\x00"*100, b"\x05"+b"\x00"*19])
def test_bad_png_stream(tmp_path, raw):
    data = encoded()
    altered = data[:33] + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    with pytest.raises(ContractError, match="PNG"):
        decode(tmp_path, altered)


def test_bomb_warning_is_error(tmp_path, monkeypatch):
    data = encoded()
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 4)
    with pytest.raises(ContractError, match="malformed or rejected"):
        decode(tmp_path, data)


def test_unsafe_global_setting_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(ImageFile, "LOAD_TRUNCATED_IMAGES", True)
    with pytest.raises(ContractError, match="unsafe Pillow"):
        decode(tmp_path, encoded())


@pytest.mark.parametrize("changes", [{"approved": False}, {"source_kind":"lettering"},
    {"bytes":MAX_ENCODED_BYTES+1}, {"bytes":True}, {"sha256":"bad"},
    {"sha256":"0"*64}, {"bytes":1}, {"path":"../source.bin"}, {"path":"missing"}])
def test_source_gate(tmp_path, changes):
    approval = replace(approved(tmp_path, encoded()), **changes)
    with pytest.raises(ContractError):
        decode_approved_image(bundle_root=tmp_path, approval=approval)


def test_tamper_before_decoder(tmp_path, monkeypatch):
    approval = approved(tmp_path, encoded())
    (tmp_path / approval.path).write_bytes(b"tampered")
    def forbidden(*args, **kwargs):
        pytest.fail("decoder called before source verification")
    monkeypatch.setattr(Image, "open", forbidden)
    with pytest.raises(ContractError, match="hash mismatch"):
        decode_approved_image(bundle_root=tmp_path, approval=approval)


@pytest.mark.parametrize("endian", ["<", ">"])
def test_exif_byte_order(tmp_path, endian):
    tiff = ((b"II" if endian == "<" else b"MM") + struct.pack(endian+"HIH", 42, 8, 1)
            + struct.pack(endian+"HHIHHI", 274, 3, 1, 6, 0, 0))
    data = encoded()
    result = decode(tmp_path, data[:33] + chunk(b"eXIf", tiff) + data[33:])
    assert result.orientation == 6
    assert result.encoded_to_normalized == (0, -1, 1, 1, 0, 0)


def test_duplicate_exif_orientation(tmp_path):
    entry = struct.pack("<HHIHH", 274, 3, 1, 1, 0)
    tiff = b"II" + struct.pack("<HIH", 42, 8, 2) + entry*2 + bytes(4)
    data = encoded()
    with pytest.raises(ContractError, match="duplicate EXIF orientation"):
        decode(tmp_path, data[:33] + chunk(b"eXIf", tiff) + data[33:])


def test_format_allowlist_at_pillow_boundary(tmp_path, monkeypatch):
    real_open = Image.open
    seen = []
    def checked(*args, **kwargs):
        seen.append(kwargs.get("formats"))
        return real_open(*args, **kwargs)
    monkeypatch.setattr(Image, "open", checked)
    decode(tmp_path, encoded())
    assert seen == [("PNG", "JPEG"), ("PNG", "JPEG")]


def test_png_adam7(tmp_path):
    # Independent one-pixel Adam7 stream: only the first pass contains data.
    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 1)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"\x00\x12\x34\x56")) + chunk(b"IEND", b""))
    assert decode(tmp_path, data).rgb == b"\x12\x34\x56"


def test_png_compressed_truncation_with_valid_crc(tmp_path):
    data = encoded()
    raw = bytes(20)
    altered = data[:33] + chunk(b"IDAT", zlib.compress(raw)[:-1]) + chunk(b"IEND", b"")
    with pytest.raises(ContractError, match="incomplete"):
        decode(tmp_path, altered)


def test_decoder_technical_failure(tmp_path, monkeypatch):
    def failed(*args, **kwargs):
        raise RuntimeError("synthetic decoder fault")
    monkeypatch.setattr(Image, "open", failed)
    with pytest.raises(ContractError, match="unexpected image decoder failure"):
        decode(tmp_path, encoded())
