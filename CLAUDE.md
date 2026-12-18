# PRISM-R · Claude Code handoff

ผู้ใช้มอบหมาย Claude Code ให้รับช่วงทดสอบ Red Pitaya STEMlab 125-14 ตัวจริงด้วยสาย loopback ภายหลังรอบออฟไลน์ เริ่มจากอ่าน [SESSION_LOG.md](SESSION_LOG.md), [WIRING.md](WIRING.md), [Codex-Phase2.md](Codex-Phase2.md) และ radar_phase2/hardware.py ตอบผู้ใช้และเขียน log ภาษาไทย

## ขั้นที่เริ่มได้ทันที

- ตรวจสถานะล่าสุดจากผู้ใช้ก่อน ข้อมูลเดิมคือขดลวดและชุดสวิตช์ยังต่ออยู่ ห้ามถือว่าคำขอให้ทดสอบบอร์ดเป็นการยืนยันการเดินสายหรืออนุญาตจ่ายสัญญาณ
- ทำงานเฉพาะใน RP-Radar อ่าน PRISM เดิมได้ ห้ามรันสคริปต์เดิมเพื่อเริ่มงาน หยุด process เปลี่ยนสวิตช์ ตั้งค่า FPGA แก้ firmware หรือ deploy ห้าม RF และห้ามต่อผ่าน coil, amplifier หรือ antenna
- ตรวจซ้ำออฟไลน์ด้วย python3 -m unittest discover -v และ python3 -m radar_phase2 preflight (คาด exit 2, ready=false) ถ้าต้องการตรวจเส้นทางจำลองใช้ python3 -m radar_phase2 hil --mock
- ตรวจสถานะ Ethernet ใน Mac ด้วย ifconfig en5 และดู arp -an เฉพาะรายการบอร์ด ถ้าไม่มีลิงก์ให้รายงานการต่อสาย LAN และรอ IP ที่ยืนยันแล้ว ห้ามสแกนหาอุปกรณ์หรือถือว่า IP เก่ายังถูกต้อง

## รอบบอร์ดจริงเมื่อสายพร้อมและได้รับการยืนยัน

1. ขอผู้ปฏิบัติงานยืนยันตาม WIRING.md ให้ครบ ทั้งหยุด PRISM ปิดเอาต์พุต ถอดวงจรเดิม ต่อ OUT1 → IN1 และ OUT2 → IN2 ตรวจ revision, jumper, termination และ loading แล้ว แยกการยืนยันนี้ออกจากการอนุญาตให้เปิด Output
2. เริ่มด้วยการตรวจแบบอ่านอย่างเดียวบนบอร์ดที่ระบุโดยผู้ใช้ ตัวตนของ Board A (hostname, IP, interface, eth0 MAC) และ known_hosts อยู่ใน board_a.env ในเครื่อง ไม่อยู่ใน git ตรวจ host key กับ BOARD_A_KNOWN_HOSTS และตัวตนตาม onboard_env.py ห้ามปิด host-key verification หรือบันทึกรหัสผ่าน หยุดหากตัวตนไม่ตรงหรือไม่มีสิทธิ์
3. ตรวจ OS, รุ่นบอร์ด, API, สถานะผู้ครอบครองบอร์ด และความสามารถโดยไม่เริ่ม acquisition/generator ห้ามใช้ API ที่ reset ค่าเมื่อ init ถ้า PRISM/DMA/SCPI ยังทำงาน ให้รายงานแล้วหยุด ห้ามแย่งการควบคุม
4. ตรวจข้อกำหนดใน WIRING.md และทำ transport จริงแยกจาก mock เฉพาะเมื่อยืนยันความสามารถได้ ตรวจ hardware frame origin ร่วม ADC/DAC, ARB 16384 จุดต่อช่องที่ 29.802322 Hz, decimation 256, finite burst และ watchdog บนบอร์ดที่ตัดได้แม้ host หลุด ถ้าข้อใดพิสูจน์ไม่ได้ให้คง BLOCKED ห้ามลบ guard เพียงเพื่อให้รันผ่าน ห้ามเปลี่ยนไปใช้ mock แทนข้อมูลจริง
5. หลังตรวจซอฟต์แวร์และการต่อสายครบ และผู้ปฏิบัติงาน opt in โดยชัดแจ้ง จึงเริ่มด้วย equal-waveform calibration แบบจำกัดหนึ่งเฟรม ไม่เกิน 50 mV peak ที่โหลด 50 Ω ต่อช่อง offset ศูนย์ แล้วตรวจ gain, phase, delay, samples, clipping และ drift ก่อนเก็บ leakage-only และ full ห้ามส่ง chirp 5–45 MHz จริง ใช้เฉพาะ waveform แบบยืดเวลา 19.53125–175.78125 kHz ปิดทั้งสองช่องใน finally และตรวจ readback รวมถึงกรณี timeout และ interruption ถ้ายืนยันไม่ได้ให้รายงาน STOP_UNCONFIRMED
6. บันทึกหลักฐานแต่ละรอบใน runs/ แยกโฟลเดอร์และต่อท้าย SESSION_LOG.md ระบุเวลาจริง ขั้นที่ทำ สิ่งที่ไม่ได้ทดสอบ และ blocker ทำกราฟจาก IN1/IN2 ที่บันทึกจริงเท่านั้น ติดป้าย WIRED LOOPBACK WITH SYNTHETIC ECHO ห้ามตีความเป็นการวัดเพดานจริง
