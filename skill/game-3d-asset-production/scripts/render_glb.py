"""Render a GLB to a front-view PNG with three.js in headless Chromium."""
import asyncio, functools, http.server, os, shutil, socketserver, sys, tempfile, threading
from playwright.async_api import async_playwright

HTML = """<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;background:#c9ccd1;overflow:hidden}</style></head>
<body><script type="importmap">{"imports":{
"three":"https://unpkg.com/three@0.160.0/build/three.module.js",
"three/addons/":"https://unpkg.com/three@0.160.0/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const W=900,H=1320;
const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
r.setSize(W,H); r.setPixelRatio(1); r.outputColorSpace=THREE.SRGBColorSpace;
document.body.appendChild(r.domElement);
const sc=new THREE.Scene(); sc.background=new THREE.Color(0xc9ccd1);
sc.add(new THREE.HemisphereLight(0xffffff,0x8a8f96,2.0));
const k=new THREE.DirectionalLight(0xffffff,2.2); k.position.set(2,3,4); sc.add(k);
const f=new THREE.DirectionalLight(0xffffff,1.2); f.position.set(-3,1.5,2); sc.add(f);
const b=new THREE.DirectionalLight(0xffffff,0.9); b.position.set(0,2,-4); sc.add(b);
const cam=new THREE.OrthographicCamera(-1.5,1.5,2.2,-2.2,0.01,100);
new GLTFLoader().load('./model.glb',g=>{
  const o=g.scene; o.updateMatrixWorld(true);
  const box=new THREE.Box3();
  o.traverse(n=>{ if(n.isMesh && n.geometry){ n.geometry.computeBoundingBox();
    const b=n.geometry.boundingBox.clone().applyMatrix4(n.matrixWorld); box.union(b); }});
  const size=new THREE.Vector3(), ctr=new THREE.Vector3();
  box.getSize(size); box.getCenter(ctr);
  o.position.set(-ctr.x, 0, -ctr.z);
  cam.position.set(0, 0, 6); cam.lookAt(0, 0, 0);
  sc.add(o);
  console.log('bbox y', box.min.y.toFixed(3), box.max.y.toFixed(3), 'size', size.y.toFixed(3));
  if(g.animations && g.animations.length){
    const mx=new THREE.AnimationMixer(o);
    const act=mx.clipAction(g.animations[0]); act.play();
    mx.setTime((g.animations[0].duration||1)*0.35);
    mx.update(0);
    window.__clips=g.animations.map(a=>a.name);
  }
  r.render(sc,cam);
  window.__done=true;
},undefined,e=>{window.__err=String(e);window.__done=true;});
</script></body></html>"""


def serve(d):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=d)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


async def shot(glb, out):
    d = tempfile.mkdtemp()
    shutil.copyfile(glb, os.path.join(d, "model.glb"))
    open(os.path.join(d, "index.html"), "w").write(HTML)
    httpd, port = serve(d)
    async with async_playwright() as p:
        br = await p.chromium.launch(channel="msedge",
                                     args=["--enable-unsafe-swiftshader", "--use-gl=angle",
                                           "--use-angle=swiftshader", "--no-sandbox"])
        pg = await br.new_page(viewport={"width": 900, "height": 1320})
        await pg.goto("http://127.0.0.1:%d/index.html" % port)
        await pg.wait_for_function("window.__done===true", timeout=120000)
        err = await pg.evaluate("window.__err||''")
        if err:
            print("ERR", err)
        await pg.screenshot(path=out)
        await br.close()
    httpd.shutdown()
    autocrop(out)
    print("shot ->", out)


def autocrop(path, bg=(201, 204, 209), pad=26):
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGB")
    bgim = Image.new("RGB", im.size, bg)
    diff = ImageChops.difference(im, bgim).convert("L").point(lambda v: 255 if v > 12 else 0)
    box = diff.getbbox()
    if not box:
        return
    l, t, r, b = box
    l, t = max(0, l - pad), max(0, t - pad)
    r, b = min(im.width, r + pad), min(im.height, b + pad)
    im.crop((l, t, r, b)).save(path)


if __name__ == "__main__":
    glb, out = sys.argv[1], sys.argv[2]
    asyncio.run(shot(glb, out))
