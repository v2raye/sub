# Clash 规则

每天北京时间 06:00 从 links.txt 构建。每组生成完整 YAML 和 MRS，混合组另有 IP 分包，放在 rule/mihomo。

- YAML 包含完整规则。使用 behavior: classical、format: yaml。config.yaml 和 smart.yaml 已使用该格式，每组只引用一次。
- MRS 为可选的精简版本。cncidr.mrs 使用 ipcidr，其余使用 domain。混合组的独立网段另存为 业务-ipcidr.mrs，使用 behavior: ipcidr 和 no-resolve。ASN 和逻辑条件只在完整 YAML 中保留。

迁移旧订阅时去掉 -domain、-ipcidr、-classical 后缀，AI 使用大写。旧 IP 分包可继续使用，注意 AI-ipcidr.mrs 的大小写。Samsung 已并入 Global 和 CN，YouTube 已并入 Google。

本地构建需要 Python 3.12、requirements.txt 中的依赖、bin/mihomo 和 bin/ASN.mmdb。执行 python scripts/build_mrs.py。出现未知语法、规则集缺失、数量下降超过 30% 或配置引用错误时停止发布。
