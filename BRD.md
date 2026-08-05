# FileFlow — Business Requirements Document

**Version:** 1.0  
**Date:** 2026-08-05  
**Status:** Business Requirements  

---

## 1. Bối Cảnh Nghiệp Vụ

### 1.1 Giới Thiệu

FileFlow là hệ thống tự động hóa quy trình giải quyết khiếu nại (dispute resolution) cho thương mại điện tử. Hệ thống xử lý các yêu cầu khiếu nại từ khách hàng, đối chiếu với dữ liệu giao dịch thực tế, và đưa ra quyết định xử lý phù hợp với chính sách của nền tảng.

### 1.2 Sản Phẩm

Nền tảng thương mại điện tử Brazilian E-Commerce Public Dataset by Olist — một trong những dataset thương mại điện tử lớn nhất Brazil, chứa thông tin về đơn hàng, thanh toán, vận chuyển, người bán và khách hàng.

### 1.3 Vấn Đề Thực Tế

Trong thực tế, các khiếu nại thương mại điện tử thường phức tạp và đòi hỏi nhân viên chăm sóc khách hàng phải:

- Kiểm tra trạng thái đơn hàng
- Xác minh thời hạn giao hàng
- Đối chiếu thời điểm vận chuyển thực tế
- Kiểm tra các sản phẩm trong đơn
- Đối soát toàn bộ giao dịch thanh toán

Một phàn nàn "giao hàng trễ" có thể do nhiều nguyên nhân khác nhau — và trách nhiệm có thể thuộc về người bán, đơn vị vận chuyển, hoặc có thể khiếu nại không có cơ sở. Việc phân tích thủ công tốn thời gian và dễ sai sót.

---

## 2. Mô Tả Dữ Liệu

### 2.1 Các Nguồn Dữ Liệu

Hệ thống sử dụng 4 nguồn dữ liệu chính:

| Nguồn Dữ Liệu | Mô Tả | Khóa Join |
|---------------|--------|------------|
| **Orders** | Thông tin đơn hàng: trạng thái, ngày mua, ngày giao dự kiến, ngày giao thực tế | `order_id` |
| **Order Items** | Chi tiết sản phẩm: giá, phí vận chuyển, ngày giới hạn giao, người bán | `order_id` |
| **Payments** | Thông tin thanh toán: loại, số tiền, số lần trả góp, thứ tự thanh toán | `order_id` |
| **Sellers** | Thông tin người bán: mã, thành phố, bang | `seller_id` |

### 2.2 Một Số Lưu Ý Quan Trọng

- **Một đơn hàng** có thể có **nhiều item** từ **nhiều người bán** khác nhau
- **Một đơn hàng** có thể có **nhiều payment rows** (thanh toán chia nhỏ)
- `payment_value` là số tiền của từng payment row, không phải giá trị từng installment
- Olist **không có** refund ledger, transaction ID, hay tracking checkpoint theo item

### 2.3 Các Trường Thời Gian

| Trường | Ý Nghĩa |
|--------|---------|
| `order_purchase_timestamp` | Thời điểm khách đặt hàng |
| `order_delivered_carrier_date` | Thời điểm đơn vị vận chuyển nhận hàng |
| `order_delivered_customer_date` | Thời điểm khách nhận được hàng |
| `order_estimated_delivery_date` | Thời gian giao hàng dự kiến (cam kết) |
| `shipping_limit_date` | Thời hạn người bán phải bàn giao cho đơn vị vận chuyển |

---

## 3. Yêu Cầu Đầu Vào

### 3.1 Định Dạng Input

Mỗi yêu cầu khiếu nại được lưu trong một file JSON riêng với tên `EC_XXX.json` (001 đến 050):

```json
{
  "case_id": "EC_001",
  "opened_at": "2018-10-18T00:00:00-03:00",
  "customer_request": {
    "language": "vi",
    "message": "Tôi cho rằng đơn hàng được giao trễ. Hãy kiểm tra nguyên nhân và quyền lợi phù hợp.",
    "claimed_order_id": "<mã đơn hàng từ Olist>"
  },
  "policy_version": "EC_POLICY_V1"
}
```

### 3.2 Các Trường Bắt Buộc

| Trường | Mô Tả | Bắt Buộc |
|--------|--------|----------|
| `case_id` | Mã khiếu nại duy nhất | Có |
| `opened_at` | Thời điểm mở khiếu nại | Có |
| `customer_request.language` | Ngôn ngữ của khách hàng | Có |
| `customer_request.message` | Nội dung khiếu nại | Có |
| `customer_request.claimed_order_id` | Mã đơn hàng được claim | Có |
| `policy_version` | Phiên bản chính sách áp dụng | Có |

---

## 4. Chính Sách Xử Lý (EC_POLICY_V1)

### 4.1 Tổng Quan

Hệ thống áp dụng 6 loại khiếu nại chính, được xử lý theo thứ tự ưu tiên từ trên xuống dưới. Quy tắc đầu tiên phù hợp sẽ được áp dụng.

### 4.2 Chi Tiết Từng Loại Khiếu Nại

#### A. Đơn Hàng Bị Hủy Sau Thanh Toán (canceled_order_paid)

| Thuộc tính | Giá trị |
|-----------|---------|
| **Điều kiện** | `order_status = "canceled"` VÀ tổng payment > 0 |
| **Bên chịu trách nhiệm** | Nền tảng (OLIST_PLATFORM) |
| **Số tiền hoàn** | Toàn bộ số tiền thanh toán |
| **Hành động** | issue_full_refund |

**Giải thích:** Khách đã thanh toán nhưng đơn hàng bị hủy → hoàn tiền 100%.

---

#### B. Đơn Hàng Không Có Hàng Sau Thanh Toán (unavailable_order_paid)

| Thuộc tính | Giá trị |
|-----------|---------|
| **Điều kiện** | `order_status = "unavailable"` VÀ tổng payment > 0 |
| **Bên chịu trách nhiệm** | Nền tảng (OLIST_PLATFORM) |
| **Số tiền hoàn** | Toàn bộ số tiền thanh toán |
| **Hành động** | issue_full_refund |

**Giải thích:** Hàng không có sẵn sau khi khách thanh toán → hoàn tiền 100%.

---

#### C. Giao Trễ Do Người Bán (late_delivery_seller)

| Thuộc tính | Giá trị |
|-----------|---------|
| **Điều kiện** | Giao sau ngày dự kiến VÀ đơn vị vận chuyển nhận hàng sau `shipping_limit_date` |
| **Bên chịu trách nhiệm** | Người bán (seller_id vi phạm) |
| **Số tiền hoàn** | Phí vận chuyển (freight) |
| **Hành động** | refund_freight |

**Giải thích:** 
- Giao trễ có thể do người bán bàn giao hàng cho đơn vị vận chuyển muộn hơn thời hạn cho phép
- Nếu đơn hàng có nhiều item từ nhiều người bán → chỉ người bán nào có `shipping_limit_date` bị vi phạm mới chịu trách nhiệm

---

#### D. Giao Trễ Do Đơn Vị Vận Chuyển (late_delivery_logistics)

| Thuộc tính | Giá trị |
|-----------|---------|
| **Điều kiện** | Giao sau ngày dự kiến VÀ người bán đã bàn giao đúng hạn |
| **Bên chịu trách nhiệm** | Đơn vị vận chuyển (LOGISTICS_PROVIDER) |
| **Số tiền hoàn** | Phí vận chuyển (freight) |
| **Hành động** | refund_freight |

**Giải thích:** Người bán đã bàn giao đúng hạn nhưng đơn vị vận chuyển giao trễ → trách nhiệm thuộc về đơn vị vận chuyển.

---

#### E. Thanh Toán Chia Nhỏ Hợp Lệ (valid_split_payment)

| Thuộc tính | Giá trị |
|-----------|---------|
| **Điều kiện** | Có từ 2 payment rows trở lên VÀ tổng payment khớp (sai số ≤ 0.10 BRL) |
| **Bên chịu trách nhiệm** | Không có |
| **Số tiền hoàn** | 0 |
| **Hành động** | explain_valid_split_payment |

**Giải thích:** Thanh toán chia nhỏ là cách khách hàng thanh toán, không phải lỗi → chỉ cần giải thích cho khách.

---

#### F. Khiếu Nại Giao Trễ Không Có Cơ Sở (unsupported_late_claim)

| Thuộc tính | Giá trị |
|-----------|---------|
| **Điều kiện** | Giao đúng hạn VÀ thanh toán khớp |
| **Bên chịu trách nhiệm** | Không có |
| **Số tiền hoàn** | 0 |
| **Hành động** | reject_late_refund |

**Giải thích:** Dữ liệu cho thấy đơn được giao đúng hạn → bác khiếu nại.

---

### 4.3 Các Mã Nguyên Nhân Gốc (Root Cause Codes)

| Mã | Mô Tả |
|----|--------|
| `ORDER_CANCELED_AFTER_PAYMENT` | Đơn bị hủy sau khi thanh toán |
| `ORDER_UNAVAILABLE_AFTER_PAYMENT` | Đơn không có hàng sau thanh toán |
| `SELLER_HANDOFF_AFTER_LIMIT` | Người bán bàn giao muộn hơn giới hạn |
| `CARRIER_DELIVERED_AFTER_ESTIMATE` | Đơn vị vận chuyển giao muộn hơn dự kiến |
| `MULTIPLE_PAYMENTS_RECONCILED` | Thanh toán chia nhỏ đã đối soát |
| `DELIVERY_WITHIN_ESTIMATE` | Giao hàng trong thời gian dự kiến |

---

## 5. Yêu Cầu Đầu Ra

### 5.1 Định Dạng Output

Mỗi yêu cầu đầu vào tạo ra một file output tương ứng trong thư mục `output/`:

```json
{
  "case_id": "EC_001",
  "assessment": {
    "primary_issue": "late_delivery_seller",
    "case_status": "action_required",
    "confidence": 0.92
  },
  "affected_entities": {
    "order_ids": ["<order_id>"],
    "item_ids": ["<order_id>:1"],
    "seller_ids": ["<seller_id>"],
    "payment_ids": ["<order_id>:1"]
  },
  "root_cause_analysis": {
    "ranked_causes": [
      { "cause_code": "SELLER_HANDOFF_AFTER_LIMIT", "rank": 1 }
    ],
    "responsible_parties": [
      { "party_type": "seller", "party_id": "<seller_id>" }
    ]
  },
  "evidence_ids": [
    "order:<order_id>",
    "item:<order_id>:1",
    "payment:<order_id>:1",
    "seller:<seller_id>",
    "policy:SELLER_HANDOFF_AFTER_LIMIT"
  ],
  "financial_resolution": {
    "currency": "BRL",
    "item_total_brl": 100.0,
    "freight_total_brl": 15.0,
    "payment_total_brl": 115.0,
    "recommended_refund_brl": 15.0
  },
  "resolution_actions": ["refund_freight"]
}
```

### 5.2 Chi Tiết Các Trường Output

#### A. Assessment (Đánh Giá)

| Trường | Kiểu | Mô Tả | Giá trị hợp lệ |
|--------|------|--------|-----------------|
| `primary_issue` | string | Loại khiếu nại chính | 1 trong 6 loại đã định nghĩa |
| `case_status` | string | Trạng thái xử lý | "action_required" hoặc "no_action" |
| `confidence` | float | Mức độ tin cậy của quyết định | 0.0 - 1.0 |

#### B. Affected Entities (Các Thực Thể Bị Ảnh Hưởng)

| Trường | Mô Tả | Ví dụ |
|--------|--------|-------|
| `order_ids` | Danh sách mã đơn hàng liên quan | ["abc123"] |
| `item_ids` | Danh sách mã item (định dạng: order_id:order_item_id) | ["abc123:1", "abc123:2"] |
| `seller_ids` | Danh sách mã người bán liên quan | ["seller456"] |
| `payment_ids` | Danh sách mã payment (định dạng: order_id:payment_sequential) | ["abc123:1"] |

**Giới hạn:** Tối đa 5 ID cho mỗi trường.

#### C. Root Cause Analysis (Phân Tích Nguyên Nhân Gốc)

| Trường | Mô Tả |
|--------|--------|
| `ranked_causes` | Danh sách các nguyên nhân, sắp xếp theo mức độ ưu tiên (rank: 1 = cao nhất) |
| `responsible_parties` | Các bên chịu trách nhiệm với loại (party_type) và mã (party_id) |

**Giới hạn:** Tối đa 3 causes và 3 parties.

#### D. Evidence IDs (Danh Sách Bằng Chứng)

Các bằng chứng phải tuân theo định dạng:

| Loại | Định dạng | Ví dụ |
|------|-----------|--------|
| Đơn hàng | `order:<order_id>` | `order:abc123` |
| Item | `item:<order_id>:<order_item_id>` | `item:abc123:1` |
| Thanh toán | `payment:<order_id>:<payment_sequential>` | `payment:abc123:1` |
| Người bán | `seller:<seller_id>` | `seller:seller456` |
| Chính sách | `policy:<root_cause_code>` | `policy:SELLER_HANDOFF_AFTER_LIMIT` |

**Giới hạn:** Tối đa 10 evidence IDs.

#### E. Financial Resolution (Giải Quyết Tài Chính)

| Trường | Mô Tả | Yêu cầu |
|--------|--------|---------|
| `currency` | Đơn vị tiền tệ | Luôn là "BRL" |
| `item_total_brl` | Tổng giá trị sản phẩm | ≥ 0 |
| `freight_total_brl` | Tổng phí vận chuyển | ≥ 0 |
| `payment_total_brl` | Tổng số tiền thanh toán | ≥ 0 |
| `recommended_refund_brl` | Số tiền khuyến nghị hoàn | ≥ 0 |

**Quy tắc tính refund:**
- `canceled_order_paid` hoặc `unavailable_order_paid` → refund = `payment_total_brl`
- `late_delivery_seller` hoặc `late_delivery_logistics` → refund = `freight_total_brl`
- Các trường hợp còn lại → refund = 0

#### F. Resolution Actions (Hành Động Xử Lý)

| Hành động | Mô Tả |
|-----------|--------|
| `issue_full_refund` | Hoàn toàn bộ số tiền thanh toán |
| `refund_freight` | Hoàn phí vận chuyển |
| `explain_valid_split_payment` | Giải thích về thanh toán chia nhỏ hợp lệ |
| `reject_late_refund` | Bác khiếu nại giao trễ |

**Giới hạn:** Tối đa 5 actions.

---

## 6. Quy Tắc Tính Toán

### 6.1 Tổng Thanh Toán (Payment Total)

```
payment_total = SUM(payment_value của tất cả payment rows)
```

### 6.2 Tổng Sản Phẩm (Item Total)

```
item_total = SUM(price của tất cả items)
```

### 6.3 Tổng Phí Vận Chuyển (Freight Total)

```
freight_total = SUM(freight_value của tất cả items)
```

### 6.4 Số Tiền Dự Kiến (Expected Total)

```
expected_total = item_total + freight_total
```

### 6.5 Đối Soát Thanh Toán (Payment Reconciliation)

```
difference = |payment_total - expected_total|
reconciled = (difference <= 0.10 BRL)
```

### 6.6 So Sánh Thời Gian Giao Hàng

```
delivered_after_estimate = (delivered_customer_date > estimated_delivery_date)
```

### 6.7 Vi Phạm Của Người Bán

```
seller_violated = (carrier_handoff_date > shipping_limit_date của item thuộc seller đó)
```

---

## 7. Xử Lý Trường Hợp Đặc Biệt

### 7.1 Đơn Hàng Không Có Items

Nếu đơn không có item row:
- `item_ids` = rỗng
- `seller_ids` = rỗng  
- `item_total_brl` = 0.0
- `freight_total_brl` = 0.0

### 7.2 Thiếu Dữ Liệu Thời Gian

Nếu `order_delivered_customer_date` hoặc `order_estimated_delivery_date` trống:
- Không so sánh được giao trễ → ghi warning
- Tiếp tục xử lý với dữ liệu có sẵn

### 7.3 Người Bán Không Tồn Tại

Nếu `seller_id` trong order_items không tồn tại trong sellers dataset:
- Ghi warning trong output
- Tiếp tục xử lý

---

## 8. Yêu Cầu Chất Lượng

### 8.1 Độ Chính Xác Phân Loại

| Metric | Mục tiêu |
|--------|----------|
| Primary issue chính xác | > 95% |
| Refund amount chính xác | 100% |
| Entity IDs hợp lệ | 100% |
| Evidence IDs hợp lệ | 100% |

### 8.2 Tính Nhất Quán

- Mỗi case phải khớp với đúng 1 policy rule
- Không có trường hợp không khớp rule nào
- Root cause và responsible party phải nhất quán với primary issue

### 8.3 Giới Hạn Kết Quả

| Trường | Giới hạn |
|--------|----------|
| Số lượng order_ids | ≤ 5 |
| Số lượng item_ids | ≤ 5 |
| Số lượng seller_ids | ≤ 5 |
| Số lượng payment_ids | ≤ 5 |
| Số lượng ranked_causes | ≤ 3 |
| Số lượng responsible_parties | ≤ 3 |
| Số lượng evidence_ids | ≤ 10 |
| Số lượng resolution_actions | ≤ 5 |
| Giá trị confidence | 0.0 - 1.0 |

---

## 9. Phụ Lục

### 9.1 Thuật Ngữ

| Thuật ngữ | Định nghĩa |
|-----------|------------|
| **Dispute** | Khiếu nại từ khách hàng |
| **Claim** | Yêu cầu cụ thể trong khiếu nại |
| **Refund** | Số tiền hoàn lại cho khách |
| **Reconciliation** | Đối soát giữa các nguồn dữ liệu |
| **Freight** | Phí vận chuyển |
| **Handoff** | Thời điểm bàn giao hàng từ người bán cho đơn vị vận chuyển |

### 9.2 Ví Dụ Minh Họa

#### Ví dụ 1: Đơn Hủy Sau Thanh Toán

**Input:**
- order_id: "order123"
- order_status: "canceled"
- payment_total: 150.00 BRL

**Output:**
- primary_issue: "canceled_order_paid"
- refund: 150.00 BRL
- action: "issue_full_refund"

---

#### Ví dụ 2: Giao Trễ Do Người Bán

**Input:**
- order_id: "order456"
- delivered_customer_date: "2018-02-15" (thực tế)
- estimated_delivery_date: "2018-02-10" (dự kiến) → đã trễ 5 ngày
- carrier_handoff_date: "2018-02-12"
- shipping_limit_date: "2018-02-08" → người bán giao muộn 4 ngày
- freight: 12.00 BRL

**Output:**
- primary_issue: "late_delivery_seller"
- refund: 12.00 BRL
- action: "refund_freight"
- responsible_party: seller vi phạm

---

#### Ví dụ 3: Khiếu Nại Không Có Cơ Sở

**Input:**
- order_id: "order789"
- delivered_customer_date: "2018-03-01" (thực tế)
- estimated_delivery_date: "2018-03-05" (dự kiến) → giao sớm 4 ngày
- payment reconciled: true

**Output:**
- primary_issue: "unsupported_late_claim"
- refund: 0 BRL
- action: "reject_late_refund"

---

*Document Version: 1.0*  
*Last Updated: 2026-08-05*
