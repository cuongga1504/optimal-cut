# Optimal Cut

[English](README.md) · [Tiếng Việt](README.vi.md)

**Từ danh sách chi tiết đến sơ đồ cắt đã được kiểm tra, ngay trong AI agent.**

Optimal Cut là bộ Agent Skill kèm engine Python độc lập để tối ưu cắt hình
chữ nhật. Engine xét nguyên liệu, thớ gỗ, tồn kho, mạch cưa và xén cạnh, rồi
xuất JSON, sơ đồ SVG và báo cáo HTML mở offline. Thuật toán được viết lại từ
[SDK Cut2dx](https://github.com/cuongga1504/Cut2dx).

![Báo cáo cắt 588 chi tiết: 49 tấm và một mẫu lặp](docs/images/report-desktop.png)

## Chức năng

- **Guillotine:** cắt xuyên suốt cho máy cưa panel, hỗ trợ lặp mẫu cắt.
- **Nested:** xếp hình chữ nhật bằng MaxRects cho quy trình nesting.
- **Multi-Stages:** cắt dải và cắt ngang, có lựa chọn hướng cắt.
- Kiểm tra hình học, thớ, nguyên liệu, số lượng kho, trim và mạch cưa trước khi xuất.
- Hỏi lại thông tin đơn cắt còn thiếu, không tự điền giá trị thay người dùng.
- Chạy bằng **Python 3.10+**, chỉ dùng thư viện chuẩn; không cần .NET hay API key.

## Cài vào Codex

Cần Git và Python 3.10+. Chọn **một** vị trí cài để tránh trùng skill.
Nếu đã có thư mục `optimal-cut`, sao lưu trước khi cập nhật.

### Cài đặt chỉ bằng một lệnh

Chạy lệnh tương ứng với hệ điều hành. Git tự tạo các thư mục cha và cài đầy
đủ skill vào `~/.agents/skills/optimal-cut`. Git từ chối ghi đè thư mục đã
có nội dung.

**Windows — PowerShell**

```powershell
git clone https://github.com/cuongga1504/optimal-cut.git "$HOME/.agents/skills/optimal-cut"
```

**macOS / Linux**

```sh
git clone https://github.com/cuongga1504/optimal-cut.git "$HOME/.agents/skills/optimal-cut"
```

Cài đặt hoàn tất khi lệnh trên thành công. Có thể kiểm tra thêm CLI bằng
`python "$HOME/.agents/skills/optimal-cut/scripts/optimal_cut.py" --help` trên
Windows, hoặc dùng `python3` với cùng đường dẫn trên macOS/Linux.

Codex tự nhận skill cục bộ; khởi động lại nếu chưa thấy. Để chỉ dùng trong
một repository, thay đích bằng `<repo>/.agents/skills/optimal-cut`.
Xem [hướng dẫn cài đầy đủ](docs/INSTALL.vi.md) để cài từ ZIP, kiểm tra,
cập nhật hoặc dùng với agent khác. Đường dẫn cài theo
[tài liệu Codex](https://learn.chatgpt.com/docs/build-skills).

## Gọi agent

```text
Dùng $optimal-cut lập sơ đồ cắt từ danh sách của tôi.
Hỏi lại toàn bộ thông tin bắt buộc còn thiếu trước khi chạy.
```

Agent cần đủ dữ liệu sau cho **từng dòng**:

| Nhóm | Thông tin bắt buộc |
| --- | --- |
| Chi tiết | Dài, rộng, số lượng, thớ gỗ, nguyên liệu |
| Ván kho | Dài, rộng, số lượng tồn, nguyên liệu, thớ gỗ, trim trên/trái/dưới/phải |
| Thông số cắt | Phương pháp cắt và mạch cưa |

Cần xác nhận đơn vị và chuẩn hóa sang mm. Trim hoặc mạch cưa bằng 0 là hợp
lệ khi người dùng nêu rõ; bỏ trống không có nghĩa là 0. Xem
[định dạng dữ liệu](references/input-output.md) để biết mã thớ gỗ, cột CSV
và thông số nâng cao.

## Chạy trực tiếp không cần agent

Tại thư mục gốc repository, dùng thư mục kết quả mới hoặc đang trống:

```sh
python scripts/optimal_cut.py optimize --input assets/examples/job.json --output output/demo
python scripts/optimal_cut.py validate --input output/demo/job.json --result output/demo/result.json
```

Trên macOS/Linux dùng `python3`. Mở `output/demo/report.html` bằng trình duyệt.
Ví dụ nhỏ xếp đủ **8 chi tiết trên 1 tấm**. Engine cũng nhận dữ liệu CSV.

## Kết quả minh họa

Ảnh được chụp từ kết quả engine chạy thật. Bộ MDF mẫu xếp đủ **588 / 588
chi tiết trên 49 tấm**, dùng **1 mẫu cắt lặp** và đạt **91,7% hiệu suất theo
diện tích ván thô**. Các con số này thuộc bộ dữ liệu mẫu, không phải cam kết
cho mọi đơn cắt.

| Sơ đồ của bộ 588 chi tiết | Báo cáo ở kích thước mobile |
| --- | --- |
| ![Mẫu cắt MDF được lặp lại](docs/images/layout-mdf.png) | ![Báo cáo cắt thật xem trên mobile](docs/images/report-mobile.png) |

- [Dữ liệu 588 chi tiết](assets/examples/mdf-588.json)
- [Báo cáo HTML mẫu](docs/examples/mdf-588/report.html) — mở cục bộ sau khi clone/tải về.
- [Sơ đồ vector SVG](docs/examples/mdf-588/layout-001.svg)

## Dành cho agent khác và người đóng góp

Agent có quyền đọc file và chạy Python có thể nạp [SKILL.md](SKILL.md), giải
quyết đường dẫn theo thư mục skill rồi gọi CLI. Nếu ứng dụng không tự nhận
Agent Skills, cần yêu cầu agent đọc file hướng dẫn này trực tiếp.

```sh
python -m unittest discover -s tests -v
python scripts/package_skill.py --output dist/optimal-cut.zip
```

CI kiểm tra Windows, macOS, Linux trên Python 3.10 và 3.14.
Đọc thêm [nguồn gốc thuật toán](references/algorithms.md) và
[quy tắc xác thực](references/validation.md).

Engine dùng heuristic, không chứng minh tối ưu toàn cục. CLI thành công vẫn
có thể trả trạng thái `partial`; luôn kiểm tra chi tiết chưa xếp. V1 hỗ trợ
hình chữ nhật kích thước nguyên mm và hình học mạch cưa 0,1 mm; chưa đọc XLSX
hoặc sinh mã máy. Nội dung báo cáo hiện dùng tiếng Anh; tài liệu có hai bản
tiếng Anh và tiếng Việt.
