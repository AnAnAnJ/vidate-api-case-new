# test 部署后执行测试

当前状态：测试入口已准备，尚未接入实际部署平台。

部署平台需要在 **app-api 的 test 部署任务成功并完成就绪检查后**，在能够访问
`https://test-api.vidatee.com` 的执行节点调用：

```bash
python3 "/执行节点上的测试项目目录/tools/run_post_deploy_tests.py"
```

该节点必须事先放置完整测试项目（目前没有独立 Git 仓库），安装
`requirements.txt` 中的依赖，以及 Java 和 Allure CLI。脚本不会安装软件或部署 API。
云信用例需要的配置通过执行平台的凭据功能注入，避免在流水线脚本中写入密钥。

可选环境变量 `DEPLOYMENT_COMMIT`、`DEPLOYMENT_BUILD_URL` 用于记录上游部署版本
和任务链接；这些信息由部署任务提供，脚本不会独立验证运行服务的提交版本。

每次执行生成独立的 `reports/ci/test-*/` 目录，包含：

- `execution.json`：部署来源信息。
- `junit.xml`：供部署平台展示测试结果。
- `allure-results/`：Allure 原始结果。
- `allure-report/`：HTML 报告，需通过 HTTP 服务或报告插件查看。

契约检查失败时停止执行；pytest 失败后仍尝试生成报告，并返回非零退出码。
应将整个本次结果目录作为构建产物保留，报告不能依赖开发者电脑上的临时服务。

尚需确定：实际 test 部署任务链接、执行节点，以及测试项目在该节点上的存放位置。
确认部署平台后，再接入它的部署完成事件和产物发布方式。
