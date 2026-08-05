# Cấu Trúc Và Ý Nghĩa Các File Dữ Liệu CSV (Olist E-commerce Dataset)

Tài liệu này tổng hợp chi tiết cấu trúc từng file CSV trong thư mục `data/`, giải thích ý nghĩa các cột và vai trò của từng file trong hệ thống tự động xử lý khiếu nại (E-commerce Dispute Resolution System).

---

## 📋 Danh Sách Các File CSV

| STT | Tên File CSV | Mục Đích Chính | Mức Độ Quan Trọng |
|---|---|---|---|
| 1 | `olist_orders_dataset.csv` | Quản lý thông tin đơn hàng & các mốc thời gian giao hàng | ⭐⭐⭐ High |
| 2 | `olist_order_items_dataset.csv` | Chi tiết sản phẩm, giá tiền, phí ship & hạn chót người bán | ⭐⭐⭐ High |
| 3 | `olist_order_payments_dataset.csv` | Lịch sử & phương thức thanh toán của từng đơn | ⭐⭐⭐ High |
| 4 | `olist_customers_dataset.csv` | Thông tin định danh & địa chỉ khách hàng | ⭐⭐ Medium |
| 5 | `olist_sellers_dataset.csv` | Thông tin vị trí & định danh người bán | ⭐⭐ Medium |
| 6 | `olist_products_dataset.csv` | Thông tin thuộc tính & kích thước sản phẩm | ⭐ Low |
| 7 | `olist_order_reviews_dataset.csv` | Đánh giá & phản hồi của khách hàng về đơn hàng | ⭐ Low |
| 8 | `olist_geolocation_dataset.csv` | Bảng tra cứu tọa độ địa lý (Zip code lat/lng) | ⭐ Low |
| 9 | `product_category_name_translation.csv` | Dịch tên danh mục sản phẩm từ Bồ Đào Nha sang Anh | ⭐ Low |

---

## 🔍 Chi Tiết Cấu Trúc Từng File

### 1. `olist_orders_dataset.csv` (Dữ liệu Đơn hàng)
* **Tác dụng**: Bảng cốt lõi chứa trạng thái và toàn bộ các mốc thời gian quan trọng của đơn hàng trong quy trình giao hàng.
* **Cấu trúc các cột**:

| Tên Cột | Kiểu Dữ Liệu | Giải Thích Ý Nghĩa |
|---|---|---|
| `order_id` | String (UUID) | Mã định danh duy nhất của đơn hàng. |
| `customer_id` | String (UUID) | Mã khách hàng ứng với đơn này (join với `olist_customers_dataset`). |
| `order_status` | String | Trạng thái đơn (`delivered`, `canceled`, `unavailable`, `shipped`, `invoiced`...). |
| `order_purchase_timestamp` | Datetime | Thời điểm khách hàng thực hiện đặt hàng. |
| `order_approved_at` | Datetime | Thời điểm giao dịch thanh toán được phê duyệt. |
| `order_delivered_carrier_date` | Datetime | Thời điểm đơn vị vận chuyển (Carrier) đến nhận hàng từ Seller. |
| `order_delivered_customer_date` | Datetime | Thời điểm hàng được giao thành công tới tay khách. |
| `order_estimated_delivery_date` | Datetime | Ngày giao hàng dự kiến cam kết với khách. |

* **Vai trò xử lý khiếu nại**:
  - Xác định đơn bị hủy (`canceled`) hoặc hết hàng (`unavailable`).
  - Kiểm tra giao trễ bằng so sánh: `order_delivered_customer_date > order_estimated_delivery_date`.

---

### 2. `olist_order_items_dataset.csv` (Chi tiết Sản phẩm trong Đơn)
* **Tác dụng**: Lưu thông tin chi tiết từng sản phẩm có trong đơn hàng, giá bán, phí ship và người bán tương ứng.
* **Cấu trúc các cột**:

| Tên Cột | Kiểu Dữ Liệu | Giải Thích Ý Nghĩa |
|---|---|---|
| `order_id` | String (UUID) | Mã đơn hàng (join với `olist_orders_dataset`). |
| `order_item_id` | Integer | Số thứ tự mặt hàng trong đơn hàng đó (1, 2, 3...). |
| `product_id` | String (UUID) | Mã sản phẩm. |
| `seller_id` | String (UUID) | Mã người bán sản phẩm này. |
| `shipping_limit_date` | Datetime | **Hạn chót Seller phải bàn giao hàng cho đơn vị vận chuyển**. |
| `price` | Float (BRL) | Giá tiền của món hàng. |
| `freight_value` | Float (BRL) | Phí vận chuyển áp dụng cho món hàng đó. |

* **Vai trò xử lý khiếu nại**:
  - Tính tổng giá trị tiền hàng (`item_total_brl`) và tiền ship (`freight_total_brl`).
  - Phân định trách nhiệm giao trễ: So sánh `order_delivered_carrier_date` (ở file orders) với `shipping_limit_date`. Nếu bàn giao cho bên vận chuyển trễ hạn $\rightarrow$ Lỗi thuộc về **Seller**, ngược lại $\rightarrow$ Lỗi thuộc về **Carrier**.

---

### 3. `olist_order_payments_dataset.csv` (Dữ liệu Thanh toán)
* **Tác dụng**: Quản lý chi tiết các dòng thanh toán thực tế của khách cho đơn hàng.
* **Cấu trúc các cột**:

| Tên Cột | Kiểu Dữ Liệu | Giải Thích Ý Nghĩa |
|---|---|---|
| `order_id` | String (UUID) | Mã đơn hàng. |
| `payment_sequential` | Integer | Số thứ tự giao dịch thanh toán của đơn (1, 2...). |
| `payment_type` | String | Hình thức thanh toán (`credit_card`, `boleto`, `voucher`, `debit_card`). |
| `payment_installments` | Integer | Số kỳ trả góp (nếu dùng thẻ tín dụng). |
| `payment_value` | Float (BRL) | Số tiền thanh toán ở đợt này. |

* **Vai trò xử lý khiếu nại**:
  - Tính tổng tiền khách đã thanh toán (`payment_total_brl`).
  - Kiểm tra xem đơn có thanh toán chia làm nhiều đợt/nhiều thẻ hợp lệ không (`valid_split_payment` khi có $\ge 2$ record).
  - Tính toán số tiền đề xuất hoàn trả lại cho khách (`recommended_refund_brl`).

---

### 4. `olist_customers_dataset.csv` (Thông tin Khách hàng)
* **Tác dụng**: Quản lý thông tin địa lý và mã định danh duy nhất của khách hàng.
* **Cấu trúc các cột**:

| Tên Cột | Kiểu Dữ Liệu | Giải Thích Ý Nghĩa |
|---|---|---|
| `customer_id` | String (UUID) | Mã khách hàng riêng cho từng đơn mua. |
| `customer_unique_id` | String (UUID) | Mã định danh khách hàng duy nhất (1 khách có thể mua nhiều lần). |
| `customer_zip_code_prefix` | String/Number | Mã bưu chính khu vực sống của khách. |
| `customer_city` | String | Thành phố cư trú. |
| `customer_state` | String | Bang/Tỉnh cư trú (ví dụ: SP, RJ...). |

---

### 5. `olist_sellers_dataset.csv` (Thông tin Người bán)
* **Tác dụng**: Lưu vị trí hành chính của từng người bán trên sàn Olist.
* **Cấu trúc các cột**:

| Tên Cột | Kiểu Dữ Liệu | Giải Thích Ý Nghĩa |
|---|---|---|
| `seller_id` | String (UUID) | Mã định danh duy nhất của người bán. |
| `seller_zip_code_prefix` | String/Number | Mã bưu chính kho/cửa hàng người bán. |
| `seller_city` | String | Thành phố nơi người bán đặt kho. |
| `seller_state` | String | Bang nơi người bán hoạt động. |

---

### 6. `olist_products_dataset.csv` (Thông tin Sản phẩm)
* **Tác dụng**: Lưu thông tin vật lý, mô tả và danh mục sản phẩm.
* **Cấu trúc các cột**: `product_id`, `product_category_name`, `product_name_lenght`, `product_description_lenght`, `product_photos_qty`, `product_weight_g`, `product_length_cm`, `product_height_cm`, `product_width_cm`.

---

### 7. `olist_order_reviews_dataset.csv` (Đánh giá của Khách hàng)
* **Tác dụng**: Lưu điểm số trải nghiệm và ý kiến phản hồi sau khi nhận đơn hàng.
* **Cấu trúc các cột**: `review_id`, `order_id`, `review_score`, `review_comment_title`, `review_comment_message`, `review_creation_date`, `review_answer_timestamp`.

---

### 8. `olist_geolocation_dataset.csv` & `product_category_name_translation.csv`
* **`olist_geolocation_dataset.csv`**: Bản đồ tra cứu tọa độ kinh độ (`lat`) và vĩ độ (`lng`) theo mã bưu chính `geolocation_zip_code_prefix`.
* **`product_category_name_translation.csv`**: Bảng dịch tên ngành hàng từ tiếng Bồ Đào Nha (`product_category_name`) sang tiếng Anh (`product_category_name_english`).

---

## 🔗 Sơ Đồ Liên Kết Dữ Liệu Để Phân Tích Khiếu Nại (Dispute Flow)

```text
               Input Json Claim (claimed_order_id)
                                │
                                ▼
                   olist_orders_dataset.csv
             (Lấy order_status, mốc thời gian giao)
                                │
       ┌────────────────────────┴────────────────────────┐
       ▼                                                 ▼
olist_order_items_dataset.csv             olist_order_payments_dataset.csv
 (Lấy price, freight_value,                (Lấy payment_value, payment_type,
  seller_id, shipping_limit_date)           payment_sequential)
```
