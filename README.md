# CV Scanner

Ứng dụng phân tích CV, trích xuất thông tin và đối chiếu CV với Job Description.

## Yêu cầu

- Python 3.11
- Git

## Khởi tạo môi trường

```bash
python -m venv .venv
```

Kích hoạt môi trường trên Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Cài đặt thư viện phục vụ phát triển:

```bash
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

Cài model spaCy dùng để nhận diện tên, tổ chức và địa điểm trong CV tiếng Anh:

```powershell
python -m spacy download en_core_web_sm
```

Tạo file biến môi trường cá nhân:

```powershell
Copy-Item .env.example .env
```

Để sử dụng tính năng **Nhận xét & góp ý CV bằng AI**, điền khóa Google Gemini API (tạo tại Google AI Studio) vào biến `GEMINI_API_KEY` trong file `.env`.

## Chạy ứng dụng

```bash
streamlit run app.py
```

## Xuất báo cáo PDF

Sau khi bấm **Phân tích CV**, dùng nút **Xuất báo cáo PDF** trong panel kết quả để tải báo cáo gồm điểm tổng, điểm từng thành phần và trạng thái các yêu cầu kỹ năng. Báo cáo được tạo trong bộ nhớ và không lưu lại trên máy chủ.

Font chữ trong báo cáo là Be Vietnam Pro, đặt tại `assets/fonts/` và được phân phối theo giấy phép SIL Open Font License (xem `assets/fonts/OFL.txt`).

## Kiểm tra trước khi tạo Pull Request

```bash
ruff check .
black --check .
```

## Quy trình làm việc

1. Cập nhật nhánh chính trước khi bắt đầu.
2. Tạo nhánh mới cho từng tính năng hoặc lỗi.
3. Không commit file `.env`, dữ liệu cá nhân, CV thật hoặc báo cáo được sinh ra.
4. Chạy lint và format check trước khi mở Pull Request.
5. Tạo Pull Request để thành viên khác review trước khi merge.

