import pytest

from common.allure_report import record_api_step, set_case_meta
from common.document_case_runner import document_case_id, load_enabled_document_cases, run_document_case


CASES = load_enabled_document_cases("testcases/docs/user_info.yaml")
CASE_MAP = {case["id"]: case for case in CASES}


@pytest.mark.smoke
@pytest.mark.parametrize("case_id", [document_case_id(case) for case in CASES])
def test_user_info(api_calls, env_config, api_context, auth_state, case_id):
    case = CASE_MAP[case_id]
    recorded = (auth_state.get("account_ready_results") or {}).get(case_id)
    if recorded and recorded.get("response"):
        set_case_meta(case.get("name", case["id"]), feature=case["document"], story=case.get("name"))
        record_api_step(recorded["rendered_case"], recorded["response"])
        return

    run_document_case(api_calls, env_config, api_context, case, context=api_context)
