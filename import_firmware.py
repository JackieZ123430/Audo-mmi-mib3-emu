"""Read the two UI partitions from a verified local P3695 archive."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_firmware import check, choose
from preflight import DEFAULT_ASSETS, validate_assets

PARTS = (
    (r"Data\HmiRes.UI_CL35_MIB3P_AU_ER_G4x_2102500PROD\0\hmi_ui_res.img",
     394264576, "369b9eeafda512a013e350bdc31c01e67d541dca44de9bdf70a5aa4aa2fc63a8", 0, "ui", 6960),
    (r"Data\MMX3.fs_opt_ivi_CL35_MIB3P_AU_ER_G4x_2102500PROD\11\opt_ivi_C3.img.swup",
     2705326208, "eda9011ec1631a3964e57047224d28ba5f0142227722e11a37d83883a976c602", 128, "opt", 127),
)

class Partition:
    def __init__(self, file, offset):
        self.file = file
        self.offset = offset
        self.seek(0)

    def read(self, n=-1):
        return self.file.read(n)

    def seek(self, pos, whence=0):
        if whence == 0:
            pos += self.offset
        result = self.file.seek(pos, whence) - self.offset
        if result < 0:
            raise ValueError("Invalid partition offset")
        return result

    def tell(self):
        return self.file.tell() - self.offset

    def seekable(self):
        return True

def members(volume, entry, prefix=()):
    if entry.is_encrypted or len(prefix) > 40:
        return
    for name, node in volume.read_dir(entry):
        if not name or name in (".", "..") or name.startswith("$TFFS_"):
            continue
        if any(c in name for c in '/\\:*?"<>|\x00') or node.is_encrypted:
            continue
        if node.is_indirect:
            node = volume._resolve_indirect(node)
        if node.is_encrypted:
            continue
        parts = prefix + (name,)
        if node.is_dir:
            yield from members(volume, node, parts)
        elif node.type.is_regular:
            yield parts, node

def copy_ui(image, offset, dest, expected):
    from kaitaistruct import KaitaiStream
    from tffsmount.interface import TFFS
    count = 0
    with image.open("rb") as file:
        volume = TFFS(KaitaiStream(Partition(file, offset)))
        for parts, entry in members(volume, volume.root):
            if dest.name == "opt" and parts[:3] != ("hmi", "ui", "app"):
                continue
            if dest.name == "ui" and parts[0] not in {"decorators", "esel", "i18n", "icons"}:
                continue
            path = dest.joinpath(*parts).resolve()
            if not path.is_relative_to(dest.resolve()):
                raise ValueError("Invalid resource path")
            if os.name == "nt" and not str(path).startswith("\\\\"):
                path = Path("\\\\?\\" + str(path))
            data = volume.read_file(entry)
            if len(data) != entry.size:
                raise ValueError("Incomplete file in partition")
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as out:
                out.write(data)
            count += 1
    if count != expected:
        raise ValueError(f"{dest.name} 文件数量异常 / Unexpected file count {count}, expected {expected}")
    print(dest.name, count, "个文件 / files", flush=True)

def seven_zip():
    configured = os.getenv("MIB3_7Z")
    options = [configured] if configured else [
        str(Path(os.getenv("ProgramFiles", r"C:\Program Files")) / "7-Zip" / "7z.exe"),
        shutil.which("7z.exe"), shutil.which("7zz.exe")]
    for tool in options:
        if tool and Path(tool).is_file():
            return str(Path(tool).resolve())
    raise ValueError("未找到 7-Zip。请安装 7-Zip 或设置 MIB3_7Z。 / 7-Zip not found.")

def prepare(path):
    dest = DEFAULT_ASSETS
    if not path.is_file() or check(path) != 0:
        raise ValueError("原始 .7z 校验失败 / Archive check failed")
    if dest.exists():
        validate_assets(dest)
        print("已存在匹配的资源，保留原目录。 / Existing resources verified.")
        return
    tool = seven_zip()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dest.parent).free < 4 * 1024 ** 3:
        raise ValueError("请预留 4 GiB 空间 / 4 GiB of free space required.")
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="mmi-import-") as temp:
        work = Path(temp)
        target = work / "files"
        print("正在读取两个界面分区 / Reading the two UI partitions ...", flush=True)
        subprocess.run([tool, "e", "-y", "-bd", "-bb0", "-mmt=2", "-o" + str(work),
                        "--", str(path.resolve()), *(x[0] for x in PARTS)], check=True, stdin=subprocess.DEVNULL)
        for relative, length, expected, skip, name, count in PARTS:
            image = work / relative.split("\\")[-1]
            with image.open("rb") as file:
                if image.stat().st_size != length or hashlib.file_digest(file, "sha256").hexdigest() != expected:
                    raise ValueError("分区校验失败 / Partition hash mismatch  " + name)
            copy_ui(image, skip, target / name, count)
        validate_assets(target)
        target.rename(dest)
    print("导入完成 / Import complete", dest)

if __name__ == "__main__":
    try:
        path = choose(sys.argv[1:])
        if not path:
            raise SystemExit(2)
        prepare(path)
    except (ValueError, OSError, subprocess.CalledProcessError, ImportError) as exc:
        print("导入中止 / Import stopped", exc, file=sys.stderr)
        raise SystemExit(1)
