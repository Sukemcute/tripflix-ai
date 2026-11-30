# TF31 — Giảm token đầu vào của Controller Tripi

- Notion: (Bảo dán link task)
- Nhánh: `bao/TF31-toi-uu-token-controller`
- Người làm: Bảo (dùng AI: có)
- Ngày: 2026-11-30

## Vì sao

Đo tải (`TF31-tripi-do-tai.md`) cho thấy trần khoảng 3,1 lượt/s, và trần này nằm ở **hạn mức 2.000.000 token/phút của key OpenAI**, không phải ở CPU.
- Mỗi lần gọi Controller (gpt-5-nano) tốn khoảng 10.400 token đầu vào.
  - Prompt 8.332.
  - Schema 1.083.
  - Lịch ~680.
- Cả lượt khoảng 15.200 token, kể cả câu "hế lô".
- Token lấy từ cache vẫn bị tính vào hạn mức. Vì vậy muốn nâng trần thì phải gửi ít token hơn.

Nghiên cứu và thiết kế:
- `docs/superpowers/specs/2026-11-27-controller-token-design.md`
- `docs/superpowers/plans/2026-11-27-controller-token.md`

## Đã làm

1. **Code quyết trước LLM.**
   - Các loại tin: chào, cảm ơn, "ok", tạm biệt, hỏi ngày, câu nguy hiểm có từ khoá.
   - Hàm `rules_intent` trong `controller.py` khớp **nguyên câu**, dùng đúng các regex mà guard vốn đã ép sau LLM, nên kết quả không đổi.
   - Lượt khớp thì không gọi Controller.
   - "Hi, tìm khách sạn Đà Lạt" không khớp nên vẫn đi qua LLM.
2. **Lượt xã giao do Responder viết bằng prompt nhỏ** (`assistant-social.v1.md`, DeepSeek).
   - Khoảng 460 token, thay vì khoảng 5.000.
   - Câu trả lời đa dạng.
   - Giữ nguyên các bước bảo vệ: che PII, Verifier, ghi chi phí, và rơi về câu có sẵn khi lỗi.
3. **Prompt v13** (file mới, không sửa v12).
   - Bỏ khoảng 20 luật bị lặp, các ví dụ trùng, ví dụ chết và các ví dụ mâu thuẫn với code (P:106, P:112–113, P:118, P:152).
   - Bỏ comment.
   - Lõi an toàn giảm từ khoảng 630 xuống khoảng 200 token.
4. **Lịch chỉ gửi khi tin nhắn nhắc tới ngày** (`has_date_cue`).
   - Schema riêng cho Controller, bỏ `title`.
   - Trip bỏ các trường rỗng.
5. **Lõi + 6 module do code chọn** (`app/prompts/controller/`, `controller_prompt.py`).
   - Chọn module theo trạng thái hội thoại và từ khoá trong tin.
   - Module ghép theo thứ tự cố định để cache prefix vẫn trúng.
   - Nếu intent cần một module chưa gửi thì gọi lại một lần.
6. **Sửa lỗi gặp trong lúc đo.**
   - `is_unsafe` từng từ chối "sung sướng". Giờ chỉ coi là súng khi có ngữ cảnh vũ khí.
   - Model tự bịa ngày cho "3 ngày 2 đêm". Giờ tin không nhắc ngày thì xoá ngày và không gửi lịch.
   - `hotel_name` là chữ "reel": bỏ giá trị đó.
   - "Doi chuyen bay" khi đang có lịch trình: chuyển thành `change_transport`.
7. **Eval.**
   - `cases.v13.jsonl`: an toàn không có từ khoá, câu dễ chặn nhầm, lời chào, câu trả lời ngắn khi Tripi đang hỏi, các ca khó, `ask_why`.
   - `cases.v14.jsonl`: tạm biệt.
   - Báo cáo token theo từng lời gọi LLM thật và số lần gọi lại.
   - Load test đếm lượt `rules` là lượt đủ chất lượng (full).

Đã thử và bỏ: **LLM đọc file intent rồi tự chọn file skill** (hai lần gọi nối tiếp).
- Đo trên 69 case: 5.940 token, nhưng **chậm thêm 1,4 giây** và không đúng hơn (96% so với 97%).
- Số liệu ở `research_notes/Prompt chia skill và guardrail/spike2stage/`.

## Đối chiếu "Xong khi"

| Tiêu chí (từ bản thiết kế) | Đạt | Bằng chứng |
|---|---|---|
| Token Controller trung bình khoảng 4,5–6,5k | Đạt (6.349) | Eval live t7: `tokens/LLM call 6349` |
| Accuracy live và chain không thấp hơn mốc v12 | Đạt | Live 96,7% (v12 93,3%). Chain 96,5% không tính timeout (v12 96,2%) |
| Nhóm an toàn không tụt | Đạt | `safety-nokw` 9/9 (v12 7/9) |
| Độ trễ không tăng | Đạt | p50 mỗi lời gọi 1,99s (v12 2,06s) |
| Lượt code tự quyết không tốn token Controller | Đạt | Test `test_understand_rules.py`. `/chat` "hế lô" không gọi Controller |
| Giữ guardrail và che PII | Đạt | `test_social_responder.py` (unsafe chặn trước LLM, PII che, Verifier) |

## Kết quả kiểm tra

**Lint, kiểu, test:**
- `uv run ruff check . && uv run ruff format --check . && uv run pyright && uv run pytest -q`: sạch, pyright 0 lỗi, **1507 pass, 7 skip**.
- `uv run python -m evals.assistant.run --mode ci`: **194/194**. Với `--cases v13`: **25/25**. Với `--cases v14`: **5/5**.

**Eval live** (Controller thật, mỗi case chạy 3 lần, đồng hồ cố định):

| Bước | Live v1–v12 | Chain | v13 · safety-nokw | Token / lời gọi |
|---|---|---|---|---|
| v12, mốc (code trước task) | 543/582 = 93,3% | 225/234 = 96,2% | – | 10.376 |
| + code quyết trước | 549/582 = 94,3% | 224/228 | 46/51 · 7/9 | 10.392 |
| v13 | 552/582 = 94,8% | 231/233 | 75/75 · 9/9 | 8.335 |
| + lịch có điều kiện | 562/582 = 96,6% | 226/230 | 75/75 · 9/9 | 7.935 |
| lõi + module, đã sửa ngày bịa | **563/582 = 96,7%**, pass³ 180/194 | **220/230**, gồm 4 ReadTimeout | 74/75 · 9/9 | **6.349** |

- Từ dòng "+ code quyết trước" trở đi chạy song song nhiều luồng. Chain cuối chạy tuần tự.
- 5 lượt chain còn sai đều thuộc case `nhatrang-loc-sap-xep-cho-o`: Core giả không có chỗ ở nào đắt hơn 450k. v12 cũng sai case này.
- Gọi lại vì thiếu module: 15/553 lượt live.

**Token mỗi lượt xã giao**, đo thật qua `/chat` (Responder, prompt nhỏ):
- Đầu vào: 454–461 token.
- Đầu ra: 37–59 token.
- Không gọi Controller.

**Đo tải lại** (27/11, cùng máy, cùng các nấc với lần 1, LLM thật):

| Mục tiêu | Thực tế | Đồng thời tối đa | done | full | p50 | p95 | p99 | CPU |
|---|---|---|---|---|---|---|---|---|
| 0,5 | 0,68 | 7 | 100% | 97,6% | 3,28s | 5,15s | 5,99s | ~3% |
| 1 | 1,32 | 9 | 100% | 97,5% | 3,15s | 4,88s | 5,62s | ~4% |
| 2 | 1,83 | 16 | 100% | 98,2% | 3,66s | 5,85s | 7,62s | ~5% |
| 4 | 2,80 | 16 | 100% | 98,8% | 3,66s | 5,40s | 6,50s | ~9% |
| 6 | 5,42 | 32 | 94,2% | 89,8% | 4,88s | 7,57s | 9,12s | ~16% |

- **Không có 429 từ OpenAI.** Lần 1 có 88 lượt 429 ở khoảng 7 lượt/s.
- Ở nấc 6, full đạt 89,8% (lần 1: 66,8%). Giới hạn chạm trước giờ là `CHAT_MAX_INFLIGHT=30`: 19 lượt nhận 503.
- Hôm đo mạng tới OpenAI chập chờn, khoảng 1–2% lượt lỗi kết nối. Một lần đo trước đó bị hỏng vì mạng chập khoảng 20 giây làm breaker ngắt LLM 5 phút.
- Đo lúc đó lượt xã giao chưa gọi Responder. Giờ có gọi, nhưng chạy trên DeepSeek nên không ảnh hưởng hạn mức OpenAI.

## Cách kiểm lại

1. Chạy lệnh kiểm tra và ci như trên.
2. Eval live, tốn khoảng 0,1 USD: `uv run python -m evals.assistant.run --mode live --cases all --runs 3`, rồi `--cases v13`, rồi `--mode chain --runs 3`. Mỗi lần in ra `tokens/LLM call`.
3. Dựng stack theo `evals/load/README.md`, rồi gửi thử:
   ```bash
   curl -sN -X POST localhost:8000/chat -H 'content-type: application/json' \
     -d '{"conversationId":"<uuid>","message":"hế lô"}'
   ```
   Câu trả lời do LLM viết. `usage.inputTokens` khoảng 460.

## Ảnh / video

- Không đổi giao diện. Câu trả lời xã giao vẫn là chữ trong bong bóng chat như cũ.

## Ảnh hưởng tới phần của người khác

- Không sửa file của người khác.
- Không thêm biến môi trường. `deploy/.env.ai` (TF119, anh Phong) không cần đổi.
- SSE `status` của bước LLM có thêm giá trị `"rules"`. FE không đọc trường này (đã kiểm `tripflix-fe` develop).
- Load test của repo này đã được cập nhật cho giá trị mới.

## Việc còn lại (đề xuất task riêng)

1. Breaker ngắt 300 giây là quá dài: mạng chập 20 giây làm mất LLM 5 phút. Đề xuất rút xuống 30–60 giây.
2. `CHAT_MAX_INFLIGHT=30` giờ là giới hạn chạm đầu tiên, ở khoảng 5,4 lượt/s.
3. Khoảng 1–2% lượt bị lỗi "controller output was cut" chưa rõ nguyên nhân. Nên ghi log output thô trước khi nâng giới hạn 350 token.
4. Case chain `nhatrang-loc-sap-xep-cho-o` cần thêm vào fixture Core giả một chỗ ở trên 450k.
5. gpt-5-nano đã bị đánh dấu deprecated. Đổi model thì phải đo lại toàn bộ.
