import fcntl
import os
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any

import numpy as np

from radar_phase2 import board_agent as ba
from tests.fake_rp import FakeBoard

G = ba.GUARD
F = ba.FRAME


def template(period: float = 127.0) -> np.ndarray:
    t = np.arange(F)
    return (0.8 * np.cos(2 * np.pi * t / period)).astype(np.float32)


def frame_job(**over):
    job = dict(mode="frame", label="calibration", amplitude_v=0.05, approved_vmax=0.05,
               wiring_confirmed=True, timeout_s=0.25, deadline_s=5.0, board=dict(TEST_BOARD))
    job.update(over)
    return job


def dry_job(**over):
    job = dict(mode="dry", label="dry", amplitude_v=0.05, approved_vmax=None,
               wiring_confirmed=False, timeout_s=0.25, deadline_s=5.0, board=dict(TEST_BOARD))
    job.update(over)
    return job


# Test identities only; the real Board A identity lives in the untracked board_a.env.
TEST_BOARD = {"host": "rp-test-a", "mac": "02:00:5e:00:00:0a"}
OTHER_BOARD = {"host": "rp-test-b", "mac": "02:00:5e:00:00:0b"}
# What Board A showed after a clean boot (read-only probe 2026-12-21, OS 3.00-57): the image this agent was verified on.
STOCK_UIO = ("api@40000000", "osc@05000000", "osc_ch1@01000000", "osc_ch2@02000000")
STOCK_IMAGE = {"loaded": "v0.94", "uio": STOCK_UIO}
# What it showed after an SDR app had loaded its own bitstream and was stopped: no name file, no osc devices.
SDR_IMAGE = {"loaded": None, "uio": ("api@40000000",)}


class Board:
    """A fake board root (/proc, /sys), systemctl answers and a lock folder."""

    def __init__(self, fake: FakeBoard | None = None, *, host=TEST_BOARD["host"],
                 mac=TEST_BOARD["mac"], scpi="inactive", jobs="", procs=(), listen_5000=False,
                 systemctl_missing=False, deadline=None, units=None, listen=(), fpga="operating",
                 onboard_lock=False, image=None):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "proc/sys/kernel").mkdir(parents=True)
        (root / "proc/sys/kernel/hostname").write_text(host + "\n")
        (root / "sys/class/net/eth0").mkdir(parents=True)
        (root / "sys/class/net/eth0/address").write_text(mac + "\n")
        (root / "proc/net").mkdir(parents=True)
        header = "  sl  local_address rem_address   st\n"
        ports = [5000] if listen_5000 else []
        ports += list(listen)
        lines = "".join(f"   {i}: 00000000:{p:04X} 00000000:0000 0A\n" for i, p in enumerate(ports))
        (root / "proc/net/tcp").write_text(header + lines)
        if fpga is not None:
            (root / "sys/class/fpga_manager/fpga0").mkdir(parents=True)
            (root / "sys/class/fpga_manager/fpga0/state").write_text(fpga + "\n")
        (root / "proc/net/tcp6").write_text(header)
        image = STOCK_IMAGE if image is None else image
        if image["loaded"] is not None:
            (root / "tmp").mkdir()
            (root / "tmp/loaded_fpga.inf").write_text(image["loaded"])  # the board writes it without a newline
        if image["uio"] is not None:
            (root / "dev/uio").mkdir(parents=True)
            for name in image["uio"]:
                (root / "dev/uio" / name).write_text("")
        for pid, comm, cmd in procs:
            d = root / "proc" / str(pid)
            d.mkdir()
            (d / "comm").write_text(comm + "\n")
            (d / "cmdline").write_bytes(b"\0".join(c.encode() for c in cmd) + b"\0")
        (root / "run").mkdir()
        if onboard_lock:
            (root / "run/prism-onboard.lock").mkdir()
        self.root, self.lock_dir = root, root / "run"
        self.units = {"redpitaya_scpi": scpi, **(units or {})}
        self.fake = fake or FakeBoard()
        self.loaded = 0
        self.scpi, self.jobs, self.systemctl_missing = scpi, jobs, systemctl_missing
        self.deadlines: list[float] = []
        self.deadline = deadline

    def run_cmd(self, cmd):
        if self.systemctl_missing:
            raise FileNotFoundError(cmd[0])
        if cmd[:2] == ["systemctl", "is-active"]:
            states = [self.units.get(unit, "inactive") for unit in cmd[2:]]
            return (0 if "active" in states else 3), "".join(state + "\n" for state in states)
        if cmd[:2] == ["systemctl", "list-jobs"]:
            return 0, self.jobs
        raise AssertionError(cmd)

    def load_rp(self):
        self.loaded += 1
        return self.fake.module()

    def env(self):
        def arm(seconds):
            self.deadlines.append(seconds)
            if self.deadline is not None:
                return self.deadline(seconds)
            return True
        return ba.AgentEnv(load_rp=self.load_rp, sys_root=str(self.root), run_cmd=self.run_cmd,
                           lock_dir=str(self.lock_dir), arm_deadline=arm,
                           disarm_deadline=lambda: None,
                           sleep=lambda s: self.fake.calls.append(f"sleep {s}"))

    def run(self, job, arrays=None):
        job = dict(job)
        job.setdefault("board", dict(TEST_BOARD))
        if arrays is None and job["mode"] in ("frame", "dry"):
            arrays = {"out1": template(), "out2": template(53.0)}
        return ba.run_job(job, arrays or {}, self.env())


class AgentCase(unittest.TestCase):
    def board(self, *args, **kw):
        board = Board(*args, **kw)
        self.addCleanup(board.tmp.cleanup)
        return board


class BoardAgentRefusalTests(AgentCase):
    def test_wrong_identity_is_refused_before_rp_is_loaded(self):
        kws: tuple[dict[str, Any], ...] = ({"host": OTHER_BOARD["host"]}, {"mac": OTHER_BOARD["mac"]})
        for kw in kws:
            board = self.board(**kw)
            code, meta, _ = board.run(dict(mode="check"))
            self.assertEqual((code, meta["status"]), (ba.EXIT_REFUSED, "REFUSED"))
            self.assertEqual(board.loaded, 0)

    def test_job_must_name_the_board_it_expects(self):
        bad: tuple[Any, ...] = (None, "rp-test-a", {"host": "rp-test-a"}, {"host": "", "mac": TEST_BOARD["mac"]},
                                {"host": "rp-test-a", "mac": "zz:00:5e:00:00:0a"}, [TEST_BOARD])
        for want in bad:
            with self.subTest(want=want):
                board = self.board()
                job: dict[str, Any] = dict(mode="check")
                if want is not None:
                    job["board"] = want
                code, meta, _ = ba.run_job(job, {}, board.env())
                self.assertEqual((code, meta["status"]), (ba.EXIT_REFUSED, "REFUSED"))
                self.assertIn("board", meta["error"])
                self.assertEqual(board.loaded, 0)

    def test_the_named_board_is_accepted(self):
        board = self.board()
        code, meta, _ = ba.run_job(dict(mode="check", board=dict(TEST_BOARD)), {}, board.env())
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(meta["identity"], TEST_BOARD)

    def test_other_owner_of_the_board_is_refused(self):
        cases: dict[str, dict[str, Any]] = {
            "scpi": dict(scpi="active"),
            "jobs": dict(jobs="12 redpitaya_scpi.service start waiting\n"),
            "v1": dict(procs=[(4321, "python3", ["python3", "v1_capture.py", "--out", "x"])]),
            "kernel": dict(procs=[(77, "python3", ["python3", "-m", "ipykernel_launcher"])]),
            "scpi-proc": dict(procs=[(78, "scpi-server", ["/opt/redpitaya/bin/scpi-server"])]),
            "port5000": dict(listen_5000=True),
            "no-systemctl": dict(systemctl_missing=True),
            "onboard_run": dict(procs=[(5, "python3", ["python3", "/root/prism/onboard_run.py"])]),
            "fast_set": dict(procs=[(6, "python3", ["python3", "fast_set.py", "--v", "0.2"])]),
            "module form": dict(procs=[(7, "python3", ["python3", "-m", "v1_capture", "--x"])]),
            "v1_run.sh": dict(procs=[(8, "sh", ["sh", "v1_run.sh", "--out", "x"])]),
            "mis_run.sh": dict(procs=[(9, "sh", ["/bin/sh", "./mis_run.sh"])]),
            # PRISM scripts added on 2026-12-18 and any later v1_/mis_ script
            "v1_sine_run.sh": dict(procs=[(10, "sh", ["sh", "v1_sine_run.sh", "--out", "x"])]),
            "v1_sine_set.py": dict(procs=[(11, "python3", ["python3", "v1_sine_set.py", "--plan", "p"])]),
            "future v1 script": dict(procs=[(12, "python3", ["python3", "/root/prism/v1_pulse.py"])]),
            "future mis script": dict(procs=[(13, "sh", ["sh", "mis_t4_run.sh"])]),
            "prism-onboard unit": dict(units={"prism-onboard": "active"}),
            "mis-t3 unit": dict(units={"mis-t3": "activating"}),
            "onboard lock": dict(onboard_lock=True),
            "sdr 1001": dict(listen=(1001,)),
            "sdr 1002": dict(listen=(1002,)),
            "fpga not operating": dict(fpga="unknown"),
            "fpga state unreadable": dict(fpga=None),
        }
        for name, kw in cases.items():
            with self.subTest(name):
                board = self.board(**kw)
                code, meta, _ = board.run(frame_job())
                self.assertEqual(code, ba.EXIT_REFUSED, meta)
                self.assertEqual(board.loaded, 0)
                self.assertTrue(meta["reasons"])

    def test_a_foreign_fpga_image_is_refused_before_rp_is_loaded(self):
        # 2026-12-21: an SDR app left its bitstream loaded; the generator readback refused only after register writes.
        images = {
            "sdr app left loaded": SDR_IMAGE,
            "another image name": dict(STOCK_IMAGE, loaded="sdr_transceiver"),
            "osc devices missing": dict(STOCK_IMAGE, uio=("api@40000000",)),
            "one osc channel missing": dict(STOCK_IMAGE, uio=STOCK_UIO[:3]),
            "no name file": dict(STOCK_IMAGE, loaded=None),
            "no uio folder": dict(STOCK_IMAGE, uio=None),
        }
        jobs = {"check": dict(mode="check"), "off": dict(mode="off"), "frame": frame_job()}
        for name, image in images.items():
            for kind, job in jobs.items():
                with self.subTest(name, job=kind):
                    board = self.board(image=image)
                    code, meta, _ = board.run(job)
                    self.assertEqual((code, meta["status"]), (ba.EXIT_REFUSED, "REFUSED"), meta)
                    self.assertEqual(board.loaded, 0)
                    self.assertEqual(board.fake.calls, [])
                    self.assertIsNone(meta["outputs_off_confirmed"])
                    self.assertIn("v0.94", meta["error"])
                    self.assertIn("power-cycle", meta["error"])
                    self.assertTrue(meta["reasons"])

    def test_the_stock_image_passes_and_is_recorded(self):
        board = self.board()
        code, meta, _ = board.run(dict(mode="check"))
        self.assertEqual((code, meta["status"]), (ba.EXIT_OK, "OK"), meta)
        self.assertEqual(meta["fpga_image"], {"loaded": "v0.94", "uio": sorted(STOCK_UIO)})

    def test_a_program_owning_the_board_is_named_before_the_image(self):
        # a power cycle would cut a running owner off, so the owner is the reason given
        board = self.board(listen=(1001,), image=SDR_IMAGE)
        code, meta, _ = board.run(dict(mode="check"))
        self.assertEqual(code, ba.EXIT_REFUSED)
        self.assertNotIn("power-cycle", meta["error"])
        self.assertTrue(any("1001" in r for r in meta["reasons"]))
        self.assertEqual(board.loaded, 0)

    def test_missing_capabilities_are_named_and_nothing_is_initialised(self):
        board = self.board(FakeBoard(missing=("rp_AcqAxiGetWritePointerAtTrig", "rp_GenTriggerOnlyBoth")))
        code, meta, _ = board.run(dict(mode="check"))
        self.assertEqual(code, ba.EXIT_REFUSED)
        missing = meta["capabilities"]["missing"]
        self.assertIn("rp_AcqAxiGetWritePointerAtTrig", missing)
        self.assertIn("rp_GenTriggerOnlyBoth|rp_GenSynchronise", missing)
        self.assertEqual(board.fake.init_calls, 0)

    def test_check_touches_no_generator_or_acquisition_call(self):
        board = self.board()
        code, meta, _ = board.run(dict(mode="check"))
        self.assertEqual((code, meta["status"]), (ba.EXIT_OK, "OK"))
        self.assertEqual(board.fake.calls, [])
        self.assertEqual(meta["capabilities"]["missing"], [])

    def test_unapproved_or_excessive_amplitude_is_refused_before_init(self):
        for over in (dict(amplitude_v=0.06, approved_vmax=0.06), dict(approved_vmax=0.1),
                     dict(amplitude_v=0.05, approved_vmax=0.04), dict(wiring_confirmed=False),
                     dict(approved_vmax=None)):
            with self.subTest(over):
                board = self.board()
                code, meta, _ = board.run(frame_job(**over))
                self.assertEqual(code, ba.EXIT_REFUSED, meta)
                self.assertEqual(board.fake.init_calls, 0)
                self.assertEqual(board.fake.ever_enabled, [False, False])

    def test_bad_waveform_is_refused_before_init(self):
        bad = template().copy()
        bad[5] = 1.5
        for arrays in ({"out1": bad, "out2": template()}, {"out1": template()[:100], "out2": template()},
                       {"out1": template()}):
            board = self.board()
            code, meta, _ = board.run(frame_job(), arrays)
            self.assertEqual(code, ba.EXIT_REFUSED, meta)
            self.assertEqual(board.fake.init_calls, 0)

    def test_board_lock_held_elsewhere_is_refused(self):
        board = self.board()
        fd = os.open(board.lock_dir / "prism-v1.lock", os.O_CREAT | os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            code, meta, _ = board.run(frame_job())
        finally:
            os.close(fd)
        self.assertEqual(code, ba.EXIT_REFUSED, meta)
        self.assertEqual(board.fake.init_calls, 0)


class BoardAgentFrameTests(AgentCase):
    def test_frame_returns_guarded_records_and_confirms_outputs_off(self):
        fake = FakeBoard()
        board = self.board(fake)
        code, meta, arrays = board.run(frame_job())
        self.assertEqual((code, meta["status"]), (ba.EXIT_OK, "OK"), meta)
        self.assertEqual(arrays["ch1_codes"].shape, (F + 2 * G,))
        self.assertEqual(arrays["ch2_codes"].dtype, np.int16)
        self.assertTrue(meta["readback_ok"])
        self.assertTrue(meta["trigger_source_ok"])
        self.assertTrue(meta["filled"])
        self.assertTrue(meta["deadline_armed"])
        self.assertEqual(meta["written_after_trigger"], [F + G, F + G])
        self.assertEqual(meta["trigger_pointer"][0], meta["trigger_pointer"][1])
        self.assertTrue(meta["outputs_off_confirmed"])
        self.assertEqual(fake.enabled, [False, False])
        self.assertEqual(fake.ever_enabled, [True, True])
        self.assertEqual(fake.init_calls, 1)
        # the trigger lies near the end of the ring: the record must still be contiguous
        expected = fake.dc[0] + fake.gain[0] * 0.05 * template().astype(float) * 8192
        body = arrays["ch1_codes"][G:G + F].astype(float)
        self.assertLess(float(np.std(body - expected)), 4 * fake.noise)
        self.assertLess(float(np.std(arrays["ch1_codes"][:G])), 4 * fake.noise)

    def test_readback_mismatch_never_enables_outputs(self):
        for name, value in (("rp_GenGetMode", 0), ("rp_GenGetBurstCount", 2),
                            ("rp_GenGetBurstRepetitions", 0), ("rp_GenGetAmp", 0.2),
                            ("rp_GenGetBurstLastValue", 0.1), ("rp_GenGetUseLastSample", True),
                            ("rp_GenGetTriggerSource", 2), ("rp_GenGetOffset", 0.01)):
            with self.subTest(name):
                fake = FakeBoard(readback={name: value})
                code, meta, _ = self.board(fake).run(frame_job())
                self.assertEqual(code, ba.EXIT_REFUSED, meta)
                self.assertEqual(fake.ever_enabled, [False, False])
                self.assertTrue(meta["outputs_off_confirmed"])

    def test_acquisition_trigger_source_readback_is_required(self):
        fake = FakeBoard(readback={"rp_AcqGetTriggerSrc": 1})
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_REFUSED, meta)
        self.assertEqual(fake.ever_enabled, [False, False])

    def test_missing_trigger_times_out_and_turns_outputs_off(self):
        fake = FakeBoard(trigger_fires=False)
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual((code, meta["status"]), (ba.EXIT_TIMEOUT, "TIMEOUT"), meta)
        self.assertEqual(fake.enabled, [False, False])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_interruption_during_burst_turns_outputs_off(self):
        def hook():
            raise KeyboardInterrupt("operator")
        fake = FakeBoard(trigger_hook=hook)
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual((code, meta["status"]), (ba.EXIT_INTERRUPTED, "INTERRUPTED"))
        self.assertEqual(fake.enabled, [False, False])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_board_deadline_interrupts_a_stuck_call(self):
        fake = FakeBoard(trigger_hook=lambda: time.sleep(3.0))
        board = self.board(fake, deadline=ba.arm_alarm)
        env = board.env()
        env.disarm_deadline = ba.disarm_alarm
        t0 = time.monotonic()
        code, meta, _ = ba.run_job(frame_job(deadline_s=0.3), {"out1": template(), "out2": template()}, env)
        self.assertLess(time.monotonic() - t0, 2.0)
        self.assertEqual(code, ba.EXIT_TIMEOUT, meta)
        self.assertEqual(fake.enabled, [False, False])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_dry_run_configures_and_reads_back_without_output_or_trigger(self):
        fake = FakeBoard()
        code, meta, _ = self.board(fake).run(dict(mode="dry", label="dry", amplitude_v=0.05,
                                             approved_vmax=None, wiring_confirmed=False,
                                             timeout_s=0.25, deadline_s=5.0))
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertTrue(meta["readback_ok"])
        self.assertTrue(meta["trigger_source_ok"])
        self.assertFalse(meta["filled"])
        self.assertEqual(fake.ever_enabled, [False, False])
        self.assertFalse(fake.triggered)
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_off_mode_disables_and_reads_back(self):
        fake = FakeBoard()
        code, meta, _ = self.board(fake).run(dict(mode="off", deadline_s=5.0))
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertTrue(meta["outputs_off_confirmed"])
        self.assertEqual(fake.init_calls, 1)

    def test_generator_is_set_to_hi_z_and_read_back(self):
        fake = FakeBoard()
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(meta["readback"]["ch1"]["load_mode"], 0)
        self.assertIn("rp_GenSetLoadMode", fake.calls)
        fake = FakeBoard(readback={"rp_GenGetLoadMode": 1})
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_REFUSED, meta)
        self.assertEqual(fake.ever_enabled, [False, False])

    def test_missing_load_mode_api_is_recorded_not_assumed(self):
        fake = FakeBoard(missing=("rp_GenSetLoadMode", "rp_GenGetLoadMode"))
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(meta["readback"]["ch1"]["load_mode"], "unavailable")

    # Board A on OS 3.00-57 answered rp_GenSetLoadMode with status 24 (RP_NOTS) on 2026-12-18.
    def test_unsupported_load_mode_setter_is_tolerated_when_hi_z_reads_back(self):
        fake = FakeBoard(status={"rp_GenSetLoadMode": 24}, readback={"rp_GenGetLoadMode": 0})
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(meta["load_mode_set"]["ch1"]["status"], 24)
        self.assertEqual(meta["load_mode_set"]["ch2"]["result"], "not supported")
        self.assertEqual(meta["readback"]["ch1"]["load_mode"], 0)
        self.assertAlmostEqual(meta["worst_case_dac_peak_v"], 0.05)  # Hi-Z read back: no doubling

    def test_unsupported_load_mode_setter_with_50_ohm_default_is_refused(self):
        fake = FakeBoard(status={"rp_GenSetLoadMode": 24})  # the fake starts in 50 ohm mode
        code, meta, _ = self.board(fake).run(dry_job())
        self.assertEqual(code, ba.EXIT_REFUSED, meta)
        self.assertIn("load mode 1 (want Hi-Z)", meta["error"])
        self.assertEqual(fake.ever_enabled, [False, False])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_unreadable_load_mode_allows_dry_but_blocks_frame(self):
        status = {"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24}
        fake = FakeBoard(status=status)
        code, meta, _ = self.board(fake).run(dry_job())
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(meta["readback"]["ch1"]["load_mode"], "not supported")
        fake = FakeBoard(status=status)
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_REFUSED, meta)
        self.assertIn("load mode", meta["error"])
        self.assertEqual(fake.ever_enabled, [False, False])
        self.assertFalse(fake.triggered)

    def test_unreadable_load_mode_allows_a_frame_at_half_the_approval(self):
        status = {"rp_GenSetLoadMode": 24, "rp_GenGetLoadMode": 24}
        fake = FakeBoard(status=status)
        code, meta, _ = self.board(fake).run(frame_job(amplitude_v=0.03, approved_vmax=0.05, outputs=[1]))
        self.assertEqual(code, ba.EXIT_REFUSED, meta)
        self.assertIn("twice", meta["error"])
        self.assertEqual(fake.ever_enabled, [False, False])
        fake = FakeBoard(status=status)
        code, meta, _ = self.board(fake).run(frame_job(amplitude_v=0.025, approved_vmax=0.05, outputs=[1]))
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertAlmostEqual(meta["worst_case_dac_peak_v"], 0.05)
        self.assertEqual(fake.ever_enabled, [True, False])

    def test_frame_enables_only_the_requested_outputs(self):
        fake = FakeBoard()
        code, meta, _ = self.board(fake).run(frame_job(outputs=[1]))
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(meta["outputs_requested"], [1])
        self.assertEqual(fake.ever_enabled, [True, False])
        self.assertEqual(fake.enabled, [False, False])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_outputs_field_is_checked_before_rp_is_loaded(self):
        for bad in ([], [3], [0], [1, 1], "1", [True], None, [1.0], [1, 2, 1]):
            with self.subTest(bad=bad):
                fake = FakeBoard()
                board = self.board(fake)
                code, meta, _ = board.run(frame_job(outputs=bad))
                self.assertEqual(code, ba.EXIT_REFUSED, meta)
                self.assertIn("outputs", meta["error"])
                self.assertEqual(board.loaded, 0)

    def test_realtime_frame_runs_at_decimation_1_and_the_matching_table_rate(self):
        fake = FakeBoard()
        code, meta, _ = self.board(fake).run(frame_job(decimation=1, outputs=[1]))
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(meta["decimation_readback"], 1)
        self.assertAlmostEqual(meta["readback"]["ch1"]["freq_hz"], 125e6 / ba.FRAME)
        self.assertEqual(meta["decimation"], 1)
        code, meta, _ = self.board(FakeBoard()).run(frame_job())
        self.assertEqual((meta["decimation_readback"], meta["decimation"]), (256, 256))

    def test_decimation_must_be_256_or_1_before_rp_is_loaded(self):
        for bad in (0, 2, 255, 1.0, "1", True, None):
            with self.subTest(bad=bad):
                board = self.board(FakeBoard())
                code, meta, _ = board.run(frame_job(decimation=bad))
                self.assertEqual(code, ba.EXIT_REFUSED, meta)
                self.assertIn("decimation", meta["error"])
                self.assertEqual(board.loaded, 0)

    def test_other_load_mode_errors_still_stop(self):
        fake = FakeBoard(status={"rp_GenSetLoadMode": 6})
        code, meta, _ = self.board(fake).run(dry_job())
        self.assertEqual(code, ba.EXIT_ERROR, meta)
        self.assertIn("GenSetLoadMode: status 6", meta["error"])
        self.assertTrue(meta["outputs_off_confirmed"])
        fake = FakeBoard(status={"rp_GenGetLoadMode": 6}, readback={"rp_GenGetLoadMode": 0})
        code, meta, _ = self.board(fake).run(dry_job())
        self.assertEqual(code, ba.EXIT_ERROR, meta)
        self.assertIn("rp_GenGetLoadMode: status 6", meta["error"])

    def test_generator_settles_before_outputs_are_enabled(self):
        fake = FakeBoard()
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_OK, meta)
        last_setter = max(i for i, c in enumerate(fake.calls) if c == "rp_GenTriggerSource")
        first_enable = fake.calls.index("rp_GenOutEnable")
        sleeps = [float(c.split()[1]) for c in fake.calls[last_setter:first_enable] if c.startswith("sleep")]
        self.assertGreaterEqual(sum(sleeps), 0.04)

    def test_long_post_window_proves_the_output_stays_quiet(self):
        fake = FakeBoard()
        code, meta, arrays = self.board(fake).run(frame_job(post_samples=F))
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertEqual(arrays["ch1_codes"].shape, (G + F + F,))
        self.assertEqual(meta["written_after_trigger"], [2 * F, 2 * F])
        for bad in (0, G - 1, F + 1, 1.5, True):
            with self.subTest(bad):
                code, meta, _ = self.board().run(frame_job(post_samples=bad))
                self.assertEqual(code, ba.EXIT_REFUSED, meta)

    def test_invalid_timeout_or_deadline_is_refused(self):
        for over in (dict(timeout_s=0.3), dict(timeout_s=0), dict(deadline_s=11), dict(deadline_s=-1),
                     dict(timeout_s=float("nan"))):
            with self.subTest(over):
                board = self.board()
                code, meta, _ = board.run(frame_job(**over))
                self.assertEqual(code, ba.EXIT_REFUSED, meta)
                self.assertEqual(board.fake.init_calls, 0)

    def test_disable_failure_is_retried_through_reset_and_flagged(self):
        fake = FakeBoard(disable_works=False)
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertTrue(meta["outputs_off_confirmed"])
        self.assertTrue(any("disable" in w for w in meta["warnings"]))

    def test_failed_enable_counts_as_enabled_and_is_switched_off(self):
        fake = FakeBoard(enable_fails_ch=1)
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual(code, ba.EXIT_ERROR, meta)
        self.assertTrue(meta["outputs_ever_enabled"])
        self.assertEqual(fake.enabled, [False, False])
        self.assertTrue(meta["outputs_off_confirmed"])

    def test_signals_at_the_start_of_cleanup_cannot_skip_the_off_step(self):
        import signal
        import threading
        fake = FakeBoard(trigger_hook=lambda: (_ for _ in ()).throw(RuntimeError("boom")))
        for sig, handler in ((signal.SIGALRM, ba._timeout), (signal.SIGTERM, ba._interrupt)):
            with self.subTest(sig):
                previous = signal.signal(sig, handler)
                try:
                    board = self.board(fake)
                    env = board.env()
                    # aimed at this (blocked) thread, so it stays pending whatever other threads exist
                    env.disarm_deadline = lambda sig=sig: signal.pthread_kill(threading.main_thread().ident, sig)
                    code, meta, _ = ba.run_job(frame_job(), {"out1": template(), "out2": template()}, env)
                finally:
                    signal.signal(sig, previous)
                self.assertEqual(code, ba.EXIT_ERROR, meta)
                self.assertTrue(meta["outputs_off_confirmed"])
                self.assertEqual(fake.enabled, [False, False])
                self.assertIn(int(sig), meta["signals_during_cleanup"])

    def test_signals_during_cleanup_are_held_even_with_other_threads_running(self):
        """A process-directed signal can land on any thread that does not block it (numpy/BLAS start
        such threads). Blocking in the main thread alone then fails; cleanup must still finish."""
        import signal
        import threading
        stop = threading.Event()
        worker = threading.Thread(target=stop.wait, daemon=True)  # a thread that does not block the signals
        worker.start()
        self.addCleanup(stop.set)
        for sig, handler in ((signal.SIGALRM, ba._timeout), (signal.SIGTERM, ba._interrupt)):
            with self.subTest(sig):
                failed = []

                def boom():
                    failed.append(True)
                    raise RuntimeError("boom")
                fake = FakeBoard(trigger_hook=boom)
                board = self.board(fake)
                env = board.env()
                load = env.load_rp

                def load_rp(sig=sig):
                    rp = load()
                    disable = rp.rp_GenOutDisable

                    def kill_then_disable(ch):
                        if failed:  # only in cleanup: the body has already failed
                            os.kill(os.getpid(), sig)  # arrives in the middle of switching the outputs off
                            for _ in range(100):  # wait until it is recorded or held, not a fixed delay
                                if sig in ba._DEFERRED or sig in signal.sigpending():
                                    break
                                time.sleep(0.01)
                        return disable(ch)
                    rp.rp_GenOutDisable = kill_then_disable
                    return rp
                env.load_rp = load_rp
                previous = signal.signal(sig, handler)
                try:
                    code, meta, _ = ba.run_job(frame_job(), {"out1": template(), "out2": template()}, env)
                finally:
                    signal.signal(sig, previous)
                self.assertEqual(code, ba.EXIT_ERROR, meta)
                self.assertTrue(meta["outputs_off_confirmed"], meta)
                self.assertEqual(fake.enabled, [False, False])
                self.assertIn(int(sig), meta["signals_during_cleanup"])

    def test_dry_run_without_fill_state_checks_the_ring_is_still_running(self):
        fake = FakeBoard(missing=("rp_AcqAxiGetBufferFillState",))
        code, meta, _ = self.board(fake).run(dict(mode="dry", label="dry", amplitude_v=0.05,
                                                  timeout_s=0.25, deadline_s=5.0))
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertTrue(meta["ring_running_without_trigger"])

    def test_frame_without_fill_state_waits_at_least_one_frame(self):
        fake = FakeBoard(missing=("rp_AcqAxiGetBufferFillState",))
        board = self.board(fake)
        code, meta, _ = board.run(frame_job())
        self.assertEqual(code, ba.EXIT_OK, meta)
        self.assertGreaterEqual(meta["capture_s"], (F + G) / (125e6 / 256))

    def test_stuck_output_is_stop_unconfirmed(self):
        fake = FakeBoard(stuck_on=True)
        code, meta, _ = self.board(fake).run(frame_job())
        self.assertEqual((code, meta["status"]), (ba.EXIT_STOP_UNCONFIRMED, "STOP_UNCONFIRMED"))
        self.assertFalse(meta["outputs_off_confirmed"])

    def test_payload_roundtrip(self):
        board = self.board()
        payload = ba.pack(frame_job(), {"out1": template(), "out2": template(53.0)})
        code, out = ba.execute(payload, board.env())
        meta, arrays = ba.unpack(out)
        self.assertEqual(code, ba.EXIT_OK)
        self.assertEqual(meta["status"], "OK")
        self.assertEqual(arrays["ch2_codes"].shape, (F + 2 * G,))


if __name__ == "__main__":
    unittest.main()
