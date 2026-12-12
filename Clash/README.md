# Clash 规则

每天北京时间 06:00 从 links.txt 构建。每组只生成两个同名文件，放在 rule/mihomo。

- YAML 包含完整规则。使用 behavior: classical、format: yaml。config.yaml 和 smart.yaml 已使用该格式，每组只引用一次。
- MRS 为可选的精简版本。cncidr.mrs 使用 ipcidr，其余使用 domain。混合规则只包含域名，IP、ASN 和逻辑条件请使用完整 YAML。

迁移旧订阅时去掉 -domain、-ipcidr、-classical 后缀，AI 使用大写。旧 IP 分包请换为完整 YAML。Samsung 已并入 Global 和 CN，YouTube 已并入 Google。

本地构建需要 Python 3.12、requirements.txt 中的依赖、bin/mihomo 和 bin/ASN.mmdb。执行 python scripts/build_mrs.py。出现未知语法、规则集缺失、数量下降超过 30% 或配置引用错误时停止发布。
