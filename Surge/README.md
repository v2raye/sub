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
| CN.list | 国内服务、微信域名与已保留的明确 IP、Samsung 与 Apple 中国端点 |

在所有分类清单之前放置精确直连例外：

```ini
DOMAIN,upos-hz-mirrorakam.akamaized.net,DIRECT
```

然后按 AI → Apple → Microsoft → Telegram → Google → Spotify → Paypal → Global → CN 引用，再配置 GEOIP 和 FINAL。专用规则优先于通用规则；Global 中明确列出的 Sony/PlayStation 中国端点优先于 CN 的 `.cn` 兜底。不同清单仍存在通用域名后缀和第三方基础设施的范围重叠。

`YouTube.list` 已更名为 `Google.list`，`ai.list` 已更名为 `AI.list`，引用 URL 必须同步大小写。Samsung、WeChat、Porn 不再作为独立清单。

AI 的语音 IP 标记段由 `node Surge/tools/update-voice.mjs` 从 [OpenAI 官方 feed](https://openai.com/chatgpt-voice.json) 更新。每日工作流在通过数量下限、重复、前缀范围、快照时间和路由回归检查后发布；失败不发布，保留上一版。支持 IPv4 与 IPv6，更新不会覆盖 AI 中的其他服务域名。Paypal 包含美国站，但国家出口由绑定的策略决定；Ultra Wi-Fi Calling 需要代理支持 UDP 转发及设备正确接管运营商流量。规则未执行实际支付或通话验证。

本次调整限于顶层分类清单；Module 和 SingleNode 目录继续保留各自的用途与说明。

## 规则维护与检查

- 只调整规则与生成流程，Module 目录不变。顶层九份分类清单和 SingleNode 是两套配置方案，不要混合订阅。
- CN 已移除旧 IP 前缀关键词和 User-Agent 规则；保留的 CIDR 均规范化并清除包含冗余。未确认归属的 IP 前缀不转换为强制直连网段。
- Global 不再将 Amazon AWS、Akamai、CloudFront、Fastly 等共享基础设施整个后缀默认代理；未命中明确域名时由 GEOIP/FINAL 处理。
- AI 只保留服务专属域名与语音 IP；通用验证码、支付、客服和遥测域名归 Global，`humb.apple.com` 归 Apple。如特定网络出现跨出口问题，应根据实测增加精确例外。
- Apple 中国域名由 CN 的 `.cn` 兜底，已识别的中国 CDN 域名也归 CN。Apple 的其他域名及 IP 继续由 Apple 策略决定。
- 补入 X/Twitter、Gmail、Google 短链与年龄验证、LINE、Pixiv、Nintendo、Shopify、eBay、Hulu 等明确服务入口；不添加整个共享 LiveKit 域名。Sora 停用后的导出入口在现有 chatgpt.com 范围内。

```sh
node --test Surge/tests/*.test.mjs
python3 Surge/tools/validate.py
```

本地另使用 `surge-cli --check` 检查完整引用配置，不改变正在使用的配置。
