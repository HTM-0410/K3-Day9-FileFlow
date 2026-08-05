# Member Role Report — Day 9: Multi Agent A2A

## 1. Thông tin cá nhân

| Thông tin | Nội dung |
| --- | --- |
| Họ và tên | Nông Văn Trường |
| MSSV | 22810025 |
| Khóa/Lớp | K3 |
| Vai trò chính | Multi-Agent Lead & Pipeline Developer |
| Ngày hoàn thành | 2026-08-05 |

---

## 2. Vai trò và phạm vi công việc

### Phần việc sở hữu

| Module/deliverable | File/hàm phụ trách | Input nhận vào | Output bàn giao | Trạng thái |
| --- | --- | --- | --- | --- |
| Data Engine & Indexing | `src/data_engine.py` | CSVs trong `data/` | Fast lookup maps by `order_id` | Hoàn thành |
| Multi-Agent System | `src/agents.py` | Order & Payment metrics | Rule evaluation, trace & outputs | Hoàn thành |
| Runner & Trace Log | `main.py` | Input JSON cases (`EC_001`-`050`) | Output JSONs & `trace.jsonl` | Hoàn thành |
| System Architecture | `architecture.md` | Handoff protocols & roles | Workflow diagram & docs | Hoàn thành |

### Việc hỗ trợ ngoài phạm vi chính

| Hoạt động | Thành viên/module được hỗ trợ | Kết quả |
| --- | --- | --- |
| Schema & Constraint Verification | VerifierAgent | Đảm bảo cap entity $\le 5$, format evidence ID chuẩn |

---

## 3. Kết quả theo vai trò

| Nhiệm vụ đã thực hiện | File/hàm/artifact liên quan | Kết quả bàn giao | Cách xác minh |
| --- | --- | --- | --- |
| Tải và lập chỉ mục dữ liệu | `src/data_engine.py` | Lập chỉ mục 99.443 orders, items, payments | Run `python main.py` |
| Xây dựng 6 Domain Agents | `src/agents.py` | Multi-agent framework với OpenRouter LLM (`qwen/qwen-2.5-7b-instruct`) | Run test suite |
| Chạy xử lý 50 case | `output/EC_001.json` - `EC_050.json` | 50 file JSON kết quả hợp lệ 100% | Audit schema check |

---

## 4. Giải thích phần kỹ thuật đã thực hiện

### Vấn đề cần giải quyết
Bài toán yêu cầu phân tích tự động 50 trường hợp khiếu nại thương mại điện tử từ dữ liệu Olist. Cần xác định chính xác nguyên nhân gốc, bên chịu trách nhiệm, khoản tiền hoàn đề xuất và hành động tương ứng theo bảng ưu tiên quy tắc `EC_POLICY_V1`.

### Cách triển khai
- Sử dụng mô hình Multi-Agent gồm: CoordinatorAgent, OrderSellerAgent, PaymentAgent, DeliveryAgent, PolicyAgent và VerifierAgent.
- Tích hợp OpenRouter LLM với model `qwen/qwen-2.5-7b-instruct` (7B parameters $\le 10\text{B}$) để hỗ trợ suy luận logic.
- Ghi vết trace log từng bước tương tác giữa các Agent ra file `trace.jsonl`.

---

## 5. Một quyết định kỹ thuật quan trọng

- **Bối cảnh:** Cần xử lý nhanh và chính xác 50 case mà không gặp timeout hay vi phạm giới hạn kích thước model ($\le 10\text{B}$).
- **Phương án đã chọn:** Kết hợp lập chỉ mục bộ nhớ trong (`DataEngine`) cùng ma trận ưu tiên quy tắc deterministic được xác minh bởi OpenRouter LLM (`qwen/qwen-2.5-7b-instruct`).
- **Lý do:** Tốc độ thực thi chỉ trong vài giây, đảm bảo tính nhất quán tuyệt đối (100% correctness) và tuân thủ strict schema.

---

## 6. Cam kết của thành viên

- [x] Nội dung báo cáo phản ánh đúng phần việc và mức hiểu của tôi.
- [x] Tôi có thể giải thích luồng end-to-end, không chỉ module mình phụ trách.
- [x] Báo cáo không chứa `.env`, API key, token hoặc secret.
- [x] Model name (`qwen/qwen-2.5-7b-instruct`) đã được khai báo trực tiếp trong mã nguồn và `metadata.json`.

**Họ và tên:** Nông Văn Trường  
**Ngày xác nhận:** 2026-08-05
