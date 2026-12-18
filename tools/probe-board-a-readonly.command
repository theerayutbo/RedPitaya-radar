#!/bin/zsh
# PRISM-R · ตรวจ Board A แบบอ่านอย่างเดียว (read-only first contact)
#
# รันได้เมื่อผู้ใช้อนุญาตใน session นั้นเท่านั้น ห้ามรันระหว่างที่ session อื่นถือ ~/Projects/.rp-board-lock
# สคริปต์ไม่ import rp (rp_Init รีเซ็ต generator/acquisition) ไม่เปิด SCPI server (เขียน FPGA ใหม่ทุกครั้งที่เริ่ม)
# ไม่เรียก HTTP ของบอร์ด ไม่อ่าน /dev/mem และไม่เขียนไฟล์บนบอร์ด (นอกจากบันทึก login ปกติของ sshd)
# รหัสผ่าน ssh ให้ผู้ปฏิบัติงานพิมพ์เองทุกครั้ง สคริปต์ไม่เก็บรหัสผ่าน
#
# ใช้งาน: tools/probe-board-a-readonly.command            (ตรวจจริง ต้องได้รับอนุญาตก่อน)
#         tools/probe-board-a-readonly.command --dry-run  (พิมพ์คำสั่งฝั่งบอร์ดโดยไม่ติดต่อบอร์ด)
set -u
cd "${0:A:h}/.." || exit 1
# ตัวตนและ known_hosts ของบอร์ดอยู่ใน board_a.env ในเครื่อง (ไม่อยู่ใน git ดู board_a.env.example)
[[ -f ./board_a.env ]] || { echo "ไม่พบ board_a.env คัดลอกจาก board_a.env.example แล้วกรอกค่า"; exit 1; }
source ./board_a.env
host=$BOARD_A_IP
kh=$BOARD_A_KNOWN_HOSTS
lock=$HOME/Projects/.rp-board-lock

remote_script=$(cat <<'EOF'
set -u
h=$(cat /proc/sys/kernel/hostname)
m=$(cat /sys/class/net/eth0/address)
echo "hostname=$h"
echo "eth0_mac=$m"
if [ "$h" != "$want_h" ] || [ "$m" != "$want_m" ]; then
    echo "IDENTITY_MISMATCH: stop"
    exit 3
fi
echo "== time"; date -u; echo "uptime_s=$(cut -d' ' -f1 /proc/uptime)"; echo "boot_id=$(cat /proc/sys/kernel/random/boot_id)"
echo "== os"; cat /root/.version 2>/dev/null; head -5 /opt/redpitaya/version.txt 2>/dev/null; ls /opt/redpitaya 2>/dev/null | tr '\n' ' '; echo
grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release 2>/dev/null; uname -r
echo "== model"; tr -d '\000' < /proc/device-tree/model 2>/dev/null; echo
echo "== fpga (file only, no register access)"; cat /tmp/loaded_fpga.conf 2>/dev/null; ls /opt/redpitaya/fpga 2>/dev/null | tr '\n' ' '; echo
echo "== python and rp files (rp is not imported)"; python3 --version 2>&1
python3 -c 'import numpy; print("numpy", numpy.__version__)' 2>&1
ls /opt/redpitaya/lib/python 2>/dev/null | tr '\n' ' '; echo
ls /opt/redpitaya/lib 2>/dev/null | grep -i '^librp' | tr '\n' ' '; echo
echo "== services"
for s in redpitaya_scpi redpitaya_nginx prism-onboard mis-t3 jupyter; do printf '%s: ' "$s"; systemctl is-active "$s" 2>&1; done
echo "-- systemd jobs"; systemctl list-jobs --no-legend --no-pager 2>&1
echo "== processes"; ps -eo pid,etime,comm,args | grep -E 'scpi|python|stream|v1_|mis|nginx|jupyter|rp_' | grep -v grep
echo "== listening sockets"; ss -ltnp 2>/dev/null || cat /proc/net/tcp
echo "== established sockets"; ss -tn state established 2>/dev/null
echo "== board-side locks"; ls -ld /run/prism-onboard.lock 2>&1; cat /run/prism-onboard.lock/owner.json 2>/dev/null; ls /run/prism-onboard 2>/dev/null
echo "== watchdog"; ls -l /dev/watchdog* 2>&1
systemctl show -p RuntimeWatchdogUSec 2>&1
grep -hE '^[[:space:]]*RuntimeWatchdog' /etc/systemd/system.conf /etc/systemd/system.conf.d/*.conf 2>/dev/null
echo "== temperature and load"
for f in in_temp0_raw in_temp0_offset in_temp0_scale; do printf '%s=' "$f"; cat "/sys/bus/iio/devices/iio:device0/$f" 2>/dev/null || echo NA; done
cat /proc/loadavg
echo "PROBE_DONE"
EOF
)
remote_script="want_h='$BOARD_A_HOSTNAME'; want_m='$BOARD_A_MAC'
$remote_script"

if [[ ${1:-} == --dry-run ]]; then
    print -r -- "$remote_script"
    exit 0
fi
[[ $# -eq 0 ]] || { echo "ใช้ได้เฉพาะ --dry-run หรือไม่ใส่ตัวเลือก"; exit 1; }
[[ -r $kh ]] || { echo "ไม่พบ $kh หยุดก่อนติดต่อบอร์ด"; exit 1; }

./Check-Board-A.command || { echo "ตรวจเครือข่ายหรือ MAC ไม่ผ่าน หยุดก่อน ssh"; exit 2; }
if ! mkdir "$lock" 2>/dev/null; then
    echo "บอร์ดถูกล็อกโดย session อื่น หยุด"
    cat "$lock"/* 2>/dev/null
    exit 4
fi
trap 'rm -rf "$lock"' EXIT INT TERM HUP
print -r -- "RP-Radar read-only probe of Board A, pid $$, $(date -u +%FT%TZ)" > "$lock/owner"

out=runs/$(date -u +%Y%m%d-%H%M%S)-boardA-readonly-probe
mkdir -p "$out" || exit 1
echo "บันทึกผลที่ $out/probe.txt พิมพ์รหัสผ่าน root ของบอร์ดเมื่อ ssh ถาม (ไม่ถูกเก็บ)"
ssh -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$kh" -o GlobalKnownHostsFile=/dev/null \
    -o "HostKeyAlias=$host" -o ConnectTimeout=8 -o PubkeyAuthentication=no \
    -o PreferredAuthentications=password,keyboard-interactive -o NumberOfPasswordPrompts=1 \
    -o LogLevel=ERROR "root@$host" 'sh -s' <<<"$remote_script" | tee "$out/probe.txt"
rc=${pipestatus[1]}
print -r -- "{\"exit\": $rc, \"utc\": \"$(date -u +%FT%TZ)\", \"host\": \"$host\", \"kind\": \"read-only probe\"}" > "$out/status.json"
if [[ $rc -ne 0 ]] || ! grep -q '^PROBE_DONE$' "$out/probe.txt"; then
    echo "ตรวจไม่ครบ (exit $rc) ดู $out/probe.txt"
    exit 5
fi
echo "PASS ตรวจแบบอ่านอย่างเดียวครบ ไม่มีการสั่ง generator, acquisition, SCPI หรือ FPGA"
