# Surge 分类规则

保留以下十一份顶层规则清单，使用 `RULE-SET` 引用并指定现有策略名称。

| 清单 | 内容 |
| --- | --- |
| AI.list | OpenAI、ChatGPT、官方清单中的共享服务及语音 IP |
| X.list | X、Twitter、Grok |
| Apple.list | Apple 服务 |
| Microsoft.list | Microsoft、GitHub、LinkedIn |
| Telegram.list | Telegram |
| Google.list | Google、YouTube、Gemini、Google AI |
| Spotify.list | Spotify |
| Paypal.list | PayPal、Fastlane/Braintree、Ultra Mobile 与 Wi-Fi Calling |
| Emby.list | Emby 服务 |
| Global.list | 海外通用服务、Samsung 海外、Sony/PlayStation、原 Porn 清单 |
| CN.list | 国内服务、微信域名、Samsung 与 Apple 中国端点 |

建议按 AI → Apple → Microsoft → Telegram → Google → Spotify → X → Paypal → Global → CN 引用，再配置 GEOIP 和 FINAL。专用规则优先于通用规则；Sony/PlayStation 的中国站由 CN 的 `.cn` 兜底。不同清单仍存在通用域名后缀和第三方基础设施的范围重叠。

`YouTube.list` 已更名为 `Google.list`，`ai.list` 已更名为 `AI.list`，引用 URL 必须同步大小写。Samsung、WeChat、Porn 不再作为独立清单。

AI 的语音 IP 标记段由 `python3 scripts/surge.py --voice` 从 [OpenAI 官方 feed](https://openai.com/chatgpt-voice.json) 更新。每日工作流在通过数量下限、重复、前缀范围、快照时间和关键规则检查后发布；失败不发布，保留上一版。支持 IPv4 与 IPv6，更新不会覆盖 AI 中的其他服务域名。Paypal 包含美国站，但国家出口由绑定的策略决定；Ultra Wi-Fi Calling 需要代理支持 UDP 转发及设备正确接管运营商流量。规则未执行实际支付或通话验证。

## 单落地自动维护

只编辑上方十一份分类文件。推送到 main 后，[Surge rules](https://github.com/v2raye/sub/actions/workflows/surge-single-node.yml) 将 CN 生成为 Direct，Telegram 单独生成，其余九份合并为 Proxy。同一策略内去除重复、子域和被完整包含的网段。三个文件一起提交，手改生成文件会被覆盖。按下面顺序引用以保留海外服务的 .cn 例外。SingleNode 依赖 FINAL 统一代理接管 ChatGPT Voice、Spotify 的两个单 IP 及 Apple 17.0.0.0/8 中未被其他规则匹配的流量。分类源文件保留这些 IP。

```ini
RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Telegram.list,Telegram
RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Proxy.list,统一代理
RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Direct.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/Loyalsoldier/surge-rules/release/ruleset/cncidr.txt,DIRECT,no-resolve
FINAL,统一代理
```

北京时间每天 04:23 计划更新语音，每周日 04:40 计划检查 DNS。查看运行摘要中的异常列表，人工核实后编辑源清单。Run workflow 可以分别勾选语音更新和 DNS 检查。

## 规则维护与检查

- 只调整规则与生成流程，Module 目录不变。顶层十份分类清单和 SingleNode 是两套配置方案，不要混合订阅。
- CN 维护直连域名。国内 IP 由独立的 cncidr.txt 订阅覆盖。
- Global 不再将 Amazon AWS、Akamai、CloudFront、Fastly 等共享基础设施整个后缀默认代理；未命中明确域名时由 GEOIP/FINAL 处理。
- AI 按 [OpenAI 网络要求](https://help.openai.com/en/articles/9247338-network-recommendations-for-chatgpt-errors-on-web-and-apps) 覆盖允许列表和 WebSocket 目标。请将 AI 排在 Apple 和 Global 之前，使 humb.apple.com、challenges.cloudflare.com、js.stripe.com 等精确规则优先。其他应用访问这些共享域名也会走 AI。
- Apple 中国域名由 CN 的 `.cn` 兜底，已识别的中国 CDN 域名也归 CN。Apple 的其他域名及 IP 继续由 Apple 策略决定；补入 Apple 专属中继与 Akamai CNAME/品牌域（`apple-relay.akamaized.net`、`apple-carry-relay.cloudflare.com`、`aaplimg.com.akadns.net`、`mzstatic.com.akadns.net`、`beats.com`）。第三方共享依赖（如 DigiCert/Entrust 等 CA 证书校验 OCSP/CRL、Apple Pay 绑卡涉及的发卡行与卡组织 3DS/Tokenization、Apple Intelligence 调用的外部 AI 扩展如 ChatGPT）不放入 `Apple.list`，继续按各自归属清单（如 `CN.list` 中的 `digicert.com`/`unionpay.com`、`AI.list` 中的 OpenAI 域名）或 `GEOIP`/`FINAL` 处理。
- 补入 X/Twitter、Gmail、Google 短链与年龄验证、LINE、Pixiv、Nintendo、Shopify、eBay、Hulu 等明确服务入口；按推荐顺序，ChatGPT 语音优先匹配 AI，其余 livekit.cloud 流量归 Global，单节点版合并为一条后缀规则。Sora 停用后的导出入口在现有 chatgpt.com 范围内。

```sh
python3 scripts/surge.py
python3 scripts/surge_dns.py
```

本地另使用 `surge-cli --check` 检查完整引用配置，不改变正在使用的配置。

## 复查修正

OpenAI 的 cdn.openaimerge.com、chatgpt.livekit.cloud 归 AI，xAI 专属租户端点归 X，pscdn.co 归 Spotify。CN 中明确的海外版服务（Bilibili 国际版、CapCut、Lark、iQIYI 国际版、Kwai、vivo 海外）归 Global。Google 保留 google.cn、g.cn 和 ggpht.cn 三条例外。paypal.cn、googleapis.cn、gstatic.cn 和 doubleclick.cn 由 CN 的 .cn 后缀直连，gstatic-cn.com 单独走 CN。

Wi-Fi Calling 分别匹配 mnc260/mnc240 的普通与 geo ePDG 后缀，后者不在前者的子域范围内。不扩大到整个 3gppnetwork.org 或 T-Mobile，PayPal 分类聚焦主站、支付验证和 Ultra Mobile。

补充域名参考 v2fly/domain-list-community 的既有服务归属，未整批引入可选金融、交易所、成人或新兴 AI 服务。仅 DNS 异常或疑似拼写错误的存量域名暂不据此删除。

候选域名归属参考 [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community/tree/ed62611d7bee44136a630e233c29e4cd07cf155c/data)，保留其 [MIT 许可](https://github.com/v2fly/domain-list-community/blob/ed62611d7bee44136a630e233c29e4cd07cf155c/LICENSE)。Microsoft 认证域名另参考 [Entra 官方端点说明](https://learn.microsoft.com/en-us/entra/identity/authentication/howto-authentication-passwordless-faqs)，.google 品牌顶级域归属参考 [IANA](https://www.iana.org/domains/root/db/google.html)。

## 固定排序

SingleNode 按 DOMAIN → DOMAIN-SUFFIX → DOMAIN-KEYWORD → IP-CIDR → IP-CIDR6 → IP-ASN → AND 排序。Direct.list 的 `DOMAIN-SUFFIX,cn` 固定末尾。

## PayPal 补充覆盖

Paypal 包含 Braintree 官网、PayPal 营销/通信/企业域名及 pypl.com，作为关联站点覆盖，不表示每笔支付都依赖这些域名。CardinalCommerce 的 3DS 域名参考 [Braintree 官方 CSP 文档](https://developer.paypal.com/braintree/docs/reference/client-reference/javascript/v2/best-practices)；它是共享服务，其他商户使用该域名时也会命中 Paypal 策略。PayPal 关联域名归属参考 [Netify](https://www.netify.ai/resources/applications/paypal) 与上述 v2fly 来源。

共享验证服务 plaid.com 归 Global，单节点版归 Proxy。其他应用调用 Plaid 时也会匹配此规则。

[Braintree 美国银行账户验证说明](https://developer.paypal.com/braintree/docs/reference/response/us-bank-account/node/)确认其部分银行账户验证使用 Plaid，并不表示所有 PayPal 个人账户绑银行流程都使用它。
