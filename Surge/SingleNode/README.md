# Surge 6 单节点分流

把下面的规则合并到现有配置的 `[Rule]` 段，按所示顺序排列。**升级旧配置时必须增加 DirectExceptions 引用，并放在 Global 前面。**将 `Snell` 改成你在 `[Proxy]` 中已有的节点名。规则运行于 Surge 的规则模式。

```ini
[Rule]
RULE-SET,LAN,DIRECT,no-resolve
# RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Overrides/Proxy.list,Snell
# RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Overrides/Direct.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Rules/DirectExceptions.list,DIRECT
RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Rules/Global.list,Snell
RULE-SET,https://raw.githubusercontent.com/v2raye/sub/main/Surge/SingleNode/Rules/China.list,DIRECT
GEOIP,CN,DIRECT
FINAL,Snell,dns-failed
```

默认分支合入后，上述 URL 可用。个人清单填入规则后再启用对应配置行。两份清单可换成本地路径，避免在公开仓库记录个人域名。清单中的 `DOMAIN,host.example` 精确匹配主机，`DOMAIN-SUFFIX,example.com` 匹配该域名及所有子域名。已有配置若引用这些 URL，请把引用它们的 `DOMAIN-SET` 同时改为 `RULE-SET`。两份个人清单不得有交集。内置 LAN 优先识别 `.local` 和已知的局域网地址，`no-resolve` 避免在这里主动解析域名。国内清单始终以 `DOMAIN-SUFFIX,cn` 收尾，作为 `.cn` 直连兜底。域名都未命中时才评估内置 GEOIP。DNS 解析失败时可由 `FINAL` 交给代理处理。规则只使用 DIRECT 和一个代理节点。

[Surge RULE-SET 与 LAN](https://manual.nssurge.com/rules/ruleset.html) · [GEOIP](https://manual.nssurge.com/rules/ip.html) · [FINAL](https://manual.nssurge.com/rules/final.html)

## 数据、许可和冲突处理

国内和国外清单由两个上游合并生成。v2fly 使用 `cn` 和生成器中列出的国外常用服务分类。Sukka 使用 `domestic.conf`、`global.conf`、`stream.conf`、`ai.conf` 和 `gitlab.conf` 非 IP 清单，仅导入精确域名和域名后缀，跳过关键词、通配符、User-Agent、进程名、URL 正则和上游标识域名。电影、电视、直播及其他代理服务统一进入国外清单。Telegram 和 Spotify 的明确域名直接进入国外清单，避免先触发 GEOIP 所需的 DNS 解析。配置订阅本仓库生成的三份清单。

- [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community) 的原始数据采用 [MIT](LICENSE-v2fly.txt)，保留原版权和许可。
- [SukkaW/Surge](https://github.com/SukkaW/Surge) 的输入与合并后的规则清单按 [AGPL-3.0-only](LICENSE-Sukka.txt) 分发。合并快照的输入和构建方法随仓库发布，Sukka 原始导出保存在 [Sources/Sukka](Sources/Sukka)。本次归档的 Sukka 输入取自其 GitHub 导出镜像。后续更新从 [Sukka 发布服务器](https://ruleset.skk.moe/)拉取。

同策略重复和冗余条目会被删除。国外规则按具体域名匹配，去除 `.sx`、`.jp` 等整个地区顶级域后缀。已确认用途的 Apple、Microsoft、Google 和 AWS 品牌顶级域（如 `.apple`、`.microsoft`、`.google`、`.goog`、`.aws`）按服务域名保留，地区顶级域仍不整体代理。Google Search、YouTube、YouTube Go 和 Blogspot 的地区入口按服务系列精简，保留各自的 `.com` 主域名、`google.cn` 原有处理，以及 `youtu.be`、`googlevideo.com` 等独立域名。访问已移除的地区域名时，按 GEOIP 和 FINAL 分流；只有 Google Search 和 Blogger 的官方说明确认了地区入口的重定向策略。其他服务的地区站点继续按原规则处理。国内例外若被国外父域名覆盖，会写入 `DirectExceptions.list`，在 Global 之前直连，保留国外父域名。落在这些直连例外内部的国外条目会被移除，确保直连例外优先；国际 `blizzard.com` 与 `battle.net` 明确走代理，中国专属域名仍按国内清单处理。仍处于国内后缀下的较窄国外条目作为代理例外，依靠 Global 在 China 之前生效。`Rules/stats.json` 记录 v2fly 提交、Sukka 输入的 SHA-256、数量、跳过项及冲突处理。

## Apple 和 Microsoft

同步 v2fly 的 Apple 和 Microsoft 服务列表。带 `@cn` 标记或位于 `.cn` 的已识别服务进入国内清单，其余已识别的服务进入国外清单。对于同时覆盖中国区端点的全球后缀，中国区端点写入 `DirectExceptions.list` 并先匹配，国外清单保持普通域名规则，不再生成超长 AND/NOT 表达式。例如，`dl.delivery.mp.microsoft.com` 和 v2fly 标记为中国区的 `www.apple.com` 走直连，`www.microsoft.com`、`www.icloud.com` 和 `www.xbox.com` 走代理。个人覆盖优先于这两份清单。

## Ultra Mobile

美国 Ultra Mobile 的官网、账户、充值及 PayGo 激活域名走代理，包括 `ultramobile.com` 及其子域名、`my.ultra.me` 和 `paygo.ultra.me`。Wi-Fi Calling 和通过 Wi-Fi 收发的运营商短信也使用同一代理。规则覆盖 T-Mobile 的 ePDG 主机。如果设备直接使用 IP，规则只匹配 T-Mobile 公布的 Wi-Fi Calling 网段 `208.54.0.0/16` 上的 UDP 500 和 4500。

在 Surge iOS 的现有 `[General]` 中启用以下选项，让 Surge 接管可通过互联网路由的运营商流量。代理节点需支持 UDP 转发，Snell v3 及以上支持。运营商直接在蜂窝网传送的短信和通话由运营商处理。

```ini
include-all-networks = true
include-cellular-services = true
```

先在 Ultra Mobile 账户和手机上启用 Wi-Fi Calling。实测时打开飞行模式，再单独打开 Wi-Fi，等手机显示 Wi-Fi Calling 后，用普通 SMS 号码分别发一条、收一条，并试拨或接听一次。检查 Surge 请求记录是否命中现有代理节点。使用普通 SMS 验证，避免把 iMessage 或 RCS 当成运营商短信。

[T-Mobile Wi-Fi Calling 防火墙说明](https://www.t-mobile.com/support/coverage/wi-fi-calling-on-a-corporate-network) · [T-Mobile ePDG 主机参考](https://arubanetworking.hpe.com/techdocs/ArubaOS/oxygen/AOS-8%20Consolidated%20User%20Guide/voice-and-video/wi-fi-calling-operation.html) · [Surge 运营商流量设置](https://manual.nssurge.com/profile/general.html) · [Surge UDP 转发](https://manual.nssurge.com/policies/udp.html)

[Ultra Mobile PayGo 官方说明](https://www.ultramobile.com/paygo/)

## 生成、校验与回滚

使用 Node.js 22 或更新版本。把上游仓库检出到独立目录，复现首版或某次发布时使用 `Rules/stats.json` 中的 `revision`。生成器同时读取随快照归档的 Sukka 输入。

```sh
node Surge/SingleNode/generate.mjs --write /path/to/domain-list-community
node Surge/SingleNode/generate.mjs --check /path/to/domain-list-community
```

默认分支每日约在新加坡时间 04:23 执行更新，也支持手动运行。工作流只有在生成和校验成功后才提交整个快照。任一上游不可用、许可标记变更、Sukka 导出截断、个人规则冲突、条目跌破最低数量或较前次下降超过 20% 时不会发布。并发修改导致推送被拒时也会保留远端已有版本。默认分支需允许工作流令牌推送。Git 历史记录每次更新；需要回滚时，可用同一个历史提交下的三个 raw URL 固定规则版本，也可以回退对应更新提交。
