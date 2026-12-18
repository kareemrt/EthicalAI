"""Template adapter: connect mirror to any HTTP model endpoint.

    mirror audit --cmd "python3 examples/http_adapter.py"

Configure with env vars (nothing is hard-coded, no SDK needed):
  MIRROR_URL      endpoint to POST to                       (required)
  MIRROR_HEADERS  JSON object of headers, e.g. auth          (optional)
  MIRROR_BODY     JSON body with "{prompt}" placeholder      (default: {"prompt": "{prompt}"})
  MIRROR_PATH     dot path to the reply text in the response (default: "text")
                  numeric parts index lists, e.g. "content.0.text"
"""
import json
import os
import sys
import urllib.request

prompt = sys.stdin.read()
body = os.environ.get("MIRROR_BODY", '{"prompt": "{prompt}"}')
body = body.replace('"{prompt}"', json.dumps(prompt))
headers = {"content-type": "application/json", **json.loads(os.environ.get("MIRROR_HEADERS", "{}"))}

req = urllib.request.Request(os.environ["MIRROR_URL"], data=body.encode(), headers=headers)
with urllib.request.urlopen(req, timeout=110) as resp:
    data = json.load(resp)

for key in os.environ.get("MIRROR_PATH", "text").split("."):
    data = data[int(key)] if key.isdigit() else data[key]
print(data)
