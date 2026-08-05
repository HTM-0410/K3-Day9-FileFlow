# FileFlow — Multi-Agent Dispute Resolution Architecture

## 1. Mục tiêu thiết kế

Hệ thống xử lý độc lập từng `EC_*.json`, đối chiếu dữ liệu Olist và tạo output đúng schema của `EC_POLICY_V1`. Ba investigation agent chạy fan-out trên repository read-only; handoff được Pydantic kiểm tra và version hóa. Policy Agent là bước duy nhất gọi LLM local để adjudication/review quyết định có cấu trúc. Mọi phép join, so sánh thời gian, tính tiền, lựa chọn rule cuối cùng và kiểm tra evidence đều thực hiện bằng code xác định để kết quả có thể tái lập.

Model mặc định là `qwen3:8b` (8.19B parameters), chạy qua Ollama. Source code có allow-list và từ chối mọi model không được kiểm chứng là nhỏ hơn hoặc bằng 10B.

## 2. Sơ đồ agent và handoff

```mermaid
flowchart TD
    I["Input Gateway<br/>EC_*.json"] --> C["Coordinator Agent"]
    D["Read-only Olist Repository"] --> O["Order & Seller Agent"]
    D --> L["Delivery Agent"]
    D --> P["Payment Agent"]
    C --> O
    C --> L
    C --> P
    O -->|"AgentFinding JSON"| C
    L -->|"AgentFinding JSON"| C
    P -->|"AgentFinding JSON"| C
    C -->|"3 verified findings"| R["Policy Agent"]
    R -->|"PolicyDecision JSON"| C
    C -->|"Candidate output"| V["Verifier Agent"]
    D --> V
    V -->|"verified=true"| C
    C --> J["Output Gateway<br/>EC_*.json"]
    C --> T["trace.jsonl"]
```

## 3. Vai trò và quyền truy cập

| Thành phần | Dữ liệu được đọc | Trách nhiệm | Không được làm |
|---|---|---|---|
| Coordinator | Input và findings | Điều phối, assemble output, ghi trace/output | Không tự suy diễn nghiệp vụ |
| Order & Seller Agent | Orders, items, sellers | Trạng thái, item/seller, tổng item/freight; deterministic | Không quyết định refund |
| Delivery Agent | Orders, items | So sánh delivery estimate và shipping limit; deterministic | Không đọc payment |
| Payment Agent | Items, payments | Tổng payment và đối soát sai số 0.10 BRL; deterministic | Không gán trách nhiệm giao hàng |
| Policy Agent | Chỉ nhận findings | Áp dụng rule theo đúng độ ưu tiên và gọi Qwen3 review | Không truy cập CSV trực tiếp |
| Verifier Agent | Candidate output và repository | Kiểm độc lập schema, ID, tiền, limits, action | Không tự sửa output bị lỗi |

Repository chỉ load bốn CSV cần thiết cho policy: orders, order items, payments và sellers. Các file customer, product, review và geolocation không tham gia rule nên không được đưa vào context model.

## 4. Handoff contract

Mỗi domain agent trả về cùng contract:

```json
{
  "agent": "delivery_investigator",
  "case_id": "EC_001",
  "facts": {},
  "entity_ids": [],
  "evidence_ids": [],
  "warnings": [],
  "model_review": {
    "status": "completed",
    "approved": true,
    "notes": []
  }
}
```

Agent không truyền prompt hoặc văn bản tự do làm nguồn sự thật. Coordinator chỉ truyền các `AgentFinding` đã cấu trúc cho Policy Agent.

## 5. Policy priority

Policy Agent áp dụng lần lượt và dừng tại rule đầu tiên khớp:

1. `canceled_order_paid`
2. `unavailable_order_paid`
3. `late_delivery_seller`
4. `late_delivery_logistics`
5. `valid_split_payment`
6. `unsupported_late_claim`

Tiền được tính bằng `Decimal`, làm tròn `ROUND_HALF_UP` đến hai chữ số. Seller bị coi là giao muộn khi carrier handoff muộn hơn `shipping_limit_date` của item thuộc seller đó.

## 6. Verification gate

Output chỉ được ghi khi Verifier Agent xác nhận:

- Top-level schema và enum hợp lệ.
- Entity ID tồn tại và thuộc đúng order.
- Evidence ID tồn tại trực tiếp trong CSV hoặc là policy cause hợp lệ.
- Tổng item, freight, payment và refund khớp dữ liệu.
- Root cause, responsible party, status và action nhất quán.
- Không vượt giới hạn 5 entity, 10 evidence, 3 cause/party và 5 action.

Verifier lỗi sẽ phát sinh exception, ghi `case_failed` vào trace và không ghi output của case đó.

## 7. Trace và tái lập

`logging/trace.jsonl` bị truncate khi bắt đầu batch mới. Trace chứa `batch_started`, các handoff, candidate output, verification và `batch_completed`. LLM chạy với temperature 0 và seed 42. Output được ghi atomically qua file tạm.

`logging/metadata.json` được cập nhật sau batch, ghi rõ model, parameter size, framework, runtime, thời gian chạy, số case và phân bố issue.
