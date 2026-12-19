import io
import os
import sys
import json
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from radar_phase2 import board_agent as ba
from radar_phase2 import dma_stream as dma
from tests.fake_rp import FakeBoard
from tests.test_board_agent import Board, TEST_BOARD
from tools import nems_live as live


class StreamingFake(FakeBoard):
    """Advance the producer separately from the reads and enforce wrap-around."""
    def __init__(self, **options):
        super().__init__(source=(0, 0), ring_samples=8*ba.FRAME, **options)
        self.progress = 0
        self.blocked = False
        self.observed_count = None

    def _fire(self):
        super()._fire()
        count = self.gen[0]["count"]
        self.observed_count = count
        self.acq["filled"] = [False, False]
        self.acq["ptr"] = [self.start_ptr]*2
        for i in range(count):
            pos = (self.start_ptr + i*ba.FRAME + np.arange(ba.FRAME)) % self.B
            for ch in (0, 1):
                self.rings[ch][pos] = np.rint((100 + 10*i + ch)*dma.TEMPLATE).astype(np.int16)
        if self.clip:
            self.rings[0][self.start_ptr] = 8191

    def module(self):
        rp = super().module()

        def pointer(ch):
            if ch == 0 and not self.blocked:
                self.progress = min(self.progress + 4096, self.acq["delay"][0] + self.written_extra)
                if self.progress == self.acq["delay"][0] + self.written_extra:
                    self.acq["filled"] = [True, True]
            return [0, (self.start_ptr + self.progress) % self.B]

        rp.rp_AcqAxiGetWritePointer = pointer
        return rp


class DmaTests(unittest.TestCase):
    def capture(self, fake, changes=None, sink=None):
        board = Board(fake)
        self.addCleanup(board.tmp.cleanup)
        env = board.env()
        data = io.BytesIO()
        env.stream_sink = sink or ba.send_dma_frame
        env.monotonic = lambda: len(fake.calls)*1e-5
        if fake.blocked:
            ticks = iter(np.arange(0, 20, .05))
            env.monotonic = lambda: next(ticks)
        job, arrays = ba.unpack(dma.request(TEST_BOARD, 4, .05))
        job.update(changes or {})
        with patch.object(ba.sys, "stdout") as stdout:
            stdout.buffer = data
            code, result = ba.execute(ba.pack(job, arrays), env)
        return code, ba.unpack(result)[0], io.BytesIO(data.getvalue()+result)

    def test_stream_during_dma_with_wrap_and_shutdown(self):
        fake = StreamingFake()
        code, meta, pipe = self.capture(fake)
        self.assertEqual(code, 0, meta)
        frames = []
        dma.receive(pipe, 4, lambda i, t, data: frames.append(data))
        self.assertEqual(len(frames), 4)
        for i, pair in enumerate(frames):
            for ch in (0, 1):
                np.testing.assert_array_equal(pair[ch], np.rint((100 + 10*i + ch)*dma.TEMPLATE))
        self.assertEqual(fake.observed_count, 4)
        self.assertEqual(fake.ever_enabled, [True, False])
        self.assertEqual(fake.enabled, [False, False])
        self.assertEqual(fake.calls.count("rp_GenTriggerOnlyBoth"), 1)
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_process_pipeline_over_binary_pipes(self):
        # Exercise the actual bootstrap, frame decoder, cleanup and trailer
        # through pipes. Replace only the device environment and SSH executable.
        runner = dma.bt.SshRunner(host="fake", known_hosts="unused", ssh_timeout_s=20)
        bootstrap = dma.bt.BOOTSTRAP.replace(
            "sys.exit(m.entry(d[i+1+n:]))",
            "from tests.test_nems_live import Board,StreamingFake;"
            "b=Board(StreamingFake());e=b.env();e.stream_sink=m.send_dma_frame;"
            "rc,reply=m.execute(d[i+1+n:],e);sys.stdout.buffer.write(reply);sys.exit(rc)",
        )
        seen = []
        with patch.object(runner, "command", return_value=([sys.executable, "-c", bootstrap], os.environ)):
            meta = dma.exchange(runner, dma.request(TEST_BOARD, 4, .05), 4,
                                lambda i, t, data: seen.append(i))
        self.assertEqual(seen, [0, 1, 2, 3])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_first_callback_precedes_fill(self):
        fake = StreamingFake()
        ready = []
        code, meta, _ = self.capture(fake, sink=lambda *_: ready.append(fake.acq["filled"][0]))
        self.assertEqual(code, 0, meta)
        self.assertEqual(ready, [False, False, False, True])

    def test_stream_restrictions_before_enable(self):
        for edit in (dict(allow_stream=False), dict(frames=211), dict(frames=0),
                     dict(decimation=1), dict(outputs=[1, 2]), dict(wiring_confirmed=False),
                     dict(amplitude_v=.04), dict(frames=8)):
            with self.subTest(edit=edit):
                fake = StreamingFake()
                code, meta, _ = self.capture(fake, edit)
                self.assertEqual(code, ba.EXIT_REFUSED, meta)
                self.assertFalse(any(fake.ever_enabled))

    def test_bad_count_readback_never_enables(self):
        fake = StreamingFake(readback={"rp_GenGetBurstCount": 1})
        code, _, _ = self.capture(fake)
        self.assertEqual(code, ba.EXIT_REFUSED)
        self.assertFalse(any(fake.ever_enabled))

    def test_tail_pointer_tolerance_only_in_guard(self):
        code, meta, _ = self.capture(StreamingFake(written_extra=-1))
        self.assertEqual(code, 0, meta)
        self.assertEqual(meta["streamed"], 4)
        code, meta, _ = self.capture(StreamingFake(written_extra=-ba.GUARD))
        self.assertEqual(code, ba.EXIT_ERROR)
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_dma_faults_close_outputs(self):
        for fake in [StreamingFake(trig_ptr_offset_ch2=1), StreamingFake(clip=True),
                     StreamingFake(status={"rp_AcqAxiGetDataRawNP": 3})]:
            code, meta, _ = self.capture(fake)
            self.assertNotEqual(code, 0)
            self.assertTrue(meta["outputs_off_confirmed"])
            self.assertEqual(fake.enabled, [False, False])

    def test_stall_and_disconnect(self):
        fake = StreamingFake()
        fake.blocked = True
        code, meta, _ = self.capture(fake)
        self.assertEqual(code, ba.EXIT_TIMEOUT)
        self.assertTrue(meta["outputs_off_confirmed"])

        def disconnect(*_):
            raise BrokenPipeError()

        code, meta, _ = self.capture(StreamingFake(), sink=disconnect)
        self.assertEqual(code, ba.EXIT_ERROR)
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_reject_missing_reordered_or_truncated_records(self):
        _, _, pipe = self.capture(StreamingFake())
        data = pipe.getvalue()
        for broken in (data[:8], data[ba.STREAM_HEADER.size+4*ba.FRAME:], data[:100], data[:0]):
            with self.assertRaises(RuntimeError):
                dma.receive(io.BytesIO(broken), 4, lambda *_: None)

    def test_no_board_access_without_gates(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(dma.bt, "load_board") as config:
            with self.assertRaises(SystemExit), patch("sys.stderr", io.StringIO()):
                live.main(["--live", "--out", tmp])
            config.assert_not_called()


class MotionTests(unittest.TestCase):
    def test_demo_transitions_both_directions_and_hold(self):
        detector = live.Detector()
        states = [detector.step(pair)[0] for pair in live.demo(180)]
        self.assertEqual(states[:45], ["AIR CAL"]*45)
        self.assertEqual(states[55], "QUIET")
        self.assertEqual(states[72], "MOVING")
        self.assertEqual(states[106], "OFFSET")
        self.assertEqual(states[133], "MOVING")
        self.assertEqual(states[167], "QUIET")

    def test_slowest_demo_has_two_separate_motion_intervals(self):
        detector = live.Detector()
        moving = [detector.step(p)[0] == "MOVING" for p in live.demo(210)]
        self.assertEqual(sum(x and not y for x, y in zip(moving[1:], moving)), 2)

    def test_common_gain_and_delay_and_bad_reference(self):
        pair = next(live.demo(180))
        d = live.Detector()
        for i in range(60):
            state = d.step(pair.astype(float)*(1+i/300))[0]
        self.assertEqual(state, "QUIET")
        pair[1] = 0
        with self.assertRaisesRegex(ValueError, "coherent"):
            d.step(pair)

    def test_offline_replay_preserves_origin_and_decisions(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(dma.bt, "load_board") as config:
            opts = ["--fast", "--out", tmp]
            a = live.main(opts)
            b = live.main([*opts, "--replay", str(a / "stream.npz")])
            config.assert_not_called()
            first, second = [json.loads((p / "summary.json").read_text()) for p in (a, b)]
            self.assertEqual(second["source"], "REPLAY / SIMULATION")
            self.assertEqual(first["motion_frames"], second["motion_frames"])
            self.assertTrue((b / "motion.png").exists())
