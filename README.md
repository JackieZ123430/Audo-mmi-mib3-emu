# Audo-mmi-mib3-emu

简体中文 · [English](README.en.md) · [配置与运行](docs/setup.md) · [界面截图](#界面截图) · [AGPLv3](LICENSE)

**[下载 Windows x64 单文件 EXE · v1.0.0 · 426 MiB](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu.exe)**　[发布说明](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/tag/v1.0.0) · [SHA-256](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/SHA256SUMS.txt) · [桌面版源码](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu-v1.0.0-desktop-source.zip)

EXE 已内置 P3695 界面和运行库，无需安装 Python 或另行导入固件。双击进入 Q7 4M 中文主页，按 **F6** 切换 A6 C8。桌面版保留本机模拟仪表联动，已移除手机控制和局域网监听。

**在 Windows 上直接运行 Audi MIB3 P3695 的 Angular 车机界面。** 同一套程序可加载 A6 C8 和 Q7 4M 两种车型配置。Qt WebEngine 执行原包里的 JavaScript、路由和组件。本项目提供它们依赖的车辆状态、媒体播放、配置存储与模拟仪表连接。

最能看出各层分工的是一次驾驶模式切换。点击“动态”时，原有组件更新当前配置，本地适配器读出 `dynamic_sport`，将它编码为一个字节 `03`。连接 AU651 模拟仪表后，仪表必须再发回一笔模式为 `3` 的新状态，这次写入才算成功。[直接看报文](#一笔驾驶模式写入)

[![MIB3 中文主页，电台、媒体、电话、导航、车辆、收藏、设置和帮助](docs/screenshots/home.png)](docs/screenshots/home.png)

## 版本区别

| 文件 | 包含内容 | 所需资源 |
| --- | --- | --- |
| [Windows x64 单文件 EXE](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu.exe) | P3695 界面、本地服务、Qt 和 Python 运行库 | 首次运行约需 670 MiB 用户缓存空间 |
| [桌面版源码包](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu-v1.0.0-desktop-source.zip) | 对应 EXE 的车机源码、C# 启动器、打包脚本和测试 | 可复用已校验的 EXE 内置资源，或使用已导入的 P3695 目录和三段本地 WAV |
| [仓库源码](docs/setup.md) | 保留可选手机控制的 Python 开发版 | Python 依赖和有权使用的原始升级包，或已导入的界面资源 |

<details>
<summary>核对 v1.0.0 Windows EXE 的 SHA-256</summary>

文件大小为 **446,848,000 字节**，未做 Authenticode 签名。以下摘要与 [Release 校验文件](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/SHA256SUMS.txt) 一致。

```text
1ea7128273dc476e631e76bd5db7e28c523a835be17f15d122778ed3847dbfe4
```

仓库中的 [SHA256SUMS](SHA256SUMS) 对应原始固件 7z 文件。两者的[校验方法](docs/setup.md#桌面发行版)已分开说明。

</details>

## 模拟范围

| 层 | 实际执行的内容 | 边界 |
| --- | --- | --- |
| 界面 | 原包的入口、Angular 编译产物、按需加载的页面、字体和中文资源 | 运行在桌面 Chromium 中，未启动原厂内核或整机系统 |
| 服务 | 本地 VIWI 风格资源、车型配置、可持久化的部分设置 | 电台、电话、座椅和灯光使用模拟数据，导航入口没有接入地图引擎 |
| 媒体 | Qt Multimedia 解码本地音频并回传播放状态 | 播放列表来自电脑，未连接原厂音响或收音硬件 |
| 仪表 | 同机可选的 AU651 0262 模拟仪表，经本地桥接交换状态与驾驶模式 | SOME/IP 服务号和载荷由本项目定义，未连接实车总线 |

```mermaid
flowchart TD
  A["P3695 升级包"] -->|按分区读取| B["应用文件与静态资源"]
  B -->|mmilab://app| C["Qt WebEngine · 原版 Angular HMI"]
  D["adapter.js · 启动参数与车型"] -->|DocumentCreation| C
  C <-->|Observable| E["services.js · 本地资源及订阅"]
  E <-->|audio.js / QWebChannel| F["Qt Multimedia 与本机偏好"]
  C <-->|mmiDriver| G["panel.py · Qt 主线程"]
  G <-->|状态与命令| H["gateway.py · asyncio 线程"]
  H <-->|本机 SOME/IP · 双向 TLS| I["cluster.py · 桌面适配器"]
  I <-->|回环 WebSocket| J["可选 AU651 0262 服务"]
```

## 从升级包到页面

### 两个分区，两个读取起点

样本为欧洲版 `MPR3_ER_AU_P3695 8W0906961CJ.7z`，共 **5,849,299,798 字节**。下面的 [SHA-256](SHA256SUMS) 对应整个原始压缩包。重新打包会改变摘要，文件改名不会。它用于识别测试样本，实车刷写兼容性另需核实。

```text
d0f60633a09eea41d3affcfadd9ba613fe95b436f31f8cf68a271d771e21f1ed
```

| 7z 内的目标文件 | 文件长度（字节） | TFFS 逻辑零点 | 导入范围 | 文件数 |
| --- | ---: | ---: | --- | ---: |
| `hmi_ui_res.img` | 394,264,576 | `0x00` | `ui/{decorators,esel,i18n,icons}` | 6,960 |
| `opt_ivi_C3.img.swup` | 2,705,326,208 | `0x80` | `opt/hmi/ui/app` | 127 |

[导入器](import_firmware.py#L15-L87)把 `.swup` 内偏移 128 字节的位置映射为 TFFS 的逻辑零点。文件系统读逻辑位置 `n`，底层文件读 `n + 128`。核对分区 SHA-256 时仍覆盖**整个文件**，包括前 128 字节。程序只读遍历允许的目录，跳过加密条目，解析间接节点后再检查一次加密标志。

仓库开发版的[导入流程](import_firmware.py#L100-L126)先核对整包和两个分区，再检查导出文件大小及数量。全部通过后，临时目录才会改名为 `P3695`。已有资源走[启动前检查](preflight.py#L10-L35)，抽查入口、主程序、依赖包、车辆模块及中文语言包共五项指纹。两种检查的覆盖范围不同。

### 本地 URL 如何找到文件

[`Assets.requestStarted`](mmi.py#L42-L67)为两个目录提供统一来源 `mmilab://app`。这样，入口页的相对路径、Angular 延迟加载的代码块和语言包可以沿用原来的 URL 结构。

| 页面请求 | 本地读取 |
| --- | --- |
| `/index.html`、`/main.…js`、车辆页面代码块 | `opt/hmi/ui/app/` 下的对应文件 |
| `/decorators/…`、`/esel/…`、`/icons/…` | `ui/` 下同名路径 |
| `/i18n/ten-inch/zh_CN.json` | 同名文件缺失时读取 `.json.gz`，解压后返回 `application/json` |

处理器先解码 URL、拒绝路径跳转并核对解析后的目录边界，再用隶属请求对象的 `QBuffer` 返回数据。页面使用独立的内存配置，拦截器只放行应用来源与 `data`、`blob`、`about`。车机页面本身无需 HTTP 服务。

## 页面为何能离开主机运行

**加载文件只解决了渲染入口。** 原组件还会查询系统配置、用户、语言、车辆和持久化条目。某个资源即使没有数据，组件仍可能依赖它发出第一条响应。这里区分“返回空列表”和“始终没有发值”。

1. [`mmi.py`](mmi.py#L153-L175)把本机播放列表、设置、`adapter.js` 和 `services.js` 组成启动脚本，在 `DocumentCreation` 阶段注入页面的主执行环境。
2. [`adapter.js`](mmi_link/adapter.js#L35-L76)把 `labOptions` 注册到 `webpackJsonp` 队列，在当前样本的运行时中取得服务类型和 RxJS。配置服务保留原型，只覆盖需要在本机提供的 getter，例如 `configurations`、`components` 和 `persistenceentries`。`last-mode` 返回 `["main","home"]`。
3. [`services.js`](mmi_link/services.js#L1-L85)用 `Proxy` 将 `retrieve…Objects`、`retrieve…Object`、`retrieve…Count` 映射到分页、单项和计数查询。`watch` 异步送出首值，按资源键订阅，过滤相同快照。`autosubscribe: false` 的查询送出一次结果后结束，退订时清理定时器和回调。
4. [语言切换](mmi_link/adapter.js#L132-L145)在 `au3-main` 可用后进入 Angular 的 `NgZone`，调用 `changeLanguage('zh_CN')`，使组件更新和模板渲染进入同一次变更检测流程。

例如在模拟电台里收藏一个台站，[收藏逻辑](mmi_link/services.js#L447-L493)按台站 ID 重建 `radio/favorites`，修正当前选择，再通过 `notify` 唤醒列表订阅者。页面收到的是新资源快照。跨次启动保留的是台站 ID，资源对象在启动时重建。

### 何时算进入主页

Chromium 的 `loadFinished` 可能早于组件初始化。程序在 [`readiness` 和 `result`](mmi.py#L161-L215) 中检查 `au3-home-screen` 的 Angular 实例、当前车型、中文“车辆”文字、图标加载数和网格位置。默认页为 0 时，在组件已有至少 8 个条目后调用 `moveToPage(1)`。至少 8 张主页图片解码成功且电台图块左边界落在预期范围内，才撤掉加载遮罩。

[界面回归测试](mmi.py#L224-L265)通过 Qt 鼠标事件实际进入“车辆 → 车辆数据”和“设置 → 通用”。每次点击都要求 URL 路由与可见文字同时匹配，可识别路由已切换、页面依然空白的情况。

> **版本依赖**　`DB1y`、`pgjS`、`orAb`、`TpwV` 等模块标识、`webpackJsonp` 队列和 `ng.probe` 来自这一版构建。其他 MIB3 分支需要重新核对模块、服务结构与组件探测点。单独替换版本号或 SHA-256 无法验证这些接口。

## 一笔驾驶模式写入

[车型适配](mmi_link/adapter.js#L80-L129)从包内模拟服务的工厂创建驾驶模式实例。HMI 保留自己的选项列表和页面逻辑。桥接层只在名称和数字之间转换，Q7 额外补入本地 `lift` 配置。

| 车型 | 配置 ID | 桥接允许的模式 |
| --- | --- | --- |
| A6 C8 | `58100` | `1 comfort`、`2 auto_normal`、`3 dynamic_sport`、`5 efficiency`、`7 individual` |
| Q7 4M | `53600` | 上述五项，加 `4 offroad_level_1` 和 `6 lift` |

**用户点击 → 服务请求。** `updateGeneralSettingObject` 的包装函数先调用原更新逻辑，然后读取新的 `activeProfile`。本地变更队列最多保留四项。[Qt 主线程](mmi_link/panel.py#L161-L191)在驾驶模式页约每 46 ms 读取一次，其他页面约每 265 ms 读取一次，优先处理本批最后一次选择。反向同步时，`sending` 标志抑制回写，避免一次仪表更新又被当成新点击。重载页面时，代次编号让过期回调失效。

**服务请求 → 仪表回读。** [本地网关](mmi_link/gateway.py#L150-L187)把请求交到 asyncio 线程。`Link` 在 `127.0.0.1` 的动态 TCP 端口上建立双向 TLS 1.3 连接。客户端用 `GET` 取初始状态，后续通过 `EVENT` 接收变化。客户端和服务端都在本项目中，仪表侧另用回环 WebSocket。这里没有 SOME/IP-SD 广播。

两段连接各自验证对端。[本机身份模块](mmi_link/identity.py#L95-L105)在进程内生成短期 CA、服务端证书和客户端证书，双方都要求验证证书。这个握手只证明本机 SOME/IP 两端互信。仪表是否已经配对，要另查 WebSocket 服务。

[仪表适配器](mmi_link/cluster.py#L11-L110)核对 `127.0.0.1:8262` 的监听 PID 后，才向本机服务提供配对凭据，随后核对欢迎消息与 `0262` 版本。写入前记录接收计数，发送 `mode` 后每 20 ms 检查一次，最多 96 次。只有以下两个条件同时成立，桥接层才会确认写入。

- 收到**更新的**状态，`received > counter`。
- 该状态中的 `mode` 与请求一致。仅有发送成功，或一条碰巧相同的旧状态，都不足以确认写入。

客户端按会话号匹配应答，最长等 2.6 秒。超过 3 秒未更新的仪表状态会被视为过期。独立运行时可在本机切换页面和模式，不会产生仪表确认。

### 可复算的报文

[`someip.py`](mmi_link/someip.py#L5-L46)使用网络字节序。固定头 `!HHIHHBBBB` 为 16 字节，`Length` 计算从 Client ID 起的 8 字节头部加上载荷。服务号为 `0x6D33`，方法 `0x0001` 读取、`0x0002` 写模式、`0x8001` 通知。请求客户端为 `0x4101`，通知使用 `0`。

下面三行分别是会话 `0x002A` 切换到动态模式的请求、成功应答和未确认时的错误应答。两种应答是互斥结果。示例展示 TLS 封装前的应用层字节。

```text
6d 33 00 02 00 00 00 09 41 01 00 2a 01 01 00 00 03
6d 33 00 02 00 00 00 09 41 01 00 2a 01 01 80 00 03
6d 33 00 02 00 00 00 08 41 01 00 2a 01 01 81 04
```

状态体使用 `!IBBBBBbHHhH`，共 18 字节。以下是一个手工指定输入、由编码器生成的样本。

```text
00 00 12 34 0f 03 01 01 02 04 02 d5 09 10 ff fb 02 00
```

| 载荷偏移 | 字段 | 样本解读 |
| --- | --- | --- |
| `0–3` | 递增序号，uint32 | `0x1234` |
| `4` | 位 0 至 4 依次表示已配对、屏幕开启、点火、发动机、存在回读数据 | `0x0F`，前四位为 1 |
| `5–9` | 模式、布局、电源、挡位位置、实际挡位 | `3 / 1 / 1 / 2 / 4`，最后一项为有符号数 |
| `10–13` | 车速 × 10、转速 | `0x02D5 ÷ 10 = 72.5 km/h`，`0x0910 = 2320 rpm` |
| `14–17` | 有符号气温 × 2、剩余里程 | `−5 ÷ 2 = −2.5 °C`，`512 km` |

[协议测试](tests/test_protocol.py)直接比对两份 README 的十六进制内容，还覆盖 TCP 分段和连续消息、异常长度、截短载荷、会话号回绕、双向 TLS 往返、旧状态及错误模式。回环测试使用临时状态源，不依赖外部仪表。

## 媒体和偏好如何跨越浏览器边界

- **媒体**　[`audio.js`](mmi_link/audio.js#L14-L27)经 QWebChannel 只传曲目索引、播放状态与可选跳转时间。[Python 播放器](mmi_link/audio.py#L87-L115)校验索引和时间范围，从本机已枚举的列表选择文件。`QMediaPlayer` 再把位置、时长、错误和结束事件传回 [`mmiPlayback.sync`](mmi_link/services.js#L139-L184)，界面上的进度来自播放器。
- **偏好**　[`Store`](mmi_link/preferences.py)按车型分开保存设置，限制键名、取值和读入大小。有效变更先写 `.part`，再用 `os.replace` 替换目标文件。页面携带本次加载的标识，旧页面的延迟保存不会写进新页面的配置。支持的字段见[本地设置绑定](mmi_link/services.js#L394-L444)。

## 仓库开发版的可选手机通道

手机端显示同一个车机视图。默认未指定 `MIB3_LAN` 时，不启动局域网监听。启用后，[网关](mmi_link/gateway.py#L107-L149)限制客户端子网、Host 和 Origin，HTTPS 页面与 WSS 画面使用同一来源。一次性配对码有效 5 分钟，成功后作废，当前进程中的会话最长保留 8 小时。撤销配对会使已有会话失效。

[画面采集](mmi_link/panel.py#L211-L233)仅抓取车机组件，编码队列容量为 1。[发送端](mmi_link/gateway.py#L286-L312)给 JPEG 加上 `M` 或 `C` 来源标识和 4 字节大端序号，最多保留两个未确认帧。最早的帧超过 3 秒没有应答时，发送端清空未确认记录，重新发送当前画面。输入还要匹配会话、流编号和页面代次，超过 480 ms 的操作会被丢弃。帧回执统计、浏览器绘制帧率与 Qt 绘制次数分别记录。

## 界面截图

点击图片查看原图。播放器使用本机测试音频。

| A6 C8 · 动态模式 | Q7 4M · 全路况模式 |
| :---: | :---: |
| [![A6 C8 · 动态模式](docs/screenshots/a6-dynamic.png)](docs/screenshots/a6-dynamic.png) | [![Q7 4M · 全路况模式](docs/screenshots/q7-allroad.png)](docs/screenshots/q7-allroad.png) |

| 左侧座椅 · 波浪按摩 | 氛围灯 · 海滨风格 |
| :---: | :---: |
| [![左侧座椅 · 波浪按摩](docs/screenshots/seat-massage.png)](docs/screenshots/seat-massage.png) | [![氛围灯 · 海滨风格](docs/screenshots/ambient-lighting.png)](docs/screenshots/ambient-lighting.png) |

| 本地音频播放 | 模拟电台 · FM 93.4 |
| :---: | :---: |
| [![本地音频播放](docs/screenshots/media.png)](docs/screenshots/media.png) | [![模拟电台 · FM 93.4](docs/screenshots/radio.png)](docs/screenshots/radio.png) |

<details>
<summary>仅仓库开发版 · 手机控制网页</summary>

以下两张截图来自电脑上的手机尺寸浏览器，分别展示驾驶模式和媒体列表。

<p align="center">
  <a href="docs/screenshots/mobile-drive.png"><img src="docs/screenshots/mobile-drive.png" alt="手机网页驾驶模式" width="235"></a>
  <a href="docs/screenshots/mobile-media.png"><img src="docs/screenshots/mobile-media.png" alt="手机网页媒体列表" width="235"></a>
</p>

</details>

## 许可与资源

本项目原创代码采用 [GNU Affero General Public License v3.0](LICENSE)（`AGPL-3.0-only`）。仓库提供源码、校验值和运行截图。桌面发行版已内置运行所需的原厂界面资源，仓库开发版需自行导入。原厂程序、界面素材、商标和第三方组件的权利归各自权利人所有。项目与 Audi AG 无隶属关系。
