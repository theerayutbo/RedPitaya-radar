# PRISM-R · Session log

## 2026-12-18 · Phase 2 offline · 11:34–11:47 UTC

คำสั่งต้นทางอยู่ที่ [Codex-Phase2.md](Codex-Phase2.md) และ [README.md](README.md) อธิบายวิธีรัน
ทำงานใน RP-Radar แยกจาก PRISM เดิม ไม่ได้สั่งบอร์ด เปลี่ยนสวิตช์ เปิดเอาต์พุต แก้ FPGA หรือ deploy

- รัน reference/rp_phase2.py จาก ZIP ก่อนพัฒนา ผล JSON ตรงกัน และ in1, in2, background ตรงทุก sample
- [ผลตรวจรอบสุดท้าย](runs/20261218-114530-verification-rrhl6ssp/verification.json) ระบุ OFFLINE PASS และ replay ตรงกัน [ผลทดสอบ](test-results.txt) ผ่าน 23/23 ทั้งใน workspace และหลังแตก ZIP ตรวจ Ruff, Pyright และ compileall ผ่าน
- ตรวจพบเป้าหมายเคลื่อนที่ 18.7370 m ที่ +59.6046 Hz และ 29.9792 m ที่ −89.4070 Hz
- เพดานจำลอง 2.00 / 2.25 / 2.50 m หลังลบ leakage ได้ 2.1079 / 2.3421 / 2.5763 m ตามลำดับ พีกดิบใกล้ศูนย์ซ้อนกัน กรณี 2.25 m เมื่อ gain ของ background เพิ่ม 1% พีกเลื่อนไป 2.1079 m
- โปรแกรมใช้ 488281.25 Sa/s, decimation 256, 32 × 512 samples, ระยะ nominal 3.7474 m และ Doppler bin 29.8023 Hz ระยะและ Doppler เป็นค่าจำลองทั้งหมด
- การประมวลผลกรณีหลักใช้ ~86 ms ต่อเฟรมข้อมูล 33.55 ms ยังไม่มีผล real-time หรือจำนวน dropped samples จากบอร์ดจริง
- [แดชบอร์ด](PRISM-R.html) ผ่านการตรวจในเบราว์เซอร์บนหน้าจอใหญ่และแคบ ตรวจ HTTP handler ในหน่วยความจำเนื่องจาก sandbox ไม่อนุญาตให้ bind พอร์ต
- [ZIP เดิม](PRISM-R-Phase2.zip) เก็บชุดออฟไลน์ก่อนเขียน log และ handoff นี้ ให้ใช้ไฟล์ใน workspace สำหรับงานต่อ

## 2026-12-18 · 12:02 UTC · ส่งต่อให้ Claude Code

ผู้ใช้ขอให้บันทึกงานและให้ Claude Code ทดสอบบอร์ดจริงต่อ ดู [CLAUDE.md](CLAUDE.md) และ [WIRING.md](WIRING.md)

**สถานะ ณ เวลาตรวจ** ยังไม่เชื่อมต่อและไม่ทราบสถานะเอาต์พุตจริง ข้อมูลล่าสุดจากผู้ใช้ในช่วงเริ่มงานคือขดลวด PRISM ยังต่ออยู่ ไม่มีการยืนยัน loopback

ตรวจเฉพาะข้อมูลใน Mac และไฟล์โครงการเดิม พบว่า Ethernet en5 ขึ้น inactive ไม่มี IPv4 บน en5 และไม่พบ MAC ของ Board A ใน ARP cache บนเครื่อง การเรียก route ถูก sandbox จำกัด ไม่มีการเปิด SSH หรือส่งคำสั่งหาบอร์ด ข้อมูลนี้ไม่ระบุว่าบอร์ดดับหรืออยู่ที่ IP อื่น

บันทึกแก้ความเข้าใจเรื่องรุ่น OS ใน README เอกสารเก่าที่ระบุ 2.00-37 อ้างถึง บอร์ดอีกตัว แต่บอร์ด A ที่ PRISM ใช้คือ <hostname บอร์ด> ตาม captures/onboard/onboard_env.py และ captures/prism_coil/NEXT_ROUND_PLAN.md บรรทัด 493 เคยบันทึก OS 3.00-57 เมื่อวันที่ 6 ธ.ค. ต้องอ่านรุ่นปัจจุบันจากบอร์ดที่ยืนยันตัวตนแล้ว ห้ามเดาจากบันทึกเก่า

สถานะซอฟต์แวร์ preflight เป็นการรายงานข้อจำกัดในเครื่องเท่านั้น ส่วน run_hil รับเฉพาะ MockTransport ยังไม่มีไดรเวอร์จริง การตั้ง flags ครบยังคง BLOCKED

## 2026-12-18 · 12:03 UTC · สถานะการรับงาน

- สร้าง CLAUDE.md ที่รากโปรเจกต์ให้ Claude Code อ่านเมื่อเปิดโฟลเดอร์นี้ เรียก Claude Code 2.1.352 เฉพาะส่วนตรวจความพร้อมแบบอ่านอย่างเดียว ผลคือ `Not logged in · Please run /login` และ `claude auth status` ใน runtime นี้รายงาน loggedIn=false จึงยังไม่มีคำตอบรับจาก Claude Code และไม่มีงานทดสอบรันอยู่ [หลักฐาน CLI](.omx/artifacts/ask-claude-prism-r-20261218T120310Z.md)
- ตรวจ en5 ซ้ำยัง inactive การทดสอบบอร์ดจริงยังไม่เริ่ม ไม่ได้สั่งเอาต์พุตหรืออ่านค่าจากเครื่องจริง
- รอบถัดไปเปิด Terminal ใน RP-Radar แล้วเปิด Claude Code ด้วย `claude` ใช้ `/login` หากจำเป็น แล้วส่งข้อความว่า “อ่าน CLAUDE.md และ SESSION_LOG.md แล้วรับช่วง PRISM-R เริ่มตรวจความพร้อมจากเครื่องก่อน คงการล็อกเอาต์พุตจนเงื่อนไข WIRING.md ครบและได้รับ opt-in แยกต่างหาก”

## 2026-12-18 · 12:49 UTC · ตรวจหลังผู้ใช้แจ้งว่าต่อ LAN แล้ว

- en5 เปลี่ยนเป็น active 1000baseT full-duplex และได้รับ IPv4 <IP ของ Mac>/16 บน Mac แล้ว ที่อยู่นี้เป็นของ Mac
- การส่ง ping ผ่าน en5 และการเปิด TCP ไปที่ <IP บอร์ด> พอร์ต 22 ถูก sandbox ปฏิเสธด้วย Operation not permitted ไม่พบ ARP ที่ตรงกับ Board A ยังสรุปไม่ได้ว่าปลายทางออนไลน์หรือออฟไลน์
- เตรียม [Check-Board-A.command](Check-Board-A.command) สำหรับตรวจ ping และเทียบ MAC บน en5 โดยไม่ล็อกอิน ตรวจ syntax และทดสอบด้วยข้อมูลจำลอง ยังไม่มีผล PASS จากอุปกรณ์จริง
- ยังไม่มีการยืนยันการต่อสาย loopback หรืออนุญาตให้เปิด Output ไม่มีการล็อกอิน SSH หรือคำสั่งควบคุมบอร์ด Claude Code ใน runtime นี้ยังรายงาน loggedIn=false

## 2026-12-18 · 12:51 UTC · ส่งงานตรวจ LAN ให้ Claude Code

Claude Code 2.1.352 ใน runtime นี้รายงาน loggedIn=false อีกครั้ง จึงเตรียม [Claude-Check-Board-A.command](Claude-Check-Board-A.command) ให้ผู้ใช้เปิดบน Mac หากจำเป็นจะเริ่มขั้นตอนลงชื่อเข้าใช้ Claude Code แล้วให้ Claude เรียก ./Check-Board-A.command เฉพาะการตรวจ LAN หนึ่งครั้ง ไม่มีการให้สิทธิ์ SSH หรือ HIL ตรวจ syntax และทดสอบด้วย CLI จำลองทั้งกรณีต้องล็อกอินและล็อกอินแล้ว ยังไม่มีผลจาก Claude Code หรือบอร์ดจริง

## 2026-12-18 · 12:53–13:00 UTC · Claude Code: ตรวจเครือข่ายและเตรียมรอบบอร์ดจริง

ผู้ใช้แจ้งว่าต่อ Ethernet แล้ว และขอให้ตรวจเครือข่ายและเตรียมงาน ข้อห้ามรอบนี้: ห้ามเปิด OUT1/OUT2 ห้ามส่ง waveform ห้ามเปลี่ยนสวิตช์ ห้ามหยุด process PRISM ห้ามแก้ PRISM ห้ามแก้ firmware/FPGA และห้าม deploy ขดลวด PRISM อาจยังต่ออยู่ ยังไม่มีการยืนยัน loopback

**เครือข่าย (วัดจริง 12:53 UTC)** ถือ `~/Projects/.rp-board-lock` ระหว่างตรวจ แล้วปล่อยแล้ว `./Check-Board-A.command` ได้ PASS (exit 0) en5 active 1000baseT full-duplex Mac <IP ของ Mac>/16 ping <IP บอร์ด> ตอบ 1/1 ใน 0.779 ms ARP `? (<IP บอร์ด>) at <MAC บอร์ด> on en5` ตรง Board A ยังไม่ได้ SSH จึงยังไม่ได้ยืนยัน hostname, host key, OS หรือสถานะเอาต์พุต

**สภาพแวดล้อม** ไม่มีการเชื่อมต่อไปบอร์ดจาก Mac ตาม lsof ขดลวดและสาย PRISM ยังต่ออยู่กับบอร์ด A จึงถือว่าเป็นเช่นนั้นจนกว่าผู้ใช้ยืนยันเป็นอย่างอื่น ไม่ได้หยุดหรือแตะ process ใด

**ตรวจซ้ำออฟไลน์ (12:55 UTC)** `python3 -m unittest discover -v` ผ่าน 23/23, `python3 -m radar_phase2 preflight` exit 2 ready=false BLOCKED, `python3 -m radar_phase2 hil --mock` exit 0

**ตรวจโค้ด PRISM แบบอ่านอย่างเดียว** (mis_stream.py, v1_capture.py, remote.py, onboard_env.py, prism_off.py, fast_off.py, prism-onboard.service, STANDALONE_DESIGN.md, v1_sine.py) ไม่ได้รันหรือแก้ไฟล์ใน PRISM ตรวจบรรทัดหลักซ้ำด้วยตนเอง ผลสรุปและเลขบรรทัดอยู่ใน [HIL_NEXT_STEPS.md](HIL_NEXT_STEPS.md)
- ใช้เป็นแนวทางได้: การยืนยัน hostname+MAC, ตัวเลือก ssh ที่ตรวจ host key เข้มงวด, การตรวจโปรแกรมอื่นและ SCPI สี่ทาง, finally ที่ปิดสองช่องและอ่านกลับ, DMA ผ่าน /dev/mem พร้อม guard
- ข้อห้ามที่พบเพิ่ม: `rp_Init` รีเซ็ต generator/acquisition (`fast_off.py:3`) การเริ่ม SCPI server เขียน FPGA ใหม่ทุกครั้ง (`prism_off.py:13-16`) จึงห้ามใช้ทั้งสองอย่างในการตรวจอ่านอย่างเดียว
- ยังไม่มีหลักฐานบนบอร์ด: finite burst ของ ARB 16,384 จุด, ARB สองช่องที่เริ่มพร้อมกัน, ADC trigger ร่วมกับ DAC (PRISM ใช้ ADC free-running และจัดแนวด้วยซอฟต์แวร์), watchdog ระดับ process สถานะ hardware watchdog ขัดกันระหว่าง `prism-onboard.service:13-14` กับ `STANDALONE_DESIGN.md:167-169`
- เอกสาร Red Pitaya (context7) มี burst mode พร้อมจำนวน period, repetitions, ค่า Init และ Last ยังต้องพิสูจน์บน OS ที่ติดตั้ง

**เตรียมไว้ ยังไม่รัน** [tools/probe-board-a-readonly.command](tools/probe-board-a-readonly.command) ตรวจ lock, MAC, ssh แบบ StrictHostKeyChecking=yes กับ known_hosts ของบอร์ด อ่าน OS, รุ่น, FPGA ที่โหลด, rp files (ไม่ import), บริการ, process, socket, lock ฝั่งบอร์ด, watchdog, อุณหภูมิ แล้วบันทึกใน `runs/<เวลา>-boardA-readonly-probe/` ตรวจแล้ว: `zsh -n` ผ่าน, คำสั่งฝั่งบอร์ดผ่าน `sh -n` และ `bash -n`, ไม่มี rp/SCPI/`/dev/mem`/การเขียนไฟล์ในคำสั่งฝั่งบอร์ด, ตัวเลือกผิดคืน exit 1 ยังไม่ได้ทดสอบกับบอร์ดจริง

**ไม่ได้ทำ** SSH, ตรวจ host key, อ่าน OS/API, ตั้ง generator หรือ acquisition, เปิดเอาต์พุต, deploy, เปลี่ยนสาย ไม่มีข้อมูล IN1/IN2 จากบอร์ด

**Blocker และสิ่งที่รอจากผู้ใช้**
1. อนุญาต SSH แบบอ่านอย่างเดียวด้วย probe (ทำได้ก่อนเปลี่ยนสายถ้าผู้ใช้อนุญาต) และนัดช่วงเวลาที่ session PRISM ไม่ใช้บอร์ด A
2. ยืนยันการเปลี่ยนสายตาม [HIL_NEXT_STEPS.md](HIL_NEXT_STEPS.md) ข้อ 6 แยกจากการอนุญาตเปิดเอาต์พุต
3. ตัดสินใจเรื่อง deploy สคริปต์เดียวไปโฟลเดอร์แยกบนบอร์ด เพราะการส่งต้องถูกจำกัดที่บอร์ดหรือ FPGA ไม่ใช่ที่ Mac (บทเรียน `STANDALONE_DESIGN.md:23`)
4. transport จริงยังไม่ได้เขียน `run_hil` ยังรับเฉพาะ MockTransport

## 2026-12-18 · 13:08–13:11 UTC · probe อ่านอย่างเดียว: ล็อกอินไม่ผ่าน

ผู้ใช้อนุญาตให้รัน probe แบบอ่านอย่างเดียว (13:0x UTC) ก่อนรันตรวจแล้วว่า lock ว่าง ไม่มีการเชื่อมต่อไปที่บอร์ด และไม่มีโปรแกรม PRISM ที่สั่งบอร์ด
- สองรอบแรก (`runs/20261218-130816-…` และ `runs/20261218-131029-…`) ล็อกอินไม่สำเร็จ ผมหยุดเองและปล่อย lock ทุกครั้ง ไม่ได้อ่านค่าใดจากบอร์ด รายละเอียดการยืนยันตัวตนไม่บันทึกไว้ใน repo

## 2026-12-18 · 13:17 UTC · probe อ่านอย่างเดียวผ่าน

ผู้ใช้อนุญาตให้ใช้ SSH_ASKPASS ที่เจ้าของอนุมัติ (ตำแหน่งอยู่ใน board_a.env ในเครื่อง) ผมไม่ได้เปิดเนื้อหาไฟล์นั้น ก่อนรันตรวจแล้วว่า lock ว่างและไม่มีการเชื่อมต่อบอร์ด ผลเก็บใน [runs/20261218-131745-boardA-readonly-probe/probe.txt](runs/20261218-131745-boardA-readonly-probe/probe.txt) ได้ exit 0 และ PROBE_DONE ปล่อย lock แล้ว ไม่มีการ import rp ไม่เปิด SCPI ไม่แตะ FPGA หรือ generator

- **ตัวตน (วัดจริง)** hostname, eth0 MAC และ host key ตรงกับค่าใน board_a.env
- **OS (วัดจริง)** Red Pitaya 3.00-57 (`Version: 3.00-e00665135`, Build 57), Ubuntu 24.04.4, kernel 6.12.0-redpitaya, Python 3.12.3, numpy 2.4.1 ตรงกับบันทึก PRISM วันที่ 7 ธ.ค.
- **rp API (มีไฟล์ ไม่ได้ import)** `/opt/redpitaya/lib/python` มี rp.py, rp_hw_calib, rp_hw_profiles, rp_arb, rp_sweep, rp_test_gen.py, rp_test_acq_axi.py และ rp_test_gen_axi.py ยังไม่ได้ตรวจ API ของ burst หรือ trigger
- **ผู้ครอบครองบอร์ด (วัดจริง)** redpitaya_scpi inactive, prism-onboard inactive, mis-t3 inactive, ไม่มี systemd job ค้าง, ไม่มี process PRISM หรือ SCPI, ไม่มี `/run/prism-onboard.lock` socket ที่ต่ออยู่มีเฉพาะ ssh ของ probe เอง บริการที่ทำงานคือ nginx (80/81), jupyter-lab (8888, ไม่มี kernel ทำงาน) และ shellinaboxd (4200) ห้ามเปิดแอปบนหน้าเว็บเพราะจะโหลด FPGA ใหม่
- **Watchdog (วัดจริง)** มี /dev/watchdog และ /dev/watchdog0, `RuntimeWatchdogUSec=30s` ทำงาน (ไฟล์ตั้งค่ามีทั้ง 5s และ 30s ค่าที่ใช้จริงคือ 30s) ตรงกับ STANDALONE_DESIGN.md จึงไม่ขัดกันแล้ว ครอบคลุมเฉพาะ Linux ค้าง ไม่ครอบคลุม process ที่ยังทำงานแต่ค้าง
- **สภาพบอร์ด** uptime 1767.6 s (คำนวณจากนาฬิกา Mac แล้วบอร์ดบูตราว 12:48:17 UTC) อุณหภูมิ XADC 64.5 °C (คำนวณจาก raw 2743, offset −2219, scale 123.04) load 0.08 นาฬิกาบอร์ดแสดง `Sat Jul 11 05:02:24 2026 UTC` ซึ่งผิด จึงต้องใช้เวลาจาก Mac ในบันทึก
- **อ่านไม่ได้หรือยังไม่ได้อ่าน** ไม่มี `/proc/device-tree/model` จึงยังไม่ทราบรุ่นและ revision (original หรือ Gen 2) ไม่มี `/tmp/loaded_fpga.conf` จึงยังไม่ทราบ FPGA ที่โหลด ในโฟลเดอร์ fpga มี z10_125, z10_125_v2, z10_125_pro_v2 และรุ่นอื่น สถานะ OUT1/OUT2 ยังไม่ได้อ่าน แต่ไม่มีโปรแกรมใดที่สั่งเอาต์พุตได้ทำงานอยู่ (อนุมาน ไม่ใช่ readback)

ยังคง BLOCKED: ยังไม่มีการยืนยันสาย loopback, ยังไม่ทราบรุ่นและ revision, ยังไม่พิสูจน์ burst, trigger ร่วม และ frame origin, transport จริงยังไม่ได้เขียน

## 2026-12-18 · 13:20–13:58 UTC · ขั้น 0: transport ของ Board A (ทดสอบกับ rp จำลองเท่านั้น)

ผู้ใช้แจ้งว่าขดลวด PRISM ยังต่ออยู่ และให้เขียน transport ต่อเลย รอบนี้ไม่ได้ติดต่อบอร์ด ไม่ได้ ssh ไม่ได้ deploy และไม่ได้เปิดเอาต์พุต

**สิ่งที่เพิ่ม**
- `radar_phase2/board_agent.py` (687 บรรทัด, sha256 เริ่มด้วย 4354fb9f36f9a25d) รันบนบอร์ดจากหน่วยความจำผ่าน ssh stdin มีโหมด check, dry, frame และ off ใช้ stdlib กับ numpy
- `radar_phase2/board_transport.py` (Mac) มี `RedPitayaTransport`, `evaluate_capture`, `SshRunner` (StrictHostKeyChecking=yes, `timeout -s KILL 30 python3 -I`, bootstrap ตรวจ sha256) และ `board_session` (ถือ lock ฝั่ง Mac ก่อน แล้วตรวจ ping+MAC)
- `run_hil` รับ transport จริงได้เมื่อ `real_board is True` และ `capabilities_verified is True` เท่านั้น ป้ายของบอร์ดจริงคือ WIRED LOOPBACK WITH SYNTHETIC ECHO ส่วน mock ยังเป็น MOCK ...
- CLI: `board check|dry --allow-board-code` และ `hil --board --enable-hil --confirm-wiring --allow-board-code --vmax V` ทุกประตูอนุญาตถูกตรวจก่อนติดต่อบอร์ด
- test: `tests/fake_rp.py`, `test_board_agent.py` (27), `test_board_transport.py` (34), `test_cli_board.py` (6)

**รีวิวอิสระ** ให้ reviewer ที่ไม่เห็นข้อสรุปของผมตรวจแบบหาช่องโหว่ พบ 1 BLOCKER และ 4 MAJOR แก้แล้วพร้อมเขียน test ก่อนแก้ทุกข้อ
- B1: การหาโปรแกรม PRISM ที่ถือบอร์ดยังตกหล่น ตอนนี้ครบตาม OTHER_RP รวมรูปแบบ `-m`, `v1_run.sh`/`mis_run.sh`, unit prism-onboard/mis-t3, `/run/prism-onboard.lock` และ port 1001/1002
- M1: signal ที่มาตอนเริ่ม finally อาจข้ามขั้นปิดเอาต์พุต ตอนนี้ block SIGALRM/TERM/INT/HUP ระหว่างปิด แล้วทิ้ง signal ที่ค้างหลังปิดเสร็จ ทดสอบด้วย signal จริง
- M2: ไม่เรียก rp ถ้า fpga_manager ไม่ใช่ `operating`
- M3: ตั้ง Hi-Z และอ่านกลับถ้า API มี (librp คูณ amplitude ×2 ใน 50 Ω mode), ตรวจ gain ที่วัดได้ 0.3–0.7 ทุกเฟรม และตรวจว่า IN1/IN2 ไม่สลับหรือซ้ำกัน
- M4: รอ 50 ms หลังตั้ง generator ก่อนเปิดเอาต์พุต และเฟรม calibration เก็บ post window 16,384 samples
- MINOR: ขั้นปิดลอง reset แล้ว disable ซ้ำ, Mac ลอง off ซ้ำได้ถึง 40 วินาทีเมื่อ lock บนบอร์ดยังถูกถือ, `--vmax` ต่ำกว่า 0.05 ใช้ได้จริง, เก็บ stderr ของ ssh, เมื่อ enable ล้มเหลวกลางทางยังนับว่าเคยเปิด

**ผลตรวจ (13:58 UTC)**
- `python3 -m unittest discover` ผ่าน 90/90
- Ruff ผ่าน, Pyright 0 errors
- `preflight` exit 2 ready=false, `hil --mock` exit 0
- `verify_phase2.py` exit 0 (runs/20261218-135808-verification-y63x1s5c)
- mutation test: แก้ guard ทีละจุดในสำเนาใน scratchpad รวม 27 จุด (6+8+13) รอบแรกหลุดหนึ่งจุด คือ `run_hil` ไม่ตรวจ `capabilities_verified` เอง เพราะ guard ใน transport บังไว้ เพิ่ม test ด้วย transport ปลอมที่อ้างว่าเป็นบอร์ดจริงแล้ว ตอนนี้จับได้ครบ 27 จุด
- ลอง bootstrap ด้วย Python 3.12.1 + numpy 2.2.6 แบบ `-I` กับบอร์ดจำลอง โหมด check, dry, frame (record 33,024 samples) และ off ได้ OK ทั้งหมด

**ยังไม่ได้ทดสอบ** ยังไม่มีโค้ดส่วนใดรันบนบอร์ดจริง ฟังก์ชัน burst, AWG trigger, trigger pointer, fill state, load mode และ fpga_manager บน OS 3.00-57 ยังไม่ยืนยัน รายการที่ต้องพิสูจน์บนบอร์ดอยู่ใน [HIL_NEXT_STEPS.md](HIL_NEXT_STEPS.md) ข้อ 5a ยังไม่มีคำสั่งทำซ้ำ 20 ครั้งเพื่อดูความเที่ยงของ origin สถานะยังเป็น BLOCKED

**ขั้นถัดไปที่ต้องได้อนุญาต** (1) `board check --allow-board-code --askpass <askpass ที่อนุมัติ>` ตรวจชื่อ API โดยไม่เรียก `rp_Init` ทำได้แม้ขดลวดยังต่ออยู่ (2) `board dry` เรียก `rp_Init` ซึ่งรีเซ็ต generator ต้องนัดช่วงที่ session PRISM ไม่ใช้บอร์ด (3) เปลี่ยนสายตาม HIL_NEXT_STEPS ข้อ 6 แล้วยืนยัน แยกจากการอนุญาต `--vmax`

## 2026-12-18 · 16:45 UTC · ขั้น 1 ต่อ: `board check` บน Board A (อ่านอย่างเดียว)

ผู้ใช้อนุญาตให้รัน `board check` ขดลวด PRISM ยังต่ออยู่ รอบนี้ไม่ได้เรียก `rp_Init` ไม่แตะ generator หรือ acquisition ไม่เปิดเอาต์พุต และไม่ได้ deploy ไฟล์

**ก่อนรัน** 16:44 UTC ตอนแรก en5 มีลิงก์ 1000baseT แต่ยังไม่มี IPv4 รอดูฝั่ง Mac อย่างเดียวจนได้ <IP ของ Mac> กลับมาเมื่อ 16:45:02 ไม่มี `~/Projects/.rp-board-lock` ค้าง

**คำสั่ง** `python3 -m radar_phase2 board check --allow-board-code --askpass "$BOARD_A_ASKPASS"` ใช้เวลา 16:45:13–16:45:19 UTC exit 0 ผลอยู่ที่ `runs/20261218-164514-board-check-7_bxs98j/status.json`

**ผล (วัดจากบอร์ด)**
- `board_session` ถือ lock ฝั่ง Mac แล้ว Check-Board-A ผ่าน (ping + MAC) host key ตรงกับ known_hosts ของบอร์ด
- agent sha256 4354fb9f36f9a25d9792efbe171a5d31001a1406c74517aaac0fe74799d49059 version 2026-12-18.1 รันจากหน่วยความจำผ่าน bootstrap
- ตัวตน <hostname บอร์ด> / <MAC บอร์ด> ตรง
- ไม่มีโปรแกรมอื่นถือบอร์ด (reasons ว่าง) ไม่มี SCPI, prism-onboard, mis-t3, สคริปต์ PRISM, lock หรือ port 1001/1002/5000
- `/sys/class/fpga_manager/fpga0/state` = `operating`
- ชื่อ rp และค่าคงที่ใน REQUIRED ครบทุกตัว trigger สองช่องใช้ `rp_GenTriggerOnlyBoth` ชื่อ optional มีครบ 7 ตัว: rp_GenGetUseLastSample, rp_AcqSetAveraging, rp_AcqGetAveraging, rp_AcqAxiGetBufferFillState, rp_AcqAxiGetDecimationFactor, rp_GenSetLoadMode, rp_GenGetLoadMode
- outputs_ever_enabled false, deadline ไม่ได้ arm (check ไม่ต้องใช้) ไม่มี warning และไม่มี signal ระหว่าง cleanup
- หลังรัน lock ฝั่ง Mac ถูกลบแล้ว

**ข้อจำกัด** check ใช้แค่ `hasattr` จึงยืนยันได้เพียงว่ามีชื่ออยู่ใน module rp ยังไม่ได้เรียกฟังก์ชันใด การ import rp โหลด librp แต่ไม่ได้เรียกฟังก์ชันฮาร์ดแวร์ ไม่รู้ว่า FPGA ที่โหลดเป็น bitstream ตัวไหน และยังไม่ได้อ่านสถานะ OUT1/OUT2 เพราะต้องเรียก rp

**แก้ไฟล์** ข้อความ blocker ใน `preflight()` (hardware.py) ให้ตรงกับข้อเท็จจริง ว่ารันบนบอร์ดแล้วเฉพาะโหมด check และชื่อ API ครบ แต่พฤติกรรมยังไม่ยืนยัน ready ยังเป็น false ปรับ HIL_NEXT_STEPS ข้อ 1, 5 และ 5a (ข้อ 1–2 ยืนยันชื่อและ FPGA state แล้ว) ตรวจซ้ำ: unittest 90/90 OK, ruff ผ่าน, pyright 0 errors, preflight exit 2

**สถานะ** ยัง BLOCKED ขั้นถัดไปคือ `board dry` ซึ่งเรียก `rp_Init` และรีเซ็ต generator ต้องได้อนุญาตแยก และต้องทำในช่วงที่ session PRISM ไม่ใช้บอร์ด A แม้จะไม่ส่งสัญญาณก็ตาม

## 2026-12-18 · 16:48–16:53 UTC · ขั้น 3: `board dry` บน Board A (ขดลวดยังต่ออยู่ ไม่ส่งสัญญาณ)

ผู้ใช้อนุญาตให้ทำ dry ทั้งที่ขดลวด PRISM ยังต่ออยู่ ("ทำบนขดลวดเลย") และแจ้งว่า IN2 ต่อแบบ loopback อยู่แล้ว ก่อนรันแต่ละครั้งตรวจฝั่ง Mac แล้ว ไม่มี lock ค้าง ไม่มี process PRISM และไม่มี connection ไปบอร์ด

**ครั้งที่ 1 · 16:48:42–16:48:49 UTC** (`runs/20261218-164843-board-dry-lf0yimnp/`, agent 4354fb9f36f9a25d) หยุดด้วย ERROR `GenSetLoadMode: status 24` หลัง `rp_Init` เอาต์พุตไม่เคยเปิด (outputs_ever_enabled false) อ่านกลับปิดทั้ง 4 ครั้ง deadline armed lock ถูกลบแล้ว

**แก้ด้วย TDD** เพิ่มตัวเลือก `status` ใน fake rp ให้คืน error code ได้ แล้วเขียน 4 test ก่อนแก้ RED ด้วย error เดียวกับบอร์ดจริง
- status 24 (RP_NOTS) จาก set/get load mode ไม่ถือเป็น error บันทึกเป็น `not supported` พร้อมข้อความจาก `rp_GetError`
- dry ผ่านได้ ส่วน frame ถูกปฏิเสธก่อนเปิดเอาต์พุต เพราะระดับ DAC อาจเป็นสองเท่า (koff 2)
- ถ้า get อ่านได้ ค่าต้องเป็น Hi-Z ถ้าไม่ใช่ (เช่น 50 Ω) ให้ปฏิเสธ
- status อื่น เช่น 6 ยังหยุดเหมือนเดิม
- mutation 5 จุดถูกจับครบ unittest 94/94 OK, ruff ผ่าน, pyright 0 errors, preflight exit 2

**ครั้งที่ 2 · 16:53:02–16:53:08 UTC** (`runs/20261218-165302-board-dry-n17lg_b5/`, agent b6ea8bca7acc03d6) exit 0 ผล (วัดจากบอร์ด)
- `rp_GenSetLoadMode` และ `rp_GenGetLoadMode` ตอบ 24 "Command not supported" ทั้งสองช่อง
- readback ทั้งสองช่อง: waveform 7 (ค่า RP_WAVEFORM_ARBITRARY บนบอร์ดนี้), mode 1 burst, count 1, repetitions 1, init/last 0.0, use_last_sample false, freq 29.802322387695312 Hz, amp 0.05000000074505806 V, offset 0, trigger source 1 (internal), enabled false
- acquisition: averaging เปิด, decimation อ่านกลับ 256, trigger source อ่านกลับตรง AWG_PE, ring 8,388,608 samples ต่อช่อง write pointer เดินภายใน 0.1 s และไม่ fill เพราะไม่มี trigger
- cleanup: เอาต์พุตอ่านกลับปิด 4 ครั้ง ไม่มี signal ระหว่าง cleanup และ lock ฝั่ง Mac ถูกลบ

**ข้อจำกัด** readback เป็นค่าที่ librp จำไว้ ยังไม่ใช่หลักฐานจากสัญญาณ ยังไม่ได้ trigger จึงยังไม่รู้พฤติกรรมของ burst, trigger ร่วม และ trigger pointer ยังไม่รู้ว่า koff เป็น 1 หรือ 2 เอกสาร librp บอกว่าค่าเริ่มต้นเป็น Hi-Z แต่ยังไม่ยืนยันบนบอร์ด

**สถานะ** ยัง BLOCKED ถ้าจะส่งเฟรมบนชุดขดลวดต้องมีสามอย่าง: (1) ผู้ใช้อนุญาตส่งพร้อม `--vmax` (2) รายละเอียดสายปัจจุบัน ว่า OUT1/OUT2 ต่อผ่านอะไรไปขดลวด และ IN2 loopback มาจาก OUT ไหน ผ่าน pad กี่ dB (3) โค้ดตรวจแบบขดลวด ที่ตรวจเฉพาะ IN2 loopback และเริ่มด้วยแอมพลิจูดครึ่งหนึ่งเพื่อวัด koff ซึ่งยังไม่ได้เขียน

## 2026-12-18 · 16:55–17:10 UTC · ส่งจริงหนึ่งเฟรมเข้าขดลวด PRISM (OUT1 อย่างเดียว) และกราฟเทียบจำลอง

**การอนุญาต (จากเจ้าของใน session นี้)** ผู้ใช้สั่ง "ส่งจริง" และตอบคำถามเวลาประมาณ 16:56 UTC ว่าอนุญาต `--vmax 0.05` V และยืนยันว่าสายยังเป็นแบบรอบ C/D ของเช้านี้ คือ OUT1 → Y → ขดลวดส่ง ไม่มี pad 10 dB, Y → IN2 เป็น reference, IN1 = Donut, OUT2 ไม่ได้ต่อ การส่งผ่านขดลวดขัดกับ CLAUDE.md ที่ห้ามมีขดลวดในเส้นทาง แต่เจ้าของสั่งยกเว้นใน session นี้

**โค้ดที่เพิ่ม (TDD: test ทั้งหมด RED ก่อนแก้)**
- agent: field `outputs` เปิดเฉพาะช่องที่ขอ ตรวจรูปแบบก่อนโหลด rp ถ้าอ่าน load mode ไม่ได้ ให้ส่งได้เฉพาะเมื่อ 2 × แอมพลิจูด ≤ approved_vmax และบันทึก `worst_case_dac_peak_v`
- transport: `capture_coil_frame` แอมพลิจูด = vmax/2, outputs [1], post window 16,384 samples, ตัดสินจาก IN2
- CLI: `board frame --coil-wiring --vmax`
- fake rp: เพิ่ม `source` สำหรับสายขดลวด (IN2 เห็น OUT1)
- `tools/plot_coil_frame.py` วาดกราฟวัดจริงเทียบจำลอง
- unittest 105/105 OK, ruff ผ่าน, pyright 0 errors (radar_phase2, tests, tools), preflight exit 2, `hil --mock` exit 0, mutation ใหม่ 12 จุดจับได้ครบ

**รัน** 17:03:05–17:03:21 UTC `board frame --allow-board-code --coil-wiring --vmax 0.05` → `runs/20261218-170306-board-frame-2l2hwrgj/` exit 0 ก่อนรันไม่มี lock ค้าง ไม่มี process PRISM บน Mac หลังรันลบ lock แล้ว agent sha256 00fac732c07d169f…

**ผลที่วัดได้** (สเกล LV ปกติ ยังไม่สอบเทียบ)
- log: check OK → frame OK → off OK ทั้งสองช่องอ่านกลับปิด 4 ครั้ง ไม่มี warning และไม่มี signal ระหว่าง cleanup
- เปิดเฉพาะ OUT1 ตั้ง 0.025 V (template peak 0.769 จึงได้ setting peak 19.2 mV) DAC แย่สุด 0.05 V
- trigger pointer 9903 ตรงกันทั้งสองช่อง capture ใช้ 0.069 s
- written_after_trigger 32,769 ทั้งสองช่อง ที่ตั้งไว้ 32,768 จึงได้ dropped_samples 2 (ความหมายของ pointer คลาดไปหนึ่ง ไม่ใช่ข้อมูลหาย)
- IN2: guard ก่อนเฟรม 78 µV RMS, ในเฟรม 10.6 mV RMS, หลังเฟรม 156 µV burst จบเองจริง ความเหมือน 0.996 ที่ lag +2
- IN1: 0.19 / 6.5 / 0.23 mV ความเหมือน 0.805
- เกณฑ์ frame origin ±1 sample ไม่ผ่าน จึงได้ frame_origin_verified และ common_adc_dac_trigger เป็น False ส่วน finite_burst_complete และ board_timeout_armed เป็น True

**คำนวณจาก record** (`coil_frame_analysis.json`)
- IN2/แรงดันที่ตั้ง 0.78 V/V แบน 0.74–0.83 ตลอด 20–175 kHz delay จากความชันเฟส 1.98 samples (4.07 µs)
- IN1 0.17–0.60 ขึ้นกับความถี่ delay 2.50 samples IN1/IN2 median 0.69

**เทียบบอร์ดจำลอง** บอร์ดจำลองสมมุติ lag 0, pointer ตรง, IN2 1.76 V/V (0.88 × 2 สมมุติ) บอร์ดจริงต่างกันสามข้อ คือ lag +2, pointer +1 และระดับ 0.78 ระดับนี้แยก koff ออกจากโหลดของขดลวดไม่ได้ จึงยังไม่รู้ว่า librp คูณ 2 หรือไม่ กราฟอยู่ที่ `coil_frame_vs_sim.png`

**ยังไม่ได้ทดสอบ / blocker**
- ส่งเพียงหนึ่งเฟรม ยังไม่รู้ว่า lag +2 และ pointer +1 คงที่หรือไม่ ต้องส่งซ้ำ ≥ 20 เฟรม ถ้าคงที่จึงตัดสินใจกำหนด origin = trigger + ค่าคงที่ ซึ่งต้องบันทึกเป็นการเปลี่ยนการออกแบบ ไม่ใช่การลด guard
- ยังไม่ได้ทำ loopback ด้วยสาย 50 Ω และยังไม่ได้ส่ง OUT2
- สถานะ HIL ยังเป็น BLOCKED

## 2026-12-18 · 17:10–17:40 UTC · ส่งซ้ำ 20 เฟรมเข้าขดลวด, ค้นพบ phase ย่อย sample, คำถามเรื่องวัดเพดาน

**การอนุญาต** ผู้ใช้สั่ง "ทดสอบเลย" เพื่อตอบคำถามว่าจะเขียนคำสั่งส่งซ้ำ 20 เฟรมแล้วส่งจริงหรือไม่ ใช้แรงดันตั้ง 0.025 V, vmax 0.05 V และสายแบบรอบ C/D เดิม

**โค้ด (TDD)**
- `board frame --repeat N` (1..50) ส่งหลายเฟรมในหนึ่ง lock ถ้าเฟรมใดล้ม จะหยุดแล้วสั่ง off เสมอ และเก็บเฟรมที่ได้ก่อนหน้าไว้ record ซ้อนเป็น (N, 33024) มี summary `repeatability`
- agent: นับ `v1_sine_run.sh`, `v1_sine_set.py` และสคริปต์ `v1_*` / `mis_*` ใดๆ เป็นผู้ครอบครองบอร์ด ช่องโหว่นี้พบเพราะสคริปต์ใหม่ของ PRISM ไม่อยู่ในรายชื่อ (agent ใหม่ 7503f62bc2f4dffb ยังไม่ได้รันบนบอร์ด)
- เครื่องมือ: `tools/subsample_model.py` และ `tools/range_from_coil_frames.py` `plot_coil_frame.py` รองรับหลายเฟรมแล้ว
- ตรวจ: unittest 108/108, ruff, pyright 0 errors (radar_phase2, tests, tools), preflight exit 2 mutation ของ repeat 4/4 และของ occupant 4 กรณีจับได้ (RED ก่อนแก้)

**สิ่งที่ควรทำแต่พลาด** ก่อนรัน คำสั่งตรวจฝั่ง Mac พบ process ทดสอบของงานอื่น แต่ผมรวมการตรวจกับการรันไว้ในคำสั่งเดียว จึงไม่ได้หยุดดูก่อน ตรวจย้อนหลังแล้ว process เหล่านี้จบไปแล้ว ไม่มี TCP ไปบอร์ด และเป็นการทดสอบกับบอร์ดจำลองบน Mac ส่วน occupant check บนบอร์ดผ่านทั้ง 21 job ต่อไปจะตรวจแยกก่อนแล้วจึงรัน

**รัน** 17:13:03–17:15:22 UTC `board frame --repeat 20` → `runs/20261218-171304-board-frame-f4vipja3/` exit 0 log: check, frame ×20, off ทุก job OK ทุกเฟรมปิดและอ่านกลับได้ และลบ lock แล้ว

**วัดได้ (20 เฟรม)**
- trigger pointer สองช่องตรงกันทุกเฟรม และ burst จบเองทุกเฟรม (IN2 หลังเฟรม 0.11–0.16 mV RMS)
- integer lag ของ IN2 เป็น 2 ใน 16 เฟรม และ 1 ใน 4 เฟรม frame origin ผ่าน ±1 จึงผ่านแค่ 4/20 (ผ่านเฉพาะเฟรมที่ lag 1)
- written_after_trigger อยู่ระหว่าง 32,767–32,770 ที่ตั้งไว้ 32,768
- shape_corr ของ IN2 อยู่ระหว่าง 0.825–0.998

**คำนวณจาก record (ทฤษฎี: ZOH DAC + ADC เฉลี่ย 256 clock ที่ phase ต่างกันในแต่ละเฟรม)**
- offset ต่อเฟรมของ IN2 อยู่ระหว่าง 1.395–2.263 samples
- model fit residual 2.59% (สูงสุด 4.46%) ส่วน pure delay ได้ 9.76% (สูงสุด 18.97%)
- gain จริงหลังแยกผลนี้ออกเป็น 0.7743 ± 0.0136 V/V |H| ที่ 20 kHz อยู่ระหว่าง 0.727–0.735 แต่ที่ 175 kHz แกว่ง 0.37–0.79
- offset ของ IN1 กับ IN2 ไปด้วยกัน (corr 0.931, ผลต่าง std 0.114 samples) แต่ IN1 fit ไม่ดี (residual 23.4%) จึงยังบอกไม่ได้ว่าสองช่องใช้ phase เดียวกันจริง

**คำถามผู้ใช้: วัดระยะเพดานได้ไหม** ตอบว่าไม่ได้
- เพดานจริงต้องใช้ RF 5–45 MHz และสายอากาศ ซึ่งโครงการห้าม
- บนบอร์ดนี้เป็นขดลวด near-field ที่ 20–176 kHz สัญญาณไม่ได้เดินทางไปสะท้อนจากเพดาน
- HIL ที่วางแผนไว้ก็เป็นเพียง echo สังเคราะห์ผ่านสาย

ใช้ dechirp/transform ของ `radar_phase2.core` คำนวณกับ record จริง (ไม่ได้ส่ง echo):
- A: เมื่อใช้ waveform ในซอฟต์แวร์เป็น reference ยอดอยู่ที่ 2.22 ± 0.33 m (1.57–2.57) ซึ่งตกในช่วงค้นหาเพดาน 2–2.5 m ทั้งที่ไม่มี echo เลย เป็น "เพดานปลอม" จาก latency ของบอร์ด
- B: เมื่อเทียบ IN1 กับ IN2 ได้ 0.38 ± 0.38 m ยังสรุปไม่ได้ เพราะ IN1 เป็นขดลวด
- สเกล 1 sample = 1.199 m และความละเอียดระยะ 3.75 m

กราฟอยู่ที่ `range_from_frames.png` และ `coil_frame_vs_sim.png` ในโฟลเดอร์ run

**ข้อสรุปสำหรับ HIL**
- ห้ามใช้ trigger เป็นจุดศูนย์เวลา ต้องใช้ช่องที่วัดจริงผ่าน chain เดียวกันเป็น reference ซึ่ง `analyze` ทำอยู่แล้วด้วย dechirp(in1, in2)
- ต้องพิสูจน์ด้วย loopback สองช่องว่าสองช่องมี phase เดียวกัน
- เกณฑ์ origin ±1 จาก trigger จะไม่ผ่านราว 80% ของเฟรม ต้องเปลี่ยนการออกแบบเป็น origin จาก reference ที่วัดได้ ยังไม่ได้แก้ guard
- สถานะยัง BLOCKED

## 2026-12-18 · 17:26 UTC · การตัดสินใจของเจ้าของ: อนุญาตแพร่คลื่น RF

ผู้ใช้ (เจ้าของโครงการ) แจ้งว่า "เป็นการทดลองในห้องปิด กำลังส่งต่ำ แพร่คลื่นได้เลย" หลังจากผมตอบว่าการวัดเพดานจริงต้องใช้ RF 5–45 MHz ผ่านสายอากาศ ซึ่ง CLAUDE.md ห้ามไว้ ("ห้าม RF … antenna" และ "ห้ามส่ง chirp 5–45 MHz จริง") การตัดสินใจนี้ยกเว้นข้อห้ามสองข้อนั้นใน session นี้ ยังไม่ได้แก้ CLAUDE.md ส่วนเรื่องอื่นยังใช้เหมือนเดิม ได้แก่ lock, ตรวจ MAC, ต้องอนุญาต TX พร้อม `--vmax` ทุกครั้ง, ปิดเอาต์พุตแล้วอ่านกลับ และระบุชนิดของตัวเลข

ข้อจำกัดทางฟิสิกส์ที่แจ้งผู้ใช้ (ทฤษฎีจาก `radar_phase2.core`)
- ความละเอียดระยะ c/2B = 3.75 m กว้างกว่าระยะเพดาน 2–2.5 m คู่ควบตรง TX→RX ที่ราว 0 m จะซ้อนกับ echo ของเพดาน จึงต้องวัดแบบผลต่าง
- โหมด real-time ใช้ template เดียวกัน เปลี่ยนเฉพาะ decimation 1 และ table rate 7,629.39 Hz ที่ decimation 1 ไม่มีการเฉลี่ย 256 clock ซึ่งน่าจะตัด jitter ย่อย sample ที่พบออกไป แต่ยังต้องยืนยันบนบอร์ด

ยังไม่ได้ส่ง RF รอรายละเอียดสายอากาศ, vmax และวิธีวัดจากผู้ใช้

**17:28 UTC · คำตอบของผู้ใช้ (บันทึกตามที่เลือก)**
- สายอากาศ: ใช้ขดลวดชุดเดิม (OUT1 → Y → ขดลวดส่ง + IN2, IN1 = Donut)
- vmax RF 0.05 V จึงตั้งจริง 0.025 V
- วิธี: ยิงดูก่อนหนึ่งชุด (สำรวจ ยังไม่ใช่การวัดระยะเพดาน)
- CLAUDE.md: อนุญาตเฉพาะ session นี้ ไม่แก้ไฟล์
- ผู้ใช้ปฏิเสธ dialog ภาษาอังกฤษและขอภาษาไทย บันทึกเป็น memory แล้ว

## 2026-12-18 · 17:20–17:50 UTC · ส่ง RF 5–45 MHz จริงหนึ่งชุด (20 เฟรม) ผ่านขดลวดเดิม

**การอนุญาต** ตามคำตอบข้างบน: แพร่คลื่นในห้องปิด ใช้ขดลวดเดิม, vmax 0.05 V และยิงสำรวจหนึ่งชุด

**โค้ด (TDD)**
- agent: job field `decimation` รับเฉพาะ 256 หรือ 1 และตรวจก่อนโหลด rp ที่ decimation 1 table rate เป็น 7,629.39 Hz จึงเล่น template เดิมที่ 125 MS/s
- transport: `capture_coil_frame(decimation=)`
- CLI: `board frame --rf` บันทึก `radiates`, `band_hz` และ `decimation`
- เครื่องมือทั้งสามอ่าน decimation จาก status เครื่องมือระยะมีแผงค่าเฉลี่ยแบบ coherent และสเปกตรัมสัญญาณรบกวนของ IN1 เมื่อ decimation 1
- ตรวจ: test 114/114 OK, ruff และ pyright 0 errors ทดลองทำ guard ใหม่พัง 5 จุด จับได้ครบ

**ก่อนรัน (ตรวจแยกจากการรันตามที่สัญญาไว้)** ไม่มี lock ค้าง ไม่มี TCP ไปบอร์ด และ en5 ปกติ มี process ทดสอบของงานอื่นที่ใช้บอร์ดจำลอง ไม่ได้แตะบอร์ด A

**รัน** 17:32:31–17:34:32 UTC `board frame --rf --repeat 20` → `runs/20261218-173232-board-frame-bsjk5war/` exit 0 agent 618bafe35d0f43b2 (มี occupant check แบบใหม่) ทั้ง 22 job OK ปิดและอ่านกลับได้ทุกเฟรม และลบ lock แล้ว

**วัดได้**
- decimation อ่านกลับ 1 trigger pointer สองช่องตรงกันทุกเฟรม และ burst จบเองทุกเฟรม (IN2 หลังเฟรม 0.88 mV RMS)
- ระดับ IN2 (std ratio) 2.956 ± 0.0008
- written_after_trigger อยู่ระหว่าง 32,768–32,771
- IN1 ก่อนเฟรมและหลังเฟรมมีสัญญาณรบกวน 3.75 / 2.88 mV RMS ส่วน IN2 มี 0.59 / 0.88 mV
- lag จากการค้น ±8 = 4 แต่ shape_corr 0.009 จึงใช้ค่านี้ไม่ได้ เกณฑ์ origin ±1 ผ่าน 0/20

**คำนวณจาก record**
- delay ของ IN2 จากความชันเฟส 39.766 ± 0.0007 samples (318 ns) คงที่ทุกเฟรม ต่างจาก decimation 256 ที่แกว่ง 1.3–2.1 samples
- |H2| อยู่ระหว่าง 0.68–11.6 มี resonance ที่ราว 20.5 MHz
- เฉลี่ย 20 เฟรมแบบ coherent: IN1 มี SNR median ต่อ bin 24.8 dB (163/164 bin > 10 dB) |H1| median 0.018 มียอดราว 14, 20–23 MHz และ 5.6 MHz ซึ่งตรงกับสัญญาณรบกวน
- เส้นสัญญาณรบกวนของ IN1 อยู่ที่ 0.58, 0.92, 2.99, 5.31–6.35 MHz (สอดคล้องกับ AM และคลื่นสั้น 49 m)

**ผลระยะ** (ใช้ dechirp/transform ของ core)
- A: ใช้ template เป็น reference ได้ 50.16 ± 0.002 m ซึ่งคือ latency ของบอร์ด
- B ต่อเฟรม: จมในสัญญาณรบกวน
- B เฉลี่ย 20 เฟรม: ได้ยอดกว้างราว 10 m แบนราบในช่วง −6…8 m (ยอดที่ 0.47 m ไม่มีความหมายเป็นระยะ) เพราะขดลวดผ่านแค่ย่านแคบ แบนด์วิดท์ใช้งานจริงเหลือไม่กี่ MHz ความละเอียดระยะจึงเหลือหลายสิบเมตร
- ไม่เห็นเพดาน ซึ่งเป็นไปตามที่คาดไว้

**ข้อสรุป**
- ที่ decimation 1 ฮาร์ดแวร์มีเวลาที่แน่นอน (latency คงที่ 318 ns) จึง calibrate ครั้งเดียวได้ และ jitter ที่พบเป็นผลของ decimation 256 กับการเฉลี่ย
- การวัดเพดานจริงต้องใช้สายอากาศที่แพร่คลื่นได้ในย่าน 5–45 MHz และวิธีวัดผลต่าง ขดลวดชุดนี้ทำไม่ได้
- สถานะ HIL ยัง BLOCKED

## 2026-12-18 · 17:45–18:05 UTC · ย้ายข้อมูลบอร์ดออกจาก repo สาธารณะ

ผู้ใช้สั่ง push ขึ้น `theerayutbo/RedPitaya-radar` ซึ่งเป็น repo สาธารณะ แล้วขอให้เอาส่วนที่เป็นความลับออก โดยเลือกทุกกลุ่ม และให้เขียน commit แรกใหม่แล้ว force push

**โค้ด (TDD)**
- ตัวตนบอร์ด (IP, interface, hostname, eth0 MAC) และ known_hosts ย้ายไปไว้ใน `board_a.env` ในเครื่อง ไฟล์นี้อยู่ใน .gitignore ส่วนตัวอย่างอยู่ใน `board_a.env.example`
- `board_transport.load_board` อ่านไฟล์นี้ (ตัวแปร environment ชนะ) ถ้าค่าขาดจะหยุดก่อนติดต่อบอร์ด
- agent ไม่มีตัวตนฝังไว้แล้ว ทุก job ต้องระบุ `board: {host, mac}` และ agent ปฏิเสธเมื่อไม่ระบุหรือไม่ตรง
- `Check-Board-A.command` และ probe อ่าน board_a.env
- test ใช้ตัวตนทดสอบ (rp-test-a, MAC แบบ locally administered) ผ่าน 121/121

**เอกสาร** ตัดตำแหน่งไฟล์ askpass, รายละเอียดการยืนยันตัวตนและการตั้งค่า sshd, ตัวเลขและ path ของข้อมูล bench ที่ยังไม่เผยแพร่, ชื่องานของ session อื่น, IP/MAC/hostname ของบอร์ดทั้งสองตัว

**ยังไม่ได้ทดสอบบนบอร์ดจริง** `Check-Board-A.command` แบบใหม่ (ping + ARP) ผ่านเวลา 17:50 UTC ส่วน `board check` ด้วยโค้ดใหม่ยังไม่ได้รัน เพราะตอนนั้น `~/Projects/.rp-board-lock` ถูกงาน PRISM ถือไว้และกำลังใช้บอร์ด A จึงไม่ได้ติดต่อบอร์ด

## 2026-12-18 · 18:10–18:20 UTC · ชุดทดสอบซ้ำบนบอร์ด (smoke) ด้วยโค้ดที่อ่าน board_a.env

ผู้ใช้สั่งให้เตรียมการทดสอบต่อไปใน repo และทดสอบบนบอร์ดได้เลย ใช้การอนุญาตเดิมของ session นี้ (vmax 0.05 V, สายขดลวดแบบรอบ C/D, RF ในห้องปิด) ยังไม่ลบหรือสร้าง repo ใหม่ตามที่ผู้ใช้บอก

**เตรียม**
- `tools/smoke_summary.py` เทียบผลของ run แต่ละแบบกับค่าที่วัดวันนี้ ทดลองกับ run เดิมได้ ALL PASS ส่วน dry ที่ล้มตอน 16:48 ได้ DIFF ตามที่ควร
- `tools/board-smoke.command --vmax V [--repeat N] [--rf] [--dry-run]` ตรวจฝั่ง Mac ก่อน (lock และการเชื่อมต่อไปบอร์ด) แล้วรัน check → dry → frame (→ rf) และหยุดเมื่อขั้นใดไม่ผ่าน
- ปรับ README ส่วนที่ล้าสมัย (หัวข้อ, load mode, ชื่อ API, ผู้ครอบครอง) และเพิ่มข้อ 0 "ทดสอบต่อไป" ใน HIL_NEXT_STEPS

**ก่อนรัน (18:10 UTC)** lock ว่าง ไม่มีการเชื่อมต่อไปบอร์ด มี test แบบออฟไลน์ของงานอื่นรันบน Mac (ใช้ข้อมูลที่บันทึกไว้และ server จำลองบน localhost) ไม่ได้แตะบอร์ด

**รัน 18:12:30–18:13:36 UTC** `tools/board-smoke.command --vmax 0.05 --repeat 3 --rf` ทุกขั้น exit 0 ผลอยู่ที่ `runs/20261218-181232-board-check-…`, `…181237-board-dry-…`, `…181243-board-frame-…` (ยืดเวลา 3 เฟรม) และ `…181310-board-frame-…` (RF 3 เฟรม) หลังรันลบ lock แล้ว ทุกเฟรมปิดเอาต์พุตและอ่านกลับได้ และเปิดเฉพาะ OUT1
- ยืนยันว่าโค้ดที่อ่านตัวตนจาก board_a.env ทำงานบนบอร์ดจริง
- RF: delay ของ IN2 39.767 samples (ต่างจาก 17:32 UTC 0.001) ระดับ 2.961 ตรงกับครั้งก่อน
- ยืดเวลา: delay ของ IN2 อยู่ระหว่าง 1.182–2.004 samples เฟรมหนึ่งต่ำกว่าเกณฑ์ 1.25 ที่ตั้งจาก 20 เฟรมแรก จึงได้ DIFF ตรวจด้วย model แล้วได้ offset 1.27–2.00 และ gain หลังแยกผล 0.7743 ± 0.018 เท่ากับครั้งก่อน (0.7743) จึงเป็น phase ย่อย sample แบบสุ่มที่ตกต่ำกว่าเดิม ไม่ใช่ความผิดปกติ **ปรับเกณฑ์หลังเห็นผล** เป็น 1.1–2.4 (กว้างหนึ่ง sample ตาม model) และเขียนเหตุผลไว้ในโค้ด หลังปรับได้ ALL PASS

## 2026-12-19 · Phase 3B · ตัวตรวจจับการเคลื่อนไหวและ AXI DMA

เพิ่มโหมด stream ใน agent สำหรับ OUT1 ผ่าน Y ไป TX และ IN2 ส่วน IN1 รับจาก Donut อ่านข้อมูลก่อนเก็บครบทั้งรอบ มีลำดับเฟรมและการตรวจ pointer ข้ามขอบบัฟเฟอร์ ใช้การออกแบบ DMA ของ PRISM ตามเอกสารใน repo โดยไม่มีไฟล์ mis_stream.py จากเครื่องเดิม

รันเดโม 180 เฟรมตามเวลา มี 45 เฟรมแรกเก็บค่าพื้นฐาน พบช่วง MOVING สองช่วง คั่นด้วย OFFSET แล้วกลับมา QUIET เวลาประมวลผล p95 บนเครื่องทดสอบประมาณ 1.85 ms ต่อเฟรม การใช้ระยะย้อนหลัง 3 เฟรมพลาดการเปลี่ยนแปลงที่ช้าลงในเดโม 210 เฟรม จึงปรับเป็น 4 เฟรมและเพิ่ม regression test ค่านี้ปรับจากข้อมูลจำลอง

ผ่าน 143 tests ในโหมดออฟไลน์ รวมการส่งผ่าน binary pipe ระหว่าง process, บอร์ดจำลอง, การตัดการเชื่อมต่อ, timeout, reference หาย, การอ่านข้ามขอบ ring และ replay โดยจำกัด BLAS หนึ่งเธรด ไม่มีการติดต่อ Board A หรือจ่ายสัญญาณจริง ยังต้องยืนยันว่า OS รองรับ burst หลายคาบ การอ่าน AXI ระหว่างเขียน อัตราส่งผ่าน SSH และความไวต่อมือจริง ดู [คู่มือทดสอบ](docs/NEMS-LIVE.md)
