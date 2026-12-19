# Phase 3C · PRISM–R Coil Scope · EN / TH

[English](#english) · [ภาษาไทย](#thai) · [Phase 3B DMA](NEMS-LIVE.md) · [Bench results / ผลวัดจริง](NEMS.md)

## Quick start / เริ่มใช้งาน

Run one command at a time from the repository root, using the Phase 3B Python 3.11+ environment with requirements.txt installed. ใช้ Python ของ Phase 3B ที่ติดตั้ง requirements.txt แล้ว รันทีละคำสั่งจากโฟลเดอร์หลักของ repo

```sh
# Offline / เดโมแบบออฟไลน์
python3 -m tools.prism_scope --demo --lang th

# Local, timed simulation. Press Enter in the terminal. / กด Enter เริ่มสตรีมจำลอง
python3 -m tools.prism_scope --stream-demo --lang en

# Replay / เปิดไฟล์เดิม โดยเปลี่ยนชื่อโฟลเดอร์ให้ตรงกับรอบที่บันทึก
python3 -m tools.prism_scope --replay runs/motion-XX/stream.npz
```

All three modes work without a board. ทั้งสามโหมดนี้ไม่เชื่อมต่อบอร์ด

## English

Select **EN** or **TH** at any time without resetting the frame or calibration. The initial locale follows `--lang`, a saved choice (where browser storage permits), then the browser language. Each local server uses a fresh port. Use `--lang` for a predictable language across runs.

- The offline demo loops. Click the history at 2.45 s, 3.52 s and 5.20 s to see MOVING, OFFSET and QUIET. The simulated gap is illustrative.
- The paced demo uses the same HTTP viewer as live acquisition. Open the printed loopback URL on the host if the browser does not open. Use `--no-open` for manual launch. The viewer is read-only.
- OUT1 is the normalised command before the DAC. IN2 measures the Y splitter reference. IN1 is total coil response including direct coupling and noise. The ADC traces show the same 512-sample segment (17 of 32) of each frame in raw counts. The command is a template and can have a different time origin. Each trace has its own scale. Spectrum uses a Hann window and dB relative to each channel peak.
- The Phase 3B detector uses the full frame. Keep the coil clear during AIR CAL (45 frames, about 1.51 s). MOVING indicates rapid change. OFFSET indicates persistent change, including possible drift. QUIET is near baseline. The scores do not identify an object or hand. CSV exports per-frame statistics. Frame time comes from the sampling clock.

**Bench limitation.** Two prior 1 cm hand trials showed no sustained change in this low band. The separate RF results require further analysis. This viewer uses the existing 19.53–175.78 kHz stream only. For the separate opt-in RF mode see [Phase 3D](RESONANCE.md).

### Experimental gap calibration

Keep the target, orientation, drive, coil and cable placement fixed. Measure the gap from the coil plane. At each known gap wait for at least ten stable OFFSET frames, select a frame, choose Calibrate and add the reference. Save the JSON profile and load it before adding a point from the next run. Simulation profiles are rejected for board data. The software cannot verify target identity or setup.

Use at least three distinct gaps. Each frame uses the proxy `hypot(Δ magnitude, median(abs(H_air)) × Δ phase in radians)`. Take the median of ten frames with a full range below 12% of the median. The spread is half the range. Interpolation requires decreasing, non-overlapping response intervals and a stable reading inside the recorded range. A dash means no estimate. Check a separate known gap before using this experimentally. This does not measure propagation time.

## Thai

กด **EN** หรือ **TH** เพื่อเปลี่ยนภาษาโดยคงเฟรมและจุดสอบเทียบเดิมไว้ เลือกภาษาเริ่มต้นด้วย `--lang` หากไม่ระบุ โปรแกรมใช้ค่าที่เบราว์เซอร์จำไว้เมื่อทำได้ แล้วจึงใช้ภาษาของเบราว์เซอร์ เซิร์ฟเวอร์เลือกพอร์ตใหม่ทุกรอบ จึงควรใส่ `--lang th` เมื่อต้องการเริ่มภาษาไทยทุกครั้ง

- เดโมวนซ้ำ คลิกประวัติที่ 2.45, 3.52 และ 5.20 วินาที เพื่อดู MOVING, OFFSET และ QUIET ระยะในเดโมเป็นตัวอย่างสมมติ
- โหมดสตรีมจำลองส่งข้อมูลผ่านหน้าเว็บเดียวกับโหมดจริง หากหน้าเว็บไม่เปิดให้ใช้ URL ที่ Terminal แสดงบนเครื่องที่รันโปรแกรม ใช้ `--no-open` เมื่อต้องการเปิดหน้าเอง
- OUT1 เป็นคำสั่งส่งก่อน DAC ส่วน IN2 วัดที่จุด Y และ IN1 รับสัญญาณรวมจากขดลวด รวมการคัปปลิงตรงและสัญญาณรบกวน แสดง ADC ทั้งสองช่องจากช่วงที่ 17 ใน 32 ของเฟรมเดียวกัน ช่วงละ 512 ตัวอย่าง คำสั่งส่งเป็นแม่แบบที่อาจเริ่มคนละเวลากับ ADC แต่ละช่องแยกสเกล สเปกตรัมใช้หน้าต่าง Hann และ dB เทียบค่าสูงสุดรายช่อง
- ตัวตรวจจับ Phase 3B ใช้เฟรมเต็ม ช่วง AIR CAL ให้เว้นเหนือขดลวดว่าง 45 เฟรมแรก ประมาณ 1.51 วินาที MOVING คือสัญญาณเปลี่ยนเร็ว OFFSET คือสัญญาณเปลี่ยนค้างซึ่งอาจเกิดจาก drift ส่วน QUIET คือใกล้ค่าพื้นฐาน สถานะเหล่านี้ไม่ยืนยันชนิดวัตถุหรือมือ ส่งออกสถิติรายเฟรมด้วย CSV เวลาอิงนาฬิกาตัวอย่าง

**ข้อจำกัดจากผลทดลอง** ที่ระยะ 1 ซม. ย่านต่ำยังแยกมือจากพื้นหลังไม่ได้ชัดทั้งสองรอบ ผลย่าน RF ต้องวิเคราะห์เพิ่ม GUI นี้ใช้ย่านเดิม 19.53–175.78 kHz เท่านั้น สำหรับโหมด RF แยกดู [Phase 3D](RESONANCE.md)

### สอบเทียบระยะเชิงทดลอง

คงวัตถุ ท่าทาง ระดับส่ง ตำแหน่งขดลวดและสายไว้เหมือนเดิม วัดจากระนาบขดลวด รอ OFFSET นิ่งอย่างน้อย 10 เฟรม เลือกเฟรม กดสอบเทียบ ใส่ระยะ แล้วบันทึกจุด เก็บโปรไฟล์ JSON และโหลดโปรไฟล์ล่าสุดก่อนเพิ่มจุดจากรอบถัดไป โปรแกรมแยกโปรไฟล์จำลองกับบอร์ดจริง แต่ไม่ทราบว่าผู้ทดลองใช้วัตถุและการจัดวางเดิมหรือไม่

ใช้จุดอ้างอิงอย่างน้อย 3 ระยะที่สัญญาณแยกได้จริง ระบบรวมการเปลี่ยนแปลงขนาดและเฟสตามสูตรด้านบน คำนวณมัธยฐาน 10 เฟรมที่พิสัยต่ำกว่า 12% ของมัธยฐาน ใช้ครึ่งพิสัยเป็นค่าการกระจาย ประมาณเชิงเส้นเฉพาะในช่วงที่การตอบสนองลดลงตามระยะและช่วงการกระจายไม่ทับกัน เครื่องหมาย — คือยังประมาณไม่ได้ ตรวจซ้ำกับระยะที่ไม่ได้ใช้สอบเทียบก่อนนำไปใช้ วิธีนี้ไม่วัดเวลาบินของคลื่น

## Board A / ใช้งานบอร์ดจริง

**This command can activate OUT1.** Follow [Phase 3B](NEMS-LIVE.md) for Board A setup, approval and preflight. Confirm input ranges, loading and existing wiring. OUT1 → Y → TX and IN2, IN1 ← Donut, OUT2 disconnected. Stop other board users first. Only the host terminal accepts `START` for one finite burst. The 0.05 V example is an approval ceiling, not a measurement.

**คำสั่งนี้เปิด OUT1 จริงได้** ตรวจ board_a.env สิทธิ์ใช้งาน โหลด ช่วงอินพุต และสายเดิมตามคู่มือ Phase 3B ก่อน หยุดโปรแกรมอื่นที่ใช้บอร์ด ยืนยันค่าเพดานแรงดันที่อนุมัติ แล้วพิมพ์ `START` ใน Terminal เมื่อต้องการเริ่มหนึ่งรอบ

```sh
python3 -m tools.prism_scope --live --lang th --allow-board-code --coil-wiring --enable-stream --vmax 0.05 --frames 180
```

**Freeze and closing the viewer affect the display only.** The run captures 100–210 frames, typically 180 frames in 6.04 s after board checks and rest time. Display latency depends on SSH and browser load. Check shutdown in the terminal. Ctrl+C may not immediately stop a disconnected board. Verify OUT1 before continuing on any shutdown uncertainty.

**หยุดภาพหรือปิดเว็บจะไม่ตัดสัญญาณส่ง** รับข้อมูลรอบละ 100–210 เฟรม ค่าเริ่มต้น 180 เฟรมใช้เวลารับประมาณ 6.04 วินาที หลังช่วงตรวจบอร์ดและพัก ความหน่วงขึ้นกับ SSH และเบราว์เซอร์ ตรวจการปิดเอาต์พุตจาก Terminal หากเครือข่ายหลุด Ctrl+C อาจไม่ตัดสัญญาณทันที ตรวจว่า OUT1 ปิดก่อนทำรอบต่อไปเมื่อไม่มั่นใจ

Successful streams save `stream.npz` and `scope.html` under `runs/scope-*/`. Board runs also save `capture.json`. เปิดไฟล์ scope.html จากโฟลเดอร์ผลลัพธ์เพื่อดูย้อนหลัง ไฟล์ใน tools เป็นแม่แบบเท่านั้น

## Checks / ทดสอบโดยไม่ใช้บอร์ด

```sh
python3 -m unittest tests.test_prism_scope tests.test_nems_live -v
node tests/scope_ui.cjs
```

The optional Node 18+ test uses a mock DOM and canvas. Verify the layout in your browser and the response on real hardware separately. การทดสอบนี้ใช้ข้อมูลจำลอง ยังต้องตรวจบนเบราว์เซอร์และบอร์ดจริง
