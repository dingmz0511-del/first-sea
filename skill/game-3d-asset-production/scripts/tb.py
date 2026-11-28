"""Tripo Studio REST client (bearer JWT, proxy aware).

All calls go to https://api.tripo3d.ai with the Origin/Referer of the Studio web app,
which the API requires — without them you get 403 even with a valid JWT.
"""
import json, os, time, urllib.error, urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
API = "https://api.tripo3d.ai"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0")
PROXY = os.environ.get("TRIPO_PROXY", "")  # e.g. http://127.0.0.1:7897 ; empty = direct


def _opener():
    if PROXY:
        h = urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
    else:
        h = urllib.request.ProxyHandler({})
    return urllib.request.build_opener(h)


OP = _opener()
JWT_FILE = os.environ.get("G3D_JWT_FILE", os.path.join(BASE_DIR, "jwt.txt"))


def jwt():
    return open(JWT_FILE).read().strip()


def api(path, body=None, method="POST", timeout=90, tries=3):
    data = None
    headers = {"Authorization": "Bearer " + jwt(),
               "Origin": "https://studio.tripo3d.ai",
               "Referer": "https://studio.tripo3d.ai/",
               "X-Lang": "en", "User-Agent": UA}
    if isinstance(body, (bytes, bytearray)):
        data = body
    elif body is not None:
        data = json.dumps(body).encode()
    if data is not None:
        headers["Content-Type"] = "application/json"
    last = None
    for a in range(tries):
        req = urllib.request.Request(API + path, data=data, method=method)
        for k, v in headers.items():
            req.add_header(k, v)
        try:
            with OP.open(req, timeout=timeout) as r:
                txt = r.read().decode()
                try:
                    return json.loads(txt)
                except Exception:
                    return {"http": r.status, "text": txt[:400]}
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "ignore")
            try:
                d = json.loads(txt)
                d["_http"] = e.code
                return d
            except Exception:
                return {"_http": e.code, "text": txt[:300]}
        except Exception as e:  # network hiccup -> retry
            last = e
            time.sleep(2 + a * 3)
    return {"error": "network: %s" % last}


def download(url, path, timeout=900):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with OP.open(req, timeout=timeout) as r:
        data = r.read()
    open(path, "wb").write(data)
    return len(data)
