import pytest

from common.dependent_case_runner import get_run_state, run_dependent_case, set_document_case_meta
from common.document_case_runner import document_case_id, load_enabled_document_cases


CASES = load_enabled_document_cases("testcases/docs/home.yaml")
CASE_MAP = {case["id"]: case for case in CASES}


if CASES:
    @pytest.mark.smoke
    @pytest.mark.parametrize(
        "case_id",
        [document_case_id(case) for case in CASES],
        ids=[case.get("name", document_case_id(case)) for case in CASES],
    )
    def test_Discover(api_calls, env_config, api_context, case_run_state, case_id):
        case = CASE_MAP[case_id]
        set_document_case_meta(case)
        run_dependent_case(
            api_calls,
            env_config,
            case,
            api_context,
            case_map=CASE_MAP,
            state=get_run_state(case_run_state, "home"),
            record_report=True,
            record_meta=False,
        )
