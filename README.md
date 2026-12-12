# Qwen4-35B-A3B-Uncensored 模型下载器

无审核版 Qwen4-35B-A3B（Q4_K_M 量化 + 视觉投影 + Repair LoRA）的下载脚本。
模型权重约 **36 GB**，本仓库只放脚本，不放大文件。

## 来源

- 模型仓库：https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF
- 基础模型：Qwen/Qwen4-35B-A3B（Apache-2.0）
- 说明：该版本移除了安全拒答机制，请自行评估使用场景与风险。

## 用前必看

- 磁盘空间：至少 40 GB 可用
- 内存/显存：分片 1 约 24 GB，24G 显存显卡需配合 CPU offload；32G 以上内存的 Mac 可跑
- 网络：需能访问 huggingface.co（国内可能需要代理）

## 用法

把 `download_model.py` 放到你想存放模型的文件夹，然后运行：

```bash
python download_model.py
```

特性：
- 断点续传：中断后重新运行会从断点继续
- SHA256 校验：下载完自动比对官方哈希，损坏会报错
- 幂等：已完成的文件会跳过

## 运行模型

下载完成后，用 llama.cpp 启动（打开分片 1，LoRA 和 mmproj 可选）：

```bash
llama-server \
  -m Qwen4-35B-A3B-Uncensored-AD-Q4_K_M-00001-of-00002.gguf \
  --lora Qwen4-35B-A3B-Uncensored-Repair-LoRA.gguf \
  --mmproj mmproj-Qwen4-35B-A3B-BF16.gguf
```

两个分片必须放在**同一个目录**，shard 2 是 n-gram 查找表， llama.cpp 会自动加载。
