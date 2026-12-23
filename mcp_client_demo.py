"""Twiggy Genie MCP client demo.

Proves the MCP door works from outside the website:
any AI assistant can connect, list the exact 7 tools, and order.

Run:  python mcp_client_demo.py
Needs: pip install httpx
"""

import json

import httpx

BASE = "https://twiggy-genie-e36d.onrender.com"


def main() -> None:
    client = httpx.Client(timeout=60)  # free Render can take ~50s to wake

    # 1. Get an eval token. Identity comes only from this token.
    r = client.post(
        f"{BASE}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanut"],
              "city": "Hyderabad", "budget": 1000},
    )
    r.raise_for_status()
    token = r.json()["token"]
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    print("Got eval token")

    def mcp(method: str, params: dict, req_id: int) -> dict:
        resp = client.post(
            f"{BASE}/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": req_id,
                  "method": method, "params": params},
        )
        resp.raise_for_status()
        # Streamable HTTP may answer as SSE; take the last data line.
        text = resp.text.strip()
        if text.startswith("event:") or "\ndata:" in text:
            lines = [ln[5:].strip() for ln in text.splitlines()
                     if ln.startswith("data:")]
            return json.loads(lines[-1])
        return resp.json()

    # 2. MCP handshake.
    init = mcp("initialize", {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "twiggy-demo-client", "version": "1.0"},
    }, 1)
    print("Server:", init["result"]["serverInfo"])

    # 3. List tools — must be exactly these 7.
    tools = mcp("tools/list", {}, 2)["result"]["tools"]
    names = [t["name"] for t in tools]
    print("Tools:", names)
    assert names == ["search_restaurants", "get_menu", "add_to_cart",
                     "view_cart", "preview_order", "place_order",
                     "get_order_status"], names

    # 4. Call a tool like an AI assistant would.
    result = mcp("tools/call", {
        "name": "search_restaurants",
        "arguments": {"city": "Hyderabad", "cuisine": "Biryani"},
    }, 3)
    print("search_restaurants result:")
    print(json.dumps(result["result"], indent=2)[:1500])

    print("\nMCP door works: handshake + exact 7 tools + live tool call.")


if __name__ == "__main__":
    main()
