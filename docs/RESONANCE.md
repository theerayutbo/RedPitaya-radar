# Phase 3D · RF resonance tracking · EN / TH

[English](#english) · [ภาษาไทย](#thai) · [Phase 3C](PRISM-SCOPE.md) · [Previous measurements](NEMS.md)

## Demo / ทดลองโดยไม่ใช้บอร์ด

Use the existing Phase 3C Python environment from the repo root. ใช้ Python ที่ติดตั้ง requirements.txt ของ repo แล้ว เลือก EN หรือ TH ในหน้าจอได้ทุกเวลา

```sh
python3 -m tools.prism_scope --rf --demo --lang th
python3 -m tools.prism_scope --rf --stream-demo --lang en
```

Run one command at a time. For the paced demo press Enter in the terminal. Neither command contacts the board. รันทีละคำสั่ง โหมดสตรีมจำลองรอกด Enter ที่ Terminal ทั้งสองคำสั่งไม่ส่งคลื่น

## English

Select `--rf` to switch the existing scope to the experimental RF tracker. The default remains the low band. The demo synthesises a resonator, detuning, gain drift and noise. At frame 33 compare the green response with the blue air trace. Check the peak shift and amber-band drop together. A similar signature can come from metal, nearby people, cable movement or changing loading. For experimental hand gap estimates see [Phase 3E](RF-DISTANCE.md). The detector cannot identify objects.

### Live design

- Same PRISM cable arrangement. OUT1 → Y → TX and IN2. IN1 ← Donut. OUT2 disconnected.
- A single SSH session, lock, identity check and board-side deadline. A separate finite RF job uses decimation 1, a 5–45 MHz chirp and 125 MSa/s AXI DMA. The original decimation-256 stream remains low-band only.
- Each snapshot has 16,384 samples per channel (32 chirps, about 131 µs of excitation) followed by a full post window. The board disables OUT1 and checks both outputs before sending each frame. It rejects a mismatched trigger, incorrect DMA length, clipping, weak reference or non-quiet IN2 tail. Hardware burst count and repetitions must both read back as one. The entire job has a 10 s software deadline.
- Nominal maximum 8 updates/s, 24–56 snapshots, default 56. A continuous 56-frame capture at this sample rate would span only 7.34 ms. Here there are gaps between captures. Timestamps are board monotonic times just before triggering, relative to the first shot. Playback follows these timestamps. The history plots use equal frame spacing with timestamp labels. SSH, DMA setup and browser load affect delivered cadence.
- Start with a clear coil, stay still until calibration ends, approach without touching, hold, then withdraw. Repeat an empty control with the same posture. Compare timing, signal quality and false alerts over independent trials. The two earlier 1 cm measurements motivated the thresholds. They are not independent validation.

### Detector

The 30 interior chirps estimate H from the RX/reference cross spectrum. Inspect 15–30 MHz. Reference power, residual error and local peak support guard against unreliable estimates. Low RX coherence alone cannot erase a deep attenuation. A three-bin median and five-bin coherence-weighted smoother precede quadratic peak interpolation. FFT spacing is about 244 kHz. Display precision does not establish frequency accuracy.

The tracker starts with 12 consecutive valid air frames. It rejects unstable air if the peak spans over 0.8 MHz or relative band amplitude spans over 25 percentage points. It compares current and baseline peak frequencies and computes the median fractional drop across usable bins at 22–25.5 MHz. Two consecutive frames with a downward shift ≥1 MHz and a drop ≥35% produce a possible-hand indication. Three misses clear the hold. A quality failure immediately suppresses the decision.

The background freezes on candidates, holds, poor quality or large drift. After three quiet frames the update uses 12% of a residual capped at ±12% per bin. Normal quiet limits are ±0.45 MHz and ±15%. After a confirmed event a return within ±0.55 MHz and ±25% can settle gradually. For persistent DRIFT, check cables and loading and start a fresh clear-air run. Simultaneous large environmental changes can still imitate a hand.

## Thai

เพิ่ม `--rf` เพื่อเลือกย่าน RF ใน GUI เดิม ค่าเริ่มต้นยังเป็นย่านต่ำ ลองหยุดเดโมที่เฟรม 33 เพื่อเทียบกราฟปัจจุบันสีเขียวกับค่าฐานสีน้ำเงิน อ่านการเลื่อนของยอดความถี่พร้อมกับการลดลงของสัญญาณในแถบสีส้ม 22–25.5 MHz เดโมสร้างสัญญาณจำลองทั้งหมด

คงการต่อ OUT1 ผ่าน Y ไป TX และ IN2 ส่วน IN1 รับจาก Donut และ OUT2 ไม่ได้ต่อ เก็บข้อมูล RF ทีละช่วงด้วย AXI DMA ที่ 125 MSa/s ช่วงละ 16,384 ตัวอย่างต่อช่อง ส่ง chirp 5–45 MHz รวมประมาณ 131 ไมโครวินาทีต่อเฟรม ปิด OUT1 และตรวจทั้งสองเอาต์พุตก่อนส่งเฟรมกลับผ่าน SSH เว้นช่วงให้เก็บจังหวะมือได้ เป้าหมายสูงสุดประมาณ 8 เฟรมต่อวินาที เลือก 24–56 เฟรมต่อรอบ ค่าเริ่มต้น 56 เฟรม เวลาจริงขึ้นกับบอร์ดและเครือข่าย

| สถานะ | วิธีอ่าน |
|---|---|
| AIR CAL | เว้นขดลวดให้ว่างจนระบบได้ 12 เฟรมที่นิ่งต่อเนื่อง |
| QUIET | สัญญาณใกล้ค่าฐาน ปรับฐานทีละน้อยหลังนิ่ง 3 เฟรม |
| CHECKING | พบการเปลี่ยนแปลงครั้งแรก รอเฟรมถัดไป |
| HAND LIKELY | ยอดเลื่อนลงอย่างน้อย 1 MHz และขนาดลดอย่างน้อย 35% สองเฟรมติดกัน |
| HOLD | กำลังตรวจการคืนค่า พักการปรับฐาน |
| DRIFT | สัญญาณต่างจากฐานโดยไม่เข้าเกณฑ์ หากค้างให้ตรวจสายแล้วเริ่มรอบใหม่เมื่อขดลวดว่าง |
| LOW QUALITY | คุณภาพสัญญาณไม่พอตัดสิน ตรวจ IN2 และสัญญาณรบกวน |

ตรวจยอดในย่าน 15–30 MHz ใช้ coherence เป็นน้ำหนักร่วมกับความคลาดเคลื่อนที่เทียบกับระดับสัญญาณเดิม จึงยังใช้ bin ที่ตอบสนองลดลงมากได้เมื่อความคลาดเคลื่อนต่ำ ระหว่างมีเหตุการณ์หรือคุณภาพต่ำระบบพักการปรับฐาน กรณีหลังถอนมือค่าคลาดเล็กน้อย ระบบค่อย ๆ ปรับกลับเมื่อสัญญาณนิ่ง การเลื่อนมากยังต้องตั้งฐานใหม่

ให้ยืนตำแหน่งเดิม ทำรอบว่างเพื่อวัดการแจ้งผิด แล้วทำรอบยื่นมือ ค้าง ถอนมือ เปรียบเทียบหลายครั้งโดยไม่ขยับสายหรือแตะวงจร เกณฑ์ตั้งต้นอิงแนวโน้มจากผลวัดเก่าสองรอบที่ 1 ซม. ต้องทดสอบอิสระก่อนสรุปความแม่นยำ วัตถุอื่นอาจให้ลักษณะคล้ายกัน จึงไม่ยืนยันชนิดวัตถุ ดูการประมาณระยะด้วยโปรไฟล์ใน [Phase 3E](RF-DISTANCE.md)

## Replay / ใช้ข้อมูลที่บันทึกไว้

```sh
python3 -m tools.prism_scope --replay runs/scope-XX/stream.npz --lang th
python3 -m tools.prism_scope --rf-runs runs/AIR_BEFORE runs/HAND runs/AIR_AFTER --lang th
```

Replace paths with actual recordings. The second command accepts three distinct Phase 3A RF folders with matching settings and completed, unclipped, shutdown-confirmed recordings. Only the first group supplies initial air calibration (at least 8 frames). The replay uses frame indices and stage labels because the original records lack inter-frame timing. No board contact. ใช้ชื่อโฟลเดอร์จริงตามลำดับ ก่อนวางมือ ระหว่างวางมือ หลังถอนมือ โหมดนี้แสดงลำดับเฟรม ไม่มีการสร้างเวลาเสมือนเป็นเวลาวัดจริง

CSV exports per-frame peak, air peak, signed shift, drop and median band coherence. Streams save raw pairs in stream.npz and an offline scope.html. Calibration profiles from Phase 3C do not apply. The original three-stage NEMS score remains a separate measurement of change. Its RF bins are now selected from air, with separate reference and error checks during the other stages. An analysis failure preserves the run paths in the round manifest.

## Board A / โหมดส่งคลื่นจริง

**Only use with explicit RF approval and a suitable controlled setup.** Follow [board setup](NEMS-LIVE.md) for board_a.env, input ranges, ownership and wiring. Close other board jobs and check the approved peak. The example is a ceiling, not a measured coil voltage. Only `START RF` in the terminal authorises one run. Freezing or closing the page does not stop the board. Check the terminal for confirmed shutdown. If uncertain, verify both outputs before another run.

**คำสั่งนี้ส่ง RF จริงได้** ตรวจสิทธิ์ส่งคลื่น พื้นที่ทดลอง การตั้งค่าบอร์ด โหลด ช่วงอินพุต สายและเพดานแรงดันที่อนุมัติก่อน พิมพ์ `START RF` ที่ Terminal เมื่อต้องการส่งหนึ่งรอบเท่านั้น ปุ่มหยุดภาพหรือการปิดเว็บไม่ตัดการส่ง ตรวจสถานะปิดเอาต์พุตที่ Terminal ก่อนรอบต่อไปเสมอ

```sh
python3 -m tools.prism_scope --rf --live --lang th --allow-board-code --coil-wiring --enable-stream --vmax 0.05 --frames 56
```

## Offline checks / ตรวจซอฟต์แวร์

```sh
python3 -m unittest tests.test_resonance tests.test_prism_scope tests.test_nems_live -v
node tests/scope_ui.cjs
```

Simulated board and mock UI coverage only. Actual board timing, re-arming, signal quality and hand response still need bench verification. ยังไม่ได้ยืนยันผล Phase 3D บนบอร์ดจริง
