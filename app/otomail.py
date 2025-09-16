import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

msg = MIMEMultipart('alternative')
msg['Subject'] = "Hesap Bilgileriniz | LLMWizard / EvolveChat"
msg['From'] = "noreply.llmwizard@llmwizard.com"
msg['To'] = "sezgin.paydas@ibb.gov.tr"

html_content = """
<html>
  <body style="font-family: Arial, sans-serif; background: #f5f7fa; padding: 30px;">
    <div style="max-width: 480px; margin: auto; background: #fff; border-radius: 12px; box-shadow: 0 2px 12px #0001; padding: 32px;">
      <h2 style="color: #1a237e; border-bottom: 2px solid #ff9800; padding-bottom: 8px;">Hesap Bilgileriniz</h2>
      <p>Merhaba,</p>
      <p>
        LLMWizard platformuna erişiminiz için gerekli hesap bilgileriniz aşağıda sunulmuştur:
      </p>
      <table style="width: 100%; margin: 20px 0; border-collapse: collapse;">
        <tr>
          <td style="font-weight: bold; padding: 8px 0; width: 40%;">Kullanıcı Adı (E-posta):</td>
          <td style="color: #1565c0; padding: 8px 0;">ibb.admin@ibb.com</td>
        </tr>
        <tr>
          <td style="font-weight: bold; padding: 8px 0;">Şifre:</td>
          <td style="color: #1565c0; padding: 8px 0;">İbb2605</td>
        </tr>
      </table>
      <p>
        Yönetici paneline <a href="https://llmwizard.com/tr/admin-panel" target="_blank" style="color:#ff9800; text-decoration:underline; font-weight:bold;">buradan</a> erişerek, sisteminizi yönetmeye başlayabilirsiniz.
      </p>
      <p>
        Lütfen güvenliğiniz için ilk girişinizden sonra şifrenizi değiştiriniz.<br>
        <span style="font-size: 13px; color: #888;">Bu mesaj otomatik olarak oluşturulmuştur, yanıtlamayınız.</span>
      </p>
      <hr style="border: none; border-top: 1px solid #eee; margin: 24px 0;">
      <div style="font-size: 13px; color: #888; text-align: center;">
        © 2025 LLMWizard<br>
        <a href="https://llmwizard.com" style="color: #ff9800; text-decoration: none;">llmwizard.com</a>
      </div>
    </div>
  </body>
</html>
"""
# YUKARIDAKİ HTML'i buraya aynen kopyalayın

msg.attach(MIMEText(html_content, 'html'))

server = smtplib.SMTP('smtp.office365.com', 587)
server.starttls()
server.login('noreply.llmwizard@llmwizard.com', 'n0r3p1y&1455gHzcB')
server.sendmail("noreply.llmwizard@llmwizard.com", "sezgin.paydas@ibb.gov.tr", msg.as_string())
server.quit()