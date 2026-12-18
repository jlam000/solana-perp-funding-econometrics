import json
import requests

r = requests.get("https://data.velocity.exchange/openapi.json", timeout=15)
spec = r.json()
print("Paths in Velocity Data API:")
for path, methods in spec.get("paths", {}).items():
    for m, info in methods.items():
        summary = info.get("summary", info.get("description", ""))[:80]
        print(f"  {m.upper()} {path} -> {summary}")
