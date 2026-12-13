# AutoSubtitle – Tự động tạo và ghép phụ đề video

## Cách chạy nhanh trên Windows

1. Mở thư mục dự án và nhấp đúp **`run.bat`**. Nếu ứng dụng đã mở và báo **Đang theo dõi**, chuyển thẳng sang bước 2.
2. Chép một hoặc nhiều video có lời nói (`.mp4`, `.mov`, `.avi`, `.mkv`) trực tiếp vào thư mục `input`.
3. Chờ trạng thái **Hoàn tất**, rồi chọn **Mở thư mục kết quả**. Trong `output`, bạn sẽ thấy video đã ghép chữ (`.mp4`), phụ đề có mốc thời gian (`.srt`) và lời thoại (`.txt`).

Giữ ứng dụng mở để tự động xử lý video tiếp theo. Nếu đã nhấn **Dừng Automation**, chọn **Bật Automation** để tiếp tục.

**Chạy bằng PowerShell.** Trong File Explorer, mở thư mục chứa `run.bat`, gõ `powershell` vào thanh địa chỉ rồi nhấn Enter. Chạy lệnh sau thay cho thao tác nhấp đúp.

```powershell
.\run.bat
```

Nếu đây là lần đầu chạy trên máy mới, xem [hướng dẫn cài đặt](#hướng-dẫn-triển-khai-trên-windows).

## Giới thiệu và mục đích dự án

AutoSubtitle là ứng dụng Windows được xây dựng cho Nhiệm vụ 14 của học kỳ doanh nghiệp. Dự án tập trung vào việc tự động tạo và ghép phụ đề tiếng Việt cho nhiều video trên máy tính cá nhân.

### Bài toán thực tế

Khi chuẩn bị một loạt video hướng dẫn, người biên tập thường phải nghe lại từng đoạn, chép lời, đặt thời điểm hiện chữ rồi xuất từng video. Nếu các bản ghi được gửi đến vào nhiều thời điểm, người biên tập còn phải kiểm tra thư mục và lặp lại quy trình mỗi khi nhận thêm tệp.

Với AutoSubtitle, người biên tập chỉ cần mở ứng dụng một lần và lưu các bản ghi vào thư mục đầu vào. Trong lúc video đầu tiên đang được xử lý, người dùng vẫn có thể thêm video tiếp theo. Khi hoàn tất, người biên tập có thể tập trung kiểm tra thuật ngữ, tên riêng và độ chính xác của lời thoại.

### Từ video gốc đến phụ đề

**Tiếp nhận video.** Watchdog theo dõi thư mục input. Ứng dụng chờ tệp ổn định ít nhất hai giây và kiểm tra xem chương trình khác còn ghi dữ liệu hay không. Mỗi lần ứng dụng chỉ xử lý một video để hạn chế tải cho CPU.

**Nhận diện lời nói.** FFmpeg tách âm thanh và chuyển về một kênh với tần số lấy mẫu 16 kHz. Faster-Whisper dùng mô hình base để nhận diện lời nói và xác định thời điểm của từng từ. Mô hình chạy trên CPU tại máy, không cần khóa API.

**Chia câu và ghép chữ.** Ứng dụng nhóm các từ theo khoảng nghỉ, thời lượng và độ dài dòng. FFmpeg ghép chữ trắng viền đen vào video mới. Người dùng vẫn giữ được bản gốc để chỉnh sửa hoặc sử dụng cho mục đích khác.

**Ghi nhận kết quả.** Ứng dụng lưu lịch sử trong SQLite và so sánh nội dung tệp bằng mã SHA-256. Nhờ đó, một video đã hoàn tất sẽ được bỏ qua ngay cả khi đổi tên. Nếu một tệp bị hỏng, ứng dụng ghi lỗi và tiếp tục với video kế tiếp.

### Ví dụ sử dụng kết quả

Với video giới thiệu giờ mở cửa thư viện, người xem có thể đọc phụ đề ngay trên MP4 khi tắt âm thanh. Người biên tập dùng SRT để tìm đúng thời điểm xuất hiện của từng câu hoặc mở TXT để tra nhanh nội dung thông báo.

## Hướng dẫn triển khai trên Windows

### Cài đặt lần đầu

1. Cài Python 64 bit có Tcl/Tk và chọn **Add Python to PATH**. Dự án đã được kiểm thử với Python 3.13.9. Mở PowerShell và chạy `python --version` để kiểm tra.
2. Nếu tải dự án dạng ZIP, giải nén trước khi chạy. Mở thư mục chứa `app.py`, `engine.py`, `requirements.txt` và `run.bat`.
3. Chạy `run.bat` theo hướng dẫn ở đầu trang. Tập lệnh tự tạo môi trường `.venv` và cài các thư viện, bao gồm FFmpeg qua `imageio-ffmpeg`. Giữ kết nối mạng đến khi ứng dụng tải xong mô hình nhận diện ở lần xử lý đầu tiên.

### Cài đặt và chạy thủ công bằng PowerShell

Nếu muốn chạy trực tiếp bằng Python, mở PowerShell trong thư mục dự án. Khi chưa có `.venv`, chạy lần lượt các lệnh sau.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 app.py
```

Từ lần sau, chỉ cần chạy lệnh cuối hoặc nhấp đúp `run.bat`. Khi cửa sổ hiển thị **Đang theo dõi**, ứng dụng đã sẵn sàng nhận video.

![Hình 1. Giao diện sẵn sàng nhận video trong thư mục input.](docs/lan-hai.png)

### Thiết lập và kiểm tra sau khi cài đặt

**Đổi cấu hình.** Nhấn Dừng Automation, chờ tệp hiện tại xử lý xong rồi chọn thư mục đầu vào và đầu ra khác nhau. Chọn Tiếng Việt hoặc Tự nhận diện, đặt cỡ chữ và nhấn Bật Automation.

**Thử với một video mới.** Ví dụ, với mau03.mkv, hãy tìm mau03_sub.mp4, mau03_sub.srt và mau03_sub.txt trong output. Mở MP4 để đối chiếu chữ với lời nói. Chỉnh riêng SRT sẽ không thay đổi chữ đã ghép vào MP4.

**Nếu video thất bại**, xem logs/automation.log để tìm nguyên nhân. Kiểm tra tệp có âm thanh và mô hình đã tải đủ, sau đó dừng và bật lại Automation để thử lại.

## Hình ảnh minh chứng

Bộ thử gồm ba video dài khoảng 11 giây dùng giọng tổng hợp Microsoft An, một tệp AVI hỏng và một bản sao đổi tên.

![Hình 2. Hàng đợi trong lượt kiểm tra bổ sung với cùng bộ tệp thử.](docs/ket-qua.png)

![Hình 3. Phụ đề trên video mau03_sub.mp4 tại giây 5,6.](docs/mau03_sub.png)

## Kết luận

Sau một lần bật, ứng dụng xử lý ba video thêm vào ở các thời điểm khác nhau, xuất đủ chín tệp, bỏ qua bản trùng và tiếp tục sau lỗi.

Sáu đoạn phụ đề trên ba mẫu xuất hiện sớm tối đa khoảng 0,07 giây so với thời điểm phát tiếng đo bằng FFmpeg. Người dùng vẫn cần rà lại nội dung trước khi phát hành. Ở hình 3, mô hình nhận nhầm “thẻ sinh viên” thành “thể sinh viên”.

## Liên kết GitHub

[https://github.com/thanhnhunghuynhthi/AUTOSUBTITLE_AUTOMATION](https://github.com/thanhnhunghuynhthi/AUTOSUBTITLE_AUTOMATION)

[Tải báo cáo Word](docs/AutoSubtitle-Nhiem-vu-14.docx)
