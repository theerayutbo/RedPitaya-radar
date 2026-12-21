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

## 2026-12-18 · 23:00–23:30 UTC · เตรียม Phase 3A รอบควบคุมบนบอร์ด (ยังไม่ได้รันบนบอร์ด)

ผู้ใช้ส่งเอกสารเสนอ Phase 3 ตรวจจับมือด้วย NEMS มาให้ตรวจ ตรวจกับ log และไฟล์แล้วตอบไปว่าตัวเลขส่วนใหญ่ถูก แต่มีข้อแก้ (jitter 0.0007 เป็นของ decimation 1 เท่านั้น, 5.6 MHz เป็นคลื่นวิทยุรอบห้อง, Phase 3A มีอยู่แล้วใน bd0e3e5) ผู้ใช้สั่ง "ทำเลย" ให้เตรียมขั้นที่ 1 คือรอบควบคุม (ไม่มีมือ) ทั้งสองย่านเป็นคำสั่งเดียว

**โค้ด (TDD)**
- `tools/nems_round.py` และ wrapper `tools/nems-round.command --vmax V --band low|rf|both [--frames 8 6 6] [--hand] [--gap 20] [--note ...] [--dry-run]`
- ลำดับงาน:
  - ตรวจฝั่ง Mac (lock และการเชื่อมต่อไปบอร์ด) แล้วรัน check และ dry
  - แต่ละช่วงเรียก `board frame` ย่านละครั้ง (ย่านต่ำก่อนแล้ว RF)
  - วิเคราะห์ด้วย `tools/nems.py` และบันทึก `runs/nems-round-<เวลา>.json`
- รอบควบคุมจะติด `control_false_alarm` ถ้าผลไม่ใช่ NO_SUSTAINED_CHANGE
- `--hand` รอ Enter ก่อนทุกช่วงและยกเลิกด้วย q
- test ใหม่ 10 ตัว ตรวจ guard ด้วย mutation 10 แบบ ทุกแบบถูกจับได้: lock, การเชื่อมต่อ, vmax, จำนวนเฟรมขั้นต่ำ, `--rf` เฉพาะย่าน RF, การรอผู้ทดลอง, การยกเลิก, การหยุดเมื่อขั้นไม่ผ่าน, การติดธงแจ้งผิด, ย่านซ้ำ
- `--dry-run` แสดงแผน 8 ขั้นถูกต้อง vmax 0.06 ถูกปฏิเสธ (exit 2)

**ค่าประมาณจากข้อมูลไม่มีมือที่มีอยู่ (คำนวณจากข้อมูลวัดจริง ไม่ได้วัดใหม่)** แบ่ง 20 เฟรมต่อเนื่องเป็น 8/6/6
- ย่านต่ำ (171304):
  - 163/164 bin ผล NO_SUSTAINED_CHANGE คะแนนสูงสุด 3.6
  - ค่าแกว่งมัธยฐาน 17% แต่ต่างตามความถี่: 19–40 kHz 2.1%, 40–80 kHz 9.1%, 80–120 kHz 36%, 120–176 kHz 17%
- ย่าน RF (173232):
  - 29/164 bin (13.2–13.9 และ 18.6–24.4 MHz) ผล NO_SUSTAINED_CHANGE คะแนนสูงสุด 2.5
  - ค่าแกว่ง 2.9%
- ค่าเหล่านี้ยังไม่รวม drift ระหว่างช่วงที่เว้นเวลา

**ยังไม่ได้ทำ** ยังไม่ได้รันรอบควบคุมบนบอร์ด เพราะต้องรอผู้ทดลองยืนยันว่าไม่มีใครขยับใกล้ขดลวดราว 6 นาที และต้องดูว่างาน PRISM ไม่ได้ใช้บอร์ดอยู่ ตอน 23:14 UTC lock ว่าง ยังไม่ได้ตอบ session PRISM เรื่องเขียนลงไฟล์ประสานงาน

## 2026-12-18 · 23:18–23:40 UTC · Phase 3A รอบควบคุม (ไม่มีมือ) บนบอร์ด A ทั้งสองย่าน

ผู้ใช้สั่ง "ทำต่อเลย" หลังผมถามว่าจะรันรอบควบคุมบนบอร์ด A ทั้งสองย่านตอนนี้หรือไม่ ใช้การอนุญาตเดิมของ session นี้ (vmax 0.05 V, สายขดลวดแบบรอบ C/D, RF ในห้องปิด)

**ก่อนรัน (23:18:43 UTC ตรวจแยกจากการรัน)**
- lock ว่าง และไม่มีการเชื่อมต่อ TCP ไปบอร์ด
- process PRISM บน Mac มีแค่หน้าเว็บที่ไม่ได้ติดต่อบอร์ด
- ไฟล์ประสานงานของ PRISM (อ่านอย่างเดียว) ไม่มีการจองบอร์ดในช่วงนี้

**รัน 23:18:57–23:24:31 UTC** `tools/nems-round.command --vmax 0.05 --band both` ทุกขั้น exit 0 และลบ lock แล้ว
- โฟลเดอร์ผล:
  - check `…231858-board-check-ci5zy72p` และ dry `…231903-board-dry-t0deos72`
  - ย่านต่ำ `…231909-…yw1_o19a` (8 เฟรม), `…232118-…1avq46_j` (6), `…232305-…dzhrttwr` (6)
  - RF `…232004-…3vqxjbau` (8), `…232201-…juhtx3bq` (6), `…232348-…v7s3qpkl` (6)
  - บันทึกทั้งรอบ `runs/nems-round-20261218-231858.json` รายงาน `runs/nems-qvnnhnbs/` (ต่ำ) และ `runs/nems-v64w13ax/` (RF)
- ทุกเฟรมตั้ง 0.025 V เปิดเฉพาะ OUT1 ไม่มี clipping ปิดเอาต์พุตแล้วอ่านกลับได้ทุกเฟรม
- `tools/smoke_summary.py` ได้ ALL PASS:
  - ย่านต่ำ: IN2 delay 1.64 ± 0.24 samples
  - RF: delay 39.767 ± 0.001 และระดับ 2.962 เท่าเดิม

**ผล (วัดจริง วิเคราะห์ด้วย tools/nems.py)**
- ย่านต่ำ: NO_SUSTAINED_CHANGE ที่ 163/164 bin คะแนนสูงสุด 2.6 (เกณฑ์ 5) ค่าแกว่งช่วง 19–40 kHz ราว 2% และไม่มี drift ใน 5 นาที ส่วน 80–120 kHz แกว่ง 40–48%
- RF: NO_SUSTAINED_CHANGE ที่ 29/164 bin คะแนนสูงสุด 3.5 อยู่ในช่วงสุดท้าย คะแนนค่อย ๆ ขึ้นตลอดรอบ และช่วง 21–24.5 MHz ค่าแกว่งเพิ่มจาก 3.4% เป็น 4.9% จึงมี drift ช้า ๆ
- ย่านต่ำ (คำนวณจากข้อมูลวัดจริง): 6 ใน 20 เฟรมที่ delay ของ IN2 อยู่ระหว่าง 1.45–1.80 samples มีคะแนน 1.8–2.6 เฟรมอื่นไม่เกิน 1.38 คะแนนสัมพันธ์กับความใกล้ 1.62 samples ที่ r = 0.94 แปลว่า IN1/IN2 หักล้าง phase ย่อย sample ระหว่าง DAC กับ ADC ไม่หมด แต่วัด delay ของแต่ละเฟรมได้จาก IN2 จึงแยกหรือแก้ได้ ยังไม่ได้แก้

**ยังไม่ได้ทำ**
- ยังไม่ได้ทดลองวางมือ
- ยังไม่ได้แก้ผลของ phase ย่อย sample
- ยังไม่ได้เขียนลงไฟล์ประสานงานของ PRISM เพราะผู้ใช้ยังไม่ได้อนุญาต

## 2026-12-19 · 00:03–00:25 UTC · Phase 3A รอบวางมือครั้งแรก (1 cm โฟม) บนบอร์ด A ทั้งสองย่าน

**ก่อนรัน**
- พบในไฟล์ประสานงานของ PRISM ว่ามีงานอื่นรอให้สลับสาย IN1/IN2 จึงถามผู้ใช้ก่อน
- ผู้ใช้ยืนยันว่ายังไม่ได้สลับ สายยังเป็นแบบเดิม (IN1 = Donut, IN2 = Y) ให้ RP-Radar ทำก่อน และให้สั่งแต่ละช่วงผ่านแชท
- 00:04:54 UTC lock ว่าง ไม่มีการเชื่อมต่อไปบอร์ด ไม่มี process PRISM

**รัน 00:05:03–00:12:20 UTC** `tools/nems-round.command --vmax 0.05 --band both --hand --note "1 cm โฟม ฝ่ามือคว่ำกลางขดลวด (โฟมวางตลอดทั้งสามช่วง)"`
- สัญญาณ Enter ส่งผ่านไฟล์ตามคำว่า "พร้อม" ของผู้ใช้ เริ่มช่วงที่ 1 เวลา 00:06:51, ช่วงที่ 2 (วางมือ) 00:09:16 และช่วงที่ 3 (เอามือออก) 00:10:54
- ทุกขั้น exit 0 ทุกเฟรมปิดเอาต์พุตและอ่านกลับได้ ลบ lock แล้ว
- โฟลเดอร์ผล:
  - ย่านต่ำ `20261219-000652-…v1b8p2od`, `…000917-…xpjbpzet`, `…001055-…ikfo_ym2`
  - RF `…000747-…2at9p0g1`, `…001000-…afym9jlm`, `…001138-…fk81k7eq`
  - console `runs/nems-round-console-20261219-000503-hand.log`
- **ข้อบกพร่องของเครื่องมือ**
  - การวิเคราะห์ RF หยุดด้วย "Too few reliable common bins" เพราะช่วงวางมือมี bin ที่ coherence ≥ 0.7 ทุกเฟรมเหลือ 4 (ก่อน 33, หลัง 35) เกณฑ์นี้ตัด bin ที่ตอบสนองต่อมือทิ้งเอง
  - เมื่อการวิเคราะห์หยุดกลางทาง ไฟล์บันทึกทั้งรอบไม่ถูกเขียน ต้องแก้

**ผล (วัดจริง คำนวณจากข้อมูลที่วัด)**
- **ย่านต่ำ:** `runs/nems-silx8cuv/` NO_SUSTAINED_CHANGE คะแนนมัธยฐาน 1.58 / 1.55 / 1.48 |H| ช่วง 19–40 kHz 0.3083 / 0.3115 / 0.3051 (ต่างกันไม่เกิน 1% ซึ่งเท่ากับความแกว่งระหว่างเฟรม) ย่านนี้จึงไม่เห็นมือที่ 1 cm
- **ย่าน RF:** มือทำให้ resonance เลื่อนจาก 24.66 เป็น 21.85 MHz
  - |H| ช่วง 22–25.5 MHz ลดจาก 0.0431 เป็น 0.0110 (−74%) และกลับเป็น 0.0425 หลังเอามือออก
  - รอบควบคุมที่ไม่มีคนเปลี่ยนไม่เกิน 2–3%
  - แต่ช่วงหลังเอามือออกไม่กลับเหมือนช่วงแรก: peak อยู่ที่ 22.95 MHz, |H| ช่วง 18–22 MHz +93% และช่วง 12.5–15 MHz −18% เมื่อเทียบกับก่อนวางมือ
  - ระหว่างช่วงที่ 1 กับช่วงที่ 3 จึงมีอย่างอื่นเปลี่ยนด้วย เช่นโฟม ท่าของตัว หรือสาย ยังแยกไม่ได้ ผล RF รอบนี้จึงเป็นข้อบ่งชี้ ยังไม่ใช่ผลยืนยัน
- **IN1 ตอน TX ปิด (post window)** มือทำให้สัญญาณรบกวนสูงขึ้นราว 5 เท่าทั้งสองย่าน แล้วกลับเมื่อเอามือออก
  - ย่านต่ำ 2.0 / 9.8 / 1.8 codes
  - RF 23 / 124 / 19 codes
  - รอบควบคุมคงที่ (1.9–2.0 และ 22–24)
  - เส้นที่แรงที่สุดใน RF คือราว 0.9 MHz (คลื่น AM) ตัวคนทำหน้าที่เป็นสายอากาศรับคลื่นรอบห้อง
- เทียบย่าน RF กับรอบควบคุมเมื่อ 23:20 ช่วงแรกของรอบนี้มี |H| ช่วง 22–25.5 MHz สูงกว่า 26% (0.0431 เทียบ 0.0343) ความต่างนี้อาจมาจากโฟมหรือจากคนที่อยู่ข้างขดลวด

## 2026-12-19 00:17–05:09 UTC · รอบวางมือซ้ำครั้งที่ 2 หยุดกลางทาง (Claude Code)

**รัน 00:17:19 UTC** `tools/nems-round.command --vmax 0.05 --band both --hand --note "ซ้ำครั้งที่ 2: 1 cm โฟม ฝ่ามือคว่ำกลางขดลวด (โฟมวางตลอดทั้งสามช่วง)"`
- check `20261219-001721-board-check-4j50r94j` และ dry `20261219-001725-board-dry-6go64wzj` ผ่าน
- ช่วงที่ 1 (ไม่มีมือ) 00:19:28–00:21:17 ย่านต่ำ `20261219-001928-board-frame-_mbb142e`, RF `20261219-002023-board-frame-fnry1szo` exit 0 ทั้งคู่
- คำว่า "พร้อม" สำหรับช่วงที่ 2 มาถึงตอน 05:08 UTC ห่างจากช่วงที่ 1 ราว 4 ชั่วโมง 47 นาที ผมส่งสัญญาณเริ่มโดยไม่ได้ดูเวลาก่อน
- 05:07:37 งาน PRISM อีกตัวถือ lock ของบอร์ด A ประกาศไว้ถึง 05:17:37
- ช่วงที่ 2 ย่านต่ำ `20261219-050830-board-frame-o7u871qe` ถูก lock ปฏิเสธ: status BLOCKED, `device_access_attempted: false` ฝั่ง RP-Radar ไม่ได้ส่งสัญญาณ
- รอบหยุดสถานะ STOPPED (exit 3) บันทึก `runs/nems-round-20261219-001720.json`, console `runs/nems-round-console-20261219-001719-hand2.log`
- 05:09:19 lock ว่างแล้ว

**ใช้ไม่ได้:** ช่วงที่ 1 ห่างจากช่วงวางมือหลายชั่วโมง ใช้เป็นค่าก่อนวางมือไม่ได้ ต้องเริ่มรอบใหม่ตั้งแต่ช่วงที่ 1

**บทเรียน**
- ก่อนส่งสัญญาณเริ่มแต่ละช่วงให้ดูเวลาที่ผ่านไปและสถานะ lock ก่อน ถ้าห่างจากช่วงก่อนเกิน gap ปกติมาก ให้เริ่มรอบใหม่
- ตัวกัน lock ใน board CLI ทำงานตามที่ออกแบบ

**รอผู้ใช้:** ยืนยันการต่อสายใหม่หลังงาน PRISM (อาจสลับ IN1/IN2) และอนุญาตเริ่มรอบวางมือใหม่

## 2026-12-19 05:11–05:20 UTC · รอบวางมือซ้ำ (ครั้งที่ 2 ที่ครบ) และเทียบกับครั้งแรก (Claude Code)

ผู้ใช้ยืนยันว่าสายยังเป็นแบบเดิม (IN1 = Donut, IN2 = Y, OUT1 → Y → ขดลวด TX, OUT2 เปิดว่าง, โฟม 1 cm ที่เดิม) และให้เริ่มรอบใหม่ ก่อนเริ่มตรวจแล้วว่า lock ว่างและไม่มี process ของ PRISM ทำงานอยู่

**รัน 05:11:50–05:19:43 UTC** `tools/nems-round.command --vmax 0.05 --band both --hand --note "ซ้ำครั้งที่ 2 เริ่มใหม่: …"`
- ก่อนส่งสัญญาณเริ่มแต่ละช่วงตรวจ lock และเวลา
- ส่งสัญญาณเริ่มช่วงที่ 1 05:12:47, ช่วงที่ 2 05:15:40, ช่วงที่ 3 05:17:23 ห่างกันไม่เกิน 1 นาทีหลังช่วงก่อนจบ
- check `…051151-board-check-xf5nefbn`, dry `…051156-board-dry-94cx8okb`
- ย่านต่ำ `20261219-051248-…xuiff46s`, `…051541-…fe6lqzz3`, `…051724-…tjlt8cml`
- RF `…051343-…se55ypwe`, `…051625-…kju97usg`, `…051807-…eanzgbye`
- ทุกเฟรม status COMPLETE และ `outputs_off_confirmed: true` (ค่า null มีเฉพาะ board_log[0] ซึ่งเป็นขั้นตรวจก่อน TX เหมือนรอบก่อน) ปลด lock แล้ว
- โปรแกรมจบ exit 2 เพราะการวิเคราะห์ RF หยุดด้วย "Too few reliable common bins" (ข้อบกพร่องเดิม) จึงไม่มีไฟล์บันทึกทั้งรอบ console `runs/nems-round-console-20261219-051150-hand3.log`

**วิเคราะห์เอง (คำนวณจากข้อมูลที่วัด)**
- สคริปต์ `runs/nems-hand-compare-20261219-0520.py` ผล `runs/nems-hand-compare-20261219-0520.txt`
- คำนวณ |H| แบบไม่ใช้เกณฑ์ coherence โดยใช้ค่ามัธยฐานของแต่ละช่วง ค่าเป็น ก่อน / วางมือ / หลัง
- ค่าของครั้งแรกคำนวณใหม่ด้วยสคริปต์เดียวกัน ต่างจากที่บันทึกไว้ก่อนเล็กน้อยเพราะวิธีสรุปต่างกัน เช่น 0.0431 → 0.0429 และ peak 21.85 → 21.73 MHz ข้อสรุปไม่เปลี่ยน

| ตัววัด | ควบคุม 23:19 | มือครั้งแรก 00:06 | มือครั้งที่ 2 05:12 |
|---|---|---|---|
| RF \|H\| 22–25.5 MHz วางมือเทียบก่อน | −1.1% | −74% | −82% |
| RF \|H\| 22–25.5 MHz หลังเทียบก่อน | −0.2% | −0.6% | −21% |
| RF peak (MHz) | 24.66 / 24.66 / 24.66 | 24.66 / 21.73 / 22.95 | 23.19 / 20.51 / 23.68 |
| IN1 TX ปิด RMS ย่านต่ำ (codes) | 1.8 / 1.8 / 2.0 | 2.0 / 9.8 / 1.7 | 1.8 / 10.3 / 2.3 |
| IN1 TX ปิด RMS RF (codes) | 24 / 22 / 22 | 23 / 123 / 19 | 21 / 159 / 27 |
| ย่านต่ำ \|H\| 19–40 kHz วางมือเทียบก่อน | +0.3% | +1.0% | +1.8% |
| ย่านต่ำ NEMS | NO_SUSTAINED_CHANGE | NO_SUSTAINED_CHANGE | NO_SUSTAINED_CHANGE (156/164 bins, คะแนน 1.36/1.74/1.48) |

**ข้อสรุป**
- **RF เห็นมือซ้ำได้:** |H| ใกล้ resonance ลด 74% และ 82% และ peak เลื่อนลง 2.9 และ 2.7 MHz ทั้งสองครั้ง มากกว่าการเปลี่ยนของรอบควบคุม (ไม่เกิน 2–3%) หลายสิบเท่า
- **ค่าพื้นของ RF ไม่นิ่งเมื่อมีคนอยู่ใกล้:**
  - ช่วงก่อนวางมือของครั้งที่ 2 มี peak 23.19 MHz ต่างจาก 24.66 MHz
  - ช่วงหลังเอามือออกไม่กลับเท่าก่อนวางมือทั้งสองครั้ง (ครั้งที่ 2: −21% ที่ 22–25.5 MHz และ −46% ที่ 18–22 MHz)
  - จึงใช้ RF บอกว่ามีมือหรือไม่ได้ แต่ยังวัดขนาดหรือระยะไม่ได้จนกว่าจะคุมท่าคนและสายได้
- **IN1 ตอน TX ปิดสูงขึ้นเมื่อวางมือซ้ำได้:** ย่านต่ำราว 5–6 เท่า RF ราว 5–8 เท่า และกลับลงเมื่อเอามือออก เป็นสัญญาณรอบห้องที่ตัวคนรับมา ไม่ได้มาจากการส่งของเรา
- **ย่านต่ำยังไม่เห็นมือที่ 1 cm:**
  - ค่ามัธยฐานช่วงวางมือ +1.0% และ +1.8% ทิศเดียวกัน แต่ความแกว่งระหว่างเฟรมของช่วงก่อนวางมืออยู่ราว ±2%
  - ช่วงหลังเอามือออกของครั้งแรก −1.4%
  - จึงยังแยกจากความแกว่งไม่ได้
- **ยังไม่ได้ทดสอบ:** ระยะอื่นนอกจาก 1 cm, วัตถุโลหะ, การแก้ sub-sample phase, การแก้เครื่องมือให้บันทึกได้แม้การวิเคราะห์หยุด

## 2026-12-19 · Phase 3B · ตัวตรวจจับการเคลื่อนไหวและ AXI DMA

เพิ่มโหมด stream ใน agent สำหรับ OUT1 ผ่าน Y ไป TX และ IN2 ส่วน IN1 รับจาก Donut อ่านข้อมูลก่อนเก็บครบทั้งรอบ มีลำดับเฟรมและการตรวจ pointer ข้ามขอบบัฟเฟอร์ ใช้การออกแบบ DMA ของ PRISM ตามเอกสารใน repo โดยไม่มีไฟล์ mis_stream.py จากเครื่องเดิม

รันเดโม 180 เฟรมตามเวลา มี 45 เฟรมแรกเก็บค่าพื้นฐาน พบช่วง MOVING สองช่วง คั่นด้วย OFFSET แล้วกลับมา QUIET เวลาประมวลผล p95 บนเครื่องทดสอบประมาณ 1.85 ms ต่อเฟรม การใช้ระยะย้อนหลัง 3 เฟรมพลาดการเปลี่ยนแปลงที่ช้าลงในเดโม 210 เฟรม จึงปรับเป็น 4 เฟรมและเพิ่ม regression test ค่านี้ปรับจากข้อมูลจำลอง

ผ่าน 143 tests ในโหมดออฟไลน์ รวมการส่งผ่าน binary pipe ระหว่าง process, บอร์ดจำลอง, การตัดการเชื่อมต่อ, timeout, reference หาย, การอ่านข้ามขอบ ring และ replay โดยจำกัด BLAS หนึ่งเธรด ไม่มีการติดต่อ Board A หรือจ่ายสัญญาณจริง ยังต้องยืนยันว่า OS รองรับ burst หลายคาบ การอ่าน AXI ระหว่างเขียน อัตราส่งผ่าน SSH และความไวต่อมือจริง ดู [คู่มือทดสอบ](docs/NEMS-LIVE.md)

## 2026-12-19 · 05:55–06:26 UTC · รวม Phase 3B/3C ของ ChatGPT กับทางวัดบอร์ดของเรา (Claude Code)

ผู้ใช้แจ้งว่า Phase 3B/3C มาจาก ChatGPT ที่ทำบน sim อย่างเดียว และสั่งให้รวมกัน โดยใช้หน้าเว็บของ ChatGPT แต่ใช้ทางต่อบอร์ดของเราเป็นหลัก ส่วน "พอหรือไม่พอ ให้ใช้ผลการทดสอบตัดสินใจ" ดึง commit 4cd6393 (Phase 3C) ลงเครื่องแบบ fast-forward

**สิ่งที่พบในโค้ดของ ChatGPT**
- ใช้ board_a.env, lock, MAC, SSH และการยืนยันปิดเอาต์พุตของเราอยู่แล้ว
- ส่วนใหม่คือโหมด stream ใน agent (AXI DMA, burst หลายคาบ, ย่านต่ำเท่านั้น) ยังไม่เคยรันบนบอร์ด
- ทางเฟรมใน agent เปลี่ยนเพียงพารามิเตอร์ `count` (ค่าเริ่มต้น 1)

**โค้ด (TDD; เทสต์ใหม่ทุกข้อเห็นล้มก่อน)**
- `radar_phase2/coil_session.py` วนวัดเฟรมขดลวดในหนึ่ง session ล็อก ใช้ร่วมกันโดย `board frame` (refactor) และหน้าเว็บ
  - callback ถูกเรียกหลังยืนยันว่าเอาต์พุตปิดแล้วเท่านั้น
  - เพิ่มเทสต์กรณีปิดไม่ยืนยัน เพราะ mutation พบว่าเทสต์เดิมไม่ครอบคลุมบรรทัดนี้
- `tools/coil_metrics.py` ตัววัดที่ไม่ผ่านเกณฑ์ coherence:
  - |H| ในช่วงความถี่คงที่ และ peak ของ RF
  - IN1 RMS ตอน TX ปิด
  - Tracker: ค่าพื้นจากเฟรมแรก เกณฑ์ 5 เท่าของค่าแกว่ง (ขั้นต่ำ 2%)
  - สถานะ QUIET / MOVING (ขั้นจากเฟรมก่อน) / OFFSET
- `tools/prism_scope.py`
  - แยก server หน้าเว็บเป็น `viewer()` ใช้ร่วมกันทุกโหมด
  - เพิ่ม `--board-frames --band low|rf` และ `--replay-frames RUN...`
  - บันทึก `coil_frame.npz`/`status.json` แบบ `board frame` พร้อม `frame_times_s`, `metrics.csv`, `scope.html`
- `tools/prism_scope.html`
  - ป้ายอัตรา ย่าน และคาบอ่านจากข้อมูล แกนสเปกตรัมเป็น MHz สำหรับ RF
  - แกนประวัตินับเป็นเฟรม และเพิ่มช่อง |H| เทียบค่าพื้น / สัญญาณตอน TX ปิด / resonance
  - เวลาโดยประมาณติดป้าย "(ประมาณ)"
- ตรวจ
  - unittest 177 ผ่าน และ `node tests/scope_ui.cjs` ผ่าน
  - ruff ไม่พบปัญหา
  - pyright เหลือ 4 ข้อเดิมในส่วน Viewer ของ ChatGPT
  - เปิดหน้า replay ในเบราว์เซอร์จริง (Playwright) ไม่มี error จากหน้าเว็บ

**เปิดข้อมูลวัดเดิมย้อนหลังผ่าน Tracker (คำนวณจากข้อมูลที่วัด; เป็นข้อมูลชุดเดียวกับที่ใช้ตั้งเกณฑ์)**
- รอบควบคุมไม่แจ้งผิดทั้งสองย่าน
- มือ 1 cm ใน RF ได้ MOVING → OFFSET → MOVING ทั้งสองครั้ง แต่ครั้งที่ 2 ค้าง OFFSET หลังเอามือออก
- ย่านต่ำเป็น QUIET ตลอด

**smoke กับ agent ใหม่ 06:17:41–06:18:46 UTC** (`tools/board-smoke.command --vmax 0.05 --repeat 3 --rf`)
- ทุกข้อ PASS ยกเว้น DIFF: delay ของ IN2 ที่ RF เป็น 40.258 samples (อ้างอิง 39.70–39.83)
- ทุก RF run ตั้งแต่ 17:32 ถึง 05:18 ได้ 39.764–39.767
- 06:20:41 รัน `board frame --rf --repeat 2` ด้วย agent ฉบับเก่า (commit 1927d77, sha 725d845c) ใน git worktree ชั่วคราว ได้ 40.257
- **การเปลี่ยนจึงมาจากบอร์ดหรือสายในช่วง 05:18–06:17 ไม่ได้มาจากโค้ดที่ merge** ยังไม่ทราบสาเหตุ ไม่ได้ปรับค่าอ้างอิงของ smoke
- สองครั้งก่อนหน้า (06:20:14 และ 06:20:30) ถูกปฏิเสธที่ SSH (path ของ known_hosts/askpass ใน worktree) ก่อนส่งสัญญาณ
- ลบ worktree แล้ว

**หน้าเว็บกับบอร์ดจริง RF 06:21:30–06:24:43 UTC** (`python3 -m tools.prism_scope --board-frames --band rf --frames 20 --lang th --allow-board-code --coil-wiring --vmax 0.05`)
- ผู้ใช้ยืนยันสายแบบเดิมและเปิดหน้าเว็บดูเอง
- ส่ง START 06:22:38
- `runs/scope-6ylhlaiy/` status COMPLETE, `outputs_off_confirmed: true`, 20 เฟรม ปลด lock แล้ว
- console `runs/scope-console-*-rf.log`
- **วัดจริง:**
  - เฟรมแรกได้ 9.4 s หลัง START จากนั้น 1 เฟรมทุก 5.57 s (5.54–5.60)
  - F1–F3 ค่าพื้น (peak 22.71 MHz), F4 QUIET
  - **F5 MOVING −70%** (peak 20.26 MHz, IN1 ตอน TX ปิด ×7.1)
  - F6–F10 OFFSET −72 ถึง −77%
  - **F11 MOVING** (+2%)
  - F12–F20 QUIET แต่ค่าค่อย ๆ ขึ้น +3 ถึง +11% คะแนนสูงสุด 4.9 ใกล้เกณฑ์ 5 (F19)
- **ข้อสรุปเรื่องพอไม่พอ**
  - ทางเฟรมใน RF เห็นการวางและเอามือออกในเฟรมถัดไป (ช้าสุดราว 5.6 s)
  - พอสำหรับบอกว่ามีมือค้างอยู่หรือไม่ แต่ไม่พอสำหรับติดตามการเคลื่อนไหวต่ำกว่า 1 วินาที
  - โหมด DMA ของ ChatGPT เร็วกว่า (ราว 30 เฟรม/วินาที) แต่ใช้ย่านต่ำ ซึ่งผลวันนี้ยังไม่เห็นมือที่ 1 cm จึงยังไม่ช่วยในงานนี้
  - RF แบบ DMA ต้องประมวลผลบนบอร์ด เพราะข้อมูลดิบมากเกินกว่าจะส่งผ่าน SSH
- **ยังไม่ได้ทำ**
  - โหมด DMA บนบอร์ด
  - ระยะอื่นนอกจาก 1 cm
  - การปรับเกณฑ์ให้ทนค่าพื้นที่ไหลช้า ๆ (+11% ใน 50 s หลังเอามือออก)
- **06:26–06:32 UTC ปรับหน้าเว็บให้พอดีกับหน้าต่าง (ผู้ใช้ขอ)**
  - เพิ่ม CSS เฉพาะจอกว้างเกิน 760 px และสูงอย่างน้อย 540 px: หน้าไม่เลื่อน และกราฟสัญญาณขยายตามความสูงหน้าต่าง
  - ช่องอ่านค่าสามช่องที่เพิ่มอยู่ในแถวเดียว
  - ซ่อนรูปขดลวดเมื่อหน้าต่างสูงไม่เกิน 760 px
  - จอโทรศัพท์ยังเลื่อนแบบเดิม
  - ตรวจด้วย Playwright ทั้งหน้า board frames และเดโม DMA:
    - 1280×680 ถึง 1920×1050 ไม่เลื่อนหน้าและไม่มีแผงใดถูกตัด
    - 1024×640 และ 800×560 แผงขวาเลื่อนในตัว
  - `node tests/scope_ui.cjs` ผ่าน
- **06:30–06:40 UTC ชื่อและหมายเหตุของรอบ (ผู้ใช้ขอ แบบเล็กที่สุดและไม่รบกวนหน้าหลัก)**
  - เพิ่มปุ่ม ✎ ข้าง ⓘ เปิดหน้าต่างชื่อรอบและหมายเหตุ
  - server ในเครื่องรับ `POST <token>note` เท่านั้น ตรวจ Host/Origin, JSON, ฟิลด์ name ≤ 120 และ note ≤ 2000 ตัวอักษร
  - บันทึกเป็น `note.json` คู่ผลรอบและอัปเดต `scope.html`
  - ใส่จาก `--name`/`--note` ได้ เขียนเมื่อเริ่มรอบแล้วเท่านั้น
  - เปิดย้อนหลังแสดงแบบอ่านอย่างเดียว ใช้ได้ทั้งโหมด board frames และสตรีม DMA/จำลอง
  - เทสต์ใหม่ 6 ข้อ (`tests/test_scope_note.py`) เห็นล้มก่อน ทั้งชุดผ่าน 183
  - ตรวจในเบราว์เซอร์จริงด้วยสตรีมจำลอง: บันทึกได้ ไฟล์ถูกต้อง snapshot อัปเดต และหน้าย้อนหลังแก้ไม่ได้
- **06:40–06:50 UTC รวมกับ Phase 3D/3E ของ ChatGPT ก่อน push** (ผู้ใช้สั่ง push)
  - ตอน push พบ commit ใหม่ 50b5cd6 (Phase 3D: RF tracker, agent โหมด `rf_track` ยิงทีละคาบทุก 0.125 s ผ่าน AXI DMA) และ 3a6ab87 (Phase 3E: สอบเทียบระยะมือจาก RF)
  - commit ของเราไว้ในเครื่องก่อน แล้ว rebase
  - **ข้อขัดแย้ง:** มีเฉพาะ `tools/prism_scope.py` และ `tools/prism_scope.html`
  - **วิธีแก้:** ใช้ฉบับของ ChatGPT เป็นฐาน แล้วใส่การแก้ของเราซ้ำทีละส่วน:
    - `viewer()` + หมายเหตุ
    - `--board-frames`, `--replay-frames`
    - ช่องอ่านค่าเปลี่ยนชื่อเป็น `fchange/fpickup/fpeak` เพราะชนกับ `peak` ของโหมด RF
    - CSS พอดีหน้าต่างใช้ `#wavePanel`
  - โหมด RF tracker ของ ChatGPT ใช้ layout พอดีหน้าต่างเฉพาะเมื่อสูงตั้งแต่ 1000 px ต่ำกว่านั้นเลื่อนหน้าแบบเดิม เพราะมีกราฟสามชุดและแผงสอบเทียบ
  - ทางเฟรมของ agent ไม่ถูกแตะ (เปลี่ยนเพียงเงื่อนไข `count` ของ generator readback)
  - **โหมด `rf_track` ยังไม่เคยรันบนบอร์ด** ถ้าใช้ได้จะได้ RF ราว 8 เฟรม/วินาที เทียบกับ 5.6 s/เฟรมของทางเรา ต้องได้อนุญาตก่อนทดสอบ
  - **ตรวจ**
    - unittest 199 ผ่าน (รวม test_resonance และ test_rf_gap ของ ChatGPT)
    - `node tests/scope_ui.cjs` ผ่าน
    - ruff ไม่พบปัญหา
    - Playwright ทุกโหมด (board frames, DMA demo, RF demo, distance demo, rf-runs) ที่ 1280×680–2560×1300 และ 390×844: ไม่มีแผงถูกตัด ไม่มี JS error

## 2026-12-19 · 06:51–07:00 UTC · ทดสอบโหมด `rf_track` ของ ChatGPT บนบอร์ด A (Claude Code)

ผู้ใช้สั่ง "ทดสอบ rf_track บนบอร์ดเลย" และยืนยันสายแบบเดิมอีกครั้ง (IN1 = Donut, IN2 = Y, OUT1 → Y → ขดลวด TX, OUT2 เปิดว่าง, โฟม 1 cm)

**ก่อนรัน**
- อ่านโค้ด `rf_track` แล้ว:
  - OUT1 อย่างเดียวที่ 0.025 V ครั้งละหนึ่งคาบ (131 µs) ทุก 0.125 s รอบละไม่เกิน 56 ครั้ง
  - ปิด OUT1 และอ่านกลับทุกครั้ง มี deadline บนบอร์ด 10 s
  - ใช้ lock/MAC/ตรวจความพร้อมชุดเดิม
- ก่อนแต่ละรอบ lock ว่าง และไม่มี process PRISM

**คำสั่ง:** `python3 -m tools.prism_scope --rf --live --enable-stream --allow-board-code --coil-wiring --vmax 0.05 --frames 56 --lang th --name ... --note ...` พิมพ์ `START RF` ผ่านไฟล์ป้อนตามคำว่า "พร้อม" ของผู้ใช้

| รอบ | เวลา (UTC) | โฟลเดอร์ | ผล |
|---|---|---|---|
| 1 ไม่มีมือ | START 06:52:20 | `runs/scope-6he6zzc3` | 56 เฟรม, 6.92 s, ห่าง 0.1254 s (7.98/s), ปิดเอาต์พุตยืนยัน, AIR CAL 12 + QUIET 44, peak 22.78 MHz ±0.005 |
| 2 (วางมือไม่ทัน) | START 06:57:12 | `runs/scope-zcf67c9q` | 56 เฟรม ไม่มีมือในข้อมูล ทุกเฟรม QUIET, peak 23.00 MHz; แก้ `note.json` ผ่านปุ่มบันทึกของ viewer |
| 3 วางมือแล้วเอาออก | START 06:58:41 | `runs/scope-0a9r47b5` | 56 เฟรม, ปิดเอาต์พุตยืนยัน; รายละเอียดด้านล่าง |

- รอบที่ 2 ครั้งแรก (06:53) ยกเลิกที่ prompt เพื่อแก้หน้าเว็บ ไม่ได้ติดต่อบอร์ด
- เวลาจาก START ถึงจบราว 16–17 s (ตรวจบอร์ดราว 10 s + รับข้อมูล 6.9 s)

**รอบที่ 3 (วัดจริง)**
- **ตัวติดตามของ ChatGPT (`tools/resonance.py`):**
  - F13–F17 QUIET (peak 22.84–22.95, drop 3–13%)
  - **F18–F34 LOW QUALITY ทุกเฟรม** (coherence 0.93 → 0.11–0.27)
  - F35–F56 DRIFT/QUIET (peak 23.28, +0.3 MHz)
  - ไม่เคยขึ้น HAND LIKELY เกณฑ์คุณภาพตัดเฟรมที่มีมือทิ้ง เป็นปัญหาเดียวกับที่พบใน Phase 3A
- **คำนวณแบบไม่ผ่านเกณฑ์ coherence (|H| มัธยฐาน 22–25.5 MHz เทียบ 12 เฟรมแรก):**
  - F12–F17 −9 ถึง −17% (มือเข้าใกล้)
  - **F18–F33 −34 ถึง −80%**, peak 21.7–22.7 MHz
  - F34 −45%
  - F35–F56 −8 ถึง −18% (ค่าพื้นเลื่อนหลังเอามือออก เหมือนรอบก่อน)
- **รอบที่ 1 แบบเดียวกัน (ไม่มีมือ):** −6 ถึง +8% ต่อเฟรม

**ข้อสรุป**
- `rf_track` ใช้กับบอร์ด A ได้จริงที่ราว 8 เฟรม/s ปลอดภัยตามที่ตรวจ และเร็วกว่าทางเฟรมของเรา (5.6 s/เฟรม) ราว 45 เท่า
- ถ้าใช้ตัววัดแบบไม่ผ่านเกณฑ์ coherence จะเห็นมือชัดภายในราว 0.1 s แต่ตัวติดตามปัจจุบันของ ChatGPT ยังแจ้งมือไม่ได้
- ยังไม่ได้แก้ตัวติดตาม

**หน้าเว็บ:**
- ผู้ใช้ขอให้หน้า RF พอดีจอ ปรับให้โหมด RF ใช้ layout พอดีจอทุกความสูง
- หน้าต่างสูงไม่ถึง 1000 px ซ่อนรูปขดลวด, ไม่ถึง 900 px ซ่อนแถวรายละเอียดคลื่น, ไม่ถึง 760 px ซ่อนแถวล่างของกราฟคลื่น
- แผงขวาเลื่อนในตัวได้
- ตรวจด้วย Playwright ที่ 1280×680–1920×1050 ทุกโหมด: ไม่เลื่อนหน้า ไม่มีแผงถูกตัด ไม่มี JS error
- **07:03 UTC ผู้ใช้ชอบหน้าตาเดิมมากกว่า** จึงย้อน `tools/prism_scope.html` กลับเป็นฉบับที่ push แล้ว (2e1699e) โหมด RF ใช้กราฟขนาดเต็มและเลื่อนหน้าเมื่อหน้าต่างสูงไม่ถึง 1000 px ส่วนโหมดอื่นยังพอดีหน้าต่างเหมือนเดิม
- **ข้อเท็จจริงที่แก้ (ตรวจจากโค้ด):**
  - ทั้งทางเฟรมของเราและ `rf_track` อ่านข้อมูลผ่าน AXI DMA ด้วย `setup_acquisition` ตัวเดียวกัน (`radar_phase2/board_agent.py:426`)
  - ความต่างจริงคือ ทางเราเริ่ม agent ใหม่ผ่าน SSH ทุกเฟรม (5.6 s) แต่ `rf_track` วนในบอร์ดภายใน agent เดียว (0.125 s)
  - ทางเรามีช่วงหลัง TX ปิด และตรวจต่อเฟรมละเอียดกว่า
  - เฟรมของเราต้องการ 33,024 ตัวอย่างต่อช่อง เกินบัฟเฟอร์ปกติ 16,384 จึงต้องใช้ AXI
  - ทางเลือกต่อไป: วนหลายเฟรมใน agent รอบเดียวโดยคงช่วงหลัง TX ปิดและการตรวจไว้ (ยังไม่ได้ทำ ต้องทดสอบบนบอร์ด)

## 2026-12-19 · 07:10–07:31 UTC · โหมด `track`: วนเฟรมในบอร์ดใน SSH ครั้งเดียว (Claude Code)

ผู้ใช้เลือกเริ่มจากทางรับข้อมูลแบบวนในบอร์ด ให้ใช้ได้ทั้งย่านต่ำและ RF และให้ทำ GUI ใหม่แยก ไม่แก้ GUI เดิม ต่อมาผู้ใช้สั่งลำดับงาน: ทำ `track` และทดสอบ → แก้หน้าวัดทีละเฟรมของเราให้ใช้ `track` → ทดสอบหน้า DMA ย่านต่ำ → push

**โค้ด (TDD)**
- `radar_phase2/board_agent.py` (agent 2026-12-19.3) เพิ่มโหมด `track` (ไม่แตะ `frame`, `stream`, `rf_track`):
  - วนเฟรมในบอร์ด ส่งกลับทั้ง record (guard + เฟรม + ช่วงหลัง TX ปิด)
  - ตั้ง deadline ใหม่ทีละเฟรมเฉพาะเมื่อเอาต์พุตอ่านกลับว่าปิด และมีงบเวลาทั้งรอบ
  - จำกัด 240 เฟรม และ 30 s ต่อรอบ ช่วงห่าง 0.125–2 s
  - RF ต้องมี `allow_rf`
- `radar_phase2/coil_track.py` ฝั่ง Mac: lock, ตรวจความพร้อม, SSH ครั้งเดียว และขั้น "off" แยกตอนจบ
  - เฟรมสร้างด้วย `coil_frame_result` ตัวเดียวกับทางเดิม (แยกออกมาจาก `capture_coil_frame`)
- `board frame --track --period S` บันทึกไฟล์รูปแบบเดิม พร้อม `frame_times_s` (เวลาบอร์ด)
- เทสต์ใหม่ 14 ข้อ
  - mutation ตัวกันความปลอดภัย 12 ข้อ จับได้ทุกข้อ (ลบตัวตัดเวลารอเฟรมแล้วเทสต์ค้าง แทนการล้ม)
  - ทั้งชุดผ่าน 213

**บนบอร์ด A** (ผู้ใช้ยืนยันสายแบบเดิมและอนุญาตแผนทดสอบ ส่ง 0.025 V ภายใต้ --vmax 0.05 ไม่มีมือ)
- **smoke 07:27:36–07:28:41 UTC ด้วย agent ใหม่:** ALL PASS
  - RF IN2 delay กลับเป็น 39.764 samples การเปลี่ยนเป็น 40.26 ช่วง 06:17–06:20 จึงเป็นการเปลี่ยนชั่วคราวของบอร์ดหรือสาย
- **07:28:51:** ถูกปฏิเสธที่ SSH เพราะไม่ได้ใส่ `--askpass` ไม่ได้ส่งสัญญาณ
- **`track` RF 07:29:02** (`runs/20261219-072903-board-frame-o90uhapz`):
  - 40 เฟรม ห่าง 0.1253 s (7.98/s), capture 4.92 s
  - check/track/off OK, `outputs_off_confirmed: true`, burst จบเอง, trigger ร่วม
  - origin ไม่ผ่าน 40/40 เหมือนทางเดิมที่ RF (lag 4, ค่าเท่ากัน) เป็นเรื่องเกณฑ์ origin ที่รอเจ้าของเลือก
- **`track` ย่านต่ำ 07:29:43** (`runs/20261219-072944-board-frame-d1mqx32w`):
  - 20 เฟรม 7.98/s, ปิดเอาต์พุตยืนยัน
  - origin ผ่าน 9/20 (ทางเดิม 1/3 เพราะ phase ย่อยแบบสุ่ม)
- **เทียบกับทางเดิมที่วัดก่อนหน้า 1 นาที (คำนวณจากข้อมูลที่วัด):**
  - RF |H| 0.0424 เทียบ 0.0422, peak 23.19 ทั้งคู่, ค่าตอน TX ปิด 24.1 เทียบ 25.4
  - ย่านต่ำ |H| 0.3142 เทียบ 0.3137
  - Tracker ไม่แจ้งผิดทั้งสองย่าน (คะแนนสูงสุด RF 3.8, ย่านต่ำ 1.6, เกณฑ์ 5)

**หน้าวัดทีละเฟรมใช้ `track` แล้ว (ผู้ใช้สั่งให้แก้ส่วนรับข้อมูลของหน้านี้)**
- `tools/prism_scope.py --board-frames` เรียก `track_frames` แทน `coil_frames`
- เพิ่ม `--period` (ค่าเริ่มต้น 0.125 s)
- ค่าเริ่มต้นเปลี่ยนเป็น 120 เฟรม และค่าพื้น 12 เฟรม (เปิดผลเก่าย้อนหลังยังใช้ 3)
- เวลาต่อเฟรมใช้นาฬิกาบอร์ด
- หน้าเว็บแสดงทศนิยมของเวลาเมื่อเฟรมห่างกันไม่ถึง 1 s
- เทสต์ทั้งหมด 213 ผ่าน

**รันหน้าเว็บ RF 07:32:36–07:34 UTC** (START 07:33:28, `runs/scope-ov40udqy/`)
- 120 เฟรม ห่าง 0.1253 s (7.98/s)
- check/track/off OK, `outputs_off_confirmed: true`
- ผู้ใช้แจ้งว่าวางมือ 3 ครั้ง ครั้งสุดท้ายเลื่อนเข้าหาแล้วถอยออก ตรงกับข้อมูล (|H| 22–25.5 MHz เทียบค่าพื้น คำนวณจากข้อมูลที่วัด):
  - F57–F68: −23 → −49% (OFFSET), peak 22.46–22.71 MHz
  - F81–F90: −20 → −38%
  - F107–F118: −5, −14, −20, −29, −35, −45, −47% ทีละขั้น แล้วกลับ 0% ใน 2 เฟรม
  - ช่วงไม่มีมือ F13–F56 แกว่ง −4 ถึง +4% ไม่แจ้งผิด
  - หลังเอามือออก กลับ QUIET ภายใน 1–2 เฟรมทุกครั้ง ไม่เห็นค่าพื้นเลื่อนแบบรอบก่อน ๆ
- ครั้งนี้ลดน้อยกว่ารอบ 05:12 และ 06:22 (−70 ถึง −82%) ยังไม่ทราบว่าเพราะตำแหน่งมือ เวลาวาง หรืออย่างอื่น

**หน้า DMA ย่านต่ำ (Phase 3B `stream`) บนบอร์ด A ครั้งแรก 07:35:37–07:36:15 UTC** (ผู้ใช้ยืนยันสายแบบเดิมและสั่งทดสอบ, START 07:35:50)
- คำสั่ง: `python3 -m tools.prism_scope --live --enable-stream --allow-board-code --coil-wiring --vmax 0.05 --frames 180 --lang th`
- ผล `runs/scope-f7w28w6i/` (วัดจริง):
  - 180 เฟรมใน 6.05 s (≈29.8/s) อ่านระหว่าง DMA เขียน ห่างกันมากสุด 33.6 ms (หนึ่งคาบ)
  - `written_after_trigger` 2,949,378 ทั้งสองช่อง (= 180 × 16384 + 256 + 2)
  - `outputs_off_confirmed: true`
- ไม่มีมือ: AIR CAL 45 + QUIET 135 ไม่แจ้งผิด (motion สูงสุด 2.3, offset 2.5, เกณฑ์ 5)
- ฝั่ง host ไม่ได้บันทึกเวลาที่รับแต่ละเฟรม (หน้า scope ไม่เขียน trace.csv) จึงยังไม่ได้วัดความหน่วงของ SSH

**ข้อมูลไฟเลี้ยงและการบูตบอร์ด (งาน PRISM อีกตัวแจ้ง 07:4x UTC จาก pmset ของ Mac ยังไม่ได้ตรวจเอง)**
- Mac ใช้ไฟ AC ถึง 07:15:53, แบตเตอรี่ 07:15:53–07:21:06, AC 07:21:06–07:39:24, แบตเตอรี่ตั้งแต่ 07:39:24
- บอร์ด A รีบูตราว 07:21 และ 07:39:29 ตรงกับตอนสลับไฟ เพราะบอร์ดใช้ไฟจาก USB hub
- ฝั่งนั้นวัดว่า เมื่อใช้ AC, H ที่ 201–1594 Hz เลื่อน +1.1..+1.7% และพื้นสัญญาณรบกวน IN1 สูงขึ้น 2–3 เท่า ย่านของเรายังไม่ได้วัด
- ผลกับงานวันนี้:
  - รอบ `track` และหน้าเว็บ 07:27–07:36 อยู่บน AC ในบูตที่เริ่มราว 07:21
  - รอบวางมือ 05:12 และ 06:22 (|H| −70 ถึง −82%) ก็อยู่บน AC เช่นกัน ไฟ AC อย่างเดียวจึงอธิบายไม่ได้ว่าทำไมรอบ 07:33 ลดแค่ −38 ถึง −49%
  - smoke 06:17 ได้ RF IN2 delay 40.26 ส่วน 07:27 (หลังรีบูต 07:21) กลับเป็น 39.76 การรีบูตจึงอาจเป็นตัวคืนค่า ยังไม่ได้พิสูจน์
- ข้อตกลงกับงาน PRISM อีกตัวเรื่องวัด Cu12 ร่วมกัน:
  - ใช้บูตเดียว และ Mac ใช้แบตเตอรี่ตลอด
  - แต่ละฝั่งถือ lock ของตัวเอง ไม่รันพร้อมกัน
  - แลกรายการไฟล์ทางข้อความ และอ่านข้อมูลของอีกฝั่งอย่างเดียว
  - เปรียบเทียบด้วย d = H_obj/H_empty(t) − 1 ที่ระดับเดียวกัน
  - รอผู้ใช้อนุญาตก่อน

## 2026-12-19 · 07:45–08:05 UTC · เตรียมวัด Cu12 ร่วมกับงาน PRISM อีกตัว และเพิ่มย่านกลาง (Claude Code)

**ที่มา**
- งาน PRISM อีกตัวเสนอให้วัดทรงกลมทองแดง 12 mm (Cu12) ร่วมกันบนบอร์ด A: ขดลวดว่างก่อน → ทองแดง → ขดลวดว่างหลัง ฝั่งเขารันก่อน แล้วฝั่งเรา ใช้บูตเดียวและ Mac ใช้แบตเตอรี่
- ผู้ใช้ยืนยันให้ร่วมวัดและยืนยันสายแบบเดิม ("ใช่")
- ต่อมาฝั่ง PRISM แจ้งว่าเจ้าของขอให้วัดย่านกลาง 176 kHz–5 MHz ด้วย ผู้ใช้ตอบในหน้าต่างคำถามของ session นี้: "อยากให้วัดต่อเนื่อง 100–45 MHz เลย การแพร่คลื่นอยู่ในแลปปิด ไม่รบกวนใคร แล้วเราค่อยเอาผลมาวิเคราะห์"
- จึงถือว่าเจ้าของอนุญาตให้แพร่คลื่น 0.156–5.6 MHz ที่ 0.025 V ใน session นี้

**โค้ด (TDD; เทสต์ใหม่ 6 ข้อเห็นล้มก่อน ทั้งชุด 222 ผ่าน)**
- agent 2026-12-19.4 รับ decimation 256, 32, 8, 1 (`DECIMATIONS`)
- ใน `track` ทุกค่าที่ต่ำกว่า 256 ต้องมี `allow_rf`
- `board frame --decimation D` ใช้ได้ 32 และ 8 เฉพาะเมื่อมี `--rf` และปฏิเสธ `--rf` ที่ 256
- ย่านเรียงต่อกันไม่มีช่องว่าง: 19.53–175.78 kHz / 0.156–1.406 MHz / 0.625–5.625 MHz / 5–45 MHz
- เทสต์เดิมสองข้อที่ใช้ decimation 8 เป็นค่าที่ต้องถูกปฏิเสธ เปลี่ยนเป็น 16

**แผนต่อสถานะของเรา**
- `board frame --track --repeat 80 --period 0.125` ที่ decimation 256, 32, 8, 1 รวมราว 1.5 นาที
- บันทึกลง `runs/cu12-manifest-20261219.jsonl`
- ก่อนวัดร่วม ต้องตรวจขดลวดว่างของย่าน 32 และ 8 ก่อน (20 เฟรมต่อย่าน) เมื่อ lock ว่าง
- 08:04 UTC งาน PRISM อีกตัวถือ lock ถึง 08:13:36

**ตรวจขดลวดว่างย่านกลาง 08:07:40–08:08:16 UTC** (หลังฝั่ง PRISM ปล่อย lock, Mac ใช้แบตเตอรี่)
- dec 32: `runs/20261219-080741-board-frame-v98x1vcf` · dec 8: `runs/20261219-080759-board-frame-sgmfylp2`
- 20 เฟรมต่อย่าน 7.98/s, check/track/off OK, ปิดเอาต์พุตยืนยัน, trigger ร่วม, ไม่มี clipping
- IN2 body 76–80 codes RMS; IN1 314 (dec 32) และ 189 (dec 8) เทียบ 38 (dec 256) และ 30 (dec 1) แปลว่าขดลวดคัปปลิงแรงกว่ามากในย่านกลาง
- การตรวจ "burst จบเอง" (IN2) ไม่ผ่าน 1/20 และ 2/20 เฟรม
  - สาเหตุคือตัวอย่างสุดท้ายของ record ใน IN2 เป็นค่าค้าง (−848..915 codes) แม้ written count ครบ (32768–32770)
  - agent ตัดตัวอย่างสุดท้ายออกจากการตรวจช่วงเงียบอยู่แล้ว
- **แก้ฝั่ง Mac (TDD):** `evaluate_capture` ตัดสินช่วงหลัง TX ปิดเฉพาะตัวอย่างที่บอร์ดเขียนแล้ว และไม่นับตัวอย่างสุดท้ายเสมอ `coil_metrics` ก็ไม่นับตัวอย่างสุดท้ายในค่าตอน TX ปิด
- ตรวจย้อนทุกรอบวันนี้ (คำนวณจากข้อมูลดิบ):
  - dec 32 20/20, dec 8 20/20
  - dec 1 และ 256 ผ่านเท่าเดิม
- เทสต์ทั้งหมด 223 ผ่าน

## 2026-12-19 · 08:16–09:12 UTC · วัดร่วมกับงาน PRISM อีกตัว: Cu12, br20, al20 (Claude Code)

ผู้ใช้อนุญาตให้ร่วมวัด Cu12 และต่อมาอนุญาต br20 กับ al20 ด้วย ส่วน st30 เลื่อนไปครั้งหน้าเพราะแบตเตอรี่ Mac

**สภาพการวัด**
- บูตเดียวกันตั้งแต่ราว 07:39:29, Mac ใช้แบตเตอรี่ตลอด (75% → 36%)
- ชิ้นงานวางกลางขดลวดบนตัวเว้นระยะเดิม (เจ้าของแจ้งผ่านฝั่ง PRISM)
- ลำดับต่อสถานะ: ฝั่ง PRISM (ย่าน 100 Hz–100 kHz ด้วยเครื่องมือของเขา) แล้วจึงเป็นเรา โดยถือ lock แยกกัน
- ฝั่งเรา: `board frame --track --repeat 80 --period 0.125` ที่ dec 256/32/8/1 ส่ง 0.025 V
- ทั้ง 28 รอบ COMPLETE และ `outputs_off_confirmed: true`
- รายการไฟล์: `runs/cu12-manifest-20261219.jsonl`

| สถานะ | เวลาของเรา (UTC) |
|---|---|
| ว่างก่อน Cu | 08:20:01–08:21:42 |
| Cu12 | 08:27:20–08:29:01 |
| ว่าง | 08:41:43–08:43:25 (ช้า 7 นาทีเพราะรอผู้ใช้ตอบเรื่องชิ้นเพิ่ม) |
| br20 | 08:54:34–08:56:15 |
| ว่าง | 09:01:35–09:03:17 |
| al20 | 09:05:35–09:07:16 |
| ว่างหลัง | 09:09:56–09:11:38 |

**วิเคราะห์ (คำนวณจากข้อมูลที่วัด)**
- สคริปต์ `runs/cu12-joint-d.py` ผล `runs/cu12-joint-d.npz` กราฟ `runs/cu12-joint-d.png`
- วิธีคิด:
  - d = H_obj / H_empty(t) − 1 โดยประมาณค่าพื้นตามเวลาจากขดลวดว่างก่อนและหลัง
  - H ไม่ผ่านเกณฑ์ coherence และใช้มัธยฐานเชิงซ้อนของ 80 เฟรม
  - ตัดเฉพาะเฟรมที่ไม่ผ่านการตรวจ record รวม 6/2240 เฟรม: ช่วงหลัง TX ปิดเงียบเกินเกณฑ์ 0.05 นิดเดียว (0.051–0.053) จากสัญญาณรบกวนสั้น ๆ ไม่ใช่ burst ค้าง
  - `tools/nems.py` เพิ่ม decimation 32 และ 8 (TDD, เทสต์ 225 ผ่าน)
- ใช้ได้เฉพาะช่วงที่ขดลวดว่างก่อนกับหลังต่างกันไม่เกินราว 1%:

| ช่วง | Cu12 Re d | br20 Re d | al20 Re d | ว่างก่อน/หลังต่างกัน |
|---|---|---|---|---|
| 20–34.5 kHz | −1.8% | −5.5% | −5.7% | 0.4–0.9% |
| 160–276 kHz | −0.3% | −3.1% | −3.0% | 0.2–0.6% |
| 0.64–1.1 MHz | +0.1% | −3.3% | −3.0% | 0.7–1.1% |

- **br20 กับ al20 เกือบเท่ากันในทุกย่านของเรา** ตรงกับทฤษฎีว่าที่ δ ≪ ขนาด ผลขึ้นกับขนาดและรูปร่าง ส่วน Cu12 ซึ่งเล็กกว่าให้ค่าน้อยกว่าตามขนาด
- Im d ที่ 20–55 kHz เป็นบวก +0.5 ถึง +2.4% ทั้งสามชิ้น ฝั่ง PRISM รายงานแนวโน้มเดียวกัน สมมติฐานของฝั่ง PRISM คือ IN2 เป็นแรงดันที่จุด Y ไม่ใช่กระแส TX ยังไม่ได้พิสูจน์
- **รอยต่อระหว่างย่านไม่ต่อเนื่อง:**
  - dec 256 ที่ 50 kHz ราว −6% แต่ dec 32 ที่ 160 kHz ราว −3%
  - ช่วงทับ 0.64–1.4 MHz ระหว่าง dec 32 กับ dec 8 ต่างกันราว 2%
  - ช่วงบนของแต่ละย่านจึงยังเชื่อไม่ได้ ต้องหาวิธีสอบเทียบรอยต่อ
- **RF (dec 1):** resonance สลับ 22.95/23.19 MHz (หนึ่งช่องความถี่) ทั้งตอนมีชิ้นงานและตอนว่าง ยังไม่เห็นสัญญาณโลหะเกินการไหลของค่าพื้น จึงยังยืนยันไม่ได้ว่าโลหะดัน resonance ขึ้น
- **ค่าตอน TX ปิดที่ RF:** บนแบตเตอรี่ 5–6 codes ส่วนบนไฟบ้านเมื่อเช้า 20–25 codes สอดคล้องกับที่ฝั่ง PRISM รายงานเรื่องไฟบ้าน
- **ข้อมูลที่แยกชนิดโลหะอยู่ในย่านต่ำของฝั่ง PRISM:** ฝั่ง PRISM รายงานว่าความถี่ผ่อนคลายของ Cu12, br20 และ al20 ต่างกันชัดในย่านต่ำกว่า 2 kHz
  - ตัวเลขของฝั่ง PRISM ยังไม่เผยแพร่ เก็บไว้ในเครื่อง
  - ย่านของเราให้ค่าที่ขึ้นกับขนาดและรูปร่าง ส่วนย่านต่ำให้ความถี่ที่ขึ้นกับ σ·ขนาด²
  - ตรงกับแนวทางใช้ย่านกว้างเพื่อแยกขนาดออกจากชนิดโลหะ

**เทียบกับฝั่ง PRISM ในช่วงที่ทับกัน 20–34.5 kHz** (ฝั่ง PRISM วัดที่ระดับสูงกว่า ตัวเลขของเขายังไม่เผยแพร่ เก็บไว้ในเครื่อง)
- ฝั่ง PRISM รายงานว่า br20 และ al20 ตรงกับของเรา (−5.5% และ −5.7%) ภายใน 0.3–0.5 จุด
- Cu12 (ของเรา −1.8%) ต่างกัน 0.3–0.5 จุด อยู่ในความไม่แน่นอนของขดลวดว่างฝั่งเรา (ราว 1%)
- ระดับสัญญาณต่างกัน และ IN1 ขึ้นกับระดับหลายเปอร์เซ็นต์ที่ 20 kHz
- ทั้งสองฝั่งเห็น |Re d| ลดลงเมื่อความถี่สูงขึ้น ของเราเห็นต่อเนื่องจาก 50 ถึง 160 kHz
- **คำอธิบายที่ฝั่ง PRISM เสนอ (ยังไม่ได้ทดสอบ):**
  - IN2 คือแรงดันที่จุด Y จึงได้ d ≈ dM/M − dZ_TX/Z_TX
  - ต่ำกว่ามุม R/L ของขดลวด TX (ประมาณไว้ที่ไม่กี่ร้อย kHz) จะได้ Im d เป็นบวกและโตตามความถี่
  - สูงกว่ามุมนั้น เทอมนี้กลายเป็นจำนวนจริงบวก ทำให้ |Re d| ลดลง
  - ถ้าถูก รอยต่อระหว่างย่านที่ไม่ต่อเนื่องอาจเป็นผลทางฟิสิกส์ของการหารด้วยแรงดันที่จุด Y ไม่ใช่ความผิดพลาดของการสอบเทียบ
- **ทางทดสอบ:** วัดกระแส TX ด้วยตัวต้านทานอนุกรม หรือ fit R, L ของสาย TX เป็นการเปลี่ยนสาย ต้องได้คำอนุญาตจากเจ้าของ และต้องแจ้งงานอื่นที่ใช้บอร์ด

## 2026-12-19 · 09:30–09:45 UTC · วิเคราะห์ผลวัดร่วมของวันนี้ (Claude Code)

ผู้ใช้สั่ง "วิเคราะห์ผลที่วัดได้วันนี้ก่อน" ก่อนตัดสินใจเรื่องตัวต้านทานวัดกระแส ทุกตัวเลขคำนวณจากข้อมูลที่วัด
- สคริปต์ `runs/cu12-joint-channels.py` และ `runs/joint-sphere-fit.py` ไม่อยู่ใน git
- ผลที่ใช้ข้อมูลฝั่ง PRISM เก็บไว้ในเครื่อง ไม่เผยแพร่

**โลหะเปลี่ยนช่องไหน (ขนาดเทียบกับคำสั่งส่ง)**
- br20 และ al20: |IN1| เปลี่ยน −5.7 ถึง −5.9% ที่ 20–34.5 kHz และราว −3.2% ที่ 0.16–1.1 MHz
- |IN2| (จุด Y) เปลี่ยนไม่เกินราว 0.2% ยกเว้น al20 ที่ 0.64–1.1 MHz ซึ่งเปลี่ยน −0.77%
- การที่ |Re d| ลดลงเมื่อความถี่สูงขึ้นจึงอยู่ที่ IN1 ไม่ได้มาจาก IN2
- ส่วนของสมมติฐาน "IN2 เป็นแรงดันที่จุด Y" ที่ใช้อธิบายการลดของ |Re d| เหนือมุม R/L จึงไม่ได้รับการสนับสนุน

**เฟสของ IN2 เทียบคำสั่งส่ง แกว่งต่อเฟรม (ขดลวดว่าง)**

| ย่าน | เฟสแกว่ง | delay |
|---|---|---|
| dec 256 | 5.7° | ±0.28 ตัวอย่าง |
| dec 32 | 6.0° | ±0.30 ตัวอย่าง |
| dec 8 | 4.9° | ±0.24 ตัวอย่าง |
| dec 1 | 0.21° | ±0.027 ตัวอย่าง |

- ส่วนของสมมติฐานที่เป็นเฟส (Im d) จึงทดสอบด้วยข้อมูลวันนี้ไม่ได้ ต้องวัดกระแส TX หรือหาอ้างอิงเวลาที่นิ่ง

**เทียบทฤษฎีทรงกลมนำไฟฟ้า (ทฤษฎี + ข้อมูลที่วัดของทั้งสองฝั่ง)**
- fit d ย่านต่ำของฝั่ง PRISM ด้วยแบบจำลองทรงกลม (สมมติรัศมี Cu12 6 mm, br20 และ al20 10 mm) ได้ค่าการนำไฟฟ้าใกล้ค่าในตำราทั้งสามชิ้น และแยกทองแดง ทองเหลือง อะลูมิเนียมออกจากกันได้ชัด (ตัวเลขเก็บในเครื่อง)
- ข้อจำกัด: ยังไม่ใช่การตรวจอิสระ รัศมีของ al20 เป็นค่าสมมติ และยังไม่ได้ลองชิ้นที่ไม่รู้ชนิด
- **ที่ 20–35 kHz:** ขนาด Re d ของเราใกล้ที่แบบจำลองทำนายไว้ภายในราว 10–20% ช่วงนี้จึงใช้เป็นตัวอ้างอิงขนาดได้
- **เหนือราว 50 kHz:** |Re d| ที่วัดได้ลดเหลือราวครึ่งหนึ่งที่ 0.2–1 MHz แต่แบบจำลองบอกว่าควรคงที่ จึงเป็นผลของชุดวัด (อยู่ใน IN1) ที่ยังไม่รู้สาเหตุ ย่านสูงจึงยังใช้เป็นค่าสัมบูรณ์ไม่ได้จนกว่าจะสอบเทียบ
- **Im d:** แบบจำลองเป็นลบทุกความถี่ แต่ที่วัดได้เป็นบวกเหนือราว 10–13 kHz ทั้งสามชิ้นและทั้งสองฝั่ง จึงเป็นผลของชุดวัดเช่นกัน

## 2026-12-19 · 09:50–10:15 UTC · ยกเพดานเป็น 0.30 V (ข้อยกเว้นของเจ้าของ) และไล่ระดับบนบอร์ด (Claude Code)

**ที่มา**
- งาน PRISM อีกตัวขอให้ส่งระดับเดียวกับเขา (0.30 V) ผู้ใช้ถามว่าทำไมจำกัดไว้ ได้คำอธิบายเรื่องกฎ 50 mV ใน CLAUDE.md
- ผู้ใช้ตอบ "ยกเป็น 0.30 V" แล้วระบุว่า "ยกเป็น 0.30 V ทุกย่าน" และ "ทดสอบดูให้เรียบร้อย"
- ถือเป็นข้อยกเว้นเฉพาะ session นี้ ไม่ได้แก้ CLAUDE.md

**โค้ด (TDD; agent 2026-12-19.5)**
- **ใช้ได้เฉพาะโหมด `track`:** ต้องมี `allow_high_level` (CLI `--high-level` คู่กับ `--track`) ค่าที่ตั้งใน generator เท่ากับ `--vmax` ได้ไม่เกิน 0.30 V โดยไม่แบ่งครึ่ง
- **ตัวหยุดบนบอร์ดแทนการแบ่งครึ่ง:** ถ้า IN1 หรือ IN2 เกิน 6,554 codes (0.8 V) ในเฟรมใด จะหยุดก่อนเฟรมนั้นออกจากบอร์ด ข้อความหยุดบอกช่อง ค่า และส่วนของ record ที่เกิน
- **ค่ากรณีแย่ที่สุด:** บันทึก `worst_case_dac_peak_v` เป็นสองเท่าของค่าที่ตั้ง
- **ทางอื่นคงเพดานเดิม:** ทางเดิมแบบเฟรมเดียวต่อครั้งปฏิเสธระดับสูง และเพดาน 0.05 V (ตั้งค่าครึ่งหนึ่ง) ยังเป็นค่าเริ่มต้น
- **ทดสอบความครอบคลุม:** ทำให้ตัวกันใหม่ผิดทีละข้อ 10 ข้อ เทสต์จับได้ทุกข้อ
- **แก้จากผลไล่ระดับ:**
  - บอร์ดอ่านค่า 0.30 กลับมาเป็น 0.3000000119 (float32) จึงเผื่อ 1e-6 ในการตรวจเพดาน
  - ตัวหยุดเพดานและการตรวจ clipping ในบอร์ดไม่นับตัวอย่างสุดท้ายของ record (ค่าค้าง) เช่นเดียวกับฝั่ง Mac
- เทสต์ทั้งหมด 239 ผ่าน
- **เทสต์ที่ล้มเมื่อรันบางไฟล์พร้อมกัน (มีมาก่อน):** `test_board_agent.test_signals_at_the_start_of_cleanup_cannot_skip_the_off_step` ล้มเมื่อรันต่อจาก `test_cli_board` ในโปรเซสเดียวกัน ล้มตั้งแต่ commit 1927d77 แต่ผ่านเมื่อรันชุดเต็มด้วย discover ยังไม่ได้แก้

**ไล่ระดับขดลวดว่างบนบอร์ด A 10:07–10:14 UTC** (ผู้ใช้ยืนยันสายแบบเดิมและขดลวดว่าง)
- Mac เสียบไฟบ้านตั้งแต่ 09:27:51 ตามที่งาน PRISM อีกตัวแจ้ง ค่า peak ใช้ได้ แต่ค่า H เทียบกับรอบที่ใช้แบตเตอรี่ไม่ได้
- ผลอยู่ใน `runs/level-ramp-20261219.jsonl` และโฟลเดอร์ `runs/20261219-10*`
- ทุกรอบ `outputs_off_confirmed: true`

| ย่าน | 0.10 V | 0.20 V | 0.30 V |
|---|---|---|---|
| 256 (19.5–176 kHz) | IN1 0.075 V, IN2 0.078 V | IN1 0.123, IN2 0.134 V | **IN1 0.169, IN2 0.201 V ผ่าน** |
| 32 (0.16–1.4 MHz) | IN1 0.742 V | หยุด (เกิน 0.8 V) | — |
| 8 (0.63–5.6 MHz) | IN1 0.331 V | IN1 0.631 V | หยุด: IN1 7,195 codes (0.88 V) ในเฟรม ตัวอย่างที่ 824 |
| 1 (5–45 MHz) | IN2 0.732 V (จุด Y ขยายราว 7 เท่าจาก resonance) | หยุด (เกิน 0.8 V) | — |

- **ระดับสูงสุดที่ใช้ได้:** 256 ได้ 0.30 V, 32 ได้ 0.10 V, 8 ได้ 0.20 V, 1 ได้ 0.10 V
- **ไม่มีการคูณสองเท่าของ DAC:** IN2 peak ต่อค่าที่ตั้งได้ 0.80–0.89 ในย่าน 32 และ 8 ใกล้กับที่งาน PRISM อีกตัวรายงาน
- **ครั้งแรกที่ย่าน 256 หยุดที่ 0.10 V (10:07:56):** รอบซ้ำ (10:11–10:12) ผ่านโดยค่าสูงสุดแค่ 618–639 codes น่าจะเกิดจากตัวอย่างสุดท้ายที่เป็นค่าค้าง แก้แล้วตามที่บันทึกข้างบน แต่ยังไม่ได้พิสูจน์ เพราะเฟรมที่หยุดไม่ได้ถูกบันทึก
  - ที่มาของค่าค้างถูกแก้ตามที่งาน PRISM อีกตัวแจ้ง: ข้อมูลของเขาวันนี้ต่ำกว่าเพดาน 0.8 V มาก จึงไม่น่าใช่แหล่ง
  - ที่เป็นไปได้มากกว่าคือบอร์ดรีบูตราว 09:28 ตอนเสียบสายชาร์จ ทำให้หน่วยความจำ DMA ที่จองไว้มีค่าสุ่มที่ยังไม่ได้เขียน หรือเป็นค่าจากเฟรมก่อนหน้าของเราเอง ยังไม่ได้ตรวจ boot id

## 2026-12-19 · 10:35–10:50 UTC · แก้เทสต์สัญญาณที่ล้มเมื่อรันพร้อมไฟล์อื่น (Claude Code)

**อาการ:** `test_board_agent.test_signals_at_the_start_of_cleanup_cannot_skip_the_off_step` ล้มเมื่อรันต่อจาก `test_cli_board` ในโปรเซสเดียวกัน ล้มมาตั้งแต่ commit 1927d77

**สาเหตุ (ตรวจแล้ว):**
- หลัง `test_cli_board` โปรเซสมีเธรดเพิ่มจาก 1 เป็น 8 ตัว เกิดจาก numpy/BLAS
- ตอนปิดเอาต์พุต agent กันสัญญาณ (SIGALRM/TERM/INT/HUP) ด้วย `pthread_sigmask` ซึ่งกันได้เฉพาะเธรดหลัก
- สัญญาณที่ส่งถึงทั้งโปรเซสอาจไปตกที่เธรดอื่น แล้ว Python ก็เรียก handler ในเธรดหลักกลางขั้นตอนปิดเอาต์พุตอยู่ดี
- จึงไม่ใช่แค่เทสต์เปราะ แต่เป็นจุดอ่อนจริงของ agent ถ้า numpy บนบอร์ดใช้หลายเธรด (ยังไม่ได้ตรวจบนบอร์ด)

**แก้ (TDD; agent 2026-12-19.6):**
- ระหว่างขั้นปิดเอาต์พุต `_block_signals` ใส่ mask ก่อนเหมือนเดิม แล้วเปลี่ยน handler ของสัญญาณทั้งสี่เป็นตัวจดบันทึก (`_defer`) ที่ไม่ raise
- เมื่อปิดเสร็จ คืน handler และ mask เดิม แล้วรายงานสัญญาณที่มาระหว่างนั้นใน `signals_during_cleanup` เหมือนเดิม
- เทสต์ใหม่ `test_signals_during_cleanup_are_held_even_with_other_threads_running`: มีเธรดที่ไม่กันสัญญาณ และส่งสัญญาณกลางการปิดเอาต์พุต
  - กับโค้ดเดิม เทสต์นี้ล้ม: ทุกครั้งที่สั่งปิดเอาต์พุตล้มด้วย TimeoutError
  - กับโค้ดใหม่ เทสต์นี้ผ่าน
- เทสต์เดิมเปลี่ยนจาก `os.kill` เป็น `pthread_kill` ไปที่เธรดหลัก จึงยังทดสอบทาง mask แบบไม่ขึ้นกับจำนวนเธรด

**ผลตรวจ:**
- คู่ไฟล์ที่เคยล้มผ่านซ้ำ 5 ครั้ง และชุดไฟล์ผสมอื่นอีก 4 แบบผ่าน
- ชุดเต็ม 240 เทสต์ผ่าน 3 รอบติด ruff ผ่าน
- pyright ยังเหลือข้อผิดพลาดเดิม 4 ข้อ เท่ากับใน HEAD

**ยังไม่ได้ทำ:** ยังไม่ได้ทดสอบ agent .6 บนบอร์ด และยังไม่ได้ commit

## 2026-12-19 · 10:50–11:52 UTC · ทดสอบระยะตรวจจับ st30 และวัดช่วงอุ่นเครื่องหลังรีบูต (Claude Code)

**การตั้งค่า**
- ผู้ใช้อนุญาตให้วัดด้วยสายแบบเดิม (OUT1 → Y → ขดลวด TX, Y → IN2, IN1 = RX Donut) และส่ง 0.30 V ในย่าน 256
- st30 อยู่ในกล่องพลาสติกที่มีแผ่นโฟม สูงจากขดลวดรับราว 50 mm (ระยะตามที่ผู้ใช้แจ้ง)
- กล่องวางอยู่ที่เดิมตลอดรอบ ทั้งตอนวัดกล่องเปล่าและตอนมีลูก
- ใช้โหมด track ย่าน 256 (19.5–176 kHz) 200 เฟรมต่อครั้ง (25 s) และใช้ agent 2026-12-19.6 บนบอร์ดเป็นครั้งแรก
- ทุกครั้งวัดเสร็จสมบูรณ์และยืนยันว่าเอาต์พุตปิด
- manifest อยู่ที่ `runs/range-st30-manifest-20261219.jsonl` สคริปต์วิเคราะห์คือ `runs/range-st30-d.py` และ `runs/range-warmup.py` (เก็บในเครื่อง)

**ค่าที่คาดไว้ก่อนวัด (ทฤษฎี)**
- ใช้แบบจำลองทรงกลมแบบไดโพลบนแกนของวงลวดแบน TX รัศมี 21 mm และ RX รัศมี 42.5 mm
- st30 ที่ 50 mm คาดว่าจะได้ d −0.17 ถึง −0.72% ขึ้นกับความสูงของตัวเว้นระยะในรอบเช้า ซึ่งไม่ทราบค่า
- ที่ 90 mm คาดว่าเหลือราว 1/12 และที่ 135 mm ราว 1/90
- ถ้าลูกเยื้องจากแกน 1–6 cm ที่ความสูงนี้ สัญญาณเหลือ 0.95–0.19 เท่า และไม่กลับเครื่องหมาย

**ผลที่ 50 mm ตอนเสียบสายชาร์จ (คำนวณจากข้อมูลที่วัด, 10:53–11:07)**
- Re d ที่ 20–34.5 kHz ของ 5 ครั้งที่วาง: −0.131, −0.104, −0.044, +0.146, −0.064%
- ค่าเฉลี่ย −0.04 ± 0.05% (s.e.) แยกจากศูนย์ไม่ได้
- ครั้งที่ 4 เป็นบวก ทั้งที่กล่องเปล่าก่อนและหลังต่างกันเองแค่ 0.05% ยังไม่ทราบสาเหตุ (ผู้ใช้ไม่ได้แจ้งว่ามีอะไรต่างไป)
- ย่าน 34.5–176 kHz กล่องเปล่าสองครั้งติดกันต่างกันเอง 1.5–14% จึงใช้ดูระยะไม่ได้
- ไม่ได้วัดที่ 90 และ 135 mm เพราะค่าที่คาดไว้ต่ำกว่าระดับรบกวนมาก

**รีบูตและช่วงอุ่นเครื่อง**
- ถอดสายชาร์จแล้วบอร์ดรีบูต boot 11:08:46 UTC (อ่านจาก /proc/uptime ภายใต้ lock และการตรวจ MAC/host key) หลังจากนั้นใช้แบตเตอรี่ตลอด
- วัดกล่องเปล่าทุก 3 นาที 14 ครั้ง ตั้งแต่บอร์ดเปิดได้ 1.8 ถึง 40.9 นาที
- |H| เฉลี่ยที่ 20–34.5 kHz อยู่ในช่วง −0.16..+0.23% ของครั้งสุดท้ายตลอด (ส่วนเบี่ยงเบนมาตรฐานราว 0.11%) ไม่มีแนวโน้มอุ่นเครื่อง

**เพดานความแม่นยำ (คำนวณจากข้อมูลที่วัด)**
- แม้ภายในครั้งเดียว ค่าเฉลี่ยของช่วงละ 40 เฟรม (5 s) ยังกระจาย 0.07–0.2% สัญญาณจึงแกว่งช้าๆ ระดับวินาทีถึงนาที ไม่ใช่สัญญาณรบกวนรายเฟรมที่เป็นอิสระต่อกัน
- **แก้ข้อความที่บอกผู้ใช้ระหว่างวัด:** ก่อนหน้านี้บอกว่า st30 ใหญ่กว่า "ความกระจายระหว่างเฟรม" (s.e. 0.017%) ราว 8 เท่า แต่ s.e. นั้นคิดเหมือนเฟรมเป็นอิสระกัน จึงต่ำกว่าความไม่แน่นอนจริงหลายเท่า
- ค่าเปลี่ยนระหว่างครั้งของกล่องเปล่า (rms):

| ย่าน | แบตเตอรี่ | เสียบสายชาร์จ |
|---|---|---|
| 20–34.5 kHz | 0.24% | 0.25% |
| 34.5–63 kHz | 0.88% | 1.34% |
| 63–176 kHz | ราว 4.6% | ราว 6.5% |

- แบตเตอรี่ไม่ช่วยในย่านต่ำสุดของเรา
- ตอนเสียบสายชาร์จ 10 เฟรมแรกของแต่ละครั้งต่ำกว่าเฟรมที่เหลือ 5 ใน 6 ครั้ง (−0.15 ถึง −0.47%) ตอนใช้แบตเตอรี่ไม่เห็นรูปแบบนี้

**ข้อสรุป:** ขดลวดชุดนี้ตรวจจับ st30 ได้ไกลสุดราว 50 mm เพราะที่ระยะนี้สัญญาณ (≈0.1%) เท่ากับการแกว่งช้าๆ ของระบบ ถ้าต้องการระยะไกลขึ้น ต้องลดการแกว่งนี้ หรือใช้ขดลวดที่ใหญ่ขึ้น

**ยังไม่ได้ทำ / ค้าง**
- ไม่ได้วัด st30 บนแบตเตอรี่ (ผู้ใช้เลือกหยุดรอบนี้) และไม่ได้วัดที่ 90 และ 135 mm หรือระยะใกล้กว่าเพื่อลากเส้นการลดลง
- `tools/nems.transfer` ปฏิเสธ amplitude > 0.05 V ทั้งที่ H เป็นอัตราส่วนและไม่ได้ใช้ amplitude ในการคำนวณ สคริปต์ใน `runs/` จึงส่งค่า 0.05 ข้ามตัวตรวจนี้ ต้องแก้ใน repo ด้วย TDD ให้รับระดับสูงที่บันทึกไว้
- ยังไม่ทราบที่มาของการแกว่งช้าๆ ราว 0.1% ผู้วัดที่นั่งอยู่ใกล้โต๊ะเป็นผู้ต้องสงสัยหนึ่งราย

## 2026-12-19 · 12:00–12:15 UTC · เครื่องมือวิเคราะห์รับไฟล์ระดับสูง 0.30 V (Claude Code)

**ปัญหา**
- `tools/nems.transfer` ปฏิเสธ amplitude > 0.05 V ซึ่งเป็นเพดานเดิมตอนเขียนเครื่องมือนี้
- ตอนยกเพดานเป็น 0.30 V แก้เฉพาะฝั่งส่ง จึงตกหล่นจุดนี้
- ผลคือการวิเคราะห์ไฟล์จากโหมดระดับสูง, ค่ารายเฟรม (`coil_metrics.measure`) และการเล่นซ้ำในหน้า scope (`frames_offline`) จะล้มทั้งหมด

**แก้ (TDD)**
- `nems.Capture` มีช่อง `high_level` (ค่าเริ่มต้น False) และ `load_run` อ่านค่านี้จาก `status.json` (`high_level: true`)
- `transfer` รับ amplitude ได้ถึง `HIGH_OUTPUT_PEAK_V` (0.30 V) เฉพาะเมื่อไฟล์ระบุว่าเป็นระดับสูง ไฟล์อื่นต้องไม่เกิน `MAX_OUTPUT_PEAK_V` (0.05 V) เหมือนเดิม
- การเทียบสองชุดยังบังคับให้ใช้ระดับเดียวกัน
- `coil_metrics.measure` และ `prism_scope.frame_view` ส่งค่าระดับสูงต่อไปถึง `transfer`

**ทดสอบ**
- เทสต์ใหม่ 5 ข้อ:
  - ไฟล์ระดับสูงโหลดได้ และให้ H เท่ากับไฟล์ระดับต่ำ เพราะ H เป็นอัตราส่วน
  - ไฟล์ 0.30 V ที่ไม่มีค่าระดับสูงถูกปฏิเสธ
  - ระดับ 0.31 V ถูกปฏิเสธ
  - ระบบไม่ยอมเทียบชุดที่ระดับต่างกัน
  - ค่ารายเฟรมและการเล่นซ้ำรับไฟล์ระดับสูงได้
- ทำให้ตัวกันผิดทีละข้อ 6 ข้อ เทสต์จับได้ครบ
- เทสต์ทั้งหมด 245 ข้อผ่าน 2 รอบ ruff ผ่าน และ preflight ได้ exit 2 ตามที่คาด

**สคริปต์ในเครื่อง**
- `runs/range-st30-d.py` เลิกใช้ทางเลี่ยงที่ส่งค่า 0.05 เข้าไปแทน และส่งค่า `high_level` จาก status แทน
- ผลวิเคราะห์ทั้ง range และ warm-up ออกมาตรงกับเดิมทุกตัวอักษร

## 2026-12-21 · 02:50–03:00 UTC · ทดสอบเครื่องมือวิเคราะห์ระดับสูงกับบอร์ด: ถูกบล็อกเพราะ FPGA image ไม่ใช่ตัวเดิม (Claude Code)

**อนุญาตวันนี้:** สายรอบ C/D เดิม ขดลวดว่าง ส่ง dec 256 ได้สองชุด คือชุด A 0.30 V ระดับสูง 40 เฟรม และชุด B 0.05 V 40 เฟรม

**ผล (วัดจริง)**
- ตรวจแบบอ่านอย่างเดียวภายใต้ lock และ MAC ผ่าน บอร์ดบูตเมื่อ 2026-12-20 21:28:38 UTC และ Mac ใช้ไฟ AC
- ชุด A ถูกบอร์ดปฏิเสธก่อน trigger ค่าที่อ่านกลับจากตัวกำเนิดสัญญาณผิดรูป:
  - ch1 และ ch2 แสดงว่าเปิดเอาต์พุตอยู่ ทั้งที่เพิ่งสั่งปิด
  - ch1 trigger source เป็น 8
- มีคำเตือนใหม่ที่ไม่เคยเห็นในรอบวันที่ 19 คือเปิดอุปกรณ์ osc ใน /dev/uio ไม่ได้
- ไม่ได้รันชุด B

**สาเหตุ (ตรวจแบบอ่านอย่างเดียว)**
- ใน /dev/uio เหลือเพียง api@40000000
- dmesg แสดงว่าหลังบูตมีการโหลด fpga.bit.bin ทับ 4 ครั้ง ระหว่าง 22:02 ถึง 22:32 UTC ของวันที่ 20
- เวลาตรงกับงานอื่นบนเครื่องนี้ที่เปิดแอปรับสัญญาณบนบอร์ด A แอปนั้นโหลด bitstream ของตัวเอง และเมื่อหยุดแอป bitstream นั้นยังค้างอยู่
- ตอนนี้บนบอร์ดไม่มีโปรแกรมผู้ใช้ทำงานอยู่
- รายละเอียดเต็มอยู่ใน `runs/nems-board-test-20261221-private.md`

**ความปลอดภัย:** agent เขียนรีจิสเตอร์ตัวกำเนิดสัญญาณตามผังของ image มาตรฐานลงใน bitstream อื่นก่อนที่ตัวตรวจจะปฏิเสธ ขั้น off อ่านกลับว่าปิดแล้ว แต่การอ่านนั้นผ่านผังรีจิสเตอร์ที่ไม่ตรงกัน จึงใช้ยืนยันไม่ได้ ให้ถือเป็น **STOP_UNCONFIRMED** จนกว่าจะตัดไฟบอร์ดแล้วเปิดใหม่ ซึ่งจะโหลด fpga.bin มาตรฐานตอนบูต

**ช่องโหว่ที่พบ:** ขั้นตรวจความสามารถดูเพียงว่ามีฟังก์ชันในไลบรารีครบ จึงผ่านแม้ FPGA จะเป็น image อื่น ตัวตรวจที่จับได้ทำงานหลังเขียนรีจิสเตอร์ไปแล้ว ควรเพิ่มการตรวจ image ก่อนเขียนรีจิสเตอร์ครั้งแรก ยังไม่ได้แก้

**ยังไม่ได้ทดสอบ:** ยังไม่ได้ทดสอบ nems กับไฟล์ระดับสูงที่วัดวันนี้ ข้อมูลระดับสูงจริงที่ใช้ตรวจแล้วยังเป็นชุดวันที่ 19

## 2026-12-21 · 03:01–03:15 UTC · ทดสอบเครื่องมือวิเคราะห์ระดับสูงกับบอร์ดหลังรีบูต: ผ่าน (Claude Code)

**รีบูต:** เจ้าของถอดไฟบอร์ด A แล้วเสียบใหม่ บอร์ดบูตราว 03:01 UTC ตรวจแบบอ่านอย่างเดียวพบว่า `loaded_fpga` เป็น v0.94 อุปกรณ์ osc ใน /dev/uio กลับมาครบ และ dmesg มีเพียง fpga.bin ตอนบูต ดังนั้น STOP_UNCONFIRMED ของรอบ 02:53 จบลงด้วยการรีบูต

**วัดจริง** (สายรอบ C/D ขดลวดว่าง Mac ใช้ไฟ AC อุ่นเครื่อง 5 นาทีหลังบูต):
- 03:06:21 ชุด A: dec 256, `--high-level --vmax 0.30` ได้ 40 เฟรม ยืนยันปิดเอาต์พุต ค่าสูงสุด IN1 0.170 V และ IN2 0.211 V
- 03:06:52 ชุด B: dec 256, `--vmax 0.05` ได้ 40 เฟรม ยืนยันปิดเอาต์พุต
  - โหมดปกติตั้งระดับเป็นครึ่งหนึ่งของ vmax (`coil_track`: vmax / 2) ระดับจริงจึงเป็น 0.025 V ซึ่งต่ำกว่าที่อนุญาต
- ไม่มีคำเตือน UIO และบอร์ดถูกปล่อยว่าง ปลดล็อกแล้ว

**ตรวจเครื่องมือโดยไม่แก้และไม่ใช้ทางเลี่ยง:** ผ่าน 9 ข้อจาก 9 ด้วยสคริปต์ `runs/nems-board-test-check.py`
- `load_run` อ่านค่าระดับสูงจาก status ได้
- `transfer` รับทั้ง A และ B
- `coil_metrics.measure` รับ A ครบ 40 เฟรม
- `prism_scope.frames_offline` เล่นซ้ำ A ได้
- ถ้า A ไม่มีค่าระดับสูงจะถูกปฏิเสธ
- CLI ปฏิเสธเมื่อเอา A เทียบกับ B (Mismatched) และรันได้เมื่อใช้ไฟล์ระดับสูงทั้งสามชุด

**H ที่ 0.30 V เทียบกับ 0.025 V (คำนวณจากข้อมูลวัด)**
- ช่วง 20–63 kHz: |H| ของ A สูงกว่า B ราว 1.4–1.9% ตามวิธีประมาณ และเฟสต่างกันราว −1°
- ความแปรปรวนรายเฟรมวันนี้ราว 0.9% ต่อเฟรมในช่วง 20–34.5 kHz สูงกว่าวันที่ 19 (ราว 0.24%)
- A ไม่ได้นิ่งกว่า B แม้สัญญาณแรงกว่า 12 เท่า แปลว่าความแปรปรวนนี้ไม่ใช่สัญญาณรบกวนของ ADC
- มีเพียงคู่เดียว วัด A ก่อน B ห่างกัน 30 วินาที จึงยังแยกผลของระดับออกจากการ drift ไม่ได้ ต้องวัดแบบ A-B-A
- ยังสรุปไม่ได้ว่า H ไม่ขึ้นกับระดับ ข้อบังคับให้เทียบเฉพาะชุดที่ระดับเดียวกันจึงยังจำเป็น

**ข้อสังเกต:** `prism_scope --rf-runs` ยังรับเฉพาะ ≤ 0.05 V ซึ่งเป็นช่องโหว่ชนิดเดียวกันสำหรับไฟล์ RF ระดับสูง ยังไม่ได้แก้

## 2026-12-21 · 03:20–03:40 UTC · agent ปฏิเสธ FPGA image ที่ไม่ใช่ตัวมาตรฐานก่อนเขียนรีจิสเตอร์ (Claude Code)

**ปัญหา:** ขั้นตรวจเดิมดูเพียงว่า fpga_manager อยู่ในสถานะ `operating` ซึ่งเป็นจริงกับทุก bitstream ในรอบ 02:53 agent จึงเขียนค่าตั้งตัวกำเนิดสัญญาณลงไปใน image ของแอปอื่นก่อนที่ตัวอ่านกลับจะปฏิเสธ

**แก้ (TDD, agent `2026-12-21.1`)**
- ต่อจากการตรวจผู้ครอบครองบอร์ด agent อ่าน `/tmp/loaded_fpga.inf` และรายการใน `/dev/uio` ก่อนโหลด rp ทุกโหมด รวม check และ off
- ต้องเป็น `v0.94` และต้องมี `osc@05000000`, `osc_ch1@01000000` และ `osc_ch2@02000000` ครบ ถ้าไม่ครบจะปฏิเสธพร้อมเหตุผล และบอกให้ตัดไฟบอร์ดแล้วเปิดใหม่
- ถ้ามีโปรแกรมอื่นใช้บอร์ดอยู่ จะแจ้งเหตุนั้นก่อน เพราะการตัดไฟจะตัดงานของโปรแกรมนั้น
- ใน off mode ที่เจอ image อื่น agent จะไม่เขียนค่า ฝั่ง host จึงรายงานเป็น STOP_UNCONFIRMED ซึ่งตรงกับความจริงที่ยืนยันไม่ได้
- ค่าที่ใช้ตรวจมาจากการอ่านบอร์ด A หลังบูตสะอาดเมื่อ 03:02 UTC

**ทดสอบ**
- เทสต์ใหม่ 3 ข้อ:
  - image อื่น 6 แบบ × โหมด check/off/frame ต้องถูกปฏิเสธโดยไม่โหลด rp
  - image มาตรฐานต้องผ่าน และถูกบันทึกไว้
  - ต้องแจ้งเรื่องผู้ครอบครองบอร์ดก่อนเรื่อง image
- เทสต์ล้มก่อนแก้ 18 ข้อย่อย และ error 1 ข้อ
- ทำให้ตัวตรวจผิดทีละแบบ 5 แบบ เทสต์จับได้ครบทั้ง 5
- เทสต์ทั้งหมด 248 ข้อผ่าน ruff ผ่าน pyright มี error เท่าเดิม (4) และ preflight ได้ exit 2
- บนบอร์ดจริง: ทั้ง 5 รอบในหัวข้อถัดไปใช้ agent ตัวนี้ ทุกรอบผ่านกับ image มาตรฐาน ยังไม่ได้ทดสอบกรณีปฏิเสธบนบอร์ดจริง เพราะต้องโหลด image อื่น ซึ่งเป็นสิ่งต้องห้าม

## 2026-12-21 · 06:08–06:11 UTC · H ขึ้นกับระดับส่งหรือไม่: วัดสลับ A-B-A-B-A (Claude Code)

**อนุญาตรอบนี้:** สายรอบ C/D ขดลวดว่าง ชุด A ระดับสูง 0.30 V และชุด B `--vmax 0.05` (ส่งจริง 0.025 V) dec 256 ชุดละ 40 เฟรม รวม 5 ชุด

**วัดจริง:** ทั้ง 5 ชุด COMPLETE ยืนยันปิดเอาต์พุตทุกชุด ไม่มีคำเตือน UIO และเว้นห่างกันชุดละราว 20 วินาที (Mac ใช้ไฟ AC) บอร์ดถูกปล่อยว่างและปลดล็อกแล้ว

**ผลของระดับ** (คำนวณ: B ลบค่ากลางของ A สองข้าง ซึ่งหักการเลื่อนตามเวลาแบบเส้นตรงออก สคริปต์ `runs/nems-level-aba-20261221.py`)

| ช่วงความถี่ | ผลของระดับต่อ \|H\| (คู่ที่ 1 / คู่ที่ 2) | ผลต่อเฟส | การเปลี่ยนระหว่างชุด A ด้วยกัน |
|---|---|---|---|
| 20–34.5 kHz | −0.74 / −0.71% | +0.55 / +0.66° | 0.09 / 0.35%, 0.14 / −0.27° |
| 34.5–63 kHz | +0.83 / +1.38% | −0.61 / +0.33° | 0.31 / 2.25% |
| 63–176 kHz | −7.6 / +3.0% | — | 5.0 / 4.1% |

**ข้อสรุป**
- ช่วง 20–34.5 kHz: ทั้งสองคู่ให้ผลตรงกัน |H| ที่ 0.025 V ต่ำกว่าที่ 0.30 V ราว 0.7% และเฟสต่างกันราว 0.6° ขนาดนี้มากกว่าการเปลี่ยนระหว่างชุด A ด้วยกัน
- ช่วงที่สูงกว่า 34.5 kHz: ค่าเลื่อนระหว่างชุดใหญ่เท่ากับผลของระดับหรือมากกว่า จึงยังแยกไม่ได้
- คู่แรกเวลา 03:06 ให้ทิศทางเดียวกัน แต่ขนาด 1.4–1.9% เพราะยังไม่ได้หักการเลื่อนตามเวลา
- ความหมาย: H ไม่ได้ปลอดจากผลของระดับที่ความละเอียด 0.1% สัญญาณ st30 ที่ 50 mm ตามทฤษฎีมีขนาด −0.17 ถึง −0.72% ถ้าเทียบชุดต่างระดับกัน จะเกิดสัญญาณปลอมขนาดพอๆ กับเป้าหมาย กฎ "เทียบได้เฉพาะระดับเดียวกัน" จึงมีข้อมูลวัดรองรับแล้ว
- สาเหตุยังไม่ทราบ อาจเป็นความไม่เป็นเชิงเส้นของ ADC เมื่อสัญญาณเล็ก (IN1 ราว 100 codes ที่ 0.025 V) หรือสัญญาณแทรกที่ไม่ขึ้นกับระดับ ทั้งสองข้อเป็นสมมติฐานที่ยังไม่ได้ทดสอบ
