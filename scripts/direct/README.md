# SingleNode 直连域名来源

- [SukkaW/Surge](https://github.com/SukkaW/Surge) 的 [Domestic](https://ruleset.skk.moe/List/non_ip/domestic.conf) 和 [Direct](https://ruleset.skk.moe/List/non_ip/direct.conf)，遵循 [AGPL-3.0](AGPL-3.0.txt)。
- [Loyalsoldier/surge-rules](https://github.com/Loyalsoldier/surge-rules) 的 [release/ruleset/direct.txt](https://raw.githubusercontent.com/Loyalsoldier/surge-rules/release/ruleset/direct.txt)，遵循 [GPL-3.0](GPL-3.0.txt)。

2026-12-12 起由 v2raye/sub 选取 DOMAIN 和 DOMAIN-SUFFIX，移除构建标识，归一化、排序、消除同策略重复及父域已覆盖的子域，保存为 upstream.txt。两部分的原许可分别适用，组合按两项许可第 13 条处理。生成脚本见 [surge_direct.py](../surge_direct.py) 和 [surge.py](../surge.py)。

每周日北京时间 04:40 刷新，或在 Actions 的 Surge rules 运行页面选中 Refresh and screen upstream Direct domains。初筛无 IPv4 应答的域名，再向 Google 和 Cloudflare 查询 A 记录。两方均为 NXDOMAIN 且 Cloudflare 的 NS 也返回 NXDOMAIN 时，在 unresolved.txt 隔离本轮上游域名。后续重新解析成功可自动恢复。单纯无 A、超时和 SERVFAIL 均不足以判定停用。单标签域名与局域网名称不做公共 DNS 筛查。

exclude.txt 是人工排除名单，适用于生成直连规则时的本地及外部输入。已知停用业务和此前清理的域名在此维护。自有 CN.list 优先于临时 DNS 隔离，保留云南机构与现有 IP 条目。先引用 Telegram，再引用 Proxy，最后引用 Direct，使更具体的代理例外优先于直连父后缀。只有生成的 Direct.list 使用扩充数据。
