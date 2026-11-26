import argparse
import os
import shutil
import socket
import subprocess
import sys
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "reports" / "allure-results"
REPORT_DIR = ROOT / "reports" / "allure-report"
LOCAL_ALLURE = Path("/Users/mac/Downloads/allure-2.35.1/bin/allure")


def parse_args():
    parser = argparse.ArgumentParser(description="Run pytest, generate Allure report, and serve it over HTTP.")
    parser.add_argument("--env", default="test", choices=["test", "staging", "prod"])
    parser.add_argument("--port", type=int, default=18080)
    parser.add_argument("--skip-tests", action="store_true")
    parser.add_argument("--allow-prod", action="store_true")
    return parser.parse_args()


def run(command, env=None):
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def allure_command():
    allure = shutil.which("allure")
    if allure:
        return allure
    if LOCAL_ALLURE.exists():
        return str(LOCAL_ALLURE)
    raise SystemExit("Allure command not found. Please install Allure or add it to PATH.")


def run_tests(env=None):
    return subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=ROOT, env=env, check=False).returncode


def generate_report(env=None):
    if REPORT_DIR.exists():
        shutil.rmtree(REPORT_DIR)
    run([allure_command(), "generate", str(RESULTS_DIR), "-o", str(REPORT_DIR), "--clean"], env=env)


def is_port_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", port)) == 0


def is_allure_report_server(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/widgets/summary.json", timeout=2) as response:
            return response.status == 200
    except (OSError, urllib.error.URLError):
        return False


def main():
    args = parse_args()
    if args.env == "prod" and not args.allow_prod:
        raise SystemExit("Refuse to run prod by default. Re-run with --allow-prod after confirming data risk.")

    env = {**os.environ, "API_TEST_ENV": args.env}
    pytest_exit_code = 0
    if not args.skip_tests:
        pytest_exit_code = run_tests(env=env)

    generate_report(env=env)
    if pytest_exit_code:
        print(f"Pytest finished with failures, but Allure report was generated. Exit code: {pytest_exit_code}")

    url = f"http://127.0.0.1:{args.port}/"
    if is_port_open(args.port):
        if not is_allure_report_server(args.port):
            raise SystemExit(f"Port {args.port} is already in use, but it is not an Allure report server.")

        print(f"Allure report refreshed: {url}")
        webbrowser.open(url)
        return

    print(f"Allure report: {url}")
    webbrowser.open(url)
    run([sys.executable, "-m", "http.server", str(args.port), "--bind", "127.0.0.1", "--directory", str(REPORT_DIR)])


if __name__ == "__main__":
    main()
