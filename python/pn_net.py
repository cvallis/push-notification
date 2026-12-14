"""Online co-op client. Same protocol as the web and Android builds, so a Python
player can host or join web/phone players through the same relay
(server/dev_server.py, play_local.py, or the AWS stack)."""
import json
import queue
import threading


class Net:
    def __init__(self, url, role, code):
        self.url, self.role, self.code = url, role, code
        self.q = queue.Queue()
        self.ws = None
        self.closed = False
        self.ready = False
        self.guest = None  # host: guest's id
        self.host = None   # guest: host's id
        self.last_n = 0
        self.seq = 0
        self.sn = -1
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            from websockets.sync.client import connect
        except ImportError:
            self.q.put({"t": "_error", "why": "Online co-op needs the websockets package: pip install websockets"})
            return
        try:
            with connect(self.url, open_timeout=8) as ws:
                self.ws = ws
                ws.send(json.dumps({"a": "join", "room": self.code, "role": self.role}))
                for raw in ws:
                    try:
                        m = json.loads(raw)
                    except ValueError:
                        continue
                    if isinstance(m, dict):
                        self.q.put(m)
        except Exception as e:  # noqa: BLE001
            if not self.closed:
                self.q.put({"t": "_error", "why": str(e)})
            return
        if not self.closed:
            self.q.put({"t": "_closed"})

    def send(self, data):
        if self.ws and not self.closed:
            try:
                self.ws.send(json.dumps({"a": "send", "data": data}))
            except Exception:  # noqa: BLE001
                pass

    def close(self):
        self.closed = True
        try:
            if self.ws:
                self.ws.close()
        except Exception:  # noqa: BLE001
            pass

    def poll(self):
        out = []
        while True:
            try:
                out.append(self.q.get_nowait())
            except queue.Empty:
                return out
