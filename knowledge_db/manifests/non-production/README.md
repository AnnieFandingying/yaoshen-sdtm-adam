# 非生产调用记录

此目录保存的 manifest 缺少供应商 request ID，耗时仅约 0.15 ms，输出由本地测试桩返回。它不是外部模型服务成功调用凭证，不通过 `/api/ai/manifests` 的生产记录列表展示。

`rule_comparison_20261208_000759_b19313c7.json` 也是本地测试桩输出，缺少供应商 request ID 与 HTTP 状态码，已移出生产调用列表。
