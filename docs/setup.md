# 本地配置

[返回首页](../README.md) · [English](setup.en.md)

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

## 连接

- **手机**　启动前在同一个 PowerShell 窗口设置 `$env:MIB3_LAN = "电脑的局域网IPv4/前缀长度"`，再运行 `.\start-Q7.cmd`。支持 DHCP 分配的私网 IPv4，前缀长度 24 至 30。只在可信局域网使用，HTTPS 端口为 `8743`。
- **配对**　电脑按 F2，手机接入同一网络后扫码或输入一次性配对码。若手机需信任本机证书，只使用本次运行在 `.local` 里创建的公开根证书，并先核对 F2 显示的 SHA-256。配对码 5 分钟内有效，会话最长 8 小时。F2 可撤销访问。请勿公开二维码、私钥或运行目录。
- **模拟仪表**　仅支持另行运行的 AU651 0262 桌面服务。将 `MIB3_CLUSTER_DIR` 指向该服务的运行目录，内含 `service.json` 和 `pairing.json`。程序检查 `127.0.0.1:8262` 的监听进程和配对状态。未配置时独立运行。内部 SOME/IP 使用项目自定义服务号和双向 TLS。

## 自测

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe mmi.py --car 53600 --test
```

界面测试需要本地资源。`53600` 对应 Q7 4M，`58100` 对应 A6 C8。日志、截图、证书和偏好设置均留在 `.local`，该目录已排除在版本管理之外。
