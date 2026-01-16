import argparse
import os
import socket
import threading
import time


TS = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - TS:.02f}] {msg}", flush=True)


def ensure_parent(path: str) -> None:
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)


def run_ctrl_bridge(ctrl_path: str, ctrl_port: int) -> None:
    """TCP -> UDS: receive length-prefixed control packets and forward to sender ctrl socket."""
    # UDS client to sender ctrl socket (sender binds there).
    uds = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    # TCP server for control
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", ctrl_port))
    srv.listen(1)
    log(f"CTRL bridge listening on 0.0.0.0:{ctrl_port}, forwarding to {ctrl_path}")
    while True:
        conn, addr = srv.accept()
        log(f"CTRL bridge accepted {addr}")
        try:
            uds.connect(ctrl_path)
        except Exception as e:
            log(f"CTRL bridge failed to connect UDS {ctrl_path}: {e}")
            conn.close()
            continue
        with conn:
            while True:
                header = conn.recv(4)
                if not header:
                    break
                length = int.from_bytes(header, "big")
                if length <= 0 or length > 10 * 1024 * 1024:
                    break
                buf = b""
                while len(buf) < length:
                    chunk = conn.recv(length - len(buf))
                    if not chunk:
                        break
                    buf += chunk
                if len(buf) != length:
                    break
                try:
                    uds.send(buf)
                except Exception as e:
                    log(f"CTRL bridge send error: {e}")
                    break
        try:
            uds.close()
        except Exception:
            pass
        uds = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        log("CTRL bridge connection closed; waiting for next client.")


def run_obs_bridge(obs_path: str, obs_port: int) -> None:
    """UDS -> TCP: receive datagrams from sender obs socket and forward with length prefix."""
    # Prepare UDS server (sender connects here).
    if os.path.exists(obs_path):
        try:
            os.unlink(obs_path)
        except Exception:
            pass
    ensure_parent(obs_path)
    uds = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    uds.bind(obs_path)
    os.chmod(obs_path, 0o777)

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", obs_port))
    srv.listen(1)
    log(f"OBS bridge listening on 0.0.0.0:{obs_port}, reading from {obs_path}")

    while True:
        conn, addr = srv.accept()
        log(f"OBS bridge accepted {addr}")
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:
            while True:
                data, _ = uds.recvfrom(65536)
                if not data:
                    continue
                packet = len(data).to_bytes(4, "big") + data
                conn.sendall(packet)
        except Exception as e:
            log(f"OBS bridge error: {e}")
        try:
            conn.close()
        except Exception:
            pass
        log("OBS bridge connection closed; waiting for next client.")


def main():
    parser = argparse.ArgumentParser(
        description="Bridge TCP <-> UDS for sender control/observation channels.",
    )
    parser.add_argument("--ctrl-path", required=True, help="Sender CTRL UDS path (e.g., /tmp/pandia/sockets/<cid>_ctrl)")
    parser.add_argument("--obs-path", required=True, help="Sender OBS UDS path (e.g., /tmp/pandia/sockets/<cid>)")
    parser.add_argument("--ctrl-port", type=int, default=56000, help="TCP port for control (default 56000)")
    parser.add_argument("--obs-port", type=int, default=56001, help="TCP port for observation (default 56001)")
    args = parser.parse_args()

    ensure_parent(args.ctrl_path)
    ensure_parent(args.obs_path)

    t_ctrl = threading.Thread(target=run_ctrl_bridge, args=(args.ctrl_path, args.ctrl_port), daemon=True)
    t_obs = threading.Thread(target=run_obs_bridge, args=(args.obs_path, args.obs_port), daemon=True)
    t_ctrl.start()
    t_obs.start()
    log("Bridges started. Ctrl and Obs ports listening.")
    t_ctrl.join()
    t_obs.join()


if __name__ == "__main__":
    main()

