import json
import sys

with open(sys.argv[1]) as f:
    j = json.load(f)
    entries = j["log"]["entries"]
    for e in entries:
        if e["_resourceType"] == "websocket" and "_webSocketMessages" in e.keys():
            messages = e["_webSocketMessages"]
            for m in messages:
                if len(m["data"]) > 1:
                    print(m)
