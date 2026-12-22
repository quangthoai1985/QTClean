# Hướng dẫn sử dụng QTClean

## Mở ảnh

**Mở ảnh** (`Ctrl+O`), **Mở thư mục** (`Ctrl+Shift+O`) hoặc kéo thả vào cửa sổ. Nhận PNG, JPEG, WebP, BMP, TIFF.
Mở thư mục chỉ lấy ảnh ngay trong thư mục đó, không lấy thư mục con.

Lần mở app, model cần khoảng 10 giây để nạp. Góc dưới bên phải hiện **Model sẵn sàng** kèm thiết bị đang dùng.

## Tô vùng cần xoá

| Thao tác | Cách làm |
|---|---|
| Tô | Chuột trái |
| Tẩy | Chuột phải, hoặc chọn **Tẩy** (`E`); quay lại **Tô** (`B`) |
| Cỡ brush | Thanh trượt, ô số, hoặc `[` `]` |
| Thu phóng | Lăn chuột; **Vừa khung** (`Ctrl+0`) |
| Kéo ảnh | Giữ chuột giữa, hoặc giữ `Space` rồi kéo |
| Hoàn tác / làm lại | `Ctrl+Z` / `Ctrl+Y` |

Phần đỏ là bạn tô. Viền cam là 3 px app tự nới thêm, để không còn viền của vật.

**Mẹo để kết quả sạch**
- Tô **rộng hơn vật vài pixel**, kể cả quầng sáng và bóng đổ của nó.
- Nhiều vật ở xa nhau có thể tô cùng lúc, app xử lý riêng từng vùng.
- Không cần tô rộng quá: càng rộng, model càng phải tự đoán nhiều.

## Xoá và lưu

1. **Xoá đối tượng** (`Enter`).
2. Giữ nút **Giữ để xem ảnh gốc** để so sánh.
3. Chưa ưng: hoàn tác hoặc tô thêm rồi xoá lại. Mỗi lần xoá đều tính từ ảnh gốc.
4. **Lưu PNG** (`Ctrl+S`).

Kết quả chưa lưu sẽ mất khi chuyển sang ảnh khác (vùng tô thì vẫn còn). Vùng tô mất khi đóng app.

## Tuỳ chọn

**Nền trong suốt** (chỉ áp dụng cho ảnh có nền trong suốt)
- **Tự động** (mặc định): xung quanh trong suốt thì vùng xoá trong suốt, xung quanh đặc thì lấp đặc.
- **Giữ nguyên:** không đổi độ trong suốt, chỉ lấp màu.
- **Xoá thành trong suốt:** vùng tô thành lỗ trong suốt.

**Chất lượng**
- **Cao** (mặc định): chạy model 4 lần mỗi vùng, khoảng 1 giây trên GTX 1660.
- **Nhanh:** 1 lần, khoảng 0,3 giây. Khác biệt thường khó nhận ra bằng mắt.

Máy chạy bằng CPU chậm hơn nhiều: khoảng 8 giây mỗi vùng ở chế độ Cao, 2 giây ở chế độ Nhanh. Nên chọn
**Nhanh** khi xử lý nhiều ảnh.

## Xử lý hàng loạt

**Mỗi ảnh một chỗ:** tô lần lượt từng ảnh (ảnh đã tô có dấu ● trong danh sách), rồi bấm **Xử lý tất cả**.

**Cùng một chỗ** (logo, dấu ngày): tô trên một ảnh, đánh dấu **Dùng vùng tô này cho mọi ảnh**, bấm
**Xử lý tất cả**. Vùng tô được neo theo góc ảnh gần nó nhất, nên ảnh khác kích thước vẫn đúng vị trí nếu logo
cách góc cùng khoảng. Ảnh nhỏ tới mức vùng tô rơi ra ngoài sẽ được báo bỏ qua.

Trong danh sách: ✓ đã lưu, ✕ có lỗi. Lỗi ở một ảnh không làm dừng các ảnh khác. Bấm **Dừng** để huỷ phần còn
lại; ảnh đã xong vẫn được giữ.

## Nơi lưu

Mặc định: thư mục con `QTClean` cạnh ảnh gốc. Đổi bằng **Thư mục xuất…**. App không bao giờ ghi đè: tệp trùng tên
được đặt thành `ten (2).png`, `ten (3).png`…

## Khi gặp trục trặc

| Hiện tượng | Cách xử lý |
|---|---|
| Góc dưới ghi **CPU** dù máy có GPU | Cập nhật driver đồ hoạ. App vẫn chạy được, chỉ chậm hơn |
| Vùng xoá bị nhoè | Vùng quá lớn; chia nhỏ và xoá từng phần |
| Còn viền mờ của vật | Tô rộng thêm vài pixel rồi xoá lại |
| App báo lỗi | Gửi kèm tệp `%LOCALAPPDATA%\QTClean\qtclean.log` khi tạo [issue](https://github.com/quangthoai1985/QTClean/issues) |
