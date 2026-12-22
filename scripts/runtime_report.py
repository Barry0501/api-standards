#!/usr/bin/env python3
"""Build the runtime report: one self-contained HTML page that joins what a probe saw on the running API with what the
spec check found, grouped by module (OpenAPI tag), with an overview page first.

    python3 scripts/runtime_report.py --probe probe-result.json --spec path/to/openapi.yaml [--lang vi] [--out report.html]

The probe result comes from a probe written with scripts/probe_lib.py (see examples/probe_example.py). The spec
findings come from `check.py --format json`; without --findings this script runs the spec stage itself.

Language: English by default. `--lang vi` gives Vietnamese. Texts of the OpenAPI file (tag descriptions) and the probe
(details of a failed check) are shown as written.

The report never changes a verdict. It is a view for people: nothing in it is a gate.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)

import argparse  # noqa: E402
import collections  # noqa: E402
import datetime  # noqa: E402
import html  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402

import yaml  # noqa: E402

import project_config  # noqa: E402

STANDARDS = toolchain.STANDARDS
DEFAULT_OUT = ".api-standards/runtime-report.html"
METHODS = ["get", "post", "put", "patch", "delete"]

# ---------------------------------------------------------------------------------------------------- texts
T = {
    "en": {
        "default_title": "API runtime report",
        "lang": "en",
        "generated": "{date} · {requests} requests sent · {checks} runtime checks",
        "probe_box": ("<b>What is a probe?</b> A script that plays the tester: it sends real requests to the running API, "
                      "valid ones and deliberately invalid ones (an array where an object is documented, a foreign Origin, "
                      "<code>page_size=51</code>), and compares each response with the rules in <code>rules.md</code>. "
                      "It only looks from outside and does not read the code. This report joins two sources: "
                      "<b>runtime</b> (the probe calling the real API) and <b>spec</b> (the check that reads the OpenAPI file)."),
        "overview": "Overview", "modules": "Modules", "module": "Module", "apis": "APIs",
        "k_apis": "APIs in the spec", "k_modules": "modules", "k_ok": "APIs passed", "k_review": "to review", "k_bad": "failed",
        "k_untested": "not tested", "k_checks": "runtime checks", "k_pass": "passed", "k_fail": "failed", "k_suspect": "suspected",
        "k_skip": "could not test", "k_spec": "spec findings", "k_api": "API",
        "assess_h": "Summary",
        "a_checks": "{fail} of {total} runtime checks failed and {warn} are suspected ({skip} could not be tested).",
        "a_errors": "{ok} of {total} error responses had the standard error body, with a <code>trace_id</code> equal to <code>X-Request-Id</code>.",
        "a_no5xx": "No request was answered with a 5xx status.",
        "a_5xx": "{n} responses were 5xx: bad input must never cause a 500 (STS-003).",
        "a_shape": "{ok} of {total} body-shape cases (array, string, null or wrong nested type where an object is documented) were answered with 400.",
        "a_rules_bad": "Rules that failed at runtime: {rules}.",
        "a_rules_spec": "Rules with findings in the spec: {rules}.",
        "a_untested": "{n} APIs were never called: {list}.",
        "a_notrun": "Not checked by a probe (needs the code or the database): transactions, audit trail, tenant isolation, timeouts, DTOs.",
        "by_module_h": "By module", "by_module_hint": "Open a module to see each of its APIs.",
        "th_module": "Module", "th_api": "APIs", "th_result": "Result by API", "th_rt": "Runtime checks", "th_spec": "Spec findings", "th_verdict": "Verdict",
        "n_failed": "{n} failed", "bar_line": "{ok} passed · {warn} to review · {bad} failed · {un} not tested",
        "heat_h": "Rule map by module",
        "heat_hint": "One cell is one rule in one module. Green: passed. Yellow: a suspected case. Red: failed (at runtime, in the spec or in the review). Grey: nothing checked it. Hover a cell for the numbers.",
        "t_passed": "{n} passed", "t_failed": "{n} failed", "t_spec": "{n} spec findings", "t_suspect": "suspected", "t_none": "no case",
        "fix_h": "What to fix ({n})", "fix_none": "Nothing to fix.",
        "p_runtime": "Runtime", "p_spec": "Spec", "p_where": "In", "p_module": "Module", "p_fix": "How to fix", "p_more": " and {n} more APIs",
        "p_example": "Example: {x}", "p_spec_n": "{x}{more}", "p_more_spec": " (+{n} more)",
        "p_suspect": "Only suspected cases: a person has to decide whether this is a real violation.",
        "p_nofix": "See the rule in docs/rules.md.",
        "by_rule_h": "By rule",
        "by_rule_hint": "Runtime is the number of probe checks. Spec is the number of findings of the spec check. An asterisk on RES-006 marks cases that could not be tested because permission (403) is checked before the body is read.",
        "th_code": "Code", "th_rule": "Rule", "th_note": "Note",
        "r_pass": "{n} passed", "r_fail": "{n} failed", "r_suspect": "{n} suspected", "r_nocheck": "not checked", "r_points": "{n} findings",
        "st_ok": "Passed", "st_review": "To review", "st_bad": "Failed", "st_untested": "Not tested", "st_partial": "Partly passed", "st_fail_short": "Failed",
        "f_all": "All", "f_bad": "Failed", "f_review": "To review", "f_ok": "Passed", "f_untested": "Not tested",
        "mod_fix_h": "To fix in this module ({n})",
        "mod_apis_h": "APIs ({n})",
        "h_runtime": "Runtime checks (the running API)", "h_spec": "Spec checks (OpenAPI)", "calls": "Calls ({n})",
        "none_yet": "None.", "no_spec_issue": "No findings.", "no_calls": "No calls.",
        "as_none": "The probe never called this API.",
        "as_calls": "The probe made {calls} calls and {checks} checks: {ok} passed, {bad} failed.",
        "as_bad": "Failed: {list}.", "as_spec": "The spec check reported {n} findings.",
        "skip_note": "Permission (403) is checked before the body is read, so these cases prove nothing about the body.",
        "sent": "Sent", "received": "Received", "session_yes": "with a session", "session_no": "no session",
        "origin": "Origin: {o}", "no_origin": "no Origin sent", "via": "via schema",
        "th_checks": "Rule", "th_what": "What", "th_res": "Result",
        "res_pass": "{n} passed", "res_fail": "{n} failed", "res_suspect": "{n} suspected", "res_skip": "{n} could not be tested",
        "outside_spec": "(route outside the spec)",
        "h_review": "Independent review (reads the code)", "rv_cells": "Chapters graded FAIL: {list}.",
        "rv_none": "The review did not list this API.", "rv_ok": "The review found nothing wrong here.",
        "th_rv": "Review", "k_rv": "review findings", "t_review": "{n} review findings",
        "as_noprobe": "No probe result in this run: the API was not called.",
        "st_nospec": "No spec", "f_nospec": "No spec", "k_nospec": "routes without a spec",
        "as_nospec": "The code serves this route, but no spec describes it, so nothing here checked it: write it in the spec first (GEN-001).",
        "nospec_line": "{n} routes without a spec",
        "footer": "Generated {date} by scripts/runtime_report.py. The probe ran against a running instance; the spec check ran on {spec}.",
        "np": {
            "spec": "Only visible in the spec.", "code": "Needs the code.", "db": "Needs the database.",
            "diff": "Needs the released version (git).", "case": "Needs a field-by-field comparison after the write.",
            "enum": "Enum values in responses are not checked.", "null": "Needs to know which fields may be null.",
            "no_put": "The API declares no PUT.", "no_delete": "The API declares no DELETE.", "no_cursor": "The API declares no cursor pagination.",
            "no_async": "The API declares no long-running task (202).", "partial": "Only some cases are probed.",
            "gen001": "About spec and code matching. A probe measures behaviour and does not read the code.",
            "txn": "Needs the code, or a failure injected midway.",
        },
    },
    "vi": {
        "default_title": "Báo cáo kiểm API đang chạy",
        "lang": "vi",
        "generated": "{date} · {requests} request đã gửi · {checks} kiểm tra runtime",
        "probe_box": ("<b>Probe là gì?</b> Là một script đóng vai người kiểm thử: nó gửi request thật vào API đang chạy, cả request đúng "
                      "lẫn request cố ý sai (mảng thay cho object, Origin lạ, <code>page_size=51</code>), rồi đối chiếu response với các "
                      "quy tắc trong <code>rules.md</code>. Nó chỉ nhìn từ bên ngoài, không đọc code. Báo cáo ghép hai nguồn: "
                      "<b>runtime</b> (probe gọi API thật) và <b>spec</b> (bộ kiểm đọc file OpenAPI)."),
        "overview": "Tổng quan", "modules": "Module", "module": "Module", "apis": "API",
        "k_apis": "API trong spec", "k_modules": "module", "k_ok": "API đạt", "k_review": "cần xem", "k_bad": "sai",
        "k_untested": "chưa kiểm", "k_checks": "kiểm tra runtime", "k_pass": "đạt", "k_fail": "sai", "k_suspect": "nghi ngờ",
        "k_skip": "chưa kiểm được", "k_spec": "điểm sai ở spec", "k_api": "API",
        "assess_h": "Đánh giá chung",
        "a_checks": "{fail} trên {total} kiểm tra runtime sai, {warn} nghi ngờ ({skip} chưa kiểm được).",
        "a_errors": "{ok} trên {total} response lỗi đúng định dạng chuẩn, với <code>trace_id</code> khớp <code>X-Request-Id</code>.",
        "a_no5xx": "Không có request nào bị trả 5xx.",
        "a_5xx": "{n} response là 5xx: đầu vào sai không bao giờ được gây 500 (STS-003).",
        "a_shape": "{ok} trên {total} ca sai dạng body (mảng, chuỗi, null hoặc sai kiểu ở field con thay cho object) được trả 400.",
        "a_rules_bad": "Quy tắc sai ở runtime: {rules}.",
        "a_rules_spec": "Quy tắc có điểm sai ở spec: {rules}.",
        "a_untested": "{n} API chưa được gọi lần nào: {list}.",
        "a_notrun": "Probe không kiểm được (cần đọc code hoặc database): transaction, audit, tenant, timeout, DTO.",
        "by_module_h": "Theo module", "by_module_hint": "Mở một module để xem từng API của nó.",
        "th_module": "Module", "th_api": "API", "th_result": "Kết quả theo API", "th_rt": "Kiểm tra runtime", "th_spec": "Điểm sai ở spec", "th_verdict": "Kết luận",
        "n_failed": "{n} sai", "bar_line": "{ok} đạt · {warn} cần xem · {bad} sai · {un} chưa kiểm",
        "heat_h": "Bản đồ quy tắc theo module",
        "heat_hint": "Mỗi ô là một quy tắc ở một module. Xanh: đạt. Vàng: có ca nghi ngờ. Đỏ: sai (ở runtime, trong spec hoặc trong review). Xám: chưa có gì kiểm. Rê chuột vào ô để xem số liệu.",
        "t_passed": "{n} đạt", "t_failed": "{n} sai", "t_spec": "{n} điểm ở spec", "t_suspect": "nghi ngờ", "t_none": "không có ca",
        "fix_h": "Những điều cần sửa ({n})", "fix_none": "Không có gì cần sửa.",
        "p_runtime": "Runtime", "p_spec": "Spec", "p_where": "Ở", "p_module": "Module", "p_fix": "Cách sửa", "p_more": " và {n} API khác",
        "p_example": "Ví dụ: {x}", "p_spec_n": "{x}{more}", "p_more_spec": " (+{n} điểm nữa)",
        "p_suspect": "Chỉ có ca nghi ngờ: cần người quyết định đây có thật là vi phạm không.",
        "p_nofix": "Xem quy tắc trong docs/rules.md.",
        "by_rule_h": "Theo từng quy tắc",
        "by_rule_hint": "Runtime là số kiểm tra của probe. Spec là số điểm bộ kiểm spec báo. Dấu * ở RES-006 là ca chưa kiểm được vì quyền (403) được kiểm trước khi đọc body.",
        "th_code": "Mã", "th_rule": "Quy tắc", "th_note": "Ghi chú",
        "r_pass": "{n} đạt", "r_fail": "{n} sai", "r_suspect": "{n} nghi ngờ", "r_nocheck": "không kiểm", "r_points": "{n} điểm",
        "st_ok": "Đạt", "st_review": "Cần xem", "st_bad": "Sai", "st_untested": "Chưa kiểm", "st_partial": "Đạt một phần", "st_fail_short": "Sai",
        "f_all": "Tất cả", "f_bad": "Sai", "f_review": "Cần xem", "f_ok": "Đạt", "f_untested": "Chưa kiểm",
        "mod_fix_h": "Cần sửa trong module này ({n})",
        "mod_apis_h": "Các API ({n})",
        "h_runtime": "Kiểm tra runtime (API đang chạy)", "h_spec": "Kiểm spec (OpenAPI)", "calls": "Các lần gọi ({n})",
        "none_yet": "Chưa có.", "no_spec_issue": "Không có lỗi.", "no_calls": "Không có lần gọi nào.",
        "as_none": "Probe chưa gọi API này lần nào.",
        "as_calls": "Probe gọi {calls} lần, {checks} kiểm tra: {ok} đạt, {bad} sai.",
        "as_bad": "Sai ở: {list}.", "as_spec": "Kiểm spec báo {n} điểm cần xem.",
        "skip_note": "Quyền (403) được kiểm trước khi đọc body, nên các ca này không chứng minh được gì về body.",
        "sent": "Gửi đi", "received": "Nhận về", "session_yes": "có phiên đăng nhập", "session_no": "không có phiên",
        "origin": "Origin: {o}", "no_origin": "không gửi Origin", "via": "qua schema",
        "th_checks": "Quy tắc", "th_what": "Nội dung", "th_res": "Kết quả",
        "res_pass": "{n} đạt", "res_fail": "{n} sai", "res_suspect": "{n} nghi ngờ", "res_skip": "{n} chưa kiểm được",
        "outside_spec": "(route ngoài spec)",
        "h_review": "Review độc lập (đọc code)", "rv_cells": "Các chương bị chấm FAIL: {list}.",
        "rv_none": "Review không liệt kê API này.", "rv_ok": "Review không thấy lỗi nào ở đây.",
        "th_rv": "Review", "k_rv": "lỗi từ review", "t_review": "{n} lỗi từ review",
        "as_noprobe": "Lần chạy này không có kết quả probe: API chưa được gọi.",
        "st_nospec": "Chưa có spec", "f_nospec": "Chưa có spec", "k_nospec": "route chưa có spec",
        "as_nospec": "Code có phục vụ route này nhưng chưa spec nào mô tả nó, nên chưa có gì kiểm nó: viết nó vào spec trước (GEN-001).",
        "nospec_line": "{n} route chưa có spec",
        "footer": "Sinh ngày {date} bằng scripts/runtime_report.py. Probe chạy vào một instance đang chạy; kiểm spec chạy trên {spec}.",
        "np": {
            "spec": "Chỉ nhìn thấy trong spec.", "code": "Cần đọc code.", "db": "Cần đọc database.",
            "diff": "Cần so với bản đã phát hành (git).", "case": "Cần so sánh từng field sau khi ghi.",
            "enum": "Chưa kiểm enum trong response.", "null": "Cần biết field nào được phép null.",
            "no_put": "API không khai báo PUT.", "no_delete": "API không khai báo DELETE.", "no_cursor": "API không khai báo phân trang cursor.",
            "no_async": "API không khai báo tác vụ dài (202).", "partial": "Probe mới kiểm một số ca.",
            "gen001": "Về spec và code khớp nhau. Probe đo hành vi, không đọc code.",
            "txn": "Cần đọc code, hoặc gây lỗi giữa chừng.",
        },
    },
}

# Rule titles in Vietnamese (the English titles come from rules/registry.yaml).
VI_RULES = {
    "GEN-001": "Có spec OpenAPI và code khớp spec", "GEN-002": "Dùng schema chung qua $ref", "GEN-003": "Response đi qua DTO, không trả thẳng entity",
    "URL-001": "URL bắt đầu bằng phiên bản chính (/v1)",
    "URL-002": "URL chữ thường, nối bằng gạch ngang", "URL-003": "Tài nguyên là danh từ số nhiều", "URL-004": "Không có động từ CRUD trong URL",
    "URL-005": "Tham số path/query dạng snake_case", "URL-006": "Không có / cuối và không có đuôi .json",
    "URL-007": "Hành động ngoài CRUD là POST /<tài nguyên>/{id}/<động từ>", "URL-008": "Lồng tối đa 2 cấp",
    "MTH-001": "Chỉ 5 method chuẩn", "MTH-002": "GET không đổi dữ liệu và không có body", "MTH-003": "POST tạo mới trả 201",
    "MTH-004": "PATCH cho cập nhật một phần (Merge Patch)", "MTH-005": "PUT chỉ để thay thế toàn bộ", "MTH-006": "DELETE trả 204",
    "STS-001": "Lỗi không bao giờ trả 2xx", "STS-002": "Chỉ dùng mã trong bảng, đúng nghĩa", "STS-003": "Đầu vào sai không bao giờ gây 500",
    "RES-001": "Response bọc trong data, top level chỉ có data/pagination/error", "RES-002": "List có data và pagination",
    "RES-004": "Request body không bọc trong data", "RES-005": "Sau khi ghi, trả object ở trạng thái mới",
    "RES-006": "Body chỉ nhận đúng dạng JSON đã khai báo (mảng không thay được object)",
    "RES-007": "Request body có giới hạn kích thước (quá giới hạn trả 413)",
    "DAT-001": "Tên field snake_case", "DAT-002": "Thời điểm là RFC 3339 UTC", "DAT-003": "Ngày không giờ là YYYY-MM-DD",
    "DAT-004": "Tên field thời gian kết thúc bằng _at/_date", "DAT-005": "Tiền là {amount (số nguyên), currency}", "DAT-006": "ID là chuỗi",
    "DAT-007": "Enum là chuỗi UPPER_SNAKE_CASE", "DAT-008": "Rỗng là null, list rỗng là []",
    "ERR-001": "Định dạng lỗi chuẩn", "ERR-002": "Mã lỗi UPPER_SNAKE_CASE, có trong catalog", "ERR-003": "Mã lỗi không đổi nghĩa, không bị xóa",
    "ERR-004": "message không lộ chi tiết kỹ thuật", "ERR-005": "trace_id bằng X-Request-Id", "ERR-006": "details chỉ rõ field sai",
    "COL-001": "Mọi list có phân trang (page_size ≤ 50, mặc định 10)", "COL-002": "Cấu trúc pagination", "COL-003": "Sắp xếp bằng sort=-field",
    "COL-004": "Phân trang cursor", "COL-005": "Lọc bằng tham số đặt theo tên field",
    "HDR-001": "X-Request-Id trên mọi response", "HDR-002": "Content-Type JSON UTF-8", "HDR-003": "Đăng nhập: cookie phiên cho trình duyệt, bearer token cho client khác",
    "HDR-004": "Idempotency-Key cho ghi quan trọng", "HDR-005": "ETag và If-Match (khóa lạc quan)", "HDR-006": "Không cache dữ liệu người dùng",
    "HDR-007": "Location, Retry-After, Deprecation và Sunset", "HDR-008": "Header tùy biến",
    "REL-001": "Transaction cho ghi nhiều bước", "REL-002": "Audit trail cho ghi", "REL-003": "Xóa mềm", "REL-006": "Tác vụ dài trả 202 + job",
    "REL-007": "Timeout cho mọi lời gọi ra ngoài",
}

# Rules a probe cannot test, with the key of the reason in T[lang]["np"]. Computed ones are added in build().
NOT_PROBEABLE = {
    "GEN-001": "gen001", "GEN-002": "spec", "GEN-003": "code", "URL-001": "spec", "URL-002": "spec", "URL-003": "spec", "URL-004": "spec", "URL-005": "spec",
    "URL-006": "spec", "URL-007": "spec", "URL-008": "spec", "MTH-001": "spec", "MTH-004": "case", "DAT-004": "spec", "DAT-007": "enum",
    "DAT-008": "null", "ERR-003": "diff", "ERR-006": "partial", "HDR-007": "partial", "HDR-004": "partial", "HDR-008": "spec",
    "REL-001": "txn", "REL-002": "db", "REL-003": "db", "REL-007": "code",
}

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--ink:#1c2330;--mut:#667085;--line:#e4e7ec;--ok:#18794e;--okb:#e6f4ec;--bad:#c0262d;--badb:#fdecec;--warn:#9a6700;--warnb:#fff4d6;--gray:#667085;--grayb:#eef0f3;--acc:#2457d6}
*{box-sizing:border-box}body{margin:0;font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:var(--bg)}
.layout{display:grid;grid-template-columns:240px 1fr;min-height:100vh}
nav{position:sticky;top:0;height:100vh;overflow:auto;background:#fff;border-right:1px solid var(--line);padding:14px 10px}
nav h3{margin:14px 8px 6px;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)}
nav .ni{display:flex;gap:8px;align-items:center;padding:7px 10px;border-radius:7px;color:var(--ink);text-decoration:none;font-size:13.5px}nav .ni.on{background:var(--ink);color:#fff}nav .ni .cnt{margin-left:auto;color:var(--mut);font-size:12px}nav .ni.on .cnt{color:#cbd2dc}
.dot{width:8px;height:8px;border-radius:50%;flex:none;background:var(--gray)}.dot.ok{background:var(--ok)}.dot.bad{background:var(--bad)}.dot.review{background:#d9a300}.dot.partial{background:#8fb8a3}
main{padding:26px 34px;max-width:1180px}h1{margin:0 0 4px;font-size:24px}h2{margin:34px 0 10px;font-size:18px}h4{margin:16px 0 6px;font-size:13px;color:var(--mut);text-transform:uppercase;letter-spacing:.05em}h5{margin:0 0 4px;font-size:12px;color:var(--mut)}
.sub{color:var(--mut)}.box{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:12px 0}.box ul{margin:4px 0;padding-left:20px}.box li{margin:3px 0}
.crumb{color:var(--mut);margin-bottom:6px}.crumb a,a.lnk{color:var(--acc);text-decoration:none}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:14px 0}.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.kpi b{display:block;font-size:26px;line-height:1.1}.kpi span{color:var(--mut);font-size:12px}.kpi.bad b{color:var(--bad)}.kpi.ok b{color:var(--ok)}.kpi.review b{color:var(--warn)}
.pill{display:inline-block;padding:1px 9px;border-radius:99px;font-size:12px;font-weight:600;white-space:nowrap}.pill.ok{background:var(--okb);color:var(--ok)}.pill.bad{background:var(--badb);color:var(--bad)}.pill.review{background:var(--warnb);color:var(--warn)}.pill.gray,.pill.untested,.pill.partial{background:var(--grayb);color:var(--gray)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:13px}th{text-align:left;background:#fafbfc;color:var(--mut);font-size:12px;padding:7px 10px;border-bottom:1px solid var(--line)}td{padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}tr:last-child td{border-bottom:0}
table.mods td{vertical-align:middle}tr.clk{cursor:pointer}tr.clk:hover td{background:#f7f9fc}
.code{font-family:ui-monospace,Menlo,monospace;font-size:12px;white-space:nowrap}.muted{color:var(--mut);font-size:12.5px}.r{color:var(--bad)}.o{color:var(--warn)}
.bar{display:flex;height:10px;border-radius:5px;overflow:hidden;background:var(--grayb);min-width:140px;margin-bottom:3px}.seg{display:block;height:100%}.seg.ok{background:#3aa676}.seg.review{background:#e3b341}.seg.bad{background:#d9534f}.seg.gray{background:#c4cad3}
table.heat{width:auto;border-collapse:separate;border-spacing:3px;background:none;border:0}table.heat th{background:none;border:0;padding:0}th.rot{height:62px;vertical-align:bottom;text-align:center}th.rot span{writing-mode:vertical-rl;transform:rotate(180deg);font:11px ui-monospace,Menlo,monospace;color:var(--mut)}
th.rl{text-align:right;padding-right:8px;font-weight:500;white-space:nowrap}th.rl a{color:var(--ink);text-decoration:none}th.rl a:hover{text-decoration:underline}
td.h{width:22px;height:22px;border-radius:4px;padding:0;border:0}td.h.ok{background:#3aa676}td.h.review{background:#e3b341}td.h.bad{background:#d9534f}td.h.none{background:#e9ecf0}
.card{background:var(--card);border:1px solid var(--line);border-left:5px solid var(--gray);border-radius:10px;padding:14px 18px;margin:14px 0}.card.ok{border-left-color:var(--ok)}.card.bad{border-left-color:var(--bad)}.card.review{border-left-color:#d9a300}
.card header{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.path{font:600 15px ui-monospace,Menlo,monospace}.desc{color:var(--mut);margin:2px 0 4px}.assess{margin:6px 0 2px}
.m{display:inline-block;min-width:54px;text-align:center;border-radius:5px;padding:0 6px;font:700 11px ui-monospace,Menlo,monospace;color:#fff;background:#667085}.m.get{background:#2457d6}.m.post{background:#18794e}.m.patch{background:#9a6700}.m.put{background:#7a3db8}.m.delete{background:#c0262d}
.where{margin:4px 0;padding:5px 9px;border-radius:6px;font-size:12.5px;word-break:break-word}.where.fail{background:var(--badb)}.where.warn{background:var(--warnb)}
.prob{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 16px;margin:10px 0}.ph{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:6px}.tag{font-size:11px;background:var(--grayb);border-radius:4px;padding:0 6px;color:var(--mut)}
.ln{margin:3px 0}.ln.note{color:var(--warn)}.ln.fix{background:var(--okb);padding:6px 9px;border-radius:6px}
details.all>summary,details.ex>summary{cursor:pointer;padding:4px 0}details.ex{border-top:1px solid var(--line);padding:2px 0}.exbody{display:grid;grid-template-columns:1fr 1.4fr;gap:14px;padding:6px 0 10px}.hk{color:var(--mut)}
pre{margin:4px 0;background:#f3f5f8;border-radius:6px;padding:8px 10px;overflow:auto;max-height:260px;font:12px/1.45 ui-monospace,Menlo,monospace;white-space:pre-wrap;word-break:break-word}
.st{display:inline-block;min-width:34px;text-align:center;border-radius:4px;font:700 12px ui-monospace,Menlo,monospace;padding:0 4px}.st.s2{background:var(--okb);color:var(--ok)}.st.s4{background:var(--warnb);color:var(--warn)}.st.s5{background:var(--badb);color:var(--bad)}
.filters{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0;align-items:center}
code{font:12px ui-monospace,Menlo,monospace;background:var(--grayb);padding:0 4px;border-radius:4px}
.pill.nospec{background:#f1e8fb;color:#6b3fa0}.dot.nospec{background:#b48ad8}.seg.nospec{background:#d3bdea}
.card.nospec{border-left-color:#b48ad8;padding:8px 18px}.card.nospec .assess{color:var(--mut);margin:2px 0}.kpi.nospec b{color:#6b3fa0}
.page+.page{margin-top:48px;padding-top:24px;border-top:2px solid var(--line)}
.filters input{position:absolute;opacity:0;pointer-events:none}.filters label{border:1px solid var(--line);background:#fff;border-radius:99px;padding:3px 12px;cursor:pointer}
.filters input:checked+label{background:var(--ink);color:#fff;border-color:var(--ink)}
/* One page at a time only where the browser has :has(); elsewhere every page shows, one after the other, and the
   navigation jumps to it. Never hide a page with a rule an older viewer would drop. */
@supports selector(:has(a)){
.page{display:none}.page+.page{margin-top:0;padding-top:0;border-top:0}
.page:target,.page:has(:target){display:block}
main:not(:has(.page:target)):not(:has(.page :target)) #p-overview{display:block}
.page:has(.filters input[value=bad]:checked) section.card:not([data-k=bad]),.page:has(.filters input[value=review]:checked) section.card:not([data-k=review]),
.page:has(.filters input[value=ok]:checked) section.card:not([data-k=ok]),.page:has(.filters input[value=untested]:checked) section.card:not([data-k=untested]),
.page:has(.filters input[value=nospec]:checked) section.card:not([data-k=nospec]){display:none}
}
a.mod{color:var(--ink);text-decoration:none}a.mod:hover{text-decoration:underline}
@media print{nav{display:none}.layout{display:block}.page{display:block!important}}
@media(max-width:900px){.layout{grid-template-columns:1fr}nav{position:static;height:auto;max-height:260px}.exbody{grid-template-columns:1fr}}
"""

def E(s):
    return html.escape(str(s), quote=True)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def first_sentence(text, limit=170):
    text = " ".join((text or "").split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    out = m.group(1) if m else text
    return out if len(out) <= limit else out[: limit - 1].rstrip() + "…"


# ---------------------------------------------------------------------------------------------------- inputs
def load_inputs(args):
    probe = json.loads(args.probe.read_text(encoding="utf-8"))
    if probe.get("version") != 1:
        sys.exit(f"{args.probe}: unknown probe result version {probe.get('version')!r}")
    doc = yaml.safe_load(args.spec.read_text(encoding="utf-8"))
    if args.findings:
        findings = json.loads(args.findings.read_text(encoding="utf-8"))
    else:
        with tempfile.TemporaryDirectory() as tmp:   # check.py empties its findings directory: never point it at the service repo
            cmd = [sys.executable, str(STANDARDS / "scripts" / "check.py"), "--root", tmp, "--findings-dir", str(Path(tmp) / "findings"),
                   "--spec", f"api={args.spec.resolve()}", "--stage", "spec", "--format", "json"]
            if args.config:
                cmd += ["--config", str(args.config.resolve())]
            out = subprocess.run(cmd, capture_output=True, text=True)
        try:
            findings = json.loads(out.stdout)
        except ValueError:
            sys.exit(f"the spec check gave no JSON (exit {out.returncode}):\n{out.stderr[-600:]}")
    registry = yaml.safe_load((STANDARDS / "rules/registry.yaml").read_text(encoding="utf-8"))["rules"]
    fixes = (yaml.safe_load((STANDARDS / "rules/fixes.yaml").read_text(encoding="utf-8")) or {}).get("fixes", {})
    return probe, doc, findings.get("findings", []), registry, fixes


# ---------------------------------------------------------------------------------------------------- model
def module_of(path: str) -> str:
    """The module of an operation without a tag: the first path segment after the version (/v1/orders/{id} -> orders)."""
    segs = [s for s in path.split("/") if s and s != "api" and not re.fullmatch(r"v\d+", s) and not s.startswith(("{", ":"))]
    return segs[0] if segs else "other"


class Model:
    """Every API of the spec, by module, with what each source says about it: the spec check (always), a probe of the
    running API and the independent review (when given). Without a probe or a review those parts are left out."""

    def __init__(self, probe, doc, findings, registry, fixes, lang, strip_prefix="", review=None, unspecced=None):
        self.t = T[lang]
        self.lang, self.doc, self.registry, self.fixes = lang, doc, registry, fixes
        self.has_probe = probe is not None
        probe = probe if probe is not None else {"log": [], "results": [], "meta": {}}
        self.log, self.results = probe["log"], probe["results"]
        self.meta = probe.get("meta", {})
        self.strip_prefix = strip_prefix
        self.fails = [f for f in findings if f.get("status") == "fail"]
        self.ops = []   # (key, method, path, op)
        for p, item in doc["paths"].items():
            for m in METHODS:
                if isinstance(item, dict) and m in item:
                    self.ops.append((f"{m.upper()} {p}", m.upper(), p, item[m]))
        # Routes the code serves that no spec has (route coverage, GEN-001): shown in their module as "no spec", so the
        # report shows the whole API and how much of it was checked at all.
        self.nospec = set()
        for route in unspecced or []:
            method, _, path = str(route).partition(" ")
            path = re.sub(r"/:([A-Za-z0-9_]+)", r"/{\1}", path)
            key = f"{method.upper()} {path}"
            if path and key not in self.nospec:
                self.nospec.add(key)
                self.ops.append((key, method.upper(), path, {"summary": ""}))
        self.keys = [o[0] for o in self.ops]
        self.op_by_key = {o[0]: o for o in self.ops}
        self.tag_of = {k: (op.get("tags") or [module_of(p)])[0] for k, m, p, op in self.ops}
        tagged = {k: self.tag_of[k] for k in self.keys if k not in self.nospec}
        for k in self.nospec:   # a route without a spec joins the module of its path, by tag name when they match
            self.tag_of[k] = next((tg for kk, tg in tagged.items() if module_of(kk.split(" ", 1)[1]) == self.tag_of[k]), self.tag_of[k])
        self.tag_desc = {t["name"]: t.get("description", "") for t in (doc.get("tags") or []) if isinstance(t, dict)}
        self.modules = collections.OrderedDict()
        for k in [k for k in self.keys if k not in self.nospec] + sorted(self.nospec, key=lambda k: (k.split(" ", 1)[1], k)):
            self.modules.setdefault(self.tag_of[k], []).append(k)
        self._reach()
        self._spec_by_op()
        self._runtime()
        self._review(review)
        self.status = {k: self._assess(k) for k in self.keys}

    # ---- helpers
    def rule_title(self, code):
        base = code.split(" ")[0].rstrip("*")
        if self.lang == "vi" and base in VI_RULES:
            return VI_RULES[base]
        return self.registry.get(base, {}).get("title", base)

    def match_path(self, path):
        path = path.split("?")[0]
        if self.strip_prefix and path.startswith(self.strip_prefix):
            path = path[len(self.strip_prefix):]
        best = None
        for p in self.doc["paths"]:
            if re.match("^" + re.sub(r"\{[^}]+\}", "[^/]+", p) + "$", path):
                score = p.count("{")
                if best is None or score < best[0]:
                    best = (score, p)
        return best[1] if best else None

    def key_of(self, method, path):
        """The spec operation a review names, also when the review writes the path with its server prefix (/api/v1)."""
        tries = [path, re.sub(r"^.*?/v\d+(?=/)", "", path)]
        for t in tries:
            p = self.match_path(t)
            if p and f"{method.upper()} {p}" in self.op_by_key:
                return f"{method.upper()} {p}"
        return None

    def op_of(self, e):
        p = self.match_path(e["path"])
        return f"{e['method']} {p}" if p else self.t["outside_spec"]

    # ---- schema reachability, to attach schema findings to the APIs that use the schema
    def _reach(self):
        schemas = (self.doc.get("components") or {}).get("schemas") or {}
        responses = (self.doc.get("components") or {}).get("responses") or {}

        def refs(node, acc):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k == "$ref" and isinstance(v, str) and v.startswith("#/components/schemas/"):
                        acc.add(v.split("/")[-1])
                    else:
                        refs(v, acc)
            elif isinstance(node, list):
                for v in node:
                    refs(v, acc)

        def closure(names):
            seen, stack = set(), list(names)
            while stack:
                n = stack.pop()
                if n in seen or n not in schemas:
                    continue
                seen.add(n)
                acc = set()
                refs(schemas[n], acc)
                stack.extend(acc)
            return seen

        self.reach = {}
        for k, m, p, op in self.ops:
            acc = set()
            refs(op, acc)
            for r in (op.get("responses") or {}).values():
                if isinstance(r, dict) and "$ref" in r:
                    refs(responses.get(r["$ref"].split("/")[-1], {}), acc)
            self.reach[k] = closure(acc)

    def _spec_by_op(self):
        self.spec_by_op = collections.defaultdict(list)
        self.spec_unattached = []
        for f in self.fails:
            t = f["target"].split(":", 1)[-1]
            msg = re.sub(r"\s*\(api-standards/docs/rules\.md#[^)]*\)", "", f["message"]).split(": ", 1)[-1]
            loc = f.get("location", "")
            loc = Path(loc.rsplit(":", 2)[0]).name + ":" + loc.rsplit(":", 2)[1] if loc.count(":") >= 2 else loc
            item = {"rule": f["rule"], "msg": msg, "loc": loc, "target": t}
            m = re.match(r"paths\.(/[^ ]*?)\.(get|post|put|patch|delete)(\.|$)", t)
            if m:
                self.spec_by_op[f"{m.group(2).upper()} {m.group(1)}"].append(item)
                continue
            m = re.match(r"components\.schemas\.([A-Za-z0-9_]+)", t)
            if m:
                item["via"] = m.group(1)
                hit = [k for k in self.keys if m.group(1) in self.reach[k]]
                for k in hit:
                    self.spec_by_op[k].append(item)
                if not hit:
                    self.spec_unattached.append(item)
                continue
            self.spec_unattached.append(item)

    def _runtime(self):
        self.label_of = {}
        for r in self.results:
            self.label_of.setdefault(r["xid"], r["where"])
            r["kind"] = r.get("kind") or ("pass" if r["ok"] else "fail")
        self.ex_by_op = collections.defaultdict(list)
        for e in self.log:
            self.ex_by_op[self.op_of(e)].append(e)
        self.chk_by_op = collections.defaultdict(list)
        for r in self.results:
            self.chk_by_op[self.op_of(self.log[r["xid"]])].append(r)
        self.n = collections.Counter(r["kind"] for r in self.results)

    def _review(self, review):
        """review.json of the independent review: per endpoint, the verdict of each chapter, and the violations."""
        self.review = review
        self.rv_by_op, self.rv_unattached = {}, []
        if not review:
            return
        for ep in review.get("endpoints") or []:
            k = self.key_of(str(ep.get("method", "")), str(ep.get("path", "")))
            if k:
                self.rv_by_op.setdefault(k, {"cells": {}, "violations": []})["cells"] = ep.get("cells") or {}
        for v in review.get("violations") or []:
            keys = []
            for e in v.get("endpoints") or []:
                parts = str(e).split(" ", 1)
                k = self.key_of(*parts) if len(parts) == 2 else None
                if k and k not in keys:
                    keys.append(k)
            for k in keys:
                self.rv_by_op.setdefault(k, {"cells": {}, "violations": []})["violations"].append(v)
            if not keys:
                self.rv_unattached.append(v)

    def rv_bad(self, key):
        rv = self.rv_by_op.get(key)
        return bool(rv and (rv["violations"] or any(str(c).lower() == "fail" for c in rv["cells"].values())))

    def _assess(self, key):
        """Failed when any source says so: a runtime check, a spec finding (the gate) or the review."""
        if key in self.nospec:
            return "nospec"
        ch = self.chk_by_op.get(key, [])
        if any(c["kind"] == "fail" for c in ch) or self.spec_by_op.get(key) or self.rv_bad(key):
            return "bad"
        if any(c["kind"] == "warn" for c in ch):
            return "review"
        if ch:
            return "ok"
        rv = self.rv_by_op.get(key)
        return "ok" if rv and rv["cells"] else "untested"

    # ---- module level
    def mod_stats(self, keys):
        c = collections.Counter(self.status[k] for k in keys)
        chk = [r for k in keys for r in self.chk_by_op.get(k, [])]
        spec = {(s["rule"], s["msg"], s["loc"]) for k in keys for s in self.spec_by_op.get(k, [])}
        rv = {id(v) for k in keys for v in (self.rv_by_op.get(k) or {}).get("violations", [])}
        return {"n": len(keys), "ok": c["ok"], "review": c["review"], "bad": c["bad"], "untested": c["untested"], "nospec": c["nospec"],
                "checks": len(chk), "cfail": sum(1 for r in chk if r["kind"] == "fail"), "spec": len(spec), "rv": len(rv)}

    @staticmethod
    def mod_state(st):
        if st.get("nospec") == st["n"]:
            return "nospec"
        if st["bad"]:
            return "bad"
        if st["review"]:
            return "review"
        if st["untested"] == st["n"] - st.get("nospec", 0):
            return "untested"
        return "partial" if st["untested"] else "ok"

    def mod_name(self, tag):
        return tag.replace("-", " ").replace("_", " ").title()

    # ---- problems: one per rule that failed at runtime or in the spec
    def problems(self):
        t = self.t
        rt = collections.defaultdict(list)
        warn = collections.defaultdict(list)
        for r in self.results:
            if r["kind"] == "fail":
                rt[r["rule"]].append(r)
            elif r["kind"] == "warn":
                warn[r["rule"]].append(r)
        sp = collections.defaultdict(list)
        for k, items in self.spec_by_op.items():
            for s in items:
                sp[s["rule"]].append((k, s))
        out = []
        for rule in sorted(set(rt) | set(sp) | set(warn)):
            ops = {self.op_of(self.log[r["xid"]]) for r in rt[rule] + warn[rule]} | {k for k, _ in sp[rule]}
            ops = sorted(o for o in ops if o in self.op_by_key)
            uniq = []
            for _, s in sp[rule]:
                if (s["msg"], s["loc"]) not in [(u["msg"], u["loc"]) for u in uniq]:
                    uniq.append(s)
            fix = (self.fixes.get(rule) or {}).get("how", "")
            fix = " ".join(fix.split()) if fix else t["p_nofix"]
            suspect_only = not rt[rule] and not sp[rule]
            out.append({
                "rule": rule, "title": self.rule_title(rule), "ops": ops,
                "runtime": (t["p_example"].format(x=pretty(rule, (rt[rule] or warn[rule])[0]["detail"].split("; ")[0], self.lang))
                            if (rt[rule] or warn[rule]) else ""),
                "spec": (t["p_spec_n"].format(x="; ".join(f"{u['msg']} ({u['loc']})" for u in uniq[:2]),
                                              more=(t["p_more_spec"].format(n=len(uniq) - 2) if len(uniq) > 2 else "")) if uniq else ""),
                "note": t["p_suspect"] if suspect_only else "", "fix": fix,
                "severity": 0 if rt[rule] else 1 if sp[rule] else 2,
            })
        out.sort(key=lambda p: (p["severity"], p["rule"]))
        return out


def pretty(rule, detail, lang):
    if rule == "DAT-005":
        return re.sub(r" is a bare number.*", " — a bare number, no currency" if lang == "en" else " — số trần, thiếu currency", detail)
    if rule == "DAT-001":
        return detail.replace(" is not snake_case", " is not snake_case" if lang == "en" else " không phải snake_case")
    return detail


# ---------------------------------------------------------------------------------------------------- html
def sections(model, merged=False):
    """The parts of the page that come from the module model, shared by this script and the check report (report.py):
    the module items of the navigation, the overview sections and one page per module. With merged=True the overview
    leaves out what the check report already shows (its own fix list and rule table)."""
    t = model.t
    N = model.n
    total = len(model.results)
    problems = model.problems()
    op_meta = model.tag_of

    def kpi(v, label, cls=""):
        return f"<div class='kpi {cls}'><b>{v}</b><span>{E(label)}</span></div>"

    def pill(k):
        text = {"ok": t["st_ok"], "review": t["st_review"], "bad": t["st_bad"], "untested": t["st_untested"], "partial": t["st_partial"], "nospec": t["st_nospec"]}[k]
        return f"<span class='pill {k}'>{E(text)}</span>"

    def bar(st):
        n = st["n"] or 1
        seg = lambda key, cls, label: f"<i class='seg {cls}' style='width:{100 * st[key] / n:.1f}%' title='{st[key]} {E(label)}'></i>" if st[key] else ""
        return ("<span class='bar'>" + seg("ok", "ok", t["st_ok"]) + seg("review", "review", t["st_review"]) + seg("bad", "bad", t["st_fail_short"])
                + seg("untested", "gray", t["st_untested"]) + seg("nospec", "nospec", t["st_nospec"]) + "</span>")

    mstats = {m: model.mod_stats(keys) for m, keys in model.modules.items()}
    cnt = collections.Counter(model.status.values())

    # ---- computed not-probeable notes
    np_keys = dict(NOT_PROBEABLE)
    used = {m for k, mm, p, op in model.ops for m in [mm.lower()]}
    if "put" not in used:
        np_keys["MTH-005"] = "no_put"
    if "delete" not in used:
        np_keys["MTH-006"] = "no_delete"
    spec_text = yaml.safe_dump(model.doc)
    if "cursor" not in spec_text:
        np_keys["COL-004"] = "no_cursor"
    if not re.search(r"['\"]?202['\"]?:", spec_text):
        np_keys["REL-006"] = "no_async"

    # ---- rule table and heat map
    conv = sorted(k for k, v in model.registry.items() if v.get("policy") == "conventions")
    rt_by_rule = collections.defaultdict(collections.Counter)
    for r in model.results:
        rt_by_rule[r["rule"] + "*" if r["kind"] == "skip" else r["rule"]][r["kind"]] += 1
    spec_by_rule = collections.Counter(f["rule"] for f in model.fails)
    rule_rows = ""
    for rule in conv + sorted(k for k in rt_by_rule if k.endswith("*")):
        c = rt_by_rule.get(rule, collections.Counter())
        sp = spec_by_rule.get(rule, 0)
        parts = []
        if c["pass"]: parts.append(t["r_pass"].format(n=c["pass"]))
        if c["fail"]: parts.append(f"<b class='r'>{t['r_fail'].format(n=c['fail'])}</b>")
        if c["warn"]: parts.append(t["r_suspect"].format(n=c["warn"]))
        if c["skip"]: parts.append(t["res_skip"].format(n=c["skip"]))
        rt_cell = ", ".join(parts) if parts else f"<span class='muted'>{t['r_nocheck']}</span>"
        sp_cell = f"<b class='o'>{t['r_points'].format(n=sp)}</b>" if sp else "<span class='muted'>—</span>"
        v = "bad" if (c["fail"] or sp) else "review" if c["warn"] else "ok" if (c["pass"]) else "untested"
        note = t["np"].get(np_keys.get(rule.rstrip("*"), ""), "") if not (c["pass"] or c["fail"]) else (t["np"].get(np_keys.get(rule, ""), "") if rule in ("HDR-004", "HDR-007", "ERR-006") else "")
        if rule.endswith("*"):
            note = t["skip_note"]
        rule_rows += (f"<tr><td class='code'>{E(rule)}</td><td>{E(model.rule_title(rule))}</td><td>{rt_cell}</td><td>{sp_cell}</td>"
                      f"<td>{pill(v)}</td><td class='muted'>{E(note)}</td></tr>")

    rv_rules = {v.get("rule") for k in model.keys for v in (model.rv_by_op.get(k) or {}).get("violations", [])}
    heat_rules = [r for r in conv if rt_by_rule.get(r) and (rt_by_rule[r]["pass"] + rt_by_rule[r]["fail"] + rt_by_rule[r]["warn"])
                  or spec_by_rule.get(r) or r in rv_rules]

    def cell(mod, rule):
        keys = model.modules[mod]
        ch = [c for k in keys for c in model.chk_by_op.get(k, []) if c["rule"] == rule and c["kind"] != "skip"]
        sp = [s for k in keys for s in model.spec_by_op.get(k, []) if s["rule"] == rule]
        rv = [v for k in keys for v in (model.rv_by_op.get(k) or {}).get("violations", []) if v.get("rule") == rule]
        if any(c["kind"] == "fail" for c in ch) or sp or rv:
            n_rt = sum(1 for c in ch if c["kind"] == "fail")
            tip = [t["t_failed"].format(n=n_rt)] if n_rt else []
            tip += [t["t_spec"].format(n=len(sp))] if sp else []
            tip += [t["t_review"].format(n=len(rv))] if rv else []
            return "bad", ", ".join(tip)
        if any(c["kind"] == "warn" for c in ch):
            return "review", t["t_suspect"]
        if ch:
            return "ok", t["t_passed"].format(n=len(ch))
        return "none", t["t_none"]

    heat = "<table class='heat'><tr><th></th>" + "".join(f"<th class='rot'><span title='{E(model.rule_title(r))}'>{E(r)}</span></th>" for r in heat_rules) + "</tr>"
    for m in model.modules:
        heat += f"<tr><th class='rl'><a href='#p-m-{E(slug(m))}'>{E(model.mod_name(m))}</a></th>"
        for r in heat_rules:
            k, tip = cell(m, r)
            heat += f"<td class='h {k}' title='{E(r)}: {E(tip)}'></td>"
        heat += "</tr>"
    heat += "</table>"

    # ---- problems
    def prob_card(p, keyset=None):
        ops = [o for o in p["ops"] if keyset is None or o in keyset]
        ops_txt = ", ".join(f"<code>{E(o)}</code>" for o in ops[:8]) + (t["p_more"].format(n=len(ops) - 8) if len(ops) > 8 else "")
        layers = [name for name, v in (("runtime", p["runtime"]), ("spec", p["spec"])) if v]
        mods = sorted({op_meta[o] for o in p["ops"] if o in op_meta})
        links = " ".join(f"<a class='tag lnk' href='#p-m-{E(slug(m))}'>{E(model.mod_name(m))}</a>" for m in mods)
        return ("<div class='prob'><div class='ph'><span class='code'>" + E(p["rule"]) + "</span><b>" + E(p["title"]) + "</b>"
                + "".join(f"<span class='tag'>{l}</span>" for l in layers) + "</div>"
                + (f"<div class='ln'><b>{t['p_runtime']}:</b> {E(p['runtime'])}</div>" if p["runtime"] else "")
                + (f"<div class='ln'><b>{t['p_spec']}:</b> {E(p['spec'])}</div>" if p["spec"] else "")
                + (f"<div class='ln'><b>{t['p_where']}:</b> {ops_txt}</div>" if ops else "")
                + (f"<div class='ln'><b>{t['p_module']}:</b> {links}</div>" if links and keyset is None else "")
                + (f"<div class='ln note'>{E(p['note'])}</div>" if p["note"] else "")
                + f"<div class='ln fix'><b>{t['p_fix']}:</b> {E(p['fix'])}</div></div>")

    # ---- API cards
    def exchange(e):
        hdr = "".join(f"<div><span class='hk'>{E(k)}</span> {E(v)}</div>" for k, v in e["resp_headers"].items())
        meta = [t["session_yes"] if e["session"] else t["session_no"], t["origin"].format(o=e["origin"]) if e["origin"] else t["no_origin"]]
        meta += [f"{k}: {str(v)[:24]}" for k, v in e["extra"].items()]
        if e["req_ct"]:
            meta.append(f"Content-Type: {e['req_ct']}")
        body = e["resp_body"]
        try:
            body = json.dumps(json.loads(body), ensure_ascii=False, indent=1)[:900]
        except ValueError:
            pass
        sc = "s2" if e["status"] < 300 else "s4" if e["status"] < 500 else "s5"
        return (f"<details class='ex'><summary><span class='st {sc}'>{e['status']}</span> <b>{E(model.label_of.get(e['i'], ''))}</b>"
                f"<span class='muted'> {E(e['method'])} {E(e['path'])}</span></summary><div class='exbody'>"
                f"<div><h5>{t['sent']}</h5><div class='muted'>{E(' · '.join(meta))}</div>{'<pre>' + E(e['req_body']) + '</pre>' if e['req_body'] else ''}</div>"
                f"<div><h5>{t['received']}</h5>{hdr}<pre>{E(body)}</pre></div></div></details>")

    def card(key):
        _, method, path, op = model.op_by_key[key]
        k = model.status[key]
        if k == "nospec":
            return (f"<section class='card nospec' data-k='nospec'><header><span class='m {method.lower()}'>{method}</span>"
                    f"<span class='path'>{E(path)}</span>{pill(k)}</header><p class='assess'>{E(t['as_nospec'])}</p></section>")
        ch = model.chk_by_op.get(key, [])
        sp = model.spec_by_op.get(key, [])
        ex = model.ex_by_op.get(key, [])
        byrule = collections.defaultdict(list)
        for c in ch:
            byrule[c["rule"] + "*" if c["kind"] == "skip" else c["rule"]].append(c)
        rows = ""
        for rule in sorted(byrule):
            cs = byrule[rule]
            c = collections.Counter(x["kind"] for x in cs)
            cell_txt = ", ".join(([t["res_pass"].format(n=c["pass"])] if c["pass"] else []) + ([f"<b class='r'>{t['res_fail'].format(n=c['fail'])}</b>"] if c["fail"] else [])
                                 + ([t["res_suspect"].format(n=c["warn"])] if c["warn"] else []) + ([t["res_skip"].format(n=c["skip"])] if c["skip"] else []))
            det, seen = "", set()
            for x in cs:
                if x["kind"] in ("fail", "warn"):
                    d = pretty(rule, x["detail"], model.lang)
                    if d not in seen:
                        seen.add(d)
                        det += f"<div class='where {'fail' if x['kind'] == 'fail' else 'warn'}'><b>{E(x['where'])}</b>: {E(d)}</div>"
            if rule.endswith("*"):
                det += f"<div class='muted'>{E(t['skip_note'])}</div>"
            rows += f"<tr><td class='code'>{E(rule.rstrip('*'))}{'*' if rule.endswith('*') else ''}</td><td>{E(model.rule_title(rule))}</td><td>{cell_txt}{det}</td></tr>"
        spec_html, seen = "", set()
        for s in sp:
            kk = (s["rule"], s["msg"], s["loc"])
            if kk in seen:
                continue
            seen.add(kk)
            via = f" ({t['via']} <code>{E(s['via'])}</code>)" if "via" in s else ""
            spec_html += f"<div class='where warn'><b>{E(s['rule'])}</b> {E(s['msg'])}{via} <span class='muted'>{E(s['loc'])}</span></div>"
        spec_html = spec_html or f"<div class='muted'>{t['no_spec_issue']}</div>"
        bad = [c for c in ch if c["kind"] == "fail"]
        if not ch:
            sentence = t["as_none"]
        else:
            sentence = t["as_calls"].format(calls=len(ex), checks=len(ch), ok=sum(1 for c in ch if c["kind"] == "pass"), bad=len(bad))
            if bad:
                sentence += " " + t["as_bad"].format(list="; ".join(sorted({f"{c['rule']} ({c['where']})" for c in bad}))[:300])
        if sp:
            sentence += " " + t["as_spec"].format(n=len({(s['rule'], s['msg'], s['loc']) for s in sp}))
        if not model.has_probe:
            sentence = t["as_noprobe"] + (" " + t["as_spec"].format(n=len({(s['rule'], s['msg'], s['loc']) for s in sp})) if sp else "")
        ex_html = "".join(exchange(e) for e in ex) or f"<div class='muted'>{t['no_calls']}</div>"
        runtime_html = ""
        if model.has_probe:
            runtime_html = (f"<h4>{t['h_runtime']}</h4>"
                            + (f"<table><tr><th>{t['th_checks']}</th><th>{t['th_what']}</th><th>{t['th_res']}</th></tr>{rows}</table>" if rows else f"<div class='muted'>{t['none_yet']}</div>"))
        review_html = ""
        if model.review:
            rv = model.rv_by_op.get(key)
            if not rv:
                review_html = f"<div class='muted'>{t['rv_none']}</div>"
            else:
                bad_cells = sorted(c for c, v in rv["cells"].items() if str(v).lower() == "fail")
                review_html = f"<div class='where fail'>{E(t['rv_cells'].format(list=', '.join(bad_cells)))}</div>" if bad_cells else ""
                for v in rv["violations"]:
                    where = ", ".join(str(w) for w in v.get("where") or [])
                    review_html += (f"<div class='where fail'><b>{E(v.get('rule', ''))}</b> {E(v.get('what', ''))}"
                                    + (f" <span class='muted'>{E(where)}</span>" if where else "")
                                    + (f"<div class='muted'>{E(v.get('fix', ''))}</div>" if v.get("fix") else "") + "</div>")
                review_html = review_html or f"<div class='muted'>{t['rv_ok']}</div>"
            review_html = f"<h4>{t['h_review']}</h4>{review_html}"
        calls_html = f"<details class='all'><summary>{t['calls'].format(n=len(ex))}</summary>{ex_html}</details>" if model.has_probe else ""
        return (f"<section class='card {k}' data-k='{k}'><header><span class='m {method.lower()}'>{method}</span><span class='path'>{E(path)}</span>{pill(k)}</header>"
                f"<div class='desc'>{E(op.get('summary') or '')}</div><p class='assess'>{E(sentence)}</p>"
                + runtime_html + f"<h4>{t['h_spec']}</h4>{spec_html}" + review_html + calls_html + "</section>")

    # ---- overview
    bullets = []
    errs = [r for r in model.results if r["rule"] == "ERR-001"]
    if errs:
        ok_e = sum(1 for r in errs if r["kind"] == "pass")
        bullets.append(t["a_errors"].format(ok=ok_e, total=len(errs)))
    s5 = sum(1 for r in model.results if r["rule"] == "STS-003" and r["kind"] == "fail")
    if any(r["rule"] == "STS-003" for r in model.results):
        bullets.append(t["a_no5xx"] if not s5 else t["a_5xx"].format(n=s5))
    shape = [r for r in model.results if r["rule"] == "RES-006" and r["kind"] != "skip"]
    if shape:
        bullets.append(t["a_shape"].format(ok=sum(1 for r in shape if r["kind"] == "pass"), total=len(shape)))
    bad_rules = sorted({r["rule"] for r in model.results if r["kind"] == "fail"})
    if bad_rules:
        bullets.append(t["a_rules_bad"].format(rules=", ".join(f"<code>{E(r)}</code>" for r in bad_rules)))
    spec_rules = sorted(spec_by_rule)
    if spec_rules:
        bullets.append(t["a_rules_spec"].format(rules=", ".join(f"<code>{E(r)}</code>" for r in spec_rules)))
    unt = [k for k in model.keys if model.status[k] == "untested"]
    if unt:
        bullets.append(t["a_untested"].format(n=len(unt), list=", ".join(f"<code>{E(k)}</code>" for k in unt)))
    bullets.append(t["a_notrun"])
    lead = t["a_checks"].format(fail=N["fail"], total=total, warn=N["warn"], skip=N["skip"])

    mod_rows = ""
    for m, keys in model.modules.items():
        st = mstats[m]
        desc = first_sentence(model.tag_desc.get(m, ""))
        mod_rows += (f"<tr><td><a class='mod' href='#p-m-{E(slug(m))}'><b>{E(model.mod_name(m))}</b></a><div class='muted'>{E(desc)}</div></td><td>{st['n']}</td>"
                     f"<td>{bar(st)}<div class='muted'>{t['bar_line'].format(ok=st['ok'], warn=st['review'], bad=st['bad'], un=st['untested'])}"
                     + (" · " + t['nospec_line'].format(n=st['nospec']) if st['nospec'] else "") + "</div></td>"
                     + (f"<td>{st['checks']}<div class='muted'>{t['n_failed'].format(n=st['cfail'])}</div></td>" if model.has_probe else "")
                     + f"<td>{st['spec']}</td>" + (f"<td>{st['rv']}</td>" if model.review else "") + f"<td>{pill(model.mod_state(st))}</td></tr>")

    kpis = (f"<div class='kpis'>{kpi(len(model.ops) - len(model.nospec), t['k_apis'])}{kpi(len(model.modules), t['k_modules'])}{kpi(cnt['ok'], t['k_ok'], 'ok')}"
            f"{kpi(cnt['review'], t['k_review'], 'review')}{kpi(cnt['bad'], t['k_bad'], 'bad')}{kpi(cnt['untested'], t['k_untested'])}"
            + (kpi(cnt['nospec'], t['k_nospec'], 'nospec') if cnt['nospec'] else "") + "</div>")
    if model.has_probe:
        kpis += (f"<div class='kpis'>{kpi(total, t['k_checks'])}{kpi(N['pass'], t['k_pass'], 'ok')}{kpi(N['fail'], t['k_fail'], 'bad')}"
                 f"{kpi(N['warn'], t['k_suspect'], 'review')}{kpi(N['skip'], t['k_skip'])}{kpi(len(model.fails), t['k_spec'], 'bad')}</div>")
    assess = (f"<h2>{t['assess_h']}</h2><div class='box'><p>{lead}</p><ul>{''.join(f'<li>{b}</li>' for b in bullets)}</ul></div>"
              if model.has_probe else "")
    mod_head = (f"<tr><th>{t['th_module']}</th><th>{t['th_api']}</th><th>{t['th_result']}</th>"
                + (f"<th>{t['th_rt']}</th>" if model.has_probe else "") + f"<th>{t['th_spec']}</th>"
                + (f"<th>{t['th_rv']}</th>" if model.review else "") + f"<th>{t['th_verdict']}</th></tr>")
    modules_html = (f"<h2 id='modules'>{t['by_module_h']}</h2><div class='sub'>{t['by_module_hint']}</div>"
                    f"<table class='mods'>{mod_head}{mod_rows}</table>"
                    + (f"<h2>{t['heat_h']}</h2><div class='sub'>{t['heat_hint']}</div>{heat}" if heat_rules else ""))
    overview = kpis + assess + modules_html
    if not merged:
        overview += (f"<h2>{t['fix_h'].format(n=len(problems))}</h2>{''.join(prob_card(p) for p in problems) or '<div class=muted>' + t['fix_none'] + '</div>'}"
                     f"<h2>{t['by_rule_h']}</h2><div class='sub'>{t['by_rule_hint']}</div>"
                     f"<table><tr><th>{t['th_code']}</th><th>{t['th_rule']}</th><th>Runtime</th><th>Spec</th><th>{t['th_verdict']}</th><th>{t['th_note']}</th></tr>{rule_rows}</table>")

    pages = ""
    for m, keys in model.modules.items():
        st = mstats[m]
        keyset = set(keys)
        probs = [p for p in problems if any(o in keyset for o in p["ops"])]
        fid = f"f-{slug(m)}"
        filters = "".join(f"<input type='radio' name='{fid}' id='{fid}-{f}' value='{f}'{' checked' if f == 'all' else ''}>"
                          f"<label for='{fid}-{f}'>{E(t['f_' + f])}</label>" for f in ("all", "bad", "review", "ok", "untested") + (("nospec",) if st["nospec"] else ()))
        pages += (f"<div class='page' id='p-m-{E(slug(m))}'><div class='crumb'><a href='#p-overview'>{t['overview']}</a> › {E(model.mod_name(m))}</div>"
                  f"<h1>{E(model.mod_name(m))}</h1><div class='sub'>{E(first_sentence(model.tag_desc.get(m, ''), 300))}</div>"
                  f"<div class='kpis'>{kpi(st['n'], t['k_api'])}{kpi(st['ok'], t['k_pass'], 'ok')}{kpi(st['review'], t['k_review'], 'review')}{kpi(st['bad'], t['k_bad'], 'bad')}"
                  f"{kpi(st['untested'], t['k_untested'])}" + (kpi(st['checks'], t['k_checks']) if model.has_probe else "")
                  + f"{kpi(st['spec'], t['k_spec'], 'bad')}" + (kpi(st['rv'], t['k_rv'], 'bad') if model.review else "") + "</div>"
                  f"<h2>{t['mod_fix_h'].format(n=len(probs))}</h2>{''.join(prob_card(p, keyset) for p in probs) or '<div class=muted>' + t['fix_none'] + '</div>'}"
                  f"<h2>{t['mod_apis_h'].format(n=len(keys))}</h2><div class='filters'>{filters}</div>{''.join(card(k) for k in keys)}</div>")

    nav = f"<h3>{t['modules']}</h3>"
    for m, keys in model.modules.items():
        nav += f"<a class='ni' href='#p-m-{E(slug(m))}'><i class='dot {model.mod_state(mstats[m])}'></i>{E(model.mod_name(m))}<span class='cnt'>{len(keys)}</span></a>"
    return {"nav": nav, "overview": overview, "pages": pages, "problems": problems, "stats": mstats}


def shell(title, lang, nav, main, extra_css=""):
    """The page: a navigation on the left and one page shown at a time. No script: the page in the URL fragment is
    shown (CSS :target), the overview when there is none; printing shows every page."""
    return (f'<!DOCTYPE html>\n<html lang="{E(lang)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{E(title)}</title><style>{CSS}{extra_css}</style></head><body><div class='layout'><nav>{nav}</nav><main>{main}</main></div></body></html>\n")


def build(model, title, spec_name):
    """The standalone runtime report (probe + spec, no check run). `local_check.py --probe` gives the same pages inside
    the check report."""
    t = model.t
    now = datetime.date.today().isoformat()
    s = sections(model)
    head = (f"<div class='page' id='p-overview'><h1>{E(title)}</h1>"
            f"<div class='sub'>{E(t['generated'].format(date=now, requests=len(model.log), checks=len(model.results)))}</div>"
            f"<div class='box'>{t['probe_box']}</div>")
    foot = f"<p class='muted' style='margin-top:30px'>{E(t['footer'].format(date=now, spec=spec_name))}</p></div>"
    nav = f"<a class='ni' href='#p-overview'><b>{t['overview']}</b></a>" + s["nav"]
    return shell(title, t["lang"], nav, head + s["overview"] + foot + s["pages"])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--probe", type=Path, required=True, help="probe result JSON (written by a probe built with scripts/probe_lib.py)")
    ap.add_argument("--spec", type=Path, required=True, help="the OpenAPI file of the service")
    ap.add_argument("--findings", type=Path, help="`check.py --format json` output; without it the spec stage is run here")
    ap.add_argument("--config", type=Path, help="api-standards config passed to the spec check when --findings is not given")
    ap.add_argument("--lang", choices=sorted(T), default="en", help="report language (default: en)")
    ap.add_argument("--title", help="report title (default: the probe's title)")
    ap.add_argument("--strip-prefix", default="", help="prefix to drop from probe paths before matching them to the spec")
    ap.add_argument("--out", type=Path, help=f"default: api-standards/out/runtime-report.html, or {DEFAULT_OUT}")
    args = ap.parse_args(argv)
    args.out = args.out or project_config.output_dir(".") / "runtime-report.html"

    probe, doc, findings, registry, fixes = load_inputs(args)
    model = Model(probe, doc, findings, registry, fixes, args.lang, args.strip_prefix)
    title = args.title or probe.get("meta", {}).get("title") or T[args.lang]["default_title"]
    page = build(model, title, args.spec.name)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")
    n = model.n
    print(f"{args.out}: {len(model.ops)} APIs in {len(model.modules)} modules, {len(model.results)} runtime checks "
          f"({n['fail']} failed, {n['warn']} suspected, {n['skip']} skipped), {len(model.fails)} spec findings, language {args.lang}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
