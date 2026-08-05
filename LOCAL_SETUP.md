# Chạy FileFlow bằng model local dưới 10B

## Lựa chọn khuyến nghị

| Model | Parameters | Dung lượng Ollama gần đúng | Khi nên chọn |
|---|---:|---:|---|
| `qwen3:8b` | 8.19B | 5.2 GB | Khuyến nghị; structured output, đa ngôn ngữ và agent tốt |
| `llama3.1:8b` | 8B | 4.9 GB | Lựa chọn ổn định, context dài |
| `mistral:7b` | 7.25B | 4.4 GB | Nhanh, phù hợp máy tầm trung |
| `gemma3:4b` | 4.3B | 3.3 GB | Máy ít RAM/VRAM |
| `phi4-mini:3.8b` | 3.84B | 2.5 GB | Nhẹ nhất, ưu tiên tốc độ |

Không dùng tag mơ hồ như `gemma3:latest` nếu chưa kiểm tra kích thước. Không dùng `gemma3:12b`, `qwen3:14b`, `llama3.1:70b` hoặc model lớn hơn vì vi phạm giới hạn lab.

## Cài và chạy Ollama

Sau khi cài Ollama, tải một model. Mặc định của dự án:

```powershell
ollama pull qwen3:8b
ollama serve
```

Ở terminal khác, kiểm tra kết nối:

```powershell
python -m fileflow check-model --model qwen3:8b
```

## Chạy 50 case chính thức

Đặt đủ `EC_001.json` đến `EC_050.json` trong `input/`, sau đó chạy:

```powershell
python -m fileflow run --model qwen3:8b --llm-mode required
python -m fileflow validate
python -m fileflow package --zip submission_output.zip
```

Đổi model bằng tham số `--model`, ví dụ:

```powershell
ollama pull gemma3:4b
python -m fileflow run --model gemma3:4b --llm-mode required
```

Nếu Ollama chạy trên máy khác trong LAN, chỉ endpoint được đặt qua biến môi trường; tên model vẫn nằm trong source và metadata:

```powershell
$env:OLLAMA_BASE_URL = "http://192.168.1.10:11434"
python -m fileflow run --model qwen3:8b --llm-mode required
```

## Chế độ phát triển

Chế độ dưới đây chỉ dùng cho test hoặc debug, không dùng để tạo trace nộp bài:

```powershell
python -m fileflow run --allow-partial --llm-mode off
python -m fileflow run --allow-partial --llm-mode optional
```

Chạy test không cần Ollama:

```powershell
python -m unittest discover -v
```

## Artifact sau khi chạy

- `output/EC_001.json` ... `output/EC_050.json`
- `logging/trace.jsonl`
- `logging/metadata.json`
- `submission_output.zip`, chỉ chứa đúng 50 JSON

