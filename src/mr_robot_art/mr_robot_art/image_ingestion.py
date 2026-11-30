"""ART-02A: bounded, trusted-local PNG/JPEG ingestion (no planning or motion)."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import struct
import warnings
import zlib

import PIL
from PIL import Image, ImageFile, features

from mr_robot_interfaces import ContractError, bundle_path

from .plans import SourceApproval

DECODER_POLICY = "trusted-image-ingestion-0.1.0"
MAX_ENCODED_BYTES = 8 * 1024 * 1024
MAX_DIMENSION = 4096
MAX_PIXELS = 262144
MAX_METADATA_BYTES = 256 * 1024
MAX_METADATA_ITEM_BYTES = 64 * 1024
MAX_CONTAINER_ITEMS = 8192
_FORMATS = ("PNG", "JPEG")
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class DecodedImage:
    """Immutable opaque RGB, row-major in EXIF-normalized pixel coordinates.

    Source reference always describes the original encoded bytes, not RGB.
    The integer affine maps encoded (column,row) to normalized (column,row).
    Later planning must explicitly compose this with the canvas affine.
    """

    source: SourceApproval
    format: str
    encoded_width: int
    encoded_height: int
    width: int
    height: int
    orientation: int
    encoded_to_normalized: tuple[int, int, int, int, int, int]
    rgb: bytes
    decoder_versions: tuple[tuple[str, str], ...]
    policy: str = DECODER_POLICY

    def processing_record(self) -> dict:
        """Return local provenance (not an interchange record)."""
        return {
            "source": self.source.artifact(), "format": self.format,
            "encoded_dimensions": [self.encoded_width, self.encoded_height],
            "normalized_dimensions": [self.width, self.height],
            "orientation": self.orientation,
            "encoded_to_normalized": list(self.encoded_to_normalized),
            "decoder_versions": dict(self.decoder_versions), "policy": self.policy,
            "color_policy": "unmanaged-8-bit-RGB", "alpha_background_rgb": [255, 255, 255],
            "limits": {"encoded_bytes": MAX_ENCODED_BYTES, "dimension": MAX_DIMENSION,
                       "pixels": MAX_PIXELS, "metadata_bytes": MAX_METADATA_BYTES,
                       "metadata_item_bytes": MAX_METADATA_ITEM_BYTES,
                       "container_items": MAX_CONTAINER_ITEMS},
            "normalized_rgb_sha256": sha256(self.rgb).hexdigest(),
        }


def _invalid(message: str) -> None:
    raise ContractError("INVALID_INPUT", message)


def _unsupported(message: str) -> None:
    raise ContractError("UNSUPPORTED", message)


def _dimensions(w: int, h: int) -> None:
    if not (1 <= w <= MAX_DIMENSION and 1 <= h <= MAX_DIMENSION and w * h <= MAX_PIXELS):
        _invalid("encoded image dimensions exceed local limits")


def _read_source(root: Path, approval: SourceApproval) -> bytes:
    if (type(approval) is not SourceApproval or approval.approved is not True
            or approval.source_kind != "raster"):
        _invalid("explicit raster source approval required")
    if type(approval.bytes) is not int or not 1 <= approval.bytes <= MAX_ENCODED_BYTES:
        _invalid("encoded byte count outside local limit")
    if type(approval.sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}", approval.sha256):
        _invalid("invalid source hash")
    path = bundle_path(root, approval.path)
    if not path.is_file():
        raise ContractError("NOT_FOUND", "source artifact missing or not a regular file")
    try:
        with path.open("rb") as stream:
            data = stream.read(approval.bytes + 1)
    except OSError as exc:
        raise ContractError("IO_ERROR", "cannot read source artifact") from exc
    if len(data) != approval.bytes or sha256(data).hexdigest() != approval.sha256:
        raise ContractError("CONFLICT", "source artifact size or hash mismatch")
    return data


def _orientation(tiff: bytes) -> int:
    # Narrow TIFF IFD0 reader, no recursive IFDs, no Pillow EXIF traversal.
    # Other EXIF tags are ignored, subject to the encoded metadata budget.
    if len(tiff) < 14 or tiff[:2] not in (b"II", b"MM"):
        _invalid("malformed EXIF TIFF header")
    endian = "<" if tiff[:2] == b"II" else ">"
    magic, offset = struct.unpack_from(endian + "HI", tiff, 2)
    if magic != 42 or not 8 <= offset <= len(tiff) - 2:
        _invalid("malformed EXIF IFD0 offset")
    count = struct.unpack_from(endian + "H", tiff, offset)[0]
    if count > 1024 or offset + 2 + 12 * count + 4 > len(tiff):
        _invalid("malformed or oversized EXIF IFD0")
    orientation = None
    for pos in range(offset + 2, offset + 2 + 12 * count, 12):
        tag, kind, items = struct.unpack_from(endian + "HHI", tiff, pos)
        if tag == 274:
            if orientation is not None or kind != 3 or items != 1:
                _invalid("invalid or duplicate EXIF orientation")
            orientation = struct.unpack_from(endian + "H", tiff, pos + 8)[0]
            if not 1 <= orientation <= 8:
                _invalid("EXIF orientation outside 1..8")
    return orientation if orientation is not None else 1


def _metadata(total: int, size: int) -> int:
    if size > MAX_METADATA_ITEM_BYTES or total + size > MAX_METADATA_BYTES:
        _invalid("metadata exceeds local encoded-byte limits")
    return total + size


def _png_stream(data: bytearray, w: int, h: int, depth: int, color: int, interlace: int) -> None:
    # Validate the bounded compressed stream and exact scanline footprint. A
    # syntactically present IEND alone does not prove a complete zlib stream.
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    passes = ((0, 0, 1, 1),) if not interlace else (
        (0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
        (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2),
    )
    rows = []
    for x, y, dx, dy in passes:
        pw, ph = (w - x + dx - 1) // dx, (h - y + dy - 1) // dy
        if pw > 0 and ph > 0:
            rows.extend([1 + (pw * channels * depth + 7) // 8] * ph)
    expected = sum(rows)
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(data, expected + 1)
    except zlib.error as exc:
        raise ContractError("INVALID_INPUT", "invalid PNG compressed stream") from exc
    if (len(raw) != expected or not decoder.eof or decoder.unused_data
            or decoder.unconsumed_tail):
        _invalid("incomplete or oversized PNG compressed stream")
    pos = 0
    for length in rows:
        if raw[pos] > 4:
            _invalid("invalid PNG scanline filter")
        pos += length


def _png(data: bytes) -> tuple[int, int, int]:
    pos, count, metadata = 8, 0, 0
    seen: set[bytes] = set()
    idat_ended = False
    orientation = 1
    palette_size = 0
    compressed = bytearray()
    while pos < len(data):
        count += 1
        if count > MAX_CONTAINER_ITEMS or pos + 12 > len(data):
            _invalid("malformed or oversized PNG chunk inventory")
        size, kind = struct.unpack_from(">I4s", data, pos)
        end = pos + 12 + size
        if end > len(data):
            _invalid("truncated PNG chunk")
        payload = data[pos + 8:end - 4]
        crc = struct.unpack_from(">I", data, end - 4)[0]
        if zlib.crc32(payload, zlib.crc32(kind)) != crc:
            _invalid("PNG chunk CRC mismatch")
        if count == 1 and kind != b"IHDR":
            _invalid("PNG must start with IHDR")
        if kind != b"IDAT" and kind in seen:
            _invalid("duplicate PNG chunk")
        if kind != b"IDAT" and b"IDAT" in seen:
            idat_ended = True
        if kind == b"IHDR":
            if size != 13:
                _invalid("malformed PNG header")
            w, h, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", payload)
            _dimensions(w, h)
            if depth > 8 or color not in (0, 2, 3, 4, 6):
                _unsupported("PNG color type or sample depth not supported")
            valid_depth = {0: (1, 2, 4, 8), 2: (8,), 3: (1, 2, 4, 8), 4: (8,), 6: (8,)}
            if depth not in valid_depth[color] or comp or filt or interlace not in (0, 1):
                _invalid("invalid PNG header encoding")
        elif kind == b"IDAT":
            if idat_ended or (color == 3 and b"PLTE" not in seen):
                _invalid("invalid PNG data ordering")
            compressed.extend(payload)
        elif kind == b"IEND":
            if size or b"IDAT" not in seen or end != len(data):
                _invalid("malformed PNG termination or trailing data")
            _png_stream(compressed, w, h, depth, color, interlace)
            return w, h, orientation
        elif kind in (b"PLTE", b"tRNS", b"sRGB", b"eXIf"):
            metadata = _metadata(metadata, size)
            if b"IDAT" in seen:
                _unsupported("post-IDAT metadata not supported")
            if kind == b"eXIf":
                orientation = _orientation(payload)
            elif kind == b"sRGB" and (size != 1 or payload[0] > 3):
                _invalid("invalid sRGB rendering intent")
            elif kind == b"PLTE":
                if not 3 <= size <= 768 or size % 3 or color in (0, 4) or b"tRNS" in seen:
                    _invalid("invalid PNG palette")
                palette_size = size // 3
                if color == 3 and palette_size > 2**depth:
                    _invalid("PNG palette exceeds indexed bit depth")
            elif kind == b"tRNS":
                valid = ((color == 0 and size == 2) or (color == 2 and size == 6)
                         or (color == 3 and b"PLTE" in seen and 1 <= size <= palette_size))
                if not valid:
                    _invalid("invalid PNG transparency")
                if color in (0, 2) and any(
                    value >= 2**depth for (value,) in struct.iter_unpack(">H", payload)
                ):
                    _invalid("PNG transparency sample outside bit depth")
        else:
            # Includes APNG, compressed/uncompressed text, ICC, gamma/chromaticity,
            # and unknown chunks. Reject before Pillow can decompress metadata.
            _unsupported("PNG chunk outside the restricted allowlist")
        seen.add(kind)
        pos = end
    _invalid("missing PNG IEND")


def _jpeg(data: bytes) -> tuple[int, int, int]:
    pos, count, metadata = 2, 0, 0
    in_scan = False
    dimensions = None
    exif_seen = False
    jfif_seen = False
    orientation = 1
    scans = 0
    while pos < len(data):
        if in_scan:
            pos = data.find(b"\xff", pos)
            if pos < 0:
                break
        elif data[pos] != 255:
            _invalid("JPEG marker expected")
        while pos < len(data) and data[pos] == 255:
            pos += 1
        if pos >= len(data):
            break
        marker = data[pos]
        pos += 1
        if in_scan and (marker == 0 or 0xD0 <= marker <= 0xD7):
            continue
        in_scan = False
        count += 1
        if count > MAX_CONTAINER_ITEMS:
            _invalid("oversized JPEG marker inventory")
        if marker == 0xD9:
            if pos != len(data) or dimensions is None or not scans:
                _invalid("invalid JPEG termination or trailing data")
            return (*dimensions, orientation)
        if pos + 2 > len(data):
            _invalid("truncated JPEG marker")
        size = struct.unpack_from(">H", data, pos)[0]
        if size < 2 or pos + size > len(data):
            _invalid("malformed JPEG marker length")
        payload = data[pos + 2:pos + size]
        pos += size
        if marker in (0xC0, 0xC2):
            if dimensions is not None or len(payload) < 6:
                _invalid("malformed or duplicate JPEG frame header")
            precision, h, w, components = struct.unpack_from(">BHHB", payload)
            _dimensions(w, h)
            if precision != 8 or components not in (1, 3):
                _unsupported("JPEG sample precision or color components not supported")
            if len(payload) != 6 + 3 * components:
                _invalid("malformed JPEG frame components")
            dimensions = (w, h)
        elif marker == 0xDA:
            if dimensions is None or not payload or len(payload) != 4 + 2 * payload[0]:
                _invalid("malformed JPEG scan header")
            scans += 1
            in_scan = True
        elif marker == 0xE0 and payload.startswith(b"JFIF\x00"):
            metadata = _metadata(metadata, len(payload))
            if jfif_seen:
                _invalid("duplicate JPEG JFIF metadata")
            jfif_seen = True
            if len(payload) < 14 or len(payload) != 14 + 3 * payload[12] * payload[13]:
                _invalid("malformed JPEG JFIF metadata")
        elif marker == 0xE1 and payload.startswith(b"Exif\x00\x00"):
            metadata = _metadata(metadata, len(payload))
            if exif_seen:
                _invalid("duplicate JPEG EXIF metadata")
            exif_seen = True
            orientation = _orientation(payload[6:])
        elif marker in (0xC4, 0xDB, 0xDD):
            # Huffman, quantization, restart interval: validated by decoder.
            pass
        else:
            # ICC, MPF, XMP, comments, arithmetic coding and other extensions
            # are not part of this deliberately restricted decoder policy.
            _unsupported("JPEG marker outside the restricted allowlist")
    _invalid("missing JPEG EOI")


def _transform(w: int, h: int, orientation: int) -> tuple[int, int, int, int, int, int]:
    return ((1, 0, 0, 0, 1, 0), (-1, 0, w - 1, 0, 1, 0),
            (-1, 0, w - 1, 0, -1, h - 1), (1, 0, 0, 0, -1, h - 1),
            (0, 1, 0, 1, 0, 0), (0, -1, h - 1, 1, 0, 0),
            (0, -1, h - 1, -1, 0, w - 1), (0, 1, 0, -1, 0, w - 1))[orientation - 1]


def decode_approved_image(*, bundle_root: Path, approval: SourceApproval) -> DecodedImage:
    """Decode trusted local bytes only; no network, write, or interchange output.

    Requires the separately qualified Artistic Engine interpreter on BART.
    Not a sandbox for untrusted data. No global Pillow flags are modified.
    """
    data = _read_source(bundle_root, approval)
    if data.startswith(_PNG_SIGNATURE):
        fmt = "PNG"
        w, h, orientation = _png(data)
    elif data.startswith(b"\xff\xd8"):
        fmt = "JPEG"
        w, h, orientation = _jpeg(data)
    else:
        _unsupported("only PNG and JPEG source bytes are supported")
    if ImageFile.LOAD_TRUNCATED_IMAGES is not False:
        raise ContractError("INTERNAL", "unsafe Pillow truncated-image setting")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            # PNG verify checks container integrity; JPEG verify is not sufficient
            # alone, so full load is always required after reopening the bytes.
            with Image.open(BytesIO(data), formats=_FORMATS) as image:
                if image.format != fmt or image.size != (w, h):
                    _invalid("decoder and container header disagree")
                if getattr(image, "n_frames", 1) != 1:
                    _unsupported("multiframe images are not supported")
                if image.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
                    _unsupported("unsupported decoded color mode")
                if "icc_profile" in image.info:
                    _unsupported("ICC profiles are not supported")
                image.verify()
            with Image.open(BytesIO(data), formats=_FORMATS) as image:
                image.load()
                rgba = image.convert("RGBA").tobytes()
    except ContractError:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise ContractError("INVALID_INPUT", "malformed or rejected image data") from exc
    except Exception as exc:
        raise ContractError("INTERNAL", "unexpected image decoder failure") from exc
    if len(rgba) != 4 * w * h:
        raise ContractError("INTERNAL", "unexpected decoded pixel buffer length")
    nw, nh = (h, w) if orientation >= 5 else (w, h)
    affine = _transform(w, h, orientation)
    a, b, c, d, e, f = affine
    rgb = bytearray(3 * w * h)
    for y in range(h):
        for x in range(w):
            src = 4 * (y * w + x)
            dst = 3 * ((d * x + e * y + f) * nw + a * x + b * y + c)
            alpha = rgba[src + 3]
            for channel in range(3):
                rgb[dst + channel] = (rgba[src + channel] * alpha + 255 * (255 - alpha) + 127) // 255
    versions = tuple((name, str(value)) for name, value in (
        ("pillow", PIL.__version__), ("jpeg", features.version_codec("jpg")),
        ("libjpeg_turbo", features.version_feature("libjpeg_turbo")),
        ("zlib", features.version_codec("zlib")), ("zlib_ng", features.version_feature("zlib_ng")),
        ("python_zlib", zlib.ZLIB_RUNTIME_VERSION),
    ))
    return DecodedImage(approval, fmt, w, h, nw, nh, orientation, affine, bytes(rgb), versions)
