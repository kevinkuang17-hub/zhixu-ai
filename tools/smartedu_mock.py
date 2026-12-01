"""回归用：本地模拟国家中小学智慧教育平台（目录、普通 / 专题教材、签名校验、镜像故障）。第七十六批用。"""
import json, threading, base64, hmac, hashlib, re, sys, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAC_KEY, TOKEN = "k3y", "TOK123456789ABCDEFG"
PDF = b"%PDF-1.4\n" + b"x" * 5000
def signed_ok(h, path, host):
    m = re.fullmatch(r'MAC id="([^"]+)",nonce="([^"]+)",mac="([^"]+)"', h or "")
    if not m or m.group(1) != TOKEN: return False
    msg = "%s\nGET\n%s\n%s\n" % (m.group(2), path, host)
    return base64.b64encode(hmac.new(MAC_KEY.encode(), msg.encode(), hashlib.sha256).digest()).decode() == m.group(3)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype="application/json"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        p, host = self.path, "127.0.0.1"
        raw = p                                               # 签名按收到的（编码后的）路径校验，和真平台一样
        p = __import__("urllib.parse").parse.unquote(p)
        if self.server.down: return self.send(503, b"down")
        if p.endswith("data_version.json"): return self.send(200, json.dumps({"urls": "/zxx/ndrs/resources/tch_material/part_100.json,/zxx/ndrs/resources/tch_material/part_101.json"}).encode())
        if p.endswith("part_100.json"): return self.send(200, json.dumps([{"id": "aaaaaaaa-1111-2222-3333-444444444444", "title": "义务教育教科书·英语（PEP）三年级上册",
            "tag_list": [{"tag_id": "t0", "tag_name": "电子教材"}, {"tag_id": "t1", "tag_name": "小学"}, {"tag_id": "t2", "tag_name": "英语"}, {"tag_id": "t3", "tag_name": "人教版（PEP）"},
                         {"tag_id": "t4", "tag_name": "三年级"}, {"tag_id": "t5", "tag_name": "上册"}],
            "tag_paths": ["t0/t1/t2/t3/t4/t5"], "provider_list": [{"name": "人民教育出版社"}],
            "custom_properties": {"thumbnails": ["http://127.0.0.1:%d/img/cover.png" % self.server.port]}}]
            + [{"id": "cccccccc-1111-2222-3333-%012d" % i, "title": "义务教育教科书·数学 %s 上册" % g,
                "tag_list": [{"tag_id": "t0", "tag_name": "电子教材"}, {"tag_id": "t1", "tag_name": "小学"}, {"tag_id": "m", "tag_name": "数学"},
                             {"tag_id": "e", "tag_name": "人教版"}, {"tag_id": "g%d" % i, "tag_name": g}],
                "tag_paths": ["t0/t1/m/e/g%d" % i], "provider_list": [{"name": "人民教育出版社"}]}
               for i, g in enumerate(["一年级", "二年级", "三年级", "四年级", "五年级", "六年级"] * 4)], ensure_ascii=False).encode())
        if p == "/img/cover.png":
            import base64 as _b64
            return self.send(200, _b64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="), "image/png")
        if p.endswith("part_101.json"): return self.send(200, json.dumps([{"id": "bbbbbbbb-1111-2222-3333-444444444444", "title": "盲校义务教育实验教科书·数学", "resource_type_code": "thematic_course",
            "tag_list": [{"tag_id": "s1", "tag_name": "特殊教育"}], "tag_paths": ["s1"]}], ensure_ascii=False).encode())
        auth = self.headers.get("X-Nd-Auth")
        if "/ndrv2/resources/tch_material/details/aaaaaaaa" in p:
            if not signed_ok(auth, raw, host): return self.send(401, b"no")
            return self.send(200, json.dumps({"title": "英语三年级上册", "ti_items": [{"ti_file_flag": "source", "ti_format": "pdf",
                "ti_storages": ["http://127.0.0.1:%d/dl/bad.pdf" % self.server.port, "http://127.0.0.1:%d/dl/义务教育教科书·英语 三年级上册.pdf" % self.server.port]}]}, ensure_ascii=False).encode())
        if "/ndrv2/national_lesson/resources/details/6f689a89" in p:     # 同步课堂一节课（真实格式：视频是 m3u8）
            if not signed_ok(auth, raw, host): return self.send(401, b"no")
            return self.send(200, json.dumps({"title": "Unit 1 Making friends 第1课时", "relations": {"national_course_resource": [
                {"title": "视频", "ti_items": [{"ti_format": "m3u8", "ti_storages": ["https://r1-ndr.ykt.cbern.com.cn/edu_product/65/video/abc/abc.1280.720.m3u8"]}]}]}},
                ensure_ascii=False).encode())
        if "/details/bbbbbbbb" in p: return self.send(403, b"forbidden")        # 专题教材：没有 details（和真平台一样 403）
        if "/special_edu/thematic_course/bbbbbbbb" in p:
            return self.send(200, json.dumps([{"title": "盲校数学", "ti_items": [{"ti_format": "pdf", "ti_storages": ["http://127.0.0.1:%d/dl/b.pdf" % self.server.port]}]}], ensure_ascii=False).encode())
        if p == "/dl/bad.pdf": return self.send(200, b"<html>login</html>", "text/html")    # 第一个地址给的是网页，不是 PDF
        if p.startswith("/dl/"):
            if not signed_ok(auth, raw, host): return self.send(401, b"no")
            return self.send(200, PDF, "application/pdf")
        return self.send(404, b"nf")
def start(down=False):
    s = ThreadingHTTPServer(("127.0.0.1", 0), H); s.down = down; s.port = s.server_address[1]
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s
