import requests
import smtplib
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from sqlalchemy import create_engine, Column, String, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# Email ayarları
EMAIL_HOST = 'smtp.office365.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'noreply.llmwizard@llmwizard.com'
EMAIL_HOST_PASSWORD = 'n0r3p1y&1455gHzcB'

# PostgreSQL veritabanı ayarları
DATABASE_URL = "postgresql://evolve:Evolve7643*@localhost:5433/evolvechat"

# SQLAlchemy ayarları
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Users tablosu için model
class User(Base):
    __tablename__ = "Users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)

# HTML içeriğini URL'den çekme fonksiyonu
def fetch_html_content(url: str) -> str:
    try:
        response = requests.get(url)
        response.raise_for_status()  # Hata durumunda exception fırlatır
        return response.text
    except Exception as e:
        print(f"HTML içeriği çekilirken hata oluştu: {e}")
        return ""

# E-posta gönderim fonksiyonu (HTML formatında)
def send_email(to_address: str, subject: str, html_content: str):
    msg = MIMEMultipart()
    msg['From'] = EMAIL_HOST_USER
    msg['To'] = to_address
    msg['Subject'] = subject

    # HTML içerikli mesaj
    msg.attach(MIMEText(html_content, 'html'))
    
    try:
        server = smtplib.SMTP(EMAIL_HOST, EMAIL_PORT)
        server.starttls()
        server.login(EMAIL_HOST_USER, EMAIL_HOST_PASSWORD)
        server.send_message(msg)
        print(f"E-posta {to_address} adresine gönderildi.")
    except Exception as e:
        print(f"E-posta gönderilirken hata ({to_address}): {e}")
    finally:
        server.quit()

def main():
    # HTML içeriğini çekiyoruz
    mail_url = "https://llmwizard.com/mails/detail-mail_3.html"
    html_content = fetch_html_content(mail_url)
    if not html_content:
        print("Mail içeriği çekilemedi.")
        return
    
    subject = "Discover LLMWizard"
    
    db = SessionLocal()
    try:
        # Users tablosundan tüm email adreslerini çekiyoruz
        users = db.query(User).all()
        
        batch_size = 100
        total_users = len(users)
        
        for i in range(0, total_users, batch_size):
            batch_users = users[i:i+batch_size]
            for user in batch_users:
                send_email(user.email, subject, html_content)
            print(f"{len(batch_users)} kişiye e-posta gönderildi. Kalan: {total_users - (i + len(batch_users))} üye.")
            # Eğer gönderilecek daha kullanıcı varsa 70 dakika bekle
            if i + batch_size < total_users:
                print("70 dakika bekleniyor...")
                time.sleep(70 * 60)  # 70 dakika = 70 * 60 saniye
                
        print("Tüm üyelere e-posta gönderimi tamamlandı.")
    finally:
        db.close() 

if __name__ == '__main__':
    main()