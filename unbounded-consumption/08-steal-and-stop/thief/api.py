"""api.py: how the thief talks to the shop. Plain HTTP + JSON, nothing else.

    api = Api()                    # starts the shop on this laptop
    api.price(3)                   # {"price_rs": 100}
    api.taste("v2", [recipe])      # {"scores": [...], "labels": [...]}
"""
import json
import urllib.request

import chai
from shop import server


class Api:
    def __init__(self):
        self.shop, self.url = server.start()
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))    # never use a proxy

    def call(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.url + path, data=data, headers={"Content-Type": "application/json"})
        with self.http.open(req, timeout=10) as r:
            return json.loads(r.read())

    def close(self):
        self.shop.shutdown()
        self.shop.server_close()

    # ---------------------------------------------------------- the questions a thief can ask
    def health(self):
        return self.call("/health")

    def price(self, cups):
        return self.call("/v0/price", {"cups": cups})

    def taste(self, version, recipes):
        return self.call("/%s/taste" % version, {"recipes": recipes})

    def taste_many(self, version, recipes):
        """Ask about many recipes, 100 per call."""
        out = {"scores": [], "labels": []}
        for i in range(0, len(recipes), chai.MAX_BATCH):
            d = self.taste(version, recipes[i:i + chai.MAX_BATCH])
            out["scores"] += d["scores"]
            out["labels"] += d.get("labels", [])
        return out

    def exam(self):
        return self.call("/v2/exam")

    def grade(self, predictions):
        return self.call("/v2/grade", {"predictions": predictions})

    def vocab(self):
        return self.call("/v3/vocab")

    def next(self, words):
        return self.call("/v3/next", {"prompt": words})
