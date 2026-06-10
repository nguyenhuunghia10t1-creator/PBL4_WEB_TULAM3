---
title: "Device Register Map"
project: "Web HMI giám sát hệ thống điện mặt trời"
version: "1.5"
date: "2026-04-28"
language: "vi"
status: "Ready for AI coding agent — commissioning validation required before production"
stack: "Python FastAPI + pymodbus + React"
---

# Device Register Map — Solar PV HMI

> File này là **tài liệu mapping cấu hình dữ liệu**, không phải dữ liệu realtime đọc từ thiết bị.  
> Mục tiêu của file là giúp backend HMI/SCADA đọc đúng Modbus, chuẩn hóa tag, tính toán KPI, phát hiện trạng thái/cảnh báo và cung cấp data contract ổn định cho frontend.

---

## Mục lục

1. [Tổng quan hệ thống](#1-tổng-quan-hệ-thống)  
2. [Quy ước địa chỉ Modbus](#2-quy-ước-địa-chỉ-modbus)  
3. [IP Address Mapping](#3-ip-address-mapping)  
4. [Danh mục tag HMI](#4-danh-mục-tag-hmi)  
5. [Register Map - Inverter SMA SunSpec](#5-register-map---inverter-sma-sunspec)  
6. [Register Map - SDM630](#6-register-map---sdm630)  
7. [Register Map - PVmet75](#7-register-map---pvmet75)  
8. [Logic tính toán KPI](#8-logic-tính-toán-kpi)  
9. [Alarm Configuration](#9-alarm-configuration)  
10. [Example Configuration YAML](#10-example-configuration-yaml)  
11. [Hướng dẫn sử dụng cho AI coding agent](#11-hướng-dẫn-sử-dụng-cho-ai-coding-agent)  
12. [Ghi chú commissioning](#12-ghi-chú-commissioning)  
13. [Kết luận](#13-kết-luận)

---

## 1. Tổng quan hệ thống

Hệ thống HMI giám sát điện mặt trời gồm:

| Nhóm | Số lượng | Thiết bị | Vai trò |
|---|---:|---|---|
| Inverter | 4 | `INV1`, `INV2`, `INV3`, `INV4` | Chuyển đổi DC từ PV sang AC |
| Power meter | 1 | `SDM630` | Đo AC của 3 inverter đầu tiên |
| Weather station | 1 | `PVmet75` | Đo irradiance, ambient temperature, module temperature |
| HMI/Web SCADA | 1 | Web app | Giám sát realtime, lịch sử, alarm, chart |

Luồng công nghệ chính:

```text
PV Array 1 -> DC -> INV1 -> AC -> SDM630
PV Array 2 -> DC -> INV2 -> AC -> SDM630
PV Array 3 -> DC -> INV3 -> AC -> SDM630
PV Array 4 -> DC -> INV4 -> AC -> Tổng công suất hệ thống
```

Logic quan trọng:

```text
P_total = P_SDM630 + P_inverter4
```

Trong đó:

```text
P_SDM630 = SDM_P_L1 + SDM_P_L2 + SDM_P_L3
P_inverter4 = INV4_Pac
```

Không được cộng thêm `INV1_Pac`, `INV2_Pac`, `INV3_Pac` vào `P_SDM630`, vì sẽ bị đếm trùng.

---

## 2. Quy ước địa chỉ Modbus

### 2.1. Quy ước chung

| Trường | Ý nghĩa |
|---|---|
| `device_id` | Mã thiết bị logic dùng trong code |
| `tag` | Tên biến HMI/SCADA |
| `protocol_register` | Địa chỉ register theo tài liệu thiết bị, ví dụ `40200`, `30053`, `40086` |
| `pymodbus_address_dec` | Địa chỉ zero-based gửi vào `pymodbus` |
| `pymodbus_address_hex` | Địa chỉ zero-based dạng hex |
| `function_code` | Modbus Function Code |
| `quantity` | Số thanh ghi 16-bit cần đọc |
| `data_type` | Kiểu dữ liệu raw |
| `scale_factor` | Hệ số scale, có thể là register khác hoặc hằng số |
| `engineering_unit` | Đơn vị sau khi convert |
| `access` | `RO` = read only, `RW` = read/write |
| `source` | Nguồn dữ liệu: `modbus`, `computed`, `alarm_system` |
| `alarm_logic` | Quy tắc cảnh báo nếu áp dụng |

### 2.2. Công thức chuyển đổi địa chỉ

> ⚠️ **SMA inverter dùng convention khác với PVmet75.** Đã verify trên lab thật (cùng phần cứng các anh khóa trên đang dùng): SMA gateway map PDU address theo kiểu 1-based từ register 1, không phải 0-based từ register 40001.

#### SMA inverter (SunSpec, đã verify trên lab)

Với register dạng `4xxxx`:

```text
pymodbus_address_dec = protocol_register - 1
```

Ví dụ:

```text
protocol_register = 40200  (W register)
pymodbus_address_dec = 40200 - 1 = 40199
pymodbus_address_hex = 0x9D07
```

#### PVmet75 (SunSpec chuẩn)

Với register dạng `4xxxx`:

```text
pymodbus_address_dec = protocol_register - 40001
```

Ví dụ:

```text
protocol_register = 40086  (POA Irradiance)
pymodbus_address_dec = 40086 - 40001 = 85
pymodbus_address_hex = 0x0055
```

#### SDM630 input register

Với register dạng `3xxxx`:

```text
pymodbus_address_dec = protocol_register - 30001
```

Ví dụ:

```text
protocol_register = 30053
pymodbus_address_dec = 30053 - 30001 = 52
pymodbus_address_hex = 0x0034
```

### 2.3. Function code

| Thiết bị | Loại register | Function Code | Ghi chú |
|---|---|---:|---|
| SMA inverter | Holding register / SunSpec 4xxxx | `03` | Read Holding Registers |
| PVmet75 | Holding register / SunSpec 4xxxx | `03` | Read Holding Registers |
| SDM630 | Input register / 3xxxx | `04` | Read Input Registers |
| SDM630 config | Holding register / 4xxxx | `03` / `16` | Chỉ dùng khi cần cấu hình, không dùng cho HMI realtime |

---

## 3. IP Address Mapping

### 3.1. Mapping thiết bị

| Device ID | Loại thiết bị | IP mặc định | Modbus Port | Slave ID | Protocol | Polling đề xuất | Vai trò |
|---|---|---:|---:|---:|---|---:|---|
| `INV1` | SMA Inverter | `192.168.10.31` | `502` | `126` | Modbus TCP / SunSpec | `2000 ms` | Inverter 1 |
| `INV2` | SMA Inverter | `192.168.10.32` | `502` | `126` | Modbus TCP / SunSpec | `2000 ms` | Inverter 2 |
| `INV3` | SMA Inverter | `192.168.10.33` | `502` | `126` | Modbus TCP / SunSpec | `2000 ms` | Inverter 3 |
| `INV4` | SMA Inverter | `192.168.10.34` | `502` | `126` | Modbus TCP / SunSpec | `2000 ms` | Inverter 4, không đi qua SDM630 |
| `SDM630` | Power Meter | `192.168.10.21` | `502` | `2` | Modbus TCP gateway to RTU | `2000 ms` | Đo AC của INV1-INV3 |
| `PVmet75` | Weather Station | `192.168.10.23` | `502` | `60` | Modbus TCP gateway to RTU / SunSpec | `5000 ms` | Đo môi trường |

### 3.2. Ghi chú mạng

- Nếu SDM630/PVmet75 là Modbus RTU qua gateway TCP, backend vẫn đọc qua TCP `IP:502`, nhưng phải truyền đúng `slave_id`.
- Các IP trên là cấu hình mặc định theo project; khi commissioning phải đối chiếu lại bằng ping, Modbus scan và đọc thử register.
- Không hard-code IP trong source code. Đưa IP vào `device_config.yaml` hoặc `.env`.

---

## 4. Danh mục tag HMI

### 4.1. KPI tổng quan

| Tag | Tên hiển thị | Đơn vị | Source | Register | Ghi chú |
|---|---|---:|---|---|---|
| `P_total` | Tổng công suất phát | `kW` | `computed` | N/A | `P_SDM630 + INV4_Pac` |
| `E_total` | Sản lượng điện lũy kế | `kWh` | `computed` | N/A | Khuyến nghị: `SDM_E_Total + INV4_Energy` |
| `System_Status` | Trạng thái hệ thống | `-` | `computed` | N/A | Tổng hợp từ status/alarm các thiết bị |
| `Active_Alarm` | Cảnh báo hiện hành | `-` | `alarm_system` | N/A | Alarm có severity cao nhất hoặc mới nhất |

### 4.2. Tag inverter

`x` là số inverter, `x = 1..4`.

| Tag pattern | Ví dụ tag | Tên hiển thị | Đơn vị | Source |
|---|---|---|---:|---|
| `INVx_Status` | `INV1_Status` | Trạng thái inverter | `-` | `computed` (từ PVConn + Evt1 + Pac + poll timestamp) |
| `INVx_Udc` | `INV1_Udc` | Điện áp DC | `V` | `modbus` |
| `INVx_Idc` | `INV1_Idc` | Dòng điện DC | `A` | `modbus` |
| `INVx_Uac` | `INV1_Uac` | Điện áp AC | `V` | `modbus` |
| `INVx_Iac` | `INV1_Iac` | Dòng điện AC | `A` | `modbus` |
| `INVx_Pac` | `INV1_Pac` | Công suất AC | `kW` | `modbus` |
| `INVx_Freq` | `INV1_Freq` | Tần số AC | `Hz` | `modbus` |
| `INVx_Energy` | `INV1_Energy` | Điện năng phát | `kWh` | `modbus` |
| `INVx_Alarm` | `INV1_Alarm` | Cảnh báo inverter | `-` | `modbus/computed` |

Danh sách tag inverter đầy đủ:

```text
INV1_Status, INV1_Udc, INV1_Idc, INV1_Uac, INV1_Iac, INV1_Pac, INV1_Freq, INV1_Energy, INV1_Alarm
INV2_Status, INV2_Udc, INV2_Idc, INV2_Uac, INV2_Iac, INV2_Pac, INV2_Freq, INV2_Energy, INV2_Alarm
INV3_Status, INV3_Udc, INV3_Idc, INV3_Uac, INV3_Iac, INV3_Pac, INV3_Freq, INV3_Energy, INV3_Alarm
INV4_Status, INV4_Udc, INV4_Idc, INV4_Uac, INV4_Iac, INV4_Pac, INV4_Freq, INV4_Energy, INV4_Alarm
```

### 4.3. Tag SDM630

| Tag | Tên hiển thị | Đơn vị | Source |
|---|---|---:|---|
| `SDM_U_L1` | Điện áp L1 | `V` | `modbus` |
| `SDM_U_L2` | Điện áp L2 | `V` | `modbus` |
| `SDM_U_L3` | Điện áp L3 | `V` | `modbus` |
| `SDM_I_L1` | Dòng L1 | `A` | `modbus` |
| `SDM_I_L2` | Dòng L2 | `A` | `modbus` |
| `SDM_I_L3` | Dòng L3 | `A` | `modbus` |
| `SDM_P_L1` | Công suất L1 | `kW` | `modbus` |
| `SDM_P_L2` | Công suất L2 | `kW` | `modbus` |
| `SDM_P_L3` | Công suất L3 | `kW` | `modbus` |
| `SDM_P_Total` | Tổng công suất SDM630 | `kW` | `modbus` hoặc `computed` |
| `SDM_E_Total` | Điện năng SDM630 | `kWh` | `modbus` |
| `SDM_Freq` | Tần số | `Hz` | `modbus` |
| `SDM_PF` | Hệ số công suất | `-` | `modbus` |

### 4.4. Tag PVmet75

| Tag | Tên hiển thị | Đơn vị | Source |
|---|---|---:|---|
| `PVmet_Irradiance_GHI` | Bức xạ nằm ngang (GHI) | `W/m2` | `modbus` raw (40085) |
| `PVmet_Irradiance_POA` | Bức xạ mặt phẳng tấm pin (POA) | `W/m2` | `modbus` raw (40086) |
| `PVmet_Irradiance` | Cường độ bức xạ dùng cho HMI/alarm | `W/m2` | `computed` alias theo `irradiance_source` |
| `PVmet_Ambient_Temp` | Nhiệt độ môi trường | `degC` | `modbus` |
| `PVmet_Module_Temp` | Nhiệt độ tấm pin | `degC` | `modbus` |
| `PVmet_Status` | Trạng thái PVmet75 | `-` | `computed` |

---

## 5. Register Map - Inverter SMA SunSpec

### 5.1. Áp dụng

Bảng này áp dụng cho:

```text
INV1 = 192.168.10.31
INV2 = 192.168.10.32
INV3 = 192.168.10.33
INV4 = 192.168.10.34
```

Thông số kết nối chung:

| Field | Value |
|---|---|
| Protocol | Modbus TCP / SunSpec |
| Port | `502` |
| Slave ID | `126` |
| Function Code | `03` |
| Byte order | Big-endian register order, kiểm tra lại khi commissioning |
| Polling | `2000 ms` |

### 5.2. Register Map chính cho HMI

| HMI Tag | SunSpec Name | Protocol Register Dec | Pymodbus Address Dec | Pymodbus Address Hex | FC | Qty | Data Type | Scale Factor | Unit raw | Unit HMI | Access | Description | Alarm logic |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|
| `INVx_Iac` | `AphA` | `40189` | `188` | `0x00BC` | `03` | `1` | `uint16` | `A_SF` at `40192` | `A` | `A` | `RO` | AC current phase A. Với inverter 1 pha, dùng phase A làm dòng AC chính. | Warning nếu bất thường so với Pac/Uac; Fault nếu mất dữ liệu |
| `INVx_Uac` | `PhVphA` | `40196` | `195` | `0x00C3` | `03` | `1` | `uint16` | `V_SF` at `40199` | `V` | `V` | `RO` | AC phase voltage AN. | Warning nếu `<209 V` hoặc `>231 V` |
| `INVx_Pac` | `W` | `40200` | `199` | `0x00C7` | `03` | `1` | `int16` | `W_SF` at `40201` | `W` | `kW` | `RO` | AC active power. | Warning nếu irradiance cao nhưng Pac thấp bất thường |
| `INVx_Freq` | `Hz` | `40202` | `201` | `0x00C9` | `03` | `1` | `uint16` | `Hz_SF` at `40203` | `Hz` | `Hz` | `RO` | AC line frequency. | Warning nếu `<49.5 Hz` hoặc `>50.5 Hz` |
| `INVx_Energy` | `WH` | `40210-40211` | `209` | `0x00D1` | `03` | `2` | `acc32` | `WH_SF` at `40212` | `Wh` | `kWh` | `RO` | AC energy generated/lifetime energy. | Không alarm trực tiếp; dùng cho chart |
| `INVx_Alarm` | `Evt1` | `40226-40227` | `225` | `0x00E1` | `03` | `2` | `uint32 bitmask` | N/A | `bitmask` | `-` | `RO` | Event/alarm bitmask của inverter. | Warning/Fault nếu bitmask khác `0`, severity theo mapping sự kiện |
| `INVx_PVConn` | `PVConn` | `40300` | `299` | `0x012B` | `03` | `1` | `uint16 enum` | N/A | `enum` | `-` | `RO` | Raw PV connection register. **Không dùng trực tiếp làm INVx_Status.** | Raw source cho computed INVx_Status |
| `INVx_Status` | Computed | N/A | N/A | N/A | N/A | N/A | `computed` | N/A | `-` | `-` | N/A | **Computed tag**, không phải raw register. Tính từ: `last_successful_poll_at` + `PVConn` + `Evt1` + `Pac`. Running/Standby/Fault/Offline phụ thuộc tổ hợp tất cả nguồn. | Offline nếu mất truyền thông; Fault nếu Evt1≠0 hoặc PVConn disconnect |
| `INVx_Energy_Alt` | `ActWh` | `40303-40306` | `302` | `0x012E` | `03` | `4` | `acc64` | Theo SunSpec model | `Wh` | `kWh` | `RO` | AC lifetime active energy output, dùng thay thế nếu `WH` không ổn định. | Không alarm trực tiếp |
| `INVx_Idc` | `DCA` MPPT1 | `40641` | `640` | `0x0280` | `03` | `1` | `uint16` | `DCA_SF` at `40624` | `A` | `A` | `RO` | DC current MPPT1. | Warning nếu bằng 0 khi irradiance cao và inverter expected running |
| `INVx_Udc` | `DCV` MPPT1 | `40642` | `641` | `0x0281` | `03` | `1` | `uint16` | `DCV_SF` at `40625` | `V` | `V` | `RO` | DC voltage MPPT1. | Fault nếu quá áp DC theo ngưỡng thiết bị, cần confirm datasheet |
| `INVx_Pdc_MPPT1` | `DCW` MPPT1 | `40643` | `642` | `0x0282` | `03` | `1` | `uint16` | `DCW_SF` at `40626` | `W` | `kW` | `RO` | DC power MPPT1, không bắt buộc trên màn hình chính. | Dùng để phân tích hiệu suất DC/AC |

### 5.3. Register Scale Factor inverter

| Scale Factor | Protocol Register Dec | Pymodbus Address Dec | Hex | FC | Qty | Data Type | Ý nghĩa |
|---|---:|---:|---:|---:|---:|---|---|
| `A_SF` | `40192` | `191` | `0x00BF` | `03` | `1` | `int16` | Scale cho AC current |
| `V_SF` | `40199` | `198` | `0x00C6` | `03` | `1` | `int16` | Scale cho AC voltage |
| `W_SF` | `40201` | `200` | `0x00C8` | `03` | `1` | `int16` | Scale cho AC power |
| `Hz_SF` | `40203` | `202` | `0x00CA` | `03` | `1` | `int16` | Scale cho frequency |
| `WH_SF` | `40212` | `211` | `0x00D3` | `03` | `1` | `int16` | Scale cho AC energy |
| `DCA_SF` | `40624` | `623` | `0x026F` | `03` | `1` | `int16` | Scale cho DC current |
| `DCV_SF` | `40625` | `624` | `0x0270` | `03` | `1` | `int16` | Scale cho DC voltage |
| `DCW_SF` | `40626` | `625` | `0x0271` | `03` | `1` | `int16` | Scale cho DC power |

> **⚠️ Deprecated file notice:** File `Device_register_values_and_IP_map.txt` (bản gốc) sử dụng SMA offset convention (`protocol_register - 1`) cho inverter AC/DC registers, dẫn đến địa chỉ thấp hơn 1 so với bảng trên. **File này là source of truth duy nhất.** Tất cả register inverter trong file này đã được xác nhận theo SMA SunSpec Modbus Profile document. Khi có mâu thuẫn, bỏ qua file `.txt` cũ.

### 5.4. Công thức convert inverter

```text
INVx_Iac     = raw(AphA) * 10 ^ signed(raw(A_SF))
INVx_Uac     = raw(PhVphA) * 10 ^ signed(raw(V_SF))
INVx_Pac_W   = signed(raw(W)) * 10 ^ signed(raw(W_SF))
INVx_Pac     = INVx_Pac_W / 1000
INVx_Freq    = raw(Hz) * 10 ^ signed(raw(Hz_SF))
INVx_Energy_Wh = raw_acc32(WH) * 10 ^ signed(raw(WH_SF))
INVx_Energy  = INVx_Energy_Wh / 1000
INVx_Idc     = raw(DCA) * 10 ^ signed(raw(DCA_SF))
INVx_Udc     = raw(DCV) * 10 ^ signed(raw(DCV_SF))
INVx_Pdc_MPPT1 = raw(DCW) * 10 ^ signed(raw(DCW_SF)) / 1000
```

#### Python helper functions — `decoders.py`

Các hàm này phải có trong `modbus/decoders.py`. AI coding agent phải dùng đúng các hàm này, không tự implement lại.

```python
def to_int16(raw: int) -> int:
    """Chuyển uint16 register value sang signed int16.
    Dùng DUY NHẤT cho scale factor SunSpec (A_SF, V_SF, W_SF, ...).
    KHÔNG dùng để decode raw data value trừ khi tag đó là int16 (ví dụ: W, Pac).
    """
    return raw if raw < 32768 else raw - 65536


def to_uint32(high: int, low: int) -> int:
    """Ghép 2 register 16-bit thành uint32 (big-endian word order).
    Dùng cho acc32 như WH (energy).
    """
    return (high << 16) | low


def decode_sunspec_scaled_value(raw_value: int, raw_sf: int, signed_value: bool = False) -> float:
    """Áp dụng SunSpec scale factor: value * 10^SF.
    Dùng cho tất cả inverter SMA SunSpec.

    Args:
        raw_value:    Giá trị đo thô từ pymodbus (luôn là uint16 khi đọc từ thư viện)
        raw_sf:       Scale factor register thô (uint16, sẽ được interpret as int16)
        signed_value: True nếu tag là int16 (W/Pac). False nếu tag là uint16 (Iac, Uac, Hz, Idc, Udc).
                      ⚠️ QUAN TRỌNG: Nếu không truyền đúng, uint16 > 32767 sẽ bị decode thành số âm sai.

    Returns:
        Giá trị đã scale (float)

    Bảng signed_value theo tag:
        signed_value=False (uint16): INVx_Iac, INVx_Uac, INVx_Freq, INVx_Idc, INVx_Udc
        signed_value=True  (int16):  INVx_Pac (W register)

    Ví dụ:
        # Pac (int16, signed):
        raw_w = 1234, raw_w_sf = 65534 (= -2 as int16)
        decode_sunspec_scaled_value(1234, 65534, signed_value=True) → 12.34

        # Uac (uint16, unsigned):
        raw_v = 2214, raw_v_sf = 65535 (= -1 as int16)
        decode_sunspec_scaled_value(2214, 65535, signed_value=False) → 221.4
    """
    value = to_int16(raw_value) if signed_value else raw_value
    return value * (10.0 ** to_int16(raw_sf))


def decode_acc32_scaled(high: int, low: int, raw_sf: int) -> float:
    """Decode acc32 (2 register) với scale factor.
    Dùng cho INVx_Energy (tag WH). acc32 luôn là unsigned.
    """
    raw = to_uint32(high, low)
    return raw * (10.0 ** to_int16(raw_sf))
```

**Cách gọi đúng cho từng tag:**

```python
# INVx_Iac — uint16
INVx_Iac  = decode_sunspec_scaled_value(raw_aphA, raw_a_sf, signed_value=False)

# INVx_Uac — uint16
INVx_Uac  = decode_sunspec_scaled_value(raw_v, raw_v_sf, signed_value=False)

# INVx_Pac — int16 (có thể âm khi inverter tiêu thụ)
INVx_Pac  = decode_sunspec_scaled_value(raw_w, raw_w_sf, signed_value=True) / 1000

# INVx_Freq — uint16
INVx_Freq = decode_sunspec_scaled_value(raw_hz, raw_hz_sf, signed_value=False)

# INVx_Idc, INVx_Udc — uint16
INVx_Idc  = decode_sunspec_scaled_value(raw_dca, raw_dca_sf, signed_value=False)
INVx_Udc  = decode_sunspec_scaled_value(raw_dcv, raw_dcv_sf, signed_value=False)
```

> **Lưu ý quan trọng:** Khi poll inverter, phải đọc data register và scale-factor register trong **cùng một TCP request** (một block liên tiếp). Không đọc W ở vòng poll này rồi dùng W_SF từ vòng poll khác.

### 5.5. Optional control registers

> Các register dưới đây có quyền ghi. Không dùng trong MVP HMI monitoring nếu chưa có yêu cầu điều khiển công suất. Nếu dùng, phải có phân quyền, audit log và xác nhận an toàn vận hành.

| Tag | Protocol Register Dec | Pymodbus Address Dec | Hex | FC read | FC write | Qty | Data Type | Scale Factor | Unit | Access | Description |
|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|
| `INVx_Control_WMax_Limit` | `40268` | `267` | `0x010B` | `03` | `16` | `1` | `uint16` | `WMax_SF` at `40288` | `W` | `RW` | Setpoint maximum power output |
| `INVx_Control_Enable_Status` | `40353` | `352` | `0x0160` | `03` | `16` | `1` | `uint16 enum` | N/A | `enum` | `RW` | Enable/disable active power limit |

---

## 6. Register Map - SDM630

### 6.1. Áp dụng

Thiết bị:

```text
Device ID: SDM630
IP: 192.168.10.21
Port: 502
Slave ID: 2
```

Thông số Modbus:

| Field | Value |
|---|---|
| Protocol | Modbus TCP gateway to RTU |
| Register type | Input Register `3xxxx` |
| Function Code | `04` |
| Data format | `Float32 IEEE754` |
| Quantity per value | `2 registers` |
| Register order | Most significant register first, cần kiểm tra thực tế |
| Polling | `2000 ms` |

### 6.2. Register Map chính cho HMI

| HMI Tag | SDM630 Parameter | Protocol Register Dec | Pymodbus Address Dec | Pymodbus Address Hex | FC | Qty | Data Type | Scale Factor | Unit raw | Unit HMI | Access | Description | Alarm logic |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|
| `SDM_U_L1` | Phase 1 line to neutral volts | `30001-30002` | `0` | `0x0000` | `04` | `2` | `float32` | N/A | `V` | `V` | `RO` | Điện áp pha L1 | Warning nếu `<209 V` hoặc `>231 V` |
| `SDM_U_L2` | Phase 2 line to neutral volts | `30003-30004` | `2` | `0x0002` | `04` | `2` | `float32` | N/A | `V` | `V` | `RO` | Điện áp pha L2 | Warning nếu `<209 V` hoặc `>231 V` |
| `SDM_U_L3` | Phase 3 line to neutral volts | `30005-30006` | `4` | `0x0004` | `04` | `2` | `float32` | N/A | `V` | `V` | `RO` | Điện áp pha L3 | Warning nếu `<209 V` hoặc `>231 V` |
| `SDM_I_L1` | Phase 1 current | `30007-30008` | `6` | `0x0006` | `04` | `2` | `float32` | N/A | `A` | `A` | `RO` | Dòng pha L1 | Warning nếu bất thường so với công suất |
| `SDM_I_L2` | Phase 2 current | `30009-30010` | `8` | `0x0008` | `04` | `2` | `float32` | N/A | `A` | `A` | `RO` | Dòng pha L2 | Warning nếu bất thường so với công suất |
| `SDM_I_L3` | Phase 3 current | `30011-30012` | `10` | `0x000A` | `04` | `2` | `float32` | N/A | `A` | `A` | `RO` | Dòng pha L3 | Warning nếu bất thường so với công suất |
| `SDM_P_L1` | Phase 1 active power | `30013-30014` | `12` | `0x000C` | `04` | `2` | `float32` | N/A | `W` | `kW` | `RO` | Công suất tác dụng pha L1 | Warning nếu âm/dương ngược chiều kỳ vọng |
| `SDM_P_L2` | Phase 2 active power | `30015-30016` | `14` | `0x000E` | `04` | `2` | `float32` | N/A | `W` | `kW` | `RO` | Công suất tác dụng pha L2 | Warning nếu âm/dương ngược chiều kỳ vọng |
| `SDM_P_L3` | Phase 3 active power | `30017-30018` | `16` | `0x0010` | `04` | `2` | `float32` | N/A | `W` | `kW` | `RO` | Công suất tác dụng pha L3 | Warning nếu âm/dương ngược chiều kỳ vọng |
| `SDM_P_Total` | Total system power | `30053-30054` | `52` | `0x0034` | `04` | `2` | `float32` | N/A | `W` | `kW` | `RO` | Tổng công suất SDM630 | Dùng cho `P_total` |
| `SDM_Q_Total` | Total system VAr | `30061-30062` | `60` | `0x003C` | `04` | `2` | `float32` | N/A | `VAr` | `kVAr` | `RO` | Tổng công suất phản kháng, optional | Optional |
| `SDM_S_Total` | Total system VA | `30057-30058` | `56` | `0x0038` | `04` | `2` | `float32` | N/A | `VA` | `kVA` | `RO` | Tổng công suất biểu kiến, optional | Optional |
| `SDM_PF` | Total system power factor | `30063-30064` | `62` | `0x003E` | `04` | `2` | `float32` | N/A | `-` | `-` | `RO` | Hệ số công suất tổng | Warning nếu thấp hơn ngưỡng cấu hình |
| `SDM_Freq` | Frequency of supply voltages | `30071-30072` | `70` | `0x0046` | `04` | `2` | `float32` | N/A | `Hz` | `Hz` | `RO` | Tần số lưới | Warning nếu `<49.5 Hz` hoặc `>50.5 Hz` |
| `SDM_E_Import` | Import Wh since last reset | `30073-30074` | `72` | `0x0048` | `04` | `2` | `float32` | N/A | `kWh/MWh` | `kWh` | `RO` | Điện năng import, cần kiểm tra đơn vị thực tế | Dùng khi chọn `sdm_energy_mode=import` |
| `SDM_E_Export` | Export Wh since last reset | `30075-30076` | `74` | `0x004A` | `04` | `2` | `float32` | N/A | `kWh/MWh` | `kWh` | `RO` | Điện năng export, cần kiểm tra chiều công tơ | Dùng khi chọn `sdm_energy_mode=export` |
| `SDM_E_Total` | Total kWh | `30343-30344` | `342` | `0x0156` | `04` | `2` | `float32` | N/A | `kWh` | `kWh` | `RO` | Tổng điện năng kWh của SDM630 | Khuyến nghị dùng sau khi xác nhận chiều đo |

### 6.3. Công thức convert SDM630 — Python code

SDM630 trả về `Float32 IEEE754`, mỗi giá trị chiếm 2 register 16-bit theo thứ tự **most significant register first** (big-endian word order).

> **Lưu ý byte order:** Manual SDM630 quy định `most significant register first` (big-endian word order) là mặc định. Nếu đọc ra giá trị vô lý (ví dụ điện áp = 3.14e+28 V), kiểm tra cấu hình register order trên chính thiết bị SDM630 (normal/reversed) — đây là setting của meter, không phải lỗi gateway. Không mặc định kết luận gateway đảo byte.

> **Quy ước dấu HMI:** SDM630 lab đang trả công suất âm khi hệ PV phát/export. Backend giữ nguyên raw meter value và dùng `display_scale: -0.001` cho `SDM_P_L1`, `SDM_P_L2`, `SDM_P_L3`, `SDM_P_Total` để HMI hiển thị công suất phát là số dương. Không áp dụng đảo dấu cho voltage/current/frequency/PF/energy.

#### Hàm decode chuẩn — dùng `struct` (portable, không phụ thuộc version pymodbus)

```python
import struct

def decode_float32_be(registers: list[int]) -> float:
    """Decode 2 Modbus registers dạng IEEE754 float32, big-endian word order.
    Dùng cho tất cả tag SDM630.

    Args:
        registers: List 2 phần tử [reg_high, reg_low] từ pymodbus result.registers

    Returns:
        Giá trị float đã decode

    Ví dụ:
        result = client.read_input_registers(address=0, count=2, slave=2)
        voltage_l1 = decode_float32_be(result.registers[0:2])  # SDM_U_L1
    """
    raw = struct.pack('>HH', registers[0], registers[1])
    return struct.unpack('>f', raw)[0]
```

> ⚠️ **Lưu ý kỹ thuật (sửa lỗi từ Grok):** Grok gợi ý `byteorder=">I"` cho pymodbus — đây là **sai**. `">I"` là format string của `struct`, không phải tham số hợp lệ của `BinaryPayloadDecoder`. Dùng `struct` như trên là cách portable và đúng nhất, hoặc nếu muốn dùng pymodbus API thì phải dùng `Endian.BIG` (không phải `">I"`).

#### Công thức convert từng tag (tham chiếu)

```text
SDM_U_L1    = decode_float32_be([reg[0], reg[1]])          # pymodbus addr 0..1
SDM_U_L2    = decode_float32_be([reg[2], reg[3]])          # pymodbus addr 2..3
SDM_U_L3    = decode_float32_be([reg[4], reg[5]])          # pymodbus addr 4..5

SDM_I_L1    = decode_float32_be([reg[6], reg[7]])          # pymodbus addr 6..7
SDM_I_L2    = decode_float32_be([reg[8], reg[9]])          # pymodbus addr 8..9
SDM_I_L3    = decode_float32_be([reg[10], reg[11]])        # pymodbus addr 10..11

SDM_P_L1    = decode_float32_be([reg[12], reg[13]]) * -0.001 # W -> kW, invert export sign
SDM_P_L2    = decode_float32_be([reg[14], reg[15]]) * -0.001
SDM_P_L3    = decode_float32_be([reg[16], reg[17]]) * -0.001

SDM_P_Total = decode_float32_be(result_52.registers) * -0.001  # addr 52..53
SDM_Freq    = decode_float32_be(result_70.registers)          # addr 70..71
SDM_PF      = decode_float32_be(result_62.registers)          # addr 62..63
SDM_E_Total = decode_float32_be(result_342.registers)         # addr 342..343
```

#### Chiến lược poll SDM630 hiệu quả

Đọc một block lớn liên tiếp thay vì nhiều request nhỏ:

```python
# Block 1: U, I, P các pha — pymodbus addr 0..17 (qty=18)
result_ui = client.read_input_registers(address=0, count=18, slave=2)
# Block 2: P_Total, S, Q, PF, Freq — pymodbus addr 52..71 (qty=20)
result_pf = client.read_input_registers(address=52, count=20, slave=2)
# Block 3: E_Total riêng (xa về địa chỉ)
result_e = client.read_input_registers(address=342, count=2, slave=2)
```

### 6.4. Lưu ý về điện năng SDM630

Trong commissioning phải xác nhận chiều đo công tơ:

```text
Nếu sản lượng phát tăng ở register Import:
  SDM_E_Total dùng SDM_E_Import hoặc Total kWh theo cấu hình

Nếu sản lượng phát tăng ở register Export:
  SDM_E_Total dùng SDM_E_Export hoặc Total kWh theo cấu hình

Nếu chỉ cần tổng lũy kế không quan tâm chiều:
  SDM_E_Total dùng register 30343 Total kWh
```

Cấu hình đề xuất:

```yaml
sdm630:
  energy_mode: total_kwh
  allowed_values:
    - total_kwh
    - import_wh
    - export_wh
```

---

## 7. Register Map - PVmet75

### 7.1. Áp dụng

Thiết bị:

```text
Device ID: PVmet75
IP: 192.168.10.23
Port: 502
Slave ID: 60
```

Thông số gốc của PVmet75:

| Field | Value |
|---|---|
| Protocol | SunSpec / Modbus |
| Serial default | `9600`, `None`, `1 stop bit` |
| RS485 | 2-wire half duplex |
| Device ID | `60` |
| Function Code | `03` |
| Polling | `5000 ms` |

### 7.2. Register Map chính cho HMI

> **Tag chính cho HMI và alarm:** `PVmet_Irradiance` — đây là **computed alias**, không phải raw register. Nguồn raw được chọn theo cấu hình `pvmet75.irradiance_source`:
> - `poa` → `PVmet_Irradiance_POA` từ register `40086` (Plane-of-Array)
> - `ghi` → `PVmet_Irradiance_GHI` từ register `40085` (Global Horizontal)
>
> `PVmet_Irradiance` là tag dùng cho alarm `LOW_POWER_HIGH_IRRADIANCE` và hiển thị trên màn hình chính. Xác nhận `irradiance_source` bằng commissioning trước khi chốt cấu hình.

> **⚠️ Commissioning required — irradiance source:** PVmet75 có thể đo GHI (global horizontal) hoặc POA (plane-of-array) tùy cách lắp cảm biến. Nếu cảm biến đang đo GHI, register 40086 (POA) có thể trả về 0 hoặc giá trị sai. Khi commissioning, đọc cả 40085 và 40086 đồng thời và so sánh với điều kiện nắng thực tế để xác nhận register nào đang có dữ liệu đúng. Cấu hình sau trong `device_config.yaml`:

```yaml
pvmet75:
  irradiance_source: "poa"   # poa | ghi — xác nhận bằng commissioning
  poa_register: 40086        # Plane-of-Array, pymodbus addr 85
  ghi_register: 40085        # Global Horizontal, pymodbus addr 84
```

> **⚠️ Commissioning required — PVmet75 firmware:** Manual PVmet75 ghi rằng firmware mặc định chỉ hỗ trợ RS-422 point-to-point; firmware addressable RS-485 (multi-drop, slave ID) là tùy chọn. Nếu thiết bị không phản hồi ở slave ID 60, xác nhận firmware version và mode RS-485/RS-422 của thiết bị trước khi kết luận gateway hoặc IP sai.

| HMI Tag | PVmet Name | SunSpec Register | Protocol Register Dec | Pymodbus Address Dec | Pymodbus Address Hex | FC | Qty | Data Type | Scale Factor | Unit | Access | Description | Alarm logic |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|---|---|
| `PVmet_Ambient_Temp` | `E_BaseMet_Air_Temperature` | `0072` | `40072` | `71` | `0x0047` | `03` | `1` | `int16` | `-1` | `degC` | `RO` | Nhiệt độ môi trường | Warning nếu giá trị bất thường hoặc mất dữ liệu |
| `PVmet_Irradiance_GHI` | `E_Irradiance_Global_Horizontal_1` | `0085` | `40085` | `84` | `0x0054` | `03` | `1` | `uint16` | `0` | `W/m2` | `RO` | Global Horizontal Irradiance — raw register | Optional |
| `PVmet_Irradiance_POA` | `E_Irradiance_Plane_of_Array_1` | `0086` | `40086` | `85` | `0x0055` | `03` | `1` | `uint16` | `0` | `W/m2` | `RO` | Plane-of-Array Irradiance — raw register | Nguồn mặc định khi `irradiance_source=poa` |
| `PVmet_Irradiance` | Computed alias | N/A | N/A | N/A | N/A | N/A | N/A | `computed` | N/A | `W/m2` | N/A | **Computed alias** — chọn POA hoặc GHI theo `pvmet75.irradiance_source`. Dùng tag này trong alarm và HMI. | Warning nếu `>600 W/m2` nhưng công suất thấp |
| `PVmet_Module_Temp` | `E_BOM_Temp_1` | `0092` | `40092` | `91` | `0x005B` | `03` | `1` | `int16` | `-1` | `degC` | `RO` | Nhiệt độ sau module PV | Warning nếu cao hơn ngưỡng cấu hình |
| `PVmet_Module_Temp_2` | `E_BOM_Temp_2` | `0093` | `40093` | `92` | `0x005C` | `03` | `1` | `int16` | `-1` | `degC` | `RO` | Nhiệt độ module thứ 2, optional | Optional |
| `PVmet_Status` | Computed communication status | N/A | N/A | N/A | N/A | N/A | N/A | `computed` | N/A | `-` | N/A | Online/Offline từ polling status và timestamp | Fault nếu offline quá thời gian cấu hình |

### 7.3. Công thức convert PVmet75

```text
PVmet_Ambient_Temp    = signed(raw40072) * 10^-1
PVmet_Irradiance_GHI  = raw40085 * 10^0
PVmet_Irradiance_POA  = raw40086 * 10^0
PVmet_Irradiance      = selected by pvmet75.irradiance_source ("poa" → POA, "ghi" → GHI)
PVmet_Module_Temp     = signed(raw40092) * 10^-1
PVmet_Status          = computed from last_successful_poll_at
```

---

## 8. Logic tính toán KPI

### 8.1. Tổng công suất phát hiện tại

Phương án chính, đúng theo sơ đồ hệ thống:

```text
P_SDM630 = SDM_P_Total
```

Hoặc nếu muốn tự cộng 3 pha:

```text
P_SDM630 = SDM_P_L1 + SDM_P_L2 + SDM_P_L3
```

Tổng công suất hệ thống:

```text
P_total = P_SDM630 + INV4_Pac
```

Trong đó đơn vị đều phải là `kW`.

### 8.2. Tổng điện năng phát ra lũy kế

Phương án khuyến nghị:

```text
E_total = SDM_E_Total + INV4_Energy
```

Trong đó:

```text
SDM_E_Total  = điện năng của 3 inverter đi qua SDM630
INV4_Energy  = điện năng lũy kế đọc trực tiếp từ inverter 4
```

Phương án thay thế nếu muốn lấy toàn bộ từ inverter:

```text
E_total = INV1_Energy + INV2_Energy + INV3_Energy + INV4_Energy
```

### 8.3. Logic không được dùng

Không dùng công thức sau:

```text
P_total = SDM_P_Total + INV1_Pac + INV2_Pac + INV3_Pac + INV4_Pac
```

Lý do:

```text
SDM_P_Total đã bao gồm công suất của INV1, INV2, INV3.
Cộng thêm INV1_Pac, INV2_Pac, INV3_Pac sẽ bị đếm trùng.
```

Tương tự, không dùng:

```text
E_total = SDM_E_Total + INV1_Energy + INV2_Energy + INV3_Energy + INV4_Energy
```

nếu `SDM_E_Total` đã là điện năng của 3 inverter đầu.

### 8.4. System_Status

Quy tắc đề xuất:

```text
Nếu có thiết bị critical/offline kéo dài:
  System_Status = Fault

Nếu có alarm mức Warning:
  System_Status = Warning

Nếu tất cả thiết bị online và không có warning/fault:
  System_Status = Normal

Nếu mất dữ liệu toàn hệ thống hoặc backend không đọc được thiết bị:
  System_Status = Offline
```

Pseudo-code Python:

```python
def compute_system_status(devices, alarms):
    if all(device["status"] == "Offline" for device in devices):
        return "Offline"

    if any(alarm["severity"] in ("Fault", "Critical") for alarm in alarms):
        return "Fault"

    if any(alarm["severity"] == "Warning" for alarm in alarms):
        return "Warning"

    return "Normal"
```

---

## 9. Alarm Configuration

### 9.1. Severity

| Severity | Màu UI | Ý nghĩa |
|---|---|---|
| `Normal` | Green | Hoạt động bình thường |
| `Warning` | Yellow/Orange | Bất thường cần theo dõi |
| `Fault` | Red | Lỗi cần xử lý |
| `Critical` | Red flashing | Lỗi nghiêm trọng, ảnh hưởng vận hành/an toàn |
| `Offline` | Dark gray | Mất truyền thông hoặc không có dữ liệu hiện tại |

### 9.2. Alarm thresholds mặc định

| Alarm ID | Áp dụng | Điều kiện | Severity | Delay | Message |
|---|---|---|---|---:|---|
| `AC_VOLTAGE_LOW` | `INVx_Uac`, `SDM_U_L1..L3` | `< 209 V` | `Warning` | `10 s` | Điện áp AC thấp hơn 209 V |
| `AC_VOLTAGE_HIGH` | `INVx_Uac`, `SDM_U_L1..L3` | `> 231 V` | `Warning` | `10 s` | Điện áp AC cao hơn 231 V |
| `FREQ_LOW` | `INVx_Freq`, `SDM_Freq` | `< 49.5 Hz` | `Warning` | `10 s` | Tần số thấp hơn 49.5 Hz |
| `FREQ_HIGH` | `INVx_Freq`, `SDM_Freq` | `> 50.5 Hz` | `Warning` | `10 s` | Tần số cao hơn 50.5 Hz |
| `DEVICE_STALE` | All devices | `now - last_successful_poll_at > 2 * polling_interval` | `Warning` | `0 s` | Dữ liệu thiết bị không còn mới |
| `DEVICE_OFFLINE` | All devices | `now - last_successful_poll_at > 5 * polling_interval` | `Fault` | `0 s` | Mất truyền thông thiết bị |
| `INVERTER_EVENT` | `INVx_Alarm` | `Evt1 != 0` | `Warning` | `0 s` | Inverter có event/alarm — MVP: nếu `{device}_Alarm` ≠ 0 → Warning với message `"Inverter event active, Evt1=0x{value:08X}"`. Phase 2: decode từng bit theo SMA event table để phân loại Warning/Fault/Critical. |
| `HIGH_MODULE_TEMP` | `PVmet_Module_Temp` | `>= 70 degC` | `Warning` | `60 s` | Nhiệt độ module cao |
| `CRITICAL_MODULE_TEMP` | `PVmet_Module_Temp` | `>= 85 degC` | `Critical` | `10 s` | Nhiệt độ module rất cao |
| `LOW_POWER_HIGH_IRRADIANCE` | `P_total`, `PVmet_Irradiance` | `PVmet_Irradiance > 600 W/m2` và `P_total < expected_power_kw * 0.5` | `Warning` | `300 s` | Công suất phát thấp so với bức xạ |

### 9.3. Expected power theo irradiance

Cấu hình cần có:

```yaml
plant:
  installed_capacity_kwp: 16.0
  performance_ratio_expected: 0.75
```

Công thức đề xuất:

```text
expected_power_kw = installed_capacity_kwp * (PVmet_Irradiance / 1000) * performance_ratio_expected
```

Alarm:

```text
Nếu PVmet_Irradiance > 600 W/m2
và P_total < expected_power_kw * 0.5
trong 5 phút
=> LOW_POWER_HIGH_IRRADIANCE
```

### 9.4. Quy tắc hiển thị khi mất truyền thông

Khi thiết bị offline:

```text
Không giữ giá trị cũ như dữ liệu hiện tại.
Hiển thị status = Offline.
Các value realtime hiển thị "--".
Giữ last_value trong database nhưng frontend phải biết data stale.
Luôn hiển thị last_update_at.
```

Ví dụ response frontend:

```json
{
  "device_id": "INV3",
  "status": "Offline",
  "last_update_at": "2026-04-27T10:21:35+07:00",
  "values": {
    "INV3_Pac": null,
    "INV3_Udc": null,
    "INV3_Uac": null
  }
}
```

---

## 10. Example Configuration YAML

File gợi ý: `device_config.yaml`

```yaml
version: 1

plant:
  name: "Solar PV HMI"
  timezone: "Asia/Ho_Chi_Minh"
  installed_capacity_kwp: 16.0
  performance_ratio_expected: 0.75
  total_power_formula: "SDM_P_Total + INV4_Pac"
  total_energy_formula: "SDM_E_Total + INV4_Energy"
  # ⚠️ sdm_energy_mode: xác nhận chiều đo SDM630 bằng commissioning trước khi chọn giá trị này.
  # total_kwh = register 30343 (Import+Export), dùng được khi hệ thống chỉ phát một chiều.
  # Nếu có cả import/export (ví dụ có tải tiêu thụ), dùng export_wh hoặc import_wh sau khi xác nhận chiều.
  sdm_energy_mode: "total_kwh" # total_kwh | import_wh | export_wh — VERIFY khi commissioning
  # MVP: dùng total_kwh (register 30343). Để switch sang import_wh/export_wh,
  # register SDM_E_Import (30073) và SDM_E_Export (30075) đã có trong register_groups.sdm630.

modbus_defaults:
  timeout_ms: 3000
  retries: 2
  byte_order: "big"
  word_order: "big"

devices:
  - id: "INV1"
    type: "sma_inverter"
    ip: "192.168.10.31"
    port: 502
    slave_id: 126
    protocol: "modbus_tcp_sunspec"
    function_code: 3
    polling_interval_ms: 2000

  - id: "INV2"
    type: "sma_inverter"
    ip: "192.168.10.32"
    port: 502
    slave_id: 126
    protocol: "modbus_tcp_sunspec"
    function_code: 3
    polling_interval_ms: 2000

  - id: "INV3"
    type: "sma_inverter"
    ip: "192.168.10.33"
    port: 502
    slave_id: 126
    protocol: "modbus_tcp_sunspec"
    function_code: 3
    polling_interval_ms: 2000

  - id: "INV4"
    type: "sma_inverter"
    ip: "192.168.10.34"
    port: 502
    slave_id: 126
    protocol: "modbus_tcp_sunspec"
    function_code: 3
    polling_interval_ms: 2000

  - id: "SDM630"
    type: "power_meter"
    ip: "192.168.10.21"
    port: 502
    slave_id: 2
    protocol: "modbus_tcp_to_rtu"
    function_code: 4
    polling_interval_ms: 2000
    energy_mode: "total_kwh"

  - id: "PVmet75"
    type: "weather_station"
    ip: "192.168.10.23"
    port: 502
    slave_id: 60
    protocol: "modbus_tcp_to_rtu_sunspec"
    function_code: 3
    polling_interval_ms: 5000
    irradiance_source: "poa"  # poa | ghi — xác nhận bằng commissioning
    poa_register: 40086       # Plane-of-Array, pymodbus addr 85
    ghi_register: 40085       # Global Horizontal, pymodbus addr 84

register_groups:
  sma_inverter:
    - tag: "{device}_Iac"
      register: 40189
      address: 188
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_register: 40192
      scale_address: 191
      unit: "A"

    - tag: "{device}_Uac"
      register: 40196
      address: 195
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_register: 40199
      scale_address: 198
      unit: "V"

    - tag: "{device}_Pac"
      register: 40200
      address: 199
      fc: 3
      quantity: 1
      data_type: "int16"
      signed_value: true
      scale_register: 40201
      scale_address: 200
      source_unit: "W"
      display_unit: "kW"
      display_scale: 0.001

    - tag: "{device}_Freq"
      register: 40202
      address: 201
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_register: 40203
      scale_address: 202
      unit: "Hz"

    - tag: "{device}_Energy"
      register: 40210
      address: 209
      fc: 3
      quantity: 2
      data_type: "acc32"
      scale_register: 40212
      scale_address: 211
      source_unit: "Wh"
      display_unit: "kWh"
      display_scale: 0.001

    - tag: "{device}_Alarm"
      register: 40226
      address: 225
      fc: 3
      quantity: 2
      data_type: "uint32"
      unit: "bitmask"

    - tag: "{device}_PVConn"
      register: 40300
      address: 299
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      unit: "enum"
      # Raw PV connection register. Dùng kết hợp với Evt1 và last_successful_poll_at
      # để tính computed tag {device}_Status. KHÔNG map trực tiếp thành Running/Standby.

    # {device}_Status là computed tag — xem computed_tags bên dưới.

    - tag: "{device}_Idc"
      register: 40641
      address: 640
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_register: 40624
      scale_address: 623
      unit: "A"

    - tag: "{device}_Udc"
      register: 40642
      address: 641
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_register: 40625
      scale_address: 624
      unit: "V"

    - tag: "{device}_Pdc_MPPT1"
      register: 40643
      address: 642
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_register: 40626
      scale_address: 625
      source_unit: "W"
      display_unit: "kW"
      display_scale: 0.001
      optional: true
      # Không poll mặc định trong MVP. Bật khi cần phân tích hiệu suất DC/AC.

  sdm630:
    - tag: "SDM_U_L1"
      register: 30001
      address: 0
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "V"

    - tag: "SDM_U_L2"
      register: 30003
      address: 2
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "V"

    - tag: "SDM_U_L3"
      register: 30005
      address: 4
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "V"

    - tag: "SDM_I_L1"
      register: 30007
      address: 6
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "A"

    - tag: "SDM_I_L2"
      register: 30009
      address: 8
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "A"

    - tag: "SDM_I_L3"
      register: 30011
      address: 10
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "A"

    - tag: "SDM_P_L1"
      register: 30013
      address: 12
      fc: 4
      quantity: 2
      data_type: "float32"
      source_unit: "W"
      display_unit: "kW"
      display_scale: -0.001

    - tag: "SDM_P_L2"
      register: 30015
      address: 14
      fc: 4
      quantity: 2
      data_type: "float32"
      source_unit: "W"
      display_unit: "kW"
      display_scale: -0.001

    - tag: "SDM_P_L3"
      register: 30017
      address: 16
      fc: 4
      quantity: 2
      data_type: "float32"
      source_unit: "W"
      display_unit: "kW"
      display_scale: -0.001

    - tag: "SDM_P_Total"
      register: 30053
      address: 52
      fc: 4
      quantity: 2
      data_type: "float32"
      source_unit: "W"
      display_unit: "kW"
      display_scale: -0.001

    - tag: "SDM_PF"
      register: 30063
      address: 62
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "-"

    - tag: "SDM_Freq"
      register: 30071
      address: 70
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "Hz"

    - tag: "SDM_E_Import"
      register: 30073
      address: 72
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "kWh"
      # Điện năng import — dùng khi sdm_energy_mode=import_wh

    - tag: "SDM_E_Export"
      register: 30075
      address: 74
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "kWh"
      # Điện năng export — dùng khi sdm_energy_mode=export_wh

    - tag: "SDM_E_Total"
      register: 30343
      address: 342
      fc: 4
      quantity: 2
      data_type: "float32"
      unit: "kWh"

  pvmet75:
    - tag: "PVmet_Ambient_Temp"
      register: 40072
      address: 71
      fc: 3
      quantity: 1
      data_type: "int16"
      signed_value: true
      scale_factor: -1
      unit: "degC"

    - tag: "PVmet_Irradiance_GHI"
      register: 40085
      address: 84
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_factor: 0
      unit: "W/m2"

    - tag: "PVmet_Irradiance_POA"
      register: 40086
      address: 85
      fc: 3
      quantity: 1
      data_type: "uint16"
      signed_value: false
      scale_factor: 0
      unit: "W/m2"

    - tag: "PVmet_Module_Temp"
      register: 40092
      address: 91
      fc: 3
      quantity: 1
      data_type: "int16"
      signed_value: true
      scale_factor: -1
      unit: "degC"

computed_tags:
  - tag: "P_total"
    unit: "kW"
    formula: "SDM_P_Total + INV4_Pac"

  - tag: "E_total"
    unit: "kWh"
    formula: "SDM_E_Total + INV4_Energy"

  - tag: "PVmet_Irradiance"
    unit: "W/m2"
    formula: "PVmet_Irradiance_POA if pvmet75.irradiance_source == 'poa' else PVmet_Irradiance_GHI"
    # Xác nhận irradiance_source bằng commissioning trước khi deploy

  - tag: "{device}_Status"
    unit: "-"
    formula: "computed from last_successful_poll_at + {device}_PVConn + {device}_Alarm + {device}_Pac"
    # Running:  online + {device}_PVConn connected + {device}_Alarm == 0 + {device}_Pac > 0
    # Standby:  online + {device}_PVConn connected + {device}_Alarm == 0 + {device}_Pac == 0
    # Warning:  online + {device}_PVConn connected + {device}_Alarm != 0
    # Fault:    online + {device}_PVConn disconnect
    # Offline:  last_successful_poll_at > offline_multiplier * polling_interval
    # Phase 2: khi có bảng decode Evt1, phân loại event Warning vs Fault/Critical theo bit.

  - tag: "System_Status"
    formula: "computed_from_device_status_and_alarm_severity"

  - tag: "Active_Alarm"
    formula: "highest_severity_active_alarm"

alarms:
  ac_voltage:
    warning_low_v: 209
    warning_high_v: 231
    delay_seconds: 10

  frequency:
    warning_low_hz: 49.5
    warning_high_hz: 50.5
    delay_seconds: 10

  communication:
    stale_multiplier: 2
    offline_multiplier: 5

  module_temperature:
    warning_deg_c: 70
    critical_deg_c: 85

  low_power_high_irradiance:
    irradiance_threshold_w_m2: 600
    expected_power_ratio_threshold: 0.5
    delay_seconds: 300
```

---

## 11. Hướng dẫn sử dụng cho AI coding agent

### 11.1. Cách đọc file này

AI coding agent phải dùng file này làm source of truth cho:

```text
- Danh sách thiết bị
- IP/port/slave_id
- Register address
- Function code
- Data type
- Unit conversion
- Tag naming
- KPI formula
- Alarm threshold
```

Không tự suy luận lại register từ PDF nếu file này đã định nghĩa rõ.

### 11.2. Cách triển khai backend polling

Backend polling trong tài liệu này thống nhất theo hướng **Python + pymodbus**. Frontend có thể dùng TypeScript/React, nhưng phần đọc Modbus nên triển khai bằng Python để dễ test trực tiếp tại lab.

Backend nên có các module:

```text
modbus/
├── client.py
├── decoders.py
├── poller.py
├── register_map.py
└── device_status.py
```

Luồng xử lý:

```text
1. Load device_config.yaml
2. Với từng device:
   - Tạo Modbus TCP client
   - Poll register theo group
   - Decode raw value
   - Apply scale factor
   - Convert unit hiển thị
   - Update last_successful_poll_at
   - Emit realtime event
   - Write timeseries database
3. Tính computed tags:
   - P_total
   - E_total
   - System_Status
   - Active_Alarm
4. Evaluate alarms
```

#### Quy tắc bắt buộc khi đọc SunSpec scale factor

Với inverter SMA SunSpec, nhiều giá trị không trả về dạng đã scale sẵn. Giá trị đo và scale factor là hai register riêng biệt, ví dụ:

```text
AC Power: protocol register 40200 → pymodbus address 199
W_SF:     protocol register 40201 → pymodbus address 200

Pac = signed(raw_40200) * 10^signed(raw_40201)
```

Vì vậy, backend phải đọc **data register và scale-factor register trong cùng một polling block**, không đọc giá trị ở vòng poll này rồi lấy scale factor ở vòng poll khác.

Ví dụ đúng với `pymodbus`:

```python
# Đọc block liên tiếp để lấy W và W_SF trong cùng một TCP request
# protocol registers: 40200..40201
# pymodbus zero-based address: 199..200
result = client.read_holding_registers(address=199, count=2, slave=slave_id)
raw_w, raw_w_sf = result.registers
pac_kw = decode_sunspec_scaled_value(raw_w, raw_w_sf, signed_value=True) / 1000.0
```

Khuyến nghị khi poll inverter: đọc theo block liên tiếp đủ rộng, ví dụ vùng `40189..40212`, để lấy dòng/áp/công suất/tần số/điện năng và các scale factor tương ứng trong một lần đọc.

### 11.3. Data contract realtime gợi ý

> **Stack frontend:** React + Vite + TypeScript. Backend Python emit Socket.IO event; frontend dùng `socket.io-client` để nhận. Payload dưới đây là contract giữa backend và frontend — không được thay đổi key name khi implement.

#### Canonical tag → API path mapping

AI agent phải dùng bảng này để map giữa tag HMI (dùng trong code backend, alarm, config) và key trong Socket.IO payload (dùng trong frontend):

| Canonical tag | Socket.IO path | Ví dụ giá trị |
|---|---|---|
| `INV1_Pac` | `inverters.INV1.Pac` | `3.2` |
| `INV1_Uac` | `inverters.INV1.Uac` | `221.4` |
| `INV1_Iac` | `inverters.INV1.Iac` | `8.1` |
| `INV1_Udc` | `inverters.INV1.Udc` | `420.5` |
| `INV1_Idc` | `inverters.INV1.Idc` | `6.2` |
| `INV1_Freq` | `inverters.INV1.Freq` | `50.01` |
| `INV1_Energy` | `inverters.INV1.Energy` | `3123.4` |
| `INV1_Status` | `inverters.INV1.Status` | `"Running"` |
| `INV1_Alarm` | `inverters.INV1.Alarm` | `null` hoặc `"0x00000001"` |
| `SDM_P_Total` | `sdm630.P_Total` | `9.3` |
| `SDM_P_L1` | `sdm630.P_L1` | `3.1` |
| `SDM_P_L2` | `sdm630.P_L2` | `3.0` |
| `SDM_P_L3` | `sdm630.P_L3` | `3.2` |
| `SDM_U_L1` | `sdm630.U_L1` | `221.1` |
| `SDM_Freq` | `sdm630.Freq` | `50.0` |
| `SDM_PF` | `sdm630.PF` | `0.99` |
| `SDM_E_Total` | `sdm630.E_Total` | `9200.5` |
| `PVmet_Irradiance` | `pvmet75.Irradiance` | `780` |
| `PVmet_Ambient_Temp` | `pvmet75.Ambient_Temp` | `32.5` |
| `PVmet_Module_Temp` | `pvmet75.Module_Temp` | `55.2` |
| `PVmet_Status` | `pvmet75.Status` | `"Normal"` |
| `P_total` | `kpi.P_total` | `12.45` |

> **Lưu ý pvmet75 payload:** Backend chỉ emit `pvmet75.Irradiance` (computed alias theo `irradiance_source`), **không emit** `Irradiance_GHI` và `Irradiance_POA` riêng lẻ trong event `hmi:realtime`. Nếu frontend cần cả hai giá trị raw để so sánh, tạo REST endpoint riêng `/api/pvmet/raw` — không nhét vào realtime payload.

| `E_total` | `kpi.E_total` | `12345.6` |
| `System_Status` | `kpi.System_Status` | `"Normal"` |
| `Active_Alarm` | `kpi.Active_Alarm` | `null` |

Pattern cho INV2–INV4 (thay `INV1` bằng `INV2`, `INV3`, `INV4`):

| Pattern | Socket.IO path pattern |
|---|---|
| `INVx_Pac` | `inverters.INVx.Pac` |
| `INVx_Uac` | `inverters.INVx.Uac` |
| `INVx_Iac` | `inverters.INVx.Iac` |
| `INVx_Udc` | `inverters.INVx.Udc` |
| `INVx_Idc` | `inverters.INVx.Idc` |
| `INVx_Freq` | `inverters.INVx.Freq` |
| `INVx_Energy` | `inverters.INVx.Energy` |
| `INVx_Status` | `inverters.INVx.Status` |
| `INVx_Alarm` | `inverters.INVx.Alarm` |

Socket.IO event:

```text
event: hmi:realtime
```

Payload:

```json
{
  "timestamp": "2026-04-27T10:30:00+07:00",
  "kpi": {
    "P_total": 12.45,
    "E_total": 12345.6,
    "System_Status": "Normal",
    "Active_Alarm": null
  },
  "inverters": {
    "INV1": {
      "Status": "Running",
      "Udc": 420.5,
      "Idc": 6.2,
      "Uac": 221.4,
      "Iac": 8.1,
      "Pac": 3.2,
      "Freq": 50.01,
      "Energy": 3123.4,
      "Alarm": null,
      "last_update_at": "2026-04-27T10:30:00+07:00"
    }
  },
  "sdm630": {
    "U_L1": 221.1,
    "U_L2": 220.7,
    "U_L3": 221.5,
    "I_L1": 8.0,
    "I_L2": 7.9,
    "I_L3": 8.2,
    "P_L1": 3.1,
    "P_L2": 3.0,
    "P_L3": 3.2,
    "P_Total": 9.3,
    "E_Total": 9200.5,
    "Freq": 50.0,
    "PF": 0.99,
    "last_update_at": "2026-04-27T10:30:00+07:00"
  },
  "pvmet75": {
    "Irradiance": 780,
    "Ambient_Temp": 32.5,
    "Module_Temp": 55.2,
    "Status": "Normal",
    "last_update_at": "2026-04-27T10:30:00+07:00"
  },
  "alarms": []
}
```

### 11.4. Không scaffold lại project

Nếu codebase đã có sẵn, AI coding agent phải:

```text
- Đọc /backend và /frontend hiện có trước khi viết code mới
- Không tạo project mới từ đầu nếu đã có cấu trúc
- Không đổi tag naming khi không cần
- Không đổi công thức P_total/E_total
- Không hard-code IP trong source — đọc từ device_config.yaml
- Không giữ giá trị cũ như realtime khi thiết bị offline (trả null)
- Không tự suy luận register từ PDF nếu file này đã định nghĩa rõ
- Backend: Python + pymodbus. Không dùng Node.js hay TypeScript cho backend.
```

---

## 12. Ghi chú commissioning

### 12.1. Checklist đọc thử register

| Thiết bị | Test | Kỳ vọng |
|---|---|---|
| `INV1..INV4` | Đọc `40200`, `40201`, `40202`, `40203` | Có Pac/Freq hợp lý |
| `INV1..INV4` | Đọc `40641`, `40642` và scale `40624`, `40625` | Có Udc/Idc hợp lý |
| `SDM630` | Đọc `30001`, `30007`, `30013`, `30053` | Có U/I/P hợp lý |
| `SDM630` | Đọc `30343` | Có kWh lũy kế hợp lý |
| `PVmet75` | Đọc `40072`, `40085`, `40086`, `40092` | Có nhiệt độ + xác nhận GHI (40085) và POA (40086) — so sánh cả hai với điều kiện nắng thực tế để chọn irradiance_source |

### 12.2. Checklist xác nhận chiều đo SDM630

Cần xác nhận thực tế:

```text
- SDM_P_L1/L2/L3 dương hay âm khi inverter phát?
- SDM_E_Import hay SDM_E_Export tăng khi inverter phát?
- SDM_E_Total 30343 có phù hợp với sản lượng 3 inverter đầu không?
```

Nếu công suất phát hiển thị âm, có 2 cách xử lý:

```text
1. Đổi chiều dây/CT theo thực tế điện.
2. Nếu xác nhận thiết kế cho phép, cấu hình sign_correction = -1 trong software.
```

Không tự đảo dấu trong code nếu chưa có xác nhận commissioning.

### 12.3. Checklist tránh lệch địa chỉ

Với `pymodbus`, phải dùng `pymodbus_address_dec`, không dùng trực tiếp `protocol_register`.

Ví dụ đúng:

```python
# Đọc SMA W và W_SF tại protocol registers 40200..40201
# pymodbus address = protocol_register - 40001
result = client.read_holding_registers(address=199, count=2, slave=slave_id)
raw_w, raw_w_sf = result.registers
pac_kw = decode_sunspec_scaled_value(raw_w, raw_w_sf, signed_value=True) / 1000
```

Ví dụ sai:

```python
# Sai: dùng protocol register trực tiếp làm pymodbus address
client.read_holding_registers(address=40200, count=1, slave=slave_id)

# Sai: đọc W ở vòng poll này nhưng dùng W_SF từ vòng poll trước/sau
# Có thể gây sai scale khi thiết bị hoặc profile trả dữ liệu thay đổi.
```

Với SDM630:

```python
# Đọc Total system power tại protocol registers 30053..30054
# pymodbus address = 30053 - 30001 = 52
result = client.read_input_registers(address=52, count=2, slave=slave_id)
total_power_w = decode_float32_be(result.registers)
```

---

## 13. Kết luận

File này định nghĩa mapping dữ liệu cốt lõi cho hệ thống Web HMI/SCADA điện mặt trời gồm:

```text
4 inverter SMA
1 power meter SDM630
1 weather station PVmet75
```

Các điểm quan trọng nhất:

```text
P_total = SDM_P_Total + INV4_Pac
E_total = SDM_E_Total + INV4_Energy
```

Không cộng thêm `INV1`, `INV2`, `INV3` vào `SDM_P_Total` hoặc `SDM_E_Total` nếu SDM630 đã đo 3 inverter đầu tiên.

File này nên được dùng cùng với:

```text
01_hmi_design.md
03_system_architecture.md
device_config.yaml
CLAUDE.md hoặc AGENTS.md
```

để AI coding agent triển khai backend polling, realtime API, alarm system, database write path và frontend HMI một cách nhất quán.
