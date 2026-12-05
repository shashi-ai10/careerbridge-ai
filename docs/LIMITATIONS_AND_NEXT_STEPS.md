# Known Limitations & Next Steps

## 1. Observed Nexus AI Gateway Limitations
- **Depleted Upstream Gemini Models**: Probing `https://nexusapi.navigatelabs.ai/v1/models` on `2026-12-01` revealed that `gemini-3.1-flash-lite`, `gemini-3.1-flash-tts-preview`, and `gemini-3.1-flash-lite-image` currently return `HTTP 402` (*prepayment credits depleted*). CareerBridge routes around this transparently using verified active models (`gpt-6-luna` for text/JSON, `gpt-5.6-luna` for vision, `whisper-1` for STT, `polly-standard` for TTS).
- **Restricted Embedding & Legacy TTS Models**: `text-embedding-3-small` and `tts-1` return `HTTP 403` for the current API key. Deterministic lexical/artifact matching + Nexus structured verification are used for claim linking instead of embedding vectors.

## 2. Document, URL & Repository Inspection Scope
- **Scanned Image-Only PDFs**: `pdfplumber` extracts selectable text with exact page/line references. If a candidate uploads an image-only scanned PDF with zero selectable text, CareerBridge surfaces an explicit limitation notice and directs the user to upload a text-based PDF/DOCX or screenshot.
- **Public-Only GitHub Inspection**: GitHub inspection uses the unauthenticated/token-optional public REST API (`/repos/{owner}/{repo}`). Private repositories, non-GitHub hosts, or repositories exceeding unauthenticated GitHub rate limits (`60 req/hr` without `GITHUB_TOKEN`) report exact HTTP status and limitations without fabricating contents.
- **JS-Rendered Career Portals**: Employer job URLs rendered strictly via client-side JavaScript or protected behind anti-bot gates return an explicit retrieval limitation asking the candidate to paste the job description text directly.

## 3. Recommended Next Steps
1. **PostgreSQL & Object Storage Migration**: Update `DATABASE_URL` to managed PostgreSQL and configure encrypted S3/GCS bucket storage for candidate documents and audio recordings.
2. **Mentor-Labelled Evaluation Corpus**: Collect institution-consented, mentor-labelled resume/interview pairs to compute precision/recall calibration curves for claim-support classification.
3. **Optional `GITHUB_TOKEN` OAuth App**: Enable OAuth read-only repository inspection so students can verify private academic coursework repositories with explicit scoped permission.
4. **OCR Fallback via Nexus Vision**: Automatically rasterize image-only PDF pages via `pypdfium2` and pass page images to `gpt-5.6-luna` vision when selectable text is empty.
