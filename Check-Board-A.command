#!/bin/zsh
# Network check for the single PRISM Board A address only. No login or device commands.
set -u
cd "${0:A:h}" || exit 1
# ตัวตนของบอร์ดอยู่ใน board_a.env ในเครื่อง (ไม่อยู่ใน git ดู board_a.env.example)
[[ -f ./board_a.env ]] || { echo "ไม่พบ board_a.env คัดลอกจาก board_a.env.example แล้วกรอกค่า"; exit 1; }
source ./board_a.env
host=$BOARD_A_IP
iface=${BOARD_A_IFACE:-en5}
expected=$BOARD_A_MAC
link=$(/sbin/ifconfig "$iface" 2>/dev/null) || { echo "ไม่พบพอร์ต $iface"; exit 1; }
echo "$link" | /usr/bin/grep -E 'inet |media:|status:'
if ! echo "$link" | /usr/bin/grep -q 'status: active'; then
    echo "พอร์ต $iface ยังไม่เชื่อมต่อ"
    exit 1
fi
if ! echo "$link" | /usr/bin/grep -q 'inet 169\.254\.'; then
    echo "ยังไม่มี IPv4 แบบ link-local บน $iface รอให้ Mac ได้ IP แล้วตรวจอีกครั้ง"
    exit 1
fi
echo "ตรวจ Board A ที่ $host ผ่าน $iface โดยไม่ล็อกอิน"
if ! /sbin/ping -b "$iface" -o -c 4 -W 1000 "$host"; then
    echo "ยังยืนยันการตอบกลับไม่ได้ ตรวจสาย ไฟ และ IP ของบอร์ด"
    exit 2
fi
mac=$(/usr/sbin/arp -an | /usr/bin/awk -v host="($host)" -v iface="$iface" '
    $2==host && $6==iface && split($4,b,":")==6 {
        for(i=1;i<=6;i++) printf "%s%s%s",(i==1?"":":"),(length(b[i])==1?"0":""),tolower(b[i])
        exit
    }')
if [[ "$mac" != "$expected" ]]; then
    echo "หยุดตรวจ พบ MAC เป็น ${mac:-unknown} ซึ่งยังยืนยัน Board A ไม่ได้"
    exit 3
fi
echo "PASS พบ IP และ MAC ตรงกับ Board A บน $iface"
echo "ยังไม่ได้ตรวจ SSH host key หรือเอาต์พุต ไม่มีการสั่งงานฮาร์ดแวร์"
