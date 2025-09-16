import os
from celery import Celery

# Django ayarlarını yükle
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'llmwizard_backend.settings')

# Celery uygulamasını oluştur
app = Celery('llmwizard_backend')

# Django ayarlarını CELERY_ önekiyle yükle
app.config_from_object('django.conf:settings', namespace='CELERY')

# INSTALLED_APPS içinde yer alan uygulamalardaki "tasks.py" dosyalarını otomatik keşfet
app.autodiscover_tasks()

# İsteğe bağlı: Basit bir debug görevi ekleyebilirsiniz
@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')
