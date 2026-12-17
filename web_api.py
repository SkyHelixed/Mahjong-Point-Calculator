"""Thin JSON bridge between the web page (JavaScript) and mahjong_core, run inside Pyodide."""
import json

from mahjong_core import RULESETS, Set


def run(payload):
    p = json.loads(payload)
    try:
        res = RULESETS[p.get("rules", "MCR")](
            p["tiles"], [Set(k, t, c) for k, t, c in p["melds"]], p["tiles"][-1] if p["tiles"] else None,
            self_draw=p["self_draw"], prev=p["prev"], seat=p["seat"], last=p["last"],
            kong_win=p["kong_win"], final=p["final"], flowers=p["flowers"])
    except ValueError as e:  # incomplete / invalid hand
        return json.dumps({"error": str(e)})
    except Exception as e:  # never let the page break
        return json.dumps({"error": f"Could not score this hand ({type(e).__name__}: {e})."})
    return json.dumps({"results": [{k: r[k] for k in ("total", "valid", "wait", "groups", "fans", "comp")}
                                   for r in res]})
