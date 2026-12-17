import re

from pdf_utils import quote_is_on_page


NOT_FOUND = "Not found in this document"


def _page_text(pages, page_number):
    try:
        number = int(page_number)
    except (TypeError, ValueError):
        return ""
    for page in pages:
        if isinstance(page, dict) and page.get("page") == number:
            return page.get("text", "")
    return ""


def _mandatory_value(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in {"yes", "true", "mandatory", "required"}:
            return True
        if normalized in {"no", "false", "optional", "not mandatory"}:
            return False
    return None


def _condition_value(condition):
    value = condition.get("value")
    if not value or value == NOT_FOUND:
        return condition.get("requirement", "")
    return value


def _number_and_scale(value):
    if value is None:
        return None
    match = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?", str(value))
    if not match:
        return None
    try:
        number = float(match.group().replace(",", ""))
    except ValueError:
        return None
    suffix = str(value)[match.end() :].casefold()
    if re.search(r"\b(crore|crores|cr)\b", suffix):
        number *= 10_000_000
    elif re.search(r"\b(lakh|lakhs|lac|lacs)\b", suffix):
        number *= 100_000
    elif re.search(r"\b(thousand|k)\b", suffix):
        number *= 1_000
    return number


def _relaxation_applies(condition, company, relaxation_verified):
    relaxation = condition.get("relaxation")
    if not relaxation_verified or not isinstance(relaxation, str) or not relaxation.strip():
        return False

    text = relaxation.casefold()
    if not any(term in text for term in ("exempt", "waiv", "relax", "not applicable")):
        return False

    categories = []
    if company.get("msme"):
        categories.extend(("msme", "mse", "micro", "small enterprise"))
    if company.get("startup"):
        categories.append("startup")
    if not any(category in text for category in categories):
        return False

    condition_type = str(condition.get("type", "")).casefold()
    if any(term in condition_type for term in ("emd", "bid security", "earnest")):
        return any(term in text for term in ("emd", "bid security", "earnest", "tender fee"))
    if "experience" in condition_type:
        return "experience" in text
    if "turnover" in condition_type:
        return "turnover" in text
    if "certificate" in condition_type or "qualification" in condition_type:
        return any(term in text for term in ("certificate", "qualification", "eligibility"))
    return any(
        term in text
        for term in ("this requirement", "this condition", "eligibility criteria")
    )


def _evaluate_requirement(condition, company, relaxation_verified):
    if _relaxation_applies(condition, company, relaxation_verified):
        return "Met", "The tender explicitly states a relaxation that applies to the company."

    condition_type = str(condition.get("type", "")).casefold()
    value = _condition_value(condition)
    requirement = str(condition.get("requirement", ""))

    if "turnover" in condition_type:
        company_value = _number_and_scale(company.get("turnover"))
        required_value = _number_and_scale(value)
        if company_value is None or required_value is None:
            return "Verify", "The turnover threshold or company turnover could not be compared."
        status = "Met" if company_value >= required_value else "Not met"
        return status, f"Company turnover is {'at least' if status == 'Met' else 'below'} the stated threshold."

    if "experience" in condition_type:
        company_value = _number_and_scale(company.get("experience_years"))
        required_value = _number_and_scale(value)
        if company_value is None or required_value is None:
            return "Verify", "The experience threshold or company experience could not be compared."
        status = "Met" if company_value >= required_value else "Not met"
        return status, f"Company experience is {'at least' if status == 'Met' else 'below'} the stated threshold."

    if any(term in condition_type for term in ("certificate", "certification")):
        certificates = company.get("certificates") or []
        if isinstance(certificates, str):
            certificates = [item.strip() for item in certificates.split(",") if item.strip()]
        required = str(value).casefold()
        if not required or not certificates:
            return "Verify", "The required certificate or company certificates are not specific enough to compare."
        if any(certificate.casefold() in required or required in certificate.casefold() for certificate in certificates):
            return "Met", "A matching certificate is listed in the company profile."
        return "Not met", "No matching certificate is listed in the company profile."

    if "msme" in condition_type or "mse" in condition_type:
        if company.get("msme") is None:
            return "Verify", "MSME status was not provided."
        return ("Met", "Company MSME status matches.") if company["msme"] else (
            "Not met",
            "The tender requires MSME status and the company is not registered as an MSME.",
        )

    if "startup" in condition_type:
        if company.get("startup") is None:
            return "Verify", "Startup status was not provided."
        return ("Met", "Company startup status matches.") if company["startup"] else (
            "Not met",
            "The tender requires startup status and the company is not registered as a startup.",
        )

    return "Verify", "This condition needs a manual comparison with the company profile."


def check_eligibility(conditions, company, pages):
    """Evaluate extracted conditions, requiring verified page evidence."""
    if not conditions:
        return {
            "verdict": "Needs verification",
            "conditions": [],
            "gaps": [
                {
                    "requirement": "No eligibility conditions were extracted.",
                    "next_action": "Review the original tender and confirm all eligibility conditions.",
                }
            ],
        }

    results = []
    for condition in conditions:
        condition = condition if isinstance(condition, dict) else {}
        quote = condition.get("quote", "")
        page = condition.get("page")
        page_text = _page_text(pages, page)
        quote_verified = quote_is_on_page(quote, page_text)
        relaxation = condition.get("relaxation")
        relaxation_verified = bool(
            isinstance(relaxation, str)
            and relaxation
            and any(
                quote_is_on_page(relaxation, tender_page.get("text", ""))
                for tender_page in pages
                if isinstance(tender_page, dict)
            )
        )
        mandatory = _mandatory_value(condition.get("mandatory"))
        if not quote_verified or mandatory is None:
            status = "Verify"
            reason = (
                "The quoted evidence could not be verified on the stated page."
                if not quote_verified
                else "Whether this condition is mandatory could not be confirmed."
            )
        else:
            status, reason = _evaluate_requirement(
                condition, company, relaxation_verified
            )

        results.append(
            {
                **condition,
                "mandatory": mandatory,
                "quote_verified": quote_verified,
                "relaxation_verified": relaxation_verified,
                "status": status,
                "reason": reason,
                "next_action": (
                    "Confirm the requirement and its evidence against the original tender."
                    if status == "Verify"
                    else "Address this requirement before bidding."
                    if status == "Not met"
                    else ""
                ),
            }
        )

    mandatory_failures = [
        item
        for item in results
        if item["mandatory"] is True
        and item["status"] == "Not met"
        and item["quote_verified"]
    ]
    mandatory_uncertain = any(
        item["mandatory"] is None
        or (
            item["mandatory"] is True
            and item["status"] == "Verify"
        )
        or not item["quote_verified"]
        for item in results
    )
    if mandatory_failures:
        verdict = "Not eligible"
    elif mandatory_uncertain:
        verdict = "Needs verification"
    else:
        verdict = "Eligible"

    gaps = [
        {
            "requirement": item.get("requirement") or item.get("type") or NOT_FOUND,
            "next_action": item["next_action"],
            "status": item["status"],
        }
        for item in results
        if item["status"] != "Met"
    ]
    return {"verdict": verdict, "conditions": results, "gaps": gaps}
