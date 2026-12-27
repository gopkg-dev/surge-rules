# surge-rules

自维护的 Surge 分流规则仓库，通过 GitHub Actions 每天自动从上游高质量开源规则仓库聚合、清洗、去重并生成标准 Surge `RULE-SET`。

## 特性

- **多源聚合 + 实时更新**：融合 `MetaCubeX/meta-rules-dat`（基于 `v2fly/domain-list-community`）、`Loyalsoldier/surge-rules`、`Hackl0us/GeoIP2-CN`、`gaoyifan/china-operator-ip`、`Rabbit-Spec/Surge`、`blackmatrix7/ios_rule_script` 等上游，每天 UTC 02:00（北京时间 10:00）自动同步。
- **自动去重与压缩**：
  - 剔除已被父级 `DOMAIN-SUFFIX` 覆盖的冗余子域名，以及已被更短子串覆盖的冗余 `DOMAIN-KEYWORD`；
  - 合并重叠/相邻的 IPv4/IPv6 CIDR 网段；
  - 非 `ChinaCIDR` 规则集里的 `IP-CIDR` / `IP-CIDR6` / `IP-ASN` 强制附加 `no-resolve`，避免在代理规则前触发本地 DNS 泄露。
- **AI 规则防误伤**：从 `OpenAI` / `Claude` / `AI` 规则中剔除了 `IP-ASN,20473`（Vultr 误伤 ASN）以及 `auth0.com`、`intercom.io`、`algolia.net`、`stripe.com`、`sentry.io`、`segment.io`、`observeit.net`、`static.cloudflareinsights.com` 等公共第三方域名，避免普通网站误走昂贵的 AI 住宅代理节点；补齐了 OpenAI（`AS401518`）与 Anthropic（`AS399358`）官方 IP/ASN，以及 `claude.com`、`clau.de`、`claudeusercontent.com`、`modelcontextprotocol.*`、`aistudio.google.com` 等最新域名。
- **本地覆写分离**：所有个人补充规则放在 `custom/`，定时同步只更新 `rules/`，且内容无实质变化时不产生多余提交。

## 规则列表

| 规则文件 | 说明 | Raw 地址 |
| --- | --- | --- |
| `Direct.list` | 高优先级直连（含 `ts.net` 等） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Direct.list` |
| `OpenAI.list` | OpenAI / ChatGPT / Sora / Codex | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/OpenAI.list` |
| `Claude.list` | Anthropic / Claude / Claude Code | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Claude.list` |
| `Gemini.list` | Google Gemini / AI Studio / DeepMind | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Gemini.list` |
| `Grok.list` | xAI / Grok（含 `grok.x.com`） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Grok.list` |
| `Muse.list` | Meta Muse / Meta AI（含 `ecto1` / `metaaivm` / 精准鉴权域名） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Muse.list` |
| `AI.list` | 综合 AI（OpenAI + Claude + Gemini + xAI + Meta Muse + Perplexity） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/AI.list` |
| `GitHub.list` | GitHub 及开发相关域名 | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/GitHub.list` |
| `PayPal.list` | PayPal 支付 | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/PayPal.list` |
| `Apple.list` | 苹果服务与 iCloud | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Apple.list` |
| `Microsoft.list` | 微软服务 | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Microsoft.list` |
| `Telegram.list` | Telegram 域名、IP 段与 ASN（均带 `no-resolve`） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Telegram.list` |
| `Twitter.list` | Twitter / X 域名与 IP 段（均带 `no-resolve`，已排除 `grok.x.com`） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Twitter.list` |
| `YouTube.list` | YouTube | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/YouTube.list` |
| `TikTok.list` | TikTok 国际版 | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/TikTok.list` |
| `ChinaMedia.list` | 国内流媒体 | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/ChinaMedia.list` |
| `GlobalMedia.list` | 国际流媒体（Netflix / Disney+ / Spotify 等） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/GlobalMedia.list` |
| `Google.list` | 谷歌服务 | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Google.list` |
| `Proxy.list` | 常用海外代理域名 | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Proxy.list` |
| `China.list` | 完整国内直连域名（减少国内网站额外 DNS 解析） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/China.list` |
| `domainset/China.txt` | 国内直连 `DOMAIN-SET` 版（内存占用极低，推荐 iOS/Mac 优先使用） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/domainset/China.txt` |
| `ChinaCIDR.list` | 国内 IPv4/IPv6 CIDR 兜底（会触发 DNS 解析） | `https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/ChinaCIDR.list` |

> 国内环境若拉取 GitHub Raw 较慢，可将前缀替换为 jsDelivr CDN：
> `https://cdn.jsdelivr.net/gh/gopkg-dev/surge-rules@main/rules/<Name>.list`

## 分流配置模板 (`templates/`)

仓库内置开箱即用的双端配置模板（已接入本仓库全部规则集与自托管图标，仅需替换 `机场订阅` 的 `policy-path`）：

- **macOS 模板**：[`templates/Surge-Mac.conf`](https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/templates/Surge-Mac.conf)（已预留原生 Tailscale + 增强模式共存配置）
- **iOS 模板**：[`templates/Surge-iOS.conf`](https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/templates/Surge-iOS.conf)（不含 Mac 进程规则，国内域名走 `DOMAIN-SET` 省内存）

## Surge 推荐 `[Rule]` 顺序

```ini
[Rule]
# > 本机与内网直连（Mac 使用原生 Tailscale 时保留）
PROCESS-NAME,io.tailscale.ipn.macsys.network-extension,DIRECT
IP-CIDR,100.64.0.0/10,DIRECT,no-resolve
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Direct.list,DIRECT

# > 智能助理（放在 Twitter / Google / Proxy 之前）
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/OpenAI.list,ChatGPT
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Claude.list,Claude
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Gemini.list,Gemini
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Grok.list,Grok
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Muse.list,Muse

# > 开发与支付
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/GitHub.list,GitHub
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/PayPal.list,PayPal

# > 苹果 / 微软 / 社交 / 流媒体 / 谷歌
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Apple.list,苹果服务
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Microsoft.list,微软服务
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Telegram.list,电报信息
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Twitter.list,Twitter
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/YouTube.list,油管视频
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/TikTok.list,国外媒体
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/ChinaMedia.list,国内媒体
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/GlobalMedia.list,国外媒体
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Google.list,谷歌服务

# > 通用代理与国内直连（大域名表推荐用 DOMAIN-SET，省内存且查询更快）
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/Proxy.list,节点选择
DOMAIN-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/domainset/China.txt,DIRECT

# > 局域网与 IP 兜底（放最后，避免提前触发本地 DNS 查询）
RULE-SET,LAN,DIRECT
RULE-SET,https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/rules/ChinaCIDR.list,DIRECT
GEOIP,CN,DIRECT
FINAL,Final,dns-failed
```

## 图标资源 (`icons/`)

所有策略组图标已托管在仓库 `icons/` 目录，分为两类：

1. **服务与核心图标**（`icons/<Name>.png`，23 个）：
   - Raw：`https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/icons/<Name>.png`
   - CDN：`https://cdn.jsdelivr.net/gh/gopkg-dev/surge-rules@main/icons/<Name>.png`
   - 包含：`Surge.png`、`Proxy.png`、`Direct.png`、`Final.png`、`Tailscale.png`、`AI.png`、`ChatGPT.png`、`Claude.png`、`Gemini.png`、`Grok.png`、`Muse.png`、`GitHub.png`、`PayPal.png`、`Google.png`、`Apple.png`、`Microsoft.png`、`Telegram.png`、`X.png`、`Twitter.png`、`YouTube.png`、`TikTok.png`、`ChinaMedia.png`、`GlobalMedia.png`

2. **全球国家与地区国旗图标**（`icons/flags/<ISO2>.png`，235 个统一 `108×108` 圆角风格 PNG，采用 **ISO 3166-1 alpha-2 两位大写国家代码**命名，来自 `Semporia/Hand-Painted-icon`）：
   - Raw：`https://raw.githubusercontent.com/gopkg-dev/surge-rules/main/icons/flags/<CODE>.png`
   - CDN：`https://cdn.jsdelivr.net/gh/gopkg-dev/surge-rules@main/icons/flags/<CODE>.png`
   - 常用示例：`HK.png`（香港）、`US.png`（美国）、`JP.png`（日本）、`TW.png`（台湾）、`CN.png`（中国）、`KR.png`（韩国）、`SG.png`（新加坡）、`MX.png`（墨西哥）、`CA.png`（加拿大）、`DE.png`（德国）、`GB.png`（英国）、`FR.png`（法国）、`NL.png`（荷兰）、`AU.png`（澳大利亚）、`BR.png`（巴西）、`TR.png`（土耳其）、`RU.png`（俄罗斯）、`AE.png`（阿联酋）、`EU.png`（欧盟）等（完整列表见 `icons/flags/` 目录）

## 自定义维护

1. **新增/调整个人域名**：直接编辑 `custom/*.list`，提交推送或在 GitHub Actions 手动点击 **Run workflow** 即可重新生成 `rules/`。
2. **新增上游源或新分类**：编辑 `config/sources.json`。
3. **新增或刷新图标**：编辑 `config/icons.json` 后运行 `python3 scripts/sync_icons.py`。
4. **本地构建验证**：
   ```bash
   python3 scripts/build.py
   ```
