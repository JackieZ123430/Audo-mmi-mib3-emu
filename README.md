# Audo-mmi-mib3-emu

简体中文 · [English](README.en.md)　|　[快速启动](#快速启动) · [界面截图](#界面截图)

在 Windows 上运行奥迪 MIB3 的中文车机界面，支持 **A6 C8** 和 **Q7 4M**。界面从你自己的 P3695 升级包读取。仓库提供模拟器、导入工具和运行截图，固件由使用者自行准备。

[![MIB3 中文主页，电台、媒体、电话、导航、车辆、收藏、设置和帮助](docs/screenshots/home.png)](docs/screenshots/home.png)

## 核对固件

把**原始 `.7z` 文件**拖到 [Check-Firmware.cmd](Check-Firmware.cmd) 上即可核对。改名不影响结果，重新压缩会改变校验值。

| 项目 | 测试样本 |
| --- | --- |
| 版本 | `MPR3_ER_AU_P3695`（欧洲） |
| 介质号 | `8W0906961CJ` |
| 文件 | `MPR3_ER_AU_P3695 8W0906961CJ.7z` |
| 大小 | 5,849,299,798 字节 |

**SHA-256** · [SHA256SUMS](SHA256SUMS)

```text
d0f60633a09eea41d3affcfadd9ba613fe95b436f31f8cf68a271d771e21f1ed
```

该值用于比对完整压缩包。它只说明文件与测试样本一致，无法证明来源或实车兼容性。

## 快速启动

1. 在 Windows 64 位系统安装 [Python 3.14](https://www.python.org/downloads/windows/) 和 [7-Zip](https://www.7-zip.org/)。让 `python.exe` 在命令行可用，预留 4 GiB 临时空间。
2. [下载源码 ZIP](https://github.com/JackieZ123430/Audo-mmi-mib3-emu/archive/refs/heads/main.zip) 并解压。把有权使用的原始固件拖到 `Setup.cmd` 上。首次安装会联网获取 Python 依赖，然后在本地校验、导入。
3. 双击 `start-Q7.cmd` 或 `start-A6.cmd`。

导入器只读取未加密的界面程序和资源，保存在仓库旁的 `MIB3-data/P3695`。已有资源时见[手动配置](docs/setup.md)。

| 快捷键 | 操作 |
| --- | --- |
| F2 | 手机配对与撤销 |
| F5 / F6 | 刷新界面 / 切换车型 |
| F7 / F11 | 选择本地音频目录 / 全屏 |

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
<summary>手机控制 · 查看竖屏网页</summary>

以下两张截图来自电脑上的手机尺寸浏览器，分别展示驾驶模式和媒体列表。

<p align="center">
  <a href="docs/screenshots/mobile-drive.png"><img src="docs/screenshots/mobile-drive.png" alt="手机网页驾驶模式" width="235"></a>
  <a href="docs/screenshots/mobile-media.png"><img src="docs/screenshots/mobile-media.png" alt="手机网页媒体列表" width="235"></a>
</p>

</details>

## 功能范围

本地音频可实际播放。电台、电话、座椅和车辆设置使用模拟数据。手机局域网控制和 AU651 模拟仪表联动默认关闭，开启方式见[连接说明](docs/setup.md#连接)。

项目运行车机界面和本地服务，整机启动、地图导航、蜂窝通话与实车控制均未实现。项目与 Audi AG 无隶属关系。请勿提交原厂资源、配对码、证书或日志。
