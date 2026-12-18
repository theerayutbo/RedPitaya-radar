#!/bin/zsh
# PRISM-R · ทดสอบบนบอร์ดตามลำดับ: check -> dry -> frame (ยืดเวลา) -> frame --rf (ถ้าขอ)
#
# ใช้เมื่อเจ้าของอนุญาตใน session นั้นเท่านั้น: --vmax คือแรงดันสูงสุดที่อนุญาต (ไม่เกิน 0.05 V)
# และ --rf ใช้เมื่อเจ้าของอนุญาตให้แพร่คลื่น 5-45 MHz เท่านั้น สายต้องเป็นชุดขดลวดแบบรอบ C/D
# (OUT1 -> Y -> ขดลวดส่ง + IN2, IN1 = ขดลวดรับ, OUT2 ไม่ได้ต่อ)
# ก่อนเริ่มจะตรวจฝั่ง Mac: lock ว่าง และไม่มีการเชื่อมต่อไปบอร์ด ถ้าไม่ผ่านจะหยุดโดยไม่ติดต่อบอร์ด
# ทุกขั้นถือ lock, ตรวจ ping+MAC, ตรวจผู้ใช้อื่นบนบอร์ด และปิดเอาต์พุตแล้วอ่านกลับเอง หยุดทันทีเมื่อขั้นใดไม่ผ่าน
# ท้ายสุดเทียบผลกับค่าที่วัดได้วันที่ 2026-12-18 ด้วย tools/smoke_summary.py
#
# ใช้งาน: tools/board-smoke.command --vmax 0.05 [--repeat 3] [--rf] [--dry-run]
set -u
cd "${0:A:h}/.." || exit 1
vmax="" repeat=3 rf=0 dry=0
while (( $# )); do
    case $1 in
        --vmax) vmax=${2:-}; shift 2 ;;
        --repeat) repeat=${2:-}; shift 2 ;;
        --rf) rf=1; shift ;;
        --dry-run) dry=1; shift ;;
        *) echo "ไม่รู้จักตัวเลือก $1"; exit 1 ;;
    esac
done
[[ -n $vmax ]] || { echo "ต้องระบุ --vmax (แรงดันสูงสุดที่เจ้าของอนุญาต ไม่เกิน 0.05 V)"; exit 1; }
[[ -f ./board_a.env ]] || { echo "ไม่พบ board_a.env คัดลอกจาก board_a.env.example แล้วกรอกค่า"; exit 1; }
set -a; source ./board_a.env; set +a
[[ -n ${BOARD_A_ASKPASS:-} ]] || { echo "board_a.env ไม่มี BOARD_A_ASKPASS"; exit 1; }

# ---- ตรวจฝั่ง Mac ก่อนติดต่อบอร์ด
if [[ -e $HOME/Projects/.rp-board-lock ]]; then
    echo "หยุด: lock ของบอร์ดถูกถือ ($(cat $HOME/Projects/.rp-board-lock/owner 2>/dev/null))"; exit 2
fi
if lsof -nP -iTCP 2>/dev/null | grep -qF "$BOARD_A_IP"; then
    echo "หยุด: มีการเชื่อมต่อไปบอร์ดอยู่แล้ว"; exit 2
fi
echo "ตรวจฝั่ง Mac ผ่าน: lock ว่าง ไม่มีการเชื่อมต่อไปบอร์ด"
ps -axo pid,command | grep -E "(tk|pa|v1_[a-z0-9_]*|mis_[a-z0-9_]*|prism_off|fast_off)\.(py|sh)" | grep -v grep \
    | cut -c1-140 | sed 's/^/  (ข้อมูล) process PRISM บน Mac: /'

runs=()
step() {
    local label=$1; shift
    echo "== $label: python3 -m radar_phase2 $*"
    (( dry )) && return 0
    local before=$(ls -1d runs/*/ 2>/dev/null | wc -l)
    python3 -m radar_phase2 "$@" --askpass "$BOARD_A_ASKPASS" > /dev/null 2> runs/.smoke_stderr
    local rc=$?
    local folder=$(tail -1 runs/.smoke_stderr)
    [[ -d $folder ]] && runs+=("$folder")
    echo "   exit $rc -> ${folder:t}"
    if (( rc != 0 )); then
        echo "หยุด: ขั้น $label ไม่ผ่าน"; cat runs/.smoke_stderr | head -20
        (( ${#runs} )) && python3 tools/smoke_summary.py "${runs[@]}"
        exit 3
    fi
}
step check board check --allow-board-code
step dry board dry --allow-board-code
step frame board frame --allow-board-code --coil-wiring --vmax "$vmax" --repeat "$repeat"
(( rf )) && step rf board frame --allow-board-code --coil-wiring --vmax "$vmax" --repeat "$repeat" --rf
(( dry )) && { echo "(dry-run: ไม่ได้ติดต่อบอร์ด)"; exit 0; }
rm -f runs/.smoke_stderr
echo "== เทียบกับค่าที่วัดได้วันที่ 2026-12-18"
python3 tools/smoke_summary.py "${runs[@]}"
