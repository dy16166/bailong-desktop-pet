"""Indexed, independent gzip members: seek without expanding an entire clip."""
from __future__ import annotations

from collections import OrderedDict
from hashlib import sha256
import json
from pathlib import Path
import zlib

SIDE = 512
STRIDE = SIDE * SIDE * 4
FORMAT = 3
HOT_FRAMES = 4


def cache_path(cache: Path, item: dict) -> Path:
    return cache / f'{item["id"]}-hq.rgba.gz'


def frame_count(item):
    return len(item.get('frameTimesMs') or ()) or round(item['durationMs'] * item.get('fps', 24) / 1000)


def source_hash(path):
    digest = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(256 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read_index(cache, source, item):
    packed = cache_path(cache, item)
    try:
        meta = json.loads(packed.with_suffix('.json').read_text(encoding='utf-8'))
        if (meta['format'] != FORMAT or meta['size'] != SIDE or
                meta['sourceSize'] != source.stat().st_size or
                meta['frames'] != frame_count(item)):
            return None
        offsets = meta['offsets']
        if (not isinstance(offsets, list) or len(offsets) != meta['frames'] + 1 or
                offsets[0] != 0 or offsets[-1] != packed.stat().st_size or
                any(type(x) is not int for x in offsets) or
                any(not 0 < b - a < STRIDE + 65536 for a, b in zip(offsets, offsets[1:]))):
            return None
        # ZIP and many sync tools round mtimes. Compare the actual source bytes.
        if meta['sourceSHA256'] == source_hash(source):
            return offsets
    except (KeyError, IndexError, OSError, TypeError, ValueError):
        pass
    return None


def decode_source(path):
    if path.suffix.lower() == '.webm':
        from video_frames import rgba_frames
        yield from rgba_frames(path, SIDE)
    else:
        from PIL import Image
        with Image.open(path) as source:
            for i in range(source.n_frames):
                source.seek(i)
                yield source.convert('RGBA').resize((SIDE, SIDE),Image.Resampling.LANCZOS).tobytes()


def read_member(stream, offsets, index):
    start = offsets[index]
    stream.seek(start)
    data = stream.read(offsets[index + 1] - start)
    decoder = zlib.decompressobj(wbits=31)
    raw = decoder.decompress(data, STRIDE + 1)
    if not decoder.eof or decoder.unused_data or len(raw) != STRIDE:
        raise ValueError('动画缓存帧损坏')
    return raw


class FrameSequence:
    """Small, indexable pixmap window. The fallback also uses bounded memory."""
    def __init__(self, source, item, display_side, cache):
        self.source = source
        self.side = display_side
        self.count = frame_count(item)
        self.resident = OrderedDict()
        self.path = cache_path(cache, item)
        self.offsets = read_index(cache, source, item)
        self.flip = (item.get('playbackFacing', item.get('sourceFacing')) != item.get('sourceFacing'))
        self.skip_blank = bool(item.get('skipTransparentOpening')) and self.count > 1
        self.stream = self.decoder = None
        self.next_index = 0

    @property
    def using_cache(self):
        return self.offsets is not None

    def __len__(self):
        return self.count

    def close(self):
        if getattr(self, 'stream', None) is not None:
            self.stream.close()
            self.stream = None
        if getattr(self, 'decoder', None) is not None:
            self.decoder.close()
            self.decoder = None

    def _raw(self, index):
        if self.using_cache:
            try:
                if self.stream is None:
                    self.stream = self.path.open('rb')
                return read_member(self.stream, self.offsets, index)
            except (OSError, ValueError, zlib.error):
                self.close()
                self.offsets = None
        if self.decoder is None or index < self.next_index:
            self.close()
            self.decoder = decode_source(self.source)
            self.next_index = 0
        try:
            while self.next_index <= index:
                raw = next(self.decoder)
                self.next_index += 1
            if self.next_index == self.count:
                self.close()
            return raw
        except StopIteration as exc:
            self.close()
            raise RuntimeError('动画帧不完整：' + self.source.name) from exc

    def __getitem__(self, index):
        if isinstance(index, slice):
            return [self[i] for i in range(*index.indices(len(self)))]
        if index < 0:
            index += self.count
        if not 0 <= index < self.count:
            raise IndexError(index)
        # These three captures start with one transparent video frame. Hold
        # the next picture across that interval without changing the clock.
        if index == 0 and self.skip_blank:
            index = 1
        if index in self.resident:
            self.resident.move_to_end(index)
            return self.resident[index]
        from PySide6.QtGui import QImage, QPixmap
        from PySide6.QtCore import Qt
        raw = self._raw(index)
        image = QImage(raw, SIDE, SIDE, SIDE * 4, QImage.Format.Format_RGBA8888)
        if self.flip:
            image = image.flipped(Qt.Orientation.Horizontal)
        # QPixmap owns its native premultiplied pixels after conversion.
        pixmap = QPixmap.fromImage(image)
        if self.side != SIDE:
            pixmap = pixmap.scaled(self.side, self.side, Qt.AspectRatioMode.IgnoreAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
        self.resident[index] = pixmap
        while len(self.resident) > HOT_FRAMES:
            self.resident.popitem(last=False)
        return pixmap

    def __del__(self):
        self.close()
