"""Offline prerequisite check. Does not install or download software."""
from pathlib import Path
import hashlib
import importlib.metadata as md
import os
import sys

DEFAULT_ASSETS=Path(__file__).resolve().parent.parent/'MIB3-data'/'P3695'

# Fingerprints only. The original program and resource files are external inputs.
FINGERPRINTS={
    'opt/hmi/ui/app/index.html':'0fee42532ceeb22d38b2c94e1b41bdbc86e505da6a5d829b14e201b1268bcc62',
    'opt/hmi/ui/app/main.17a1455a44197c571024.js':'358247f3893472b1936ed642fb7a7d90d0cd57a234a293685d07dcf569d1d685',
    'opt/hmi/ui/app/vendor.34f22af5ffbffad14cd9.js':'a1b8362d7f4ee409ba7f8814f6d84b466b71ceecb3f1014bba7d354a525fd18e',
    'opt/hmi/ui/app/car-car-module-ngfactory.aa9ca3f1a6b33fa17c03.js':'e229aeced32f11899ae0ce229ea27092638d7f6b657fc7241d225c4d7ece7b4e',
    'ui/i18n/ten-inch/zh_CN.json.gz':'050af7c175801a9c323f0ec074e010d4c5722707146d2ca92b589bcebbcbe6b7'
}
def resolve_assets():
    configured=os.getenv('MIB3_ASSETS','').strip()
    if not configured and not DEFAULT_ASSETS.is_dir():
        raise ValueError('请先运行 Setup.cmd 导入 P3695，或设置 MIB3_ASSETS。 / Run Setup.cmd or set MIB3_ASSETS.')
    return validate_assets(Path(configured).resolve() if configured else DEFAULT_ASSETS)

def validate_assets(root):
    if root.is_relative_to(Path(__file__).resolve().parent):
        raise ValueError('请将原厂资源放在仓库外。')
    try:
        for name,expected in FINGERPRINTS.items():
            f=root/name
            if not f.is_file() or not f.resolve().is_relative_to(root):
                raise ValueError('缺少本地文件或路径不匹配  '+name)
            if hashlib.sha256(f.read_bytes()).hexdigest()!=expected:
                raise ValueError('与已测试的 P3695 版本不同  '+name)
        for sub in ('decorators','esel','icons','i18n'):
            if not (root/'ui'/sub).is_dir():raise ValueError('缺少资源目录  ui/'+sub)
    except OSError as exc:
        raise ValueError('读取本地界面资源失败  '+type(exc).__name__) from exc
    return root

def main():
    if sys.platform!='win32' or sys.version_info<(3,12):
        print('当前版需要 Windows 及 Python 3.12 或以上。测试环境为 Python 3.14。')
        return 1
    errors=[]
    for line in Path(__file__).with_name('requirements.txt').read_text('utf8').splitlines():
        if not line or line.startswith('#'):continue
        name,want=line.split('==') if '==' in line else (line.split('>=')[0],None)
        try:have=md.version(name)
        except md.PackageNotFoundError:errors.append('缺少依赖  '+name);continue
        print(name,have,'' if not want or have==want else '  已测版本 '+want)
    try:
        resolve_assets()
        print('P3695 样本文件校验通过，共',len(FINGERPRINTS),'项。')
    except ValueError as exc:errors.append(str(exc))
    for msg in errors:print(msg)
    return 2 if errors else 0
if __name__=='__main__':raise SystemExit(main())
