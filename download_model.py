#!/usr/bin/env python3
"""下载 Qwen4-35B-A3B-Uncensored (Q4_K_M + 视觉投影 + Repair LoRA)
支持断点续传和 SHA256 校验。重复运行会跳过已完成的文件。
"""
import hashlib
import os
import sys
import time
import urllib.request

REPO = "AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF"
BASE = f"https://huggingface.co/{REPO}/resolve/main/"
OUT = os.path.dirname(os.path.abspath(__file__))

FILES = [
    # (文件名, 字节数, sha256)
    ("Qwen4-35B-A3B-Uncensored-AD-Q4_K_M-00001-of-00002.gguf",
     24496398624, "0348b2cef11d8364a3c24da4ff85bcedda56e1d2bf32a8c6920f3045b107eb82"),
    ("Qwen4-35B-A3B-Uncensored-AD-Q4_K_M-00002-of-00002.gguf",
     14080315584, "4efe6316660dd33f098820555c7f94b5c4d8c895421185b228314be08c8fd651"),
    ("Qwen4-35B-A3B-Uncensored-Repair-LoRA.gguf",
     4006208, "3b7dcd443e382f838a2e39a8a20d499bee2adf2f1095d1e99e263975618fb1ae"),
    ("mmproj-Qwen4-35B-A3B-BF16.gguf",
     902822048, "50f12922161be273b5c369663863f9e6f9d64023eaabc367905154fa5a8a7ae1"),
]

CHUNK = 4 * 1024 * 1024


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def download(name, size, expect):
    path = os.path.join(OUT, name)
    done = os.path.getsize(path) if os.path.exists(path) else 0
    if done == size and sha256(path) == expect:
        print(f"[OK] 已完成: {name}")
        return True
    if done > size:
        os.remove(path)
        done = 0

    mode = "ab" if done else "wb"
    req = urllib.request.Request(BASE + name)
    if done:
        req.add_header("Range", f"bytes={done}-")
        print(f"[续传] {name}  已有 {done/1024**3:.2f} GB / {size/1024**3:.2f} GB")
    else:
        print(f"[下载] {name}  {size/1024**3:.2f} GB")

    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(path, mode) as f:
                total = done
                t0 = time.time()
                last = 0
                while True:
                    buf = r.read(CHUNK)
                    if not buf:
                        break
                    f.write(buf)
                    total += len(buf)
                    if time.time() - last >= 5:
                        speed = (total - done) / (time.time() - t0) / 1024**2
                        print(f"  {total/1024**3:.2f}/{size/1024**3:.2f} GB  {speed:.1f} MB/s", flush=True)
                        last = time.time()
            break
        except Exception as e:
            print(f"  第 {attempt+1} 次中断: {e}", flush=True)
            done = os.path.getsize(path) if os.path.exists(path) else 0
            mode = "ab" if done else "wb"
            req = urllib.request.Request(BASE + name)
            if done:
                req.add_header("Range", f"bytes={done}-")
            time.sleep(3)
    else:
        print(f"[失败] {name}")
        return False

    actual = sha256(path)
    if actual != expect:
        print(f"[校验失败] {name}\n  期望 {expect}\n  实际 {actual}")
        return False
    print(f"[完成] {name}  校验通过\n")
    return True


def main():
    print(f"输出目录: {OUT}\n")
    if not all(download(*f) for f in FILES):
        sys.exit(1)
    print("全部下载完成。运行示例:")
    print(f'  llama-server -m "{os.path.join(OUT, FILES[0][0])}" '
          f'--lora "{os.path.join(OUT, FILES[2][0])}" '
          f'--mmproj "{os.path.join(OUT, FILES[3][0])}"')


if __name__ == "__main__":
    main()
