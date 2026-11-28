"""Tripo session bootstrap with retries and optional local proxy.

python sess.py <email> <password> <jwt_out>
"""
import http.cookiejar
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0")
PROXY = "http://127.0.0.1:7897"


def opener(use_proxy=True):
    cj = http.cookiejar.CookieJar()
    if use_proxy:
        h = urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})
        return urllib.request.build_opener(h, urllib.request.HTTPCookieProcessor(cj)), cj
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj)), cj


def req(op, url, method="GET", data=None, hdrs=None, tries=6, timeout=45):
    last = ""
    for i in range(tries):
        r = urllib.request.Request(url, data=data, method=method)
        r.add_header("User-Agent", UA)
        r.add_header("Accept", "application/json")
        if data is not None:
            r.add_header("Content-Type", "application/json")
        for k, v in (hdrs or {}).items():
            r.add_header(k, v)
        try:
            with op.open(r, timeout=timeout) as x:
                return x.status, x.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "ignore")
        except Exception as e:
            last = str(e)
            time.sleep(2 + i * 2)
    return 0, "NETERR " + last


def bootstrap(email, pw, use_proxy=True):
    op, cj = opener(use_proxy)
    st, t = req(op, "https://auth.tripo3d.ai/self-service/login/browser"
                   "?return_to=https://studio.tripo3d.ai/")
    if st != 200:
        return None, "flow %s %s" % (st, t[:100])
    f = json.loads(t)
    csrf = [n["attributes"]["value"] for n in f["ui"]["nodes"]
            if n["attributes"]["name"] == "csrf_token"][0]
    body = urllib.parse.urlencode({"method": "password", "identifier": email,
                                   "password": pw, "csrf_token": csrf}).encode()
    st, t = req(op, "https://auth.tripo3d.ai/self-service/login?flow=" + f["id"],
                method="POST", data=body,
                hdrs={"Content-Type": "application/x-www-form-urlencoded",
                      "Origin": "https://www.tripo3d.ai",
                      "Referer": "https://www.tripo3d.ai/"})
    if st != 200:
        try:
            msg = (json.loads(t).get("ui", {}).get("messages") or [{}])[0].get("text", "")
        except Exception:
            msg = t[:100]
        return None, "login %s %s" % (st, msg[:100])
    hdr = {"Origin": "https://studio.tripo3d.ai",
           "Referer": "https://studio.tripo3d.ai/",
           "X-Client-ID": "homepage-web", "X-Platform": "web",
           "X-App-Version": "1.0.0", "X-SDK-Version": "1.0.0", "X-Business": "tripo"}
    st, t = req(op, "https://auth.tripo3d.ai/identity/session/refresh",
                method="POST", data=b"{}", hdrs=hdr)
    try:
        d = json.loads(t)
    except Exception:
        d = {}
    jwt = (d.get("data") or {}).get("jwt")
    if jwt:
        return jwt, "ok refresh"
    st2, t2 = req(op, "https://auth.tripo3d.ai/identity/session", hdrs=hdr)
    try:
        d2 = json.loads(t2)
    except Exception:
        d2 = {}
    jwt = (d2.get("data") or {}).get("jwt") or d2.get("jwt")
    if jwt:
        return jwt, "ok session"
    return None, "refresh %s %s | session %s %s" % (st, t[:120], st2, t2[:120])


if __name__ == "__main__":
    j, st = bootstrap(sys.argv[1], sys.argv[2])
    print(st)
    if j:
        open(sys.argv[3], "w").write(j)
        print("jwt_len", len(j))
