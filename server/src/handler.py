"""Push Notification co-op relay: API Gateway WebSocket + Lambda + DynamoDB.

Protocol (JSON text frames)
  client -> server  {"a": "join", "room": "AB3D", "role": "host"|"guest"}
                    {"a": "send", "data": {...}}          relayed to the other player
  server -> client  {"t": "joined", "id": <you>, "peers": [{"id", "role"}]}
                    {"t": "peer", "ev": "join"|"leave", "id", "role"}
                    {"t": "msg", "from": <id>, "data": {...}}
                    {"t": "taken"|"nohost"|"full"|"error"}
The host's page owns the game state; this server only relays.
"""
import json
import os
import re
import time

import boto3
from boto3.dynamodb.conditions import Key

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE"])
TTL_SECONDS = 6 * 3600
ROOM_RE = re.compile(r"^[A-Z0-9]{4}$")
MAX_DATA = 6000


def _api(event):
    rc = event["requestContext"]
    return boto3.client(
        "apigatewaymanagementapi",
        endpoint_url=f"https://{rc['domainName']}/{rc['stage']}",
    )


def _post(api, cid, obj):
    try:
        api.post_to_connection(ConnectionId=cid, Data=json.dumps(obj).encode())
        return True
    except api.exceptions.GoneException:
        _forget(cid)
    except Exception:  # noqa: BLE001 - a failed send to one peer must not break the others
        pass
    return False


def _members(room):
    return TABLE.query(KeyConditionExpression=Key("pk").eq("R#" + room))["Items"]


def _meta(cid):
    return TABLE.get_item(Key={"pk": "C#" + cid, "sk": "meta"}).get("Item")


def _forget(cid):
    meta = _meta(cid)
    TABLE.delete_item(Key={"pk": "C#" + cid, "sk": "meta"})
    if meta:
        TABLE.delete_item(Key={"pk": "R#" + meta["room"], "sk": cid})
    return meta


def _join(api, cid, body):
    room = str(body.get("room", "")).upper()
    role = body.get("role")
    if not ROOM_RE.match(room) or role not in ("host", "guest") or _meta(cid):
        _post(api, cid, {"t": "error"})
        return
    members = _members(room)
    hosts = [m for m in members if m["role"] == "host"]
    if role == "host" and members:
        _post(api, cid, {"t": "taken"})
        return
    if role == "guest":
        if not hosts:
            _post(api, cid, {"t": "nohost"})
            return
        if len(members) >= 2:
            _post(api, cid, {"t": "full"})
            return
    ttl = int(time.time()) + TTL_SECONDS
    TABLE.put_item(Item={"pk": "R#" + room, "sk": cid, "role": role, "ttl": ttl})
    TABLE.put_item(Item={"pk": "C#" + cid, "sk": "meta", "room": room, "role": role, "ttl": ttl})
    peers = [{"id": m["sk"], "role": m["role"]} for m in members]
    _post(api, cid, {"t": "joined", "id": cid, "peers": peers})
    for m in members:
        _post(api, m["sk"], {"t": "peer", "ev": "join", "id": cid, "role": role})


def _send(api, cid, data):
    if not isinstance(data, dict) or len(json.dumps(data)) > MAX_DATA:
        return
    meta = _meta(cid)
    if not meta:
        return
    for m in _members(meta["room"]):
        if m["sk"] != cid:
            _post(api, m["sk"], {"t": "msg", "from": cid, "data": data})


def _leave(api, cid):
    meta = _forget(cid)
    if not meta:
        return
    for m in _members(meta["room"]):
        _post(api, m["sk"], {"t": "peer", "ev": "leave", "id": cid, "role": meta["role"]})


def handler(event, _context):
    rc = event["requestContext"]
    route, cid = rc["routeKey"], rc["connectionId"]
    if route == "$connect":
        return {"statusCode": 200}
    api = _api(event)
    if route == "$disconnect":
        _leave(api, cid)
        return {"statusCode": 200}
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        return {"statusCode": 400}
    if not isinstance(body, dict):
        return {"statusCode": 400}
    if body.get("a") == "join":
        _join(api, cid, body)
    elif body.get("a") == "send":
        _send(api, cid, body.get("data"))
    return {"statusCode": 200}
