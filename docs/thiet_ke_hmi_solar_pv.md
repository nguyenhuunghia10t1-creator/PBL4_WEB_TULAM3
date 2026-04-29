# Thiết kế HMI giám sát hệ thống điện mặt trời

## 1. Mục tiêu thiết kế

Màn hình HMI được thiết kế theo hướng **giám sát tổng quan công nghiệp**, giúp người vận hành theo dõi nhanh toàn bộ quá trình phát điện của hệ thống năng lượng mặt trời.

Hệ thống gồm:

- 4 inverter.
- 1 công tơ đo điện SDM630.
- 1 trạm đo môi trường PVmet75.

Mục tiêu chính của màn hình HMI là thể hiện rõ quy trình công nghệ:

```text
Tấm pin PV → Nguồn DC → Inverter → Nguồn AC → Đo lường AC → Tổng công suất hệ thống
```

Màn hình chính chỉ hiển thị các thông số quan trọng nhất để người vận hành dễ quan sát. Các thông số chi tiết sẽ được mở ra khi người dùng nhấn vào từng thiết bị.

---

## 2. Nguyên tắc thiết kế HMI

Thiết kế HMI cần tuân theo các nguyên tắc sau:

1. **Trực quan hóa quy trình công nghệ**  
   Người vận hành phải nhìn thấy rõ năng lượng đi từ tấm pin PV, qua inverter, sau đó chuyển thành điện AC và được tổng hợp thành công suất phát của toàn hệ thống.

2. **Một màn hình tổng quan, nhiều màn hình chi tiết**  
   Màn hình chính dùng để giám sát nhanh. Khi cần xem dữ liệu chuyên sâu, người vận hành có thể nhấn vào inverter, SDM630 hoặc PVmet75 để mở màn hình chi tiết.

3. **Không hiển thị quá nhiều số liệu trên màn hình chính**  
   Màn hình chính chỉ nên hiển thị các thông số quan trọng như công suất, điện năng lũy kế, trạng thái thiết bị, cảnh báo và các giá trị môi trường chính.

4. **Phân biệt rõ dữ liệu đo trực tiếp và dữ liệu tính toán**  
   Các giá trị đọc từ thiết bị và các giá trị được tính toán trên HMI phải được định nghĩa rõ để tránh sai lệch hoặc đếm trùng dữ liệu.

5. **Cảnh báo phải có phân cấp**  
   HMI cần phân biệt trạng thái bình thường, cảnh báo và lỗi nghiêm trọng để người vận hành dễ xử lý.

---

## 3. Cấu trúc tổng thể màn hình HMI

Màn hình chính được chia thành 5 vùng chức năng:

```text
┌──────────────────────────────────────────────────────────────┐
│ VÙNG 1: KPI TỔNG QUAN                                        │
│ P_total | E_total | Trạng thái hệ thống | Cảnh báo hiện hành │
├──────────────────────────────────────────────────────────────┤
│ VÙNG 2: SƠ ĐỒ CÔNG NGHỆ CHÍNH                                │
│ PV Array → DC → INV1 → AC ┐                                  │
│ PV Array → DC → INV2 → AC ├→ SDM630 → Tổng công suất          │
│ PV Array → DC → INV3 → AC ┘                                  │
│ PV Array → DC → INV4 → AC ─────────→ Tổng công suất           │
├──────────────────────────────────────────────────────────────┤
│ VÙNG 3: THẺ TRẠNG THÁI 4 INVERTER                             │
│ INV1 | INV2 | INV3 | INV4                                    │
├──────────────────────────────────────────────────────────────┤
│ VÙNG 4: THÔNG SỐ SDM630                                       │
│ U_L1/U_L2/U_L3 | I_L1/I_L2/I_L3 | P_L1/P_L2/P_L3              │
├──────────────────────────────────────────────────────────────┤
│ VÙNG 5: THÔNG SỐ PVmet75                                      │
│ Irradiance | Ambient Temperature | Module Temperature         │
└──────────────────────────────────────────────────────────────┘
```

---

## 4. Màn hình tổng quan HMI

### 4.1. Khu vực KPI tổng quan

Khu vực KPI tổng quan nằm ở phía trên cùng của màn hình, dùng để hiển thị trạng thái chung của toàn hệ thống.

Các thông số cần hiển thị:

| Thông số | Đơn vị | Ý nghĩa |
|---|---:|---|
| Tổng công suất phát hiện tại | kW | Tổng công suất AC đang phát của toàn hệ thống |
| Tổng điện năng phát ra lũy kế | kWh | Tổng sản lượng điện từ khi hệ thống được lắp đặt |
| Trạng thái hệ thống | Normal / Warning / Fault / Offline | Cho biết trạng thái vận hành tổng quát |
| Cảnh báo hiện hành | Text / icon | Hiển thị cảnh báo hoặc lỗi đang tồn tại |

Lưu ý về thuật ngữ:

- Nên dùng **“Tổng điện năng phát ra lũy kế”** hoặc **“Sản lượng điện lũy kế”**.
- Không nên dùng **“Tổng số điện tiêu thụ”**, vì hệ thống đang giám sát điện năng do inverter phát ra, không phải điện năng tải tiêu thụ.

Khi người vận hành nhấn vào ô **Tổng điện năng phát ra lũy kế**, HMI sẽ mở đồ thị sản lượng điện theo thời gian.

Đồ thị cần hỗ trợ:

- Xem theo giờ.
- Xem theo ngày.
- Xem theo tháng.
- Chuyển đổi giữa dạng cột và dạng đường.

```text
E_total chart:
- Hourly kWh
- Daily kWh
- Monthly kWh
- Bar chart / Line chart
```

---

## 5. Sơ đồ công nghệ chính

Phần trung tâm của HMI là sơ đồ công nghệ chính, chiếm nhiều không gian nhất trên màn hình.

Sơ đồ cần thể hiện rõ từng nhánh inverter:

```text
Tấm pin PV → Thông số DC → Inverter → Thông số AC → Đo lường / Tổng hợp công suất
```

Cấu trúc đề xuất:

```text
PV Array 1 → Udc1, Idc1 → Inverter 1 → Uac1, Iac1, Pac1, f1 ┐
PV Array 2 → Udc2, Idc2 → Inverter 2 → Uac2, Iac2, Pac2, f2 ├→ SDM630 → P_SDM630
PV Array 3 → Udc3, Idc3 → Inverter 3 → Uac3, Iac3, Pac3, f3 ┘

PV Array 4 → Udc4, Idc4 → Inverter 4 → Uac4, Iac4, Pac4, f4 ─→ P_inverter4

P_total = P_SDM630 + P_inverter4
```

Trong đó:

- Inverter 1, 2, 3 được đo AC qua SDM630.
- Inverter 4 không đi qua SDM630 nên công suất AC lấy trực tiếp từ inverter 4.
- Tổng công suất hệ thống được tính từ công suất đo qua SDM630 cộng với công suất inverter 4.

---

## 6. Logic tính toán công suất và điện năng

### 6.1. Tổng công suất phát hiện tại

Do SDM630 chỉ đo 3 inverter đầu tiên, còn inverter 4 không đi qua SDM630, công thức tính tổng công suất nên dùng là:

```text
P_total = P_SDM630 + P_inverter4
```

Trong đó:

```text
P_SDM630 = P_L1 + P_L2 + P_L3
```

Nếu sơ đồ đấu nối quy ước mỗi pha tương ứng với một inverter:

```text
P_L1 = Công suất AC của Inverter 1
P_L2 = Công suất AC của Inverter 2
P_L3 = Công suất AC của Inverter 3
```

Khi đó:

```text
P_total = P_L1 + P_L2 + P_L3 + P_inverter4
```

### 6.2. Tổng điện năng phát ra lũy kế

Tổng điện năng phát ra lũy kế có thể tính theo một trong hai cách.

#### Phương án khuyến nghị

```text
E_total = E_SDM630 + E_inverter4
```

Trong đó:

```text
E_SDM630 = Điện năng của 3 inverter đi qua SDM630
E_inverter4 = Điện năng lũy kế đọc trực tiếp từ inverter 4
```

#### Phương án thay thế

Nếu muốn lấy toàn bộ dữ liệu từ inverter, có thể dùng:

```text
E_total = E_inverter1 + E_inverter2 + E_inverter3 + E_inverter4
```

### 6.3. Lưu ý quan trọng để tránh sai logic

Không được vừa lấy điện năng/công suất từ SDM630, vừa cộng thêm dữ liệu từ inverter 1, 2, 3 lần nữa.

Sai logic:

```text
P_total = P_SDM630 + P_inverter1 + P_inverter2 + P_inverter3 + P_inverter4
```

Lý do sai:

```text
P_SDM630 đã bao gồm công suất của inverter 1, inverter 2 và inverter 3.
Nếu cộng thêm P_inverter1, P_inverter2, P_inverter3 thì dữ liệu bị đếm trùng.
```

Logic đúng:

```text
P_total = P_SDM630 + P_inverter4
```

hoặc:

```text
P_total = P_inverter1 + P_inverter2 + P_inverter3 + P_inverter4
```

Chỉ chọn một trong hai cách, không trộn lẫn hai cách tính.

---

## 7. Khu vực hiển thị 4 inverter

### 7.1. Thông số inverter trên màn hình chính

Mỗi inverter nên được hiển thị dưới dạng một thẻ trạng thái nhỏ.

Thông số đề xuất cho mỗi thẻ inverter:

| Thông số | Đơn vị | Ý nghĩa |
|---|---:|---|
| Tên inverter | INV1 / INV2 / INV3 / INV4 | Định danh thiết bị |
| Trạng thái | Running / Standby / Fault / Offline | Trạng thái vận hành |
| Công suất AC | kW | Công suất phát hiện tại |
| Điện áp DC | VDC | Điện áp đầu vào từ PV |
| Dòng điện DC | A | Dòng điện đầu vào từ PV |
| Điện áp AC | VAC | Điện áp đầu ra AC |
| Tần số AC | Hz | Tần số đầu ra AC |
| Cảnh báo | Icon / màu | Cho biết inverter có cảnh báo hay không |

### 7.2. Không nên đưa quá nhiều thông số lên màn hình chính

Các thông số như dòng AC chi tiết, mã lỗi, nhiệt độ inverter, điện năng ngày, điện năng tháng, biểu đồ công suất nên đưa vào màn hình chi tiết.

Màn hình chính chỉ cần cho người vận hành biết:

```text
Inverter có chạy không?
Đang phát bao nhiêu kW?
DC đầu vào có không?
AC đầu ra có bình thường không?
Có cảnh báo/lỗi không?
```

### 7.3. Màn hình chi tiết inverter

Khi nhấn vào từng inverter, HMI sẽ mở màn hình chi tiết của inverter đó.

Thông số cần hiển thị:

#### Nhóm DC đầu vào

| Thông số | Đơn vị |
|---|---:|
| Điện áp DC | VDC |
| Dòng điện DC | A |
| Công suất DC nếu có | kW |

#### Nhóm AC đầu ra

| Thông số | Đơn vị |
|---|---:|
| Điện áp AC | VAC |
| Dòng điện AC | A |
| Công suất AC | kW |
| Tần số AC | Hz |
| Điện năng phát | kWh |

#### Nhóm trạng thái

| Thông số | Ý nghĩa |
|---|---|
| Trạng thái inverter | Running / Standby / Fault / Offline |
| Mã lỗi | Hiển thị nếu inverter có lỗi |
| Cảnh báo | Hiển thị cảnh báo vận hành |
| Thời điểm cập nhật dữ liệu | Giúp kiểm tra dữ liệu có còn mới hay không |

#### Nhóm biểu đồ

Đồ thị công suất inverter theo thời gian:

- Theo giờ.
- Theo ngày.
- Theo tháng.
- Dạng cột.
- Dạng đường.

---

## 8. Khu vực hiển thị SDM630

SDM630 được dùng để đo các thông số AC của 3 nhánh inverter đầu tiên.

### 8.1. Thông số SDM630 trên màn hình chính

| Thông số | Đơn vị | Ý nghĩa |
|---|---:|---|
| Điện áp pha L1 | V | Điện áp AC nhánh/pha 1 |
| Điện áp pha L2 | V | Điện áp AC nhánh/pha 2 |
| Điện áp pha L3 | V | Điện áp AC nhánh/pha 3 |
| Dòng điện pha L1 | A | Dòng AC nhánh/pha 1 |
| Dòng điện pha L2 | A | Dòng AC nhánh/pha 2 |
| Dòng điện pha L3 | A | Dòng AC nhánh/pha 3 |
| Công suất pha L1 | kW | Công suất AC inverter/nhánh 1 |
| Công suất pha L2 | kW | Công suất AC inverter/nhánh 2 |
| Công suất pha L3 | kW | Công suất AC inverter/nhánh 3 |
| Tổng công suất SDM630 | kW | Tổng công suất của 3 nhánh đo qua SDM630 |

### 8.2. Cách diễn đạt trên HMI

Nếu sơ đồ đấu nối thực tế đảm bảo mỗi inverter đi qua một pha/nhánh đo riêng, có thể hiển thị:

```text
SDM630 đo 3 nhánh AC:
- L1 / Nhánh 1: Inverter 1
- L2 / Nhánh 2: Inverter 2
- L3 / Nhánh 3: Inverter 3
```

Nếu không chắc chắn mỗi pha tương ứng với một inverter, nên hiển thị trung tính hơn:

```text
SDM630 đo 3 pha AC:
- Pha L1
- Pha L2
- Pha L3
```

### 8.3. Màn hình chi tiết SDM630

Khi nhấn vào SDM630, HMI sẽ mở màn hình chi tiết công tơ.

Thông số nên hiển thị:

| Nhóm | Thông số |
|---|---|
| Điện áp | U_L1, U_L2, U_L3 |
| Dòng điện | I_L1, I_L2, I_L3 |
| Công suất tác dụng | P_L1, P_L2, P_L3, P_total |
| Công suất phản kháng | Q_L1, Q_L2, Q_L3, Q_total |
| Công suất biểu kiến | S_L1, S_L2, S_L3, S_total |
| Tần số | Frequency |
| Hệ số công suất | Power Factor |
| Điện năng | kWh import, kWh export, kWh total |
| Chất lượng điện nếu dùng | THD voltage, THD current |
| Truyền thông | Online / Offline, thời điểm cập nhật cuối |

---

## 9. Khu vực hiển thị PVmet75

PVmet75 được dùng để giám sát các điều kiện môi trường ảnh hưởng trực tiếp đến hiệu suất phát điện của hệ thống PV.

### 9.1. Thông số PVmet75 trên màn hình chính

| Thông số | Đơn vị | Ý nghĩa |
|---|---:|---|
| Irradiance | W/m² | Cường độ bức xạ mặt trời |
| Ambient Temperature | °C | Nhiệt độ môi trường |
| Module Temperature | °C | Nhiệt độ tấm pin PV |

### 9.2. Màn hình chi tiết PVmet75

Khi nhấn vào PVmet75, HMI mở màn hình chi tiết môi trường.

Thông số và chức năng nên có:

- Cường độ bức xạ mặt trời theo thời gian.
- Nhiệt độ môi trường theo thời gian.
- Nhiệt độ tấm pin theo thời gian.
- Trạng thái truyền thông PVmet75.
- Thời điểm cập nhật dữ liệu cuối.

### 9.3. Tối ưu thêm: đánh giá công suất theo bức xạ

Có thể bổ sung cảnh báo hiệu suất tương đối.

Ví dụ:

```text
Nếu Irradiance > 600 W/m²
và P_total thấp hơn ngưỡng kỳ vọng
→ Cảnh báo: Công suất phát thấp so với bức xạ hiện tại
```

Mục đích:

- Giúp phát hiện inverter hoạt động kém.
- Giúp phát hiện tấm pin bị bẩn, che bóng hoặc lỗi chuỗi PV.
- Giúp đánh giá quan hệ giữa điều kiện môi trường và công suất phát.

---

## 10. Cảnh báo và trạng thái hệ thống

### 10.1. Cảnh báo điện áp và tần số

HMI cần cảnh báo khi thông số AC vượt ngưỡng đặt trước.

Ngưỡng đề xuất:

| Thông số | Ngưỡng cảnh báo |
|---|---|
| Tần số | 50 Hz ± 1% |
| Điện áp AC | 220 V ± 5% |

Tương đương:

```text
Tần số cảnh báo:
- Thấp hơn 49.5 Hz
- Cao hơn 50.5 Hz

Điện áp cảnh báo:
- Thấp hơn 209 V
- Cao hơn 231 V
```

Lưu ý:

Các ngưỡng trên nên được dùng làm cảnh báo vận hành/chất lượng điện, không nên mặc định xem là lỗi nghiêm trọng. Lỗi nghiêm trọng nên dựa vào mã lỗi inverter, mất truyền thông, mất pha, quá áp DC, quá dòng hoặc các trạng thái bảo vệ thiết bị.

### 10.2. Phân cấp cảnh báo

HMI nên chia cảnh báo thành 3 mức.

#### Normal

Màu đề xuất: xanh.

Điều kiện:

```text
Thiết bị online
Không có lỗi inverter
Điện áp và tần số trong ngưỡng cho phép
Công suất phát phù hợp với điều kiện bức xạ
```

#### Warning

Màu đề xuất: vàng/cam.

Điều kiện:

```text
Điện áp AC vượt 220 V ± 5%
Tần số vượt 50 Hz ± 1%
Irradiance cao nhưng công suất phát thấp bất thường
Nhiệt độ tấm pin cao
Mất dữ liệu trong thời gian ngắn
```

#### Fault / Critical

Màu đề xuất: đỏ.

Điều kiện:

```text
Mất truyền thông inverter, SDM630 hoặc PVmet75
Inverter báo lỗi
Không có công suất khi bức xạ đủ cao
Quá áp DC
Quá dòng DC/AC
Mất pha
Nhiệt độ inverter quá cao
Thiết bị offline kéo dài
```

### 10.3. Cấu trúc hiển thị cảnh báo

HMI nên có:

- Thanh cảnh báo hiện hành ở màn hình chính.
- Danh sách cảnh báo/lỗi.
- Thời gian phát sinh cảnh báo.
- Tên thiết bị phát sinh cảnh báo.
- Trạng thái đã xác nhận hoặc chưa xác nhận.
- Mức độ cảnh báo: Warning / Fault / Critical.

Ví dụ:

| Thời gian | Thiết bị | Nội dung cảnh báo | Mức |
|---|---|---|---|
| 10:25:13 | INV2 | Điện áp AC cao hơn 231 V | Warning |
| 10:27:45 | SDM630 | Mất truyền thông | Fault |
| 10:31:02 | PVmet75 | Không có dữ liệu Irradiance | Warning |

---

## 11. Quy tắc màu sắc và hiển thị

### 11.1. Màu trạng thái thiết bị

| Trạng thái | Màu đề xuất | Ý nghĩa |
|---|---|---|
| Normal / Running | Xanh | Thiết bị hoạt động bình thường |
| Standby | Xám hoặc xanh nhạt | Thiết bị sẵn sàng nhưng chưa phát |
| Warning | Vàng/cam | Có bất thường cần theo dõi |
| Fault | Đỏ | Có lỗi cần xử lý |
| Offline | Xám đậm | Mất truyền thông hoặc không có dữ liệu |

### 11.2. Quy tắc hiển thị dữ liệu mất truyền thông

Khi thiết bị mất truyền thông:

```text
Không giữ giá trị cũ như dữ liệu hiện tại.
Hiển thị trạng thái Offline.
Giá trị đo nên chuyển sang -- hoặc màu xám.
Hiển thị thời điểm dữ liệu cuối cùng nhận được.
```

Ví dụ:

```text
INV3: Offline
Pac: -- kW
Last update: 10:21:35
```

---

## 12. Tương tác người dùng

### 12.1. Click vào tổng điện năng phát ra

Khi nhấn vào ô tổng điện năng phát ra lũy kế:

HMI mở cửa sổ biểu đồ điện năng.

Chức năng cần có:

- Chọn khoảng thời gian: giờ / ngày / tháng.
- Chọn kiểu biểu đồ: bar chart / line chart.
- Hiển thị tổng điện năng trong khoảng thời gian được chọn.
- Có thể lọc theo toàn hệ thống hoặc từng inverter nếu cần.

### 12.2. Click vào từng inverter

Khi nhấn vào một inverter:

HMI mở màn hình chi tiết inverter.

Nội dung:

- Thông số DC.
- Thông số AC.
- Trạng thái inverter.
- Cảnh báo/lỗi.
- Biểu đồ công suất.
- Biểu đồ điện năng.

### 12.3. Click vào SDM630

Khi nhấn vào SDM630:

HMI mở màn hình chi tiết công tơ đo điện.

Nội dung:

- Điện áp từng pha.
- Dòng điện từng pha.
- Công suất từng pha.
- Tổng công suất.
- Tần số.
- Hệ số công suất.
- Điện năng kWh.
- Trạng thái truyền thông.

### 12.4. Click vào PVmet75

Khi nhấn vào PVmet75:

HMI mở màn hình chi tiết điều kiện môi trường.

Nội dung:

- Cường độ bức xạ mặt trời.
- Nhiệt độ môi trường.
- Nhiệt độ tấm pin.
- Biểu đồ theo thời gian.
- Trạng thái truyền thông.

---

## 13. Những điểm cần lưu ý trong thiết kế

### 13.1. Không dùng sai thuật ngữ điện năng

Không nên ghi:

```text
Tổng số điện tiêu thụ
```

Nên ghi:

```text
Tổng điện năng phát ra lũy kế
```

hoặc:

```text
Sản lượng điện lũy kế
```

### 13.2. Không đếm trùng công suất

Nếu SDM630 đã đo 3 inverter đầu tiên, thì tổng công suất không được cộng thêm công suất trực tiếp của inverter 1, 2 và 3 lần nữa.

Đúng:

```text
P_total = P_SDM630 + P_inverter4
```

Sai:

```text
P_total = P_SDM630 + P_inverter1 + P_inverter2 + P_inverter3 + P_inverter4
```

### 13.3. Cần xác nhận logic đấu nối SDM630

Cần kiểm tra thực tế SDM630 đang đo theo kiểu nào:

```text
Trường hợp 1:
L1 = Inverter 1
L2 = Inverter 2
L3 = Inverter 3
```

Nếu đúng, có thể hiển thị công suất từng inverter qua từng pha SDM630.

Nếu không đúng, chỉ nên ghi:

```text
SDM630 đo công suất 3 pha / 3 nhánh AC
```

Không nên khẳng định mỗi pha là một inverter nếu sơ đồ đấu nối thực tế không đảm bảo điều đó.

### 13.4. Không làm màn hình chính quá rối

Màn hình chính nên ưu tiên:

```text
Tổng công suất
Tổng điện năng
Trạng thái thiết bị
Công suất từng inverter
Thông số môi trường chính
Cảnh báo hiện hành
```

Các thông số chuyên sâu nên đưa vào màn hình chi tiết.

### 13.5. Cảnh báo cần phân cấp

Không nên báo đỏ ngay khi điện áp hoặc tần số chỉ vừa vượt ngưỡng cảnh báo.

Nên chia:

```text
Normal → Warning → Fault/Critical
```

---

## 14. Cấu hình dữ liệu đề xuất cho màn hình chính

### 14.1. KPI tổng quan

| Tag | Tên hiển thị | Đơn vị | Nguồn dữ liệu |
|---|---|---:|---|
| P_total | Tổng công suất phát | kW | Tính toán |
| E_total | Sản lượng điện lũy kế | kWh | Tính toán |
| System_Status | Trạng thái hệ thống | - | Tính toán từ trạng thái thiết bị |
| Active_Alarm | Cảnh báo hiện hành | - | Alarm system |

### 14.2. Inverter

| Tag | Tên hiển thị | Đơn vị |
|---|---|---:|
| INVx_Status | Trạng thái inverter | - |
| INVx_Udc | Điện áp DC | V |
| INVx_Idc | Dòng điện DC | A |
| INVx_Uac | Điện áp AC | V |
| INVx_Iac | Dòng điện AC | A |
| INVx_Pac | Công suất AC | kW |
| INVx_Freq | Tần số AC | Hz |
| INVx_Energy | Điện năng phát | kWh |
| INVx_Alarm | Cảnh báo inverter | - |

### 14.3. SDM630

| Tag | Tên hiển thị | Đơn vị |
|---|---|---:|
| SDM_U_L1 | Điện áp L1 | V |
| SDM_U_L2 | Điện áp L2 | V |
| SDM_U_L3 | Điện áp L3 | V |
| SDM_I_L1 | Dòng L1 | A |
| SDM_I_L2 | Dòng L2 | A |
| SDM_I_L3 | Dòng L3 | A |
| SDM_P_L1 | Công suất L1 | kW |
| SDM_P_L2 | Công suất L2 | kW |
| SDM_P_L3 | Công suất L3 | kW |
| SDM_P_Total | Tổng công suất SDM630 | kW |
| SDM_E_Total | Điện năng SDM630 | kWh |
| SDM_Freq | Tần số | Hz |
| SDM_PF | Hệ số công suất | - |

### 14.4. PVmet75

| Tag | Tên hiển thị | Đơn vị |
|---|---|---:|
| PVmet_Irradiance | Cường độ bức xạ mặt trời | W/m² |
| PVmet_Ambient_Temp | Nhiệt độ môi trường | °C |
| PVmet_Module_Temp | Nhiệt độ tấm pin | °C |
| PVmet_Status | Trạng thái PVmet75 | - |

---

## 15. Kết luận thiết kế

Màn hình HMI được thiết kế theo hướng trực quan, rõ quy trình và phù hợp với hệ thống điện mặt trời gồm 4 inverter, 1 SDM630 và 1 PVmet75.

Màn hình chính tập trung vào các thông số quan trọng:

```text
Tổng công suất phát
Tổng điện năng phát ra lũy kế
Trạng thái 4 inverter
Thông số AC từ SDM630
Thông số môi trường từ PVmet75
Cảnh báo vận hành
```

Logic quan trọng nhất của hệ thống là:

```text
P_total = P_SDM630 + P_inverter4
```

vì SDM630 chỉ đo 3 inverter đầu tiên, còn inverter 4 được lấy dữ liệu trực tiếp từ inverter.

Thiết kế này giúp người vận hành:

- Theo dõi nhanh toàn bộ hệ thống trên một màn hình.
- Hiểu rõ dòng năng lượng từ PV đến AC.
- Phát hiện nhanh inverter lỗi hoặc mất truyền thông.
- So sánh công suất phát với điều kiện bức xạ và nhiệt độ.
- Xem chi tiết từng thiết bị khi cần mà không làm rối màn hình tổng quan.

---

## 16. Tóm tắt cấu trúc màn hình đề xuất

```text
MÀN HÌNH CHÍNH
├── KPI tổng quan
│   ├── Tổng công suất phát hiện tại
│   ├── Tổng điện năng phát ra lũy kế
│   ├── Trạng thái hệ thống
│   └── Cảnh báo hiện hành
│
├── Sơ đồ công nghệ
│   ├── PV Array 1 → DC → INV1 → AC → SDM630
│   ├── PV Array 2 → DC → INV2 → AC → SDM630
│   ├── PV Array 3 → DC → INV3 → AC → SDM630
│   └── PV Array 4 → DC → INV4 → AC → Tổng công suất
│
├── 4 thẻ inverter
│   ├── INV1
│   ├── INV2
│   ├── INV3
│   └── INV4
│
├── Khu vực SDM630
│   ├── U_L1, U_L2, U_L3
│   ├── I_L1, I_L2, I_L3
│   └── P_L1, P_L2, P_L3
│
└── Khu vực PVmet75
    ├── Irradiance
    ├── Ambient Temperature
    └── Module Temperature
```
