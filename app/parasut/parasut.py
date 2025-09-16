import httpx, asyncio, logging
from datetime import datetime
from django.utils import timezone

# PARAŞÜT SABİTLERİ
PARASUT_CLIENT_ID     = "sxYJt54DgyXxzr3-obhadVmlB62svZZOIawWUOfWSnA"
PARASUT_CLIENT_SECRET = "tuPX6Saq4zPrZlJnkp_lGUUJzxoatjFKDKDGMm00Op4"
PARASUT_USERNAME      = "osman.koc@evolvechat.com"
PARASUT_PASSWORD      = "Evolve1234!"
PARASUT_COMPANY_ID    = "695376"

# ────────────── TOKEN ──────────────
async def get_access_token():
    url = "https://api.parasut.com/oauth/token"
    payload = {
        "grant_type": "password",
        "client_id": PARASUT_CLIENT_ID,
        "client_secret": PARASUT_CLIENT_SECRET,
        "username": PARASUT_USERNAME,
        "password": PARASUT_PASSWORD
    }
    async with httpx.AsyncClient() as client:
        r = await client.post(url, data=payload, timeout=60)
    if r.status_code == 200:
        return r.json()["access_token"]
    raise Exception(f"Access Token alınamadı: {r.text}")

# ────────────── MÜŞTERİ OLUŞTUR ──────────────
async def create_customer(token, subscriber, address, city,user):
    url = f"https://api.parasut.com/v4/{PARASUT_COMPANY_ID}/contacts"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    data = {
        "data": {
            "type": "contacts",
            "attributes": {
                "name": subscriber.full_name,
                "email": user.email,
                "tax_number": subscriber.tckn or "11111111111",
                "tax_office": city or "İstanbul",
                "address": address,
                "city": city,
                "district": city,
                "account_type": "customer"
            }
        }
    }

    async with httpx.AsyncClient() as client:
        r = await client.post(url, headers=headers, json=data, timeout=60)
    if r.status_code == 201:
        return r.json()["data"]["id"]
    raise Exception(f"Müşteri oluşturulamadı: {r.text}")

# ────────────── FATURA OLUŞTUR ──────────────
import xml.etree.ElementTree as ET
import httpx

def get_usd_try_exchange_rate():
    import xml.etree.ElementTree as ET
    import httpx
    try:
        response = httpx.get("https://www.tcmb.gov.tr/kurlar/today.xml", timeout=10)
        response.raise_for_status()
        root = ET.fromstring(response.content)
        usd = root.find("./Currency[@CurrencyCode='USD']")
        if usd is not None:
            return float(usd.find('ForexSelling').text.replace(",", "."))
        else:
            print("USD kuru bulunamadı.")
            return 33.0
    except Exception as e:
        print(f"Kur çekilemedi, hata: {e}")
        return 33.0

# Test:
if __name__ == "__main__":
    print("Güncel USD/TRY kuru:", get_usd_try_exchange_rate())

async def create_invoice(token, customer_id, user, plan_name, plan_price, subscription_period, country):
    """
    Verilen bilgilere göre Paraşüt'te bir satış faturası oluşturur.
    Hem abonelikleri hem de tek seferlik ek paketleri destekler.
    """
    url = f"https://api.parasut.com/v4/{PARASUT_COMPANY_ID}/sales_invoices"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    # Plan adını anahtar olarak kullanmak için sadeleştirme
    plan_mapping = {
        "Plus Plan": "Plus",
        "Pro Plan": "Pro",
        "Advanced Plan": "Advanced"
    }
    
    # Bayrakları ve anahtarları hazırla
    is_export = country.lower().strip() not in ["turkey", "türkiye", "tr"]
    period_lower = subscription_period.lower()
    item_id = "" # Boş bir item_id ile başla

    # ≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋
    # 1. ADIM: Doğru Ürün ID'sini Bulma
    # ≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋≋
    if period_lower in ["monthly", "yearly"]:
        # --- AYLIK/YILLIK ABONELİK DURUMU ---
        item_key = period_lower + ("_export" if is_export else "")
        mapped_plan_name = plan_mapping.get(plan_name, plan_name)

        subscription_ids = {
            "monthly":        {"Plus": "1047516139", "Pro": "1047516143", "Advanced": "1047516157"},
            "yearly":         {"Plus": "1047516140", "Pro": "1047516145", "Advanced": "1047516158"},
            "monthly_export": {"Plus": "1047516141", "Pro": "1047516146", "Advanced": "1047516159"},
            "yearly_export":  {"Plus": "1047516142", "Pro": "1047516155", "Advanced": "1047516160"}
        }
        item_id = subscription_ids.get(item_key, {}).get(mapped_plan_name, "")
    
    elif period_lower == "one-time":
        # --- EK PAKET (TEK SEFERLİK) DURUMU ---
        try:
            # Plan adından kredi miktarını al (örn: "EK 1000 Token" -> 1000)
            credits = int(plan_name.split(" ")[1])
        except (ValueError, IndexError):
            raise ValueError(f"Ek paket plan adı formatı geçersiz: '{plan_name}'")
        
        # Türkiye için ek paket ID'leri
        extra_package_ids_tr = {
            1000:  "1047540846",
            3000:  "1047540848",
            8000:  "1047540851",
            20000: "1047540853",
            50000: "1047540856"
        }
        # Yurt dışı için ek paket ID'leri
        extra_package_ids_export = {
            1000:  "1047540847",
            3000:  "1047540850",
            8000:  "1047540852",
            20000: "1047540855",
            50000: "1047540858"
        }
        
        if is_export:
            item_id = extra_package_ids_export.get(credits, "")
        else:
            item_id = extra_package_ids_tr.get(credits, "")

    # Eğer hiçbir koşula uyan ID bulunamadıysa hata ver
    if not item_id:
        raise ValueError(f"Paraşüt Ürün ID'si bulunamadı. Plan: {plan_name}, Periyot: {subscription_period}, Export: {is_export}")

    print(f"✅ Fatura için kullanılacak Ürün ID'si bulundu: {item_id}")

    e_invoice_type = "basic"
    if country.lower() not in ["turkey", "türkiye"]:
        e_invoice_type = "export"  # ihracat faturası
    if is_export:
        # İhracat faturası ise KDV %0'dır.
        print("🌍 İhracat faturası oluşturuluyor, KDV oranı %0 olarak ayarlandı.")
        kdv_oran = 0
        kdv_haric_fiyat = round(float(plan_price), 2)
    else:
        # Yurt içi fatura ise KDV %20'dir.
        print("🇹🇷 Yurt içi fatura oluşturuluyor, KDV oranı %20 olarak ayarlandı.")
        kdv_oran = 20
        kdv_haric_fiyat = round(float(plan_price) / (1 + kdv_oran / 100), 2)
    exchange_rate = get_usd_try_exchange_rate()

    data = {
        "data": {
            "type": "sales_invoices",
            "attributes": {
                "issue_date": timezone.now().strftime('%Y-%m-%d'),
                "description": "LLMWizard Abonelik Hizmeti",
                "currency": "USD",
                "exchange_rate": exchange_rate,
                "item_type": "invoice",
                "e_invoice": True,
                "e_invoice_type": e_invoice_type
            },
            "relationships": {
                "contact": {
                    "data": {"id": customer_id, "type": "contacts"}
                },
                "details": {
                    "data": [{
                        "type": "sales_invoice_details",
                        "attributes": {
                            "quantity": 1,
                            "unit_price": kdv_haric_fiyat,
                            "vat_rate": kdv_oran
                        },
                        "relationships": {
                            "product": {
                                "data": {"id": item_id, "type": "products"}
                            }
                        }
                    }]
                }
            }
        }
    }

    async with httpx.AsyncClient() as client:
        r = await client.post(url, headers=headers, json=data, timeout=60)
    if r.status_code == 201:
        return r.json()["data"]["id"]
    raise Exception(f"Fatura oluşturulamadı: {r.text}")

# ────────────── E-ARŞİV OLUŞTUR ──────────────
async def create_e_archive(token, invoice_id):
    url = f"https://api.parasut.com/v4/{PARASUT_COMPANY_ID}/e_archives"
    data = {
        "data": {
            "type": "e_archives",
            "relationships": {
                "sales_invoice": {
                    "data": {"id": invoice_id, "type": "sales_invoices"}
                }
            }
        }
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient() as client:
        r = await client.post(url, headers=headers, json=data)
    if r.status_code in (201, 202):
        return r.json()["data"]["id"]
    raise Exception(f"e-Arşiv oluşturulamadı: {r.text}")

# ────────────── JOB TAKİP ──────────────
async def wait_for_job(token, job_id, retries=5, delay=3):
    url = f"https://api.parasut.com/v4/{PARASUT_COMPANY_ID}/trackable_jobs/{job_id}"
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient() as client:
        for _ in range(retries):
            r = await client.get(url, headers=headers)
            status = r.json()["data"]["attributes"]["status"]
            if status in ["finished", "done"]:
                return
            elif status == "failed":
                raise Exception("e-Arşiv job failed")
            await asyncio.sleep(delay)
    raise Exception("e-Arşiv job timeout")

# ────────────── E-ARŞİV ID BUL ──────────────
async def get_e_archive_id(token, invoice_id):
    url = f"https://api.parasut.com/v4/{PARASUT_COMPANY_ID}/sales_invoices/{invoice_id}?include=active_e_document"
    headers = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient() as client:
        r = await client.get(url, headers=headers)
    inc = r.json().get("included", [])
    for e in inc:
        if e["type"] == "e_archives":
            return e["id"]
    raise Exception("e_Archive not found")

# ────────────── PDF İNDİR ──────────────
async def download_e_archive_pdf(
    token: str,
    e_id: str,
    retries: int = 30,
    delay: int = 5
) -> bytes:
    """
    e-Arşiv PDF’si hazır olana kadar sorgular ve bayt dizisi olarak döndürür.
    Hiçbir dosya oluşturmaz.
    """
    api_pdf  = f"https://api.parasut.com/v4/695376/e_archives/{e_id}/pdf"
    headers  = {"Authorization": f"Bearer {token}"}

    async with httpx.AsyncClient(timeout=60) as client:
        for i in range(1, retries + 1):
            r = await client.get(api_pdf, headers=headers)
            if r.status_code == 200:
                pdf_url = r.json()["data"]["attributes"]["url"]
                pdf_r   = await client.get(pdf_url)

                if pdf_r.status_code == 200 and pdf_r.content.startswith(b"%PDF"):
                    logging.info(f"📥 PDF hazır ({len(pdf_r.content)//1024} KB)")
                    return pdf_r.content

            logging.info(f"⌛ PDF hazır değil… {delay}s ({i}/{retries})")
            await asyncio.sleep(delay)

    raise RuntimeError("PDF timeout")