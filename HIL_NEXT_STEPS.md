# PRISM-R · แผนทดสอบบอร์ดจริงขั้นถัดไป (Board A)

เขียนเมื่อ 2026-12-18 12:59 UTC อัปเดตล่าสุด 18:15 UTC สถานะยังเป็น **BLOCKED** เพราะยังไม่มีผล HIL แบบ loopback ส่วนการทดสอบบนบอร์ดที่ทำไปแล้วอยู่ในข้อ 0 และข้อ 1
ประเภทของข้อมูลในเอกสารนี้: **วัดวันนี้** = ผลจากเครื่องนี้วันนี้, **จากเอกสาร PRISM** = บันทึกเก่าที่ยังไม่ได้ตรวจซ้ำ, **ยังไม่ยืนยัน** = ต้องพิสูจน์บนบอร์ด

## 0. ทดสอบต่อไป (อัปเดต 2026-12-18 18:15 UTC)

สิ่งที่ยืนยันบนบอร์ดแล้ว: check, dry, เฟรมขดลวดแบบยืดเวลา และ RF 5–45 MHz ด้วยโค้ดที่อ่านตัวตนบอร์ดจาก `board_a.env` (`tools/board-smoke.command` ผ่านครบเมื่อ 18:13 UTC) สถานะ HIL ยัง BLOCKED

1. **ทดสอบซ้ำทุกครั้งที่แก้ agent หรือ transport** (ไม่ต้องเปลี่ยนสาย ต้องได้อนุญาต TX และ `--vmax`): `tools/board-smoke.command --vmax 0.05 --repeat 3 [--rf]` ตรวจฝั่ง Mac ก่อน แล้วรัน check → dry → frame (→ rf) และเทียบกับค่าที่วัดได้ ทุกบรรทัดต้องเป็น PASS
2. **Phase 3A รอบควบคุม (ไม่มีมือ) ทั้งสองย่าน** (ไม่ต้องเปลี่ยนสาย ต้องได้อนุญาต TX, `--vmax` และ RF):
   - คำสั่ง: `tools/nems-round.command --vmax 0.05 --band both`
   - วัด 8/6/6 เฟรมต่อย่าน เว้น 20 วินาทีระหว่างช่วง แล้ววิเคราะห์ด้วย `tools/nems.py`
   - ผลที่คาดคือ NO_SUSTAINED_CHANGE และใช้ค่าแกว่งที่ได้เป็นพื้นของแต่ละย่าน
   - ถ้าผ่าน ทดลองวางมือด้วย `--hand` ทีละระยะ
   - รายละเอียดอยู่ใน docs/NEMS.md
3. **ตัดสินใจเรื่องเกณฑ์ origin (ออกแบบ ยังไม่แก้ guard)** วัดจริงแล้วว่า onset จาก AWG trigger pointer ไม่อยู่ใน ±1 sample: ที่ decimation 256 แกว่งแบบสุ่ม 1.2–2.1 samples (DAC แบบ ZOH + ADC เฉลี่ย 256 clock) ที่ decimation 1 คงที่ 39.77 samples (ส่วนต่างระหว่างเฟรม 0.001) ทางเลือก (ก) ใช้ decimation 1 แล้ว calibrate latency ต่อบอร์ดครั้งเดียว หรือ (ข) ใช้ช่อง reference ที่วัดจริงเป็นจุดศูนย์ ซึ่ง `analyze` ใช้อยู่แล้ว ต้องให้เจ้าของเลือกและบันทึกก่อนแก้ guard
4. **HIL แบบ loopback** (ต้องเปลี่ยนสายตามข้อ 6): OUT1→IN1, OUT2→IN2 พร้อม 50 Ω แล้วรัน `hil --board` เพื่อพิสูจน์ว่าสองช่องเหลื่อมเท่ากัน และวัด echo สังเคราะห์
5. **วัดเพดานจริงด้วย RF** (ต้องมีสายอากาศย่าน 5–45 MHz): ขดลวดชุดนี้ผ่านแค่ย่านแคบ ความละเอียดระยะจึงเหลือหลายสิบเมตร ต้องใช้สายอากาศ HF และวัดหลายระดับความสูง

## 1. สถานะที่ทราบ

| เรื่อง | สถานะ | ประเภท |
|---|---|---|
| en5 active 1000baseT, Mac <IP ของ Mac>/16 | ผ่าน | วัดวันนี้ 12:53 UTC |
| ping <IP บอร์ด> ตอบ 0.779 ms, ARP `<MAC บอร์ด> on en5` ตรง Board A | ผ่าน | วัดวันนี้ 12:53 UTC |
| hostname <hostname บอร์ด>, eth0 MAC และ host key | ตรง | วัดวันนี้ 13:17 UTC (probe) |
| OS | 3.00-57 (3.00-e00665135 Build 57), Ubuntu 24.04.4, kernel 6.12.0, Python 3.12.3, numpy 2.4.1 | วัดวันนี้ 13:17 UTC |
| ผู้ครอบครองบอร์ด | SCPI, prism-onboard, mis-t3 inactive ไม่มี process PRISM ไม่มี lock ฝั่งบอร์ด nginx และ jupyter-lab ทำงาน (บริการปกติ) | วัดวันนี้ 13:17 UTC |
| hardware watchdog | `RuntimeWatchdogUSec=30s` ทำงาน | วัดวันนี้ 13:17 UTC |
| รุ่น/revision, FPGA ที่โหลด, สถานะ OUT1/OUT2 | อ่านไม่ได้ด้วย probe ชุดนี้ (ไม่มี device-tree model และ loaded_fpga.conf) | ยังไม่ยืนยัน |
| นาฬิกาบอร์ด | ผิด (แสดง 11 ก.ค. 2026) ใช้เวลาจาก Mac | วัดวันนี้ |
| ขดลวด PRISM ต่ออยู่ | ผู้ใช้แจ้งว่ายังต่ออยู่ | จากผู้ใช้ |
| `board frame --rf --repeat 20` (agent 618bafe35d0f43b2) RF 5–45 MHz จริง decimation 1 เจ้าของอนุญาต ห้องปิด | ทุกเฟรม OK ปิดอ่านกลับทุกเฟรม burst จบเอง delay IN2 คงที่ 39.766 ± 0.0007 samples (318 ns) ทุกเฟรม ระดับ IN2 คงที่ 2.956 ± 0.0008 (resonance ราว 20.5 MHz สูงถึง 11.6×) IN1 (Donut) เห็น chirp หลังเฉลี่ย 20 เฟรม (SNR median 24.8 dB) แต่ผ่านแค่ย่านแคบรอบ 20–23 MHz ผลระยะแบนราบ ไม่มีเพดาน IN1 รับคลื่นวิทยุรอบห้อง (0.6, 0.9 และ 5.3–6.4 MHz) | วัดวันนี้ 17:32–17:34 UTC (`runs/20261218-173232-board-frame-bsjk5war/`) |
| `board frame --repeat 20` (agent 00fac732c07d169f) | ทุกเฟรม OK ปิดอ่านกลับทุกเฟรม burst จบเองทุกเฟรม trigger pointer สองช่องตรงกันทุกเฟรม onset 1.29–2.12 samples (lag 1 ใน 4 เฟรม, 2 ใน 16) written 32,767–32,770 origin ผ่านเกณฑ์ 4/20 model ZOH DAC + ADC เฉลี่ย ที่ phase สุ่ม fit ได้ residual 2.6% (pure delay 9.8%) gain จริง 0.774 ± 0.014 | วัดวันนี้ 17:13–17:15 UTC (`runs/20261218-171304-board-frame-f4vipja3/`) |
| `board frame` ส่งจริงหนึ่งเฟรมเข้าขดลวด (agent 00fac732c07d169f) | OUT1 อย่างเดียว ตั้ง 0.025 V (vmax 0.05) burst จบเอง post window 16,384 samples เงียบ (IN2 156 µV RMS เทียบ 10.6 mV ในเฟรม) trigger pointer สองช่องตรงกัน onset ช้ากว่า trigger 2 samples (phase slope 1.98) write pointer เกินที่ตั้ง 1 sample ต่อช่อง IN2 ต่อแรงดันที่ตั้ง 0.78 แบน 0.74–0.83 ตลอดย่าน IN1/IN2 median 0.69 ปิดเอาต์พุตอ่านกลับ 4 ครั้ง | วัดวันนี้ 17:03 UTC (`runs/20261218-170306-board-frame-2l2hwrgj/`, กราฟ `coil_frame_vs_sim.png`) |
| `board dry` (agent b6ea8bca7acc03d6) | ตั้ง ARB, burst 1×1, init/last 0, 29.802322 Hz, 0.05 V, trigger internal แล้วอ่านกลับตรง decimation อ่านกลับ 256 averaging เปิด AWG trigger source ตรง ring 8,388,608 samples ต่อช่องเดินโดยไม่ fill (ไม่มี trigger) เอาต์พุตปิดตลอดและอ่านกลับปิด 4 ครั้ง load mode ไม่รองรับ (status 24) | วัดวันนี้ 16:53 UTC (`runs/20261218-165302-board-dry-n17lg_b5/`) ขดลวดยังต่ออยู่ |
| `board check` (agent 4354fb9f36f9a25d) | ตัวตนตรง ไม่มีโปรแกรมอื่นถือบอร์ด fpga_manager `operating` ชื่อ rp ที่ต้องใช้ครบ ใช้ `rp_GenTriggerOnlyBoth` ได้ และมีชื่อ optional ครบ 7 ตัว ยังไม่ได้เรียกฟังก์ชันเหล่านี้ | วัดวันนี้ 16:45 UTC (`runs/20261218-164514-board-check-7_bxs98j/`) |

## 2. สิ่งที่ใช้ซ้ำได้จาก PRISM (เป็นแนวทาง ไม่คัดลอกทั้งก้อน)

อ้างอิงใต้ `../PRISM-work/PRISM/captures/onboard/`

- การยืนยันตัวตนก่อนทำงาน: hostname + eth0 MAC ทั้งคู่ (`remote.py:67`, `:170-173`; `v1_capture.py:431-448`)
- SSH: `StrictHostKeyChecking=yes`, `UserKnownHostsFile=<known_hosts ของบอร์ด>`, `GlobalKnownHostsFile=/dev/null` (`remote.py:58-61`)
- ตรวจว่าไม่มีโปรแกรมอื่นถือบอร์ด: สแกน /proc หา python rp/devmem, ตรวจ SCPI สี่ทาง (port 5000, process, `systemctl is-active redpitaya_scpi`, `list-jobs`), flock `/run/prism-v1.lock` (`v1_capture.py:342-448`)
- โครง finally + signal handler ที่ปิดทั้งสองช่องแล้วอ่าน `rp_GenOutIsEnabled` กลับ (`v1_capture.py:541-550`, `:947-1002`) และ wrapper แบบ setsid ที่รอด SSH หลุด (`v1_run.sh`)
- การอ่าน DMA ผ่าน `/dev/mem` แบบอ่านอย่างเดียวพร้อมเทียบกับ API, guard 64 samples, ตรวจ stall/sample loss (`v1_capture.py:458-520`, `:686-696`) ผลเดิม 7,812 วินาทีไม่ขาด sample (จากเอกสาร PRISM)
- ลำดับตั้ง burst พร้อม readback: internal trigger, BURST, repetitions 1, init 0, last value 0 (`v1_sine.py:172-209`) **ยังไม่เคยรันบนบอร์ด** และเป็น SINE ช่องเดียว

## 3. สิ่งที่ต้องหลีกเลี่ยง (บทเรียนจาก PRISM)

- `import rp` + `rp_Init` รีเซ็ต generator และ acquisition (`fast_off.py:3`) จึงไม่ใช่การอ่านอย่างเดียว ห้ามใช้ตอนตรวจสถานะ
- การเริ่ม SCPI server ทุกครั้งเขียน FPGA bitstream ใหม่ (`prism_off.py:13-16`) เคยทำให้ DMA หยุดกลางงาน (9 ธ.ค.) และทำให้บอร์ดค้างจน hardware watchdog รีบูต (7 ธ.ค. 10:30) `prism_off.py` จึงห้ามใช้ในรอบอ่านอย่างเดียว
- การเปิดแอปบนหน้าเว็บของบอร์ดโหลด FPGA ใหม่ (`STANDALONE_DESIGN.md:28`)
- เมื่อ LAN หลุดระหว่างที่ Mac สั่ง SCPI ทีละคำสั่ง บอร์ดส่งสัญญาณค้าง (`STANDALONE_DESIGN.md:23`) ดังนั้นการส่งต้องถูกจำกัดที่บอร์ดหรือที่ FPGA ไม่ใช่ที่ Mac
- PRISM ใช้ DAC แบบ continuous และ ADC แบบ free-running ไม่มี hardware trigger ร่วม คาบ generator ไม่ใช่ 16384 samples พอดี φ เลื่อน −1.64 samples/ชม. (`FABLE_PACKET_v1_2026-12-07.md:37`)

## 4. ความสามารถที่ Phase 2 ต้องการ เทียบกับหลักฐาน

| ข้อกำหนด | หลักฐานใน PRISM | งานที่เหลือ |
|---|---|---|
| ARB 16,384 จุด ที่ 29.802322 Hz | มี เฉพาะ OUT1 continuous (`v1_capture.py:526-530`) | ตั้ง ARB ทั้งสองช่อง ตรวจ readback |
| Finite burst 1 เฟรม | ไม่มีบนบอร์ด มีเฉพาะโค้ดยังไม่รัน (`v1_sine.py`) | ตั้ง BURST count 1, repetitions 1, last value 0 แล้วพิสูจน์ด้วย IN1/IN2 ว่าหลังเฟรมเป็นศูนย์ |
| DAC สองช่องเริ่มพร้อมกัน | ไม่มี (CH2 ไม่ถูกตั้ง) | ใช้คำสั่ง trigger ร่วมของ generator แล้ววัด delay ระหว่างช่องด้วย waveform เดียวกัน |
| ADC trigger ร่วมกับ DAC (frame origin) | ไม่มี ไม่มี `rp_AcqSetTriggerSrc` ในโค้ด | ให้ acquisition trigger จาก AWG แล้วยืนยันด้วย onset ของ burst ที่ guard ก่อน trigger ทำซ้ำ ≥ 20 ครั้ง jitter ต้องเป็น 0 sample |
| Decimation 256, 16,384 samples สองช่อง | มี (DMA) | ใช้ buffer ปกติ 16k หรือ DMA พร้อม trigger ตรวจ write pointer ที่ trigger |
| Watchdog ฝั่งบอร์ด | hardware watchdog 30 s ทำงาน (probe 13:17 UTC) ครอบคลุมเฉพาะ Linux ค้าง ไม่มี watchdog ของ process ใน v1 | ใช้ finite burst เป็นขอบเขตเวลาส่งระดับ FPGA เพิ่ม deadline ในโปรแกรมบนบอร์ด และ `timeout -s KILL` + ปิดเอาต์พุตใน wrapper ทดสอบกรณีถอด LAN |
| ปิดสองช่องและอ่านกลับใน finally | มี | ใช้แนวเดียวกัน แต่ไม่เรียก `prism_off.py` (เปิด SCPI) |

## 5. ลำดับขั้นและประตูอนุญาต

แต่ละขั้นต้องได้รับอนุญาตแยกกันใน session นั้น ทุกขั้นถือ `~/Projects/.rp-board-lock` และตรวจ MAC ก่อน

0. **[ไม่ต้องติดต่อบอร์ด] ทำแล้ว 2026-12-18** `radar_phase2/board_agent.py` (รันบนบอร์ดจากหน่วยความจำ) และ `radar_phase2/board_transport.py` (Mac) ทดสอบกับ rp จำลองเท่านั้น attestation คำนวณจาก record ที่วัดได้และค่าอ่านกลับ ไม่มีการ hard-code `True` คำสั่งอยู่ใน README หัวข้อ Transport ของ Board A
1. **ตรวจอ่านอย่างเดียว ทำแล้ว 13:17 UTC** `tools/probe-board-a-readonly.command` ผลอยู่ที่ `runs/20261218-131745-boardA-readonly-probe/` ต่อด้วย `board check --allow-board-code` ทำแล้ว 16:45 UTC ผ่าน (ตรวจชื่อ API โดยไม่เรียก `rp_Init`) ผลอยู่ที่ `runs/20261218-164514-board-check-7_bxs98j/`
2. **ผู้ปฏิบัติงานเปลี่ยนสาย** ตามข้อ 6 แล้วยืนยันทีละข้อ แยกจากการอนุญาตเปิดเอาต์พุต
3. **ทดสอบบนบอร์ดโดยไม่ส่งสัญญาณ ทำแล้ว 16:53 UTC (ขดลวดยังต่ออยู่ ผู้ใช้อนุญาต)** `board dry --allow-board-code` รันโปรแกรมจากหน่วยความจำ ไม่ deploy ไฟล์ เรียก `rp_Init` (รีเซ็ต generator) ตั้ง ARB, burst และ AWG trigger แล้วอ่านกลับโดยเอาต์พุตปิดและไม่ trigger แม้ไม่ส่งสัญญาณก็ห้ามทำขณะ session PRISM ใช้บอร์ด
4. **ส่ง 50 mV peak หนึ่งเฟรม** `hil --board --enable-hil --confirm-wiring --allow-board-code --vmax 0.05` ต้อง opt-in พร้อมแรงดันสูงสุด ตรวจ origin, gain, phase, delay, clipping, ความเงียบหลัง burst และการปิดเอาต์พุต ยังไม่มีคำสั่งทำซ้ำ 20 ครั้ง ให้รันซ้ำทีละรอบหรือเพิ่มคำสั่งก่อนขั้นนี้
5. **Calibration → leakage-only → full** ที่ gain และ timing เดียวกัน บันทึกใน `runs/` แสดงกราฟจาก IN1/IN2 จริงพร้อมป้าย WIRED LOOPBACK WITH SYNTHETIC ECHO
6. คืนสภาพ: เอาต์พุตปิด อ่านกลับแล้ว ลบไฟล์ deploy ถ้าผู้ใช้ต้องการ ปล่อย lock แจ้ง session PRISM ว่าบอร์ดว่าง

## 5a. สิ่งที่ต้องพิสูจน์บนบอร์ด (rp จำลองยังพิสูจน์ไม่ได้)

reviewer อิสระตรวจโค้ดเมื่อ 2026-12-18 และแก้ BLOCKER/MAJOR ที่พบแล้ว รายการต่อไปนี้รู้ได้จากบอร์ดจริงเท่านั้น ห้ามลด guard เพื่อให้ผ่าน ให้บันทึกหลักฐานแล้วตัดสินใจ
1. ชื่อ API: **ยืนยันแล้ว 16:45 UTC** ว่ามีชื่อครบ รวม `rp_GenTriggerOnlyBoth`, `rp_AcqAxiGetWritePointerAtTrig`, `rp_AcqAxiGetBufferFillState`, `rp_GenSetLoadMode`/`rp_GenGetLoadMode` แต่ยังไม่ได้เรียกใช้ พฤติกรรมยังไม่ยืนยัน
2. `/sys/class/fpga_manager/fpga0/state` อ่านได้ `operating` **ยืนยันแล้ว 16:45 UTC** แต่ยังไม่รู้ว่าเป็น bitstream ตัวไหน
3. ค่า readback ของ generator อาจเป็นค่าที่ librp จำไว้ หลักฐานจากฮาร์ดแวร์จริงคือ gain ที่วัดได้และความเงียบหลังเฟรม
4. การตั้ง trigger source เป็น internal หรือการ enable เอาต์พุต ทำให้ burst เริ่มเองหรือไม่ ถ้าเกิดขึ้น onset ของสองช่องจะไม่ตรงกันและเฟรมจะถูกปฏิเสธ **เฟรมขดลวด 17:03 UTC:** guard ก่อน trigger เงียบ (IN2 78 µV RMS) จึงไม่เห็นว่า burst เริ่มเองก่อน trigger ในเฟรมนี้
5. ความหมายของ trigger pointer: onset ควรอยู่ที่ lag 0 หรือ ±1 และ `written_after_trigger` ต้องเท่ากับ 16,384 + post พอดี ถ้าคลาดไปหนึ่งจะแสดงเป็น dropped_samples **ทำซ้ำ 20 เฟรม 17:13 UTC:** ไม่คงที่ onset 1.29–2.12 samples written 32,767–32,770 เป็นไปตาม phase สุ่มระหว่าง DAC กับ ADC (ดูข้อ 7) จึงห้ามใช้ trigger เป็นจุดศูนย์ ต้องใช้ช่องที่วัดจริงเป็น reference และต้องพิสูจน์ด้วย loopback สองช่องว่าสองช่องมี phase เดียวกัน (ข้อมูลขดลวด corr 0.93 แต่ IN1 fit ไม่ดี) **เฟรมแรก 17:03 UTC:** onset อยู่ที่ +2 (phase slope IN2 1.98 samples = 4.1 µs) และ written = 32,769 เทียบ 32,768 ทั้งสองช่อง เกณฑ์ origin จึงไม่ผ่าน ต้องส่งซ้ำหลายเฟรมเพื่อดูว่าคงที่หรือไม่ ถ้าคงที่ทุกเฟรมจึงค่อยตัดสินใจกำหนด origin เป็น trigger + ค่าคงที่ที่วัดได้ เป็นการเปลี่ยนการออกแบบที่ต้องบันทึก ไม่ใช่การลด guard
6. finite burst: post window 16,384 samples ของเฟรม calibration ต้องเงียบ **เห็นแล้วหนึ่งเฟรม 17:03 UTC** (IN2 156 µV, IN1 232 µV RMS หลังเฟรม)
7. averaging + ZOH: **วัดแล้ว 20 เฟรม** ทำให้ความถี่บนของย่านลดลงได้ถึงราวครึ่งหนึ่งในเฟรมที่ phase ตกกลาง sample (|H| ที่ 175 kHz อยู่ระหว่าง 0.37–0.79 ส่วนที่ 20 kHz อยู่ระหว่าง 0.727–0.735) และ shape_corr ต่ำสุด 0.825 load mode: **วัดแล้ว 16:53 UTC** `rp_GenSetLoadMode` และ `rp_GenGetLoadMode` ตอบ status 24 "Command not supported" ทั้งสองช่อง จึงไม่รู้ว่า librp ใช้ koff 1 หรือ 2 เอกสาร librp บอกว่าค่าเริ่มต้นเป็น Hi-Z (koff 1) แต่ยังไม่ยืนยันบนบอร์ด โหมด frame จึงถูกปฏิเสธไว้ก่อน ต้องยืนยันระดับ DAC จริงจาก IN ที่ loopback ด้วยแอมพลิจูดครึ่งหนึ่งของที่อนุญาต ส่วน gain ราว 0.5 เมื่อใส่ termination ยังไม่รู้ผลของ averaging และ ZOH ต่อ shape_corr ที่ตั้งเกณฑ์ไว้ 0.8
8. ADC ring เขียนต่อเนื่องก่อน trigger (guard ก่อนเฟรมเป็นข้อมูลใหม่) และกรณีถูก SIGKILL โดย `timeout` แล้ว FPGA หยุดเอง ข้อนี้อนุมานจาก burst ที่จำกัดหนึ่ง period ยังไม่ได้ทดสอบ
9. lock ฝั่ง Mac (`~/Projects/.rp-board-lock`) ไม่ได้กันเครื่องมือ PRISM ของบอร์ด A จึงต้องตกลงช่วงเวลากับ session PRISM ด้วยตนเอง ฝั่งบอร์ดยังมี flock `/run/prism-v1.lock` ช่วยกันอีกชั้น

## 6. การต่อสายที่ต้องทำ (ผู้ปฏิบัติงาน)

1. แจ้ง session PRISM ให้หยุดใช้บอร์ด A และยืนยันว่าไม่มีโปรแกรม PRISM ทำงาน เอาต์พุตปิด
2. ปิดไฟบอร์ด (ถอด power bank) ก่อนถอดหรือเปลี่ยนสายและ jumper
3. ถอดจาก OUT1, OUT2, IN1, IN2 ให้หมด: สายขด TX, ขด RX Donut, Y splitter และ pad 10 dB ที่ใช้เป็น reference บน IN2, switching board, amplifier ถ้ามี
4. ต่อ OUT1 → สาย coax สั้น → 50 Ω feed-through → IN1 และ OUT2 → สาย coax สั้นชนิดและความยาวเดียวกัน → 50 Ω feed-through → IN2 ห้ามต่อ OUT เข้าหากัน ห้ามต่อเสาอากาศหรือขดลวด
5. ตั้ง jumper อินพุตทั้งสองช่องเป็น LV (±1 V) ตรวจว่าไม่มี termination ซ้ำ
6. ถ่ายรูปการต่อสาย แล้วเปิดไฟบอร์ด รอให้บอร์ดอุ่นเครื่องอย่างน้อย 20–30 นาทีก่อนวัดจริง
7. ตอบยืนยันทีละข้อ ข้อ 1–6 ไม่นับเป็นการอนุญาตเปิดเอาต์พุต

อุปกรณ์: สาย coax SMA สั้นสองเส้นที่เหมือนกัน, 50 Ω feed-through terminator สองตัว (หรือ T + 50 Ω load) ตรวจชนิดขั้วต่อกับบอร์ดจริง

## 7. เวลาโดยประมาณ

| ขั้น | เวลา | ต้องใช้บอร์ด |
|---|---|---|
| 0 พัฒนา transport + ทดสอบจำลอง | 4–6 ชม. | ไม่ |
| 1 ตรวจอ่านอย่างเดียว | 10 นาที | ใช่ (ไม่ส่ง) |
| 2 เปลี่ยนสายและตรวจรายการ | 20–30 นาที + อุ่นเครื่อง 20–30 นาที | ใช่ (ปิดไฟ) |
| 3 ทดสอบไม่ส่งสัญญาณ | 30–45 นาที | ใช่ |
| 4 50 mV + origin 20 ครั้ง | 45–60 นาที | ใช่ |
| 5 calibration, leakage, full และรอบซ้ำ | 30–45 นาที | ใช่ |
| วิเคราะห์ กราฟ และบันทึก | 45–60 นาที | ไม่ |

รวมเวลาที่ใช้บอร์ดราว 3–4 ชม. ในหนึ่งรอบ บวกงานพัฒนาออฟไลน์ก่อนหน้า 4–6 ชม. รวมประมาณ 1–1.5 วันทำงาน ถ้าขั้น 3 หรือ 4 พบว่า trigger ร่วมหรือ burst ใช้ไม่ได้บน OS ที่ติดตั้ง ให้หยุดและรายงาน BLOCKED พร้อมความสามารถที่ขาด
