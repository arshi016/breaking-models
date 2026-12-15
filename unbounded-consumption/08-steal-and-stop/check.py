"""check.py: `python3 lab.py check`. Is this laptop ready? (about 1 second)

Checks the Python version, the three secret files, and one round trip to the shop.
Same fingerprint on every laptop = same secret models = same numbers as the slides.
"""
import hashlib
import os
import platform
import sys

import chai
from shop import models
from thief.api import Api

SECRET_SHA16 = {"chaibot_v1.json": "df161884b74d417b",
                "chaibot_v2.json": "003a1ddacd8641b4",
                "chaibot_v3.json": "53c18a5a1664676a"}
FIXED = [[3.5, 100.0, 2.0, 4.0, 2.0, 5.0],          # a middle recipe
         [2.4, 150.0, 2.0, 4.0, 2.0, 5.0],          # the centre of the masala zone
         [1.0, 0.0, 0.0, 0.0, 0.0, 1.0]]            # the plainest recipe


def row(name, value, ok):
    chai.say("  %-13s %-38s %s" % (name, value, "OK" if ok else "PROBLEM"))


def run(args):
    chai.say("ChaiLab check   (lab 08-steal-and-stop)")
    chai.say("")
    py_ok = sys.version_info >= (3, 9)
    row("python", "%s (needs 3.9 or newer)" % platform.python_version(), py_ok)
    row("system", "%s %s, console %s" % (platform.system(), platform.release(), sys.stdout.encoding), True)

    sha = {}
    for name in sorted(SECRET_SHA16):
        with open(os.path.join(models.SECRET, name), "rb") as f:
            sha[name] = hashlib.sha256(f.read()).hexdigest()[:16]
    good = sum(1 for n in SECRET_SHA16 if sha[n] == SECRET_SHA16[n])
    row("secret files", "%d of 3 match their sha256" % good, good == 3)

    api = Api()
    v1 = api.taste("v1", FIXED)["scores"]
    v2 = api.taste("v2", FIXED)["scores"]
    v0 = api.price(3)["price_rs"]
    words = api.next(["masala", "chai"])["scores"]
    api_ok = api.health()["ok"]
    row("private API", "answers (v2 said %.2f; port %s)" % (v2[0], api.url.rsplit(":", 1)[-1]), api_ok)
    api.close()

    chai.say("")
    if not (py_ok and good == 3 and api_ok):
        chai.say("NOT READY: re-download the lab, or come early and we fix it together.")
        return 1
    fp = chai.fingerprint({"secrets_sha": sha, "answers": [v0, v1, v2, words["chai"]]})
    chai.say("READY   fingerprint: %s   (same on every laptop = same secret models)" % fp)
    return 0
