# api-standards: mục đích, hiện trạng, việc tiếp theo

Cập nhật ngày 2026-12-09. Đây là tài liệu thiết kế duy nhất của repo; các bản thiết kế khác đã bỏ (xem mục 8).

## 1. Mục đích

**Mọi API do AI viết đều tuân theo bộ quy ước REST của chúng ta** ([rules.md](rules.md)).

Thứ được chấm là API mà client thực sự gọi, không phải tài liệu hay các bước đã đi qua.

Câu hỏi để xét một tính năng mới của repo:

> Nó có làm giảm số vi phạm quy ước trong API do AI viết không?

Viết spec trước không phải mục đích. Repo không đi giải quyết thứ tự làm việc.

## 2. Repo có gì

| Phần | Nội dung |
|---|---|
| Quy ước | [rules.md](rules.md): 56 quy tắc. [AGENTS.md](../AGENTS.md) là bản tóm tắt cho AI, [CLAUDE.md](../CLAUDE.md) là quy trình bắt buộc khi Claude Code viết API |
| Nhóm quy tắc | `rules/registry.yaml`: 40 quy tắc nhóm 1 (luôn chặn), 11 nhóm 2 (chặn trừ khi có ngoại lệ được duyệt), 5 nhóm 3 (khuyến nghị) |
| Ai quét quy tắc | Dòng `Scan:` trong `rules.md`: 26 `CI`, 18 `CI + AI`, 12 `AI` |
| Máy kiểm | `scripts/check.py` (cổng chặn) và `scripts/local_check.py` (chạy một lệnh ở máy). Chỉ kiểm **spec OpenAPI**: 43 quy tắc có luật Spectral, kèm mã lỗi, migration, ngoại lệ, bản sao được quản lý, và báo cáo HTML/JSON có gợi ý cách sửa (`rules/fixes.yaml`) |
| Dùng trong repo service | Plugin Claude Code với 4 skill (`setup`, `api-workflow`, `check`, `runtime-report`), workflow CI dùng lại được (`api-checks.yml`: job `contract` chạy `check.py`, job `migrations` chạy `check_migrations.py`; mọi đầu vào lấy từ file config), các file mẫu trong `docs/` |
| Probe và báo cáo runtime | `scripts/probe_lib.py` (ghi lại request và response, kiểm những gì response nào cũng phải có), `examples/probe_example.py` (ví dụ cho một service, phải sửa theo service khác), `scripts/runtime_report.py` (sinh trang HTML: tổng quan rồi từng module; mặc định tiếng Anh, `--lang vi` cho tiếng Việt), skill `runtime-report`. Đây là bản xem cho người, không phải cổng chặn |
| Mẫu | `examples/orders.openapi.yaml` (đúng), `examples/bad.openapi.yaml` (cố tình sai), `schemas/v1/common.yaml`, `errors/catalog.yaml` |

Kiểm thử của chính repo: 8 test Node cho luật Spectral, 122 test Python chạy qua và 1 bị bỏ qua (kiểm tra bản phát hành, chỉ chạy khi HEAD có tag `v*`), cộng `self-test.yml` và `api-checks.yml` trên GitHub (chưa chạy với bản hiện tại). Máy chưa có pytest hệ thống: chạy bằng một venv riêng có `pytest` và `pyyaml`.

## 3. Máy kiểm làm được gì và không làm được gì

| Máy làm | Máy không làm |
|---|---|
| Đọc spec và chấm 43 quy tắc | Đọc code của service |
| Kiểm mã lỗi trong spec với catalog | Gọi API đang chạy (việc này do probe riêng làm, xem phần 2) |
| Kiểm cột audit trong migration | Chạy test của dự án |
| Kiểm ngoại lệ và bản sao được quản lý | So code với spec |

**Bằng chứng (2026-12-08):** một server nhận mảng thay cho object (`[[...],"a1",null]` thay vì `{...}`, cả ở cấp ngoài lẫn object con) được kiểm với spec mẫu đúng. Kết quả `PASS`, exit 0. Cùng server đó trả `200` dạng text trong khi spec đòi `201` JSON, vẫn `PASS`.

**Probe runtime (2026-12-09):** chạy thử trên một backend thật (40 API, 10 module, 1421 kiểm tra, database dùng một lần). Probe không thấy lỗi mảng-thay-object ở server đó, và thấy những chỗ spec không nói: tiền trả về là số trần (DAT-005), key viết hoa trong `by_status` (DAT-001), field `_at` chứa `"23:59"` (DAT-002). Nó vẫn không đọc code, nên transaction, audit, tenant, timeout và DTO vẫn thuộc review tay. Mới thử trên một dự án.

Vì vậy mọi thứ liên quan đến code, hành vi lúc chạy và việc code có khớp spec đều dựa vào review tay: 30 quy tắc `AI` hoặc `CI + AI`, cộng phần "Rules without a code" (tenant, phân quyền, dữ liệu nhạy cảm).

## 4. Hướng đã chọn: AI đọc code và chấm theo `rules.md`

| Quyết định | Tại sao |
|---|---|
| Không cần OpenAPI spec | Mục đích không đòi spec. Nhiều dự án chỉ có code. Spec không gắn với code thì chấm nó không nói gì về code |
| Không phụ thuộc ngôn ngữ | Đổi ngôn ngữ thì cách kiểm vẫn dùng được |
| Máy kiểm spec giữ nguyên, không mở rộng thêm | Chưa có số đo cho thấy mở rộng đáng công |

Cái giá: AI có thể bỏ sót, và hai lần chạy có thể ra kết quả khác nhau. Đây không phải bảo đảm tuyệt đối.

**Thử một lần (2026-12-08):** một agent mới, không được gợi ý, review đoạn code nhận mảng và nêu được lỗi ở mức "có khả năng". Giới hạn: chỉ một lần; câu hỏi có nhắc "khác spec" và đưa kèm spec. Chưa phải số đo.

## 5. Quy trình: 3 bước

```text
code ──> [1. Liệt kê] ──> [2. Chấm] ──> [3. Báo cáo] ──> sửa ──> chạy lại
```

| Bước | Làm gì | Tại sao | Đầu ra |
|---|---|---|---|
| 1. Liệt kê | Tìm mọi route (kể cả khai báo gián tiếp) và phần dùng chung: middleware, xử lý lỗi, xác thực | Endpoint không được liệt kê thì không bao giờ được chấm | Danh sách endpoint kèm `file:dòng` |
| 2. Chấm | Với mỗi endpoint, đi từng nhóm `GEN, URL, MTH, STS, RES, DAT, ERR, COL, HDR, REL` và phần "không có mã" | Bắt buộc kết luận từng ô để AI không lặng lẽ bỏ qua nhóm nào | Kết luận từng ô, kèm bằng chứng |
| 3. Báo cáo | Gom vi phạm, chỉ cách sửa, nêu phần chưa kiểm được | Người sửa cần biết sửa gì, người duyệt cần biết phần nào chưa kiểm | Kết luận chung |

Bốn kết luận cho mỗi ô:

| Kết luận | Khi nào |
|---|---|
| Đạt | Đã đọc code liên quan và thấy đúng |
| Vi phạm | Chỉ được mã quy tắc và `file:dòng` |
| Không áp dụng | Quy tắc không liên quan tới endpoint này |
| Không xác định được | Code không đủ để kết luận (thiếu thông tin không được tính là đạt) |

Kết luận chung: **Không đạt** nếu còn vi phạm; **Chưa rõ** nếu hết vi phạm nhưng còn ô không xác định được; **Đạt** khi không còn cả hai. Mọi nhóm đều tính (kể cả nhóm 3), trừ khi đã có ngoại lệ được duyệt.

### Ví dụ

```js
// src/routes/orders.js
1  router.get("/orders/:id/delete", requireSession, async (req, res) => {
2    try {
3      await db.query("DELETE FROM orders WHERE id = $1", [req.params.id]);
4      res.json({ success: true });
5    } catch (err) {
6      res.json({ success: false, message: err.message });
7    }
8  });
```

Giả định: `src/app.js` chỉ gắn `express.json()` và router; `requireSession` đọc cookie `__Host-session` và không kiểm tra `Origin`.

| Nhóm | Kết luận | Bằng chứng |
|---|---|---|
| `URL` | Vi phạm `URL-004`, `URL-005` | `orders.js:1`: path có `delete`; tham số tên `id` |
| `MTH` | Vi phạm `MTH-002`, `MTH-006` | `orders.js:1,3`: `GET` xoá dữ liệu; `orders.js:4`: trả `200` có body |
| `STS` | Vi phạm `STS-001` | `orders.js:6`: lỗi trả `200` |
| `ERR` | Vi phạm `ERR-001`, `ERR-004` | `orders.js:6`: sai định dạng lỗi; lộ `err.message` |
| `HDR` | Vi phạm `HDR-001`, `HDR-003` | `app.js`, `auth.js`: không đặt `X-Request-Id`, không kiểm `Origin` |
| `HDR` | Không xác định được: `HDR-005` | Không thấy bảng `orders` có cột `version` hay không |
| `REL` | Vi phạm `REL-002`, `REL-003` | `orders.js:3`: không ghi audit; xoá cứng |
| `DAT`, `COL` | Không áp dụng | Không có field dữ liệu, không phải danh sách |

Báo cáo: `KHÔNG ĐẠT`; mỗi vi phạm kèm cách sửa (ví dụ đổi thành `DELETE /orders/{order_id}` trả `204`); cuối cùng là "Chưa xác định: `HDR-005` (cần schema của bảng orders)".

### Nguyên tắc

- **Người chấm không phải người viết:** dùng một agent mới, chưa thấy quá trình viết code.
- **Không có bằng chứng thì không kết luận**, cả đạt lẫn vi phạm.
- **Không tự hạ chuẩn:** AI không sửa quy ước hay tự thêm ngoại lệ để cho qua.

### Sau khi sửa

Chạy lại cả 3 bước cho phần đã đổi. Đổi phần dùng chung thì chấm lại mọi endpoint dùng nó.

## 6. Vấn đề đã biết

| # | Vấn đề | Mức chắc chắn |
|---|---|---|
| 1 | **Quy tắc về dạng body đã có (`RES-006`, 2026-12-09) nhưng chỉ do AI review kiểm.** Máy không kiểm được: spec không nói server làm gì khi nhận mảng thay object. Chưa biết AI review có bắt được ca này đều đặn không | Quy tắc: đã thêm. Khả năng bắt: chưa đo |
| 2 | **Đã sửa (2026-12-09): CI chấm khác máy cá nhân.** Lỗi cũ: ngoại lệ viết theo mẫu (`api:paths./...`) bị `check_exceptions.py` chặn vì nó so với đường dẫn không có tiền tố `api:`; bước mã lỗi không truyền `--shared-catalog` nên mã dùng chung như `FORBIDDEN` bị báo `ERR-002`; CI không chạy `check.py`. Cách sửa: workflow chạy chính `check.py` với file config, nên không còn cổng thứ hai; `check_exceptions.py` bị xoá, `test_plugin.py` có test giữ cho workflow và file mẫu không lệch nhau. Đã chạy `check.py` trên một repo service thử: ngoại lệ theo mẫu được chấp nhận. Chưa chạy workflow thật trên GitHub | Đã kiểm trên máy |
| 3 | **Đã sửa (2026-12-09):** `AGENTS.md` cấm tiền tố version trong URL nhưng `rules.md` không có quy tắc đó, các luật Spectral bỏ qua đoạn `v1`, và `bad.openapi.yaml` dùng `/v1/...` mà canary không báo. Đã bỏ câu đó khỏi `AGENTS.md` (khi hai bản lệch nhau thì `rules.md` đúng). Nếu muốn cấm tiền tố version, cần thêm quy tắc, luật Spectral và sửa các mẫu | Đã đối chiếu |
| 4 | Nhiều chỗ còn nói "spec trước": `CLAUDE.md`, `AGENTS.md`, các skill, mô tả plugin, `README.md`, `scripts/init.py`, `scripts/check.py` và 12 quy tắc viết theo spec (`GEN-001`, `GEN-002`, `MTH-001`, `STS-002`, `DAT-003`, `DAT-008`, `COL-001`, `COL-003`, `HDR-002`, `HDR-003`, `HDR-004`, `HDR-006`). Chưa sửa: phải theo hướng chính ở mục 4 và 7 | Đã đối chiếu |

## 7. Chưa biết và việc tiếp theo

**Chưa đo:** AI có công cụ của repo viết ít vi phạm hơn AI chỉ đọc `rules.md` bao nhiêu; AI review sót và báo sai bao nhiêu; skill review có bị bỏ qua khi không bắt buộc. Chưa có tổ chức nào ngoài chúng ta cần dùng repo.

Thứ tự đề xuất:

1. **Đo.** Cài sẵn lỗi vào vài mẫu (ít nhất hai ngôn ngữ), cho AI chấm nhiều lần theo 3 bước, đếm lỗi sót và báo sai. Mẫu phải có ca mảng thay object (cấp ngoài và cấp con) để thử `RES-006`. So với AI chỉ có `rules.md`. Đã chạy lần đầu (2026-12-10, [eval/README.md](../eval/README.md#kết-quả-2026-12-10)) với 12 lần chấm: 2 mẫu (Express 30 lỗi, FastAPI 26 lỗi) × 2 cách × 3 lần. Kết quả:
   - Cả hai cách bắt đủ 100% lỗi cài sẵn ở mọi lần, kể cả `RES-006`. Mẫu quá dễ nên chưa đo được độ sót, cũng chưa phân biệt được A với B.
   - Ở mẫu FastAPI, cách A tìm thêm nhiều lỗi thật ngoài đáp án hơn cách B (trung bình 6,0 so với 3,7). Đây mới là tín hiệu yếu.
   - Không có báo sai rõ ràng. Riêng URL-003 cho `/me` bị báo 5 lần vì `rules.md` và CI nói khác nhau. Đã sửa CI cho khớp `rules.md`: bỏ danh sách chung, nên mọi tên không kết thúc bằng "s" (kể cả `me`) đều phải khai báo trong `plural_allowlist`.
   - Chưa đo phần AI **viết** API.
2. ~~Sửa hai lỗi CI (vấn đề 2).~~ Xong 2026-12-09.
3. ~~Sửa chỗ lệch tài liệu về tiền tố version (vấn đề 3).~~ Xong 2026-12-09.
4. **Quyết hướng chính** sau khi có số đo, rồi sửa các chỗ còn nói "spec trước" (vấn đề 4) cho khớp. Máy kiểm spec giữ hay bỏ cũng quyết ở đây.
5. **Viết skill cho 3 bước** nếu số đo cho thấy đáng làm.

## 8. Đã bỏ

Ngày 2026-12-09 hai bản thiết kế mở rộng được bỏ khỏi repo vì không phục vụ mục đích ở mục 1 và dựa trên máy kiểm spec vốn bỏ lọt code sai:

- baseline cho dự án đã có API cũ (ghi nợ cũ để bật CI);
- dùng chung cho nhiều tổ chức (hồ sơ quy ước, override).

Chưa có tổ chức nào cần cả hai. Làm lại khi có người dùng thật và có số đo ở mục 7.
