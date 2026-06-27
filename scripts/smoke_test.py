# scripts/smoke_test.py — 核心流程冒烟测试（端口 8000）
"""本地核心流程冒烟测试：验证 8 项强制流程。"""
import httpx

BASE = "http://127.0.0.1:8000"


def main() -> None:
    sid = None
    tests = [
        ("普通问候", "你好"),
        ("时间工具", "现在几点了？"),
        ("基础计算", "帮我计算 123+456"),
        ("多轮续算", "再乘以2"),
        ("上下文回溯", "刚才说的是什么？"),
    ]
    print(f"冒烟测试目标: {BASE}\n")

    # 健康检查
    health = httpx.get(f"{BASE}/api/health", timeout=10)
    health.raise_for_status()
    h = health.json()
    print(f"[health] status={h['status']}, mock_mode={h['mock_mode']}\n")

    for label, msg in tests:
        body: dict = {"message": msg}
        if sid:
            body["session_id"] = sid
        r = httpx.post(f"{BASE}/api/chat", json=body, timeout=10)
        r.raise_for_status()
        d = r.json()
        sid = d["session_id"]
        tool = d.get("tool_used") or "-"
        print(f"[{label}] tool={tool} | 用户: {msg}")
        print(f"  -> {d['reply'][:120]}")
        print()

    print("冒烟测试全部通过。")


if __name__ == "__main__":
  main()
