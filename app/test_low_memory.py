"""Behavior of the shipped assets, independently of the installed desktop pet."""
import os
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
import json
import shutil
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from pet import Pet, ROOT

app = QApplication.instance() or QApplication([])


class LowMemoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pet = Pet()
        cls.pet.tick.stop()
        cls.pet.sound_disabled = True

    @classmethod
    def tearDownClass(cls):
        cls.pet.close()

    def test_native_counts_and_first_visible_frame(self):
        p = self.pet
        for v, count in zip(p.movement_slots, [121, 264, 219]):
            with self.subTest(id=v['id']):
                clip = p.load(v)
                self.assertEqual(len(clip), count)
                self.assertFalse(clip[0].isNull())
                self.assertGreater(clip[0].toImage().pixelColor(p.frame_size//2,p.frame_size//2).alpha(), 128)
                self.assertEqual(clip[0].toImage(), clip[1].toImage())
                self.assertTrue(clip[0].hasAlphaChannel())
                self.assertEqual(clip[0].toImage().pixelColor(0,0).alpha(), 0)

    def test_small_frame_window_and_indexed_seeking(self):
        p = self.pet
        for v in p.movement_slots + p.idles + p.variants[:2]:
            clip = p.load(v)
            self.assertTrue(clip.using_cache)
            for i in (0,1,2,4,6,7,len(clip)-1,6,3):
                self.assertEqual(clip[i].width(), p.frame_size)
                self.assertLessEqual(len(clip.resident), 4)
            self.assertLessEqual(len(p.cache),2)
            self.assertEqual(sum(len(v) for v in p.pinned_frames.values()),1)
            with self.assertRaises(IndexError):
                _ = clip[len(clip)]
            self.assertEqual(clip[-1].toImage(), clip[len(clip)-1].toImage())

    def test_zip_timestamp_ignored_and_changed_source_rejected(self):
        from frame_cache import read_index
        pet = self.pet
        item = pet.idles[0]
        cache = ROOT / 'app/cache'
        with tempfile.TemporaryDirectory() as folder:
            copied = Path(folder) / 'test.webm'
            shutil.copyfile(pet.asset_path(item), copied)
            os.utime(copied, (1500000000,1500000000))
            self.assertIsNotNone(read_index(cache, copied, item))
            with copied.open('r+b') as stream:
                stream.seek(10)
                temp = stream.read(1)
                stream.seek(10)
                stream.write(bytes([temp[0] ^ 1]))
            self.assertIsNone(read_index(cache, copied, item))

    def test_no_cache_and_corrupt_frame_have_the_same_pixels(self):
        from frame_cache import FrameSequence, cache_path
        pet = self.pet
        item = pet.movement_slots[0]
        source = pet.asset_path(item)
        cached = pet.load(item)
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            raw = FrameSequence(source, item, 256, cache)
            self.assertFalse(raw.using_cache)
            self.assertEqual(len(raw),121)
            self.assertEqual(cached[0].toImage(),raw[0].toImage())
            self.assertEqual(cached[62].toImage(),raw[62].toImage())
            self.assertEqual(cached[3].toImage(),raw[3].toImage())
            raw.close()
            data = cache_path(ROOT/'app/cache',item)
            packet = cache_path(cache,item)
            shutil.copyfile(data,packet)
            shutil.copyfile(data.with_suffix('.json'),packet.with_suffix('.json'))
            with packet.open('r+b') as f:
                offsets=json.loads(packet.with_suffix('.json').read_text())['offsets']
                f.seek(offsets[1])  # First *displayed* picture, after the empty capture.
                f.write(b'BAD')
            recovered = FrameSequence(source,item,256,cache)
            try:
                self.assertTrue(recovered.using_cache)
                self.assertEqual(cached[0].toImage(),recovered[0].toImage())
                self.assertFalse(recovered.using_cache)
            finally:
                recovered.close()

    def test_quota_selftest_is_independent_of_decode_time(self):
        from selftest import check_quota_once
        import time
        self.pet.next_leisure_at=time.monotonic()-45
        self.pet.last_interaction=time.monotonic()-60
        check_quota_once(self.pet)
        self.assertEqual(self.pet.mode,'idle')

    def test_spread_wings_fit_the_render_width(self):
        for item in self.pet.movement_slots[1:]:
            self.assertLessEqual(item['renderScale']+2*abs(item['renderOffset'][0]),1.0)

    def test_switch_releases_uncached_decoder(self):
        p=self.pet
        p.cache.clear()
        with tempfile.TemporaryDirectory() as empty, patch('pet.ROOT',Path(empty)):
            p.play(p.idles[0],'idle')
            idle=p.frames
            self.assertIsNotNone(idle.decoder)
            p.play(p.manifest['dragAnimation'],'drag')
            self.assertIsNone(idle.decoder)
            p.frames.close()
        p.cache.clear()
        p.play(p.idles[0],'idle')

    def test_both_directions_use_the_intended_art(self):
        p = self.pet
        # Check against the supplied left-facing WebM, independent of cache metadata.
        from video_frames import rgba_frames
        for item in p.movement_slots:
            with self.subTest(id=item['id']):
                raw = rgba_frames(p.asset_path(item),512)
                try:
                    for _ in range(1+len(p.load(item))//2):
                        frame=next(raw)
                finally:
                    raw.close()
                original=QImage(frame,512,512,2048,QImage.Format.Format_RGBA8888)
                from PySide6.QtGui import QPixmap
                right=QPixmap.fromImage(original.flipped(Qt.Orientation.Horizontal)).scaled(
                    p.frame_size,p.frame_size,Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)
                clip=p.load(item)
                self.assertEqual(right.toImage(),clip[len(clip)//2].toImage())
                render=[]
                for direction in (-1,1):
                    p.move(230,180)
                    with patch('pet.plan_movement',return_value=((230+direction*100,160),direction<0)):
                        self.assertTrue(p.start_movement(item,manual=True))
                    self.assertEqual(p.movement_mirrored,direction<0)
                    p.index=len(clip)//2
                    render.append(p.snapshot_frame().toImage())
                    p.advance_movement(item['moveStartMs']/1000)
                    self.assertEqual(p.x(),230)
                    p.advance_movement((item['moveStartMs']+item['moveStopMs'])/2000)
                    self.assertEqual(p.x(),230+direction*50)
                    p.advance_movement(item['moveStopMs']/1000)
                    self.assertEqual(p.x(),230+direction*100)
                    p.advance_movement(item['durationMs']/1000)
                    self.assertEqual(p.x(),230+direction*100)
                self.assertNotEqual(render[0],render[1])
                # Qt's subpixel sampling may differ by a few levels at edges.
                a=render[0].flipped(Qt.Orientation.Horizontal)
                b=render[1]
                self.assertLess(sum(abs(x-y) for x,y in zip(bytes(a.constBits()),bytes(b.constBits())))/a.sizeInBytes(),1.5)
                p.finish_movement()
