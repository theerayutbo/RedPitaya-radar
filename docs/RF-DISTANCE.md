# Phase 3E · RF hand gap calibration · EN / TH

[ภาษาไทย](#thai) · [English](#english) · [Phase 3D RF](RESONANCE.md)

```sh
python3 -m tools.prism_scope --distance-demo --lang th
```

## Thai

**ทดลองออฟไลน์** คำสั่งด้านบนเปิด GUI บนเครื่อง ใช้ข้อมูลจำลองทั้งหมด ไม่ติดต่อบอร์ด เลือกปุ่ม 1, 2, 3, 5 และ 10 เพื่อดูช่วงสอบเทียบ กดปุ่ม 4 สีส้มเพื่อดูช่วงทดสอบที่แยกไว้ ตัวอย่าง 4 ซม. อ่านได้ราว 4.1 ซม. ค่านี้แสดงวิธีทำงานของซอฟต์แวร์เท่านั้น ยังไม่ทราบความแม่นยำหรือระยะไกลสุดที่วัดได้จริง

**ใช้กับชุด PRISM เดิม** เลือกภาษา TH ได้บนหน้าจอ RF ทั้งโหมดสดและย้อนหลัง ใช้ [คำสั่งและข้อควรตรวจ Phase 3D](RESONANCE.md) เมื่อต้องการส่ง RF จริง การเปิดหน้าสอบเทียบหยุดภาพที่เลือกไว้เท่านั้น บอร์ดยังคงทำงานจนครบรอบ หากมีไฟล์เดิมให้เปิดดูย้อนหลังได้โดยไม่เปิด OUT1

```sh
python3 -m tools.prism_scope --replay runs/scope-XX/stream.npz --lang th
python3 -m tools.prism_scope --rf-runs runs/AIR_BEFORE runs/HAND runs/AIR_AFTER --lang th
```

แทนชื่อโฟลเดอร์ด้วยข้อมูลจริง เลือกอย่างใดอย่างหนึ่ง กรณีข้อมูลสามช่วง ใช้เฉพาะช่วงทดสอบสำหรับระยะ ต้องมีช่วงนิ่งอย่างน้อย 5 เฟรมในกลุ่มนั้น

### เก็บจุดอ้างอิง

1. ยึดสายและขดลวดให้นิ่ง วัดระยะตั้งฉากจากระนาบขดลวดถึงผิวฝ่ามือ ใช้มือเดิมและท่าเดิม วางขนานตรงกลาง คงระดับส่ง ตำแหน่งคน และวัสดุรองเดิมในแต่ละรอบ หลีกเลี่ยงแหวน นาฬิกา และการแตะวงจร
2. เริ่มด้วยรอบว่างหนึ่งรอบ ตรวจว่าไม่มีการแจ้งเตือนผิด เว้นพื้นที่ให้ว่างทุกครั้งจนจบ AIR CAL ก่อนนำมือเข้ามา ค้างอย่างน้อย 1–2 วินาทีที่ระยะทราบค่าแล้วถอนมือ
3. เลือกเฟรมช่วงท้ายที่มืออยู่นิ่งจากกราฟประวัติ กด **สอบเทียบ** เลือกระยะจริง กด **บันทึก / แทนที่จุด** แล้วกด **บันทึกโปรไฟล์** เพื่อเก็บ JSON การกดซ้ำที่ระยะเดิมแทนที่ค่าเก่า
4. ใช้หนึ่งรอบต่อระยะ เปิดรอบถัดไป กด **โหลดโปรไฟล์** เลือก JSON ล่าสุดก่อนเพิ่มจุด ทำจนครบ **1, 2, 3, 5 และ 10 ซม.** เก็บไฟล์ใหม่หลังเพิ่มจุดทุกครั้ง โปรแกรมแยกโปรไฟล์จำลอง ย่านต่ำ และ RF จริงออกจากกัน
5. โหลดโปรไฟล์ครบชุดในรอบใหม่ผ่านปุ่มสอบเทียบก่อนพิมพ์ START RF หรือโหลดหลังจบรอบแล้วดูย้อนหลัง เมื่อผ่านเกณฑ์จะเห็นค่าประมาณและกราฟระยะตามลำดับเฟรม สีส้มคือเฟรมที่เลือก ช่องว่างคือช่วงที่ระบบงดประมาณ ปุ่ม CSV ส่งออกค่ารายเฟรมตามโปรไฟล์ที่เปิดอยู่ ไฟล์ scope.html และ stream.npz เดิมไม่ถูกแก้ไข
6. ทดสอบซ้ำอิสระที่ 4 และ 7 ซม. สลับลำดับการเข้าและถอนมือ เก็บทั้งความคลาดเคลื่อนและสัดส่วนที่ระบบแสดง — รวมถึงรอบว่าง ห้ามใช้จุดสอบเทียบเดิมประเมินความแม่นยำ

**ถ้าระบบไม่แสดงระยะ** จุด ⚠ หมายถึงค่าฐานไม่เข้ากันหรือจุดอ้างอิงซ้อนกันหรือเรียงกลับทาง ให้ตรวจสาย ท่ามือและเก็บจุดนั้นซ้ำ หาก 10 ซม. แยกจากพื้นที่ว่างไม่ได้ ให้เก็บโปรไฟล์บางส่วนไว้ก่อน ระบบงดประมาณทั้งชุดเมื่อยังไม่มี 5 จุดที่แยกได้ และไม่เติมค่าจำลองลงในข้อมูลจริง

**การอ่านสถานะ** ผลจับคู่ระยะและผลตรวจมือเป็นคนละค่า ที่ระยะไกลสัญญาณอาจต่ำกว่าเกณฑ์ตรวจมือของ Phase 3D ถึงแม้จะตรงกับโปรไฟล์ การเลื่อนของค่าฐานหรือวัตถุอื่นก็อาจให้ผลใกล้เคียงกัน ให้ตีความระยะเฉพาะเมื่อทราบว่ามืออยู่ในท่าและแนวเดียวกับที่สอบเทียบ

## English

The demo is a synthetic exercise. The five buttons select steady reference plateaus. The amber **4** button selects a separate simulated check segment excluded from the fit. Its estimate is a software example. Real hand accuracy and reliable reach are unknown.

### Record the five references

1. Use the [Phase 3D guide](RESONANCE.md) for RF operation, wiring, explicit terminal confirmation and shutdown. The GUI works on recorded RF data with no transmission. Freezing the display does not stop an active run.
2. Use the same hand, centred and parallel. Measure the perpendicular gap from the coil plane to the palm surface. Keep drive, cables, spacer material and posture consistent. Take an empty control. Leave each run clear through AIR CAL, hold at one known gap for 1–2 seconds and withdraw.
3. Select the end of a steady interval on the history plot. Choose **Calibrate → Known gap → Save / replace point → Save profile**. Replacing a point overwrites the reading at that gap. Save partial JSON profiles between runs.
4. In each subsequent run choose **Load profile** with the latest JSON, add the next reference and save again. Collect 1, 2, 3, 5 and 10 cm. The error marker ⚠ identifies an incompatible air reference, overlap or reversal. If a gap cannot be distinguished, retain the partial profile. The five-point estimator stays unavailable.
5. Load the finished profile before starting a fresh RF run or during replay. CSV export uses the currently loaded profile. A stored snapshot does not embed later GUI edits. Keep the profile with the raw measurements. The history uses frame index. Blank segments indicate withheld estimates. The simulated, measured RF and legacy low-band profile formats are kept separate.
6. Repeat independent trials at 4 and 7 cm with varying approach order. Report errors and the fraction of withheld estimates separately. Check empty trials for false estimates. A profile match can occur below the Phase 3D hand threshold or during drift. Interpret the estimate only with a known hand in the calibrated pose.

### Model and limits

- The detector still uses adaptive air. For distance, retain the initial air response from each run. Compute signed peak shift in MHz and percent attenuation from the median of the response ratios in 22–25.5 MHz using reliable bins. CSV includes both the adaptive and fixed-air measurements.
- Use medians of five consecutive clear frames. Each must show a negative shift and positive drop past the air noise floors. The floors are 4.45 times the air median absolute deviation, with minima 0.05 MHz and 2 percentage points. Maximum within-window deviations from the median are 0.35 MHz and 6 points. Exclude transitions, bad frames, gaps over 350 ms when timestamps exist, and non-test stages of legacy RF rounds.
- The displayed ± is the larger of the maximum deviation and the noise floor. It is a screening tolerance. Across references the air peaks must agree within 0.5 MHz and the larger air band response must be at most 1.15 times the smaller. Responses must weaken in both features as gap increases. Adjacent spread intervals must separate in at least one feature.
- Scale each feature by its span across the five points. Project the current pair onto each adjacent line segment in that plane. Use the closest projection and interpolate the two labelled gaps. Reject normalised residuals over 0.10 and responses outside the endpoint tolerances. Never extend past 1 or 10 cm. These thresholds are experimental.
- CSV columns include air_shift_mhz, air_drop_percent, estimated_cm and estimate_status. No time of flight or universal hand model is assumed. File metadata cannot verify hand identity, pose or cable placement.

### Tests

```sh
python3 -m unittest tests.test_rf_gap tests.test_resonance tests.test_prism_scope -v
node tests/scope_ui.cjs
```

The Python tests use simulated ADC frames. Node tests use a mock DOM and canvas. Browser layout and real-board distance performance require separate checks.
