from app.main import _safe_error_code


def test_diagnostic_error_codes_are_normalized_or_replaced() -> None:
    assert (
        _safe_error_code("SUPPORT CASE EVIDENCE_NOT_FOUND", "APPLICATION_ERROR")
        == "SUPPORT_CASE_EVIDENCE_NOT_FOUND"
    )
    assert _safe_error_code("private:value", "APPLICATION_ERROR") == "APPLICATION_ERROR"
