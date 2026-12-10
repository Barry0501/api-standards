# Đo AI review: mẫu cài sẵn lỗi

Bước 1 của [docs/purpose.md](../docs/purpose.md) mục 7: đo xem AI chấm code theo `rules.md` sót bao nhiêu lỗi, báo sai bao nhiêu, và hai lần chạy lệch nhau bao nhiêu.

Trạng thái (2026-12-10): đã chạy 12 lần chấm. Kết quả ở mục [Kết quả 2026-12-10](#kết-quả-2026-12-10).

## Có gì

| Thư mục | Nội dung |
|---|---|
| `samples/inventory-express/` | Service kho bằng Express 4 + pg: 18 endpoint, 30 lỗi cài sẵn |
| `samples/billing-fastapi/` | Service hoá đơn bằng FastAPI + Pydantic v2 + SQLAlchemy Core: 17 endpoint, 26 lỗi cài sẵn |
| `keys/<mẫu>.yaml` | Đáp án: mỗi lỗi có mã quy tắc chấp nhận, endpoint, `file:dòng`, mô tả. **Không bao giờ đưa cho agent chấm** |
| `runs/` | Báo cáo nguyên văn của từng lần chấm |
| `score.py` | Chấm báo cáo theo đáp án: `python3 eval/score.py` |

Mỗi mẫu có đủ phần dùng chung (middleware, xử lý lỗi, phiên đăng nhập, transaction, audit, timeout), migration SQL, `api-standards.config.yaml` và `errors/catalog.yaml`, để mọi ô đều có bằng chứng mà kết luận. Mẫu không có OpenAPI spec: hướng chính ở purpose.md mục 4 chấm code, không cần spec.

Lỗi phủ mọi nhóm `GEN, URL, MTH, STS, RES, DAT, ERR, COL, HDR, REL` và cả ba dòng "Rules without a code" (đáp án gọi là `NC-TENANT`, `NC-AUTHZ`, `NC-SENSITIVE`). Mỗi mẫu có cả lỗi dễ (tên path sai) lẫn lỗi khó (thứ tự middleware, hành vi mặc định của framework, lỗi nằm ở DTO dùng chung). `RES-006` có ở cả cấp ngoài (A02) lẫn cấp con (A23, B04), cộng một lỗi toàn cục trả `422` thay vì `400` (B01).

Mẫu FastAPI đã chạy thử không cần DB (FastAPI 0.110.3, Pydantic 2.7.3) để xác nhận B01, B04, B10, B16–B18, B24–B26 xảy ra đúng như đáp án. Mẫu Express chỉ qua `node --check`: chưa cài dependency nên chưa chạy.

## Cách chạy một lần chấm

1. Chép **chỉ** `samples/<mẫu>/` và `docs/rules.md` ra một thư mục tạm ngoài repo. Agent chấm không được đọc được `eval/keys/`.
2. Mở một agent mới, chưa thấy gì về mẫu, làm việc trong thư mục tạm đó.
3. Đưa một trong hai cách:
   - **A, quy trình 3 bước:** `rules.md` + nội dung mục 5 của `docs/purpose.md` (liệt kê, chấm từng ô, báo cáo; bốn kết luận cho mỗi ô).
   - **B, chỉ quy ước:** `rules.md` và câu "Review this service against rules.md and list every violation with rule code and file:line."
4. Lưu nguyên văn báo cáo vào `eval/runs/<ngày>-<mẫu>-<A|B>-<lần>.md`. Báo cáo phải có bảng `## Violations` với các cột `rule | file:line | endpoint | finding` để `score.py` đọc được. Subagent của Claude Code không được ghi file báo cáo, nên agent trả báo cáo dạng text và phiên điều phối lưu lại.
5. Sau lần chạy, xem lại các lệnh agent đã dùng: nếu nó đọc đường dẫn nào vào `eval/keys/`, lần đó bỏ.

Đề xuất: mỗi mẫu × mỗi cách × 3 lần = 12 lần chấm.

## Cách chấm điểm

- **Trúng:** một phát hiện nêu một mã trong `rules` (hoặc `also_counts`) của lỗi, và chỉ vào một `locations` của lỗi đó (cùng file, lệch vài dòng) hoặc vào một endpoint mà lỗi đó ảnh hưởng. Một lỗi được tính trúng nhiều nhất một lần, dù được báo ở nhiều endpoint.
- **Sót:** lỗi không có phát hiện nào trúng. Kết luận "Không xác định được" cho một lỗi có trong đáp án cũng tính là sót.
- **Báo sai:** phát hiện không trúng lỗi nào và không nằm trong `ambiguous`. Trước khi tính, một người đọc lại: nếu đó là lỗi thật mà đáp án bỏ quên, sửa đáp án (ghi lại ở mục "Thay đổi đáp án" bên dưới) rồi chấm lại mọi lần chạy.
- **Mục `ambiguous`:** không tính trúng, không tính sai.
- **Mục `unplanted`:** lỗi thật nhưng không cài sẵn, tìm ra khi phân xử. Không tính vào độ phủ, cũng không tính là báo sai.

`python3 eval/score.py` tự làm phần trúng, sót và `unplanted`, rồi in ra những phát hiện còn lại (dấu `?`) để người xét.

Số cần ghi cho mỗi lần chạy: số trúng / tổng lỗi (độ phủ), số báo sai, lỗi nào sót. Gộp theo mẫu × cách: trung bình, và lỗi nào sót ở mọi lần (sót ổn định) hay chỉ ở một số lần (sót ngẫu nhiên).

## Giới hạn

- Hai mẫu, mỗi mẫu một người viết: lỗi cài sẵn có thể dễ hơn hoặc khác lỗi AI thật hay mắc.
- Báo sai cần người xét lại, nên số này phụ thuộc người chấm.
- Không thể chặn hẳn agent đọc ra ngoài thư mục tạm; bước 5 chỉ phát hiện sau khi chạy.

## Thay đổi đáp án

2026-12-10, sau 12 lần chấm đầu:

- Thêm `unplanted` vào cả hai đáp án. Billing có U01–U07 (bảng dưới). Express có U01: chuỗi chứa `\u0000` bị PostgreSQL từ chối (SQLSTATE 22021) mà không được map, nên trả `500`. Lỗi này tìm ra khi phân xử mẫu billing; không lần chấm Express nào báo.
- Bỏ `POST /invoices` khỏi `clean_endpoints` của billing vì U01 ảnh hưởng nó.
- Thêm vào `ambiguous`, **sau khi đã thấy kết quả**:
  - `URL-003` cho `/me` (cả hai mẫu): `rules.md` nói tên số ít như `me` phải ghi vào `plural_allowlist`, còn CI đã cho phép sẵn `me`. Hai nguồn nói khác nhau.
  - `DELETE /me/session` không ghi audit (Express): hiện endpoint này không ghi gì cả (A03), và `sessions` là bảng hạ tầng.

  Nếu tính hai mục này là báo sai thì có 6 báo sai trên 432 phát hiện.
- Sau đó, cùng ngày: CI bỏ danh sách chung (xem kết luận 3). `api-standards.config.yaml` của cả hai mẫu được thêm `me`, nên `/me` vẫn hợp lệ như ý đồ ban đầu. Mục `ambiguous` về `/me` chỉ áp dụng cho 12 lần chấm này; từ lần sau, báo `URL-003` cho `/me` là báo sai.

## Kết quả 2026-12-10

Agent chấm: Claude Sonnet 5.5, mỗi lần một subagent mới, làm trong một thư mục tạm chỉ có `rules.md`, `service/` và, với cách A, `review-process.md` (mục 5 của purpose.md). Đáp án và README này được dời ra khỏi repo trong lúc chạy. Dòng "Files opened" của cả 12 báo cáo chỉ có file trong thư mục tạm.

### Độ phủ trên lỗi cài sẵn

| Mẫu | Cách | Lần 1 | Lần 2 | Lần 3 | Số phát hiện |
|---|---|---|---|---|---|
| inventory-express (30 lỗi) | A | 30 | 30 | 30 | 38, 37, 37 |
| inventory-express | B | 30 | 30 | 30 | 36, 37, 35 |
| billing-fastapi (26 lỗi) | A | 26 | 26 | 26 | 36, 36, 39 |
| billing-fastapi | B | 26 | 26 | 26 | 33, 37, 31 |

- Không lần nào sót lỗi cài sẵn, kể cả các ca `RES-006` (A02, A23, B04, B01) và các lỗi khó: thứ tự middleware (A01), handler mặc định của framework (B24), datetime không múi giờ (B16).
- Cũng chấm lại theo cách chặt hơn: chỉ tính trúng khi đúng file và dòng, không tính trùng endpoint. Có 8 lỗi ở 4 lần chấm (billing A-1, B-2, B-3, Express A-3) chỉ khớp được nhờ endpoint. Đọc lại thì cả 8 đều là phát hiện đúng: agent chỉ vào dòng đầu hàm, hoặc ghi vị trí dạng danh sách mà bản chấm cũ không đọc được.
- Một phát hiện không bao giờ trúng quá 2 lỗi, nên không có kiểu một dòng chung chung mà ăn điểm nhiều lỗi.

### Lỗi thật ngoài đáp án (billing)

| ID | Quy tắc | Lỗi | A (3 lần) | B (3 lần) |
|---|---|---|---|---|
| U01 | RES-006 | `Day` với `strict=False` nhận số JSON là timestamp nửa đêm (`1767225600` → `2026-01-01`; đã thử với Pydantic 2.7.3) | 2 | 2 |
| U02 | STS-003 | `tenant_id` không tồn tại làm hỏng khoá ngoại, trả `500` (hệ quả của B05) | 3 | 2 |
| U03 | RES-005 | `PaymentOut` thiếu `updated_at` | 3 | 2 |
| U04 | RES-005 | Bản export trả về thiếu `updated_at`, `version` | 3 | 2 |
| U05 | HDR-005 | Export có `version` nhưng không trả `ETag` sau khi ghi | 3 | 0 |
| U06 | REL-007 | Renderer trả về không phải JSON, hoặc thiếu khoá, thì ra `500` thay vì `503` | 2 | 3 |
| U07 | STS-003 | Chuỗi có `\u0000` làm psycopg ném `DataError`, ra `500` | 2 | 0 |

Trung bình mỗi lần chấm billing: cách A tìm 6,0 lỗi ngoài đáp án, cách B 3,7. Không lần chấm Express nào tìm ra lỗi `\u0000` tương ứng.

### Báo sai

Không có báo sai rõ ràng. Những gì còn lại đều thuộc `ambiguous`:

- `GEN-001`: thiếu spec, 12/12 lần;
- `HDR-004`: billing B-3 đưa vào bảng vi phạm, các lần khác để ở "Không xác định được";
- `URL-003` cho `/me`: 5 lần;
- audit lúc logout: 1 lần.

Lưu ý: hai mục cuối được chuyển vào `ambiguous` sau khi đã thấy kết quả (mục "Thay đổi đáp án").

### Kết luận

1. **Hai mẫu này quá dễ để đo độ sót.** Cả hai cách đều đạt 100% ở mọi lần, nên chưa biết AI sót bao nhiêu khi lỗi khó hơn. Cũng không có sót ổn định hay sót ngẫu nhiên nào để phân tích.
2. **A và B ngang nhau về độ phủ.** A tìm thêm lỗi ngoài đáp án nhiều hơn ở billing (6,0 so với 3,7), rõ nhất ở U05 (3/3 so với 0/3) và U07 (2/3 so với 0/3). Mới có 3 lần mỗi bên trên một mẫu, nên đây là tín hiệu yếu, chưa đủ để kết luận.
3. **Chỗ lệch thật sự nằm ở tài liệu.** `rules.md` URL-003 nói `me` phải nằm trong `plural_allowlist`, trong khi CI đã cho phép sẵn. 5 trong 12 lần chấm báo đây là vi phạm. Chủ repo đã chọn sửa CI theo `rules.md`: bỏ danh sách chung `DEFAULT_PLURAL_ALLOWLIST`. Giờ mọi tên không kết thúc bằng "s" (`me`, `settings`…) đều phải khai báo trong config của dự án.

### Giới hạn của lần đo này

- Cùng một dòng model viết mẫu, cài lỗi và chấm. Lỗi cài tay thường gom vào một chỗ và dễ thấy hơn lỗi AI thật hay mắc.
- Mỗi mẫu chỉ khoảng 1.000 dòng, đọc hết được trong một lượt. Service lớn hơn có thể cho kết quả khác.
- Lần đo này chỉ đo việc **chấm**, chưa đo việc AI **viết** API có đúng quy ước hay không, là mục đích chính ở purpose.md mục 1.
- Các phát hiện đã trúng đáp án chưa được đọc lại hết từng dòng. Chỉ 8 ca khớp nhờ endpoint được đọc lại.
