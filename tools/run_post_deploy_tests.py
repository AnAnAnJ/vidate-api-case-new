"""在 test 部署成功后执行测试，并保留每次执行的独立报告。"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from serve_allure_report import allure_command


def main():
    # 先确认报告工具可用，避免执行完测试后才发现缺少 Allure。
    allure = allure_command()
    output_root = ROOT / "reports" / "ci"
    output_root.mkdir(parents=True, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(prefix="test-", dir=output_root))
    env = {**os.environ, "API_TEST_ENV": "test"}
    (run_dir / "execution.json").write_text(
        json.dumps({
            "environment": "test",
            "deployment_build_url": os.getenv("DEPLOYMENT_BUILD_URL", ""),
            "deployment_commit": os.getenv("DEPLOYMENT_COMMIT", ""),
        }, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    contract = subprocess.run(
        [sys.executable, "tools/validate_contracts.py"], cwd=ROOT, env=env,
    )
    if contract.returncode:
        return contract.returncode
    tests = subprocess.run([
        sys.executable, "-m", "pytest", "-o", "addopts=-ra -q",
        "--tb=short", f"--alluredir={run_dir / 'allure-results'}",
        f"--junitxml={run_dir / 'junit.xml'}",
    ], cwd=ROOT, env=env)
    report = subprocess.run([
        allure, "generate", str(run_dir / "allure-results"),
        "-o", str(run_dir / "allure-report"),
    ], cwd=ROOT, env=env)
    print(f"本次结果目录: {run_dir}", flush=True)
    return tests.returncode or report.returncode


if __name__ == "__main__":
    raise SystemExit(main())
