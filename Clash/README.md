# Clash 规则构建

工作流每天北京时间 06:00 从当前提交的 Surge 规则及 links.txt 中的 cncidr 构建。Samsung 按 Global 和 CN 分流，YouTube 归入 Google。旧的 Samsung.mrs 和 YouTube.mrs 已停用。

规则位于 rule/mihomo。域名和网段分别生成 -domain 和 -ipcidr 的 YAML 与 MRS。复杂条件保存在 -classical.yaml，使用 behavior: classical 和 format: yaml。IP 规则的 no-resolve 由配置引用保留。原有单类型 MRS 地址保留兼容副本，AI 沿用小写 ai 前缀。

本地运行需要 Python 3.12、requirements.txt 中的依赖、bin/mihomo 和 bin/ASN.mmdb。执行 python scripts/build_mrs.py。遇到未知语法、已有规则集消失、数量下降超过 30% 或配置引用错误时停止发布。新增类别须同时更新配置。旧 TXT 订阅请换为 YAML 并修改 format。
