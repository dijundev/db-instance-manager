"""端到端冒烟脚本：造数据 → 探测 → 轮换 → 查凭据。

用法：
    python manage.py runserver 127.0.0.1:8711 --noreload
    python tools/smoke.py http://127.0.0.1:8711

只依赖标准库，不引入额外依赖。
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from datetime import datetime

DEFAULT_BASE = "http://127.0.0.1:8711"
BASE = (sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE).rstrip("/") + "/api/v1"


def call(method: str, path: str, payload: dict | None = None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def expect(status: int, body: dict, code: int = 201) -> dict:
    assert status == code, f"期望 HTTP {code}，实际 {status}：{body}"
    return body["data"]


def main() -> int:
    suffix = datetime.now().strftime("%H%M%S")

    department = expect(
        *call("POST", "/departments/", {"name": f"冒烟部门{suffix}", "code": f"smoke-{suffix}", "owner": "smoke"})
    )
    cluster = expect(
        *call(
            "POST",
            "/clusters/",
            {
                "name": f"冒烟集群{suffix}",
                "code": f"smoke-cluster-{suffix}",
                "department": department["id"],
                "engine": "mysql",
                "env": "test",
            },
        )
    )
    instance = expect(
        *call(
            "POST",
            "/instances/",
            {"name": f"smoke-{suffix}", "cluster": cluster["id"], "host": "127.0.0.1", "port": 6379},
        )
    )
    print(f"[1] 已建 部门={department['id']} 集群={cluster['id']} 实例={instance['id']}")

    status, body = call("POST", f"/instances/{instance['id']}/probe/")
    assert status == 200, body
    print(f"[2] 探测可达端口   reachable={body['data']['reachable']} latency={body['data']['latency_ms']}ms")
    assert body["data"]["reachable"] is True, "6379 应可达，请确认本机 Redis 在跑"

    dead = expect(
        *call(
            "POST",
            "/instances/",
            {"name": f"dead-{suffix}", "cluster": cluster["id"], "host": "127.0.0.1", "port": 59999},
        )
    )
    status, body = call("POST", f"/instances/{dead['id']}/probe/")
    print(f"[3] 探测不可达端口 reachable={body['data']['reachable']} error={body['data']['error']}")

    status, body = call("POST", f"/instances/{instance['id']}/rotate/", {"force": True})
    assert status == 200 and body["data"]["rotated"] is True, body
    print(f"[4] 轮换成功         version={body['data']['credential']['version']}")

    status, body = call("POST", f"/instances/{instance['id']}/rotate/", {"force": True})
    print(f"[5] 再轮一次         version={body['data']['credential']['version']}")

    status, body = call("GET", f"/instances/{instance['id']}/credentials/")
    rows = body["data"]
    print(f"[6] 凭据历史 {len(rows)} 条，最新密码返回：{rows[0]['password']}")

    status, body = call("GET", f"/instances/{instance['id']}/credentials/?reveal=1")
    plaintext = body["data"][0]["password"]
    print(f"[7] 显式解密        长度={len(plaintext)} 样例={plaintext[:4]}***")

    status, body = call("GET", f"/instances/{instance['id']}/")
    print(f"[8] 实例当前状态    status={body['data']['status']} 凭据版本={body['data']['current_credential_version']}")

    print("\n冒烟通过。统计接口请在跑完 aggregate_stats 命令后查询。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
