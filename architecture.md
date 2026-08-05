# Multi-Agent Dispute Resolution System Architecture

Tài liệu này mô tả chi tiết kiến trúc hệ thống Multi-Agent xử lý tự động khiếu nại khách hàng dựa trên bộ dữ liệu E-commerce Olist và quy tắc `EC_POLICY_V1`.

---

## 1. Tổng Quan Kiến Trúc (Architecture Overview)

Hệ thống được thiết kế theo mô hình **Multi-Agent Orchestration**, trong đó một **Coordinator Agent** đóng vai trò điều phối chính, nhận các case từ `input/` và giao việc cho các **Domain Agents** chuyên biệt để đối soát dữ liệu, đánh giá chính sách và kiểm tra schema trước khi ghi kết quả ra `output/`.

```mermaid
flowchart TD
    Input[Input Case: EC_xxx.json] --> Coordinator[Coordinator Agent]
    
    subgraph Data & Domain Agents
        OrderSeller[Order & Seller Agent]
        Payment[Payment Agent]
        Delivery[Delivery Agent]
    end
    
    subgraph Policy & Verification
        Policy[Policy Agent\nqwen/qwen-2.5-7b-instruct]
        Verifier[Verifier Agent]
    end
    
    Coordinator -->|1. Request Order/Item/Seller Data| OrderSeller
    Coordinator -->|2. Request Payment Breakdown| Payment
    Coordinator -->|3. Request Delivery Timings| Delivery
    
    OrderSeller -->|Order Status & Handoff Dates| Policy
    Payment -->|Reconciled Payments| Policy
    Delivery -->|Delivery vs Estimate| Policy
    
    Policy -->|Primary Issue & Refund| Verifier
    Verifier -->|Schema Verification & Capping| Output[Output: output/EC_xxx.json]
    Coordinator -->|Log Agent Steps| Trace[trace.jsonl]
```

---

## 2. Vai Trò & Phạm Vi Của Các Agent (Agent Roles & Boundaries)

| Agent Name | Model / Engine | Vai Trò Chính & Phạm Vi Dữ Liệu |
|---|---|---|
| **CoordinatorAgent** | Orchestration Engine | Nhận case, điều phối luồng handoff giữa các agent, tổng hợp dữ liệu và ghi `trace.jsonl`. |
| **OrderSellerAgent** | Data Engine | Truy xuất đơn hàng (`olist_orders_dataset`), chi tiết sản phẩm & seller (`olist_order_items_dataset`), kiểm tra `shipping_limit_date`. |
| **PaymentAgent** | Data Engine | Đối soát các đợt thanh toán (`olist_order_payments_dataset`), tính `payment_total_brl` và đếm số lượng giao dịch. |
| **DeliveryAgent** | Logic Engine | So sánh mốc thời gian giao thực tế (`order_delivered_customer_date`) với cam kết (`order_estimated_delivery_date`). |
| **PolicyAgent** | `qwen/qwen-2.5-7b-instruct` (OpenRouter LLM <=10B) | Đánh giá ma trận ưu tiên `EC_POLICY_V1`, xác định `primary_issue`, bên chịu trách nhiệm (`responsible_parties`), khoản hoàn và hành động. |
| **VerifierAgent** | Validation Engine | Áp dụng giới hạn entity (cap $\le 5$), kiểm tra định dạng evidence ID, làm tròn số tiền (2 chữ số thập phân) và xuất JSON chuẩn. |

---

## 3. Luồng Handoff Chi Tiết (Agent Handoff Protocol)

1. **Step 1 (Delegate Order Analysis)**: Coordinator gửi `claimed_order_id` cho **OrderSellerAgent**. Agent này trả về thông tin trạng thái đơn, danh sách items, danh sách sellers, tổng tiền hàng, phí ship và cờ `seller_handoff_late`.
2. **Step 2 (Delegate Payment Analysis)**: Coordinator gửi `claimed_order_id` cho **PaymentAgent**. Agent này trả về tổng tiền thanh toán `payment_total_brl` và danh sách `payment_ids`.
3. **Step 3 (Delegate Delivery Evaluation)**: Coordinator gửi dữ liệu đơn hàng cho **DeliveryAgent** để xác định cờ giao trễ `is_delivered_late`.
4. **Step 4 (Evaluate Policy)**: Coordinator tập hợp kết quả từ 3 agent trên và chuyển tới **PolicyAgent**. PolicyAgent áp dụng thứ tự ưu tiên chính sách `EC_POLICY_V1` và gửi prompt đến OpenRouter LLM (`qwen/qwen-2.5-7b-instruct`) để xác minh logic.
5. **Step 5 (Verify & Format)**: **VerifierAgent** kiểm tra các ràng buộc:
   - Cap entity lists (`order_ids`, `item_ids`, `seller_ids`, `payment_ids`) tối đa 5 phần tử.
   - Cap `evidence_ids` tối đa 10 phần tử.
   - Định dạng evidence: `order:<id>`, `item:<order_id>:<item_id>`, `payment:<order_id>:<seq>`, `seller:<seller_id>`, `policy:<cause_code>`.
   - Đảm bảo làm tròn chính xác 2 chữ số thập phân cho mọi khoản tiền.
