# API 自动化测试骨架

技术栈：Python + pytest + requests + YAML + PO 分层。

## 目录

- `config/env.yaml`：环境、base_url、公共 headers、成功业务码
- `api/`：底层 HTTP Client 与通用 Endpoint
- `calls/`：调用层，后续可按业务流程组合多个接口
- `testcases/`：YAML 用例
- `tests/`：pytest 执行入口
- `tools/`：OpenAPI / curl 用例转换工具

## 运行

```bash
cd "/Users/mac/Documents/Codex/2026-08-20/new-chat/outputs/api_auto_test"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
API_TEST_ENV=test pytest
```

生成 Allure 报告：

```bash
python3 tools/serve_allure_report.py --env test
```

报告本机地址固定使用 `http://127.0.0.1:18080/`，外部访问地址使用 `http://sj-app-down.jm.ijunj.com/allure/`。每次执行会清理并覆盖上一轮 `reports/allure-results` 和 `reports/allure-report` 数据；如果 18080 已经有报告服务在运行，脚本会复用该服务，刷新浏览器即可看到最新结果。

也可以直接让 Allure 启动临时服务：

```bash
allure serve reports/allure-results
```

不要用 `open reports/allure-report/index.html` 直接打开报告。Allure 静态报告会通过 XHR 加载 `widgets/*.json`，`file://` 打开时浏览器会因 CORS 策略拦截，表现为页面一直 Loading 或数据加载不出来。

报告会包含：

- 用例名称
- 用例接口：method、path、url、service、query
- 用例请求：headers、body
- 用例返回结果：status_code、elapsed_ms、headers、body

`z-auth-token`、`Authorization`、`Cookie` 等敏感 header 会自动脱敏。

切换环境：

```bash
API_TEST_ENV=test pytest
API_TEST_ENV=staging pytest
API_TEST_ENV=prod pytest
```

默认环境是 `test`。生产环境接口有真实业务风险，执行前需要确认用例不会改生产数据。

`z-user-agent` 按环境自动切换：

- `test`: `vola/1.0.2 iOS/18.7 (vola/1.0.2 iOS/0.0.1 (iPhone14,7))`
- `staging`: `omesv/1.0.2 iOS/18.7 (omesv/1.0.2 iOS/0.0.1 (iPhone14,7))`
- `prod`: `sprig/1.0.2 iOS/18.7 (sprig/1.0.2 iOS/0.0.1 (iPhone14,7))`

`Z-App-Info` 按环境自动切换：

- `test`: `bundle_id=com.vola.net;version=1.0.5;build=1`
- `staging`: `bundle_id=com.flower.sprig.record;version=1.0.5;build=1`
- `prod`: `bundle_id=com.flower.sprig.record;version=1.0.5;build=1`

App API 请求会固定携带 `Z-Web-Frame-Ver: v1.0.2`。测试环境首页接口缺少该 Header 时会返回 `401 Unauthorized`。

只跑注册登录流程：

```bash
pytest tests/test_auth_flow.py
```

`login_flow.yaml` 会在 Allure 中按步骤拆成独立用例：

- 一级：文件名，例如 `login_flow`
- 二级：单独测试用例，例如 `一键登录`、`选择性别`、`选择年龄`、`输入昵称`、`选择标签`

步骤间仍共享同一次登录拿到的 `Z-Auth-Token` 和同一个随机 `z-client-id`。

文档用例也会复用 session 级登录上下文：每次 pytest 执行只登录一次，后续文档接口直接使用这次返回的 `Z-Auth-Token`。

文档用例按“一个文档一个测试文件”拆分：

- `tests/test_goods_config.py` -> `testcases/docs/goods_config.yaml`
- `tests/test_user_info.py` -> `testcases/docs/user_info.yaml`
- `tests/test_Message.py` -> `testcases/docs/message.yaml`

发送文本消息用例会先通过用户详情接口获取当前登录账户 `uuid` 作为发送方，再独立调用云信 Open API 发送文本消息。云信配置优先读取系统环境变量，读不到时读取项目根目录 `.env`：

```bash
NETEASE_APP_KEY="替换为云信 AppKey"
NETEASE_APP_SECRET="替换为云信 AppSecret"
NETEASE_MESSAGE_BASE_URL="https://open-sg.yunxinapi.com"
```

本机或共享完整项目目录时，可以直接带上项目根目录 `.env`。CI 中更推荐把 `NETEASE_APP_KEY` 和 `NETEASE_APP_SECRET` 配成 Secret/Environment Variable，用同一套 key 覆盖 `.env`。

<!-- 图片上传逻辑暂时停用，后续确认上传接口链路后再恢复。

图片上传资源池已放在 `tests/assets`：

- `tests/assets/pp`：10 张固定 JPG
- `tests/assets/pv`：2 张固定 JPG

后续上传图片时通过 `common.upload_assets.random_image_asset("pp")` 或 `common.upload_assets.random_image_asset("pv")` 随机取图，并自动返回 `file_name`、`bytes`、`width`、`height`、`mime_type`。
-->

脚本不会读取手动写死的 token。`Z-Auth-Token` 只能来自本次执行的一键登录响应，避免本地环境变量或临时调试 token 污染全流程结果。

## 推荐工作流

1. OpenAPI 用来生成接口目录、路径、方法、query、body 示例。
2. curl/HAR 用来补齐真实 headers、token、body、接口依赖数据。
3. 所有最终可执行用例统一落到 YAML，pytest 只读 YAML，不直接维护散落的 curl。

不建议长期“全部直接跑 curl”。curl 适合做事实来源，但维护、参数化、断言和报告能力都弱；把 curl 转成 YAML 后再执行，稳定性和可维护性更好。
