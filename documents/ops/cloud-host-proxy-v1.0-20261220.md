# 云主机代理（mihomo）与 Clash 四环境客户端（Mac / Linux / Android / iOS）

> 状态：**已实施**（2026-12-22 · LLM-RADAR-CL037）· 2026-12-20 评估 · 对应观察项 **O-21**（云主机海外源）与议题「在云主机访问 Twitter」
> 订阅来源：跑路云订阅中心（`https://paoluz.link/subscribe`，2026-12-20 人工登录后取得订阅链接）
> 关联：`documents/pipeline/data-flow-v1.0-20260622.md`（两机分工）· `documents/ops/cl151-ensure-proxy-v1.0-20261024.md`（Mac 侧 FlClash 自愈）· `documents/ops/linux-deployment-v1.0-20260701.md`（云主机部署）

---

## 1. 现状（2026-12-20 实测）

| 项 | 实测 |
|:---|:---|
| 云主机出网（直连） | `x.com` / `twitter.com` / `github.com` / `huggingface.co` 全 `000`（8s 超时）；`google.com` 0.07s 失败；`baidu=200`、`mirrors.aliyun.com=301` ⇒ 仅国内可达 |
| 云主机进程/端口 | 无 `7890` 监听、无代理进程（clash/mihomo/v2ray 均无）、无 `*_proxy` env |
| 云主机采集结果 | 12-20 04:02 成功轮：**5/6 源**（`source_rate 0.833`，47 实体）— GitHub Trending 16 篇**成功**；HuggingFace Papers `ERR_CONNECTION_REFUSED` → 重试超时。12-19 两轮：4/6（0.667）。⇒ 不是「恒 4/6」，是「HF 恒败 + GitHub 偶通」 |
| Mac 侧（对照） | 系统代理在（`scutil --proxy`: HTTPEnable=1, 127.0.0.1:7890）；直连 x/hf 也超时，经 7890 则 `x=200`（0.75s）/`github=200` ⇒ Mac 的 Chrome 因**系统代理**走 7890 |
| FlClash 订阅 | 本机 FlClash profile DB：label `(∠・ω<)⌒Paoluz`，subType=meta，自动更新 24h；订阅 YAML 实测 **105 proxies / 368,662 B**，`mixed-port: 7890` / `allow-lan: false` / `mode: rule`；userinfo：download 5.78GB / total 343GB / expire 2027-12-18 |
| 跑路云站点教程 | `paoluz.link/tutorial` 仅 3 张卡（Windows/macOS → FlClash、iOS → Shadowrocket、Android → Clash for Android），**全页无 Linux 字样**；订阅中心客户端列表也无 Linux ⇒ **站点没有 Linux 客户端教程**，Linux 走 Clash Meta 内核（mihomo）自行装配 |
| 采集器代码 | `scripts/flclash_proxy.py`：非 Darwin 时 `is_running()` 恒 True、`ensure_ready()` 恒返回 ok（非 Darwin 跳过代理逻辑）；`_init_driver()` **未设** `--proxy-server` ⇒ 云端即装了代理，Chrome（Selenium）也不会用 |

## 2. 结合本仓任务项：必要性评估

| 任务项 / 分工 | 现状 | 装代理后的变化 | 必要性 |
|:---|:---|:---|:---|
| **O-21** 云主机海外源缺失 | 4/6 ~ 5/6；`_verify()` 阻断项只有「实体 4 维全 0 / 事件中位数新鲜度 >168h」⇒ `source_success_rate` 只记账不设门限，4/6 照常推送 | 云端 6/6（HF Papers 文章入快照） | **中低**：不阻断、不告警；数据完整性 +1~2 源 |
| 两机分工（data-flow）：Mac 主力 / 云兜底 | 云 04:00 夜补 + 16:00 白天兜底（CL036 共享 6h 节流） | 兜底轮也 6/6 | **低**：兜底职责是「不断档」，4-5/6 已达成；主数据由 Mac 6/6 覆盖 |
| X 热点采集（`twitter-collector.py`） | 仅 Mac；需登录态 CDP Chrome（`~/chrome-twitter-cdp`）；云主机无该 profile；1.8G 内存 | 仅网络可达 x.com；**仍需**把登录态 profile 搬上云 + Chrome/CDP 栈 | **高（若要 X 上云）**；但**当前无 CL/任务项要求 X 上云**，且搬 cookie 属凭据操作 |
| 「在云主机访问 Twitter」（本次议题） | 不可达 | `curl -x 127.0.0.1:7890 https://x.com` 200 | —（用户预期）；注意：这只解决「访问」 |

**结论（建议）**：从本仓任务项看，装 Clash 是**可选增强**而非必须 —— 现有 4-5/6 已过质量门禁、云兜底职责已成立、X 上云另有登录态与内存两笔账。若目标是「云主机 6/6 + 为将来 X 上云铺路」，则值得做（一次性成本见 §3）。另有一条**外部风险**需用户自决：在阿里云主机上常驻跨境代理客户端可能触碰服务条款/风控（本仓只记录、不评估合规）。

## 3. 复杂度分解

| 面 | 内容 | 量级 | 备注 |
|:---|:---|:---|:---|
| 订阅凭据 | 面板被 Cloudflare 盾挡（curl 403 / 无头浏览器 25s 未过）⇒ 需**可见 Chrome + 人工登录**（selenium attach `--remote-debugging-port=9333`）；面板 token 显示为掩码，须点「复制订阅链接」取剪贴板（126 字符） | 一次性 · S | 页面「授权状态」倒计时（~4min，可点刷新）只为面板展示；实测过头后复拉仍 200。token 只落 `600` 文件（本机 scratch 与云主机 `/etc/mihomo/config.yaml`），**不进 repo/文档/日志** |
| 云主机安装 | mihomo 二进制（`MetaCubeX/mihomo` latest v1.19.35，选 `linux-amd64-compatible`，云机 x86_64）+ 订阅 YAML → `/etc/mihomo/config.yaml` + systemd 单元 | 一次性 · S（~30 分钟） | 云机访问不了 GitHub ⇒ 二进制在本机经 7890 下 + 校 sha256 + scp |
| 采集器改造 | `_init_driver()`：当 `127.0.0.1:7890` 在监听（`socket` connect 判）加 `--proxy-server=http://127.0.0.1:7890`；`scripts/flclash_proxy.py` 非 Darwin 分支保持现状（不拉起 GUI 客户端） | S · 代码 1 处 + 测试 2 例 | Mac 侧同时命中 7890（与系统代理同端点，等价）⇒ 不改变 Mac 行为 |
| 长期运维 | ① 订阅每日更新（systemd timer：curl 订阅 → sha256 比对 → 变则 restart）；② mihomo 服务存活（Restart=on-failure，journalctl）；③ 机场到期（2027-12-18）/节点失效 | 常驻 · M | 多一个常驻服务 + 一份长期凭据 |
| 回退 | `systemctl disable --now mihomo`；`mv /etc/mihomo /etc/mihomo.bak` | S | 回到今天状态，无副作用（云端采集照常 4-5/6） |

**总评**：必要性 **中低** / 复杂度 **中**（一次性 S + 长期 M + 一条合规风险）。

## 4. 部署步骤（若实施）

> 不变式：token/订阅 URL 不出现在 repo、文档、日志、命令行回显；云端配置文件 `root:root 600`。

| # | 在哪 | 动作 |
|:-:|:---|:---|
| S0 | 本机 | 取订阅：`open -na "Google Chrome" --args --user-data-dir=<scratch>/paoluz-profile --remote-debugging-port=9333 https://paoluz.link/subscribe` → **人工登录** → 进入 `/subscribe` 点「复制订阅链接」→ `pbpaste` 落 `<scratch>/paoluz_sub_url.txt`（`chmod 600`）。实测脚本：`paoluz_attach.py`（selenium attach 9333） |
| S1 | 本机 | 经代理取 latest：`curl -s -x http://127.0.0.1:7890 https://api.github.com/repos/MetaCubeX/mihomo/releases/latest` → 取 `mihomo-linux-amd64-compatible-v1.19.35.gz` 的 `browser_download_url` → 下载 + `shasum -a 256` 记录 |
| S2 | 云主机 | `scp` 到 `/usr/local/bin/mihomo`（`chmod 755`）并 `./mihomo -v` 验版本 |
| S3 | 云主机 | `mkdir -p /etc/mihomo`；`curl -s -m 20 -x http://127.0.0.1:7890 -A "clash.meta/1.19.35" "$(cat sub_url)"` ← 注意：此时云端还没代理，需先**在 Mac 拉好**再 scp：本机 `curl -A clash.meta/1.19.35 <url> -o sub.yaml` → scp 到 `/etc/mihomo/config.yaml`（600）。订阅已带 `mixed-port: 7890` / `allow-lan: false` / `mode: rule` |
| S4 | 云主机 | `/etc/systemd/system/mihomo.service`：`ExecStart=/usr/local/bin/mihomo -d /etc/mihomo -f /etc/mihomo/config.yaml`、`Restart=on-failure`、`After=network-online.target` → `systemctl daemon-reload && systemctl enable --now mihomo` |
| S5 | 云主机 | 出网验证（§5 V1–V3） |
| S6 | 云主机（可选） | `/etc/systemd/system/mihomo-sub.service` + `.timer`（每日 03:30）：curl 订阅 → 与现行 config sha256 比对 → 变则备份 + 替换 + `systemctl restart mihomo`；脚本与订阅 URL 放 `/etc/mihomo/`（600） |
| S7 | 本仓 | 改 `_init_driver()` 加代理参数 + 2 例测试（7890 监听 ⇒ options 含 `--proxy-server`；不监听 ⇒ 不含）；跑 `tests/test_collect_interval.py` 等 + 全量 |
| S8 | 云主机 | 手动跑一轮：`./llm-radar-run.sh run`（或 `lr run`，会先 `_sync_remote` 拉新代码）→ 核 6/6（§5 V4） |
| S9 | 本仓 | 落本文件（状态改「已实施」）+ 台账 CL 登记 + 观察项 O-21 收口 |

## 5. 验证逻辑（V1–V7）

| # | 验证 | 命令 / 判据 | 期望 |
|:-:|:---|:---|:---|
| V1 | 服务在 | `ssh root@59.110.66.1 systemctl is-active mihomo` | `active`（rc 0） |
| V2 | 端口只听本机 | `ss -ltnp \| grep 7890` | `127.0.0.1:7890`（**不得** 0.0.0.0） |
| V3 | 经代理出网 | `curl -s -o /dev/null -m 10 -x http://127.0.0.1:7890 -w "%{http_code}" https://x.com`（同测 github / huggingface） | 200 / 200 / 200；直连对照仍 `000` |
| V4 | 云端采集 6/6 | `tail cache/logs/llm-radar-collector/collector.log` 看「抓取完成，6/6 个源成功」；`data/metrics.json` `source_success_rate == 1.0` 且 HuggingFace 文章数 > 0 | 6/6；`_verify()` 通过；auto-push 正常 |
| V5 | 节流未破（CL036 回归） | 下一 Mac 槽（`:40`）距上次成功 < 6h 应「跳过」；两机不重复抓取 | 只有 6h 节拍上的那一台真跑 |
| V6 | 本机回归 | `pytest tests/ -m "not selenium" --ignore=tests/test_cli.py --ignore=tests/test_selenium.py -q -n0`（已知 O-19 单例红不计） | 新测试通过、无新增红；CI 绿 |
| V7 | 24h 稳态 | 次日 04:00 / 16:00 云轮仍 6/6；`journalctl -u mihomo -p err --since "24 hours ago"` 无输出 | 服务重启 0 次、源 6/6 |

**失败回退**：任一步失败 → `systemctl disable --now mihomo` + `mv /etc/mihomo /etc/mihomo.bak-YYYYMMDD` → 云主机回到 4-5/6 现态（无写入副作用，采集/推送不受影响）。

## 6. 未决 / 风险

1. **必要性待用户裁定**：本仓无强制任务项依赖；装它是为「云端 6/6 + 将来 X 上云」铺路。
2. **阿里云条款/风控**：云主机常驻跨境代理客户端属外部合规面，本仓只登记。
3. **订阅凭据长期性**：订阅链接含 token（实测 105 节点 / 343GB 配额，到期 2027-12-18）；若 token 失效需再次人工登录面板刷新。（失效表现：`/etc/mihomo/config.yaml` 拉取 4xx 或节点失效；采集退化为 4-5/6，不阻断。）
4. **X 采集上云是另一笔账**：需复制登录态 Chrome profile（cookie）+ Chrome/CDP 栈 + 云机 1.8G 内存评估；不在本方案内。

## 7. 已取证事实（复跑命令）

```bash
# 云主机直连对照（2026-12-20）
ssh root@59.110.66.1 'for u in https://x.com https://github.com https://huggingface.co; do curl -s -o /dev/null -m 8 -w "$u %{http_code}\n" "$u"; done'   # → 000 ×3
ssh root@59.110.66.1 'grep -E "抓取完成|GitHub Trending|HuggingFace" cache/logs/llm-radar-collector/collector.log | tail -5'                          # → 5/6，HF 失败
# 本机系统代理 / 经 7890
scutil --proxy | grep -E 'HTTPEnable|HTTPPort'        # → 1 / 7890
curl -s -m 10 -x http://127.0.0.1:7890 -o /dev/null -w '%{http_code}\n' https://x.com   # → 200
```

## 8. 四环境客户端：Clash 安装与配置

> 订阅来源与取法同 §4 S0（本机可见 Chrome 登录 `paoluz.link/subscribe` → 点「复制订阅链接」）；订阅中心按客户端 UA 自动适配格式，
> **同一个链接四种客户端通用**（实测 UA `clash.meta/1.19.35` / `clash-verge/v1.10.5` / `mihomo` 返回同一份 368,662 B YAML）。
> 面板侧另有「环境检查」（`paoluz.link/envcheck`）可自测。站点教程只有 Windows/macOS（FClash）、iOS/iPadOS（Shadowrocket）、
> Android（Clash for Android）三张卡，**没有 Linux**（见 §1 实况）。

### 8.1 macOS — FlClash（站点教程写作 FClash）· 本机现状

| 步 | 动作 |
|:-:|:---|
| 1 | 下载安装：站点教程指向 GitHub 官方发布页（Windows `.exe` / macOS `.dmg`；教程注「macOS 推荐 8.9.0」，另有 Clash Verge 作备用/第三方镜像）。本机 `/Applications/FlClash.app` |
| 2 | 首次打开：系统设置 → 隐私与安全性 → 「仍要打开」（第三方应用授权） |
| 3 | 导入订阅：「配置」页 → 右上「+」→ 选 `URL` → 粘贴订阅链接 → 「完成」 |
| 4 | 选节点：「代理」页；自动选择或手动选低延迟节点（本机 `selected_map` = `🦊 PAOLUZ` 组 `🇺🇸 D40美国`） |
| 5 | 启动：主界面启动按钮；显示已连接即生效。本机实测系统代理 = HTTP 127.0.0.1:7890（`scutil --proxy`: HTTPEnable=1），`tun.enable=false` |
| 验 | `curl -x http://127.0.0.1:7890 -o /dev/null -w '%{http_code}' https://x.com` → 200 |

本仓相关：`scripts/flclash_proxy.py` 负责「X 采集前按需拉起 FlClash + 7890 探活」（`documents/ops/cl151-ensure-proxy-v1.0-20261024.md`）；FlClash 默认关闭不影响主采集。

### 8.2 Linux — mihomo（Clash Meta 内核）· 方案（未实施，见 §4 S1–S6）

| 步 | 动作 |
|:-:|:---|
| 1 | 站点无 Linux 教程/客户端卡 ⇒ 用 Clash Meta 内核 `mihomo`（`MetaCubeX/mihomo` latest v1.19.35，选 `linux-amd64-compatible`；云机 x86_64），不用站点 GUI 客户端 |
| 2 | 配置文件 = 订阅 YAML（实测 105 proxies / `mixed-port: 7890` / `allow-lan: false` / `mode: rule`）落 `/etc/mihomo/config.yaml`（root 600，token 不进 repo/日志） |
| 3 | systemd：`ExecStart=/usr/local/bin/mihomo -d /etc/mihomo -f /etc/mihomo/config.yaml`、`Restart=on-failure`、`systemctl enable --now mihomo` |
| 4 | 采集器侧：`_init_driver()` 加 `--proxy-server=http://127.0.0.1:7890`（仅 7890 监听时；**Linux 无系统代理，Chrome 不会自动走 7890**，见 §1） |
| 验 | §5 V1–V3：`systemctl is-active mihomo`=active · `ss -ltnp \| grep 7890`=127.0.0.1:7890 · `curl -x 127.0.0.1:7890` x/github/hf = 200 |

站点教程未涉及 Linux；GUI 客户端（如桌面版 Clash Verge / FlClash Linux 构建）**未取证**，本方案不采用。

### 8.3 Android — Clash for Android

| 步 | 动作（站点 `paoluz.link/tutorial` Android 卡） |
|:-:|:---|
| 1 | 下载客户端：APK（在线 / 离线安装包 / 备用镜像） |
| 2 | 导入订阅：订阅中心复制订阅链接 → 客户端侧边栏「Profiles」→ 粘贴托管配置链接 → 「Download」→ 选择导入的配置 |
| 2b | 自动更新：导入时可填分钟数（推荐 1440 = 每天） |
| 3 | 启动代理：点启动；若无法建立 VPN，检查是否有悬浮窗（xx球）运行，关掉即可 |
| 4 | 选节点：打开代理按钮选有效节点；**不要勾选 Direct**（= 不走代理） |
| 5 | 出站模式：规则（默认推荐，自动分流）/ 全局（全走节点）/ 直连 |
| 6 | 分应用代理：设置 → 网络 → 访问控制模式 → 「仅允许已选择的应用」→ 勾选海外应用 → 重启代理 |
| 注 | 下载订阅报 `Network Error`：General 面板先关闭 System Proxy 再试 |

### 8.4 iOS / iPadOS — Shadowrocket（小火箭）

| 步 | 动作（站点 `paoluz.link/tutorial` iOS 卡） |
|:-:|:---|
| 1 | 客户端：App Store **美区 Apple ID** 付费买断下载（站点不提供共享 ID/账号售卖） |
| 2 | 导入订阅：设置 → 服务器订阅 → 打开「打开时更新」→ 首页右上「+」→ 类型选 `Subscribe` → 备注 `Paoluz` → URL 粘贴订阅链接 |
| 3 | 配置规则：底栏「配置」→ 添加配置 → 粘贴配置链接 → 下载 → 点击远程文件新增项 → 「使用配置」→ 首页「全局路由」改「配置」 |
| 4 | 启用：首页选节点 → 顶部开关打开 → 访问 google 测试 |
| 注 | 节点更新：站点 FAQ「如何更新节点」；订阅页「复制配置」取配置链接 |

### 8.5 四环境共同注意

- 订阅链接含 token：只在本机/设备粘贴，**不写进 repo、文档、日志或 prompt**（本文与回执只写 label/长度）。
- 订阅中心「授权状态」倒计时（~4min，可点「刷新」）只影响面板展示；实测过期后复拉仍 HTTP 200（见 §1）。
- 订阅配额/有效期：download 5.78GB / total 343GB，expire 2027-12-18；token 失效时表现为拉取 4xx 或节点不通，四环境同样需重新登录面板刷新。
- 客户端命名：站点教程写 `FClash`，本机应用名 `FlClash`（同一 Flutter 客户端）；`Clash Verge` 站点列为 macOS 备用客户端。

---

## 9. 实施记录（2026-12-22 · LLM-RADAR-CL037 · 云主机 mihomo）

| 步 | 结果 |
|:-:|:---|
| S0 | 订阅链接由用户提供，仅落本机 scratch 600 文件（token 不入 repo/日志/回执） |
| S1 | mihomo v1.19.35 `linux-amd64-compatible`：`.gz` sha256 `798912cb…ed6f`，解压后 `ca4825ba…26d4` |
| S2 | `/usr/local/bin/mihomo`（755），`mihomo -v` = v1.19.35 linux amd64 |
| S3 | 订阅 YAML 370,419 B / 106 proxies / `mixed-port: 7890` / `allow-lan: false` / `mode: rule` → `/etc/mihomo/config.yaml`（root:root 600） |
| S4 | `mihomo.service`（`ExecStart=/usr/local/bin/mihomo -d /etc/mihomo -f /etc/mihomo/config.yaml`，`Restart=on-failure`）enabled + active |
| 坑 | 首启 **MMDB 下载卡死**：GeoSite.dat 自下载成功，但 `geoip.metadb` 从 GitHub release 下载超时（云主机直连）⇒ fatal。改为本机经 7890 下载 `geoip.metadb`（8.5MB）scp 到 `/etc/mihomo/geoip.metadb`（644）后正常。**云主机装 mihomo 必须预放 geoip.metadb** |
| S7 | 本仓 `a57c230`：`_local_proxy_server_arg()`（socket 探测，0.3s 超时）+ `_init_driver()` 7890 在听时加 `--proxy-server=http://127.0.0.1:7890`；`tests/test_collect_proxy.py` 3 例；全量 **729 passed**（基线 726 + 3） |
| V1 | `systemctl is-active mihomo` = active |
| V2 | `ss -ltnp` = `127.0.0.1:7890` + `127.0.0.1:9090`（external-controller），均回环 |
| V3 | 经 7890：x / github / huggingface 全 `200`；直连对照全 `000` |
| V4 | 云主机 `run --force`：**6/6 源成功**、`source_rate 1.0`、质量门禁通过、auto-push 60 changes；HF 热点 5 条入快照；`source_health.huggingface.consecutive_fails 0` |
| V5 | 留待下一 Mac 槽（:40）复核：距上次成功 <6h 应跳过 |
| V7 | 待 24h 后核 `journalctl -u mihomo -p err` 空、云轮仍 6/6 |
| 资源实测（对接 C5） | mihomo RSS 65–78MB、CPU 0.3–1.0%（<100MB / <5% 阈值，无需再议） |

**首轮 `run --force` 一次性失败（17:24，已处置）**：① HF 被「已降级源」跳过（`consecutive_fails 393 ≥ 3` 且 6h 冷却未过，`last_time 16:02`）⇒ 用 `run huggingface --force` 显式点名放行（1/1 成功、27 篇，源恢复 ok），随后全量 `run --force` 6/6；② 该轮 LLM 输出 44,675 字符 JSON 解析失败（重试 3 次同败）——次轮正常（68.7s / 57 实体）。教训：**降级源恢复需显式点名一次**，否则冷却窗内全量轮永远看不到它。
**未做**：S6 订阅刷新 timer（可选，未实施）；X 采集上云不在本方案。
**回退**：`systemctl disable --now mihomo && mv /etc/mihomo /etc/mihomo.bak-YYYYMMDD`（代码侧 `git revert a57c230`）。

---

## 10. 查云主机任务列表与执行记录（ops-hub · 127.0.0.1:8088）

> ops-hub 在云主机 `/home/admin/codespace/ops-hub`，`ops-hub.service` 只绑 `127.0.0.1:8088`；面板/API 只读，无启停按钮（`POST /hook/<task>` 另需 Bearer）。

| 方式 | 命令 | 说明 |
|:---|:---|:---|
| 面板（SSH 隧道） | `ssh -N -L 18088:127.0.0.1:8088 root@59.110.66.1` → 浏览器 `http://127.0.0.1:18088/` | 不公网暴露；结束 Ctrl-C 关隧道 |
| API（一行 JSON） | `ssh root@59.110.66.1 'curl -s http://127.0.0.1:8088/api/state'` | `tasks[]`：code / name / description / schedule / enabled / last_status / last_message / last_run_at；`runs[]`：最近 60 条 id / task / trigger / started_at / ended_at / status / message |
| CLI（同源） | `ssh root@59.110.66.1 'cd /home/admin/codespace/ops-hub && python3 hub.py state'` | 与 `/api/state` 同数据 |
| 日志 / 库 / 服务态 | `ssh root@59.110.66.1 'tail -50 /home/admin/codespace/ops-hub/logs/hub.log; systemctl is-active ops-hub; ss -ltnp \| grep 8088'` | SQLite：`/home/admin/codespace/ops-hub/hub.db`（表 tasks / runs） |

- 主机 crontab 两行（`ssh root@59.110.66.1 crontab -l`）：`0 4,16 * * * …/llm-radar.lab/llm-radar-run.sh`（本仓云主机采集）· `7 * * * * …/ops-hub/run.sh`（ops-hub 任务轮）。
- 现状口径（2026-12-22）：ops-hub `tasks` 表只有 `evernote_sync` 一条；llm-radar 云主机采集走主机 crontab 独立行、不经 hub.py 调度 ⇒ 不出现在任务表；面板暂不显示 mihomo（`/api/services` 属 daily-tracker CL115，待实施；CL115 定稿后 `/api/services` 白名单 crontab 输出可见上述两行）。
- 查本仓云主机采集本身：`ssh root@59.110.66.1 'tail -30 /home/admin/codespace/llm-radar.lab/cache/logs/llm-radar-collector/collector.log'` 与 `data/metrics.json`；查 mihomo：`ssh root@59.110.66.1 'systemctl is-active mihomo; ss -ltnp | grep 7890'`。
