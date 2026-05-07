# Hướng Dẫn Chạy Chương Trình Solar PV HMI

File này nằm ở thư mục gốc của repo, không nằm trong `docs/`.

Bạn có 2 cách chạy chính:

- **Chạy mô phỏng**: dùng Modbus simulator có sẵn trong `tools/sim/`, không cần cắm thiết bị thật.
- **Chạy cắm thiết bị thật**: dùng IP, port, slave ID trong `backend/device_config.yaml` để đọc dữ liệu qua RJ45/Modbus TCP.

Trước khi chạy bất kỳ cách nào, mở PowerShell và vào đúng thư mục repo.

**Copy lệnh này trước:**

```powershell
Set-Location D:\tailieuhoctapki2\PBL4_WEB_TULAM3
```

## 1. Kiểm Tra Docker Trước Khi Chạy

Docker Desktop phải đang mở và đang dùng Linux containers.

**Copy lệnh kiểm tra Docker:**

```powershell
docker version
```

**Copy lệnh kiểm tra Docker Compose:**

```powershell
docker compose version
```

Nếu 2 lệnh trên báo lỗi thì mở Docker Desktop trước, đợi Docker chạy xong rồi thử lại.

## 2. Chạy Mô Phỏng Bằng Docker

Đây là cách nên dùng để test chương trình nhanh nhất, không cần cắm thiết bị thật.

Chế độ này sẽ chạy đủ:

- `modbus-sim`: giả lập thiết bị Modbus TCP.
- `influxdb`: lưu dữ liệu lịch sử.
- `backend`: đọc dữ liệu mô phỏng và emit `hmi:realtime`.
- `frontend`: giao diện HMI ở port `3000`.

**Copy lệnh chạy mô phỏng:**

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.sim.yml up --build
```

Sau khi chạy, mở trình duyệt:

```text
http://localhost:3000
```

**Copy lệnh kiểm tra backend còn sống không:**

```powershell
Invoke-RestMethod "http://localhost:8000/api/health"
```

Kết quả đúng sẽ gần giống:

```text
status
------
ok
```

**Copy lệnh kiểm tra dữ liệu lịch sử:**

```powershell
Invoke-RestMethod "http://localhost:8000/api/history/power?start=-24h&end=now()&interval=1h"
```

Nếu phần `points` có dữ liệu thì luồng mô phỏng đã chạy được:

```text
Thiết bị Modbus giả -> Backend poller/decoder -> Socket.IO hmi:realtime -> InfluxDB -> Frontend
```

**Copy lệnh xem log backend mô phỏng:**

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.sim.yml logs -f backend
```

**Copy lệnh dừng mô phỏng:**

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.sim.yml down
```

## 3. Chạy Mô Phỏng Khi Simulator Chạy Ngoài Docker

Chỉ dùng cách này nếu bạn có Python thật trên Windows. Nếu `python` hoặc `py` bị lỗi Microsoft Store alias thì dùng cách ở mục 2.

Mở **Terminal 1** và chạy simulator.

**Copy nguyên khối lệnh này trong Terminal 1:**

```powershell
Set-Location D:\tailieuhoctapki2\PBL4_WEB_TULAM3
$PY="C:\Users\nguye\AppData\Local\Python\bin\python.exe"
& $PY -m pip install pymodbus pyyaml
& $PY tools\sim\modbus_simulator.py --mode docker
```

Giữ Terminal 1 chạy, không tắt.

Mở **Terminal 2** để chạy Docker stack.

**Copy nguyên khối lệnh này trong Terminal 2:**

```powershell
Set-Location D:\tailieuhoctapki2\PBL4_WEB_TULAM3
docker compose -f docker-compose.yml -f tools\sim\docker-compose.host-sim.yml up --build
```

Sau đó mở:

```text
http://localhost:3000
```

**Copy lệnh dừng stack host-sim:**

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.host-sim.yml down
```

## 4. Chạy Với Thiết Bị Thật Qua RJ45

Dùng mục này khi máy tính/backend host đã cắm vào mạng thiết bị thật.

Quan trọng:

- Không dùng file `tools\sim\docker-compose.sim.yml`.
- Không dùng file `tools\sim\docker-compose.host-sim.yml`.
- Chỉ dùng `docker-compose.yml` chính.
- Backend sẽ đọc thiết bị thật theo file `backend/device_config.yaml`.

**Copy lệnh chạy thiết bị thật:**

```powershell
Set-Location D:\tailieuhoctapki2\PBL4_WEB_TULAM3
docker compose up --build
```

Khi chạy xong, các địa chỉ chính là:

```text
Frontend HMI: http://localhost:3000
Backend API : http://localhost:8000
InfluxDB    : http://localhost:8086
```

**Copy lệnh kiểm tra backend:**

```powershell
Invoke-RestMethod "http://localhost:8000/api/health"
```

**Copy lệnh kiểm tra dữ liệu lịch sử:**

```powershell
Invoke-RestMethod "http://localhost:8000/api/history/power?start=-24h&end=now()&interval=1h"
```

**Copy lệnh xem log backend khi chạy thiết bị thật:**

```powershell
docker compose logs -f backend
```

**Copy lệnh dừng chương trình chạy thiết bị thật:**

```powershell
docker compose down
```

## 5. Kiểm Tra Kết Nối Thiết Bị Thật Trước Khi Chạy

File cấu hình thiết bị thật đang là:

```text
backend/device_config.yaml
```

IP/port/slave ID hiện tại:

| Thiết bị | IP | Port | Slave ID | Function code | Chu kỳ poll |
| --- | --- | --- | --- | --- | --- |
| INV1 | `192.168.10.31` | `502` | `126` | `03` | `2000 ms` |
| INV2 | `192.168.10.32` | `502` | `126` | `03` | `2000 ms` |
| INV3 | `192.168.10.33` | `502` | `126` | `03` | `2000 ms` |
| INV4 | `192.168.10.34` | `502` | `126` | `03` | `2000 ms` |
| SDM630 | `192.168.10.21` | `502` | `2` | `04` | `2000 ms` |
| PVmet75 | `192.168.10.23` | `502` | `60` | `03` | `5000 ms` |

Trước khi chạy thật, nên kiểm tra port `502` của từng thiết bị.

**Copy nguyên khối lệnh kiểm tra kết nối Modbus TCP:**

```powershell
Test-NetConnection 192.168.10.31 -Port 502
Test-NetConnection 192.168.10.32 -Port 502
Test-NetConnection 192.168.10.33 -Port 502
Test-NetConnection 192.168.10.34 -Port 502
Test-NetConnection 192.168.10.21 -Port 502
Test-NetConnection 192.168.10.23 -Port 502
```

Kết quả tốt là:

```text
TcpTestSucceeded : True
```

Nếu `TcpTestSucceeded` là `False`, kiểm tra theo thứ tự:

1. Dây RJ45, switch, nguồn thiết bị.
2. IP máy tính có cùng lớp mạng `192.168.10.x` chưa.
3. Firewall Windows có chặn port `502` không.
4. Thiết bị/gateway có bật Modbus TCP không.
5. IP, port, slave ID trong `backend/device_config.yaml` có đúng thực tế không.

## 6. Dấu Hiệu Chạy Đúng Khi Cắm Thiết Bị Thật

Trong frontend `http://localhost:3000`, cần thấy:

- Trang kết nối được backend, không đứng mãi ở trạng thái connecting.
- Header có thời gian sample cập nhật.
- `INV1` đến `INV4` không bị `Offline` nếu inverter kết nối tốt.
- `SDM630` có điện áp, dòng, công suất.
- `PVmet75` có `Irradiance`, `Ambient_Temp`, `Module_Temp`.
- Khi rút dây hoặc mất kết nối, sau ngưỡng offline backend trả `null`, không giữ giá trị cũ như dữ liệu hiện tại.

Trong log backend, chú ý các lỗi này:

```text
Cannot connect to Modbus TCP ...
Modbus exception ...
illegal address ...
block length mismatch ...
decode fail ...
InfluxDB write failed ...
```

**Copy lệnh xem 100 dòng log backend gần nhất:**

```powershell
docker compose logs --tail 100 backend
```

## 7. Những Việc Phải Xác Nhận Khi Commissioning

Trước khi tin dữ liệu thật để báo cáo/vận hành, cần xác nhận:

- `PVmet75 irradiance_source`: hiện đang là `poa`. Cần so sánh GHI/POA với nắng thực tế để biết nên dùng `poa` hay `ghi`.
- `SDM630 energy_mode`: hiện là `total_kwh`. Cần xác nhận chiều đo công tơ trước khi tin `E_total`.
- `byte_order` và `word_order`: hiện là `big/big`. Nếu SDM630 trả số rất vô lý, kiểm tra lại word order của đồng hồ.
- `INVx_PVConn`: nếu PVConn báo disconnect thì inverter status sẽ thành `Fault`.
- Alarm hiện tại mới là MVP: `DEVICE_OFFLINE`, `DEVICE_STALE`, `INVERTER_EVENT`. Các alarm điện áp, tần số, nhiệt độ, low-power-high-irradiance chưa phải bộ alarm vận hành đầy đủ.

## 8. Chạy Test Code

Chỉ chạy mục này nếu môi trường Python/NPM trên máy bạn hoạt động bình thường.

### 8.1. Test backend

**Copy nguyên khối lệnh test backend:**

```powershell
Set-Location D:\tailieuhoctapki2\PBL4_WEB_TULAM3
$env:PYTHONDONTWRITEBYTECODE="1"
py -3 -m pytest backend\tests -p no:cacheprovider
```

Nếu `py.exe` bị lỗi Microsoft Store alias, cần dùng đường dẫn Python thật hoặc chạy trong môi trường khác.

### 8.2. Test frontend

**Copy nguyên khối lệnh lint và build frontend:**

```powershell
Set-Location D:\tailieuhoctapki2\PBL4_WEB_TULAM3\frontend
npm.cmd run lint
npm.cmd run build
Set-Location D:\tailieuhoctapki2\PBL4_WEB_TULAM3
```

## 9. Lỗi Thường Gặp

### 9.1. Docker Desktop báo lỗi daemon hoặc `dockerDesktopLinuxEngine`

Mở Docker Desktop trước, sau đó kiểm tra lại.

**Copy lệnh kiểm tra lại Docker:**

```powershell
docker version
```

**Copy lệnh kiểm tra compose config:**

```powershell
docker compose config
```

Nếu vẫn lỗi:

- Kiểm tra Docker Desktop có đang chạy không.
- Kiểm tra Docker đang dùng Linux containers.
- Kiểm tra WSL 2 engine trong Docker Desktop settings.

### 9.2. Frontend mở được nhưng không có dữ liệu

**Copy lệnh kiểm tra backend:**

```powershell
Invoke-RestMethod "http://localhost:8000/api/health"
```

**Copy lệnh xem log backend:**

```powershell
docker compose logs --tail 100 backend
```

Nếu backend ok nhưng frontend vẫn không nhận dữ liệu, kiểm tra `VITE_BACKEND_URL` trong `.env.example` hoặc `.env`.

### 9.3. History không có `points`

Đợi vài chu kỳ poll/emit để backend ghi InfluxDB, sau đó chạy lại lệnh này.

**Copy lệnh kiểm tra history:**

```powershell
Invoke-RestMethod "http://localhost:8000/api/history/power?start=-24h&end=now()&interval=1h"
```

Nếu vẫn rỗng, xem log backend và InfluxDB.

**Copy lệnh xem log backend:**

```powershell
docker compose logs --tail 100 backend
```

**Copy lệnh xem log InfluxDB:**

```powershell
docker compose logs --tail 100 influxdb
```

## 10. Ghi Nhớ Khi Chuyển Giữa Mô Phỏng Và Thiết Bị Thật

Nếu vừa chạy mô phỏng xong và muốn chuyển sang thiết bị thật, nên dừng mô phỏng trước.

**Copy lệnh dừng mô phỏng Docker-only:**

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.sim.yml down
```

Sau đó mới chạy thiết bị thật:

```powershell
docker compose up --build
```

Nếu vừa chạy thiết bị thật xong và muốn chuyển sang mô phỏng, nên dừng stack thật trước.

**Copy lệnh dừng stack thật:**

```powershell
docker compose down
```

Sau đó mới chạy mô phỏng:

```powershell
docker compose -f docker-compose.yml -f tools\sim\docker-compose.sim.yml up --build
```
