# Chay Thuc Te Solar PV HMI

Dung PowerShell. Khong chay simulator khi cam thiet bi that.

## 1. Vao dung thu muc

```powershell
cd D:\tailieuhoctapki2\saukhisua_chuasuadothi\PBL4_WEB_TULAM3
```

Neu truoc do tung chay simulator/local backend, clear bien nay:

```powershell
Remove-Item Env:DEVICE_CONFIG_PATH -ErrorAction SilentlyContinue
```

## 2. Kiem tra Docker

```powershell
docker version
docker compose version
```

Neu loi, mo Docker Desktop va doi Docker ready.

## 3. Kiem tra ket noi thiet bi that

May tinh phai nam cung mang `192.168.10.x`. Tat ca lenh duoi day nen tra `TcpTestSucceeded : True`.

```powershell
Test-NetConnection 192.168.10.31 -Port 502
Test-NetConnection 192.168.10.32 -Port 502
Test-NetConnection 192.168.10.33 -Port 502
Test-NetConnection 192.168.10.34 -Port 502
Test-NetConnection 192.168.10.21 -Port 502
Test-NetConnection 192.168.10.23 -Port 502
```

Neu co thiet bi tra `False`, kiem tra day RJ45, switch, IP may tinh, firewall, gateway TCP/RTU, va slave ID truoc khi chay app.

## 4. Chay app voi thiet bi that

```powershell
docker compose up --build
```

Mo trinh duyet:

```text
http://localhost:3000
```

## 5. Kiem tra backend va data

Mo PowerShell khac:

```powershell
cd D:\tailieuhoctapki2\saukhisua_chuasuadothi\PBL4_WEB_TULAM3
Invoke-RestMethod "http://localhost:8000/api/health"
```

Kiem tra history sau khi app chay khoang 30 giay:

```powershell
$r = Invoke-RestMethod "http://localhost:8000/api/history/power?start=-5m&end=now()&interval=1m"
$r.points | Where-Object { $null -ne $_.P_total -or $null -ne $_.E_total } | Format-Table time,P_total,E_total -AutoSize
```

Xem log backend neu frontend khong co so:

```powershell
docker compose logs -f backend
```

## 6. Dau hieu chay dung

- Backend khong lap lai loi `Cannot connect to Modbus TCP`.
- Frontend khong toan `--`.
- SDM630 co dien ap gan thuc te, vi du khoang 220 V moi pha.
- PVmet75 co `Irradiance`, `Ambient_Temp`, `Module_Temp`.
- History co dong co `P_total` hoac `E_total` la so.

## 7. Dung chuong trinh

Trong terminal dang chay `docker compose up --build`, bam `Ctrl+C`, sau do:

```powershell
docker compose down
```

Khong dung `docker compose down -v` neu khong muon xoa data InfluxDB.







