# Mini-Codex Markdown

**굵은 글씨 / Bold**, *기울임 / Italic*, ~~취소선 / Deleted~~와 `inline_code`를 표시합니다.

1. 요구사항 확인 / Understand
   - 기존 코드 읽기 / Read code
   - 변경 범위 정하기 / Scope
2. 검증 / Verify

> 원문은 보존하고 화면에서만 변환합니다. Preserve the source.

```python
# 긴 줄의 공백과 줄바꿈을 보존합니다.
def greet(name):
    return "Hello, " + name + " — " + "this_is_a_long_code_line_that_should_scroll_inside_the_code_block_without_widening_the_application_window_0123456789"
```

| 기능 / Feature | 상태 / State | 설명 / Description |
| --- | --- | --- |
| Markdown | Ready | 제목·강조·목록·코드·표 / Headings, emphasis, lists, code and tables |
| Layout | Ready | long_table_cell_abcdefghijklmnopqrstuvwxyz_0123456789_abcdefghijklmnopqrstuvwxyz_0123456789 |

- [x] 완료 / Done
- [ ] 다음 작업 / Next

---

[OpenAI](https://openai.com/) · [HTTP example](http://example.com/)

아래 항목은 안전 정책 확인용 데이터입니다. The following are test data.

[차단된 링크 / Blocked](javascript:alert%281%29)

![원격 이미지 / Remote image](https://example.com/markdown-test-image.png)

<script>alert('must-not-run')</script>

<img src="https://example.com/raw-image.png" onerror="alert('must-not-run')">
