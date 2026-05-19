<p align="center">
  <img src="assets/icon.png" alt="ScreenshotSNIP" width="96">
</p>

<h1 align="center">ScreenshotSNIP</h1>

<p align="center">
  Công cụ chụp màn hình nhẹ cho Windows — chụp, chỉnh sửa và lưu trong vài giây.
</p>

---

## Tính năng

- **Chụp vùng chọn** — kéo chuột để chọn vùng bất kỳ
- **Chụp tự do** — vẽ hình bất kỳ để chụp
- **Chụp cửa sổ** — click để chụp một cửa sổ cụ thể
- **Chụp toàn màn hình** — chụp toàn bộ màn hình ngay lập tức
- **Trình chỉnh sửa tích hợp** — cắt, vẽ, thêm mũi tên, chữ, làm mờ, tô sáng
- **Phím tắt toàn cục** — chụp từ bất cứ đâu mà không cần chuyển cửa sổ
- **Khay hệ thống** — chạy ngầm, không chiếm taskbar
- **Tự động lưu** — ảnh được lưu tự động với tên tùy chỉnh
- **Tích hợp clipboard** — đường dẫn file tự động copy vào clipboard sau khi lưu

## Phím tắt mặc định

| Chức năng | Phím tắt |
|-----------|----------|
| Chụp vùng chọn | `Ctrl+Shift+S` |
| Chụp tự do | `Ctrl+Shift+F` |
| Chụp cửa sổ | `Ctrl+Shift+W` |
| Chụp toàn màn hình | `Print Screen` |

Tất cả phím tắt đều có thể tùy chỉnh trong Cài đặt.

## Cài đặt

### Yêu cầu

- Windows 10/11
- Python 3.10+

### Từ mã nguồn

```bash
git clone https://github.com/tnguyenbk/ScreenshotSNIP.git
cd ScreenshotSNIP
pip install PyQt5 Pillow keyboard pywin32
python main.py
```

### File thực thi có sẵn

Tải `ScreenshotSNIP.exe` từ [Releases](https://github.com/tnguyenbk/ScreenshotSNIP/releases) và chạy — không cần cài đặt.

## Sử dụng

1. Chạy `main.py` hoặc file `.exe` — ứng dụng khởi động ở khay hệ thống
2. Dùng phím tắt hoặc click chuột phải vào icon ở khay hệ thống để chụp
3. Chọn vùng cần chụp, sau đó chỉnh sửa hoặc tự động lưu
4. Đường dẫn file ảnh được tự động copy vào clipboard

## Tùy chỉnh

Click chuột phải vào icon ở khay hệ thống → **Settings** để cấu hình:

- Thư mục lưu và định dạng ảnh (PNG/JPG/BMP)
- Mẫu tên file với `{date}`, `{time}`, `{counter}`
- Hành động sau khi chụp: tự động lưu, mở trình chỉnh sửa, hoặc cả hai
- Phím tắt tùy chỉnh
- Khởi động cùng Windows

## Build

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --icon=assets/icon.ico --name=ScreenshotSNIP main.py
```

File thực thi sẽ nằm trong thư mục `dist/`.

## Giấy phép

MIT
