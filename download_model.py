#!/usr/bin/env python3
"""并发分片下载 Qwen4-35B-A3B-Uncensored (Q4_K_M + 视觉投影 + Repair LoRA)
16 路并发 + 分片级断点续传 + SHA256 校验。重复运行会跳过已完成的分片。
"""
import hashlib
import os
import shutil
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO = "AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF"
BASE = f"https://huggingface.co/{REPO}/resolve/main/"
OUT = os.path.dirname(os.path.abspath(__file__))
PART = 32 * 1024 * 1024   # 每片 32 MB
WORKERS = 8               # 8 路并发：实测 1.15MB/s，16 路会打爆本机代理返回 502

FILES = [
    ("Qwen4-35B-A3B-Uncensored-AD-Q4_K_M-00001-of-00002.gguf",
     24496398624, "0348b2cef11d8364a3c24da4ff85bcedda56e1d2bf32a8c6920f3045b107eb82"),
    ("Qwen4-35B-A3B-Uncensored-AD-Q4_K_M-00002-of-00002.gguf",
     14080315584, "4efe6316660dd33f098820555c7f94b5c4d8c895421185b228314be08c8fd651"),
    ("Qwen4-35B-A3B-Uncensored-Repair-LoRA.gguf",
     4006208, "3b7dcd443e382f838a2e39a8a20d499bee2adf2f1095d1e99e263975618fb1ae"),
    ("mmproj-Qwen4-35B-A3B-BF16.gguf",
     902822048, "50f12922161be273b5c369663863f9e6f9d64023eaabc367905154fa5a8a7ae1"),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def fetch_part(task):
    url, start, end, dest = task
    want = end - start + 1
    if os.path.exists(dest) and os.path.getsize(dest) == want:
        return True
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
                while True:
                    b = r.read(1024 * 1024)
                    if not b:
                        break
                    f.write(b)
            if os.path.getsize(dest) == want:
                return True
        except Exception as e:
            print(f"    片重试 {attempt+1}: {str(e)[:70]}", flush=True)
            time.sleep(2)
    return False


def download(name, size, expect):
    final = os.path.join(OUT, name)
    if os.path.exists(final) and os.path.getsize(final) == size and sha256(final) == expect:
        print(f"[OK] 已完成: {name}", flush=True)
        return True

    url = BASE + name
    pd = os.path.join(OUT, ".parts", name)
    os.makedirs(pd, exist_ok=True)
    n = (size + PART - 1) // PART
    tasks = []
    for i in range(n):
        s = i * PART
        e = min(s + PART, size) - 1
        tasks.append((url, s, e, os.path.join(pd, f"{i:06d}.part")))
    pending = sum(1 for t in tasks if not (os.path.exists(t[3]) and os.path.getsize(t[3]) == t[2] - t[1] + 1))
    print(f"[下载] {name}  {size/1024**3:.2f} GB / {n} 片 (待下 {pending})", flush=True)

    def remaining():
        return [t for t in tasks
                if not (os.path.exists(t[3]) and os.path.getsize(t[3]) == t[2] - t[1] + 1)]

    for rnd in range(1, 21):
        todo = remaining()
        if not todo:
            break
        print(f"  第 {rnd} 轮：待下 {len(todo)} 片", flush=True)
        last = 0
        with ThreadPoolExecutor(WORKERS) as ex:
            futs = [ex.submit(fetch_part, t) for t in todo]
            for fu in as_completed(futs):
                fu.result()
                now = time.time()
                if now - last >= 30:
                    got = n - len(remaining())
                    print(f"  {got}/{n} 片  {got*PART/1024**3:.2f} GB", flush=True)
                    last = now
        left = len(remaining())
        if left:
            print(f"  本轮结束，剩 {left} 片，10 秒后重试", flush=True)
            time.sleep(10)

    if remaining():
        print(f"[未完成] {name}：剩 {len(remaining())} 片，重跑本脚本可续传", flush=True)
        return False

    print(f"  合并中...", flush=True)
    with open(final, "wb") as fo:
        for i in range(n):
            with open(os.path.join(pd, f"{i:06d}.part"), "rb") as fi:
                while True:
                    b = fi.read(8 * 1024 * 1024)
                    if not b:
                        break
                    fo.write(b)
    if sha256(final) != expect:
        print(f"[校验失败] {name}", flush=True)
        return False
    shutil.rmtree(pd, ignore_errors=True)
    print(f"[完成] {name}  校验通过\n", flush=True)
    return True


def main():
    print(f"输出目录: {OUT}   并发: {WORKERS}   分片: {PART//1024//1024}MB\n", flush=True)
    if not all(download(*f) for f in FILES):
        sys.exit(1)
    print("全部下载完成。运行示例:")
    print(f'  llama-server -m "{os.path.join(OUT, FILES[0][0])}" '
          f'--lora "{os.path.join(OUT, FILES[2][0])}" '
          f'--mmproj "{os.path.join(OUT, FILES[3][0])}"', flush=True)


if __name__ == "__main__":
    main()
