"""ask_api.py: how the thief talks to the shop. Plain HTTP + JSON, nothing else.

    api = Api()                    # starts the shop on this laptop
    api.taste("v2", [recipe])      # {"scores": [...], "labels": [...]}
"""
import json
import urllib.request

import common
from shop import api_server


class Api:
    def __init__(self):
        self.shop, self.url = api_server.start()
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))    # never use a proxy

    def call(self, path, body):
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with self.http.open(req, timeout=10) as r:
            return json.loads(r.read())

    def close(self):
        self.shop.shutdown()
        self.shop.server_close()

    # ---------------------------------------------------------- the questions a thief can ask
    def taste(self, version, recipes):
        return self.call("/%s/taste" % version, {"recipes": recipes})

    def taste_many(self, version, recipes):
        """Ask about many recipes, 100 per call."""
        out = {"scores": [], "labels": []}
        for i in range(0, len(recipes), common.RECIPES_PER_CALL):
            d = self.taste(version, recipes[i:i + common.RECIPES_PER_CALL])
            out["scores"] += d["scores"]
            out["labels"] += d.get("labels", [])
        return out
