# PRISM-R · Red Pitaya

[PRISM Research · ทิศทางงานวิจัย](docs/PRISM-RESEARCH.md) · PRISM-MIS · PRISM-R · PRISM-ESM (AURA)

## Phase 3E · RF hand gap calibration · EN / TH

[Calibration guide / วิธีสอบเทียบระยะ](docs/RF-DISTANCE.md) · Use resonance shift and amplitude drop at 1, 2, 3, 5 and 10 cm. เปิดเดโมออฟไลน์แล้วเลือกปุ่ม 4 สีส้มเพื่อดูตัวอย่างทดสอบนอกชุดสอบเทียบ

```sh
python3 -m tools.prism_scope --distance-demo --lang th
```

The RF viewer accepts saved five-point profiles in live and replay modes. No board is used in the demo. ระยะจริงต้องเก็บจุดอ้างอิงให้ครบ ยังไม่ได้ยืนยันความแม่นยำกับมือจริง

## Phase 3D · RF resonance tracking · EN / TH

[RF guide / คู่มือ RF](docs/RESONANCE.md) · Compare the 15–30 MHz peak with the air baseline and monitor attenuation around 22–25.5 MHz. ทดลองดูกราฟและตรวจการเปลี่ยนแปลงที่อาจเกิดจากมือด้วยสตรีมจำลอง กด Enter ใน Terminal

```sh
python3 -m tools.prism_scope --rf --stream-demo --lang th
```

The demo does not transmit. Real RF requires a separate live command and terminal confirmation. Measured on Board A on 2026-12-19: `--rf --live` (`rf_track`) 7.98 frames/s, but its tracker marked hand frames LOW QUALITY; `--board-frames --band rf` (agent mode `track`) 7.98 frames/s and showed the hand. วัดบนบอร์ดจริงแล้วทั้งสองทาง ได้ราว 8 เฟรม/วินาที

## Phase 3C · PRISM–R Coil Scope · EN / TH

[GUI guide / คู่มือใช้งาน](docs/PRISM-SCOPE.md) · View the TX command, IN2 reference, IN1 response and Phase 3B detection history. Switch languages in the viewer. เริ่มสตรีมจำลองโดยไม่ใช้บอร์ดด้วยคำสั่งด้านล่าง แล้วกด Enter ใน Terminal

```sh
python3 -m tools.prism_scope --stream-demo --lang th
```

On Board A the viewer runs frame by frame through the `board frame` session (`--board-frames --band low|rf`, frames looped on the board, 7.98 frames/s measured on Board A, low band or RF). The DMA stream (about 30 frames/s, low band) ran on Board A once, without a hand. บนบอร์ด A ใช้ทางวัดทีละเฟรมเป็นหลัก ส่วน DMA ย่านต่ำรันบนบอร์ดแล้วหนึ่งรอบ Gap calibration is experimental. [ผลทดลองเดิม](docs/NEMS.md) ยังแยกมือที่ 1 ซม. ในย่านต่ำไม่ได้ชัดเจน โหมดนี้ไม่เปิด RF

## Phase 3B · Live near-field motion

[คู่มือ Phase 3B และกราฟตัวอย่าง](docs/NEMS-LIVE.md) · รันเดโมด้วย `python3 -m tools.nems_live --demo` แสดงสถานะใน Terminal และบันทึกข้อมูลสำหรับ replay โหมดบอร์ดใช้ AXI DMA สองช่องกับสาย PRISM เดิม เป็นรอบจำกัดเวลาที่อัตราตามนาฬิกา 29.8 เฟรม/วินาที ผ่านการทดสอบจำลอง และรันบนบอร์ด A ครั้งแรกวันที่ 2026-12-19 ได้ 180 เฟรมใน 6.05 วินาที (ไม่มีมือ)

## Phase 3A · Near-field sensing

[คู่มือและกราฟตัวอย่าง](docs/NEMS.md) · ทดลองด้วย `python3 -m tools.nems --demo` หรือวิเคราะห์ไฟล์ขดลวด PRISM สามช่วงด้วย `--runs AIR_BEFORE TEST AIR_AFTER` ใช้ IN1 เป็น RX และ IN2 เป็น reference ทำงานออฟไลน์ทั้งหมด ยังไม่มีการยืนยันผลกับมือจริง

## Phase 2 · Radar simulation and board tests

ผลจำลองด้านล่างแยกจากการทดลองบนบอร์ดจริง ตาม [บันทึกการทดลอง](SESSION_LOG.md) มีการเก็บเฟรมด้วยชุดขดลวดทั้งสองย่านแล้ว ยังไม่พบเพดานและ wired HIL ยัง BLOCKED ข้อมูลดิบจากบอร์ดเก็บไว้ในเครื่องผู้ทดลอง

เปิด [แดชบอร์ดที่บันทึกไว้](PRISM-R.html) ในเบราว์เซอร์ เลือกระยะ 2.00, 2.25, 2.50 เมตร, background gain +1% หรือ mock แล้วกด Raw / Background subtracted เพื่อเทียบแผนที่และเลื่อนเมาส์อ่านค่า ดู [กราฟ PNG](PRISM-R.png), [ผลทดสอบ](test-results.txt) และ [รายการตรวจสาย](WIRING.md) ได้โดยตรง

## ผลจำลอง

รันต้นฉบับใน `reference/rp_phase2.py` ก่อนพัฒนา เทียบ JSON แล้วตรงกันทุกค่า อาร์เรย์ ADC ทั้งสามชุดตรงกันทุก sample ความต่างสูงสุดของ template เป็น 2.22 × 10⁻¹⁶ จากเลขทศนิยมแบบ floating point

| ระยะที่ใส่ (m) | พีกที่ 0 Hz หลังลบ leakage (m) | ผลต่าง (m) |
|---:|---:|---:|
| 2.00 | 2.1079 | +0.1079 |
| 2.25 | 2.3421 | +0.0921 |
| 2.50 | 2.5763 | +0.0763 |

- พบ A ที่ 18.7370 m, +59.6046 Hz และ B ที่ 29.9792 m, −89.4070 Hz ทั้งก่อนและหลังลบ ทั้งคู่ตั้งไว้ตรง bin พอดี มีการทดสอบเป้าหมายเดี่ยวที่ไม่ตรง bin เพิ่มด้วย
- ช่วง −2 ถึง 6 m ของข้อมูลดิบมีพีก 0 Hz เพียงพีกเดียวที่ −0.2342 m ค่าเป็น signed delay offset จากการซ้อนกัน ในกรณี 2.50 m พบ local maximum อีกจุดที่ 7.729 m, −24.27 dB ซึ่งไม่ตรงกับเป้าหมายที่ใส่ จึงไม่ถือเป็นวัตถุเพิ่ม
- เพิ่ม gain เฉพาะ IN2 ของ background 1% ทำให้พีกกรณี 2.25 m ขยับจาก 2.3421 เป็น 2.1079 m หากจำลองเฉพาะ leakage และปิด noise จะเหลือประมาณ −40 dB การบันทึก background ที่มีเพดานอยู่ด้วยจะลบสัญญาณเพดานออกด้วย
- ผลนี้แสดงการตรวจพีกจากข้อมูลสังเคราะห์ที่ทราบ background แยกต่างหาก ระยะละเอียดระดับเซนติเมตรและความเร็วจริงยังสรุปไม่ได้
- รอบ 2.25 m ใช้เวลาประมวลผลบนเครื่องนี้ประมาณ 86 ms ต่อเฟรม มากกว่าช่วงข้อมูล 33.55 ms ตัวเลขนี้รวมการทำแผนที่แบบเติมศูนย์และค้นหาพีก ไม่รวมการวาดกราฟหรือรับข้อมูลจริง ยังไม่ยืนยัน real-time streaming หรืออัตรา sample loss ค่าที่ไม่มีตัวนับจะแสดง not reported ค่า 0 ใน mock มาจากแบบจำลอง

## รันในโฟลเดอร์นี้

ใช้ Python 3.11+ พร้อม NumPy, SciPy และ Matplotlib ชุดที่ทดสอบใช้ Python 3.14.4, NumPy 2.3.3, SciPy 1.17.1, Matplotlib 3.10.9 หากต้องเตรียม environment ใหม่ให้ใช้

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
source .venv/bin/activate
```

```sh
python3 -m radar_phase2 simulate --scene scene.json
python3 -m radar_phase2 simulate --ceiling 2.5 --drift 0.01
python3 -m radar_phase2 replay reference/results/synthetic_frame.npz
python3 -m radar_phase2 dashboard
python3 -m radar_phase2 dashboard --replay reference/results/synthetic_frame.npz
python3 -m radar_phase2 preflight
python3 -m radar_phase2 hil --mock
python3 -m unittest discover -v
python3 verify_phase2.py
```

- `python3 -m radar_phase2` ใช้ simulate โดยปริยาย แต่ละคำสั่งที่สร้างผลจะพิมพ์ชื่อโฟลเดอร์ใหม่ใต้ `runs/` ใช้ `--out` เพื่อเลือกโฟลเดอร์แม่
- `dashboard` ให้เปิด http://127.0.0.1:8765/ บนเครื่องเดียวกัน หยุดด้วย Ctrl+C ก่อนรันคำสั่งถัดไป ปรับค่าแล้วกด Run simulation เพื่อคำนวณในหน่วยความจำ รุ่น `--replay` แสดงข้อมูลที่บันทึกไว้เท่านั้น ไม่มีปุ่มสั่งบอร์ด
- สภาพแวดล้อมที่ใช้พัฒนาจำกัดการ bind พอร์ต จึงตรวจ HTTP handler ด้วย GET และ POST ในหน่วยความจำ รวมทั้งเปิดเนื้อหา HTML ในเบราว์เซอร์เพื่อตรวจการแสดงผลและการโต้ตอบ ยังไม่ได้ทดสอบการเชื่อมต่อ HTTP ผ่านพอร์ตจริง ไฟล์ PRISM-R.html เปิดได้โดยไม่ใช้พอร์ต
- ใน [scene.json](scene.json) ตั้งระยะเป้าหมาย 0–150 m, Doppler −460 ถึง +460 Hz และ amplitude สัมพัทธ์ของเป้าหมายเพิ่มได้ 0–8 ตัว ใช้ `targets: []` ในรูป JSON เพื่อตัดเป้าหมายเพิ่ม ตั้ง ceiling_amp หรือ leakage เป็น 0 เพื่อปิดแต่ละสัญญาณ ค่า noise เป็นส่วนเบี่ยงเบนมาตรฐานในหน่วย normalized ADC ส่วน drift เป็นสัดส่วน gain ของ background ระบบปฏิเสธ clipping โดยไม่ปรับ gain ให้อัตโนมัติ คำสั่ง simulate รองรับ `--ceiling`, `--ceiling-amp`, `--leakage`, `--noise`, `--drift` และ `--scene`
- `preflight` ตรวจข้อกำหนดออฟไลน์และคืน exit code 2 / BLOCKED ตามที่ตั้งใจ `hil` ที่ไม่มี `--mock` หรือ `--board` ยังถูกปฏิเสธเสมอ ส่วน `hil --board` ต้องมีประตูอนุญาตครบตามหัวข้อด้านล่าง ไม่มีการเปลี่ยนไปใช้ simulator อัตโนมัติ `hil --mock` ใช้เฉพาะ transport จำลอง ทดสอบ gain และ delay ของตัวเอง ไม่ใช้ค่า noise, drift และ seed ของ software simulation
- `verify_phase2.py` สร้างชุดผลใหม่เสมอ รวม baseline, ทั้งสามระยะ, mismatch, mock, replay สองรูปแบบ, verification.json และ PRISM-R.html การค้นหาผลใช้ชื่อโฟลเดอร์ที่สคริปต์พิมพ์เมื่อจบ

## Transport ของ Board A

ทุกคำสั่งในหัวข้อนี้ติดต่อบอร์ดจริง ต้องได้รับอนุญาตจากเจ้าของใน session นั้น และใช้ได้เมื่อ session PRISM ไม่ใช้บอร์ด A อยู่ ลำดับขั้นและประตูอนุญาตอยู่ใน [HIL_NEXT_STEPS.md](HIL_NEXT_STEPS.md)

```sh
cp board_a.env.example board_a.env   # ครั้งแรก: กรอก IP, hostname, MAC, known_hosts ของบอร์ด (ไฟล์นี้ไม่ขึ้น git)
set -a; source board_a.env; set +a
ASK=$BOARD_A_ASKPASS   # SSH_ASKPASS ที่เจ้าของอนุมัติ ใช้เมื่อเจ้าของอนุญาตเท่านั้น
tools/board-smoke.command --vmax 0.05 --repeat 3 [--rf] [--dry-run]   # ทั้งชุด check→dry→frame(→rf) แล้วเทียบกับค่าที่วัดได้ ต้องได้อนุญาต
python3 -m radar_phase2 board check --allow-board-code --askpass $ASK
python3 -m radar_phase2 board dry --allow-board-code --askpass $ASK
python3 -m radar_phase2 board frame --allow-board-code --coil-wiring --vmax 0.05 --askpass $ASK   # ส่งจริง ต้องได้อนุญาต
python3 -m radar_phase2 board frame --allow-board-code --coil-wiring --vmax 0.05 --repeat 20 --askpass $ASK
python3 -m radar_phase2 board frame --allow-board-code --coil-wiring --vmax 0.05 --rf --repeat 20 --askpass $ASK   # 5–45 MHz จริง แพร่คลื่น ต้องได้อนุญาตจากเจ้าของ
python3 tools/plot_coil_frame.py runs/<โฟลเดอร์ board-frame>   # กราฟวัดจริงเทียบจำลอง
python3 tools/subsample_model.py runs/<โฟลเดอร์ board-frame>   # fit เวลาย่อย sample ต่อเฟรม
python3 tools/range_from_coil_frames.py runs/<โฟลเดอร์ board-frame>   # ผ่าน pipeline ระยะ (ไม่ใช่การวัดเพดาน)
python3 -m radar_phase2 hil --board --enable-hil --confirm-wiring --allow-board-code --vmax 0.05 --askpass $ASK
```

- ทุกคำสั่งถือ `~/Projects/.rp-board-lock` ก่อน แล้วรัน `Check-Board-A.command` (ping + MAC) ถ้าไม่ผ่านจะหยุดก่อน ssh จากนั้น ssh ด้วย `StrictHostKeyChecking=yes` กับ `known_hosts ของบอร์ด` ส่ง `board_agent.py` ทาง stdin ให้บอร์ดรันจากหน่วยความจำภายใต้ `timeout -s KILL 30` ไม่มีไฟล์เหลือบนบอร์ด และบันทึก sha256 ของโปรแกรมที่ส่งไว้ในผล
- `board frame` ใช้กับสายชุดขดลวด PRISM แบบรอบ C/D (OUT1 → Y → ขดลวดส่ง + IN2, IN1 = Donut, OUT2 ไม่ได้ต่อ) ต้องมี `--coil-wiring` และ `--vmax` รัน check ก่อน แล้วส่ง chirp แบบยืดเวลาหนึ่งเฟรมจำกัดทาง OUT1 อย่างเดียว ที่ครึ่งหนึ่งของ vmax เพราะ Board A อ่าน load mode ไม่ได้ (DAC อาจเป็นสองเท่า) เก็บ post window 16,384 samples แล้วสั่ง off และอ่านกลับเสมอ ผลตัดสินจาก IN2 ที่เป็น reference ส่วน IN1 บันทึกไว้อย่างเดียว ไม่ใช่ผล HIL แบบ loopback ผลอยู่ที่ `status.json` และ `coil_frame.npz` ส่วน `tools/plot_coil_frame.py` วาดกราฟเทียบกับ waveform จำลองและบอร์ดจำลอง
- `board check` ตรวจตัวตน (hostname + eth0 MAC ตามที่ระบุใน board_a.env) และโปรแกรมอื่นที่อาจถือบอร์ด (SCPI, systemd jobs, สคริปต์ PRISM, Jupyter kernel, port 5000) แล้วตรวจเฉพาะชื่อฟังก์ชัน rp ที่ต้องใช้ ไม่เรียก `rp_Init` ไม่แตะ generator หรือ acquisition
- `board dry` เรียก `rp_Init` (ซึ่งรีเซ็ต generator และ acquisition) ตั้ง ARB ทั้งสองช่องเป็น BURST หนึ่ง period, repetitions 1, init และ last value 0, offset 0 แล้วอ่านกลับ ตั้ง AXI ที่ decimation 256 ให้ trigger จาก AWG แล้วอ่านกลับ เอาต์พุตปิดตลอดและไม่ trigger generator
- `hil --board` ต้องมี `--enable-hil`, `--confirm-wiring`, `--allow-board-code` และ `--vmax` ไม่เกิน 0.05 V ครบก่อนติดต่อบอร์ด รัน check ก่อน แล้ว calibration, background และ full หนึ่งเฟรมต่อครั้ง ต่อด้วยขั้น off ที่อ่านกลับอีกครั้ง แต่ละเฟรมเปิดเอาต์พุตเฉพาะหลังอ่านค่ากลับถูกต้องแล้ว สั่ง trigger ทั้งสองช่องพร้อมกันครั้งเดียว FPGA หยุด burst เองหลัง 33.55 ms แล้วปิดเอาต์พุตและอ่านกลับใน finally บอร์ดมี deadline 5 วินาทีและ hardware watchdog 30 วินาที
- ฝั่ง Mac ตัดสิน attestation จาก record ที่วัดได้เท่านั้น: onset ต้องอยู่ที่ trigger pointer ภายใน 1 sample (บนบอร์ดจริงเกณฑ์นี้ไม่ผ่าน ดู HIL_NEXT_STEPS ข้อ 0), guard 256 samples ก่อนเฟรมต้องเงียบ (≤ 5% ของ std ในเฟรม) และหลังเฟรมต้องเงียบด้วย ซึ่งยืนยันว่า burst จบจริง, trigger pointer สองช่องต้องเท่ากัน, จำนวน sample หลัง trigger ต้องตรง, code ต้องไม่ถึง 8100 ค่าแรงดันใช้สเกล LV nominal 1 V ต่อ 8192 code ยังไม่ calibrate
- ก่อนเรียก `rp` โปรแกรมบนบอร์ดตรวจว่าไม่มีผู้ใช้อื่น: unit `redpitaya_scpi`, `prism-onboard`, `mis-t3`, systemd jobs ที่ค้าง, สคริปต์ PRISM ทุกตัวในรายการ OTHER_RP รวมรูปแบบ `-m`, `v1_run.sh`/`mis_run.sh` และสคริปต์ `v1_*`/`mis_*` ใดๆ, Jupyter kernel, `/run/prism-onboard.lock`, port 1001/1002/5000 และต้องเห็น `/sys/class/fpga_manager/fpga0/state` เป็น `operating` จากนั้นถือ flock ทั้ง `/run/prism-r.lock` และ `/run/prism-v1.lock` ของ PRISM
- ตั้ง load mode เป็น Hi-Z และอ่านกลับถ้า API มี ถ้าไม่มีจะบันทึกว่า `unavailable` ไม่เดาค่า ถ้าบอร์ดตอบ status 24 (RP_NOTS) จะบันทึกว่า `not supported` โหมด dry ผ่านได้ ส่วนโหมด frame ส่งได้เมื่อ 2 × แอมพลิจูดไม่เกิน vmax ที่อนุญาต เพราะระดับ DAC อาจเป็นสองเท่าของที่ขอ (`board frame` จึงส่งที่ครึ่งหนึ่งของ vmax) Board A บน OS 3.00-57 ตอบแบบนี้ทั้ง set และ get (dry 2026-12-18 16:53 UTC) รอ 50 ms หลังตั้ง generator ก่อนเปิดเอาต์พุต ซึ่งนานกว่าหนึ่ง period ดังนั้นถ้า burst ถูกยิงเองตอนตั้งค่า ก็จะจบก่อนเปิดเอาต์พุต
- ทุกเฟรมวัด gain IN/OUT จาก record จริง ต้องอยู่ใน 0.3–0.7 ถ้าใช้ Hi-Z และมี 50 Ω ที่อินพุต ค่าที่คาดไว้ราว 0.5 ถ้าไม่มี termination หรือเป็น 50 Ω mode จะได้ราว 1.0 ซึ่งจะหยุดหลังเฟรม calibration และตรวจว่า IN1/IN2 ไม่สลับหรือซ้ำกันเมื่อ template สองช่องต่างกัน เฟรม calibration เก็บต่อหลังเฟรมอีก 16,384 samples เพื่อพิสูจน์ว่าเอาต์พุตกลับเป็นศูนย์และเงียบอยู่
- ขั้นปิดเอาต์พุต: block SIGALRM/TERM/INT/HUP ระหว่างปิด สั่ง disable ทั้งสองช่องแล้วอ่านกลับ สั่ง reset แล้ว disable และอ่านกลับอีกครั้ง นับว่ายืนยันได้เมื่อการอ่านครั้งสุดท้ายปิดทั้งคู่ ถ้าการอ่านครั้งแรกยังเปิดอยู่จะเก็บเป็น warning ฝั่ง Mac จะลองขั้น off ซ้ำได้นานถึง 40 วินาทีถ้า lock บนบอร์ดยังถูกโปรแกรมรอบก่อนถือ บอร์ดรัน `python3 -I` และ bootstrap ตรวจ sha256 ของโปรแกรมก่อนรัน ถ้าไม่ตรงจะออกด้วย exit 7
- `--vmax` ที่ต่ำกว่า 0.05 V ใช้แรงดันนั้นจริง ค่า `dropped_samples` ของ transport หมายถึงจำนวน sample ที่เขียนหลัง trigger ลบด้วยจำนวนที่ตั้งไว้
- ถ้าบอร์ดขาดฟังก์ชันใด คำสั่งจะหยุดพร้อมบอกชื่อที่ขาด บน OS 3.00-57 `board check` พบชื่อครบ และเฟรมจริงใช้ `rp_GenTriggerOnlyBoth`, `rp_AcqAxiGetWritePointerAtTrig` และ `rp_AcqAxiGetBufferFillState` แล้ว

## วิธีคำนวณและรูปแบบข้อมูล

- 125 MHz / 256 = 488,281.25 Sa/s, 32 × 512 = 16,384 จุดต่อช่อง, T = 512 / fs, 1 เฟรม = 33.554432 ms แปลง chirp เสมือน 5–45 MHz เป็น 19,531.25–175,781.25 Hz ด้วย time scaling ×256
- คำนวณ `t = (n/fs − 256·2R/c) mod T` ก่อน sample แล้วคูณ chirp เชิงซ้อนด้วย `exp(j2π fD mT)` ทีละ chirp ใช้ส่วนจริงและหารทั้งสองช่องด้วย 1.3 เท่ากันทุกเฟรม noise เป็น Gaussian ด้วย seed 20261218 แล้วปัดที่ 8191 counts ต่อ full scale
- หา analytic signal ด้วย Hilbert ตาม fast time คำนวณ `z = conj(IN1) × IN2` แยกแต่ละ capture แล้วลบ `z_full − z_leak` ก่อนแปลงเป็น dB เก็บ DC ไว้ครบ ใช้ periodic Hann สองแกน, IFFT ระยะ, FFT Doppler และ fftshift ทั้งสองแกน สเปกตรัม beat แสดง RMS จาก fast-time FFT ของแต่ละ chirp โดย delay บวกให้ beat ลบ
- ระยะ nominal `c/(2·40 MHz) = 3.747405725 m` และ Doppler bin `1/(32T) = 29.8023224 Hz` หน้าต่าง Hann ขยาย main lobe เป็นประมาณ 4 bins ระหว่างศูนย์แรกทั้งสองด้าน เทียบกับ 2 bins ของ rectangular window การเติมศูนย์ 16× และ 4× ทำให้กริดถี่ขึ้นเป็น 0.2342 m และ 7.4506 Hz โดยความละเอียดทางฟิสิกส์คงเดิม
- ตรวจ local maxima 3×3 ทั่วแผนที่ 128 × 8192 แบบขอบวนก่อนตัดภาพ ตั้งเกณฑ์ amplitude สูงสุดระหว่าง −28 dB จากพีกของแผนที่นั้น, 8 เท่าของ median และ 10⁻¹⁰ เก็บไม่เกิน 32 จุด เกณฑ์นี้เป็น heuristic ซึ่งอาจพลาดสัญญาณอ่อนหรือพบ sidelobe หลังตรวจจึงจับคู่กับ truth แบบหนึ่งต่อหนึ่งภายในครึ่ง nominal bin ทั้งสองแกน ค่าที่ไม่พบเป็น null ทุกภาพใช้ dB เทียบกับพีกดิบของเฟรมเดียวกัน
- `frame.npz` เก็บ in1, in2, background_in1, background เป็น float รูป (32, 512) ที่จัดแนวแล้ว พร้อม template out1, out2, leak_only และ metadata JSON ใน mock ยังมี raw_*_v ก่อนแก้ gain และ delay ห้ามใช้ข้อมูล PRISM 4096 จุดแทนเฟรมนี้ การ replay ไฟล์เริ่มต้นใช้ IN1 ร่วมเพราะไม่มี background_in1 และไม่เดา truth ที่ไม่มีในไฟล์
- แต่ละรอบที่สำเร็จมี config.json, summary.json (truth, peaks และ errors), status.json, frame.npz, Range-Doppler.png และ dashboard.html คำสั่งที่ถูกบล็อกเก็บเฉพาะสถานะ แบบจำลองยังไม่รวม DAC hold, analog response, filter ของ decimation หรือการแพร่คลื่นจริง

## ส่วนที่ตรวจจาก PRISM เดิมแบบอ่านอย่างเดียว

อ้างอิงใต้ `../PRISM-work/PRISM/` แยกจาก PRISM-R โดยสมบูรณ์

| โค้ดเดิม | สิ่งที่นำมาใช้ตัดสินใจ |
|---|---|
| `captures/onboard/mis_stream.py:116–149`, `v1_capture.py:452–530` | พบ rp API, ARB OUT1 แบบ continuous, AXI DMA สองช่อง, การตรวจ write pointer และ RawNP ที่ index เดียวกัน ใช้แนวคิดตรวจจำนวน sample และความต่อเนื่อง การเริ่ม OUT1 เดิมไม่ยืนยันจุดเริ่มเฟรมร่วมของสอง DAC และ ADC |
| `captures/onboard/v1_capture.py:108–125,155–206` | มี decimation 256, guard 64 samples และการตรวจ lag เก็บไว้เป็นแนวทาง ไม่คัดลอกค่า calibration และระดับแรงดันจากชุด coil |
| `captures/onboard/mis_dsp.py:34–60`, `prism/chirp.py` | ระบบ MIS สนใจอัตราส่วนเชิงซ้อนและเลือกย่าน FFT ส่วน Phase 2 ต้องคง 0 Hz และเครื่องหมาย Doppler |
| `prism/fd_inversion.py:171`, `captures/onboard/mis_view.py`, `prism/scan_dashboard.py` | เทียบ background ที่ตรงกัน ตรวจ drift แยกข้อมูล replay และแสดงเวลาประมวลผล |
| `prism/acquisition.py:23`, `prism/hardware_session.py:17` | schema เดิมมีข้อจำกัดขนาดและการอนุญาต live จึงแยก schema และ backend ใหม่ |
| `captures/toykan/chirp.py:20`, `captures/onboard/STANDALONE_DESIGN.md` | เอกสารเก่าเอ่ยถึง OS 2.00-37 และ Python rp ยังไม่ได้ยืนยัน OS หรือ API ที่ติดตั้งในปัจจุบัน และมีประวัติความเสี่ยงเมื่อเครือข่ายหลุด |

ไม่มีการย้ายข้อมูลวัดจริงมาในชุดส่งมอบ ไม่มีการปรับ firmware หรือ deploy การทดลอง near-field ด้วย coil เดิมอยู่นอกขอบเขต Phase 2
