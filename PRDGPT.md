# PRD & Solution Design — Multi-Agent Olist Dispute Resolution

## 1. Mục đích tài liệu

Tài liệu này đặc tả cách giải đúng bài toán xử lý 50 khiếu nại thương mại điện tử trên dữ liệu Olist, sau đó mới thiết kế hệ thống agent bao quanh lời giải đó.

Thứ tự thiết kế được cố ý giữ như sau:

1. Xác định nguồn sự thật và các phép biến đổi dữ liệu.
2. Xây dựng oracle nghiệp vụ xác định.
3. Xác định output đúng và các bất biến cần kiểm chứng.
4. Chia oracle thành các domain có thể giao cho agent.
5. Thiết kế handoff, verification, trace và evaluation.

Việc lựa chọn model và framework cụ thể không thuộc phạm vi tài liệu này. Kiến trúc phải độc lập với model và không được dựa vào khả năng suy đoán của model để tính tiền, so sánh thời gian hoặc tạo evidence ID.

---

## 2. Tóm tắt bài toán

Mỗi file `input/EC_XXX.json` chứa một yêu cầu hỗ trợ và một `claimed_order_id`. Hệ thống phải dùng order ID này để đối chiếu dữ liệu Olist, tìm vấn đề chính, nguyên nhân gốc, bên chịu trách nhiệm, bằng chứng, số tiền hoàn và hành động xử lý.

Đầu ra của mỗi case là một JSON có schema cố định. Điểm được chấm theo sáu nhóm trường:

| Nhóm | Trọng số |
|---|---:|
| Primary issue và confidence | 20% |
| Affected entities | 20% |
| Root cause và responsible parties | 15% |
| Evidence IDs | 15% |
| Financial resolution | 20% |
| Resolution actions | 10% |

Một case vi phạm hard gate nhận 0 điểm. Vì vậy ưu tiên thiết kế là:

1. Không bao giờ tạo output không hợp lệ.
2. Không suy diễn dữ liệu không có trong CSV.
3. Không để một phép tính hoặc kết luận không được kiểm chứng đi vào output.
4. Tái lập được cùng một kết quả từ cùng một input và snapshot dữ liệu.

---

## 3. Phạm vi và ngoài phạm vi

### 3.1. Trong phạm vi

- Đọc đúng 50 input từ `EC_001.json` đến `EC_050.json`.
- Join các bảng Olist bằng khóa được công bố.
- Áp dụng `EC_POLICY_V1` theo đúng thứ tự ưu tiên.
- Sinh entity ID và evidence ID có thể kiểm tra trực tiếp.
- Tính tiền bằng số thập phân và làm tròn hai chữ số.
- Ghi đúng 50 output JSON.
- Ghi trace của lượt chạy mới nhất.
- Kiểm tra toàn batch và đóng gói ZIP chỉ chứa output.

### 3.2. Ngoài phạm vi

- Không suy đoán refund transaction ID vì Olist không có refund ledger.
- Không suy đoán tracking checkpoint theo item.
- Không kết luận giao sai, giao thiếu hoặc hàng hỏng nếu CSV không chứa bằng chứng.
- Không chuyển đổi múi giờ cho timestamp trong CSV.
- Không dùng review text làm nguồn sự thật thay cho order, item, payment và delivery timestamp.
- Không cần customer, product, review hoặc geolocation để giải sáu rule hiện tại.
- Không thực hiện refund thật hoặc thay đổi dữ liệu nguồn.

---

## 4. Nguồn sự thật và mô hình dữ liệu

### 4.1. Bốn bảng cần thiết

| Bảng | Khóa/index cần tạo | Dữ liệu sử dụng |
|---|---|---|
| `olist_orders_dataset.csv` | `order_id` | status và các mốc giao hàng |
| `olist_order_items_dataset.csv` | `order_id`, sau đó sort `order_item_id` | seller, shipping limit, price, freight |
| `olist_order_payments_dataset.csv` | `order_id`, sau đó sort `payment_sequential` | payment rows và payment total |
| `olist_sellers_dataset.csv` | `seller_id` | kiểm tra seller tồn tại |

### 4.2. Quan hệ

```text
Case.claimed_order_id
        │
        ├── orders.order_id                 1 row
        ├── order_items.order_id            0..N rows
        │       └── sellers.seller_id       1 seller row/item
        └── order_payments.order_id         0..N rows
```

### 4.3. Kiểu dữ liệu chuẩn hóa

- Tiền: `Decimal`, không dùng binary floating point trong tính toán.
- Timestamp: parse trực tiếp giá trị CSV thành datetime cùng quy ước.
- ID: giữ nguyên string, không lowercase hoặc normalize.
- `order_item_id` và `payment_sequential`: dùng giá trị trong CSV khi tạo ID.
- Collection: sort xác định trước khi ghi output.

### 4.4. Index và snapshot

Repository được load một lần cho toàn batch và chỉ cho phép đọc. Tối thiểu cần các index:

```text
orders_by_id[order_id] -> order row
items_by_order[order_id] -> sorted item rows
payments_by_order[order_id] -> sorted payment rows
sellers_by_id[seller_id] -> seller row
```

Trace batch cần ghi hash hoặc fingerprint của input set, policy version và các CSV liên quan. Điều này giúp chứng minh kết quả được tạo từ cùng một snapshot.

---

## 5. Kết quả profiling 50 case chính thức

Phân tích trực tiếp `input/` và bốn CSV liên quan cho kết quả:

### 5.1. Phân bố trạng thái và vấn đề

| Nhóm | Số case |
|---|---:|
| Delivered | 34 |
| Canceled | 8 |
| Unavailable | 8 |
| **Tổng** | **50** |

| Primary issue | Số case | Refund rule |
|---|---:|---|
| `late_delivery_seller` | 8 | Tổng freight |
| `late_delivery_logistics` | 8 | Tổng freight |
| `canceled_order_paid` | 8 | Tổng payment |
| `unavailable_order_paid` | 8 | Tổng payment |
| `valid_split_payment` | 9 | 0 |
| `unsupported_late_claim` | 9 | 0 |

Suy ra:

- `action_required`: 32 case.
- `no_action`: 18 case.
- Tổng refund kỳ vọng toàn batch: `3429.64 BRL`.

### 5.2. Phân rã nhóm delivered

Trong 34 đơn delivered:

- 16 đơn giao sau estimated date.
  - 8 do seller handoff sau shipping limit.
  - 8 do logistics, vì carrier nhận không muộn hơn shipping limit.
- 18 đơn giao không muộn hơn estimated date.
  - 9 có nhiều payment row và tổng payment hợp lệ.
  - 9 chỉ là claim giao trễ không được dữ liệu hỗ trợ.

### 5.3. Rule overlap

Có đúng 9 case đồng thời thỏa:

```text
valid_split_payment
unsupported_late_claim
```

Đó là `EC_004`, `EC_006`, `EC_014`, `EC_018`, `EC_020`, `EC_025`, `EC_030`, `EC_038`, `EC_046`.

Theo precedence, cả 9 case phải chọn `valid_split_payment`. Nếu hệ thống kiểm tra giao đúng hạn trước split payment, toàn bộ 9 case sẽ bị phân loại sai.

### 5.4. Cardinality và missing data

| Đặc điểm | Kết quả |
|---|---:|
| Số item tối đa/case | 3 |
| Số seller tối đa/case | 1 |
| Số payment row tối đa/case | 3 |
| Case nhiều item | 4 |
| Case nhiều seller | 0 |
| Case không có item | 8 |
| Case có nhiều payment row | 9 |

Tám case không có item đều là `unavailable_order_paid`. Các case này vẫn có payment, do đó:

- `item_ids = []`
- `seller_ids = []`
- `item_total_brl = 0.0`
- `freight_total_brl = 0.0`
- Refund bằng toàn bộ payment.

Trong bộ chính thức, nếu đưa đầy đủ một order evidence, toàn bộ item, payment, seller và policy evidence thì số evidence lớn nhất chỉ là 8. Vì vậy không cần cắt evidence trong bất kỳ case chính thức nào.

### 5.5. Payment reconciliation

- 42 case có item đều có payment total khớp chính xác `item total + freight total`.
- 8 unavailable case không có item nên chênh lệch bằng payment total; điều này không phải lỗi vì rule unavailable có ưu tiên cao hơn reconciliation.
- Cả 9 split-payment case có tổng payment khớp chính xác.

### 5.6. Nội dung yêu cầu khách hàng

50 input chỉ có ba nhóm message:

1. Claim giao hàng trễ: 25 case.
2. Đơn không hoàn tất dù đã thanh toán: 16 case.
3. Lo bị thu trùng do nhiều payment row: 9 case.

Message hữu ích để mô tả intent, nhưng không đủ để kết luận. Ví dụ claim giao trễ được chia thành seller fault, logistics fault và unsupported claim dựa hoàn toàn trên timestamp.

---

## 6. Oracle nghiệp vụ

Oracle là hàm xác định từ các row dữ liệu sang decision. Đây là tiêu chuẩn để thiết kế agent và verifier.

### 6.1. Các đại lượng dẫn xuất

Với order `O`, tập item `I` và payment `P`:

```text
item_total     = round2(sum(item.price))
freight_total  = round2(sum(item.freight_value))
payment_total  = round2(sum(payment.payment_value))
expected_total = round2(item_total + freight_total)
payment_diff   = abs(payment_total - expected_total)
payment_match  = payment_diff <= 0.10 BRL
split_payment  = count(payment rows) >= 2
```

Delivery facts:

```text
delivered_late =
    order_delivered_customer_date > order_estimated_delivery_date
```

Tập item vi phạm shipping limit:

```text
violating_items = {
    item |
    order_delivered_carrier_date > item.shipping_limit_date
}
```

Tập seller vi phạm:

```text
violating_sellers = unique(item.seller_id for item in violating_items)
```

Phép so sánh là strict `>`. Bằng đúng estimated date hoặc shipping limit không được coi là muộn.

### 6.2. Decision tree bắt buộc

```text
IF order_status == canceled AND payment_total > 0
    => canceled_order_paid

ELSE IF order_status == unavailable AND payment_total > 0
    => unavailable_order_paid

ELSE IF delivered_late AND violating_sellers is not empty
    => late_delivery_seller

ELSE IF delivered_late
        AND carrier handoff timestamp exists
        AND violating_sellers is empty
    => late_delivery_logistics

ELSE IF split_payment AND payment_match
    => valid_split_payment

ELSE IF delivered_late == false AND payment_match
    => unsupported_late_claim

ELSE
    => UNCLASSIFIED; không được tự tạo output
```

Điểm quan trọng là `ELSE IF`, không phải sáu rule độc lập. Mỗi case chỉ có một primary issue.

### 6.3. Mapping quyết định

| Issue | Root cause | Responsible party | Refund | Action | Status |
|---|---|---|---:|---|---|
| `canceled_order_paid` | `ORDER_CANCELED_AFTER_PAYMENT` | platform / `OLIST_PLATFORM` | payment total | `issue_full_refund` | action_required |
| `unavailable_order_paid` | `ORDER_UNAVAILABLE_AFTER_PAYMENT` | platform / `OLIST_PLATFORM` | payment total | `issue_full_refund` | action_required |
| `late_delivery_seller` | `SELLER_HANDOFF_AFTER_LIMIT` | violating seller ID | freight total | `refund_freight` | action_required |
| `late_delivery_logistics` | `CARRIER_DELIVERED_AFTER_ESTIMATE` | logistics_provider / `LOGISTICS_PROVIDER` | freight total | `refund_freight` | action_required |
| `valid_split_payment` | `MULTIPLE_PAYMENTS_RECONCILED` | none | 0 | `explain_valid_split_payment` | no_action |
| `unsupported_late_claim` | `DELIVERY_WITHIN_ESTIMATE` | none | 0 | `reject_late_refund` | no_action |

### 6.4. Confidence

Confidence không được dùng để thay thế validation. Nó được tính từ completeness của các trường cần cho rule:

- Rule đã match đúng precedence.
- Tất cả timestamp mà rule cần đều có mặt.
- Các entity/evidence đã được verifier xác nhận.
- Financial values được tính lại và khớp.
- Không có contradiction chưa xử lý.

Với bộ 50 case chính thức, mỗi primary rule có đủ dữ liệu cần thiết. Sau khi verifier pass, có thể dùng một confidence cao và nhất quán, ví dụ `0.99`. Không dùng confidence cao để che trường hợp `UNCLASSIFIED`; trường hợp đó phải fail thay vì phỏng đoán.

---

## 7. Cách dựng từng nhóm output

### 7.1. Affected entities

```text
order_ids   = [claimed_order_id]
item_ids    = [order_id:order_item_id] cho toàn bộ item, sort tăng dần
seller_ids  = unique seller của toàn bộ item, giữ thứ tự ổn định
payment_ids = [order_id:payment_sequential] cho toàn bộ payment, sort tăng dần
```

Affected entities là các entity thuộc order, không chỉ entity chịu trách nhiệm. Responsible party được thể hiện riêng trong `root_cause_analysis`.

### 7.2. Root cause

Bộ chính thức không có ambiguity nhiều seller, vì vậy chỉ cần một root cause rank 1. Không thêm nguyên nhân phụ không được policy hỗ trợ.

```json
{
  "ranked_causes": [
    {"cause_code": "<mapped cause>", "rank": 1}
  ]
}
```

### 7.3. Evidence

Evidence được tạo bằng code từ row đã truy xuất, không để agent tự viết string tùy ý.

Thứ tự ổn định đề xuất:

1. `order:<order_id>`
2. Toàn bộ `item:<order_id>:<order_item_id>`
3. Toàn bộ `payment:<order_id>:<payment_sequential>`
4. Toàn bộ unique `seller:<seller_id>`
5. `policy:<root_cause_code>`

Với 50 case chính thức, danh sách đầy đủ luôn nhỏ hơn hoặc bằng 8 evidence, nên không cần ranking hoặc truncation.

### 7.4. Financial resolution

```json
{
  "currency": "BRL",
  "item_total_brl": "sum price, round2",
  "freight_total_brl": "sum freight, round2",
  "payment_total_brl": "sum payment_value, round2",
  "recommended_refund_brl": "theo issue"
}
```

Không nhân `payment_value` với `payment_installments`. `payment_value` đã là giá trị của payment row.

### 7.5. Resolution action và case status

Mỗi primary issue trong policy hiện tại chỉ tạo đúng một action. `case_status` phải được suy ra từ refund:

```text
recommended_refund_brl > 0 => action_required
recommended_refund_brl = 0 => no_action
```

Verifier phải bác output nếu action, status và refund không nhất quán.

---

## 8. Kiến trúc agent đề xuất

### 8.1. Nguyên tắc

- Agent được chia theo domain dữ liệu, không chia theo tên gọi hình thức.
- Mỗi agent có input/output contract và quyền truy cập rõ ràng.
- Handoff chỉ truyền artifact có schema.
- Agent downstream không cần đọc hội thoại dài của agent upstream.
- Policy Agent không truy cập CSV trực tiếp; nó ra quyết định từ findings.
- Verifier không tin kết quả upstream và phải kiểm tra lại từ nguồn.
- Chỉ Coordinator/Output Gateway được ghi file output.

### 8.2. Workflow

```mermaid
flowchart TD
    A["Batch Input Gate"] --> B["Case Coordinator"]
    B --> C["Order & Seller Agent"]
    B --> D["Delivery Agent"]
    B --> E["Payment Agent"]

    C --> F["Evidence Join"]
    D --> F
    E --> F

    F --> G["Policy Agent"]
    G --> H["Output Assembler"]
    H --> I["Verifier Agent"]

    I -->|"PASS"| J["Atomic Output Writer"]
    I -->|"RETRYABLE"| K["Repair Router"]
    K --> C
    K --> D
    K --> E
    K --> G
    I -->|"FATAL"| L["Case Failure"]

    J --> M["Batch Auditor"]
    L --> M
    M --> N["50 outputs + trace + metadata + ZIP"]
```

### 8.3. Agent ownership

| Agent | Quyền đọc | Output sở hữu | Không được làm |
|---|---|---|---|
| Case Coordinator | Case input và findings | Task lifecycle, routing, join | Không tự kết luận policy |
| Order & Seller Agent | Order, items, sellers | Status, item/seller entities, item/freight totals | Không đọc payment hoặc quyết định refund |
| Delivery Agent | Order và items | Delivery lateness, violating item/seller | Không đọc payment |
| Payment Agent | Items và payments | Payment total, row count, reconciliation | Không gán trách nhiệm delivery |
| Policy Agent | Ba domain findings và policy | Primary issue, cause, party, refund rule, action | Không truy cập CSV hoặc tạo ID không có trong findings |
| Verifier Agent | Candidate output và repository read-only | Verification report | Không âm thầm sửa output |

### 8.4. Vì sao Coordinator không nên tự do lập kế hoạch

Các subtask của mọi case đều biết trước: order/seller, delivery và payment. Không có giá trị khi để Coordinator quyết định bỏ qua một domain. Coordinator nên là workflow agent có routing xác định:

```text
dispatch 3 domain tasks -> wait all -> policy -> assemble -> verify
```

Điều này vẫn là multi-agent thật vì:

- Công việc được giao cho các agent độc lập.
- Mỗi agent có contract và quyền dữ liệu khác nhau.
- Có artifact handoff thực tế.
- Policy chỉ hoạt động sau khi nhận đủ findings.
- Verifier có thể reject và trả lỗi về đúng agent chịu trách nhiệm.

### 8.5. Domain agents và nguồn sự thật

Mỗi domain agent có thể có phần suy luận hoặc giải thích, nhưng các fact quan trọng phải do tool xác định tạo ra:

| Fact | Nguồn tạo authoritative |
|---|---|
| Order status | Direct row lookup |
| Item/seller/payment IDs | Deterministic ID builder |
| Money totals | Decimal calculator |
| Delivery late | Datetime comparator |
| Seller violation | Per-item shipping-limit comparator |
| Payment match | Decimal difference comparator |
| Policy outcome | Ordered rule engine |

Nếu agent đưa ra nhận định khác tool result, nhận định đó được ghi thành warning/contradiction chứ không thay thế fact.

---

## 9. Handoff contract

### 9.1. Task envelope

```json
{
  "task_id": "<uuid>",
  "case_id": "EC_001",
  "order_id": "<order_id>",
  "policy_version": "EC_POLICY_V1",
  "schema_version": "1.0",
  "attempt": 1,
  "requested_agent": "delivery_agent"
}
```

### 9.2. Finding artifact

```json
{
  "task_id": "<uuid>",
  "case_id": "EC_001",
  "agent": "delivery_agent",
  "status": "completed",
  "facts": {},
  "entity_ids": [],
  "evidence_candidates": [],
  "source_row_keys": [],
  "warnings": [],
  "errors": [],
  "attempt": 1,
  "started_at": "<timestamp>",
  "finished_at": "<timestamp>"
}
```

### 9.3. Policy decision artifact

```json
{
  "task_id": "<uuid>",
  "case_id": "EC_001",
  "primary_issue": "late_delivery_seller",
  "matched_rules": ["late_delivery_seller"],
  "precedence_rule": "late_delivery_seller",
  "root_cause_code": "SELLER_HANDOFF_AFTER_LIMIT",
  "responsible_parties": [],
  "refund_basis": "freight_total",
  "action": "refund_freight",
  "case_status": "action_required",
  "required_fact_checks": []
}
```

`matched_rules` được giữ trong trace để nhìn thấy overlap. Output cuối chỉ dùng `primary_issue`.

### 9.4. Verification report

```json
{
  "task_id": "<uuid>",
  "case_id": "EC_001",
  "verdict": "PASS",
  "checks": [
    {"name": "schema", "status": "PASS"},
    {"name": "entity_references", "status": "PASS"},
    {"name": "evidence_references", "status": "PASS"},
    {"name": "financial_recalculation", "status": "PASS"},
    {"name": "policy_replay", "status": "PASS"}
  ],
  "retry_target": null,
  "errors": []
}
```

---

## 10. Verification architecture

### 10.1. Verification bắt buộc

Verifier thực hiện các nhóm kiểm tra sau:

1. Input-output identity
   - Output `case_id` khớp input.
   - `order_ids` chỉ chứa claimed order.

2. Schema
   - Đủ và chỉ có các top-level field cho phép.
   - Enum hợp lệ.
   - Confidence trong `[0, 1]`.
   - Collection không vượt giới hạn.

3. Referential integrity
   - Order tồn tại.
   - Item/payment thuộc đúng order.
   - Seller tồn tại và xuất hiện trong item của order.

4. Financial integrity
   - Tính lại item, freight và payment từ raw rows.
   - Kiểm refund theo primary issue.
   - Kiểm round hai chữ số.

5. Policy replay
   - Chạy lại precedence từ raw facts.
   - So sánh issue, cause, party, action và status.

6. Evidence integrity
   - Parse đúng định dạng evidence.
   - Evidence tham chiếu row thật hoặc cause code hợp lệ.
   - Không duplicate.

7. Batch integrity
   - Đủ đúng 50 filename.
   - Không có file JSON lạ.
   - ZIP chỉ chứa basename `EC_XXX.json`.

### 10.2. Independence của verifier

Verifier không được chỉ kiểm tra lại object do upstream đã tính. Nó phải re-query raw rows và tính lại. Tốt nhất phần policy replay/financial recalculation của verifier được triển khai độc lập với assembler để tránh một bug dùng chung khiến cả generator và verifier cùng sai.

### 10.3. Retry policy

Chỉ retry lỗi có thể sửa bởi một agent:

| Error code | Retry target |
|---|---|
| `ORDER_FINDING_SCHEMA_INVALID` | Order & Seller Agent |
| `DELIVERY_FINDING_INCOMPLETE` | Delivery Agent |
| `PAYMENT_FINDING_INCOMPLETE` | Payment Agent |
| `POLICY_CONTRADICTION` | Policy Agent |

Không retry dữ liệu nguồn bị thiếu, unknown order, unsupported policy hoặc output filename collision. Các lỗi này là fatal.

Giới hạn một retry cho mỗi target và tối đa hai repair attempt toàn case. Nếu vẫn lỗi, case fail và batch không được package.

---

## 11. Trace và observability

### 11.1. Event tối thiểu

```text
batch_started
case_validated
task_dispatched
agent_started
agent_completed
finding_handoff
evidence_joined
policy_decided
candidate_assembled
verification_passed | verification_failed
repair_dispatched
output_written
case_completed | case_failed
batch_audited
batch_completed | batch_failed
```

### 11.2. Trường trace

Mỗi JSONL event nên có:

```json
{
  "timestamp": "<UTC ISO timestamp>",
  "batch_id": "<uuid>",
  "task_id": "<uuid>",
  "case_id": "EC_001",
  "event": "finding_handoff",
  "sender": "delivery_agent",
  "recipient": "coordinator",
  "attempt": 1,
  "duration_ms": 12,
  "input_hash": "<hash>",
  "artifact_hash": "<hash>",
  "payload": {}
}
```

Trace không chứa secret. `trace.jsonl` phải bị truncate trước lượt chạy chính thức, không append nhiều batch.

### 11.3. Audit summary

Cuối batch ghi các invariant:

```text
case_count = 50
action_required = 32
no_action = 18
refund_total_brl = 3429.64
issue_counts = 8/8/8/8/9/9 theo profiling
verification_failures = 0
unclassified_cases = 0
```

Những invariant này không thay thế per-case verification, nhưng giúp phát hiện nhanh regression toàn batch.

---

## 12. Failure modes và biện pháp

| Failure mode | Hậu quả | Biện pháp |
|---|---|---|
| Tin customer message hơn CSV | Phân loại sai late claim | Message chỉ là intent; facts từ CSV |
| Kiểm unsupported trước split | Sai 9 case | Ordered decision tree |
| Nhân payment theo installments | Sai payment total | Sum trực tiếp `payment_value` |
| Dùng float để cộng tiền | Sai rounding | Decimal + round2 |
| Chỉ kiểm một item | Sai seller liability/money | Aggregate toàn bộ item |
| Gán logistics khi carrier timestamp thiếu | Suy diễn không có dữ liệu | Thiếu fact cần thiết => unclassified/fail |
| Dùng `>=` cho thời gian | Sai boundary | Chỉ dùng strict `>` |
| Unavailable không có item bị xem là lỗi | Không hoàn tiền | Rule unavailable ưu tiên và refund payment |
| Agent tự tạo evidence text | False-positive evidence | Deterministic Evidence ID Builder |
| Verifier dùng lại số upstream | Không phát hiện bug | Re-query và recompute độc lập |
| Một case lỗi làm ghi ZIP thiếu | Hard gate | Batch package chỉ sau audit đủ 50 |
| Append trace cũ | Trace không phản ánh lượt chạy | Truncate trước batch |

---

## 13. Chiến lược test và evaluation

### 13.1. Oracle test độc lập

Xây một oracle/reference implementation nhỏ chỉ dùng CSV và policy table. Oracle này không import agent, coordinator hoặc assembler. Output agent được so field-by-field với oracle.

### 13.2. Unit tests bắt buộc

1. Money
   - Nhiều item/payment.
   - Sai số `0.10` được chấp nhận.
   - Sai số `0.11` bị từ chối.
   - Installments không làm thay đổi payment value.

2. Time
   - Delivered sau estimate.
   - Delivered bằng estimate.
   - Carrier sau shipping limit.
   - Carrier bằng shipping limit.
   - Missing timestamps.

3. Policy
   - Đủ sáu primary issue.
   - Canceled/unavailable thắng các rule thấp hơn.
   - Split payment thắng unsupported late claim.

4. Entity/evidence
   - Không item.
   - Nhiều item cùng seller.
   - Nhiều seller synthetic case.
   - Nhiều payment row.
   - Mọi evidence có thể resolve về nguồn.

5. Verifier
   - Sai refund.
   - Sai party.
   - Sai evidence format.
   - Evidence thuộc order khác.
   - Vượt collection limit.
   - Duplicate evidence.

### 13.3. Integration tests

- Một synthetic case cho mỗi rule.
- Một case có hai rule overlap.
- Một case unclassified để chứng minh hệ thống fail closed.
- Một case retry thành công.
- Một case vượt retry budget.
- Atomic write: verifier fail thì không có output file.

### 13.4. End-to-end acceptance trên 50 case

| Metric | Yêu cầu |
|---|---:|
| Input processed | 50/50 |
| Output generated | 50/50 |
| Schema pass | 100% |
| Entity reference pass | 100% |
| Evidence reference pass | 100% |
| Financial exact match | 100% |
| Policy exact match | 100% |
| Unclassified | 0 |
| Refund total | 3429.64 BRL |
| ZIP entries | Đúng 50 |

### 13.5. Reproducibility

Chạy batch ít nhất ba lần trên cùng snapshot. Sau khi bỏ các trường runtime như timestamp/task ID, hash của toàn bộ 50 output phải giống nhau giữa các lượt chạy.

---

## 14. Danh sách case theo oracle

### `late_delivery_seller`

`EC_001`, `EC_022`, `EC_029`, `EC_033`, `EC_034`, `EC_037`, `EC_043`, `EC_044`

Refund tổng nhóm: `177.54 BRL`.

### `late_delivery_logistics`

`EC_009`, `EC_010`, `EC_012`, `EC_016`, `EC_017`, `EC_031`, `EC_049`, `EC_050`

Refund tổng nhóm: `93.94 BRL`.

### `canceled_order_paid`

`EC_003`, `EC_007`, `EC_008`, `EC_015`, `EC_021`, `EC_026`, `EC_041`, `EC_045`

Refund tổng nhóm: `789.26 BRL`.

### `unavailable_order_paid`

`EC_005`, `EC_011`, `EC_013`, `EC_019`, `EC_024`, `EC_027`, `EC_028`, `EC_036`

Refund tổng nhóm: `2368.90 BRL`.

### `valid_split_payment`

`EC_004`, `EC_006`, `EC_014`, `EC_018`, `EC_020`, `EC_025`, `EC_030`, `EC_038`, `EC_046`

Refund tổng nhóm: `0 BRL`.

### `unsupported_late_claim`

`EC_002`, `EC_023`, `EC_032`, `EC_035`, `EC_039`, `EC_040`, `EC_042`, `EC_047`, `EC_048`

Refund tổng nhóm: `0 BRL`.

---

## 15. Kế hoạch triển khai sau khi duyệt thiết kế

### Giai đoạn 1 — Data foundation

- Typed input/output schemas.
- Read-only indexed repository.
- Decimal/time utilities.
- Dataset and input snapshot validation.

### Giai đoạn 2 — Oracle

- Independent rule engine.
- Deterministic ID/evidence builders.
- Golden results cho synthetic tests và 50 case.

### Giai đoạn 3 — Domain agents

- Order & Seller Agent.
- Delivery Agent.
- Payment Agent.
- Handoff contracts và domain tests.

### Giai đoạn 4 — Orchestration

- Coordinator.
- Evidence join.
- Policy Agent.
- Candidate output assembler.
- Retry router.

### Giai đoạn 5 — Verification và audit

- Independent Verifier Agent.
- Trace JSONL.
- Metadata.
- Batch auditor và atomic output writer.

### Giai đoạn 6 — Competition run

- Chạy test đầy đủ.
- Chạy chính thức 50 case.
- Validate lại toàn bộ output.
- Kiểm invariant batch.
- Tạo ZIP đúng 50 JSON.
- Rà soát architecture và báo cáo cá nhân.

---

## 16. Tiêu chí hoàn thành

Giải pháp chỉ được xem là hoàn thành khi:

- Oracle và agent pipeline cho cùng kết quả trên toàn bộ test set.
- Đủ đúng 50 output và không có hard-gate violation.
- Mọi tiền, entity và evidence được trace về row nguồn.
- Mọi primary issue chứng minh được bằng ordered policy rule.
- Verifier độc lập pass 50/50 case.
- Trace thể hiện rõ assignment, handoff, decision và verification.
- Ba lượt chạy trên cùng snapshot tạo cùng output nội dung.
- ZIP chỉ chứa `EC_001.json` đến `EC_050.json`.

Nguyên tắc cuối cùng: agent là cách tổ chức trách nhiệm và handoff; correctness phải đến từ dữ liệu, oracle và verification chứ không đến từ niềm tin vào một câu trả lời sinh tự do.
