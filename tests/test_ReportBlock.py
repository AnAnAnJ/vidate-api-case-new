import pytest

from common.dependent_case_runner import get_run_state, run_dependent_case, set_document_case_meta
from common.document_case_runner import document_case_id, load_enabled_document_cases


REPORT_BLOCK_CASES = load_enabled_document_cases("testcases/docs/report_block.yaml")
HOME_CASES = load_enabled_document_cases("testcases/docs/home.yaml")
USER_INFO_CASES = load_enabled_document_cases("testcases/docs/user_info.yaml")

CASE_MAP = {case["id"]: case for case in REPORT_BLOCK_CASES}
DEPENDENCY_CASE_MAP = {
    **CASE_MAP,
    "get_home_feed": next(case for case in HOME_CASES if case["id"] == "get_home_feed"),
    "get_global_config": next(case for case in USER_INFO_CASES if case["id"] == "get_global_config"),
}


@pytest.mark.smoke
@pytest.mark.parametrize(
    "case_id",
    [document_case_id(case) for case in REPORT_BLOCK_CASES],
    ids=[case.get("name", document_case_id(case)) for case in REPORT_BLOCK_CASES],
)
def test_ReportBlock(api_calls, env_config, api_context, case_run_state, case_id):
    case = CASE_MAP[case_id]
    set_document_case_meta(case)
    run_dependent_case(
        api_calls,
        env_config,
        case,
        api_context,
        case_map=DEPENDENCY_CASE_MAP,
        state=get_run_state(case_run_state, "report_block"),
        record_report=True,
        record_meta=True,
    )
