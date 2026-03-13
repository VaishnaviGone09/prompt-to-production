# skills.md

skills:
  - name: classify_complaint
    description: Classifies one complaint row — returns category + priority + reason + flag.
    input: A dict representing one CSV row; must contain at least 'complaint_id' and 'description'.
    output: A dict with keys complaint_id, category, priority, reason, flag.
    error_handling: If description is missing or empty, return category 'Other', priority 'Low', reason 'No description provided', flag 'NEEDS_REVIEW'.

  - name: batch_classify
    description: Reads input CSV, applies classify_complaint per row, writes output CSV.
    input: --input path to a test_[city].csv file, --output path for results CSV.
    output: A CSV file with original columns plus category, priority, reason, flag.
    error_handling: Flag null rows with NEEDS_REVIEW, do not crash on bad rows, always produce output.
