---
name: debug
description: Trace and debug issues by analyzing error messages, logs, and code flow. Use when encountering a bug or unexpected behavior.
argument-hint: <error message, symptom, or file>
---

# Debug & Trace

Phân tích vấn đề: `$ARGUMENTS`

## Step 1: Understand the Symptom

- Lỗi xảy ra ở đâu? (file, line, component)
- Lỗi xảy ra khi nào? (always / intermittent / after specific action)
- Expected behavior vs actual behavior là gì?

## Step 2: Locate the Root Cause

- Đọc stack trace từ dưới lên — tìm frame đầu tiên trong code của project
- Trace data flow: input → processing → output, tìm điểm diverge
- Kiểm tra assumptions: có giá trị nào null/undefined/empty không mong đợi không?

## Step 3: Verify Hypothesis

- Tìm evidence confirm hoặc reject hypothesis trước khi sửa
- Đừng sửa nhiều thứ cùng lúc — isolate từng thay đổi

## Step 4: Fix

- Sửa root cause, không patch symptom
- Kiểm tra fix không break behavior khác
- Nếu fix phức tạp, giải thích WHY trong commit message

## Output Format

1. **Root cause**: một câu mô tả nguyên nhân gốc
2. **Evidence**: file:line dẫn chứng
3. **Fix**: thay đổi cụ thể cần làm
4. **Verification**: cách kiểm tra fix đúng
