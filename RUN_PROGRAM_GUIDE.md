# Huong Dan Chay Solar PV HMI

File nay nam o thu muc goc repo:

```text
D:\tailieuhoctapki2\PBL4_WEB_TULAM3
```

Co 2 che do chay khac nhau:

- **Chay test / smoke test bang simulator**: dung thiet bi Modbus gia trong `tools/sim/`, chay duoc o nha, khong can cam RJ45 hay thiet bi that.
- **Chay that o lab**: khong chay simulator, backend doc cac IP/slave ID that trong `backend/device_config.yaml`.

Quy tac de khong nham:

| Che do | Co chay `tools\sim\modbus_simulator.py`? | Co set `DEVICE_CONFIG_PATH`? | Backend doc tu |
| --- | --- | --- | --- |
| Test/simulator | Co | Co, tro vao `tools\sim\runtime\device_config.sim.yaml` | Thiet bi gia |
| Chay that | Khong | Khong | `backend/device_config.yaml` |

## 1. Chuan Bi Chung

Mo PowerShell va vao dung thu muc repo:

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
```

Kiem tra Docker Desktop dang chay:

```powershell
docker version
docker compose version
```

Neu 2 lenh tren loi, mo Docker Desktop, doi no ready roi chay lai.

## 2. Chay Test O Nha Bang Simulator

Day la cach vua smoke test thanh cong. No kiem tra full duong phan mem:

```text
fake Modbus simulator -> backend poller/decoder -> Socket.IO -> frontend
                       -> InfluxDB -> /api/history/power
```

Can mo 4 terminal PowerShell.

### Terminal 1 - InfluxDB

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
docker compose up influxdb
```

Giu terminal nay mo.

### Terminal 2 - Modbus Simulator

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
$PY="C:\Users\nguye\AppData\Local\Python\bin\python.exe"
& $PY -m pip install pymodbus pyyaml
& $PY tools\sim\modbus_simulator.py --mode local
```

Pass khi log co dang:

```text
fake sample: P_total~... kW
```

Giu terminal nay mo.

### Terminal 3 - Backend Local

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
$PY="C:\Users\nguye\AppData\Local\Python\bin\python.exe"

$env:DEVICE_CONFIG_PATH="tools\sim\runtime\device_config.sim.yaml"
$env:INFLUXDB_URL="http://localhost:8086"
$env:INFLUXDB_TOKEN="your-influxdb-api-token-here"
$env:INFLUXDB_ORG="solar-hmi"
$env:INFLUXDB_BUCKET="pv_data"
$env:CORS_ALLOWED_ORIGINS="http://localhost:3000,http://localhost:5173"

& $PY -m uvicorn app.main:socket_app --app-dir backend --host 0.0.0.0 --port 8000
```

Neu bao `No module named uvicorn`, cai dependencies roi chay lai lenh uvicorn:

```powershell
& $PY -m pip install -r backend\requirements.txt
& $PY -m uvicorn app.main:socket_app --app-dir backend --host 0.0.0.0 --port 8000
```

Pass khi thay:

```text
Application startup complete.
Uvicorn running on http://0.0.0.0:8000
```

Giu terminal nay mo.

### Terminal 4 - Frontend

```powershell
cd D:\tailieuhoctapki2\saukhisua_chuasuadothi\PBL4_WEB_TULAM3\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 3000 --strictPort
```

Mo trinh duyet:

```text
http://localhost:3000
```

Pass khi HMI hien so that tren inverter/SDM/PVmet, khong toan `--`.

### Kiem Tra History API

Cho backend chay khoang 30 giay, mo PowerShell khac va chay:

```powershell
$r = Invoke-RestMethod "http://localhost:8000/api/history/power?start=-5m&end=now()&interval=1m"
$r.points | Format-Table time,P_total,E_total -AutoSize
$r.points | Where-Object { $null -ne $_.P_total -or $null -ne $_.E_total } | Format-Table time,P_total,E_total -AutoSize
```

Pass khi lenh thu hai hien it nhat mot dong co `P_total` va `E_total` la so.
Dong dau tien rong van co the binh thuong vi Flux `createEmpty: true` tao bucket trong.

### Kiem Tra Stale / Offline

1. O Terminal 2 simulator, bam `Ctrl+C`.
2. Quan sat frontend:
   - Sau vai giay co `DEVICE_STALE` / warning.
   - Sau nguong offline co `DEVICE_OFFLINE` / fault/offline.
   - Gia tri thiet bi chuyen thanh `--`.
3. Chay lai Terminal 2 simulator.
4. Pass khi frontend recover lai so va trang thai running/normal.

### Dung Che Do Test

Bam `Ctrl+C` trong Terminal 4, 3, 2.

Dung InfluxDB:

```powershell
docker compose down
```

Khong dung `docker compose down -v` neu khong muon xoa data InfluxDB.

## 3. Chay That O Lab Voi Thiet Bi RJ45

Che do nay dung khi may tinh/backend da ket noi vao mang thiet bi that.

Khac voi che do test:

- Khong chay Terminal 2 simulator.
- Khong set `DEVICE_CONFIG_PATH` tro vao `tools\sim\runtime\device_config.sim.yaml`.
- Backend se tu doc config that tu `backend/device_config.yaml`.

### 3.1. Kiem Tra Mang Thiet Bi

IP/port hien tai trong `backend/device_config.yaml`:

| Thiet bi | IP | Port | Slave ID | Poll |
| --- | --- | --- | --- | --- |
| INV1 | `192.168.10.31` | `502` | `126` | `2000 ms` |
| INV2 | `192.168.10.32` | `502` | `126` | `2000 ms` |
| INV3 | `192.168.10.33` | `502` | `126` | `2000 ms` |
| INV4 | `192.168.10.34` | `502` | `126` | `2000 ms` |
| SDM630 | `192.168.10.21` | `502` | `2` | `2000 ms` |
| PVmet75 | `192.168.10.23` | `502` | `60` | `5000 ms` |

Truoc khi chay backend that, kiem tra port `502`:

```powershell
Test-NetConnection 192.168.10.31 -Port 502
Test-NetConnection 192.168.10.32 -Port 502
Test-NetConnection 192.168.10.33 -Port 502
Test-NetConnection 192.168.10.34 -Port 502
Test-NetConnection 192.168.10.21 -Port 502
Test-NetConnection 192.168.10.23 -Port 502
```

Pass khi tung thiet bi tra:

```text
TcpTestSucceeded : True
```

Neu `False`, kiem tra day RJ45, switch, IP may tinh cung lop mang `192.168.10.x`, firewall, gateway TCP-to-RTU, va slave ID thuc te.

### 3.2. Cach A - Chay That Bang Docker Compose

Day la cach gon nhat khi Docker Desktop on dinh.

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
docker compose up --build
```

Mo:

```text
http://localhost:3000
```

Kiem tra backend:

```powershell
Invoke-RestMethod "http://localhost:8000/api/health"
```

Kiem tra history:

```powershell
$r = Invoke-RestMethod "http://localhost:8000/api/history/power?start=-5m&end=now()&interval=1m"
$r.points | Where-Object { $null -ne $_.P_total -or $null -ne $_.E_total } | Format-Table time,P_total,E_total -AutoSize
```

Xem log backend:

```powershell
docker compose logs -f backend
```

Dung:

```powershell
docker compose down
```

### 3.3. Cach B - Chay That Bang Local Backend

Dung cach nay khi muon tach log ro giong smoke test o nha.

Terminal 1 - InfluxDB:

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
docker compose up influxdb
```

Terminal 2 - Backend real device:

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
$PY="C:\Users\nguye\AppData\Local\Python\bin\python.exe"

Remove-Item Env:DEVICE_CONFIG_PATH -ErrorAction SilentlyContinue
$env:INFLUXDB_URL="http://localhost:8086"
$env:INFLUXDB_TOKEN="your-influxdb-api-token-here"
$env:INFLUXDB_ORG="solar-hmi"
$env:INFLUXDB_BUCKET="pv_data"
$env:CORS_ALLOWED_ORIGINS="http://localhost:3000,http://localhost:5173"

& $PY -m uvicorn app.main:socket_app --app-dir backend --host 0.0.0.0 --port 8000
```

Terminal 3 - Frontend:

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3\frontend
npm.cmd run dev -- --host 127.0.0.1 --port 3000 --strictPort
```

Mo:

```text
http://localhost:3000
```

## 4. Dau Hieu Chay Dung

### Khi test bang simulator

- Terminal simulator co `fake sample`.
- Backend startup complete, khong thay `poll fail` lien tuc.
- Frontend hien Pac/Uac/Energy/Irradiance la so.
- History API co `P_total` va `E_total` la so.
- Tat simulator thi frontend chuyen stale/offline, bat lai thi recover.

### Khi chay that

- Backend khong dung mai o loi `Cannot connect to Modbus TCP`.
- Inverter khong offline neu thiet bi dang ket noi tot.
- SDM630 co dien ap gan muc thuc te, vi du khoang 220 V moi pha.
- PVmet75 co `Irradiance`, `Ambient_Temp`, `Module_Temp`.
- History API co diem `P_total`/`E_total` sau vai chu ky ghi InfluxDB.

## 5. Nhung Muc Chi Xac Nhan Duoc O Lab

Smoke test o nha chi xac nhan phan mem. Khi vao lab, can verify them:

- `INVx_PVConn`: code dang gia dinh `0 = disconnected`; can xem enum thuc cua inverter.
- `SDM630 byte_order/word_order`: config dang `big/big`; neu dien ap/cong suat ra so vo ly thi kiem tra word order dong ho.
- `PVmet75 irradiance_source`: config dang `poa`; can so sanh POA/GHI voi thuc te.
- `SDM630 energy_mode`: config dang `total_kwh`; can xac nhan chieu do/polarity cong to.
- Influx write latency: neu Influx cham, realtime co the tre vi backend dang `await write_snapshot`.

## 6. Dọn File Tạm Sau Khi Chay Test / Chay That

Chay muc nay sau khi da dung backend, frontend, simulator va Docker stack.

Dung cac terminal dang chay bang `Ctrl+C`, sau do dung Docker:

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3
docker compose down
```

Lenh tren giu lai data InfluxDB. Neu muon xoa luon data InfluxDB test de nhe may hon, chi khi chac chan khong can data cu moi chay:

```powershell
docker compose down -v
```

### 6.1. Dọn file tạm bang PowerShell

Mo **PowerShell**, khong phai Command Prompt. Dau nhac dung se co dang `PS ...>`.

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3

Remove-Item -Recurse -Force .pytest_cache -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force backend\.pytest_cache -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force backend\.pytest_tmp_run -ErrorAction SilentlyContinue
Get-ChildItem -Recurse -Directory -Filter __pycache__ -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Get-ChildItem -Recurse -File -Filter *.pyc -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
```

Neu muon bo thay doi runtime sim config sinh ra khi chay simulator, khong xoa file nay bang tay. Dung git restore:

```powershell
git restore -- tools/sim/runtime/device_config.sim.yaml
```

### 6.2. Don artifact bi Windows ACL deny

Neu `git status` van canh bao khong doc duoc `.codex-tmp`, `.codex-basetemp`, hoac `backend\.pytest_tmp_run`, mo **PowerShell Run as Administrator** va chay:

```powershell
cd D:\tailieuhoctapki2\PBL4_WEB_TULAM3

takeown /R /F .codex-tmp /D Y
icacls .codex-tmp /grant "$($env:USERNAME):(OI)(CI)F" /T
Remove-Item -Recurse -Force .codex-tmp

takeown /R /F .codex-basetemp /D Y
icacls .codex-basetemp /grant "$($env:USERNAME):(OI)(CI)F" /T
Remove-Item -Recurse -Force .codex-basetemp

takeown /R /F backend\.pytest_tmp_run /D Y
icacls backend\.pytest_tmp_run /grant "$($env:USERNAME):(OI)(CI)F" /T
Remove-Item -Recurse -Force backend\.pytest_tmp_run
```

Neu thu muc nao bao `The system cannot find the file specified`, bo qua thu muc do vi no da khong ton tai.

Neu van `Access denied`, reboot may roi chay lai PowerShell Run as Administrator.

### 6.3. Neu lo mo Command Prompt thay vi PowerShell

Command Prompt co dau nhac dang `C:\...>` va khong hieu `Remove-Item`. Khi do dung lenh `cmd` nay:

```cmd
cd /d D:\tailieuhoctapki2\PBL4_WEB_TULAM3

takeown /R /F .codex-tmp /D Y
icacls .codex-tmp /grant %USERNAME%:(OI)(CI)F /T
rmdir /S /Q .codex-tmp

takeown /R /F .codex-basetemp /D Y
icacls .codex-basetemp /grant %USERNAME%:(OI)(CI)F /T
rmdir /S /Q .codex-basetemp

takeown /R /F backend\.pytest_tmp_run /D Y
icacls backend\.pytest_tmp_run /grant %USERNAME%:(OI)(CI)F /T
rmdir /S /Q backend\.pytest_tmp_run
```

### 6.4. Don Docker nang hon neu can

Chi chay neu muon xoa image/build cache khong dung nua. Lenh nay co the anh huong cache cua project Docker khac:

```powershell
docker system prune
```

Khong chay `docker system prune -a --volumes` tru khi ban chac chan muon xoa ca image/cache/volume khong dung.

## 7. Loi Thuong Gap

### `uvicorn` is not recognized

Dung Python module thay vi lenh truc tiep:

```powershell
$PY="C:\Users\nguye\AppData\Local\Python\bin\python.exe"
& $PY -m uvicorn app.main:socket_app --app-dir backend --host 0.0.0.0 --port 8000
```

Neu van loi:

```powershell
& $PY -m pip install -r backend\requirements.txt
```

### Frontend khong co du lieu

Kiem tra backend:

```powershell
Invoke-RestMethod "http://localhost:8000/api/health"
```

Neu backend ok, xem frontend dang goi dung backend URL chua:

```text
VITE_BACKEND_URL=http://localhost:8000
```

### History co `points` nhung mot so dong rong

Binh thuong neu dong rong la bucket Flux khong co data. Loc dong co data that:

```powershell
$r = Invoke-RestMethod "http://localhost:8000/api/history/power?start=-5m&end=now()&interval=1m"
$r.points | Where-Object { $null -ne $_.P_total -or $null -ne $_.E_total } | Format-Table time,P_total,E_total -AutoSize
```

### Chuyen tu test sang chay that

Dung simulator va backend cu truoc. Sau do chay that phai dam bao:

```powershell
Remove-Item Env:DEVICE_CONFIG_PATH -ErrorAction SilentlyContinue
```

Neu con set `DEVICE_CONFIG_PATH=tools\sim\runtime\device_config.sim.yaml`, backend van dang doc thiet bi gia, khong doc thiet bi that.
