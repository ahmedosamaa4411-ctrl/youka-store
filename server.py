import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = BASE_DIR / "public"
IS_VERCEL = bool(os.environ.get("VERCEL"))
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
SUPABASE_BUCKET = "youka-uploads"
BUNDLED_STORE_FILE = BASE_DIR / "data" / "store.json"
if IS_VERCEL:
    DATA_DIR = Path("/tmp/youka-store/data")
    UPLOADS_DIR = Path("/tmp/youka-store/uploads")
else:
    DATA_DIR = BASE_DIR / "data"
    UPLOADS_DIR = PUBLIC_DIR / "uploads"
STORE_FILE = DATA_DIR / "store.json"

DATA_LOCK = threading.Lock()
ACTIVE_TOKENS = set()

ALLOWED_IMAGE_EXTS = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}

DEFAULT_STORE = {
    "settings": {
        "brandName": "YOUKA STORE",
        "tagline": "أناقة نسائية عصرية بلمسة فاخرة",
        "announcement": "شحن سريع لجميع المحافظات • تشكيلة الموسم الجديد متاحة الآن",
        "heroTitle": "تألقي بأسلوبك الخاص",
        "heroSubtitle": "قطع نسائية مختارة بعناية تجمع بين الرقي والراحة لإطلالة يومية استثنائية.",
        "currency": "ج.م",
        "whatsapp": "201207826244",
        "instagram": "https://instagram.com",
        "tiktok": "https://tiktok.com",
        "adminPin": "Aya01207826244",
    },
    "categories": [
        {
            "id": "cat-sweatshirts",
            "name": "سويت شيرت",
            "subtitle": "قصّات أوفر سايز وخامات قطنية فاخرة",
            "createdAt": 1734400001,
        },
        {
            "id": "cat-dresses",
            "name": "دريسات",
            "subtitle": "إطلالات ناعمة للخروج والمناسبات",
            "createdAt": 1734400002,
        },
        {
            "id": "cat-blazers",
            "name": "بليزرات وجاكيتات",
            "subtitle": "لمسة كلاسيك شيك تناسب كل الأوقات",
            "createdAt": 1734400003,
        },
        {
            "id": "cat-sets",
            "name": "أطقم شيك",
            "subtitle": "تنسيقات جاهزة بألوان هادية ومميزة",
            "createdAt": 1734400004,
        },
    ],
    "products": [
        {
            "id": "prod-1",
            "categoryId": "cat-sweatshirts",
            "name": "سويت شيرت أوفر سايز روز باودر",
            "price": 850,
            "oldPrice": 1050,
            "description": "سويت شيرت خامة ميلتون قطن 100% مبطن ناعم بقصة أوفر سايز مريحة ولون روز هادي يليق بكل التنسيقات.",
            "sizes": ["S", "M", "L", "XL"],
            "colors": ["روز باودر", "أسود فحمي", "أوف وايت"],
            "badge": "الأكثر مبيعاً",
            "inStock": True,
            "featured": True,
            "image": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?auto=format&fit=crop&w=900&q=85",
            "createdAt": 1734400101,
        },
        {
            "id": "prod-2",
            "categoryId": "cat-sweatshirts",
            "name": "هودي سويت شيرت نوار مينيمال",
            "price": 920,
            "oldPrice": None,
            "description": "تصميم مينيمال أنيق باللون الأسود المطفي مع تفاصيل خياطة راقية وخامة دافئة وثابتة مع الغسيل.",
            "sizes": ["M", "L", "XL"],
            "colors": ["أسود", "رمادي دخاني"],
            "badge": "جديد",
            "inStock": True,
            "featured": True,
            "image": "https://images.unsplash.com/photo-1554568218-0f1715e72254?auto=format&fit=crop&w=900&q=85",
            "createdAt": 1734400102,
        },
        {
            "id": "prod-3",
            "categoryId": "cat-dresses",
            "name": "دريس ساتان شامبين سهرة",
            "price": 1650,
            "oldPrice": 1950,
            "description": "دريس انسيابي بخامة ساتان حريري فاخرة وقصة تبرز الأناقة بأسلوب هادي وراقي للمناسبات المسائية.",
            "sizes": ["S", "M", "L"],
            "colors": ["شامبين روز", "أسود ملكي"],
            "badge": "خصم",
            "inStock": True,
            "featured": True,
            "image": "https://images.unsplash.com/photo-1595777457583-95e059d581b8?auto=format&fit=crop&w=900&q=85",
            "createdAt": 1734400103,
        },
        {
            "id": "prod-4",
            "categoryId": "cat-blazers",
            "name": "بليزر كلاسيك قصّة باريسية",
            "price": 1480,
            "oldPrice": None,
            "description": "بليزر مبطن بالكامل بأكتاف متناسقة وأزرار معدنية أنيقة، مثالي للعمل والخروجات الكاجوال الشيك.",
            "sizes": ["S", "M", "L", "XL"],
            "colors": ["أسود", "بيج رملي", "كشمير"],
            "badge": "جديد",
            "inStock": True,
            "featured": True,
            "image": "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?auto=format&fit=crop&w=900&q=85",
            "createdAt": 1734400104,
        },
        {
            "id": "prod-5",
            "categoryId": "cat-sets",
            "name": "طقم كاجوال شيك قطعتين لؤلؤي",
            "price": 1350,
            "oldPrice": 1550,
            "description": "طقم عملي وراقي من قطعتين بخامة ناعمة وانسيابية، يوفر إطلالة متكاملة بدون مجهود.",
            "sizes": ["One Size", "M", "L"],
            "colors": ["كريمي لؤلؤي", "موكا", "روز هادي"],
            "badge": "كمية محدودة",
            "inStock": True,
            "featured": False,
            "image": "https://images.unsplash.com/photo-1485968579580-b6d095142e6e?auto=format&fit=crop&w=900&q=85",
            "createdAt": 1734400105,
        },
    ],
}


def use_supabase():
    return bool(SUPABASE_URL and SUPABASE_SERVICE_KEY)


def supabase_request(method, path, body=None, content_type="application/json", extra_headers=None):
    url = f"{SUPABASE_URL}{path}"
    headers = {
        "apikey": SUPABASE_SERVICE_KEY,
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
    }
    if content_type:
        headers["Content-Type"] = content_type
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Supabase HTTP {e.code}: {err_body}")


def load_initial_store():
    if BUNDLED_STORE_FILE.exists():
        return json.loads(BUNDLED_STORE_FILE.read_text(encoding="utf-8"))
    return json.loads(json.dumps(DEFAULT_STORE))


def ensure_store():
    if use_supabase():
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    if not STORE_FILE.exists():
        if IS_VERCEL and BUNDLED_STORE_FILE.exists():
            STORE_FILE.write_text(
                BUNDLED_STORE_FILE.read_text(encoding="utf-8"), encoding="utf-8"
            )
        else:
            STORE_FILE.write_text(
                json.dumps(DEFAULT_STORE, ensure_ascii=False, indent=2), encoding="utf-8"
            )


def read_store():
    if use_supabase():
        _, raw = supabase_request("GET", "/rest/v1/youka_store?id=eq.main&select=data")
        rows = json.loads(raw.decode("utf-8") or "[]")
        if rows and isinstance(rows[0].get("data"), dict):
            return rows[0]["data"]
        initial = load_initial_store()
        write_store(initial)
        return initial
    with DATA_LOCK:
        ensure_store()
        return json.loads(STORE_FILE.read_text(encoding="utf-8"))


def write_store(data):
    if use_supabase():
        payload = json.dumps({"id": "main", "data": data}, ensure_ascii=False).encode("utf-8")
        supabase_request(
            "POST",
            "/rest/v1/youka_store",
            body=payload,
            extra_headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        )
        return
    with DATA_LOCK:
        ensure_store()
        tmp = STORE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(STORE_FILE)


def upload_image(filename, raw_bytes, mime_type):
    if use_supabase():
        supabase_request(
            "POST",
            f"/storage/v1/object/{SUPABASE_BUCKET}/{filename}",
            body=raw_bytes,
            content_type=mime_type,
            extra_headers={"x-upsert": "true"},
        )
        return f"{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_BUCKET}/{filename}"
    ensure_store()
    out_path = UPLOADS_DIR / filename
    out_path.write_bytes(raw_bytes)
    return f"/uploads/{filename}"


def make_admin_token(admin_pin):
    exp = int(time.time()) + 30 * 86400
    secret = f"youka:{admin_pin}:{SUPABASE_SERVICE_KEY}".encode("utf-8")
    sig = hmac.new(secret, str(exp).encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{exp}.{sig}"


def verify_admin_token(token, admin_pin):
    if not token or "." not in token:
        return False
    parts = token.split(".", 1)
    try:
        exp = int(parts[0])
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    secret = f"youka:{admin_pin}:{SUPABASE_SERVICE_KEY}".encode("utf-8")
    expected = hmac.new(secret, str(exp).encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(parts[1], expected)


def normalize_product_images(body):
    imgs = []
    if isinstance(body.get("images"), list):
        imgs = [str(u).strip() for u in body["images"] if str(u).strip()]
    single = str(body.get("image", "")).strip()
    if single and single not in imgs:
        imgs.insert(0, single)
    return imgs


def public_store_payload(data):
    safe_settings = {k: v for k, v in data["settings"].items() if k != "adminPin"}
    return {
        "settings": safe_settings,
        "categories": data["categories"],
        "products": data["products"],
    }


class YoukaHandler(BaseHTTPRequestHandler):
    server_version = "YoukaStore/1.0"

    def log_message(self, format, *args):
        # Compact console logging
        print(f"[YOUKA] {self.address_string()} - {format % args}")

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self, max_bytes=12 * 1024 * 1024):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > max_bytes:
            return None
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def is_authorized(self):
        token = self.headers.get("X-Admin-Token", "").strip()
        if not token:
            return False
        if token in ACTIVE_TOKENS:
            return True
        data = read_store()
        admin_pin = str(data["settings"].get("adminPin", "Aya01207826244"))
        return verify_admin_token(token, admin_pin)

    def serve_file(self, filepath: Path):
        if not filepath.exists() or not filepath.is_file():
            self.send_error(404, "Not Found")
            return
        mime, _ = mimetypes.guess_type(str(filepath))
        if not mime:
            mime = "application/octet-stream"
        if mime.startswith("text/") or mime == "application/javascript":
            mime += "; charset=utf-8"
        content = filepath.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/store":
            data = read_store()
            self.send_json(200, public_store_payload(data))
            return

        if path == "/api/admin/verify":
            if self.is_authorized():
                self.send_json(200, {"ok": True})
            else:
                self.send_json(401, {"error": "Unauthorized"})
            return

        if path == "/" or path == "/index.html":
            self.serve_file(PUBLIC_DIR / "index.html")
            return

        if path in ("/admin", "/admin/", "/admin.html"):
            self.serve_file(PUBLIC_DIR / "admin.html")
            return

        # Static files under public/
        rel = path.lstrip("/")
        target = (PUBLIC_DIR / rel).resolve()
        if str(target).startswith(str(PUBLIC_DIR.resolve())) and target.is_file():
            self.serve_file(target)
            return

        self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/admin/login":
            try:
                body = self.read_json_body() or {}
            except Exception:
                self.send_json(400, {"error": "Invalid JSON"})
                return
            pin = str(body.get("pin", "")).strip()
            data = read_store()
            admin_pin = str(data["settings"].get("adminPin", "Aya01207826244"))
            if pin == admin_pin:
                token = make_admin_token(admin_pin)
                ACTIVE_TOKENS.add(token)
                self.send_json(200, {"token": token})
            else:
                self.send_json(401, {"error": "كلمة المرور غير صحيحة"})
            return

        if not self.is_authorized():
            self.send_json(401, {"error": "يرجى تسجيل الدخول كأدمن أولاً"})
            return

        if path == "/api/admin/upload":
            try:
                body = self.read_json_body()
                if not body or "dataUrl" not in body:
                    self.send_json(400, {"error": "Missing image data"})
                    return
                match = re.match(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", body["dataUrl"])
                if not match:
                    self.send_json(400, {"error": "صيغة الصورة غير مدعومة"})
                    return
                mime_type, b64_data = match.group(1).lower(), match.group(2)
                ext = ALLOWED_IMAGE_EXTS.get(mime_type)
                if not ext:
                    self.send_json(400, {"error": "استخدمي صور JPG أو PNG أو WEBP"})
                    return
                raw_bytes = base64.b64decode(b64_data)
                if len(raw_bytes) > 8 * 1024 * 1024:
                    self.send_json(400, {"error": "حجم الصورة يتجاوز 8 ميجابايت"})
                    return
                filename = f"{uuid.uuid4().hex}{ext}"
                url = upload_image(filename, raw_bytes, mime_type)
                self.send_json(201, {"url": url})
            except Exception as e:
                self.send_json(500, {"error": f"فشل رفع الصورة: {e}"})
            return

        if path == "/api/admin/categories":
            body = self.read_json_body() or {}
            name = str(body.get("name", "")).strip()
            if not name:
                self.send_json(400, {"error": "اسم القسم مطلوب"})
                return
            data = read_store()
            cat = {
                "id": f"cat-{uuid.uuid4().hex[:8]}",
                "name": name,
                "subtitle": str(body.get("subtitle", "")).strip(),
                "createdAt": int(time.time()),
            }
            data["categories"].append(cat)
            write_store(data)
            self.send_json(201, cat)
            return

        if path == "/api/admin/products":
            body = self.read_json_body() or {}
            name = str(body.get("name", "")).strip()
            category_id = str(body.get("categoryId", "")).strip()
            if not name or not category_id:
                self.send_json(400, {"error": "اسم المنتج والقسم مطلوبان"})
                return
            try:
                price = float(body.get("price", 0))
            except Exception:
                self.send_json(400, {"error": "السعر غير صالح"})
                return
            old_price = body.get("oldPrice")
            old_price_val = float(old_price) if old_price not in (None, "", 0, "0") else None

            imgs = normalize_product_images(body)
            data = read_store()
            prod = {
                "id": f"prod-{uuid.uuid4().hex[:8]}",
                "categoryId": category_id,
                "name": name,
                "price": price,
                "oldPrice": old_price_val,
                "description": str(body.get("description", "")).strip(),
                "sizes": body.get("sizes") or ["S", "M", "L", "XL"],
                "colors": body.get("colors") or [],
                "badge": str(body.get("badge", "")).strip(),
                "inStock": bool(body.get("inStock", True)),
                "featured": bool(body.get("featured", False)),
                "image": imgs[0] if imgs else "",
                "images": imgs,
                "createdAt": int(time.time()),
            }
            data["products"].insert(0, prod)
            write_store(data)
            self.send_json(201, prod)
            return

        self.send_json(404, {"error": "Endpoint not found"})

    def do_PUT(self):
        if not self.is_authorized():
            self.send_json(401, {"error": "Unauthorized"})
            return

        parsed = urlparse(self.path)
        path = parsed.path
        body = self.read_json_body() or {}

        if path == "/api/admin/settings":
            data = read_store()
            allowed_keys = {
                "brandName",
                "tagline",
                "announcement",
                "heroTitle",
                "heroSubtitle",
                "currency",
                "whatsapp",
                "instagram",
                "tiktok",
                "adminPin",
            }
            for k in allowed_keys:
                if k in body:
                    val = str(body[k]).strip()
                    if k == "adminPin" and not val:
                        continue
                    data["settings"][k] = val
            write_store(data)
            self.send_json(200, public_store_payload(data)["settings"])
            return

        if path.startswith("/api/admin/categories/"):
            cat_id = path.split("/")[-1]
            data = read_store()
            for cat in data["categories"]:
                if cat["id"] == cat_id:
                    if "name" in body and str(body["name"]).strip():
                        cat["name"] = str(body["name"]).strip()
                    if "subtitle" in body:
                        cat["subtitle"] = str(body["subtitle"]).strip()
                    write_store(data)
                    self.send_json(200, cat)
                    return
            self.send_json(404, {"error": "القسم غير موجود"})
            return

        if path.startswith("/api/admin/products/"):
            prod_id = path.split("/")[-1]
            data = read_store()
            for prod in data["products"]:
                if prod["id"] == prod_id:
                    if "name" in body:
                        prod["name"] = str(body["name"]).strip()
                    if "categoryId" in body:
                        prod["categoryId"] = str(body["categoryId"]).strip()
                    if "price" in body:
                        prod["price"] = float(body["price"])
                    if "oldPrice" in body:
                        op = body["oldPrice"]
                        prod["oldPrice"] = float(op) if op not in (None, "", 0, "0") else None
                    if "description" in body:
                        prod["description"] = str(body["description"]).strip()
                    if "sizes" in body:
                        prod["sizes"] = body["sizes"]
                    if "colors" in body:
                        prod["colors"] = body["colors"]
                    if "badge" in body:
                        prod["badge"] = str(body["badge"]).strip()
                    if "inStock" in body:
                        prod["inStock"] = bool(body["inStock"])
                    if "featured" in body:
                        prod["featured"] = bool(body["featured"])
                    if "images" in body or "image" in body:
                        imgs = normalize_product_images(body)
                        prod["images"] = imgs
                        prod["image"] = imgs[0] if imgs else ""
                    write_store(data)
                    self.send_json(200, prod)
                    return
            self.send_json(404, {"error": "المنتج غير موجود"})
            return

        self.send_json(404, {"error": "Endpoint not found"})

    def do_DELETE(self):
        if not self.is_authorized():
            self.send_json(401, {"error": "Unauthorized"})
            return

        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/admin/categories/"):
            cat_id = path.split("/")[-1]
            data = read_store()
            before = len(data["categories"])
            data["categories"] = [c for c in data["categories"] if c["id"] != cat_id]
            if len(data["categories"]) == before:
                self.send_json(404, {"error": "القسم غير موجود"})
                return
            # Remove products belonging to deleted category
            data["products"] = [p for p in data["products"] if p["categoryId"] != cat_id]
            write_store(data)
            self.send_json(200, {"deleted": cat_id})
            return

        if path.startswith("/api/admin/products/"):
            prod_id = path.split("/")[-1]
            data = read_store()
            before = len(data["products"])
            data["products"] = [p for p in data["products"] if p["id"] != prod_id]
            if len(data["products"]) == before:
                self.send_json(404, {"error": "المنتج غير موجود"})
                return
            write_store(data)
            self.send_json(200, {"deleted": prod_id})
            return

        self.send_json(404, {"error": "Endpoint not found"})


def run():
    ensure_store()
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), YoukaHandler)
    print(f"YOUKA STORE server running on http://localhost:{port}")
    print(f"  - Customer Storefront: http://localhost:{port}/")
    print(f"  - Admin Dashboard:     http://localhost:{port}/admin")
    server.serve_forever()


if __name__ == "__main__":
    run()
