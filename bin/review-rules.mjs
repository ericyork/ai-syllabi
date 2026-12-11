// Confidence values are ordinal judgments. Change the threshold for a particular
// rule after reviewing its outcomes, and increment the version for that rule.
export const rules = {
  verify_word_layout_and_nontext_content: {
    version: 1, question: 'Word layout and embedded content remain unverified.',
  },
  verify_pdf_reading_order: {
    version: 1, question: 'PDF reading order remains unverified.',
  },
  verify_legacy_word_conversion: {
    version: 1, question: 'Converted Word text and links remain unverified.',
  },
  verify_pdf_table_continuation: {
    version: 1, confidence: 'high', reviewBelow: 'high',
    question: 'Do the table and its headers continue on the next page?',
  },
  pdf_table_outlying_cells_review: {
    version: 1, confidence: 'medium', reviewBelow: 'medium',
    question: 'Check whether the table is accurate as extracted. Record a correction if an outlying cell changes its meaning.',
  },
  unresolved_word_link: {
    version: 1, question: 'Can the unresolved Word link destination be recovered?', required: true,
  },
  page_without_text_check_for_ocr: {
    version: 1, question: 'Does a page without text contain material that needs OCR?', required: true,
  },
  page_with_sparse_text_check_for_ocr: {
    version: 1, question: 'Does the sparse page contain material that needs OCR?', required: true,
  },
  pdf_links_unavailable: {
    version: 1, question: 'Retry PDF hyperlink extraction.', required: true,
  },
  pdf_table_detector_unavailable: {
    version: 1, question: 'Rerun with the PDF table detector available.', required: true,
  },
  legacy_word_plain_text_only: {
    version: 1, question: 'Recover structure and links from the legacy Word file.', required: true,
  },
  legacy_word_converter_unavailable: {
    version: 1, question: 'Rerun with the legacy Word converter available.', required: true,
  },
  no_text_extracted: {
    version: 1, question: 'Recover text from the source document.', required: true,
  },
  extraction_failed: {
    version: 1, question: 'Resolve the failed extraction and rerun it.', required: true,
  },
};
