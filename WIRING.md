# PRISM-R · รายการตรวจก่อน Wired HIL

**สถานะ BLOCKED** ชุดนี้ไม่มี transport สำหรับยิงสัญญาณจริง ขณะชุด PRISM เชื่อมอยู่ให้ทำเฉพาะงานออฟไลน์ รายการนี้ใช้สำหรับรอบแยกในอนาคต ซอฟต์แวร์ยืนยันการต่อสายแทนผู้ปฏิบัติงานไม่ได้

## ก่อนต่อสาย

- [ ] ระบุรุ่นและ revision ให้ชัด ตรวจคู่มือบอร์ดจริง โดยเฉพาะความต่างระหว่าง original และ Gen 2
- [ ] หยุด PRISM, DMA, SCPI และเว็บแอปที่ครอบครองบอร์ด ตรวจว่าเอาต์พุตทั้งสองปิดแล้ว ตัดไฟก่อนเปลี่ยน jumper หรือสาย ถอด coil, switching board, amplifier และเสาอากาศออกทั้งหมด
- [ ] แยกสาย coax สั้นชนิดและความยาวใกล้กันสองเส้น OUT1 → IN1 และ OUT2 → IN2 ห้ามต่อเอาต์พุตเข้าหากัน ห้ามต่อวงจรส่งออกอากาศ
- [ ] ตรวจ input range, jumper, termination, loading และแรงดันที่โหลดจริง รุ่น original มีอินพุต 1 MΩ / 10 pF และเอาต์พุตสำหรับโหลด 50 Ω ต้องมี termination 50 Ω ที่อินพุตแต่ละช่องตามคู่มือสำหรับการสอบเทียบ หลีกเลี่ยงการ terminate ซ้ำ ตรวจหน่วย peak, peak-to-peak และการตั้งโหมดโหลดให้แน่ชัด

ดู [สเปก STEMlab 125-14](https://redpitaya.readthedocs.io/en/latest/developerGuide/hardware/ORIG_GEN/125-14/top.html) และ [คำแนะนำการสอบเทียบ](https://redpitaya.readthedocs.io/en/latest/appsFeatures/systemtool/calibration/calibration.html)

## ก่อนพัฒนาและปลดล็อกตัวควบคุมบอร์ดจริง

- [ ] ตรวจ revision, OS, rp API และ FPGA ที่ใช้อยู่แบบอ่านอย่างเดียวในรอบที่ได้รับอนุญาต ห้ามโหลดภาพใหม่ ตรวจ API readback และสิทธิ์ครอบครองบอร์ดเพียงโปรแกรมเดียว ยืนยันการตั้งค่า decimation 256 และ sampling rate จริงของทั้งสองช่อง
- [ ] ยืนยัน ARB 16,384 จุดต่อ DAC หนึ่งตารางต่อเฟรม อัตราเล่นตาราง 29.802322 Hz, sweep 19.53125–175.78125 kHz, ไม่มีสัญญาณ 5–45 MHz ที่ขั้วจริง ตรวจเวลาจริงและการเริ่มพร้อมกันของ DAC ทั้งคู่
- [ ] พิสูจน์ hardware trigger และตำแหน่งเริ่มเฟรมร่วมกับ ADC สองช่อง หรือออกแบบ marker และช่วง guard ที่ตรวจได้ การ sync เฉพาะ DAC และการสั่งจาก PC สองครั้งไม่พิสูจน์ ADC sync การใช้ correlation กับ IN1 อย่างเดียวคลุมเครือเพราะซ้ำทุก 512 จุด ใน mock ใช้ correlation หลังยืนยัน frame origin แล้วเท่านั้น
- [ ] พิสูจน์ finite burst หนึ่งเฟรม, zero offset, ค่าเริ่มต้นและค่าสุดท้ายปลอดภัย และ watchdog ที่บอร์ดตัดเอาต์พุตทั้งสองเองได้แม้ host ตายหรือ LAN หลุด มี timeout ฝั่ง host 250 ms สำหรับ mock แยกจาก watchdog ตรวจการปิดทั้งสองช่องและ readback ทุกกรณีรวมถึง error และ interruption หากยืนยันไม่ได้ให้คง BLOCKED
- [ ] หลังยืนยันข้อกำหนดข้างต้นจึงพัฒนา transport ที่ตรวจเงื่อนไขก่อน arm และให้ผู้ปฏิบัติงานยืนยันการเดินสายพร้อม opt-in แยกกัน ตัวเลือก CLI สองตัวอย่างเดียวไม่เปิดเอาต์พุต

อ้างอิง [Signal Generator](https://redpitaya.readthedocs.io/en/latest/appsFeatures/remoteControl/command_list/commands-gen.html), [Acquisition and generation](https://redpitaya.readthedocs.io/en/latest/appsFeatures/introAcqGen.html) และ [Sampling rate and decimation](https://redpitaya.readthedocs.io/en/latest/appsFeatures/examples/acquisition/acqRF-samp-and-dec.html) คู่มือรองรับ ARB และ burst แต่ยังไม่มีหลักฐานยืนยัน watchdog และ frame origin ของบอร์ดนี้

## เกณฑ์รับเฟรมในรอบทดลองภายหลัง

- [ ] เทียบสองช่องด้วย waveform เดียวกันก่อน จำกัดเริ่มต้นไม่เกิน 50 mV peak ต่อช่องที่โหลด 50 Ω ที่ตรวจแล้ว offset 0 V ตรวจแรงดัน gain, interchannel delay, phase, clipping และความครบถ้วนของ sample
- [ ] เก็บ leakage-only และ full ที่ gain และ timing เดียวกัน เก็บ IN1 และ IN2 จริงทั้งสองรอบ ตรวจ drift และจัดแนวก่อนลบเชิงซ้อน แสดงกราฟจาก ADC จริงเท่านั้น
- [ ] เกณฑ์ของ mock เป็นสมมติฐานสำหรับทดสอบโค้ด ได้แก่ delay ระหว่างช่องไม่เกิน 4 samples, gain correction 0.8–1.2, phase ไม่เกิน 0.1 rad, drift ระหว่าง background กับ full ไม่เกิน 2 samples และ 2% เกณฑ์เหล่านี้ยังไม่ผ่านการรับรองสำหรับบอร์ดจริง
