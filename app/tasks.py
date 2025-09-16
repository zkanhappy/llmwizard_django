from celery import Celery
from celery.schedules import crontab
from datetime import datetime
import psycopg2
from pymongo import MongoClient

# PostgreSQL Bağlantı Bilgileri
DB_NAME = "evolvechat"
DB_USER = "evolve"
DB_PASSWORD = "Evolve7643*"
DB_HOST = "localhost"
DB_PORT = "5433"

# MongoDB Bağlantı Bilgileri
MONGO_URI = "mongodb+srv://admin:vKwjY3cmpt4ByDqw@cluster0.prt9r9d.mongodb.net/"
DB_NAME_MONGO = "evolve"
COLLECTION_NAME = "ChatHistory"

# Celery Konfigürasyonu
""" celery_app = Celery(
    "tasks",
    broker="redis://localhost:6379/0",  # Redis broker
    backend="redis://localhost:6379/0"  # Redis backend (opsiyonel)
) """
from celery import Celery
from django.conf import settings

celery_app = Celery("tasks")
celery_app.config_from_object(settings, namespace="CELERY")
# Zamanlanmış görevlerin listesi
celery_app.conf.beat_schedule = {
    "daily_credit_reset": {
        "task": "tasks.daily_credit_reset",
        "schedule": crontab(hour=1, minute=0),  # Her gün saat 14:00'te çalışacak
    },
    "delete_empty_chats": {
        "task": "tasks.delete_empty_chats",
        "schedule": crontab(hour=23, minute=0),  # Her gün saat 02:00'de çalışacak
    },
        "reset_chatbot_account_quotas": {
        "task": "tasks.reset_monthly_quotas",  # 👈 update with correct path
        "schedule": crontab(hour=1, minute=0),  # Every day at 01:00 AM UTC
    },
}

from celery import Celery
import os

# Django'nun settings modülünü tanımla
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "llmwizard_backend.settings")

celery_app = Celery("llmwizard_backend")

# Django'nun settings.py dosyasından Celery ayarlarını yükle
celery_app.config_from_object("django.conf:settings", namespace="CELERY")

# Celery'nin otomatik olarak Django app'lerini keşfetmesini sağla
celery_app.autodiscover_tasks()

celery_app.conf.timezone = "UTC"  # Zaman dilimini ayarla


# Kullanıcı kredilerini güncelleyen fonksiyon
def update_user_credits():
    try:
        conn = psycopg2.connect(
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            host=DB_HOST,
            port=DB_PORT
        )
        cursor = conn.cursor()

        today = datetime.today().date()

        cursor.execute("""
            SELECT id, subscription_plan, credits, video_credits, image_credits, extra_package_end_date
            FROM public."Users"
            WHERE credit_reset_date::DATE = %s
        """, (today,))
        users = cursor.fetchall()
        print(f"🔍 Found {len(users)} users with credit_reset_date = {today}")

        for user_id, plan_name, old_credits, old_video, old_image, extra_end_date in users:
            # Plan bilgileri
            cursor.execute("""
                SELECT monthly_credits, video_credits, image_credits 
                FROM subscription_plans 
                WHERE plan_name = %s
            """, (plan_name,))
            plan_result = cursor.fetchone()

            if plan_result:
                new_credits, new_video_credits, new_image_credits = plan_result

                if extra_end_date:
                    if extra_end_date >= today:
                        # Ek paket hâlâ aktifse -> krediye ekle
                        updated_credits = (old_credits or 0) + new_credits
                        updated_video = (old_video or 0) + new_video_credits
                        updated_image = (old_image or 0) + new_image_credits
                        print(f"➕ User {user_id} has active extra package — adding to existing credits")
                    else:
                        # Ek paket süresi dolmuş -> sıfırla + paketi iptal et
                        updated_credits = new_credits
                        updated_video = new_video_credits
                        updated_image = new_image_credits
                        print(f"❌ User {user_id} extra package expired — resetting credits")

                        # Paketi sıfırla
                        cursor.execute("""
                            UPDATE public."Users"
                            SET extra_package_end_date = NULL
                            WHERE id = %s
                        """, (user_id,))
                else:
                    # Zaten ek paketi yoktu -> sıfırla
                    updated_credits = new_credits
                    updated_video = new_video_credits
                    updated_image = new_image_credits
                    print(f"🔄 User {user_id} has no extra package — resetting credits")

                # Kredileri güncelle
                cursor.execute("""
                    UPDATE public."Users"
                    SET credits = %s,
                        video_credits = %s,
                        image_credits = %s
                    WHERE id = %s
                """, (updated_credits, updated_video, updated_image, user_id))

                print(f"✅ User {user_id} credits updated: credits={updated_credits}, video_credits={updated_video}, image_credits={updated_image}")

        conn.commit()
        cursor.close()
        conn.close()

    except Exception as e:
        print("❌ Error updating credits:", str(e))


# MongoDB'deki boş sohbetleri silme fonksiyonu
def delete_empty_chats_from_mongo():
    try:
        print("🗑️ Başlatıldı: Boş sohbetleri siliyoruz...")

        # MongoDB'ye bağlan
        client = MongoClient(MONGO_URI)
        db = client[DB_NAME_MONGO]
        collection = db[COLLECTION_NAME]

        # messages dizisi boş olan tüm chatleri sil
        delete_result = collection.delete_many({"messages": {"$size": 0}})

        print(f"✅ {delete_result.deleted_count} boş sohbet silindi.")

    except Exception as e:
        print(f"❌ Hata: {str(e)}")

    finally:
        client.close()


# Celery Görevi: Boş Mesajları Olan Sohbetleri Sil
@celery_app.task
def delete_empty_chats():
    print("🗑️ Running delete_empty_chats task...")
    delete_empty_chats_from_mongo()


from celery import shared_task
from django.core.mail import send_mail
from django.template.loader import render_to_string

@shared_task
def send_welcome_email(email, first_name):
    """
    Kullanıcıya hoş geldin maili gönderir ve tanıtım mailleri için görevleri planlar.
    """
    html_content = render_to_string('mail/llmwizard-welcome.html', {
        'name': first_name
    })
    
    try:
        send_mail(
            subject='Welcome!',
            message='',
            from_email='noreply.llmwizard@llmwizard.com',
            recipient_list=[email],
            html_message=html_content,
            fail_silently=False,
        )
        # Hoş geldin maili başarıyla gönderildiyse,
        # 1 gün sonra uygulamayı tanıtan ilk maili planla (86400 saniye = 1 gün)
        send_introduction_email.apply_async(args=[email, first_name], countdown=86400)
        # 2 gün sonra ikinci tanıtım mailini planla (86400*2 saniye = 2 gün)
        send_second_introduction_email.apply_async(args=[email, first_name], countdown=86400*2)
    except Exception as e:
        print(f"Mail gönderme hatası: {str(e)}")
        return False
    return True

@shared_task
def send_introduction_email(email, first_name):
    """
    Uygulamayı tanıtan ilk tanıtım mailini gönderir (1 gün sonra).
    """
    html_content = render_to_string('mail/llmwizard-freevspro.html', {
        'name': first_name
    })
    
    try:
        send_mail(
            subject='Discover Our Application!',
            message='',
            from_email='noreply.llmwizard@llmwizard.com',
            recipient_list=[email],
            html_message=html_content,
            fail_silently=False,
        )
    except Exception as e:
        print(f"Tanıtım maili gönderme hatası: {str(e)}")
        return False
    return True

@shared_task
def send_second_introduction_email(email, first_name):
    """
    İkinci tanıtım mailini gönderir (2 gün sonra).
    """
    html_content = render_to_string('mail/llmwizard-features.html', {
        'name': first_name
    })
    
    try:
        send_mail(
            subject='More About Our Application!',
            message='',
            from_email='noreply.llmwizard@llmwizard.com',
            recipient_list=[email],
            html_message=html_content,
            fail_silently=False,
        )
    except Exception as e:
        print(f"İkinci tanıtım maili gönderme hatası: {str(e)}")
        return False
    return True


@shared_task
def reset_monthly_quotas():
    message_defaults = {
        "starter": 1000,
        "plus": 5000,
        "scale": 30000
    }

    accounts = ChatbotAccountType.objects.all()

    for account in accounts:
        if not account.refresh_date or now() >= account.refresh_date:
            default_messages = message_defaults.get(account.name)
            if default_messages is not None:
                account.max_messages_per_month = default_messages
                account.refresh_date = now() + timedelta(days=30)
                account.save(update_fields=["max_messages_per_month", "refresh_date"])