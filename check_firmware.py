"""Compare an existing firmware archive with the tested P3695 sample. Offline, read only."""
import hashlib
from pathlib import Path
import sys

SIZE = 5_849_299_798
SHA256, NAME = Path(__file__).with_name("SHA256SUMS").read_text("ascii").strip().split("  ", 1)

def check(path, expected=SHA256, size=SIZE):
    """Return a digest only after reading the entire archive, never an extracted file."""
    actual_size = path.stat().st_size
    print("文件 / File   ", path.name)
    print("字节 / Bytes  ", actual_size)
    if actual_size != size:
        print("大小不符 / Size mismatch. Expected", size)
        return 1
    h = hashlib.sha256()
    print("正在校验 / Checking SHA-256 ...", flush=True)
    with path.open("rb") as archive:
        for block in iter(lambda: archive.read(4 * 1024 * 1024), b""):
            h.update(block)
    found = h.hexdigest()
    print("SHA-256       ", found)
    if found != expected:
        print("校验不符 / SHA-256 mismatch. Expected", expected)
        return 1
    print("校验通过，与测试包一致 / Matches the tested P3695 archive.")
    return 0

def choose(args):
    if len(args) > 1:
        print('Usage: python check_firmware.py "' + NAME + '"')
        return None
    if args:
        path = Path(args[0])
    else:
        try:
            import tkinter as tk
            from tkinter.filedialog import askopenfilename
            root = tk.Tk()
            root.withdraw()
            value = askopenfilename(title="选择原始升级压缩包 / Select the original archive",
                                    filetypes=[("7-Zip", "*.7z"), ("All", "*.*")])
            root.destroy()
            if not value:
                return None
            path = Path(value)
        except Exception:
            print('Usage: python check_firmware.py "' + NAME + '"')
            return None
    return path

def main(args):
    path = choose(args)
    if not path:
        return 2
    try:
        if not path.is_file():
            print("请选择一个文件 / Select a file.")
            return 2
        return check(path)
    except OSError as exc:
        print("读取失败 / Read error", type(exc).__name__)
        return 2
if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
