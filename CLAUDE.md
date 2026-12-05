# Quy ước thiết kế API

Dự án này chứa bộ quy ước REST API và công cụ kiểm tra. Mục tiêu: mọi API do AI viết đều tuân theo quy ước.

@AGENTS.md

## Khi viết hoặc sửa một API

Làm đủ các bước, không bỏ bước nào kể cả với thay đổi nhỏ.

1. **Đọc toàn bộ [docs/rules.md](docs/rules.md)** trước khi viết. Phần tóm tắt trong `AGENTS.md` không thay thế được; khi hai bên khác nhau thì `rules.md` đúng.
2. **Viết spec OpenAPI 3.1 trước, code sau.** Làm theo mẫu [examples/orders.openapi.yaml](examples/orders.openapi.yaml). Schema dùng chung lấy bằng `$ref` từ `schemas/v1/common.yaml`, không định nghĩa lại. Mã lỗi chung nằm ở `errors/catalog.yaml`.
3. **Chạy kiểm tra** và sửa cho tới khi exit 0:
   ```bash
   python3 scripts/local_check.py --spec <đường dẫn spec>
   ```
   Exit 2 (`INCOMPLETE`) nghĩa là có bước không chạy được: không được coi là đạt, hãy báo người dùng. Dòng `NOT RUN` cũng phải nêu trong báo cáo.
4. **Tự rà phần máy không kiểm** theo `rules.md`:
   - mọi quy tắc ghi `AI` hoặc `CI + AI`;
   - các quy tắc ghi `CI` mà lệnh trên không kiểm: `GEN-003`, `STS-003`, `ERR-003`, `ERR-005`, `HDR-006`, `REL-007`;
   - mục "Rules without a code" (tenant, phân quyền, dữ liệu nhạy cảm).
5. **Báo cáo:** kết quả lệnh kiểm tra, các quy tắc đã tự rà, và chỗ nào chưa tuân thủ.

Lưu ý:
- Coi `SHOULD` là bắt buộc. Muốn làm khác thì hỏi người dùng trước; không tự thêm ngoại lệ.
- Không sửa quy ước, schema chung hay công cụ kiểm tra để spec của mình qua được.
- Lệnh kiểm tra không thấy hết hành vi lúc chạy. Hành vi lúc chạy (cookie, `Origin`, transaction, audit, phân quyền) phải tự rà và viết test.

Trong dự án này, đường dẫn là `schemas/v1/common.yaml` và `scripts/check.py`. Các đường dẫn trong `AGENTS.md` (`api/common.yaml`, `<api-standards>/...`) áp dụng cho repo của service.
