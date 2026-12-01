# TF124 — Worker AI nhận traceparent và ghi lý do dead-letter dễ hiểu

- Jira: [SCRUM-196](https://tripflix.atlassian.net/browse/SCRUM-196) · Nhánh: `trang/TF124-ly-do-dead-letter-ro-rang` · Người làm: Trang (dùng AI: có) · Ngày: 2026-12-01

## Đã làm

- Core thêm field `traceparent` vào envelope sự kiện (tripflix-be `07a55ff5`, TF99, 30/11). `_Envelope` để `extra="forbid"` nên `ai-summary` và `ai-labels` coi mọi sự kiện là hỏng và chuyển hết vào `stream:dead-letter`, lý do chỉ ghi `unreadable event: 1 errors`.
- `_Envelope` (`app/workers/summary_worker.py`): khai báo `traceparent: str | None = None` và đổi sang `extra="ignore"`. Chốt cùng Bảo (chủ repo): worker chỉ đọc payload, core đã kiểm schema ở phía gửi, nên để `forbid` chỉ làm worker vỡ mỗi lần core thêm field.
- Thêm `describe_unreadable()`: lý do dead-letter nêu field nào sai và sai thế nào (tối đa 3 lỗi đầu), tách lỗi envelope với lỗi payload kèm loại sự kiện. Ví dụ: `Không đọc được payload content.comment.created sự kiện. postId: thiếu field bắt buộc`.
- `label_worker.py` dùng chung `describe_unreadable()` qua hàm `_dead_letter()` mới. Sự kiện không thuộc việc của worker (bài viết, reaction) vẫn chỉ bị bỏ qua và ack, không vào dead-letter.

## Đối chiếu "Xong khi"

| Tiêu chí | Đạt | Bằng chứng |
|---|---|---|
| Sự kiện có `traceparent` được worker xử lý bình thường | Đạt | `test_an_event_with_traceparent_and_unknown_envelope_fields_is_handled`, `test_an_event_with_traceparent_is_labelled_not_dead_lettered` |
| Sự kiện thiếu hoặc sai field vào dead-letter với lý do nêu tên field và kiểu lỗi | Đạt | `test_dead_letter_reason_names_the_envelope_field_and_the_problem`, `test_dead_letter_reason_names_the_event_type_and_payload_field`, `test_a_comment_event_missing_its_payload_field_goes_to_dead_letter_with_the_reason` |
| ruff, pyright, pytest pass | Đạt | Mục "Kết quả kiểm tra" |
| Evidence và PR vào `develop` được Bảo duyệt | Chờ | PR chưa mở |

## Kết quả kiểm tra

`uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest`:

- ruff: All checks passed; format: 282 file đã đúng định dạng.
- pyright: 0 errors, 0 warnings.
- pytest: 1512 passed, 7 skipped.

## Cách kiểm lại

1. `uv run pytest tests/workers -q`.
2. Sau khi deploy: trang admin theo dõi dây chuyền sự kiện không còn dòng mới `ai-summary` / `ai-labels` với lý do về `traceparent`.

## Việc sau khi deploy (Bảo dặn, nhờ anh Phong)

1. Nếu lúc test tải đã tắt `ai-service`, `ai-summary-worker` hay `ai-label-worker` thì bật lại: `dc --profile ai up -d --wait ai-service ai-summary-worker ai-label-worker`.
2. Chạy backfill tóm tắt một lần trong container worker: `python -m app.workers.backfill --dry-run`, rồi chạy thật. Worker không tự quét lại, nên bài chỉ có bình luận trong lúc lỗi sẽ không được tóm tắt nếu không backfill.
3. **Không** XADD lại các sự kiện dead-letter vào `stream:core.content`: các consumer khác của core (thông báo, analytics…) sẽ nhận trùng. Phần nhãn: Bảo xem số sự kiện ẩn/xoá trong dead-letter rồi tính sau.

## Ảnh / video

- Không đổi giao diện.

## Ảnh hưởng tới phần của người khác

- Không. Chỉ sửa trong repo `tripflix-ai` (chủ: Bảo, đã đồng ý ngày 2026-12-01). Không đổi API hay sự kiện; phía core không đụng. Lý do "Giao quá 5 lần" của consumer core (`libs/event-bus`, chủ: Dũng) chưa sửa, tách task riêng nếu cần.
