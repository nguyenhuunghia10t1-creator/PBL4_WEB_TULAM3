# CLAUDE.md — Solar PV HMI Project

## Vai trò của bạn
Bạn là AI coding agent cho dự án Web HMI giám sát hệ thống điện mặt trời.
Đọc kỹ các file docs/ trước khi viết bất kỳ dòng code nào.

## Tài liệu bắt buộc đọc trước khi code
- docs/device_register_map_v1_5.md  → source of truth cho register, tag, KPI, alarm
- docs/thiet_ke_hmi_solar_pv.md     → thiết kế UI, màu sắc, layout, trạng thái hiển thị
- docs/system_architecture.md       → cấu trúc module, data flow, lifecycle

## Quy tac doc audit de tiet kiem token
Mac dinh KHONG doc audit goc cu khi implement feature, fix bug thong thuong,
hoac tiep tuc Stage 4 frontend. Dung cac file ngan gon hien hanh truoc:

- docs/master_pre_stage4_fix_list.md  -> source of truth cho Pre-Stage-4 findings da dedupe/verify
- docs/session-notes.md               -> nhat ky cac batch da sua va ket qua verify

Chi tu dong doc audit goc khi task co lien quan truc tiep den audit, truy vet
finding ban dau, doi chieu bao cao cu, hoac khi master fix list khong du ngu canh:

- docs/pre_stage4_backend_api_audit.md

Neu mot audit goc duoc nhac toi nhung khong ton tai trong repo, KHONG tim rong
toan bo workspace; hay dung docs/master_pre_stage4_fix_list.md va bao lai file nao
dang thieu.

## Stack
- Backend:  Python 3.11, FastAPI, python-socketio, pymodbus 3.x, influxdb-client
- Frontend: React 18, Vite, TypeScript, socket.io-client, Recharts, Tailwind CSS
- Database: InfluxDB 2.7
- Deploy:   Docker Compose (single machine)

## Cấu trúc thư mục
solar-hmi/
├── CLAUDE.md
├── .env                        ← secrets, không commit git
├── .env.example                ← template public
├── docker-compose.yml
├── docs/
│   ├── device_register_map_v1_5.md
│   ├── thiet_ke_hmi_solar_pv.md
│   └── system_architecture.md
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   └── modbus/
│   │       ├── client.py
│   │       ├── decoders.py
│   │       ├── register_map.py
│   │       ├── poller.py
│   │       └── device_status.py
│   ├── device_config.yaml
│   └── requirements.txt
└── frontend/
    └── src/
        ├── hooks/useRealtimeData.ts
        ├── types/hmi.ts
        └── pages/Dashboard.tsx

## Quy tắc KHÔNG được vi phạm

### Modbus / Decoder
- Tên hàm phải đúng chính xác: to_int16, to_uint32,
  decode_sunspec_scaled_value, decode_acc32_scaled, decode_float32_be
- signed_value=True CHỈ dùng cho INVx_Pac (register W, addr 199)
- Tất cả tag uint16 còn lại dùng signed_value=False
- Đọc data register và scale-factor register trong CÙNG một TCP request

### KPI (công thức không được sửa)
- P_total = SDM_P_Total + INV4_Pac
- E_total = SDM_E_Total + INV4_Energy
- KHÔNG cộng INV1_Pac, INV2_Pac, INV3_Pac vào P_total (đã đo qua SDM630)

### Poll interval (đọc từ device_config.yaml)
- INV1..INV4: 2000 ms
- SDM630:     2000 ms
- PVmet75:    5000 ms

### Trạng thái thiết bị
- stale  = 2 × poll_interval → trả last value + stale:true
- offline = 5 × poll_interval → trả null cho TẤT CẢ tag của device đó
- KHÔNG giữ giá trị cũ khi offline

### System_Status (chuỗi chính xác)
Chỉ được dùng: "Normal" | "Warning" | "Fault" | "Offline"

### Tag naming / Payload naming
- Raw/canonical HMI tag phải dùng đúng tên trong docs/device_register_map_v1_5.md section 4.
  Ví dụ: INV1_Pac, INV4_Pac, SDM_P_Total, PVmet_Irradiance.
- Socket.IO payload phải follow đúng docs/device_register_map_v1_5.md section 11.3.
- Không tự đổi tên tag, không tự rút gọn, không dùng tên tiếng Anh khác.

### Config / Secrets
- IP, port, slave_id → đọc từ device_config.yaml
- Token, password    → đọc từ .env / environment variable
- KHÔNG hardcode bất cứ giá trị nào trong source code

### Backend
- Python only, KHÔNG dùng Node.js hay TypeScript cho backend
- Socket.IO event name: "hmi:realtime" (cố định)

## Quy tắc cập nhật session-notes.md

Sau khi hoàn thành BẤT KỲ step nào trong Roadmap, Claude phải TỰ ĐỘNG:
1. Mở docs/session-notes.md
2. Đổi trạng thái step vừa xong từ chưa làm → DONE
3. Ghi thêm vào phần "Decisions made" nếu có quyết định kỹ thuật mới
4. KHÔNG cần người dùng nhắc

Ví dụ: vừa xong decoders.py → tự sửa "Step 2.1: decoders.py — STUB" thành "Step 2.1: decoders.py — DONE"

## Workflow khi implement feature mới
1. Đọc section liên quan trong docs/ trước
2. Kiểm tra tag name trong device_register_map_v1_5.md section 4
3. Kiểm tra payload contract trong section 11.3
4. Viết code
5. Không tạo file mới nếu đã có file phù hợp
