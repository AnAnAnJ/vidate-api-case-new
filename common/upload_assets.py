"""读取项目 JPEG 测试素材并完成预签名上传。"""

import copy
import struct
from pathlib import Path

import requests

from common.allure_report import record_api_step, record_transport_error
from common.case_execution import execute_yaml_case


ASSET = Path(__file__).resolve().parents[1] / "tests/assets/pp/pp_01.jpg"


def jpeg_dimensions(content):
    assert content[:2] == b"\xff\xd8", "测试素材不是 JPEG"
    offset = 2
    while offset + 4 <= len(content):
        assert content[offset] == 0xFF, "JPEG 标记无效"
        while content[offset] == 0xFF:
            offset += 1
        marker = content[offset]
        offset += 1
        if marker in {0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
            continue
        length = struct.unpack_from(">H", content, offset)[0]
        assert length >= 2 and offset + length <= len(content), "JPEG 数据不完整"
        if marker in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
            height, width = struct.unpack_from(">HH", content, offset + 3)
            assert width > 0 and height > 0, "JPEG 尺寸无效"
            return width, height
        offset += length
    raise AssertionError("未找到 JPEG 尺寸")


def execute_upload_case(api_calls, env, case, context):
    content = ASSET.read_bytes()
    width, height = jpeg_dimensions(content)
    prepared = copy.deepcopy(case)
    prepared["request"]["retry_transport"] = False
    prepared["request"]["json"].update(
        width=width, height=height, bytes=len(content),
        file_name=ASSET.name, mime_type="image/jpeg",
    )
    body = execute_yaml_case(api_calls, env, prepared, context, record_report=True)
    data = body["data"]
    assert all(data.get(key) for key in ("file_id", "put_url", "get_url")), "预签名缺少必要字段"
    with requests.Session() as session:
        session.trust_env = False
        try:
            response = session.put(
                data["put_url"], data=content,
                headers={"Content-Type": "image/jpeg"},
                timeout=env.get("timeout", 15), verify=env.get("verify_ssl", True),
            )
        except requests.RequestException as error:
            if error.request is not None:
                record_transport_error(error.request, error, attempt=1)
            raise
    record_api_step({"id": "s3_put", "name": "上传真实 JPEG 字节", "request": {
        "method": "PUT", "path": "S3预签名地址",
    }}, response)
    assert 200 <= response.status_code < 300, f"S3 PUT HTTP {response.status_code}"
    context["upload_completed_file_id"] = data["file_id"]
    return body
