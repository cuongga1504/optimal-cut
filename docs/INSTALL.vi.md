# Cài đặt Optimal Cut

[English](INSTALL.md) · [Tiếng Việt](INSTALL.vi.md) · [Giới thiệu](../README.vi.md)

## Yêu cầu và phạm vi cài

Cài Python **3.10+**, kiểm tra bằng `python --version` trên Windows hoặc
`python3 --version` trên macOS/Linux. Nếu chưa có, tải từ
[python.org](https://www.python.org/downloads/). Trên Windows có thể dùng
`py -3` thay cho `python`. Không cần thư viện pip, .NET hay API key.

Với Codex, chọn một thư mục cha:

| Phạm vi | Thư mục cha |
| --- | --- |
| Cá nhân | `~/.agents/skills/` |
| Một repository | `<repo>/.agents/skills/` |

Sau khi cài phải có `<thư-mục-cha>/optimal-cut/SKILL.md`. Nếu host đã nhận
bản cài ở vị trí khác, tiếp tục dùng bản đó để tránh trùng tên. Xem
[quy tắc nhận diện của Codex](https://learn.chatgpt.com/docs/build-skills).

## Cách A: clone bằng Git

Dùng lệnh trong [README](../README.vi.md#cài-vào-codex). Đích clone là toàn bộ
thư mục skill, không phải thư mục cha. Git từ chối ghi đè thư mục đã có nội
dung. Không cần build hoặc cài thêm package.

## Cách B: cài ZIP phát hành, không cần Git

Tải **optimal-cut.zip** tại [Releases](https://github.com/cuongga1504/optimal-cut/releases/latest).
Chọn đúng file đính kèm này; mục "Source code (zip)" tự sinh của GitHub có
tên thư mục ngoài khác. Gói phát hành đã chứa `optimal-cut/`, cần giải nén
vào **thư mục cha**.

Giả sử ZIP nằm trong `Downloads`, chạy PowerShell trên Windows:

```powershell
$archive = Join-Path $HOME "Downloads\optimal-cut.zip"
$skillsDir = Join-Path $HOME ".agents\skills"
$skillRoot = Join-Path $skillsDir "optimal-cut"
if (Test-Path -LiteralPath $skillRoot) { throw "optimal-cut đã tồn tại; hãy sao lưu trước khi cập nhật." }
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
Expand-Archive -LiteralPath $archive -DestinationPath $skillsDir
python "$skillRoot/scripts/optimal_cut.py" --help
```

Trên macOS/Linux:

```sh
(
  archive="$HOME/Downloads/optimal-cut.zip"
  skills_dir="$HOME/.agents/skills"
  skill_root="$skills_dir/optimal-cut"
  if [ -e "$skill_root" ]; then
    echo "optimal-cut đã tồn tại; hãy sao lưu trước khi cập nhật." >&2
    exit 1
  fi
  mkdir -p "$skills_dir" || exit 1
  python3 -m zipfile -e "$archive" "$skills_dir" || exit 1
  python3 "$skill_root/scripts/optimal_cut.py" --help
)
```

Thay thư mục cha nếu chỉ cài cho một repository. Kiểm tra đã có `SKILL.md`,
`scripts/`, `references/` và `assets/`. Tránh lồng thành
`optimal-cut/optimal-cut/`. Khởi động lại Codex nếu chưa nhận, rồi chọn qua
`/skills` hoặc `$optimal-cut` trong CLI/IDE.

## Chạy mẫu để xác nhận

Mở terminal **ngay trong thư mục optimal-cut đã cài**, chạy:

```text
python scripts/optimal_cut.py --help
python scripts/optimal_cut.py optimize --input assets/examples/job.json --output output/first-check
python scripts/optimal_cut.py validate --input output/first-check/job.json --result output/first-check/result.json
```

Trên macOS/Linux dùng `python3`. Thư mục kết quả phải mới hoặc đang trống;
đổi tên khi kiểm tra lại. Kết quả mong đợi: `complete`, đủ **8 chi tiết trên
1 tấm**, `valid: true`. Mở `output/first-check/report.pdf`.
PDF bắt đầu bằng đơn cắt và số ván cần dùng, tiếp theo là các trang sơ đồ lớn,
cuối cùng là chi tiết rớt, tức mảnh ván còn thừa sau cắt. Chi tiết yêu cầu
chưa xếp được được báo riêng ở phần tổng hợp. Khổ giấy mặc định A4; thêm `--paper-size a3`
vào lệnh optimize khi muốn in lớn trên A3. Chọn đúng khổ giấy khi in.

Muốn thử bộ lớn, thay đầu vào bằng `assets/examples/mdf-588.json` và chọn
thư mục kết quả mới: **588 chi tiết, 49 tấm, 1 mẫu, hiệu suất ván thô 91,7%**.

## Agent khác và quy trình tự cài

Giải nén đầy đủ vào thư mục agent truy cập được. Nếu ứng dụng hỗ trợ Agent
Skills, dùng vị trí nhận diện theo tài liệu của ứng dụng đó. Nếu không,
yêu cầu agent đọc `<skill-root>/SKILL.md` và các tài liệu được liên kết.
Host cần chạy được Python cục bộ để tính sơ đồ; chỉ tải một file Markdown
lên cuộc trò chuyện chưa cài được engine.

Agent được yêu cầu cài nên làm lần lượt:

1. Kiểm tra Python và xác định phạm vi cài từ yêu cầu hoặc môi trường.
2. Dùng repository này hoặc ZIP được cung cấp, giữ nguyên toàn bộ thư mục.
3. Kiểm tra bản cài hiện có trước khi chép; không âm thầm ghi đè.
4. Chạy `--help`, bài mẫu và `validate`; báo đường dẫn cài cùng kết quả.
5. Giải quyết đường dẫn tài nguyên theo thư mục skill, độc lập với cwd.

Với đơn cắt thật, thu thập đủ các trường bắt buộc trong
[SKILL.md](../SKILL.md) trước khi chạy. Dữ liệu mẫu không phải giá trị mặc
định cho dữ liệu người dùng bỏ trống. Nếu không có quyền thực thi, báo rõ
và cung cấp file đầu vào đã chuẩn bị, không nhận đã tối ưu thành công.

## Cập nhật và xử lý lỗi

- **Bản Git:** sao lưu chỉnh sửa riêng; chạy `git pull --ff-only` trong thư
  mục skill, rồi chạy lại bài mẫu. Xử lý chỉnh sửa cục bộ nếu Git từ chối cập nhật.
- **Bản ZIP:** chuyển bản cũ ra thư mục sao lưu ngoài vùng host quét skill,
  giải nén bản mới và kiểm tra lại.
- **Không thấy skill:** kiểm tra cấu trúc, phạm vi cài và trạng thái bật/tắt
  trong host; khởi động lại nếu cần.
- **Không tìm thấy Python:** kiểm tra PATH, thử `py -3`/`python3`, xác nhận từ 3.10.
- **Dữ liệu bị từ chối:** sửa trường CLI báo lỗi theo
  [định dạng dữ liệu](../references/input-output.md); không điền giá trị giả.
- **Thư mục đầu ra có file:** chọn thư mục mới, không xóa báo cáo cũ.
- **Kết quả partial:** xem `unplaced` trong `result.json`. Mã thoát 0 gồm cả
  kết quả complete và partial đã được kiểm tra.

Dành cho người duy trì, chạy từ thư mục gốc repository:

```text
python -m unittest discover -s tests -v
python scripts/package_skill.py --output dist/optimal-cut.zip
```

Chỉ thêm `--force` khi chủ động thay thế ZIP phát hành đã tồn tại.
