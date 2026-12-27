# 本地配置

[返回首页](../README.md) · [English](setup.en.md)

## 桌面发行版

[下载 Windows x64 单文件 EXE](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu.exe) · [查看 v1.0.0 发布说明](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/tag/v1.0.0) · [桌面版源码](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/Audo-mmi-mib3-emu-v1.0.0-desktop-source.zip)

EXE 已包含界面程序、静态资源和 Qt、Python 运行库。启动器使用 Windows 的 .NET Framework。文件未做 Authenticode 签名，可在下载目录用 PowerShell 核对。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\Audo-mmi-mib3-emu.exe
```

预期 SHA-256 · [SHA256SUMS.txt](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/releases/download/v1.0.0/SHA256SUMS.txt)

```text
1ea7128273dc476e631e76bd5db7e28c523a835be17f15d122778ed3847dbfe4
```

双击打开中文主页。F5 刷新，F6 切换车型，F7 选择本地音频目录，F11 切换全屏。首次启动默认 Q7 4M，之后记住上次使用的车型。缓存和偏好设置位于 `%LOCALAPPDATA%\AudoMMI\P3695`。启动器会校验已有运行文件，缺件或损坏时使用内置文件恢复。

桌面版不含手机配对、控制网页或局域网控制端口。原厂“电话”入口仍显示模拟数据。地图导航和实车控制未接入。

## 仓库开发版配置

以下部分适用于仓库的 Python 源码，包含可选手机连接。使用上面的单文件 EXE 可直接跳过。


1. 在 Windows 64 位系统安装 [Python 3.14](https://www.python.org/downloads/windows/) 和 [7-Zip](https://www.7-zip.org/)。让 `python.exe` 在命令行可用，预留 4 GiB 临时空间。
2. [下载源码 ZIP](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/archive/refs/heads/main.zip) 并解压。把有权使用的原始固件拖到 `Setup.cmd` 上。首次安装会联网获取 Python 依赖，然后在本地校验、导入。
3. 双击 `start-Q7.cmd` 或 `start-A6.cmd`。

导入器只读取未加密的界面程序和资源，保存在仓库旁的 `MIB3-data/P3695`。已有资源时见[手动配置](#已经提取了资源)。

| 快捷键 | 操作 |
| --- | --- |
| F2 | 手机配对与撤销 |
| F5 / F6 | 刷新界面 / 切换车型 |
| F7 / F11 | 选择本地音频目录 / 全屏 |

核对原包可直接将文件拖到 [Check-Firmware.cmd](../Check-Firmware.cmd)。[样本校验值](../SHA256SUMS) 针对原始 7z 文件。

## 只核对升级包

校验只用 Python 标准库，全程本地只读。命令行支持带空格的路径。

```powershell
python .\check_firmware.py "D:\Firmware\MPR3_ER_AU_P3695 8W0906961CJ.7z"
```

退出码 `0` 表示大小和 SHA-256 都一致，`1` 表示文件不匹配，`2` 表示未选择文件或读取失败。

## 已经提取了资源

先在仓库外准备目录，保留下列层级。

```text
P3695/
├── opt/hmi/ui/app/index.html
└── ui/
    ├── decorators/
    ├── esel/
    ├── i18n/
    └── icons/
```

在源码目录打开 PowerShell。把示例路径换成自己的目录。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:MIB3_ASSETS = "D:\Firmware\P3695"
.\start-Q7.cmd
```

若从原包导入，`Setup.cmd` 安装额外的读取依赖，先校验整个压缩包，再校验两个分区。读取使用 [tffsmount](https://github.com/NetherlandsForensicInstitute/tffsmount) 的只读接口，跳过加密条目。自定义 7-Zip 安装路径时设置 `MIB3_7Z` 指向 `7z.exe`。

## 仓库开发版连接

- **手机**　启动前在同一个 PowerShell 窗口设置 `$env:MIB3_LAN = "电脑的局域网IPv4/前缀长度"`，再运行 `.\start-Q7.cmd`。支持 DHCP 分配的私网 IPv4，前缀长度 24 至 30。只在可信局域网使用，HTTPS 端口为 `8743`。
- **配对**　电脑按 F2，手机接入同一网络后扫码或输入一次性配对码。若手机需信任本机证书，只使用本次运行在 `.local` 里创建的公开根证书，并先核对 F2 显示的 SHA-256。配对码 5 分钟内有效，会话最长 8 小时。F2 可撤销访问。请勿公开二维码、私钥或运行目录。
- **模拟仪表**　仅支持另行运行的 AU651 0262 桌面服务。将 `MIB3_CLUSTER_DIR` 指向该服务的运行目录，内含 `service.json` 和 `pairing.json`。程序检查 `127.0.0.1:8262` 的监听进程和配对状态。未配置时独立运行。内部 SOME/IP 使用项目自定义服务号和双向 TLS。

## 自测

协议测试使用临时证书和回环端口，不依赖固件或外部仪表。界面测试需要已导入的资源。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe mmi.py --car 53600 --test
```

界面测试需要本地资源。`53600` 对应 Q7 4M，`58100` 对应 A6 C8。日志、截图、证书和偏好设置均留在 `.local`，该目录已排除在版本管理之外。
