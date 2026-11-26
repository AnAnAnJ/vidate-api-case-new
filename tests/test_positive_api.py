import pytest

from common.allure_report import record_api_step, set_case_meta
from common.case_loader import load_cases


CASES = [case for case in load_cases() if case.get("enabled", True)]


def case_id(case):
    return case.get("id", case["request"]["path"])


if CASES:
    @pytest.mark.generated
    @pytest.mark.parametrize("case", CASES, ids=case_id)
    def test_positive_api_case(api_calls, env_config, case):
        set_case_meta(case.get("name", case_id(case)), story="OpenAPI 正向用例")
        response = api_calls.execute(case)
        record_api_step(case, response)
        expected = case.get("expect", {})

        assert response.status_code == expected.get("status_code", 200), response.text

        if expected.get("json_body", True):
            body = response.json()
            success_codes = expected.get("success_codes", env_config.get("success_codes", [0, 200]))

            if "code" in body:
                assert body["code"] in success_codes, body
            if "error_code" in body:
                assert body["error_code"] in success_codes, body
