# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | Trần Đức Thiện |
| MSSV | 2A202602032 |
| Khóa/Lớp | K3 |
| Vai trò chính | Delivery & Verification Agent Developer |
| Ngày hoàn thành | 2026-08-05 |

---

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| --- | --- | --- | --- | --- |
| DeliveryAgent | `src/agents.py` (DeliveryAgent class) | order_delivered_customer_date, order_estimated_delivery_date | is_delivered_late flag | Hoàn thành |
| VerifierAgent | `src/agents.py` (VerifierAgent class) | Kết quả từ PolicyAgent | Final JSON output với schema compliance | Hoàn thành |
| Trace Logging | `main.py` | Agent interactions | `trace.jsonl` với step-by-step logs | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| --- | --- | --- |
| Evidence ID formatting | VerifierAgent | Chuẩn hóa format: `order:`, `item:`, `payment:`, `seller:`, `policy:` |
| Output validation | All agents | Đảm bảo 50 output JSONs đúng schema |

---

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --- | --- | --- | --- |
| Đánh giá delivery performance | `DeliveryAgent.evaluate()` | is_delivered_late: true/false | Compare customer_date vs estimated_date |
| Schema validation & capping | `VerifierAgent.format_and_verify()` | Output JSON với entity caps (≤5), evidence caps (≤10) | Validate output files |
| Trace logging | `main.py` | trace.jsonl với 5 steps per case | Review trace files |

---

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết
Cần đánh giá delivery timing và đảm bảo output JSON tuân thủ strict schema constraints trước khi ghi ra file.

### Cách triển khai
- **DeliveryAgent**: So sánh `order_delivered_customer_date` với `order_estimated_delivery_date`. Nếu ngày giao thực tế > ngày ước tính → giao trễ.
- **VerifierAgent**: 
  - Cap tất cả entity lists ≤ 5 items (order_ids, item_ids, seller_ids, payment_ids).
  - Cap evidence_ids ≤ 10 items.
  - Format evidence IDs: `order:<id>`, `item:<order_id>:<item_seq>`, `payment:<order_id>:<seq>`, `seller:<seller_id>`, `policy:<cause_code>`.
  - Round tất cả financial values đến 2 decimal places.
- **Trace Logging**: Ghi từng step của CoordinatorAgent (5 bước per case) vào `trace.jsonl` để debug và audit.

---

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Output JSON cần tuân thủ strict schema với nhiều constraints (entity caps, evidence format, decimal rounding).
- **Phương án đã chọn:** Tập trung validation logic vào VerifierAgent, tách biệt khỏi business logic của PolicyAgent.
- **Lý do:** Single responsibility principle, dễ maintain và test riêng biệt. Đảm bảo mọi output đều xuất ra đúng format.

---

## 6. Cam kết của thành viên

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Model name (`qwen/qwen3.5-9b`) đã được khai báo trực tiếp trong mã nguồn và `metadata.json`.

**Họ và tên:** Trần Đức Thiện
**Ngày xác nhận:** 2026-08-05
