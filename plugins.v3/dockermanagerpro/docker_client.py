"""Zero-dependency Docker Engine API client over Unix domain socket (/var/run/docker.sock)."""

from __future__ import annotations

import http.client
import json
import socket
import time
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple


def split_image_ref(image_ref: str) -> Tuple[str, str]:
    """Split image reference into (repository, tag). Defaults tag to 'latest' if omitted."""
    raw = str(image_ref or "").strip()
    if not raw:
        return "", "latest"
    if "@sha256:" in raw:
        repo_part = raw.split("@sha256:", 1)[0]
        return split_image_ref(repo_part)
    last_slash = raw.rfind("/")
    last_colon = raw.rfind(":")
    if last_colon > last_slash:
        return raw[:last_colon], raw[last_colon + 1 :] or "latest"
    return raw, "latest"


def format_bytes(num_bytes: int) -> str:
    """Human-readable byte formatter."""
    size = float(max(0, int(num_bytes or 0)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.2f} TB"


def parse_docker_hosts(raw: Any) -> List[Tuple[str, str]]:
    """Parse one or more Docker endpoints into [(label, endpoint), ...].

    Supports:
    - `/var/run/docker.sock`
    - `tcp://192.168.1.20:2375` or `http://192.168.1.20:2375` or `192.168.1.20:2375`
    - Optional label prefix: `副机=tcp://192.168.1.20:2375`
    """
    text = str(raw or "").replace("\n", ",").replace(";", ",").replace("，", ",")
    items = [p.strip() for p in text.split(",") if p.strip()]
    if not items:
        return [("本机", "/var/run/docker.sock")]
    result: List[Tuple[str, str]] = []
    for idx, item in enumerate(items, 1):
        if "=" in item:
            lbl, ep = item.split("=", 1)
            label = lbl.strip() or f"节点{idx}"
            endpoint = ep.strip()
        else:
            endpoint = item
            if endpoint.startswith("/") or endpoint.startswith("unix://"):
                label = "本机" if idx == 1 else f"本机{idx}"
            else:
                cleaned = endpoint.replace("tcp://", "").replace("http://", "").replace("https://", "").rstrip("/")
                label = cleaned
        if endpoint:
            result.append((label, endpoint))
    return result or [("本机", "/var/run/docker.sock")]


class _UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path: str, timeout: float = 30.0) -> None:
        super().__init__("localhost", timeout=timeout)
        self._socket_path = socket_path

    def connect(self) -> None:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(self._socket_path)
        self.sock = sock


class DockerSocketClient:
    """Lightweight Docker Engine REST API client talking to docker.sock or TCP/HTTP."""

    def __init__(self, socket_path: str = "/var/run/docker.sock", timeout: float = 30.0) -> None:
        raw = str(socket_path or "/var/run/docker.sock").strip()
        self.socket_path = raw
        self.timeout = float(timeout or 30.0)
        self._tcp_host: Optional[str] = None
        self._tcp_port: int = 2375
        self._unix_path: str = raw

        if raw.startswith("unix://"):
            self._unix_path = raw[len("unix://"):] or "/var/run/docker.sock"
        elif raw.startswith(("tcp://", "http://", "https://")) or (not raw.startswith("/") and ":" in raw):
            norm = raw
            if norm.startswith("tcp://"):
                norm = "http://" + norm[len("tcp://"):]
            elif not norm.startswith(("http://", "https://")):
                norm = "http://" + norm
            parsed = urllib.parse.urlparse(norm)
            self._tcp_host = parsed.hostname or "127.0.0.1"
            self._tcp_port = parsed.port or 2375

    def _open_connection(self, timeout: float) -> http.client.HTTPConnection:
        if self._tcp_host:
            return http.client.HTTPConnection(self._tcp_host, self._tcp_port, timeout=timeout)
        return _UnixHTTPConnection(self._unix_path, timeout=timeout)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        body: Optional[Any] = None,
        timeout: Optional[float] = None,
        expect_json: bool = True,
    ) -> Tuple[int, Any]:
        full_path = path
        if params:
            qs = urllib.parse.urlencode(
                {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in params.items() if v is not None}
            )
            if qs:
                full_path = f"{path}?{qs}"
        host_header = f"{self._tcp_host}:{self._tcp_port}" if self._tcp_host else "localhost"
        headers: Dict[str, str] = {"Host": host_header, "Accept": "application/json"}
        payload_bytes: Optional[bytes] = None
        if body is not None:
            payload_bytes = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(len(payload_bytes))

        conn = self._open_connection(timeout or self.timeout)
        try:
            conn.request(method, full_path, body=payload_bytes, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
            if not expect_json:
                return resp.status, raw.decode("utf-8", errors="replace")
            if not raw:
                return resp.status, None
            text = raw.decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(text)
            except json.JSONDecodeError:
                return resp.status, text
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def ping(self) -> Tuple[bool, str]:
        try:
            code, data = self._request("GET", "/_ping", expect_json=False, timeout=5.0)
            if code == 200 and str(data).strip().upper() == "OK":
                return True, "OK"
            return False, f"HTTP {code}: {str(data)[:120]}"
        except FileNotFoundError:
            return False, f"未找到 Docker Socket: {self.socket_path}（请确认已挂载 /var/run/docker.sock）"
        except PermissionError:
            return False, f"无权限访问 Docker Socket: {self.socket_path}"
        except Exception as err:
            return False, f"连接 Docker 失败: {err}"

    def list_containers(self, all_containers: bool = True) -> List[Dict[str, Any]]:
        code, data = self._request("GET", "/containers/json", params={"all": 1 if all_containers else 0})
        if code != 200 or not isinstance(data, list):
            raise RuntimeError(f"获取容器列表失败 (HTTP {code}): {str(data)[:200]}")
        return data

    def inspect_container(self, cid_or_name: str) -> Dict[str, Any]:
        quoted = urllib.parse.quote(str(cid_or_name), safe="")
        code, data = self._request("GET", f"/containers/{quoted}/json")
        if code != 200 or not isinstance(data, dict):
            raise RuntimeError(f"读取容器详情失败 {cid_or_name} (HTTP {code}): {str(data)[:200]}")
        return data

    def list_images(self, dangling_only: bool = False) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {}
        if dangling_only:
            params["filters"] = {"dangling": ["true"]}
        code, data = self._request("GET", "/images/json", params=params)
        if code != 200 or not isinstance(data, list):
            raise RuntimeError(f"获取镜像列表失败 (HTTP {code}): {str(data)[:200]}")
        return data

    def inspect_image(self, image_ref: str) -> Optional[Dict[str, Any]]:
        quoted = urllib.parse.quote(str(image_ref), safe="")
        code, data = self._request("GET", f"/images/{quoted}/json")
        if code == 200 and isinstance(data, dict):
            return data
        return None

    def get_remote_digest(self, image_ref: str) -> Optional[str]:
        """Query remote registry digest via Docker Engine /distribution API without pulling layers."""
        try:
            quoted = urllib.parse.quote(str(image_ref), safe="")
            code, data = self._request("GET", f"/distribution/{quoted}/json", timeout=30.0)
            if code == 200 and isinstance(data, dict):
                desc = data.get("Descriptor") or {}
                digest = str(desc.get("digest") or "").strip()
                if digest.startswith("sha256:"):
                    return digest
        except Exception:
            return None
        return None

    def get_local_digests(self, image_ref: str) -> List[str]:
        """Return list of sha256 digests from local image RepoDigests."""
        info = self.inspect_image(image_ref)
        if not info:
            return []
        out: List[str] = []
        for rd in info.get("RepoDigests") or []:
            text = str(rd or "").strip()
            if "@sha256:" in text:
                out.append("sha256:" + text.split("@sha256:", 1)[1])
        return out

    def pull_image(self, image_ref: str, timeout: float = 600.0) -> Tuple[bool, str]:
        repo, tag = split_image_ref(image_ref)
        if not repo:
            return False, "镜像名为空"
        code, raw = self._request(
            "POST",
            "/images/create",
            params={"fromImage": repo, "tag": tag},
            timeout=timeout,
            expect_json=False,
        )
        if code != 200:
            return False, f"拉取镜像失败 (HTTP {code}): {str(raw)[:200]}"
        # Streaming JSON lines may contain an error object even on HTTP 200
        for line in str(raw or "").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict) and obj.get("error"):
                    return False, str(obj.get("error"))[:200]
            except json.JSONDecodeError:
                continue
        return True, f"已拉取 {repo}:{tag}"

    def prune_images(self, dangling_only: bool = True) -> Dict[str, Any]:
        params = {"filters": {"dangling": ["true" if dangling_only else "false"]}}
        code, data = self._request("POST", "/images/prune", params=params, timeout=120.0)
        if code != 200 or not isinstance(data, dict):
            raise RuntimeError(f"清理镜像失败 (HTTP {code}): {str(data)[:200]}")
        deleted = data.get("ImagesDeleted") or []
        reclaimed = int(data.get("SpaceReclaimed") or 0)
        deleted_count = sum(1 for item in deleted if isinstance(item, dict) and item.get("Deleted"))
        untagged_count = sum(1 for item in deleted if isinstance(item, dict) and item.get("Untagged"))
        return {
            "deleted": deleted_count,
            "untagged": untagged_count,
            "space_reclaimed": reclaimed,
            "space_reclaimed_text": format_bytes(reclaimed),
        }

    def recreate_container(self, cid_or_name: str, new_image_ref: Optional[str] = None) -> Tuple[bool, str]:
        """Safely recreate a container with the new image, rolling back to the backup container on failure."""
        info = self.inspect_container(cid_or_name)
        old_id = str(info.get("Id") or "")
        name = str(info.get("Name") or "").lstrip("/")
        if not old_id or not name:
            return False, "无法识别容器 ID 或名称"

        target_image = str(new_image_ref or (info.get("Config") or {}).get("Image") or "").strip()
        was_running = bool((info.get("State") or {}).get("Running", False))

        # Preserve full runtime configuration
        config = dict(info.get("Config") or {})
        config["Image"] = target_image
        # Remove read-only/ephemeral fields that could conflict on recreate
        host_config = dict(info.get("HostConfig") or {})

        # Preserve attached networks & aliases
        networks_raw = ((info.get("NetworkSettings") or {}).get("Networks") or {})
        endpoints_config: Dict[str, Any] = {}
        primary_network_name: Optional[str] = None
        extra_networks: List[Tuple[str, Dict[str, Any]]] = []
        for net_name, net_data in networks_raw.items():
            if not isinstance(net_data, dict):
                continue
            ep_cfg: Dict[str, Any] = {}
            aliases = [a for a in (net_data.get("Aliases") or []) if a and not old_id.startswith(str(a))]
            if aliases:
                ep_cfg["Aliases"] = aliases
            ipam = net_data.get("IPAMConfig")
            if ipam:
                ep_cfg["IPAMConfig"] = ipam
            if primary_network_name is None:
                primary_network_name = net_name
                endpoints_config[net_name] = ep_cfg
            else:
                extra_networks.append((net_name, ep_cfg))

        create_body: Dict[str, Any] = dict(config)
        create_body["HostConfig"] = host_config
        if endpoints_config:
            create_body["NetworkingConfig"] = {"EndpointsConfig": endpoints_config}

        bak_name = f"{name}_bak_{int(time.time())}"
        # Clean up any leftover backup with same name
        bak_quoted = urllib.parse.quote(bak_name, safe="")
        self._request("DELETE", f"/containers/{bak_quoted}", params={"force": 1})

        old_quoted = urllib.parse.quote(old_id, safe="")
        if was_running:
            stop_code, stop_data = self._request("POST", f"/containers/{old_quoted}/stop", params={"t": 20}, timeout=45.0)
            if stop_code not in (204, 304):
                return False, f"停止旧容器失败 (HTTP {stop_code}): {str(stop_data)[:160]}"

        ren_code, ren_data = self._request("POST", f"/containers/{old_quoted}/rename", params={"name": bak_name})
        if ren_code != 204:
            cur_name = str((self.inspect_container(old_id) or {}).get("Name") or "").lstrip("/")
            if cur_name and cur_name != name:
                # Name is already freed, proceed with create
                bak_name = cur_name
            else:
                if was_running:
                    self._request("POST", f"/containers/{old_quoted}/start")
                return False, f"重命名备份容器失败 ({cur_name or name} -> {bak_name}, HTTP {ren_code}): {str(ren_data)[:160]}"

        def _rollback(reason: str) -> Tuple[bool, str]:
            self._request("POST", f"/containers/{old_quoted}/rename", params={"name": name})
            if was_running:
                self._request("POST", f"/containers/{old_quoted}/start")
            return False, f"{reason}（已自动回滚恢复旧容器）"

        name_quoted = urllib.parse.quote(name, safe="")
        crt_code, crt_data = self._request("POST", "/containers/create", params={"name": name}, body=create_body, timeout=60.0)
        if crt_code != 201 or not isinstance(crt_data, dict) or not crt_data.get("Id"):
            return _rollback(f"创建新容器失败 (HTTP {crt_code}): {str(crt_data)[:160]}")

        new_id = str(crt_data["Id"])
        new_quoted = urllib.parse.quote(new_id, safe="")

        # Re-attach any additional networks
        for net_name, ep_cfg in extra_networks:
            net_quoted = urllib.parse.quote(net_name, safe="")
            self._request(
                "POST",
                f"/networks/{net_quoted}/connect",
                body={"Container": new_id, "EndpointConfig": ep_cfg},
            )

        if was_running:
            st_code, st_data = self._request("POST", f"/containers/{new_quoted}/start", timeout=45.0)
            if st_code not in (204, 304):
                self._request("DELETE", f"/containers/{new_quoted}", params={"force": 1})
                return _rollback(f"启动新容器失败 (HTTP {st_code}): {str(st_data)[:160]}")

        # Success: remove backup container
        self._request("DELETE", f"/containers/{old_quoted}", params={"force": 1})
        return True, f"容器 {name} 已成功更新并重启"
