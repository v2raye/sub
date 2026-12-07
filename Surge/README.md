# Surge 分类规则

保留以下九份顶层规则清单，使用 `RULE-SET` 引用并指定现有策略名称。

| 清单 | 内容 |
| --- | --- |
| AI.list | OpenAI、Claude、Grok，以及 ChatGPT Voice IP |
| Apple.list | Apple 服务 |
| Microsoft.list | Microsoft、GitHub、LinkedIn |
| Telegram.list | Telegram |
| Google.list | Google、YouTube、Gemini、Google AI |
| Spotify.list | Spotify |
| Paypal.list | PayPal、Fastlane/Braintree、Ultra Mobile 与 Wi-Fi Calling |
| Global.list | 海外通用服务、Samsung 海外、Sony/PlayStation、原 Porn 清单 |
| CN.list | 国内服务、原 WeChat 清单、Samsung 中国端点 |

建议引用顺序：AI → Apple → Microsoft → Telegram → Google → Spotify → Paypal → Global → CN，然后再配置 GEOIP 和 FINAL。专用规则优先于通用规则；Global 中明确列出的 Sony/PlayStation 中国端点优先于 CN 的 `.cn` 兜底。不同清单仍存在通用域名后缀和第三方基础设施的范围重叠。

`YouTube.list` 已更名为 `Google.list`，`ai.list` 已更名为 `AI.list`，引用 URL 必须同步大小写。Samsung、WeChat、Porn 不再作为独立清单。

AI 的 603 条语音 IPv4 前缀取自 [OpenAI 官方 feed](https://openai.com/chatgpt-voice.json) 的 2026-12-05 快照，后续需随官方更新。Paypal 包含美国站，但国家出口由绑定的策略决定；Ultra Wi-Fi Calling 需要代理支持 UDP 转发及设备正确接管运营商流量。规则未执行实际支付或通话验证。

本次调整限于顶层分类清单；Module 和 SingleNode 目录继续保留各自的用途与说明。
