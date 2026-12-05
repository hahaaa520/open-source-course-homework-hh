"""采集正式评审的 Ollama 元数据，并独立复核本地 GGUF 完整性。"""

import datetime
import hashlib
import json
import platform
from pathlib import Path
from urllib.request import Request, urlopen

OUT = Path(__file__).resolve().parent
WORKSPACE = OUT.parents[2]
MODEL = "qwen3:4b-instruct-2507"
GGUF = WORKSPACE / "Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
EXPECTED_SIZE = 2497281120
EXPECTED_SHA256 = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"


def api(path: str, payload: dict | None = None) -> dict:
    """读取本机 Ollama API；服务不可用或返回非成功状态时直接失败。"""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        f"http://127.0.0.1:11434{path}",
        data=data,
        headers={"Content-Type": "application/json"} if data else {},
        method="POST" if data else "GET",
    )
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def save(name: str, value: dict) -> None:
    """以 UTF-8 和可读缩进保存证据，不覆盖评审输入或模型原始响应。"""
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    """核验模型文件后保存软件版本、模型元数据及可复现采样参数。"""
    digest = hashlib.sha256()
    with GGUF.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    actual_size = GGUF.stat().st_size
    actual_sha256 = digest.hexdigest()
    verification = {
        "file_name": GGUF.name,
        "source": "https://modelscope.cn/models/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/master/Qwen3-4B-Instruct-2507-Q4_K_M.gguf",
        "base_model": "Qwen/Qwen3-4B-Instruct-2507",
        "quantized_repository": "unsloth/Qwen3-4B-Instruct-2507-GGUF",
        "source_revision": "0b0406b39725d752255ffeb48f102c66f98e14aa",
        "expected_size": EXPECTED_SIZE,
        "actual_size": actual_size,
        "expected_sha256": EXPECTED_SHA256,
        "actual_sha256": actual_sha256,
        "verified": actual_size == EXPECTED_SIZE and actual_sha256 == EXPECTED_SHA256,
    }
    save("model-verification.json", verification)
    if not verification["verified"]:
        raise RuntimeError("正式 GGUF 的大小或 SHA-256 不符合固定来源")

    version = api("/api/version")
    show = api("/api/show", {"model": MODEL})
    save("ollama-show.json", show)
    environment = {
        "recorded_at": datetime.datetime.now().astimezone().isoformat(),
        "platform": platform.platform(),
        "native_machine": platform.machine(),
        "processor": platform.processor(),
        "python": platform.python_version(),
        "ollama_version": version["version"],
        "model": MODEL,
        "base_model": "Qwen/Qwen3-4B-Instruct-2507",
        "quantization": "Q4_K_M",
        "model_sha256": actual_sha256,
        "api": "http://127.0.0.1:11434/api/chat",
        "sampling": {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 1600},
        "cloud_inference": False,
    }
    save("environment.json", environment)
    print(json.dumps({"model": MODEL, "ollama": version["version"], "model_verified": True}, ensure_ascii=False))


if __name__ == "__main__":
    main()
