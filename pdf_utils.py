import re
import unicodedata


def extract_pages(pdf_bytes):
    """Extract text from each page, retaining one-based page numbers."""
    import fitz

    pages = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as document:
        for index, page in enumerate(document):
            text = page.get_text("text").strip()
            has_images = bool(page.get_images())
            pages.append(
                {
                    "page": index + 1,
                    "text": text,
                    "scanned": len(text) < 40 and has_images,
                }
            )

    if pages and not any(page["text"] for page in pages):
        for page in pages:
            page["scanned"] = True
    return pages


def has_scanned_pages(pages):
    return any(page.get("scanned", False) for page in pages)


def page_labelled_text(pages):
    return "\n\n".join(
        f"[Page {page['page']}]\n{page['text']}" for page in pages if page["text"]
    )


def quote_is_on_page(quote, page_text):
    """Compare quotes while tolerating line wrapping and Unicode differences."""
    if (
        not isinstance(quote, str)
        or not quote
        or not isinstance(page_text, str)
        or not page_text
    ):
        return False

    def normalize(text):
        text = unicodedata.normalize("NFKC", text).casefold()
        return re.sub(r"\s+", " ", text).strip()

    return normalize(quote) in normalize(page_text)
