# api-design-standard

Bộ quy ước REST API và công cụ kiểm tra spec, để AI viết API tuân theo quy ước.

## Thành phần

| Đường dẫn | Nội dung |
|---|---|
| `CLAUDE.md` | Quy trình bắt buộc cho Claude Code khi viết API |
| `AGENTS.md` | Tóm tắt quy ước cho AI và lập trình viên |
| `docs/rules.md` | Nội dung quy tắc, bản chuẩn |
| `docs/Bộ quy ước API backend.md` | Kiến thức nền và các quyết định |
| `rules/registry.yaml` | Nhóm của từng quy tắc (1: chặn, 2: cần ngoại lệ, 3: khuyến nghị) |
| `schemas/v1/common.yaml` | Schema dùng chung |
| `examples/` | Spec mẫu đúng và spec cố ý sai |
| `errors/catalog.yaml` | Mã lỗi dùng chung |
| `scripts/`, `spectral/` | Công cụ kiểm tra |
| `docs/*.example*`, `docs/pull_request_template.md` | File mẫu cho repo của service |

## Kiểm tra một spec

```bash
python3 scripts/check.py --spec <đường dẫn spec> --stage spec
```

Exit code: 0 đạt, 1 có vi phạm, 2 lỗi cấu hình hoặc công cụ. Cần python3, node, npm và git. Lần chạy đầu trên máy mới sẽ tải Spectral về `~/.cache/api-standards/`.

Tên session cookie mặc định là `session`; đổi bằng `session_cookie_name` trong `api-standards.config.yaml` (mẫu: `docs/api-standards.config.example.yaml`).

## Dùng cho repo của một service

Từ thư mục gốc của service:

```bash
python3 <đường dẫn dự án này>/scripts/sync_copies.py --write --repo <owner>/api-standards --ref <phiên bản>
```

Lệnh tạo `api/common.yaml`, `AGENTS.md`, PR template và CODEOWNERS. Với Claude Code, thêm vào `CLAUDE.md` của service dòng `@AGENTS.md`.

## Chạy toàn bộ kiểm tra ở máy

Từ thư mục gốc của service:

```bash
python3 <đường dẫn dự án này>/scripts/local_check.py
```

| Bước | Chạy khi | Cần cài |
|---|---|---|
| spec | luôn chạy | node, npm |
| ast-grep | có code Rust trong `src/` | `cargo install ast-grep --locked` |
| error codes | có `src/` | |
| migrations | có `migrations/` | |
| tests | có `Cargo.toml` (`cargo test`) | Rust |
| contract | có `--url` và biến `CONTRACT_TEST_SESSION` | `pip install "schemathesis>=4,<5"` |

`--spec <file>` chỉ định spec (bước spec khi đó chỉ kiểm quy tắc spec). Exit code: 0 đạt, 1 có vi phạm, 2 có bước không chạy được. Lệnh này không chặn merge; việc đó là của CI.

## CI (hard gate)

| File | Vai trò |
|---|---|
| `.github/workflows/api-checks.yml` | Workflow dùng chung, repo của service gọi tới (mẫu: `docs/service-ci.example.yml`) |
| `.github/workflows/self-test.yml` | Kiểm tra chính dự án này |
| `ast-grep/`, `contract_checks/`, `crates/` | Quét code Rust, contract test, thư viện Rust |

CI chỉ chặn merge khi các job được đặt làm **required check** trong branch protection (áp dụng cả với admin).

## Chạy test của công cụ

```bash
node --test spectral/test/rules.test.mjs
```

```bash
python3 -m pytest scripts/ -q
```

## Chưa được kiểm tra tự động

- Quy tắc ghi `Scan: AI`.
- Hành vi lúc chạy: thuộc tính cookie, kiểm tra `Origin`, transaction, audit, phân quyền theo đối tượng.
