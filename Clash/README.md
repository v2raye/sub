# Clash 规则

每天北京时间 06:00 从 links.txt 构建。每组生成完整 YAML 和 MRS，混合组另有 IP 分包，放在 Clash/rules。

- YAML 包含完整规则。使用 behavior: classical、format: yaml。
- Smart/OpenClash.yaml 和 Smart/Windows.yaml 使用 MRS。surge-cn-ip.mrs 使用 ipcidr，其他主包使用 domain。混合组的独立网段另存为 业务-ipcidr.mrs，使用 behavior: ipcidr 和 no-resolve。ASN 和逻辑条件只在完整 YAML 中保留。

迁移旧订阅时去掉 -domain、-ipcidr、-classical 后缀，AI 使用大写。旧 IP 分包可继续使用，注意 AI-ipcidr.mrs 的大小写。Samsung 已并入 Global 和 CN，YouTube 已并入 Google。

本地构建需要 Python 3.12、requirements.txt 中的依赖、bin/mihomo 和 bin/ASN.mmdb。执行 python scripts/build_mrs.py。出现未知语法、规则集缺失、数量下降超过 30% 或配置引用错误时停止发布。

## 校验与发布

修改 Surge/*.list、Clash 目录或构建工作流会触发检查。PR 只读，main 推送、每天北京时间 06:00 和 main 手动运行可发布。推送失败时从远端最新提交重新构建，最多尝试三次。

有意下线时从 links.txt 移除链接，并同步删除 Smart/OpenClash.yaml、Smart/Windows.yaml 中对应的 provider 和规则。仍有引用时会阻止发布。修改已存在的规则集导致数量下降超过 30% 时，先核实差异，再在 Actions 手动运行 build-mrs，allow_drop 填单个文件名（如 AI，不含扩展名）。当混合组刻意删除最后一条独立 IP 网段时，同样需要手动填写该组名（例如 Spotify），确认停止发布对应的 -ipcidr.mrs。主 MRS 缺失、仍有独立 IP 网段、解析或内核校验失败时不能放行。

Clash/scripts/ci.sh 固定 Mihomo 版本、ASN 数据提交及 SHA256。升级时同时更新下载地址和摘要。PROTOCOL 仅支持 TCP、UDP，其他协议会报告文件名及行号并停止，避免改变原意。
