# 0051：在真实容器 smoke 中验证有界 SIGTERM 正常退出

状态：已采纳  
日期：2026-09-01

## 背景

`container-smoke-v3` 已证明镜像能够在无密钥、无外网环境中就绪，但成功路径最后直接以
`docker rm --force` 清理。应用的 lifespan 单元测试覆盖了资源关闭，却没有真实容器证据证明 PID 1 Uvicorn
收到生产常用的停止信号后能够完成 shutdown 并以 0 退出。

## 决定

- Dockerfile 显式固定 `STOPSIGNAL SIGTERM`，保持 exec-form Uvicorn 为 PID 1。
- `container-smoke-v4` 在原 health、OpenAPI、身份、内容审计和 Docker healthy 全部完成后，对同一个容器执行
  有界 `docker stop --time 10`，再通过 Docker inspect 要求状态严格为 `exited` 且 exit code 为 0。
- 成功报告只发布固定的 `SIGTERM`、`graceful` 和数值 0；stop、inspect、超时强杀或非零退出只映射为稳定
  stage，不发布容器名、命令输出、日志或路径。
- `finally` 继续删除本次临时容器，无论它已经正常停止，还是在启动、检查或关闭阶段失败。

## 影响

- 默认 CI 用唯一一次 locked build 和同一临时容器同时证明 readiness 与 shutdown，不发送分析请求或访问运行时
  外网。
- 该合同证明当前单进程 Uvicorn 容器的正常 SIGTERM 路径，不证明多 worker、编排平台 preStop、长请求排空或
  分布式资源协调。
- Docker stop 的客户端超时和 10 秒 grace period 都有界；若进程必须被强杀，非零 exit code 会阻断 smoke。
