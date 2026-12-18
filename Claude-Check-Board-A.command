#!/bin/zsh
# Interactive sign-in, then a single network-only Claude Code task.
set -eu
cd "${0:A:h}"
cli="$HOME/.local/bin/claude"
[[ -x "$cli" ]] || cli="$(command -v claude)" || { echo "ไม่พบ Claude Code"; exit 1; }
[[ -x ./Check-Board-A.command ]] || { echo "ไม่พบ Check-Board-A.command ในโฟลเดอร์นี้"; exit 1; }
if ! "$cli" auth status --text >/dev/null 2>&1; then
    echo "ต้องลงชื่อเข้าใช้ Claude Code บน Mac ก่อนตรวจ LAN"
    "$cli" auth login
    "$cli" auth status --text >/dev/null
fi
prompt='ตรวจ LAN ของ PRISM-R Board A เท่านั้น ใช้ Bash รันคำสั่ง ./Check-Board-A.command ตรงตัวหนึ่งครั้งโดยไม่มีคำสั่งอื่น ไม่ต้องอ่านไฟล์เพิ่มเติม ห้าม SSH ห้ามสั่งบอร์ด ห้ามเปิด Output และห้ามแก้ไขไฟล์ สรุปเป็นภาษาไทยว่าพอร์ต en5 ขึ้นหรือไม่ ping ตอบหรือไม่ และ MAC ตรงหรือไม่ ถ้าเครื่องมือถูกปฏิเสธหรือไม่มีหลักฐาน ให้แจ้งว่ายังยืนยันไม่ได้ จบงานหลังรายงานผลเครือข่าย'
echo "Claude Code · ตรวจ LAN และ MAC เท่านั้น"
"$cli" -p --restricted --strict-mcp-config --no-session-persistence \
    --tools Bash --permission-mode dontAsk --allowedTools 'Bash(./Check-Board-A.command)' \
    -- "$prompt"
