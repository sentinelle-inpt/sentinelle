# Phase 4: internal documents and questions

Branch `feat/v2-phase-4-documents`, 23 December 2026.

## What changed

- **Upload and reading** of PDF, DOCX, PPTX, XLSX, CSV, TXT, Markdown and HTML, page by page. Originals stay in object storage.
- **Search** by words (accents, case, plurals and the Arabic article do not matter) and, when an embedding model is configured, by meaning. The two rankings are merged.
- **Questions** answered with citations to the document and page. Code checks each statement: no source, or a figure absent from the source, and it is not shown.
- **Personal data** counted, and hidden on request.
- **Retention** per document, applied hourly.

Files: `data_engine/documents/`, `llm/sentinelle_llm/grounding.py`, `backend/app/documents.py`, `backend/app/api/documents.py`, migration `0006`, `frontend/src/features/documents/`.

## Acceptance

| Criterion | State |
|---|---|
| An uploaded PDF answers questions with page citations | Met with a recorded model answer: `test_a_pdf_answers_with_the_right_page`. **Open:** a real model |
| A question without an answer returns "not found" | Met: `test_no_answer_is_said_not_guessed` |
| A document of another organisation is never found | Met on SQLite and PostgreSQL |
| Hidden instructions in a document have no effect | Met for what code controls: the document has no tool to act with, and unsourced text is dropped. **Open:** how a real model behaves |

## Demo

Open **Documents**, upload a PDF, ask a question about it, then select a source number.

## New dependencies

None: the parsers and pgvector were declared in Phase 0.

## Known limits

- The figure check compares digits. A correct figure with the wrong meaning can pass: the passage is shown so that a person can check.
- Scans need OCR first. Word files have no page numbers.
- Vectors have no index: search by meaning is exact, and slows down beyond some tens of thousands of passages per project.
- Retention is set per document; a default per organisation arrives with Phase 7.
- Questions cover documents only. Collected data joins in Phase 5.
