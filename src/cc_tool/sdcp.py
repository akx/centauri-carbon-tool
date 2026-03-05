from __future__ import annotations

import json
import time
import uuid

import websockets.sync.client

from cc_tool.models import FileEntry, TaskDetail


def _make_request(*, cmd: int, data: dict, mainboard_id: str) -> dict:
    request_id = str(uuid.uuid4())
    return {
        "Id": request_id,
        "Data": {
            "Cmd": cmd,
            "Data": data,
            "RequestID": request_id,
            "MainboardID": mainboard_id,
            "TimeStamp": int(time.time()),
            "From": 0,
        },
        "Topic": f"sdcp/request/{mainboard_id}",
    }


class SDCPError(Exception):
    def __init__(self, ack: int, errors: list[str] | None = None):
        self.ack = ack
        self.errors = errors or []
        parts = [f"SDCP error (ack={ack})"]
        if self.errors:
            parts.append(f": {', '.join(self.errors)}")
        super().__init__("".join(parts))


class SDCPClient:
    def __init__(self, host: str, mainboard_id: str = ""):
        self.host = host
        self.mainboard_id = mainboard_id

    def _send_and_receive(self, *, cmd: int, data: dict | None = None) -> dict:
        url = f"ws://{self.host}:3030/websocket"
        req = _make_request(cmd=cmd, data=data or {}, mainboard_id=self.mainboard_id)
        with websockets.sync.client.connect(url) as ws:
            ws.send(json.dumps(req))
            while True:
                raw = ws.recv()
                if raw == "pong":
                    continue
                msg = json.loads(raw)
                topic = msg.get("Topic", "")
                if (
                    "/response/" in topic
                    or "/status/" in topic
                    or "/attributes/" in topic
                ):
                    return msg

    def _request(self, *, cmd: int, data: dict | None = None) -> dict:
        msg = self._send_and_receive(cmd=cmd, data=data)
        response_data = msg["Data"]["Data"]
        ack = response_data.get("Ack", 0)
        err_data = response_data.get("ErrData", [])
        if ack != 0 or err_data:
            raise SDCPError(ack, err_data)
        return response_data

    def get_file_list(self, path: str = "/local/") -> list[FileEntry]:
        data = self._request(cmd=258, data={"Url": path})
        return [FileEntry.model_validate(e) for e in data.get("FileList", [])]

    def delete_files(self, files: list[str], folders: list[str] | None = None) -> None:
        data: dict = {"FileList": files}
        if folders:
            data["FolderList"] = folders
        self._request(cmd=259, data=data)

    def get_history_task_ids(self) -> list[str]:
        return self._request(cmd=320).get("HistoryData", [])

    def get_task_details(self, task_ids: list[str]) -> list[TaskDetail]:
        data = self._request(cmd=321, data={"Id": task_ids})
        return [TaskDetail.model_validate(t) for t in data.get("HistoryDetailList", [])]
