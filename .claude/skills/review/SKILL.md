---
name: review
description: Review code changes for quality, security, and correctness. Use when asked to review a file, function, or diff.
argument-hint: <file path or description>
---

# Code Review

Review `$ARGUMENTS` theo checklist sau:

## 1. Correctness

- Logic có đúng không? Có edge case nào bị bỏ sót không?
- Return value / side effect có đúng với intent không?
- Có race condition, off-by-one, hay null dereference tiềm ẩn không?

## 2. Security

- Có SQL injection, XSS, command injection không?
- Input từ user/external có được validate ở boundary không?
- Có secret hay credential nào bị hardcode không?

## 3. Performance

- Có N+1 query hay vòng lặp không cần thiết không?
- Có resource (connection, file handle) bị leak không?

## 4. Code Quality

- Tên biến/function có tự mô tả không?
- Có abstraction không cần thiết không?
- Có comment thừa giải thích WHAT thay vì WHY không?

## Output Format

Trả về danh sách vấn đề theo mức độ:
- **Critical**: phải sửa trước khi merge
- **Warning**: nên sửa
- **Suggestion**: cải thiện optional

Kèm line reference và giải thích ngắn gọn cho mỗi vấn đề.
