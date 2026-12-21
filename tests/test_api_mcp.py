"""Task 3 tests: REST API, eval token auth, MCP over Streamable HTTP.
Run with the venv: .venv/bin/python -m unittest discover -s tests -v
"""

import asyncio
import json
import os
import socket
import sys
import threading
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
import uvicorn
from fastapi.testclient import TestClient

from app.api import create_app
from app.store import TwiggyStore


def make_token(client, **profile):
    body = {"diet": "veg", "allergens": ["peanut"], "city": "Hyderabad", "budget": 1000}
    body.update(profile)
    response = client.post("/api/eval/token", json=body)
    assert response.status_code == 200, response.text
    data = response.json()
    return data, {"Authorization": f"Bearer {data['token']}"}


def safe_dish(client, headers):
    search = client.get("/api/restaurants/search",
                        params={"cuisine": "Biryani", "limit": 5}, headers=headers).json()
    for restaurant in search:
        menu = client.get(f"/api/restaurants/{restaurant['id']}/menu",
                          headers=headers).json()
        for dish in menu["dishes"]:
            if dish["price"] >= 149:
                return dish
    raise AssertionError("no safe dish found")


class RestApiTest(unittest.TestCase):
    def setUp(self):
        self.client_context = TestClient(create_app())
        self.client = self.client_context.__enter__()

    def tearDown(self):
        self.client_context.__exit__(None, None, None)

    def test_health_and_auth_rejection(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        self.assertEqual(self.client.get("/api/cart").status_code, 401)
        self.assertEqual(self.client.get(
            "/api/cart", headers={"Authorization": "Bearer nope"}).status_code, 401)
        self.assertEqual(self.client.get(
            "/api/cart", headers={"Authorization": "Token abc"}).status_code, 401)

    def test_eval_token_flow_and_profile_defaults(self):
        data, headers = make_token(self.client)
        self.assertTrue(data["token"])
        self.assertEqual(data["profile"]["diet"], "veg")
        self.assertEqual(data["profile"]["allergens"], ["peanut"])
        profile = self.client.get("/api/profile", headers=headers).json()
        self.assertEqual(profile["user_id"], data["user_id"])
        # Search defaults to profile city/diet/allergens.
        results = self.client.get("/api/restaurants/search",
                                  params={"limit": 3}, headers=headers).json()
        self.assertTrue(results)
        self.assertTrue(all(r["city"] == "Hyderabad" for r in results))

    def test_eval_token_bad_profile_rejected(self):
        response = self.client.post("/api/eval/token",
                                    json={"allergens": ["mystery_powder"]})
        self.assertEqual(response.status_code, 400)

    def test_full_rest_order_flow(self):
        _, headers = make_token(self.client)
        dish = safe_dish(self.client, headers)
        # user_id in the body is ignored: identity is the token only.
        view = self.client.post("/api/cart/items",
                                json={"dish_id": dish["id"], "user_id": "someone-else"},
                                headers=headers).json()
        self.assertEqual(view["item_count"], 1)
        preview = self.client.post("/api/orders/preview", headers=headers).json()
        self.assertTrue(preview["confirmation_id"])
        # Confirmation required.
        self.assertEqual(self.client.post(
            "/api/orders", json={"confirmation_id": ""}, headers=headers).status_code, 409)
        self.assertEqual(self.client.post(
            "/api/orders", json={}, headers=headers).status_code, 422)
        order = self.client.post(
            "/api/orders", json={"confirmation_id": preview["confirmation_id"]},
            headers=headers).json()
        self.assertEqual(order["status"], "placed")
        status = self.client.get(f"/api/orders/{order['order_id']}", headers=headers).json()
        self.assertEqual(status["status"], "placed")

    def test_rest_user_isolation(self):
        _, headers_a = make_token(self.client)
        _, headers_b = make_token(self.client, diet="non-veg", allergens=[])
        dish = safe_dish(self.client, headers_a)
        self.client.post("/api/cart/items", json={"dish_id": dish["id"]}, headers=headers_a)
        self.assertEqual(self.client.get("/api/cart", headers=headers_b).json()["item_count"], 0)
        preview = self.client.post("/api/orders/preview", headers=headers_a).json()
        # B cannot use A's confirmation, and cannot see A's order.
        self.assertEqual(self.client.post(
            "/api/orders", json={"confirmation_id": preview["confirmation_id"]},
            headers=headers_b).status_code, 409)
        order = self.client.post(
            "/api/orders", json={"confirmation_id": preview["confirmation_id"]},
            headers=headers_a).json()
        self.assertEqual(self.client.get(
            f"/api/orders/{order['order_id']}", headers=headers_b).status_code, 404)

    def test_cart_update_remove_via_rest(self):
        _, headers = make_token(self.client)
        dish = safe_dish(self.client, headers)
        self.client.post("/api/cart/items", json={"dish_id": dish["id"]}, headers=headers)
        view = self.client.patch(f"/api/cart/items/{dish['id']}",
                                 json={"quantity": 2, "confirm_budget": True},
                                 headers=headers).json()
        self.assertEqual(view["item_count"], 2)
        view = self.client.delete(f"/api/cart/items/{dish['id']}", headers=headers).json()
        self.assertEqual(view["item_count"], 0)

    def test_public_order_address_deep_copy(self):
        store = TwiggyStore()
        store.set_profile("u", diet="veg", allergens=[], budget=1000,
                          address={"line": "Original", "city": "Hyderabad"})
        dish = next(d for d in store.dishes.values()
                    if d["veg_type"] == "veg" and d["price"] >= 149
                    and store.restaurants[d["restaurant_id"]]["is_open"])
        store.add_to_cart("u", dish["id"])
        preview = store.preview_order("u")
        order = store.place_order("u", preview["confirmation_id"])
        order["address"]["line"] = "HACKED"
        self.assertEqual(store.orders[order["order_id"]]["address"]["line"], "Original")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def parse_tool_result(result):
    if getattr(result, "structuredContent", None):
        data = result.structuredContent
        return data.get("result", data)
    texts = [block.text for block in result.content if hasattr(block, "text")]
    parsed = [json.loads(text) for text in texts]
    return parsed[0] if len(parsed) == 1 else parsed


class McpHttpTest(unittest.TestCase):
    """Real MCP client over Streamable HTTP against a real uvicorn server."""

    @classmethod
    def setUpClass(cls):
        cls.port = free_port()
        cls.base = f"http://127.0.0.1:{cls.port}"
        config = uvicorn.Config(create_app(), host="127.0.0.1", port=cls.port,
                                log_level="error")
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        cls.http = httpx.Client(trust_env=False, timeout=10)
        for _ in range(100):
            try:
                if cls.http.get(f"{cls.base}/health").status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=10)
        cls.http.close()

    def token(self, **profile):
        body = {"diet": "veg", "allergens": ["peanut"], "city": "Hyderabad", "budget": 1000}
        body.update(profile)
        return self.http.post(f"{self.base}/api/eval/token", json=body).json()["token"]

    def run_mcp(self, token, actions):
        """actions: list of (tool_name, args). Returns list of (is_error, parsed)."""
        async def _run():
            from mcp import ClientSession
            from mcp.client.streamable_http import streamablehttp_client

            def factory(headers=None, timeout=None, auth=None):
                return httpx.AsyncClient(headers=headers, timeout=timeout,
                                         auth=auth, trust_env=False)

            results = []
            async with streamablehttp_client(
                    f"{self.base}/mcp",
                    headers={"Authorization": f"Bearer {token}"},
                    httpx_client_factory=factory) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    for name, args in actions:
                        if name == "__list_tools__":
                            tools = await session.list_tools()
                            results.append((False, tools.tools))
                        else:
                            result = await session.call_tool(name, args)
                            results.append((result.isError,
                                            None if result.isError
                                            else parse_tool_result(result)))
            return results
        return asyncio.run(_run())

    def test_mcp_auth_rejected_without_token(self):
        self.assertEqual(self.http.post(f"{self.base}/mcp", json={}).status_code, 401)
        self.assertEqual(self.http.post(
            f"{self.base}/mcp", json={},
            headers={"Authorization": "Bearer nope"}).status_code, 401)

    def test_mcp_tool_list_and_schemas(self):
        token = self.token()
        [(is_error, tools)] = self.run_mcp(token, [("__list_tools__", {})])
        self.assertFalse(is_error)
        names = [tool.name for tool in tools]
        self.assertEqual(names, ["search_restaurants", "get_menu", "add_to_cart",
                                 "view_cart", "preview_order", "place_order",
                                 "get_order_status"])
        self.assertNotIn("advance_order", names)
        self.assertNotIn("simulate_tick", names)
        by_name = {tool.name: tool for tool in tools}
        self.assertEqual(by_name["place_order"].inputSchema["required"],
                         ["confirmation_id"])
        self.assertEqual(by_name["add_to_cart"].inputSchema["required"], ["dish_id"])
        self.assertEqual(by_name["get_menu"].inputSchema["required"], ["restaurant_id"])
        # Identity is never a tool argument.
        for tool in tools:
            self.assertNotIn("user_id", tool.inputSchema.get("properties", {}))

    def test_mcp_full_order_flow_and_confirmation_required(self):
        token = self.token()
        [(err, search)] = self.run_mcp(token, [("search_restaurants",
                                                {"cuisine": "Biryani", "limit": 3})])
        self.assertFalse(err)
        restaurants = search if isinstance(search, list) else [search]
        dish = None
        for restaurant in restaurants:
            [(err, menu)] = self.run_mcp(token, [("get_menu",
                                                  {"restaurant_id": restaurant["id"]})])
            self.assertFalse(err)
            dish = next((d for d in menu["dishes"] if d["price"] >= 149), None)
            if dish:
                break
        self.assertIsNotNone(dish)

        results = self.run_mcp(token, [
            ("add_to_cart", {"dish_id": dish["id"]}),
            ("view_cart", {}),
            ("preview_order", {}),
        ])
        self.assertTrue(all(not err for err, _ in results))
        preview = results[2][1]
        self.assertTrue(preview["confirmation_id"])

        # Confirmation required: empty and missing both fail as tool errors.
        [(err_empty, _)] = self.run_mcp(token, [("place_order", {"confirmation_id": ""})])
        self.assertTrue(err_empty)
        [(err_missing, _)] = self.run_mcp(token, [("place_order", {})])
        self.assertTrue(err_missing)

        [(err, order)] = self.run_mcp(
            token, [("place_order", {"confirmation_id": preview["confirmation_id"]})])
        self.assertFalse(err)
        self.assertEqual(order["status"], "placed")
        [(err, status)] = self.run_mcp(
            token, [("get_order_status", {"order_id": order["order_id"]})])
        self.assertFalse(err)
        self.assertEqual(status["status"], "placed")

    def test_mcp_user_isolation_via_token(self):
        token_a = self.token()
        token_b = self.token(diet="non-veg", allergens=[])
        [(err, search)] = self.run_mcp(token_a, [("search_restaurants", {"limit": 1})])
        self.assertFalse(err)
        restaurant = search[0] if isinstance(search, list) else search
        [(err, menu)] = self.run_mcp(token_a, [("get_menu",
                                                {"restaurant_id": restaurant["id"]})])
        dish = next(d for d in menu["dishes"] if d["price"] >= 149)
        self.run_mcp(token_a, [("add_to_cart", {"dish_id": dish["id"]})])
        [(err, cart_b)] = self.run_mcp(token_b, [("view_cart", {})])
        self.assertFalse(err)
        self.assertEqual(cart_b["item_count"], 0)
        [(err, preview)] = self.run_mcp(token_a, [("preview_order", {})])
        # B cannot place with A's confirmation.
        [(err_b, _)] = self.run_mcp(
            token_b, [("place_order", {"confirmation_id": preview["confirmation_id"]})])
        self.assertTrue(err_b)


if __name__ == "__main__":
    unittest.main()
