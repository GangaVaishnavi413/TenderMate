# TenderMate

TenderMate is a Streamlit app for reviewing government tender PDFs. It extracts page-labelled text, uses Gemini to summarize tender requirements, checks a company profile against quoted eligibility conditions, and lets you ask page-cited questions about the document.

Analysis is preliminary and may be incomplete. Always verify the result against the original tender; the tender document is final.

## Setup

1. Install Python 3.11 or later.
2. Create and activate a virtual environment.
3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and add your Gemini API key:

   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

   Keep `.env` private; it is excluded by `.gitignore`.
5. Start the app:

   ```bash
   streamlit run app.py
   ```

Upload a PDF, enter the company's turnover, experience, certificates and MSME/startup status, then select **Check bid eligibility**. A Gemini API key is needed for extraction and chat. The eligibility unit tests do not need an API key:

```bash
python -m unittest discover -s tests
```

Tender text is processed for extraction and chat. Scanned pages may require OCR before they can be reliably analyzed; TenderMate does not perform OCR.
