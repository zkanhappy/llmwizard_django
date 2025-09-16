from django.http import JsonResponse , HttpResponseRedirect
from django.views.decorators.csrf import csrf_exempt
import json
import jwt
from datetime import datetime, timedelta
from django.core.mail import send_mail
from django.conf import settings
from .models import Users,llmlist,Report  ,ActiveLLM,Projects, Imagelist,Videolist ,ImagePrompts, ActiveImage , Assistants , Templates , MergedTemplates , SubscriberInfo , SubscriptionPlan , Blogs , Queries, Feedback , ActiveVideo , ActiveVoice , Voicelist
from .tasks import send_welcome_email
import pymongo
import bcrypt
import decimal
import uuid
import random
import string
from django.utils import timezone
from django.template.loader import render_to_string
from dateutil.relativedelta import relativedelta
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
from bson import ObjectId
from django.db.models import Q
import logging

logging.basicConfig(
    filename="/home/evolve/llmwizard/backend/llmwizard_backend/app/application.log",      # Loglar bu dosyaya yazılır
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

client = pymongo.MongoClient("mongodb://Evolve:Evolve7643*@9.169.249.136:27017/?authSource=admin")
database = client["evolve"]
collection_history = database["ChatHistory"]
image_history = database["ImageChatHistory"]
video_history = database["VideoHistory"]
agent = database["Agents"]
user_agents = database["UserAgents"]
special_agents = database["SpecialAgents"]

@csrf_exempt
def check_plan(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            email = data.get('email')
            if not email:
                return JsonResponse({'error': 'Email required'}, status=400)

            user = Users.objects.filter(email=email).first()
            if not user:
                return JsonResponse({'error': 'User not found'}, status=404)

            return JsonResponse({
                'id': user.id,
                'email': user.email,
                'subscription_plan': user.subscription_plan
            })
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    else:
        return JsonResponse({'error': 'Invalid request method'}, status=405)
    
@csrf_exempt
def verify_token(request):
    if request.method != "POST":
        return JsonResponse({'error': 'method_not_allowed'}, status=405)

    try:
        data = json.loads(request.body)
        token = data['token']
        user_id = int(data['user'])

        print("Gelen token:", token)
        print("Kullanıcı ID:", user_id)

        # ID'ye göre kullanıcıyı bul
        user = Users.objects.filter(id=user_id).first()
        if not user:
            return JsonResponse({'error': 'user_not_found'}, status=404)

        # Veritabanındaki jwt_token ile karşılaştır
        if user.jwt_token != token:
            return JsonResponse({'error': 'token_mismatch'}, status=401)

        # Token doğruysa başarıyla dön
        return JsonResponse({'status': 'ok', 'user': {
            'id': user.id,
       
        }})

    except Exception as e:
        print("Genel hata:", str(e))
        return JsonResponse({'error': str(e)}, status=400)


@csrf_exempt
def login_with_token(request):
    if request.method == "POST":
        try:
            # Decode incoming JSON data
            data = json.loads(request.body)
            email = data.get('email')
            password = data.get('password')
            logger.info(f"Login attempt for email: {email}")

            # Verify user by email
            user = Users.objects.filter(email=email).first()
            if not user:
                logger.warning(f"Login failed: User not found. Email: {email}")
                return JsonResponse({
                    'error': 'user_not_found',
                    'message': 'User not found'
                }, status=401)
            if not bcrypt.checkpw(password.encode('utf-8'), user.password.encode('utf-8')):
                logger.warning(f"Login failed: Invalid password. Email: {email}")
                return JsonResponse({
                    'error': 'invalid_password',
                    'message': 'Invalid password'
                }, status=401)
            
            # Create token
            if not user.is_active:
                logger.warning(f"Login failed: Account not verified. Email: {email}")
                return JsonResponse({
                    'error': 'Account not verified',
                    'is_active': False,
                    'email': user.email
                }, status=401)

            payload = {
                'id': user.id,
                'email': user.email,
                'exp': datetime.utcnow() + timedelta(hours=1)
            }
            token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')                
            if isinstance(token, bytes):
                token = token.decode('utf-8')
            logger.info(f"JWT token created for user_id: {user.id}")
            user.jwt_token = token
            user.save()
            logger.info(f"User login successful and token saved. UserID: {user.id}, Email: {user.email}")

            # Return user info and token
            return JsonResponse({
                'access': user.jwt_token,
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    "role": user.role,
                    "subscription_status": user.subscription_status,
                    'subscription_plan': user.subscription_plan
                }
            })

        except json.JSONDecodeError as e:
            logger.error(f"Login failed: Invalid JSON format. Error: {str(e)}")
            return JsonResponse({'error': 'Invalid JSON format'}, status=400)
        except Exception as e:
            logger.error(f"Login failed: Unhandled exception. Error: {str(e)}")
            return JsonResponse({'error': 'Internal server error'}, status=500)
    else:
        logger.warning(f"LoginWithToken called with invalid method: {request.method}")
        return JsonResponse({'error': 'Invalid request method'}, status=405)
    
@csrf_exempt
def logout(request, user_id):
    logger.info(f"Logout endpoint hit. Method: {request.method}, UserID: {user_id}, IP: {request.META.get('REMOTE_ADDR')}")
    if request.method == "POST":
        token_check = check_access_token(request, user_id)
        if token_check:
            return token_check  # Token hatalı ise burada yanıt döner

        try:
            token = request.headers.get("Authorization").split(" ")[1]
            user = Users.objects.filter(id=user_id, jwt_token=token).first()
            if user:
                user.jwt_token = ""
                user.save()
                logger.info(f"User logged out successfully. UserID: {user.id}, Email: {user.email}")
                return JsonResponse({"success": True, "message": "Çıkış başarılı"})
            else:
                logger.warning(f"Logout - Kullanıcı bulunamadı! UserID: {user_id}")
                return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)
        except Exception as e:
            logger.error(f"Logout işleminde hata: {str(e)}")
            return JsonResponse({"success": False, "message": "Çıkış işlemi sırasında hata oluştu"}, status=500)
    else:
        logger.warning(f"Logout endpoint'e yanlış method ile erişildi: {request.method}")
        return JsonResponse({'error': 'Invalid request method.'}, status=405)

@csrf_exempt  
def change_password(request):
    if request.method == "POST":
        try:
            # Decode incoming JSON data
            data = json.loads(request.body)
            Userid = data.get('userId')
            password = data.get('currentPassword')
            newPassword = data.get('newPassword')

            # Verify user by email
            user = Users.objects.filter(id=Userid).first()
            if not user:
                return JsonResponse({
                    'error': 'user_not_found',
                    'message': 'User not found'
                }, status=401)
            if not bcrypt.checkpw(password.encode('utf-8'), user.password.encode('utf-8')):
                return JsonResponse({
                    'error': 'invalid_password',
                    'message': 'Invalid password'
                }, status=401)

            hashed_password = bcrypt.hashpw(newPassword.encode('utf-8'), bcrypt.gensalt())
            user.password = hashed_password.decode('utf-8')
            user.password_last_updated =timezone.now()  # Şu anki zamanı atıyoruz
            user.save()  
            # Return user info and token
            return JsonResponse({"success":True })

      
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON format'}, status=400)
    else:
        return JsonResponse({'error': 'Invalid request method'}, status=405)




@csrf_exempt
def user_problem(request):
    if request.method != "POST":
        return JsonResponse({'error': 'Invalid request method'}, status=405)

    try:
        print("POST isteği başladı.")
        
        user_id = request.POST.get('user_id')
        title = request.POST.get('title')
        description = request.POST.get('description')
        severity = request.POST.get('severity')
        category = request.POST.get('category')

        print(f"user_id: {user_id}, title: {title}, severity: {severity}, category: {category}")

        if not user_id:
            print("Hata: user_id eksik.")
            return JsonResponse({'error': 'user_id missing'}, status=400)

        user = None
        try:
            user = Users.objects.filter(id=user_id).first()
        except Exception as e:
            print(f"Kullanıcı sorgusu hatası: {e}")
            return JsonResponse({'error': 'user lookup failed'}, status=500)

        if not user:
            print("Hata: Kullanıcı bulunamadı.")
            return JsonResponse({'error': 'user_not_found'}, status=401)

        files = request.FILES.getlist('files')
        print(f"Gelen dosya sayısı: {len(files) if files else 0}")

        image_urls = []

        if files:
            for file in files:
                try:
                    file_ext = file.name.split('.')[-1].lower()
                    print(f"Dosya: {file.name} - Uzantı: {file_ext}")

                    if file_ext not in ["jpg", "jpeg", "png", "gif", "bmp"]:
                        print(f"Dosya atlandı: {file.name} (desteklenmeyen format)")
                        continue

                    image_data = file.read()
                    blob_name = f"{user_id}/{uuid.uuid4().hex}_{file.name}"
                    
                    try:
                        blob_url = upload_to_azure_blob(image_data, blob_name)
                        print(f"Azure yükleme başarılı: {blob_url}")
                    except Exception as e:
                        print(f"Azure yükleme hatası ({file.name}): {e}")
                        continue

                    image_urls.append(blob_url)

                except Exception as e:
                    print(f"Dosya işleme hatası ({file.name}): {e}")
                    continue

        try:
            report = Report.objects.create(
                user_id=user_id,
                title=title,
                description=description,
                severity=severity,
                category=category,
                image_url=image_urls
            )
            print(f"Report kaydedildi. ID: {report.id}")
        except Exception as e:
            print(f"Report kaydetme hatası: {e}")
            return JsonResponse({'error': 'report save failed', 'detail': str(e)}, status=500)

        return JsonResponse({
            "success": True,
            "report_id": report.id
        })

    except Exception as e:
        print(f"Genel hata yakalandı: {e}")
        return JsonResponse({'error': 'Server error', 'detail': str(e)}, status=500)

@csrf_exempt
def google_auth(request):
    if request.method == "POST":
        try:
            # Decode incoming JSON data
            data = json.loads(request.body)
          
            email = data.get('email')
            name = data.get('name')

            if not all([ email, name]):
                return JsonResponse({
                    'error': 'missing_fields',
                    'message': 'Required fields are missing'
                }, status=400)

            # Check if user exists with this email
            user = Users.objects.filter(email=email).first()

            if user is None:
                random_password = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
                hashed_password = bcrypt.hashpw(random_password.encode('utf-8'), bcrypt.gensalt())
                try:
                    free_plan = SubscriptionPlan.objects.get(plan_name="Free Plan")
                except SubscriptionPlan.DoesNotExist:
                    return JsonResponse({'error': 'Free Plan bulunamadı', 'success': False}, status=500)
                subscription_start_date = timezone.now()
                credit_reset_date = subscription_start_date + relativedelta(months=1)
                
                user = Users.objects.create(
                    first_name=name,  # Use name from Google
                    email=email,
                    password=hashed_password.decode('utf-8'),
                    is_active=True,
                    activation_token=None,
                    role='user',
                    subscription_plan=free_plan.plan_name,
                    subscription_start_date=subscription_start_date,
                    subscription_end_date=None,
                    subscription_status='none_sub',
                    credit_reset_date=credit_reset_date,
                    credits=free_plan.monthly_credits,
                    subscription_type=free_plan.billing_period,
                    subscription_period=free_plan.billing_period,
                )
                payload = {
                'id': user.id,
                'email': user.email,
                'exp': datetime.utcnow() + timedelta(hours=1)
                }
                token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
                if isinstance(token, bytes):
                    token = token.decode('utf-8')
                
                
                new_docs = [
                    {"user_id": str(user.id), "agent": "67af4f45770a045167749ffd"},
                    {"user_id": str(user.id), "agent": "67af4f5d770a04516774a003"},
                    {"user_id": str(user.id), "agent": "67af4f5d770a04516774a004"},
                    {"user_id": str(user.id), "agent": "67af4f74770a04516774a013"}
                ]

                # MongoDB'deki user_agents koleksiyonuna birden fazla dokümanı ekliyoruz
                result = user_agents.insert_many(new_docs)
                user.jwt_token = token
                user.save()
                send_welcome_email.apply_async(args=(email, user.first_name))

            # Return user info and token
                return JsonResponse({
                    'access': user.jwt_token,
                    'user': {
                        'id': user.id,
                        'email': user.email,
                        'first_name': user.first_name,
                        "role": user.role,
                        "subscription_status": user.subscription_status
                    }
                })
                
            # Create token
            payload = {
                'id': user.id,
                'email': user.email,
                'exp': datetime.utcnow() + timedelta(hours=1)
            }
            token = jwt.encode(payload, settings.SECRET_KEY, algorithm='HS256')
            if isinstance(token, bytes):
                token = token.decode('utf-8')
                
            user.jwt_token = token
            user.save()

            # Return user info and token
            return JsonResponse({
                'access': user.jwt_token,
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    "role": user.role,
                    "subscription_status": user.subscription_status
                }
            })

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON format'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    else:
        return JsonResponse({'error': 'Invalid request method'}, status=405)

def generate_verification_code():
    # 6 haneli rastgele kod oluştur
    return ''.join(random.choices(string.digits, k=6))

def send_verification_email(email, verification_code):
    subject = 'Email Verification Code'
    message = f'Your verification code to confirm your account is: {verification_code}'
    from_email = 'noreply.llmwizard@llmwizard.com'  # Defined in settings.py
    recipient_list = [email]
    
    send_mail(
        subject,
        message,
        from_email,
        recipient_list,
        fail_silently=False,
    )




@csrf_exempt
def register(request):
    if request.method == "POST":
        try:
            # Gelen JSON verisini decode et
            data = json.loads(request.body)
            first_name = data.get('first_name')
            email = data.get('email')
            password = data.get('password')
            is_mobile = data.get('isMobile', False)  # <-- Mobil kayıt isteğini yakalıyoruz

            # Gerekli alanların kontrolü
            if not all([first_name, email, password]):
                return JsonResponse({'error': 'Tüm alanlar zorunludur', 'success': False}, status=400)

            # Email kontrolü
            if Users.objects.filter(email=email).exists():
                return JsonResponse({'error': 'Bu email zaten kayıtlı', 'success': False, "exist": True}, status=400)

            # Şifre hash'leme
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

            # Doğrulama kodu oluştur
            activation_token = generate_verification_code()

            # "Free Plan" subscription planını veritabanından çek
            try:
                free_plan = SubscriptionPlan.objects.get(plan_name="Free Plan")
            except SubscriptionPlan.DoesNotExist:
                return JsonResponse({'error': 'Free Plan bulunamadı', 'success': False}, status=500)

            # Abonelik başlangıç tarihi ve kredi sıfırlama tarihini ayarla (1 ay sonra)
            subscription_start_date = timezone.now()
            credit_reset_date = subscription_start_date + relativedelta(months=1)

            # Eğer mobil kayıtsa krediyi 100 olarak set et, değilse Free Plan'ın kredisi ile devam et
            credits_to_assign = 100 if is_mobile else free_plan.monthly_credits

            # Yeni kullanıcı oluştur
            user = Users.objects.create(
                first_name=first_name,
                email=email,
                password=hashed_password.decode('utf-8'),
                is_active=False,
                activation_token=activation_token,
                role='user',
                subscription_plan=free_plan.plan_name,
                subscription_start_date=subscription_start_date,
                subscription_end_date=None,
                subscription_status='none_sub',
                credit_reset_date=credit_reset_date,
                credits=credits_to_assign,  # <-- Burada krediyi dinamik atıyoruz
                subscription_type=free_plan.billing_period,
                subscription_period=free_plan.billing_period,
            )

            # Doğrulama e-postası gönderimi
            try:
                send_verification_email(email, activation_token)
            except Exception:
                user.delete()
                return JsonResponse({'error': 'Email gönderilemedi', 'success': False}, status=500)

            return JsonResponse({
                'message': 'Kayıt başarılı. Lütfen e-posta adresinizi kontrol ediniz.',
                'email': email,
                'success': True
            }, status=201)

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Geçersiz veri formatı', 'success': False}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e), 'success': False}, status=500)
    else:
        return JsonResponse({'error': 'Geçersiz istek yöntemi', 'success': False}, status=405)

@csrf_exempt
def forgot_password(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            email = data.get("email")
            
            if not email:
                return JsonResponse({"success": False, "message": "Email is required"}, status=400)
            
            try:
                user = Users.objects.get(email=email)
            except Users.DoesNotExist:
                return JsonResponse({"success": False, "message": "User not found"}, status=404)
            
            token = str(uuid.uuid4())
            user.password_reset_token = token
            user.password_reset_token_created_at = timezone.now()  # Şu anki zamanı atıyoruz
            user.save()
            
            site_url = f"{request.scheme}://{request.get_host()}"
            reset_link = f"https://llmwizard.com/forgot-password/{token}"
            subject = "Password Reset Request"
            
            email_content = render_to_string("mail/acc_active_email.html", {
                "user": user,
                "verification_link": reset_link
            })
         
            send_mail(
                subject,
                message='',  # Plain text body (optional, since we're using HTML)
                from_email='noreply.llmwizard@llmwizard.com',
                recipient_list=[email],
                fail_silently=False,
                html_message=email_content,
            )
            
            return JsonResponse({
                "message": "Password reset link has been sent to your email.",
                "success": True
            }, status=200)
        
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid data format", "success": False}, status=400)
        except Exception as e:
            return JsonResponse({"error": str(e), "success": False}, status=500)
    
    return JsonResponse({"error": "Invalid request method", "success": False}, status=405)
@csrf_exempt
def reset_password(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            password = data.get("password")
            token = data.get("token")
            
            if not password or not token:
                return JsonResponse({"error": "Missing password or token"}, status=400)
            
            # Kullanıcıyı token ile bul
            try:
                user = Users.objects.get(password_reset_token=token)
            except Users.DoesNotExist:
                return JsonResponse({"error": "Invalid"}, status=400)
            
            # Token'ın oluşturulma zamanını al ve şu anki zamanla karşılaştır
            token_created_at = user.password_reset_token_created_at
            
            if not token_created_at:
                return JsonResponse({"error": "Timemissing"}, status=400)
            
            if timezone.is_naive(token_created_at):
                token_created_at = timezone.make_aware(token_created_at, timezone.get_current_timezone())

            time_difference = timezone.now() - token_created_at
            if time_difference > timedelta(minutes=15):
                return JsonResponse({"error": "Tokenexpired"}, status=400)
             
            # Şifreyi hash'leyip güncelleme
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

            user.password = hashed_password.decode('utf-8')
            user.password_reset_token = None  # Token'ı sıfırla
            user.password_reset_token_created_at = None  # Token'ın oluşturulma zamanını sıfırla
            user.password_last_updated =timezone.now()  # Şu anki zamanı atıyoruz
            user.save()
            
            return JsonResponse({"message": "Password has been successfully reset","success":True}, status=200)
        
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            password = data.get("password")
            token = data.get("token")
            
            if not password or not token:
                return JsonResponse({"error": "Missing password or token"}, status=400)
            
            # Kullanıcıyı token ile bul
            try:
                user = Users.objects.get(password_reset_token=token)
            except Users.DoesNotExist:
                return JsonResponse({"error": "Invalid token"}, status=400)
            
            token = str(uuid.uuid4())
            user.password_reset_token = token
            user.save()
            
            site_url = request.build_absolute_uri("/").rstrip("/")
            reset_link = f"{site_url}/forgot-password/{token}"
            subject = "Password Reset Request"
            
            email_content = render_to_string("mail/acc_active_email.html", {
                "user": user,
                "verification_link": reset_link
            })
         
            send_mail(
                subject,
                message='',  # Plain text body (optional, since we're using HTML)
                from_email='noreply.llmwizard@llmwizard.com',
                recipient_list=[email],
                fail_silently=False,
                html_message=email_content,
            )
            
            return JsonResponse({
                "message": "Password reset link has been sent to your email.",
                "success": True
            }, status=200)
        
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid data format", "success": False}, status=400)
        except Exception as e:
            return JsonResponse({"error": str(e), "success": False}, status=500)
    
    return JsonResponse({"error": "Invalid request method", "success": False}, status=405)

@csrf_exempt
def verify_email(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            email = data.get('email')
            verification_code = data.get('verificationCode')

            user = Users.objects.filter(email=email).first()

            if not user:
                return JsonResponse({'error': 'Kullanıcı bulunamadı'}, status=404)

            if user.activation_token != verification_code:
                return JsonResponse({'error': 'Geçersiz doğrulama kodu'}, status=400)

            new_docs = [
                {"user_id": str(user.id), "agent": "67af4f45770a045167749ffd"},
                {"user_id": str(user.id), "agent": "67af4f5d770a04516774a003"},
                {"user_id": str(user.id), "agent": "67af4f5d770a04516774a004"},
                {"user_id": str(user.id), "agent": "67af4f74770a04516774a013"}
            ]

            # MongoDB'deki user_agents koleksiyonuna birden fazla dokümanı ekliyoruz
            result = user_agents.insert_many(new_docs)
            # Kullanıcıyı aktifleştir
            user.is_active = True
            user.activation_token = None  # Kodu sil
            user.save()
              # Hoş geldin mailini gönder
            send_welcome_email.apply_async(args=(email, user.first_name))

            return JsonResponse({'message': 'Email başarıyla doğrulandı' ,'success': True})

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Geçersiz JSON formatı', 'success': False}, status=400)
    else:
        return JsonResponse({'error': 'Geçersiz istek methodu', 'success': False}, status=405)


@csrf_exempt
def resend_verification(request):
    if request.method == "POST":
        try:
            # Get email from request body
            data = json.loads(request.body)
            email = data.get('email')

            if not email:
                return JsonResponse({'error': 'Email is required', 'success': False}, status=400)

            # Find user by email
            try:
                user = Users.objects.get(email=email)
            except Users.DoesNotExist:
                return JsonResponse({'error': 'User not found', 'success': False}, status=404)

            # Check if user is already active
            if user.is_active:
                return JsonResponse({'error': 'User is already verified', 'success': False}, status=400)

            # Generate new verification code
            new_activation_token = generate_verification_code()
            
            # Update user's activation token
            user.activation_token = new_activation_token
            user.save()

            # Send new verification email
            try:
                send_verification_email(email, new_activation_token)
                return JsonResponse({
                    'message': 'Verification code has been resent. Please check your email.',
                    'email': email,
                    'success': True
                }, status=200)
            except Exception as e:
                return JsonResponse({
                    'error': 'Failed to send verification email',
                    'success': False
                }, status=500)

        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid format', 'success': False}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e), 'success': False}, status=500)
    else:
        return JsonResponse({'error': 'Invalid request method', 'success': False}, status=405)
    
def hash_password(password):
    # Şifreyi hashle ve döndür
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    return hashed.decode('utf-8')  # Hash'i string'e çeviriyoruz


def check_access_token(request, user_id):
    # Headers'tan Authorization bilgisi alınır
    token = request.headers.get("Authorization")
    print("token",token)
    if not token or not token.startswith("Bearer "):
        return JsonResponse({"success": False, "message": "Unauthorized - Token eksik"}, status=401)

    # Bearer kısmını ayırarak sadece token'i al
    token = token.split(" ")[1]

    # Veritabanında token'in doğruluğunu kontrol et
    try:
        user = Users.objects.filter(id=user_id, jwt_token=token).first()
        print(user)
        if not user:
            return JsonResponse({"success": False, "message": "UnauthorizedToken"}, status=401)
    except Exception as e:
        print(f"Token doğrulama hatası: {e}")
        return JsonResponse({"success": False, "message": "Token doğrulama sırasında bir hata oluştu"}, status=500)

    return None  # Token doğrulaması başarılı
    
@csrf_exempt
def get_llm_model(request):
    if request.method == "POST":
        try:
            # Body'den kullanıcı ID'si alınır
            body = json.loads(request.body)
            user_id = body.get("id")
            print(f"User id bilgisi: {user_id}")  # F-string ile yazdırma
            if not user_id:
                return JsonResponse({"success": False, "message": "ID bilgisi eksik"}, status=400)

            # Access token doğrulaması
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check

            # Kullanıcı kontrolü yapılır
            user = Users.objects.filter(id=user_id).first()
            if not user:
                return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)

            # LLM model listesini al ve `apikey`'i hariç tut
            llm_list = llmlist.objects.all().values()
            filtered_llm_list = [
                {key: value for key, value in item.items() if key != "apikey"} for item in llm_list
            ]

            return JsonResponse({"llm_list": filtered_llm_list, "success": True, "message": "Successfully"})
        except json.JSONDecodeError as e:
            print("400 as"+e)
            return JsonResponse({"success": False, "message": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(f"Error: {e}")
            return JsonResponse({"success": False, "message": "Oops, Something Went Wrong"}, status=500)

    return JsonResponse({"success": False, "message": "Invalid request method"}, status=405)

@csrf_exempt
def get_active_model(request):
    if request.method == "POST":
        try:
            # Gelen veriyi al ve userID'yi kontrol et
            data = json.loads(request.body)
            user_id = data.get("id")
            print(f"User ID: {user_id}")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check
            
            # Aktif model bilgisini al
            user = ActiveLLM.objects.filter(user_id=user_id).first()
            print(user)
            if user:
                assistant_id = user.llm_model
                llm_search = llmlist.objects.filter(id=assistant_id).first()
                print(llm_search)
                if llm_search:
                    assistant_name = llm_search.modelname
                    image_url = llm_search.image_url
                    platform = llm_search.platform

                    return JsonResponse({
                        "success": True,
                        "assistant_id": assistant_id,
                        "assistant_name": assistant_name,
                        "image_url": image_url,
                        "platform": platform
                    })
                else:
                    return JsonResponse({"success": False, "msg": "Model bulunamadı"}, status=404)
            else:
                return JsonResponse({"success": False, "msg": "User not found"}, status=404)

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def set_active_model(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            assistantID = data.get("assistantID")
            userID = data.get("userID")

            if not assistantID or not userID:
                return JsonResponse({"success": False, "msg": "assistantID or userID is missing"}, status=400)
            
            token_check = check_access_token(request, userID)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check
            print("User ID:", userID)
            # Check if the user exists or create new
            user, created = ActiveLLM.objects.get_or_create(
                user_id=userID,
                defaults={
                    'llm_model': assistantID,
                    'userID': userID
                }
            )


            if not created:
                # User exists, update the assistantID
                user.llm_model = assistantID
                user.save()
                return JsonResponse({"success": True, "msg": "Updated successfully"})
            else:
                # New user created
                return JsonResponse({"success": True, "msg": "Created successfully"})

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print("set_active_model Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
    

@csrf_exempt
def delete_chat_history(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_id = data.get('userID')
            chat_id = data.get('chatID')
            type_param = data.get('type', 'chat')  # Varsayılan 'chat'

            if not user_id or not chat_id:
                return JsonResponse({'error': 'Gerekli parametreler eksik', 'success': False}, status=400)

            deleted_at_time = datetime.utcnow()
            update_data = {"$set": {"deleted_at": deleted_at_time}}
            if type_param == 'chat':
                result = collection_history.update_one({"session_id": chat_id}, update_data)
            elif type_param == 'image':
                result = image_history.update_one({"session_id": chat_id}, update_data)
            elif type_param == 'video':
                result = video_history.update_one({"session_id": chat_id}, update_data)
            else:
                return JsonResponse({'error': 'Geçersiz tip', 'success': False}, status=400)

            # <<<<< Print log'u buraya ekle!
            print(f"[Silme] {type_param} session_id: {chat_id} user_id: {user_id} | deleted_at: {deleted_at_time} | Etkilenen kayıt: {result.modified_count}")

            return JsonResponse({
                'message': f"{result.modified_count} kayıt silinmeye işaretlendi (30 gün sonra otomatik silinecek)",
                'success': True
            })
        except json.JSONDecodeError:
            print("[Silme] JSON decode hatası")
            return JsonResponse({'error': 'Geçersiz JSON formatı', 'success': False}, status=400)
        except Exception as e:
            print(f"[Silme] Genel hata: {e}")
            return JsonResponse({'error': str(e), 'success': False}, status=500)
    else:
        print("[Silme] Geçersiz istek methodu")
        return JsonResponse({'error': 'Geçersiz istek methodu', 'success': False}, status=405)
    
@csrf_exempt
def restore_chat_history(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_id = data.get('userID')
            chat_id = data.get('chatID')
            type_param = data.get('type', 'chat')  # Varsayılan 'chat'

            if not user_id or not chat_id:
                return JsonResponse({'error': 'Gerekli parametreler eksik', 'success': False}, status=400)

            update_data = {"$unset": {"deleted_at": ""}}
            if type_param == 'chat':
                result = collection_history.update_one({"session_id": chat_id}, update_data)
            elif type_param == 'image':
                result = image_history.update_one({"session_id": chat_id}, update_data)
            elif type_param == 'video':
                result = video_history.update_one({"session_id": chat_id}, update_data)
            else:
                return JsonResponse({'error': 'Geçersiz tip', 'success': False}, status=400)

            if result.modified_count == 0:
                return JsonResponse({'message': 'Kayıt bulunamadı veya zaten aktif.', 'success': False})

            return JsonResponse({
                'message': f"{result.modified_count} kayıt tekrar aktif edildi",
                'success': True
            })
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Geçersiz JSON formatı', 'success': False}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e), 'success': False}, status=500)
    else:
        return JsonResponse({'error': 'Geçersiz istek methodu', 'success': False}, status=405)

@csrf_exempt
def permanent_delete_chat_history(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_id = data.get('userID')
            chat_id = data.get('chatID')
            type_param = data.get('type', 'chat')  # Varsayılan 'chat'

            if not user_id or not chat_id:
                return JsonResponse({'error': 'Gerekli parametreler eksik', 'success': False}, status=400)

            # İlgili collection'ı seç
            if type_param == 'chat':
                result = collection_history.delete_one({"session_id": chat_id})
            elif type_param == 'image':
                result = image_history.delete_one({"session_id": chat_id})
            elif type_param == 'video':
                result = video_history.delete_one({"session_id": chat_id})
            else:
                return JsonResponse({'error': 'Geçersiz tip', 'success': False}, status=400)

            # Loglama
            print(f"[Tam Silme] {type_param} session_id: {chat_id} user_id: {user_id} | Silinen kayıt: {result.deleted_count}")

            if result.deleted_count == 0:
                return JsonResponse({'message': 'Kayıt bulunamadı veya zaten silinmiş.', 'success': False})

            return JsonResponse({
                'message': f"{result.deleted_count} kayıt kalıcı olarak silindi",
                'success': True
            })
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Geçersiz JSON formatı', 'success': False}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e), 'success': False}, status=500)
    else:
        return JsonResponse({'error': 'Geçersiz istek methodu', 'success': False}, status=405)
    

@csrf_exempt
def rename_chat_history(request):
    """
    Kullanıcıdan gelen userID, chatID (session_id) ve newName ile 
    ilgili kaydı bularak messages[0].content alanını günceller.
    """
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_id = data.get("userID")
            chat_id = data.get("chatID")
            new_name = data.get("newName")
            type_param = data.get("type", "chat")  # Varsayılan "chat"

            if not user_id or not chat_id or not new_name:
                return JsonResponse({
                    "error": "Gerekli parametreler eksik",
                    "success": False
                }, status=400)

            # type'a göre koleksiyon seçimi
            if type_param == "chat":
                collection = collection_history
            elif type_param == "image":
                collection = image_history
            elif type_param == "video":
                collection = video_history
            else:
                return JsonResponse({
                    "error": "Geçersiz tip",
                    "success": False
                }, status=400)

            # İlk mesajın content alanını new_name ile güncelleme
            result = collection.update_one(
                {
                    "session_id": chat_id
                },
                {
                    "$set": {
                        "messages.0.content": new_name
                    }
                }
            )

            # Başarılı güncelleme kontrolü
            if result.modified_count:
                return JsonResponse({
                    "message": "Sohbet başarıyla yeniden adlandırıldı",
                    "success": True
                })
            else:
                # matched_count > 0 ise belge bulundu ama içerik zaten aynı olabilir.
                # matched_count == 0 ise belge bulunamadı demektir.
                if result.matched_count == 0:
                    return JsonResponse({
                        "error": "Kayıt bulunamadı",
                        "success": False
                    }, status=404)
                else:
                    return JsonResponse({
                        "message": "Zaten aynı ada sahip",
                        "success": False
                    }, status=200)

        except json.JSONDecodeError:
            return JsonResponse({
                "error": "Geçersiz JSON formatı",
                "success": False
            }, status=400)
        except Exception as e:
            return JsonResponse({
                "error": str(e),
                "success": False
            }, status=500)
    else:
        return JsonResponse({
            "error": "Geçersiz istek metodu",
            "success": False
        }, status=405)
    

@csrf_exempt
def pin_chat_history(request):
    """
    Gelen isteğe göre ilgili sohbet kaydının pinned alanını
    direkt olarak True yapar.
    """
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_id = data.get("userID")
            chat_id = data.get("chatID")
            pinned = data.get("pinned", "true")  # Varsayılan 'chat'

            type_param = data.get("type", "chat")  # Varsayılan 'chat'

            if not user_id or not chat_id:
                return JsonResponse({
                    "error": "Gerekli parametreler eksik",
                    "success": False
                }, status=400)

            # type parametresine göre ilgili koleksiyonu seçiyoruz
            if type_param == "chat":
                collection = collection_history
            elif type_param == "image":
                collection = image_history
            elif type_param == "video":
                collection = video_history
            else:
                return JsonResponse({
                    "error": "Geçersiz tip",
                    "success": False
                }, status=400)

            # pinned alanını doğrudan True yapıyoruz
            result = collection.update_one(
                {"session_id": chat_id},
                {"$set": {"pinned": bool(pinned)}}
            )

            if result.modified_count:
                return JsonResponse({
                    "message": "Sohbet başarıyla pinlendi",
                    "success": True
                })
            else:
                # Eğer kayıt bulunamadıysa veya zaten pinned ise,
                # matched_count kontrolü yapılır.
                if result.matched_count == 0:
                    return JsonResponse({
                        "error": "Kayıt bulunamadı",
                        "success": False
                    }, status=404)
                else:
                    return JsonResponse({
                        "message": "Sohbet zaten pinli",
                        "success": True
                    })
        except json.JSONDecodeError:
            return JsonResponse({
                "error": "Geçersiz JSON formatı",
                "success": False
            }, status=400)
        except Exception as e:
            return JsonResponse({
                "error": str(e),
                "success": False
            }, status=500)
    else:
        return JsonResponse({
            "error": "Geçersiz istek metodu",
            "success": False
        }, status=405)

@csrf_exempt
def create_project(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_id = data.get("user_id")
            name = data.get("name")

            if not user_id or not name:
                return JsonResponse({"success": False, "msg": "user_id or name is missing"}, status=400)
            
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            # Aynı isimli proje kontrolü
            if Projects.objects.filter(user_id=user_id, name=name).exists():
                return JsonResponse({"success": False, "msg": "Bu isimde bir projeniz zaten var"}, status=400)

            project = Projects.objects.create(
                user_id=user_id,
                name=name
            )
            return JsonResponse({
                "success": True, 
                "uuid": str(project.uuid),
                "name": project.name
                })

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON"}, status=400)
        except Exception as e:
            print("create_project Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    
    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def get_projects(request):
    if request.method == "GET":
        try:
            user_id = request.GET.get("user_id")


            if not user_id:
                return JsonResponse({"success": False, "msg": "user_id is missing"}, status=400)
            
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            projects = Projects.objects.filter(user_id=user_id).values('uuid', 'name')
            return JsonResponse({
                "success": True,
                "projects": list(projects)
            })

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON"}, status=400)
        except Exception as e:
            print("get_projects Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def rename_project(request):
   if request.method == "POST":
       try:
           data = json.loads(request.body)
           user_id = data.get("user_id")
           project_id = data.get("project_id") 
           new_name = data.get("new_name")

           if not all([user_id, project_id, new_name]):
               return JsonResponse({"success": False, "msg": "Missing required fields"}, status=400)

           token_check = check_access_token(request, user_id)
           if token_check:
               return token_check

           project = Projects.objects.get(uuid=project_id, user_id=user_id)
           project.name = new_name
           project.save()

           return JsonResponse({"success": True})

       except Projects.DoesNotExist:
           return JsonResponse({"success": False, "msg": "Project not found"}, status=404) 
       except Exception as e:
           print("rename_project Error:", e)
           return JsonResponse({"success": False, "msg": str(e)}, status=500)

   return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt 
def delete_project(request):
   if request.method == "DELETE":
       try:
           data = json.loads(request.body)
           user_id = data.get("user_id")
           project_id = data.get("project_id")

           if not all([user_id, project_id]):
               return JsonResponse({"success": False, "msg": "Missing required fields"}, status=400)

           token_check = check_access_token(request, user_id)
           if token_check:
               return token_check

           project = Projects.objects.get(uuid=project_id, user_id=user_id)
           project.delete()

           return JsonResponse({"success": True})

       except Projects.DoesNotExist:
           return JsonResponse({"success": False, "msg": "Project not found"}, status=404)
       except Exception as e:
           print("delete_project Error:", e)
           return JsonResponse({"success": False, "msg": str(e)}, status=500)

   return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def save_instruction(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            user_id = data.get("user_id")
            project_id = data.get("project_id")
            instruction = data.get("instruction")

            # Gerekli alanların gönderildiğinden emin olun
            if not all([user_id, project_id, instruction]):
                return JsonResponse({"success": False, "msg": "Missing required fields"}, status=400)

            # Kullanıcının erişim yetkisini kontrol edin
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            # İlgili projeyi bulun ve instruction alanını güncelleyin
            project = Projects.objects.get(uuid=project_id, user_id=user_id)
            project.instruction = instruction
            project.save()

            return JsonResponse({"success": True})

        except Projects.DoesNotExist:
            return JsonResponse({"success": False, "msg": "Project not found"}, status=404)
        except Exception as e:
            print("save_instruction Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def get_project(request):
    if request.method == "GET":
        try:
            user_id = request.GET.get("user_id")
            project_id = request.GET.get("project_id")

            if not all([user_id, project_id]):
                return JsonResponse({"success": False, "msg": "Missing required fields"}, status=400)

            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            project = Projects.objects.get(uuid=project_id, user_id=user_id)
            
            project_data = {
                "id": project.uuid,
                "name": project.name, 
                "instructions": project.instruction
            }

            return JsonResponse({"success": True, "data": project_data})

        except Projects.DoesNotExist:
            return JsonResponse({"success": False, "msg": "Project not found"}, status=404)
        except Exception as e:
            print("get_project Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

################################## IMAGE ##################################
@csrf_exempt
def get_image_model(request):
    if request.method == "POST":
        try:
            # Body'den kullanıcı ID'si alınır
            body = json.loads(request.body)
            user_id = body.get("id")

            if not user_id:
                return JsonResponse({"success": False, "message": "ID bilgisi eksik"}, status=400)

            # Access token doğrulaması
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check

            # Kullanıcı kontrolü yapılır
            user = Users.objects.filter(id=user_id).first()
            if not user:
                return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)

            # Image model listesini al ve `apikey`'i hariç tut
            image_list = Imagelist.objects.all().values()
            filtered_image_list = [
                {key: value for key, value in item.items() if key != "apikey"} for item in image_list
            ]

            return JsonResponse({"image_model_list": filtered_image_list, "success": True, "message": "Successfully"})
        except json.JSONDecodeError:
            return JsonResponse({"success": False, "message": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(f"Error: {e}")
            return JsonResponse({"success": False, "message": "Oops, Something Went Wrong"}, status=500)

    return JsonResponse({"success": False, "message": "Invalid request method"}, status=405)

@csrf_exempt
def get_voice_model(request):
    if request.method == "POST":
        try:
            # Body'den kullanıcı ID'si alınır
            body = json.loads(request.body)
            user_id = body.get("id")

            if not user_id:
                return JsonResponse({"success": False, "message": "ID bilgisi eksik"}, status=400)

            # Access token doğrulaması
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check

            # Kullanıcı kontrolü yapılır
            user = Users.objects.filter(id=user_id).first()
            if not user:
                return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)

            # Voice model listesini al ve `apikey`'i hariç tut
            voice_list = Voicelist.objects.all().values()
            filtered_voice_list = [
                {key: value for key, value in item.items() if key != "apikey"} for item in voice_list
            ]

            return JsonResponse({"voice_model_list": filtered_voice_list, "success": True, "message": "Successfully"})
        except json.JSONDecodeError:
            return JsonResponse({"success": False, "message": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(f"Error: {e}")
            return JsonResponse({"success": False, "message": "Oops, Something Went Wrong"}, status=500)

    return JsonResponse({"success": False, "message": "Invalid request method"}, status=405)
@csrf_exempt
def get_video_model(request):
    if request.method == "POST":
        try:
            # Body'den kullanıcı ID'si alınır
            body = json.loads(request.body)
            user_id = body.get("id")

            if not user_id:
                return JsonResponse({"success": False, "message": "ID bilgisi eksik"}, status=400)

            # Access token doğrulaması
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check

            # Kullanıcı kontrolü yapılır
            user = Users.objects.filter(id=user_id).first()
            if not user:
                return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)

            # Image model listesini al ve `apikey`'i hariç tut
            image_list = Videolist.objects.all().values()
            filtered_image_list = [
                {key: value for key, value in item.items() if key != "apikey"} for item in image_list
            ]

            return JsonResponse({"video_model_list": filtered_image_list, "success": True, "message": "Successfully"})
        except json.JSONDecodeError:
            return JsonResponse({"success": False, "message": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(f"Error: {e}")
            return JsonResponse({"success": False, "message": "Oops, Something Went Wrong"}, status=500)

    return JsonResponse({"success": False, "message": "Invalid request method"}, status=405)

@csrf_exempt
def get_active_image(request):
    if request.method == "POST":
        try:
            # Gelen veriyi al ve userID'yi kontrol et
            data = json.loads(request.body)
            user_id = data.get("id")
            print(f"User ID: {user_id}")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check
            
            # Aktif image model bilgisini al
            user = ActiveImage.objects.filter(user_id=user_id).first()
            print(f"User {user}")
            if user:
                assistant_id = user.llm_model
                image_model_search = Imagelist.objects.filter(id=assistant_id).first()
                print(image_model_search)
                if image_model_search:
                    assistant_name = image_model_search.modelname
                    image_url = image_model_search.image_url
                    platform = image_model_search.platform

                    return JsonResponse({
                        "success": True,
                        "assistant_id": assistant_id,
                        "assistant_name": assistant_name,
                        "image_url": image_url,
                        "platform": platform
                    })
                else:
                    return JsonResponse({"success": False, "msg": "Image model bulunamadı"}, status=404)
            else:
                return JsonResponse({"success": False, "msg": "User not found"}, status=404)

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def get_active_voice(request):
    if request.method == "POST":
        try:
            # Gelen veriyi al ve userID'yi kontrol et
            data = json.loads(request.body)
            user_id = data.get("id")
            print(f"User ID: {user_id}")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check
            
            # Aktif voice model bilgisini al
            user = ActiveVoice.objects.filter(user_id=user_id).first()
            print(f"User {user}")
            if user:
                assistant_id = user.llm_model
                voice_model_search = Voicelist.objects.filter(id=assistant_id).first()
                print(voice_model_search)
                if voice_model_search:
                    assistant_name = voice_model_search.modelname
                    image_url = voice_model_search.image_url
                    platform = voice_model_search.platform

                    return JsonResponse({
                        "success": True,
                        "assistant_id": assistant_id,
                        "assistant_name": assistant_name,
                        "image_url": image_url,
                        "platform": platform
                    })
                else:
                    return JsonResponse({"success": False, "msg": "Voice model bulunamadı"}, status=404)
            else:
                return JsonResponse({"success": False, "msg": "User not found"}, status=404)

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def get_active_video(request):
    if request.method == "POST":
        try:
            # Gelen veriyi al ve userID'yi kontrol et
            data = json.loads(request.body)
            user_id = data.get("id")
            print(f"User ID: {user_id}")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check
            
            # Aktif image model bilgisini al
            user = ActiveVideo.objects.filter(user_id=user_id).first()
            print(f"User {user}")
            if user:
                assistant_id = user.llm_model
                video_model_search = Videolist.objects.filter(id=assistant_id).first()
                if video_model_search:
                    assistant_name = video_model_search.modelname
                    image_url = video_model_search.image_url
                    platform = video_model_search.platform

                    return JsonResponse({
                        "success": True,
                        "assistant_id": assistant_id,
                        "assistant_name": assistant_name,
                        "image_url": image_url,
                        "platform": platform
                    })
                else:
                    return JsonResponse({"success": False, "msg": "Image model bulunamadı"}, status=404)
            else:
                return JsonResponse({"success": False, "msg": "User not found"}, status=404)

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def set_active_image(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            assistantID = data.get("assistantID")
            userID = data.get("userID")

            if not assistantID or not userID:
                return JsonResponse({"success": False, "msg": "assistantID or userID is missing"}, status=400)
            
            token_check = check_access_token(request, userID)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check

            # Check if the user exists or create new
            user, created = ActiveImage.objects.get_or_create(
                user_id=userID, defaults={'llm_model': assistantID}
            )

            if not created:
                # User exists, update the assistantID
                user.llm_model = assistantID
                user.save()
                return JsonResponse({"success": True, "msg": "Updated successfully"})
            else:
                # New user created
                return JsonResponse({"success": True, "msg": "Created successfully"})

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print("set_active_image Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
    
@csrf_exempt
def set_active_voice(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            assistantID = data.get("assistantID")
            userID = data.get("userID")

            if not assistantID or not userID:
                return JsonResponse({"success": False, "msg": "assistantID or userID is missing"}, status=400)
            
            token_check = check_access_token(request, userID)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check

            # Check if the user exists or create new
            user, created = ActiveVoice.objects.get_or_create(
                user_id=userID, defaults={'llm_model': assistantID}
            )

            if not created:
                # User exists, update the assistantID
                user.llm_model = assistantID
                user.save()
                return JsonResponse({"success": True, "msg": "Updated successfully"})
            else:
                # New user created
                return JsonResponse({"success": True, "msg": "Created successfully"})

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print("set_active_voice Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def set_active_video(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            assistantID = data.get("assistantID")
            userID = data.get("userID")

            if not assistantID or not userID:
                return JsonResponse({"success": False, "msg": "assistantID or userID is missing"}, status=400)
            
            token_check = check_access_token(request, userID)
            if token_check:  # Eğer `None` değilse, kontrol başarısızdır
                return token_check

            # Check if the user exists or create new
            user, created = ActiveVideo.objects.get_or_create(
                user_id=userID, defaults={'llm_model': assistantID}
            )

            if not created:
                # User exists, update the assistantID
                user.llm_model = assistantID
                user.save()
                return JsonResponse({"success": True, "msg": "Updated successfully"})
            else:
                # New user created
                return JsonResponse({"success": True, "msg": "Created successfully"})

        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Invalid JSON format"}, status=400)
        except Exception as e:
            print("set_active_image Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
    

@csrf_exempt
def get_assistants(request):
    if request.method == "GET":
        try:
            # URL query parametresinden user_id, type ve locale değerlerini al
            user_id = request.GET.get("user_id")
            type_param = request.GET.get("type", "text")  # varsayılan "text"
            locale_param = request.GET.get("locale", "en")  # varsayılan "en"
            print(f"User ID: {user_id}, Type: {type_param}, Locale: {locale_param}")

            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü (eğer kontrol başarısızsa ilgili JsonResponse dönecektir)
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            # Kullanıcının oluşturduğu asistanlar (Assistants tablosundan)
            user_assistants_qs = MergedTemplates.objects.filter(
                user_id=user_id,
                type=type_param,
                language=locale_param
            )
            user_assistants_list = [
                {
                    "assistant_id": assistant.id,
                    "custom_name": assistant.custom_name,
                    "instruction": assistant.instruction,
                    "placeholder_text": assistant.placeholder or assistant.custom_name  # Use the new field with fallback
                }
                for assistant in user_assistants_qs
            ]

            # Varsayılan asistanları al (is_default=True olanlar ve type eşleşenler)
            default_assistants_qs = MergedTemplates.objects.filter(
                is_default=True,
                type=type_param,
                language=locale_param
            )
            default_assistants_list = [
                {
                    "template_id": template.id,
                    "template_name": template.custom_name,
                    "placeholder_text": template.placeholder or template.custom_name  # Use the new field with fallback
                }
                for template in default_assistants_qs
            ]

            # JSON yanıtını döndür
            return JsonResponse({
                "success": True,
                "user_assistants": user_assistants_list,
                "default_assistants": default_assistants_list
            })

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def create_assistant(request):
    if request.method == "POST":
        try:
            # Gönderilen JSON verisini al
            data = json.loads(request.body)
            
            # URL query parametrelerinden user_id ve type değerlerini al
            user_id = request.GET.get("user_id")
            type_param = request.GET.get("type", "text")  # varsayılan "text"
            print(f"User ID: {user_id}, Type: {type_param}")

            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)
            
            # Token kontrolü (eğer kontrol başarısızsa ilgili JsonResponse döner)
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            # İstek içinden gerekli alanları alıyoruz
            name = data.get("name")
            instructions = data.get("instructions")
            creativity = data.get("creativity")  # 0-100 arasında bir değer bekleniyor
            
            # Zorunlu alan kontrolü (örneğin, name alanı)
            if not name:
                return JsonResponse({"success": False, "msg": "Assistant name eksik"}, status=400)
            
            # Creativity değeri, modelde temperature alanına karşılık geliyor.
            # Creativity değeri 0-100 arasında ise bunu 0.0-1.0 arası bir değere çevirelim.
            try:
                creativity = float(creativity)
                temperature = creativity / 100.0
            except (TypeError, ValueError):
                temperature = 0.7  # Varsayılan değer

            # Diğer alanlar: language için varsayılan 'en', type ise URL'den gelen değer
            language = data.get("language", "en")
            assistant_type = type_param

            # Yeni asistanın template_id'sini oluşturmak için mevcut en yüksek değeri alıp 1 ekleyelim.
            last_template = MergedTemplates.objects.all().order_by("-template_id").first()
            new_template_id = last_template.template_id + 1 if last_template else 1

            # Yeni asistanı oluştur ve veritabanına kaydet
            new_assistant = MergedTemplates.objects.create(
                user_id=user_id,
                template_id=new_template_id,
                custom_name=name,
                instruction=instructions,
                temperature=temperature,
                language=language,
                type=assistant_type,
                is_default=False,  # Kullanıcı tarafından oluşturulan asistanlar default değildir
            )

            # Oluşturulan asistanın bilgilerini JSON formatında döndür
            return JsonResponse({
                "success": True,
                "assistant": {
                    "assistant_id": new_assistant.id,
                    "custom_name": new_assistant.custom_name,
                    "instruction": new_assistant.instruction,
                    "temperature": new_assistant.temperature,
                    "language": new_assistant.language,
                    "type": new_assistant.type,
                }
            })

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)


@csrf_exempt
def update_assistant(request):
    if request.method in ["PUT", "PATCH"]:
        try:
            # Gönderilen JSON verisini al
            data = json.loads(request.body)
            
            # URL query parametrelerinden user_id ve assistant_id değerlerini al
            user_id = request.GET.get("user_id")
            assistant_id = request.GET.get("assistant_id")
            
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)
            if not assistant_id:
                return JsonResponse({"success": False, "msg": "Assistant ID eksik"}, status=400)
            
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            # Güncellenecek asistanı veritabanından çekelim.
            try:
                assistant = MergedTemplates.objects.get(id=assistant_id, user_id=user_id)
            except MergedTemplates.DoesNotExist:
                return JsonResponse({"success": False, "msg": "Asistan bulunamadı"}, status=404)

            # JSON verisinden güncellenecek alanları alalım
            name = data.get("name")
            instructions = data.get("instructions")
            creativity = data.get("creativity")  # 0-100 arasında bir değer bekleniyor
            language = data.get("language")

            # Eğer name gönderilmişse güncelle
            if name:
                assistant.custom_name = name

            # Eğer instructions gönderilmişse güncelle
            if instructions is not None:
                assistant.instruction = instructions

            # Creativity (sıcaklık) güncellemesi: 0-100 arası değeri 0.0-1.0 arasıya çevirelim.
            if creativity is not None:
                try:
                    creativity = float(creativity)
                    assistant.temperature = creativity / 100.0
                except (TypeError, ValueError):
                    pass  # Hatalı veri gönderildiyse güncelleme yapmayabiliriz

            # Language güncellemesi (varsa)
            if language:
                assistant.language = language

            # Gerekli diğer alanları da isteğe bağlı güncelleyebilirsiniz.
            
            assistant.save()

            # Güncellenen asistanın bilgilerini JSON formatında döndür
            return JsonResponse({
                "success": True,
                "assistant": {
                    "assistant_id": assistant.id,
                    "custom_name": assistant.custom_name,
                    "instruction": assistant.instruction,
                    "temperature": assistant.temperature,
                    "language": assistant.language,
                    "type": assistant.type,
                }
            })

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
    
@csrf_exempt
def delete_assistant(request):
    if request.method in ["DELETE"]:
        try:

            # URL query parametrelerinden user_id ve assistant_id değerlerini al
            user_id = request.GET.get("user_id")
            assistant_id = request.GET.get("assistant_id")
            
            
            print(user_id)
            print(assistant_id)
            
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)
            if not assistant_id:
                return JsonResponse({"success": False, "msg": "Assistant ID eksik"}, status=400)
            print("burda")
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            # Güncellenecek asistanı veritabanından çekelim.
            print("burda 2")
            try:
                assistant = MergedTemplates.objects.get(id=assistant_id, user_id=user_id)
            except MergedTemplates.DoesNotExist:
                return JsonResponse({"success": False, "msg": "Asistan bulunamadı"}, status=404)

            
            # Gerekli diğer alanları da isteğe bağlı güncelleyebilirsiniz.
            print("burda 3")
            assistant.delete()

            # Güncellenen asistanın bilgilerini JSON formatında döndür
            return JsonResponse({"success": True, "msg": "Asistan başarıyla silindi"}, status=200)

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
    
@csrf_exempt
def favorite_assistant(request):
    if request.method in ["POST"]:
        try:

            # URL query parametrelerinden user_id ve assistant_id değerlerini al
            user_id = request.GET.get("user_id")
            assistant_id = request.GET.get("assistant_id")
            
            
            print(user_id)
            print(assistant_id)
            
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)
            if not assistant_id:
                return JsonResponse({"success": False, "msg": "Assistant ID eksik"}, status=400)
            
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check
            user = Users.objects.filter(id=user_id).first()
            if not user:
                return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)

         
              # Eğer favorite_assistans alanı boşsa, boş bir liste atıyoruz
            if user.favorite_assistans is None:
                user.favorite_assistans = []

            # Eğer assistant_id array içinde varsa çıkar, yoksa ekle
            if assistant_id in user.favorite_assistans:
                user.favorite_assistans.remove(assistant_id)
                action = "removed"
            else:
                user.favorite_assistans.append(assistant_id)
                action = "added"

            # Değişiklikleri kaydet
            user.save()

            return JsonResponse({
                "success": True,
                "message": f"{action}.",
                "favorites": user.favorite_assistans
            })

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
   
@csrf_exempt
def getfavorite_assistant(request):
    if request.method in ["GET"]:
        try:

            # URL query parametrelerinden user_id ve assistant_id değerlerini al
            user_id = request.GET.get("user_id")
                
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)
          
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check
            user = Users.objects.filter(id=user_id).first()
            if not user:
                return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)


            return JsonResponse({
                "success": True,
                "favorites": user.favorite_assistans
            })

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
   
################################## SUBSCRIPTION ##################################
import time
import requests
import logging
from datetime import datetime

import hashlib
import hmac
import base64
import urllib.parse
    
IYZICO_API_KEYS = "wx4yv10WnwjrOHi8HCHJVVRifM1N0Eg8"
IYZICO_SECRET_KEYS = "AHCSrEew1oHeEZFVZVobk5W3YLSz84Aj"


""" IYZICO_API_KEYS = "sandbox-lz1dPv7k4ghm9DSWSVAkQ3tz1Wjr9INd"
IYZICO_SECRET_KEYS = "sandbox-rBSP96CTIrX5Jn0n7yYrf9rt0KsUGBur" """

def generate_authorization_header(payload, x_iyzi_rnd, uri):
    payload_str = json.dumps(payload)
    data_to_sign = f"{x_iyzi_rnd}{uri}{payload_str}"
    signature = hmac.new(IYZICO_SECRET_KEYS.encode('utf-8'), data_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()
    authorization_string = f"apiKey:{IYZICO_API_KEYS}&randomKey:{x_iyzi_rnd}&signature:{signature}"
    base64_encoded_authorization = base64.b64encode(authorization_string.encode('utf-8')).decode('utf-8')
    return f"IYZWSv2 {base64_encoded_authorization}"

def generate_authorization_header1(x_iyzi_rnd, uri):
    # HMACSHA256 ile şifreleme
    data_to_sign = f"{x_iyzi_rnd}{uri}"
    signature = hmac.new(IYZICO_SECRET_KEYS.encode('utf-8'), data_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()
    
    # Authorization string oluşturma
    authorization_string = f"apiKey:{IYZICO_API_KEYS}&randomKey:{x_iyzi_rnd}&signature:{signature}"
    base64_encoded_authorization = base64.b64encode(authorization_string.encode('utf-8')).decode('utf-8')
    
    return f"IYZWSv2 {base64_encoded_authorization}"

@csrf_exempt
def submit_subscription(request):
    print("📥 Yeni abonelik başvurusu alındı")

    if request.method != "POST":
        print("❌ Geçersiz istek metodu")
        return JsonResponse(
            {"success": False, "msg": "Sadece POST metodu desteklenmektedir."},
            status=405
        )
    
    try:
        data = json.loads(request.body)
        print(f"📦 Gelen veri: {data}")
    except json.JSONDecodeError:
        print("❌ JSON parse hatası")
        return JsonResponse(
            {"success": False, "msg": "Geçersiz JSON verisi."},
            status=400
        )
    
    required_fields = [
        "name", "surname", "identityNumber", "address", "city", "country",
        "phone", "socialMedia", "selectedPlan", "billingCycle"
    ]
    eksik = [field for field in required_fields if not data.get(field)]
    if eksik:
        print(f"❗ Eksik alanlar: {eksik}")
        return JsonResponse(
            {"success": False, "msg": f"Aşağıdaki alanlar eksik: {', '.join(eksik)}"},
            status=400
        )

    print("✅ Gerekli alanlar alındı")
    
    # Gelen verileri değişkenlere aktaralım
    user_id       = data.get("userId")
    name          = data.get("name")
    surname       = data.get("surname")
    identity_num  = data.get("identityNumber")
    address_field = data.get("address")
    city          = data.get("city")
    country       = data.get("country")
    phone         = data.get("phone")
    tax_id        = data.get("taxId")        # İsteğe bağlı
    coupon_code   = data.get("couponCode")   # İsteğe bağlı
    social_media  = data.get("socialMedia")
    selected_plan = data.get("selectedPlan")
    billing_cycle = data.get("billingCycle")
    if billing_cycle:
        billing_cycle = billing_cycle.lower()
    full_name = f"{name} {surname}"
    print(f"👤 Kullanıcı: {full_name}, Email aranıyor: {user_id}")
    if country and country.strip().lower() in ["turkey", "türkiye", "tr"]:
        locale = "tr"
    else:
        locale = "en"
    # Kullanıcı email bilgisini getir (varsa)
    email = ""
    if user_id:
        try:
            user = Users.objects.get(id=user_id)
            email = user.email
            print(f"✅ Kullanıcı e-mail bulundu: {email}")
        except Users.DoesNotExist:
            print(f"⚠️ Kullanıcı bulunamadı! user_id: {user_id}")
            logging.warning(f"Kullanıcı bulunamadı. user_id: {user_id}")

    # Abonelik planına göre fiyatlandırma ve kredi hesaplama
    credits = 0
    price = 0
    pricingPlanReferenceCode = None

    print(f"🟢 Seçili plan: {selected_plan} | Periyot: {billing_cycle}")
    if selected_plan in ["Standard", "Standart", "Standard Plan", "Plus Plan", "Plus"]:
        if billing_cycle.lower() == "monthly":
            pricingPlanReferenceCode = "6fbf668f-91a2-419b-ad0f-a4b44fb274c5" # "949f8ca0-5895-4c56-9bf5-6ad37033b80b"  
            credits = 1000
            price = 9.99
        elif billing_cycle.lower() == "yearly":
            credits = 1000
            price = 99
        else:
            print("❌ Bilinmeyen faturalandırma periyodu")
            return JsonResponse(
                {"success": False, "msg": "Bilinmeyen faturalandırma periyodu."},
                status=400
            )
    elif selected_plan in ["Professional", "Profesyonel", "Professional Plan", "Pro Plan", "Pro"]:
        if billing_cycle.lower() == "monthly":
            pricingPlanReferenceCode = "16785c8e-162a-4746-9458-f2c2b0c83be5"
            credits = 5000
            price = 24.99
        elif billing_cycle.lower() == "yearly":
            credits = 5000
            price = 240
        else:
            print("❌ Bilinmeyen faturalandırma periyodu")
            return JsonResponse(
                {"success": False, "msg": "Bilinmeyen faturalandırma periyodu."},
                status=400
            )
    elif selected_plan in ["Advanced", "Advanced Plan"]:
        if billing_cycle.lower() == "monthly":
            pricingPlanReferenceCode = "a58a44a6-802b-4ce1-9415-bd9238575150"
            credits = 10000
            price = 44.99
        elif billing_cycle.lower() == "yearly":
            pricingPlanReferenceCode = "a58a44a6-802b-4ce1-9415-bd9238575150"
            credits = 10000
            price = 448
        else:
            print("❌ Bilinmeyen faturalandırma periyodu")
            return JsonResponse(
                {"success": False, "msg": "Bilinmeyen faturalandırma periyodu."},
                status=400
            )
    else:
        print("❌ Bilinmeyen abonelik planı")
        return JsonResponse(
            {"success": False, "msg": "Bilinmeyen abonelik planı."},
            status=400
        )
    
    print(f"📊 Kredi: {credits}, Fiyat: {price}, PlanRef: {pricingPlanReferenceCode}")
        
    # Kupon kodu kontrolü (örnek mantık)
    is_active_code = False
    if coupon_code and coupon_code.upper() == "DISCOUNT":
        is_active_code = True
        print("🏷️ Kupon kodu aktif")

    # İşlem tipine göre (aylık / yıllık) farklı ödeme oluşturma akışları
    if billing_cycle.lower() == "monthly":
        print("🔄 Aylık abonelik işlemi başlatılıyor")
        start_date = datetime.now()
        end_date = start_date + relativedelta(months=1)
        
        iyzico_payload = {
            "locale": locale,
            "conversationId": "100929469",  # Dinamik yapılabilir
            "pricingPlanReferenceCode": pricingPlanReferenceCode,
            "subscriptionInitialStatus": "ACTIVE",
            "callbackUrl": "https://llmwizard.com/api/payment_status/",
            "customer": {
                "name": name,
                "surname": surname,
                "email": email,
                "gsmNumber": phone,
                "identityNumber": identity_num,
                "billingAddress": {
                    "contactName": full_name,
                    "city": city,
                    "country": country,
                    "address": address_field
                },
                "shippingAddress": {
                    "contactName": full_name,
                    "city": city,
                    "country": country,
                    "address": address_field
                },
            }
        }
        
        x_iyzi_rnd = str(int(time.time() * 1000))
        uri = "/v2/subscription/checkoutform/initialize"
        authorization_header = generate_authorization_header(iyzico_payload, x_iyzi_rnd, uri)
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": authorization_header,
            "x-iyzi-rnd": x_iyzi_rnd,
        }
        
        try:
            iyzico_response = requests.post(
                "https://api.iyzipay.com/v2/subscription/checkoutform/initialize",
                headers=headers,
                json=iyzico_payload,
            )
            iyzico_response_data = iyzico_response.json()
            print(f"✅ İyzico yanıtı (monthly): {iyzico_response_data}")
            token = iyzico_response_data.get("token")
        except Exception as e:
            print(f"❌ İyzico API isteğinde hata: {e}")
            logging.error(f"İyzico API isteğinde hata: {e}")
            return JsonResponse(
                {"success": False, "msg": "Ödeme sistemi ile bağlantı kurulamadı."},
                status=500
            )
    
    elif billing_cycle.lower() == "yearly":
        print("🔄 Yıllık abonelik işlemi başlatılıyor")
        start_date = datetime.now()
        end_date = start_date + relativedelta(years=1)
        client_host = request.META.get("REMOTE_ADDR", "0.0.0.0")
        
        payload = {
            "locale": "tr",
            "price": price,
            "paymentGroup": "SUBSCRIPTION",
            "buyer": {
                "id": str(user_id) if user_id else "guest",
                "name": name,
                "surname": surname,
                "identityNumber": identity_num,
                "email": email,
                "registrationAddress": f"{address_field}, {city}, {country}",
                "city": city,
                "country": country,
                "ip": client_host
            },
            "billingAddress": {
                "address": f"{address_field}, {city}, {country}",
                "contactName": full_name,
                "city": city,
                "country": country
            },
            "basketItems": [
                {
                    "id": "123",
                    "price": str(price),
                    "name": selected_plan,
                    "category1": "Plans",
                    "itemType": "VIRTUAL"
                }
            ],
            "callbackUrl": "https://llmwizard.com/api/payment_status/",
            "currency": "USD",
            "paidPrice": "price"
        }
        
        x_iyzi_rnd = str(int(time.time() * 1000))
        uri = "/payment/iyzipos/checkoutform/initialize/auth/ecom"
        authorization_header = generate_authorization_header(payload, x_iyzi_rnd, uri)
        
        headers = {
            "Content-Type": "application/json",
            "Authorization": authorization_header,
            "x-iyzi-rnd": x_iyzi_rnd,
        }
        
        try:
            response = requests.post(
                "https://api.iyzipay.com/payment/iyzipos/checkoutform/initialize/auth/ecom",
                headers=headers,
                json=payload
            )
            iyzico_response_data = response.json()
            print(f"✅ İyzico yanıtı (yearly): {iyzico_response_data}")
            token = iyzico_response_data.get("token")
        except Exception as e:
            print(f"❌ İyzico API isteğinde hata (yearly): {e}")
            logging.error(f"İyzico API isteğinde hata: {e}")
            return JsonResponse(
                {"success": False, "msg": "Ödeme sistemi ile bağlantı kurulamadı."},
                status=500
            )
    
    else:
        print("❌ Bilinmeyen faturalandırma periyodu!")
        return JsonResponse(
            {"success": False, "msg": "Bilinmeyen faturalandırma periyodu."},
            status=400
        )
    
    try:
        token_uuid = uuid.UUID(token)
        print(f"✅ UUID formatı doğru: {token_uuid}")
        logging.info("Submit_subscription: token UUID parse edildi: %s", token_uuid)
    except Exception as e:
        print(f"❌ Geçersiz token formatı: {token} — {e}")
        logging.warning("Submit_subscription: geçersiz token formatı: %s — %s", token, e)
        return JsonResponse(
            {"success": False, "msg": "Geçersiz token formatı."},
            status=400
        )
    
    try:
        subscriber = SubscriberInfo.objects.create(
            user_id          = user_id if user_id else None,
            full_name        = full_name,
            address          = f"{address_field}, {city}, {country}",
            phone            = phone,
            subscription_plan_name  = selected_plan,
            subscription_plan_price = decimal.Decimal(price),
            subscription_type       = billing_cycle,
            billing_info     = json.dumps(iyzico_response_data),
            tax_id           = tax_id,
            coupon_code      = coupon_code,
            hear_about_us    = social_media,
            agree_to_terms   = True,
            start_date       = start_date,
            end_date         = end_date,
            credits          = credits,
            pending          = True,
            tckn             = identity_num,
            uuid_id          = token_uuid
        )
        print(f"✅ Veritabanına kaydedildi: {subscriber}")
    except Exception as e:
        print(f"❌ Veritabanı hatası: {e}")
        logging.error(f"Veritabanı hatası: {e}")
        return JsonResponse({"success": False, "msg": "Veritabanı hatası."}, status=500)
    
    print("🎉 Abonelik işlemi tamamlandı. Yanıt dönülüyor.")
    return JsonResponse(iyzico_response_data)


@csrf_exempt
def payment_status(request):
    logging.info("payment_status çağrıldı, method: %s", request.method)
    try:
        # Body'den token'ı al
        body = request.body
        logging.info("Gelen raw body: %s", body)
        data = urllib.parse.parse_qs(body.decode("utf-8"))
        token = data.get("token", [None])[0]
        logging.info("Parse edilen token: %s", token)

        if not token:
            logging.warning("Token bulunamadı, 400 dönülecek")
            return JsonResponse({"detail": "Token not found"}, status=400)

        # Token UUID olarak parse edilmeli
        try:
            token_uuid = uuid.UUID(token)
            logging.info("Token geçerli UUID olarak parse edildi: %s", token_uuid)
        except (ValueError, TypeError) as e:
            logging.warning("Geçersiz UUID token: %s — %s", token, e)
            return JsonResponse({"detail": "Invalid token format"}, status=400)

        # Subscription kaydını çek (token üzerinden)
        try:
            subscription = SubscriberInfo.objects.get(uuid_id=token_uuid)
            logging.info("Subscription bulundu: id=%s, user_id=%s", subscription.id, subscription.user_id)
        except SubscriberInfo.DoesNotExist:
            logging.warning("Subscription bulunamadı, failure")
            return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")

        subscription_type = subscription.subscription_type.lower()
        start_date = timezone.now()
        credit_reset_date = (start_date + timedelta(days=30)).strftime("%Y-%m-%d")

        # IyziCo header ve auth
        x_iyzi_rnd = str(int(time.time() * 1000))

        if subscription_type == "yearly":
            # Tek çekim ödeme kontrolü
            iyzi_url = "https://api.iyzipay.com/payment/iyzipos/checkoutform/auth/ecom/detail"
            uri_path = "/payment/iyzipos/checkoutform/auth/ecom/detail"
            iyzi_payload = {
                "locale": "tr",
                "conversationId": str(token_uuid),
                "token": str(token)
            }
            authorization_header = generate_authorization_header(iyzi_payload, x_iyzi_rnd, uri_path)
            headers = {
                "Content-Type": "application/json",
                "Authorization": authorization_header,
                "x-iyzi-rnd": x_iyzi_rnd
            }
            response = requests.post(iyzi_url, headers=headers, json=iyzi_payload)
        else:
            # Aylık abonelik kontrolü
            iyzi_url = f"https://api.iyzipay.com/v2/subscription/checkoutform/{token}"
            uri_path = f"/v2/subscription/checkoutform/{token}"
            authorization_header = generate_authorization_header1(x_iyzi_rnd, uri_path)
            headers = {
                "Content-Type": "application/json",
                "Authorization": authorization_header,
                "x-iyzi-rnd": x_iyzi_rnd
            }
            response = requests.get(iyzi_url, headers=headers)

        response_data = response.json()
        logging.info("IyziCo yanıt kodu: %s, veri: %s", response.status_code, response_data)

        if response.status_code == 200 and response_data.get("status") == "success":
            if subscription_type == "monthly":
                referenceCode = response_data['data']['referenceCode']
                customerReferenceCode = response_data['data']['customerReferenceCode']
            else:
                referenceCode = response_data.get('referenceCode')
                customerReferenceCode = response_data.get('customerReferenceCode', '')

            try:
                user = Users.objects.get(id=subscription.user_id)
                logging.info("Kullanıcı güncelleniyor: user_id=%s", user.id)

                user.credits = int(subscription.credits)
                user.subscription_period = subscription.subscription_type
                user.subscription_plan = subscription.subscription_plan_name
                user.subscription_start_date = start_date
                user.subscription_end_date = None
                user.credit_reset_date = credit_reset_date
                user.subscription_status = "active"
                user.reference_code = referenceCode
                user.customer_reference_code = customerReferenceCode
                if hasattr(user, "mobile_credits"):
                    user.mobile_credits = 0
                user.save()
                logging.info("Kullanıcı başarıyla güncellendi: user_id=%s", user.id)

                """ try:
                    if user and user.phone and user.phone.startswith("+90"):
                        subject = "Aboneliğiniz Başarıyla Başladı 🎉"
                        email_content = render_to_string("mail/subscription_success_tr.html", {
                            "user": user,
                            "plan": subscription.subscription_plan_name,
                            "billing_cycle": subscription.subscription_type,
                            "start_date": subscription.start_date.strftime("%d.%m.%Y"),
                            "price": subscription.subscription_plan_price
                        })
                        send_mail(
                            subject,
                            message='',  # opsiyonel düz metin
                            from_email="noreply.llmwizard@llmwizard.com",
                            recipient_list=[user.email],
                            fail_silently=False,
                            html_message=email_content
                        )
                        logging.info("Türk kullanıcıya abonelik başarı maili gönderildi: %s", user.email)
                except Exception as mail_err:
                    logging.error("Mail gönderilirken hata oluştu: %s", mail_err) """
            except Users.DoesNotExist:
                logging.warning("Users tablosunda user bulunamadı: id=%s", subscription.user_id)
                return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")

            subscription.pending = False
            subscription.save()
            logging.info("Subscription pending False yapıldı: subscription_id=%s", subscription.id)

            if subscription_type == "yearly":
                print("✅ Yıllık ödeme başarılı, fatura oluşturma işlemi tetikleniyor.")
                try:
                    # Senkron bir fonksiyondan asenkron fatura fonksiyonunu çalıştırıyoruz.
                    # asyncio.run() tüm async işlemleri bizim için yönetir.
                    asyncio.run(generate_and_send_invoice(user, subscription))
                    print("🟢 Yıllık fatura başarıyla kesildi.")
                except Exception as invoice_error:
                    # Fatura hatası ana akışı engellemesin, çünkü ödeme başarılı oldu.
                    # Sadece hatayı loglayıp yolumuza devam ediyoruz.
                    logging.error(f"Yıllık ödeme sonrası fatura kesilirken hata oluştu: {invoice_error}", exc_info=True)
                    print(f"❌ Yıllık ödeme fatura hatası: {invoice_error}")
            return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=success")

        else:
            logging.warning("IyziCo ödeme başarısız veya status success değil")
            print("❌ Failure Sebebi: IyziCo status success değil veya HTTP kodu 200 değil")
            print(f"↪️ IyziCo status: {response_data.get('status')}, HTTP status: {response.status_code}")
            print(f"↪️ Full IyziCo response: {response_data}")
            return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")

    except Exception as e:
        logging.exception("payment_status view'inde genel hata: %s", e)
        print(f"❌ Failure Sebebi: Genel hata - {e}")
        return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")
    
async def generate_and_send_invoice(user, subscriber):
    """
    Verilen kullanıcı ve abonelik bilgileriyle Paraşüt'te fatura oluşturur,
    e-arşiv belgesini hazırlar ve kullanıcıya e-posta ile gönderir.
    """
    print(f"🧾 Fatura kesme işlemi başlatılıyor... Kullanıcı: {user.email}, Plan: {subscriber.subscription_plan_name}")
    try:
        access_token = await get_access_token()
        print("✅ Parasut token alındı")

        address_parts = [part.strip() for part in subscriber.address.split(",")]
        country = address_parts[-1] if len(address_parts) >= 1 else ""
        city = address_parts[-2] if len(address_parts) >= 2 else ""
        address_field = ", ".join(address_parts[:-2]) if len(address_parts) > 2 else ""

        if not user.customer_id:
            print("👥 Yeni müşteri oluşturuluyor")
            customer_id = await create_customer(access_token, subscriber, address_field, city, user)
            user.customer_id = customer_id
            await save_user(user) # async save
            print(f"✅ Müşteri oluşturuldu: {customer_id}")
        else:
            customer_id = user.customer_id
            print(f"ℹ️ Mevcut müşteri ID: {customer_id}")

        invoice_id = await create_invoice(access_token, customer_id, user, subscriber.subscription_plan_name, subscriber.subscription_plan_price, subscriber.subscription_type, country)
        print(f"✅ Fatura oluşturuldu: {invoice_id}")

        job_id = await create_e_archive(access_token, invoice_id)
        await wait_for_job(access_token, job_id)
        e_id = await get_e_archive_id(access_token, invoice_id)
        pdf_bytes = await download_e_archive_pdf(access_token, e_id)
        print("✅ PDF indirildi")

        if country.lower().strip() in ["turkey", "türkiye", "tr"]:
            await send_invoice_email(
                to=user.email,
                subject="LLMWizard Abonelik Faturanız",
                body="Merhaba, e-Arşiv faturanız ekte sunulmuştur.\nİyi günler dileriz.",
                pdf_bytes=pdf_bytes,
                filename=f"llmwizard_fatura_{invoice_id}.pdf"
            )
            print("📧 Fatura maili gönderildi")
        
        user.last_fatura_date = timezone.now().date()
        await save_user(user) # async save
        print("🟢 Kullanıcı 'last_fatura_date' güncellendi")

    except Exception as e:
        logging.error(f"FATURA OLUŞTURMA HATASI (Kullanıcı: {user.id}): {e}", exc_info=True)
        print(f"❌ FATURA OLUŞTURMA HATASI: {e}")
        # Hata fırlatarak asyncio.run'ın bunu yakalamasını sağlıyoruz
        raise

from app.parasut.parasut import (
    get_access_token,
    create_customer,
    create_invoice,
    create_e_archive,
    wait_for_job,
    get_e_archive_id,
    download_e_archive_pdf
)
import asyncio


from asgiref.sync import sync_to_async

@sync_to_async
def get_user_by_reference_code(reference_code):
    """Verilen referans kodu ile kullanıcıyı çeker."""
    try:
        return Users.objects.get(reference_code=reference_code)
    except Users.DoesNotExist:
        return None

@sync_to_async
def get_subscriber_by_token(token):
    """Verilen token (UUID) ile abonelik bilgisini çeker."""
    try:
        return SubscriberInfo.objects.get(uuid_id=token)
    except SubscriberInfo.DoesNotExist:
        return None

@sync_to_async
def save_user(user_instance):
    """Kullanıcı nesnesini veritabanına kaydeder."""
    user_instance.save()


# --- Düzeltilmiş Webhook View ---

@csrf_exempt
def iyzico_webhook(request):
    async def handle():
        try:
            print("🔁 Webhook handler başladı")
            if request.method != "POST":
                print("⛔ Sadece POST isteği kabul ediliyor")
                return JsonResponse({"status": "failure", "message": "Only POST allowed"}, status=405)

            data = json.loads(request.body)
            logging.info(f"🔄 Webhook data received: {data}")
            print(f"📩 Gelen veri: {data}")

            token = data.get("token")
            event_type = data.get("iyziEventType")
            status = data.get("status")

            if not token:
                print("❗ Token eksik")
                return JsonResponse({"status": "failure", "message": "Missing token"}, status=400)

            print(f"🔍 Token ile referans kodu aranıyor: {token}")
            x_iyzi_rnd = str(int(time.time() * 1000))
            uri = f"/v2/subscription/checkoutform/{token}"
            authorization_header = generate_authorization_header1(x_iyzi_rnd, uri)
            headers = {
                "Content-Type": "application/json",
                "Authorization": authorization_header,
                "x-iyzi-rnd": x_iyzi_rnd
            }
            # Not: 'requests' senkrondur. Asenkron bir HTTP client (httpx, aiohttp) kullanmak daha verimli olur,
            # ama şimdilik bu şekilde çalışır.
            response = requests.get(f"https://api.iyzipay.com{uri}", headers=headers)
            print(f"🔁 Iyzico yanıt kodu: {response.status_code}")
            
            if response.status_code != 200:
                print("❌ Referans kodu alınamadı")
                return JsonResponse({"status": "failure", "message": "Could not retrieve subscription data"})
                
            response_json = response.json()
            reference_code = response_json.get("data", {}).get("referenceCode")

            if not reference_code:
                print("❗ Referans kodu bulunamadı")
                return JsonResponse({"status": "failure", "message": "Reference code not found"}, status=400)

            print(f"👤 Kullanıcı aranıyor: {reference_code}")
            user = await get_user_by_reference_code(reference_code)
            if not user:
                print("❌ Kullanıcı bulunamadı")
                logging.error(f"❌ Kullanıcı bulunamadı: {reference_code}")
                return JsonResponse({"status": "failure", "message": "User not found"}, status=404)

            if user.last_fatura_date and user.last_fatura_date == timezone.now().date():
                print("🔁 Bugün zaten fatura kesilmiş")
                return JsonResponse({"status": "success", "message": "Fatura bugün zaten kesildi"}) # Hata yerine success dönmek daha iyi olabilir.

            if status == "SUCCESS" or event_type == "subscription.order.success":
                print("🧾 Fatura kesme işlemi başlatılıyor...")
                
                subscriber = await get_subscriber_by_token(token)
                if not subscriber:
                    print(f"❌ Abone bilgisi bulunamadı: token={token}")
                    return JsonResponse({"status": "failure", "message": "Subscriber info not found"}, status=404)

                access_token = await get_access_token()
                print("✅ Parasut token alındı")
                
                address_parts = [part.strip() for part in subscriber.address.split(",")]
                country = address_parts[-1] if len(address_parts) >= 1 else ""
                city = address_parts[-2] if len(address_parts) >= 2 else ""
                address_field = ", ".join(address_parts[:-2]) if len(address_parts) > 2 else ""

                if not user.customer_id:
                    print("👥 Yeni müşteri oluşturuluyor")
                    customer_id = await create_customer(access_token, subscriber, address_field, city, user)
                    user.customer_id = customer_id
                    await save_user(user) # user.save() yerine
                    print(f"✅ Müşteri oluşturuldu: {customer_id}")
                else:
                    customer_id = user.customer_id
                    print(f"ℹ️ Mevcut müşteri ID: {customer_id}")

                invoice_id = await create_invoice(access_token, customer_id, user, user.subscription_plan, subscriber.subscription_plan_price, subscriber.subscription_type, country)
                print(f"✅ Fatura oluşturuldu: {invoice_id}")

                job_id = await create_e_archive(access_token, invoice_id)
                print(f"📦 e-Arşiv job başlatıldı: {job_id}")
                await wait_for_job(access_token, job_id)
                print("✅ e-Arşiv job tamamlandı")

                e_id = await get_e_archive_id(access_token, invoice_id)
                print(f"📄 e-Arşiv ID bulundu: {e_id}")
                pdf_bytes = await download_e_archive_pdf(access_token, e_id)
                print("✅ PDF indirildi")

                if country in ["turkey", "türkiye"]:
                    await send_invoice_email(
                        to=user.email,
                        subject="LLMWizard Abonelik Faturanız",
                        body="Merhaba, e-Arşiv faturanız ekte sunulmuştur.\nİyi günler dileriz.",
                        pdf_bytes=pdf_bytes,
                        filename=f"llmwizard_fatura_{invoice_id}.pdf"
                    )
                    print("📧 Mail gönderildi")
                else:
                    print("🌍 Yabancı ülke — fatura maili gönderilmiyor (sadece sistemde saklanıyor)")

                user.last_fatura_date = timezone.now().date()
                await save_user(user) # user.save() yerine
                print("🟢 Kullanıcı güncellendi")

                return JsonResponse({"status": "success", "message": "Fatura başarıyla oluşturuldu"})
            else:
                print("ℹ️ Fatura oluşturulmadı, işlem tipi desteklenmiyor")
                return JsonResponse({"status": "noop", "message": "No action taken"})

        except Exception as e:
            logging.exception("⚠️ Webhook işlenirken hata oluştu")
            print(f"❌ Hata: {str(e)}")
            return JsonResponse({"status": "failure", "message": str(e)}, status=500)

    # Django 3.1+ ve Channels kullanıyorsanız, view'ı async olarak tanımlayabilirsiniz.
    # Eğer daha eski bir sürümdeyseniz veya standart WSGI kullanıyorsanız asyncio.run() gereklidir.
    return asyncio.run(handle())
    
from asgiref.sync import sync_to_async

from django.core.mail import EmailMessage
async def send_invoice_email(to, subject, body, pdf_bytes, filename="fatura.pdf"):
    email = EmailMessage(
        subject=subject,
        body=body,
        from_email="noreply.llmwizard@llmwizard.com",
        to=[to],
    )
    email.attach(filename, pdf_bytes, "application/pdf")
    await sync_to_async(email.send)(fail_silently=False)
@csrf_exempt
def submit_subscription_ek(request):
    if request.method != "POST":
        return JsonResponse({"success": False, "msg": "Sadece POST metodu desteklenmektedir."}, status=405)

    try:
        data = json.loads(request.body)
        print("📥 Gelen veri:", data)

        required_fields = ["userId", "token"]
        eksik = [field for field in required_fields if not data.get(field)]
        if eksik:
            return JsonResponse({"success": False, "msg": f"Aşağıdaki alanlar eksik: {', '.join(eksik)}"}, status=400)

        user_id = data["userId"]
        tokens = int(str(data["token"]).replace(",", "").strip())

        price_mapping = {
            1000: 7,
            3000: 18,
            8000: 40,
            20000: 90,
            50000: 200
        }

        if tokens not in price_mapping:
            return JsonResponse({"success": False, "msg": f"Geçersiz token değeri: {tokens}"}, status=400)

        amount = price_mapping[tokens]
        user = Users.objects.get(id=user_id)
        email = user.email

        client_host = request.META.get("REMOTE_ADDR", "0.0.0.0")
        x_iyzi_rnd = str(int(time.time() * 1000))
        uri = "/payment/iyzipos/checkoutform/initialize/auth/ecom"

        user_id       = data.get("userId")
        name          = data.get("name")
        surname       = data.get("surname")
        identity_num  = data.get("identityNumber")
        address_field = data.get("address")
        city          = data.get("city")
        country       = data.get("country")
        phone         = data.get("phone")
        tax_id        = data.get("taxId")        # İsteğe bağlı
        coupon_code   = data.get("couponCode")   # İsteğe bağlı
        social_media  = data.get("socialMedia")
        billing_cycle = data.get("billingCycle")
        payload = {
            "locale": "en",
            "price": amount,
            "paidPrice": amount,
            "currency": "USD",
            "paymentGroup": "PRODUCT",
            "callbackUrl": "https://llmwizard.com/api/payment_status_ek/",
            "buyer": {
                "id": str(user_id),
                "name": name,
                "surname": surname,
                "email": email,
                "identityNumber": identity_num or "11111111111",
                "registrationAddress": address_field or "Unknown",
                "city": city or "Unknown",
                "country": country or "Unknown",
                "ip": client_host
            },
            "billingAddress": {
                "contactName": f"{name} {surname}",
                "city": city,
                "country": country,
                "address": address_field or "Unknown"
            },
            "basketItems": [
                {
                    "id": "extra_payment",
                    "price": str(amount),
                    "name": f"{tokens} AI Credits",
                    "category1": "Extra",
                    "itemType": "VIRTUAL"
                }
            ]
        }
        #str(amount)
        print("📦 Gönderilen payload:", json.dumps(payload, indent=2, ensure_ascii=False))

        authorization_header = generate_authorization_header(payload, x_iyzi_rnd, uri)
        headers = {
            "Content-Type": "application/json",
            "Authorization": authorization_header,
            "x-iyzi-rnd": x_iyzi_rnd,
        }

        response = requests.post(
            "https://api.iyzipay.com/payment/iyzipos/checkoutform/initialize/auth/ecom",
            headers=headers,
            json=payload
        )

        iyzico_response_data = response.json()
        print(iyzico_response_data)
        token = iyzico_response_data.get("token")

        # ✅ UUID formatı doğrulama ve veritabanı kaydı
        try:
            token_uuid = uuid.UUID(token)
        except Exception:
            return JsonResponse({"success": False, "msg": "Geçersiz ödeme token'ı."}, status=400)

        now = datetime.now()
        end_date = now + timedelta(days=365)

        SubscriberInfo.objects.create(
            user_id=user_id,
            full_name=f"{name} {surname}",
            address=f"{address_field}, {city}, {country}",
            phone=phone,
            subscription_plan_name=f"EK {tokens} Token",
            subscription_plan_price=decimal.Decimal(amount),
            subscription_type="one-time",
            billing_info=json.dumps(iyzico_response_data),
            tax_id=tax_id,
            coupon_code=coupon_code,
            hear_about_us=social_media,
            agree_to_terms=True,
            start_date=now,
            end_date=end_date,
            credits=tokens,
            pending=True,
            tckn=identity_num,
            uuid_id=token_uuid
        )

        return JsonResponse(iyzico_response_data)

    except Users.DoesNotExist:
        return JsonResponse({"success": False, "msg": "Kullanıcı bulunamadı."}, status=404)

    except Exception as e:
        print(e)
        logging.exception("submit_subscription_ek içinde hata:")
        return JsonResponse({"success": False, "msg": f"İç hata: {str(e)}"}, status=500)

@csrf_exempt
def payment_status_ek(request):
    print("📩 payment_status_ek çağrıldı, method:", request.method)

    try:
        body = request.body
        data = urllib.parse.parse_qs(body.decode("utf-8"))
        token = data.get("token", [None])[0]

        if not token:
            print("❌ Token bulunamadı!")
            return JsonResponse({"detail": "Token bulunamadı"}, status=400)

        print(f"🎫 Alınan token: {token}")

        x_iyzi_rnd = str(int(time.time() * 1000))
        uri = "/payment/iyzipos/checkoutform/auth/ecom/detail"

        payload = {
            "token": token
        }

        # 🛡️ İmza oluşturma (POST olduğu için payload kullanılır!)
        authorization_header = generate_authorization_header(payload, x_iyzi_rnd, uri)

        headers = {
            "Content-Type": "application/json",
            "Authorization": authorization_header,
            "x-iyzi-rnd": x_iyzi_rnd,
        }

        # ✅ API'ye POST isteği gönder
        iyzi_url = "https://api.iyzipay.com/payment/iyzipos/checkoutform/auth/ecom/detail"
        response = requests.post(iyzi_url, headers=headers, json=payload)
        response_data = response.json()

        print("🧾 İyzico yanıtı:", json.dumps(response_data, indent=2, ensure_ascii=False))

        if response_data.get("status") == "success":
            try:
                token_uuid = uuid.UUID(token)
            except Exception:
                print(f"❗ Geçersiz UUID formatı: {token}")
                return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")

            try:
                subscriber = SubscriberInfo.objects.get(uuid_id=token_uuid)
                print(f"👤 Abonelik bulundu: {subscriber}")
            except SubscriberInfo.DoesNotExist:
                print(f"❌ Abonelik kaydı bulunamadı. token: {token}")
                return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")

            try:
                user = Users.objects.get(id=subscriber.user_id)
                print(f"✅ Kullanıcı bulundu: ID {user.id}, Email: {user.email}")
            except Users.DoesNotExist:
                print(f"❌ Kullanıcı bulunamadı. ID: {subscriber.user_id}")
                return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")
            
            added_credits = subscriber.credits or 0
            today = datetime.now().date()
            extra_duration = relativedelta(months=1)

            if user.extra_package_end_date and user.extra_package_end_date.date() >= today:
                new_extra_end = user.extra_package_end_date + extra_duration
            else:
                new_extra_end = today + extra_duration

            user.credits = (user.credits or 0) + added_credits
            user.extra_package_end_date = new_extra_end
            user.save()

            subscriber.pending = False
            subscriber.save()

            print(f"💳 {added_credits} kredi yüklendi, abonelik aktif.")
            try:
                # Senkron bir fonksiyondan asenkron fatura fonksiyonunu çalıştırıyoruz.
                asyncio.run(generate_and_send_invoice(user, subscriber))
                print("🟢 Ek paket faturası başarıyla oluşturuldu.")
            except Exception as invoice_error:
                # Fatura hatası ana akışı engellemesin, çünkü ödeme başarılı oldu.
                # Sadece hatayı loglayıp yolumuza devam ediyoruz.
                logging.error(f"Ek paket ödemesi sonrası fatura kesilirken hata oluştu (Kullanıcı: {user.id}): {invoice_error}", exc_info=True)
                print(f"❌ Ek paket fatura hatası: {invoice_error}")
            return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=success")

        else:
            print("❌ Ödeme başarısız.")
            return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")

    except Exception as e:
        print("💥 payment_status_ek hata:", str(e))
        return HttpResponseRedirect("https://www.llmwizard.com/odeme-sonucu?status=failure")
        
        
@csrf_exempt
def cancel_subscription(request):
    if request.method != "POST":
        return JsonResponse({
            "success": False,
            "message": "Sadece POST metodu desteklenmektedir."
        }, status=405)
    try:
        data = json.loads(request.body)
        user_id = data.get("userId")
        if not user_id:
            return JsonResponse({"success": False, "message": "User id not provided"}, status=400)

        try:
            user = Users.objects.get(id=user_id)
        except Users.DoesNotExist:
            return JsonResponse({"success": False, "message": "User not found"}, status=404)

        subscription_reference_code = user.reference_code
        credit_reset_date = user.credit_reset_date
        logging.info(f"credit_reset_date: {credit_reset_date}")

        if not subscription_reference_code:
            return JsonResponse({
                "success": False,
                "message": "Subscription reference code not found"
            }, status=400)

        # Payload hazırlığı
        payload = {
            "locale": "EN",
            "conversationId": "100929469",
            "subscriptionReferenceCode": str(subscription_reference_code),
        }

        # Authorization header oluşturulması
        x_iyzi_rnd = str(int(time.time() * 1000))
        uri = f"/v2/subscription/subscriptions/{subscription_reference_code}/cancel"
        authorization_header = generate_authorization_header(payload, x_iyzi_rnd, uri)

        headers = {
            "Content-Type": "application/json",
            "Authorization": authorization_header,
            "x-iyzi-rnd": x_iyzi_rnd,
        }

        # İyzico abonelik iptal isteği
        url = f"https://api.iyzipay.com/v2/subscription/subscriptions/{subscription_reference_code}/cancel"
        response = requests.post(url, headers=headers, json=payload)
        response_data = response.json()
        print(response_data)
        if response_data.get("status") == "success":
            # Kullanıcının abonelik bilgilerini güncelliyoruz:
            user.subscription_plan = "Free Plan"
            user.subscription_end_date = credit_reset_date  # Kredi reset tarihi, sonlandırma tarihi olarak kullanılıyor.
            user.subscription_status = "Cancelled"
            user.save()

            return JsonResponse({
                "message": "Aboneliğiniz sonlandırılmıştır",
                "success": True
            })
        else:
            return JsonResponse({
                "message": "Hata",
                "success": False,
                "details": response_data
            })

    except Exception as e:
        logging.exception("Subscription cancel işlemi sırasında hata oluştu:")
        return JsonResponse({"error": str(e)})

@csrf_exempt
def get_agents(request):
    if request.method == "GET":
        try:
            # URL üzerinden user_id'yi al
            """ user_id = request.GET.get("user_id")
            print(f"User ID: {user_id}")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400) """
            
            # Token kontrolü
            """ token_check = check_access_token(request, user_id)
            if token_check:  # Eğer token kontrolü başarısızsa
                return token_check
            """
            # Agent koleksiyonundaki tüm verileri çek
            agents_cursor = agent.find({})
            
            agents = []
            for agent_item in agents_cursor:
                # ObjectId'yi string'e çeviriyoruz
                agent_item["_id"] = str(agent_item["_id"])
                agents.append(agent_item)
            
            return JsonResponse({"success": True, "agents": agents})
        
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    
    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def set_agents(request):
    if request.method == "POST":
        try:
            # URL üzerinden user_id ve agent parametrelerini alıyoruz
            user_id = request.GET.get("user_id")
            agent_id = request.GET.get("agent")
            print(f"User ID: {user_id}, Agent: {agent_id}")
            
            if not user_id or not agent_id:
                return JsonResponse({"success": False, "msg": "User ID veya agent eksik"}, status=400)
            
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check
            
            # Aynı kombinasyonda kayıt var mı kontrol ediyoruz
            existing_doc = user_agents.find_one({"user_id": user_id, "agent": agent_id})
            if existing_doc:
                return JsonResponse({"success": True, "msg": "Bu agent zaten kaydedilmiş."})
            
            # Yeni kayıt oluşturulacak doküman
            new_doc = {"user_id": user_id, "agent": agent_id}
            
            # MongoDB'deki user_agents koleksiyonuna dokümanı ekliyoruz
            result = user_agents.insert_one(new_doc)
            
            return JsonResponse({
                "success": True, 
                "msg": "Agent başarıyla kaydedildi.", 
                "inserted_id": str(result.inserted_id)
            })
        
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    
    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
@csrf_exempt
def delete_user_agent(request):
    if request.method == "POST":
        try:
            # URL üzerinden user_id ve agent parametrelerini alıyoruz
            user_id = request.GET.get("user_id")
            agent_id = request.GET.get("agent")
            print(f"User ID: {user_id}, Agent: {agent_id}")
            
            if not user_id or not agent_id:
                return JsonResponse({"success": False, "msg": "User ID veya agent eksik"}, status=400)
            
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check
            
            
            result = user_agents.delete_one({"user_id": user_id, "agent": agent_id})
            
            if result.deleted_count > 0:
                return JsonResponse({"success": True, "msg": "Agent başarıyla silindi."})
            else:
                return JsonResponse({"success": False, "msg": "Silme işlemi başarısız oldu."}, status=500)
        
        
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    
    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def get_user_agents(request):
    if request.method == "GET":
        try:
            # URL üzerinden user_id değerini alıyoruz
            user_id = request.GET.get("user_id")
            print(f"User ID: {user_id}")
            
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)
            
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check
            
            # user_agents koleksiyonundan ilgili kayıtları çekiyoruz
            user_agents_cursor = user_agents.find({"user_id": user_id})
            agents_details = []
            
            # Her bir user_agent kaydı için agent ve special_agents koleksiyonlarından detayları getiriyoruz
            for ua in user_agents_cursor:
                agent_id = ua.get("agent")
                if agent_id:
                    combined_doc = {}
                    
                    try:
                        # agent koleksiyonundan ilgili agent dökümanını çekiyoruz
                        agent_doc = agent.find_one({"_id": ObjectId(agent_id)})
                        if agent_doc:
                            agent_doc["_id"] = str(agent_doc["_id"])
                            combined_doc.update(agent_doc)
                    except Exception as conv_err:
                        print(f"Agent ID dönüşüm hatası (agent koleksiyonu): {conv_err}")
                    
                    try:
                        # special_agents koleksiyonundan ilgili agent dökümanını çekiyoruz
                        special_agent_doc = special_agents.find_one({"_id": ObjectId(agent_id)})
                        if special_agent_doc:
                            special_agent_doc["_id"] = str(special_agent_doc["_id"])
                            combined_doc.update(special_agent_doc)
                    except Exception as conv_err:
                        print(f"Agent ID dönüşüm hatası (special_agents koleksiyonu): {conv_err}")
                    
                    if combined_doc:
                        agents_details.append(combined_doc)
            
            return JsonResponse({"success": True, "agents": agents_details})
        
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    
    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)


from azure.storage.blob import BlobServiceClient

# Azure bağlantı ayarları
AZURE_STORAGE_CONNECTION_STRING = "DefaultEndpointsProtocol=https;AccountName=bucketevolve;AccountKey=/SHVOH5IF3gpi9EllHyPaolHIZ43ymVjF0Kz3Sgsa9CFbRDrlyRSrF7peLdYv/G88h0dxLQQJhI/+AStv0i6Yg==;EndpointSuffix=core.windows.net"
AZURE_CONTAINER_NAME = "dalle-images"

def upload_to_azure_blob(image_data: bytes, blob_name: str) -> str:
    """
    Gelen resim verisini Azure Blob Storage'a yükler.

    :param image_data: Yüklenecek resmin byte formatındaki verisi
    :param blob_name: Blob üzerinde kullanılacak dosya adı (örn. "resim.png")
    :return: Yüklenen blob'un URL'si
    """
    try:
        # BlobServiceClient'ı connection string ile oluşturun
        blob_service_client = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
        
        # Container client'ı alın. Eğer container mevcut değilse oluşturabilirsiniz.
        container_client = blob_service_client.get_container_client(AZURE_CONTAINER_NAME)
        if not container_client.exists():
            container_client.create_container()

        # Blob client'ı oluşturun ve veriyi yükleyin.
        blob_client = container_client.get_blob_client(blob_name)
        blob_client.upload_blob(image_data, overwrite=True)

        # Yüklenen blob'un URL'sini döndürün.
        return blob_client.url

    except Exception as e:
        print(f"Error uploading to Azure Blob: {e}")
        raise

import openai
from openai import AzureOpenAI
# Azure OpenAI ayarlarını yapalım:
openai.api_type = "azure"
openai.api_base = "https://hukuk.openai.azure.com/"         # Endpoint URL’niz
openai.api_version = "2024-05-01-preview"                    # GPT-4o API versiyonu
openai.api_key = "9adefde8fc694881b57ad941176c4c49"          # GPT-4o API anahtarınız
client = AzureOpenAI(
    api_key="9adefde8fc694881b57ad941176c4c49",
    azure_endpoint="https://hukuk.openai.azure.com/",  # Azure portalında yazıyor
    api_version="2024-05-01-preview"  # Azure'da model oluştururken seçtiğin versiyon
)
def translate_fields(fields: dict) -> dict:
    """
    Verilen sözlükteki metin alanlarını Türkçeden İngilizceye toplu olarak çevirir.
    GPT-4o modeli için uygun API bilgilerini kullanır.
    """
    prompt = (
        "You are a translation engine. Your task is to translate the following JSON fields from Turkish to English. "
        "Return only a valid JSON object with the same keys and translated values. Do not include any additional commentary or explanations.\n\n"
        "Input JSON:\n"
        f"{json.dumps(fields, ensure_ascii=False, indent=2)}"
    )

    try:
        response =client.chat.completions.create(
            model="gpt4o",  # Azure’da oluşturduğunuz GPT-4o deployment name
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Sadece geçerli JSON nesnesi döndürün, hiçbir ek açıklama, yorum veya formatlama (örneğin ``` gibi) eklemeyin. "
                        "Yanıtınız tam olarak aşağıdaki örnekteki formatta olsun:\n\n"
                        "{\n"
                        "  \"title\": \"Retrieval Augmented Generation in Artificial Intelligence\",\n"
                        "  \"url\": \"retrieval-augmented-generation-in-artificial-intelligence\",\n"
                        "  \"content\": \"<p><span style=\\\"font-size: 14px\\\">​<br></span></p><p style=\\\"line-height: var(--line-height-b2)\\\"><span style=\\\"font-size: 14px\\\">Retrieval Augmented Generation (RAG) represents a significant advancement in artificial intelligence architecture, combining gen...\",\n"
                        "  \"seo_title\": \"Retrieval Augmented Generation in Artificial Intelligence\",\n"
                        "  \"seo_description\": \"Retrieval Augmented Generation (RAG) represents a significant advancement in AI architecture, combining generative models with dynamic information retrieval systems. This framework overcomes the limitations of static knowledge bases, providing access...\",\n"
                        "  \"seo_keywords\": \"Retrieval Augmented Generation,RAG,Artificial Intelligence\",\n"
                        "  \"summary\": \"Retrieval Augmented Generation (RAG) represents a significant advancement in artificial intelligence, combining generative models with dynamic information retrieval systems. This framework provides access to real-time external data sources and increases the ...\",\n"
                        "  \"categories\": [\n"
                        "    \"RAG,Artificial Intelligence,Technology\"\n"
                        "  ]\n"
                        "}\n\n"
                        "Lütfen yanıtınızda sadece JSON nesnesi bulunsun."
                    )
                },
                {"role": "user", "content": prompt},
            ],
        )
        
        if response and response.choices:
            translated_text = response.choices[0].message.content.strip()
            # Eğer yanıt markdown formatındaysa, ilk ve son satırları kaldır
            if translated_text.startswith("```") and translated_text.endswith("```"):
                lines = translated_text.splitlines()
                if len(lines) >= 3:
                    translated_text = "\n".join(lines[1:-1]).strip()
                else:
                    translated_text = translated_text.strip("```").strip()
            
            try:
                translated_fields = json.loads(translated_text)
            except json.JSONDecodeError as json_err:
                print("Error decoding JSON:", json_err, "Original text:", translated_text)
                return {}
            
            print(translated_text)
            return translated_fields
    except Exception as e:
        print("Translation error:", e)
        return {}
    
    # Hata durumunda, çeviri yapılmamış orijinal değerleri döndürüyoruz.
    

@csrf_exempt
def create_blog(request):
    if request.method == "POST":
        try:
            # Form-data kullanıldığından, JSON yerine request.POST ve request.FILES kullanıyoruz.
            user_id = request.POST.get("user_id")
            url_field = request.POST.get("url")
            print(user_id, url_field)
            if not user_id:
                print("No user_id")
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)
            
            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:  # Token kontrolü başarısızsa
                return token_check

            # Zorunlu alanlar
            title = request.POST.get("title")
            if not title:
                return JsonResponse({"success": False, "msg": "Title eksik"}, status=400)
            
            # Diğer metin alanları
            url_field = request.POST.get("url")
            content = request.POST.get("content")
            seo_title = request.POST.get("seo_title")
            seo_description = request.POST.get("seo_description")
            seo_keywords = request.POST.get("seo_keywords")
            author = request.POST.get("author")
            summary = request.POST.get("summary")
            language = "tr"  # İlk kayıt Türkçe olacak
            
            # 'categories' alanı: Aynı isimle birden fazla değer gönderilebiliyorsa getlist kullanılır.
            categories = request.POST.getlist("categories")
            if not categories:
                # Eğer tek bir kategori gönderiliyorsa, fallback
                category = request.POST.get("categories")
                categories = [category] if category else []
            
            # cover_image dosyasını request.FILES üzerinden alıyoruz.
            cover_image_file = request.FILES.get("cover_image")
            cover_image_url = None
            if cover_image_file:
                # Blob adı için benzersiz bir isim oluşturuyoruz.
                blob_name = f"{uuid.uuid4()}_{cover_image_file.name}"
                # Dosyayı bytes formatında okuyup Azure'a yüklüyoruz.
                image_data = cover_image_file.read()
                cover_image_url = upload_to_azure_blob(image_data, blob_name)
            
            # Türkçe blog kaydını oluşturuyoruz.
            blog_tr = Blogs.objects.create(
                title=title,
                url=url_field,
                cover_image=cover_image_url,
                content=content,
                seo_title=seo_title,
                seo_description=seo_description,
                seo_keywords=seo_keywords,
                author=author,
                summary=summary,
                language=language,
                categories=categories
            )
            
            # Çevrilmesi gereken alanları bir sözlükte topluyoruz.
            fields_to_translate = {
                "title": title,
                "url": url_field,
                "content": content,
                "seo_title": seo_title,
                "seo_description": seo_description,
                "seo_keywords": seo_keywords,
                "summary": summary,
                "categories": categories  # Liste olarak ekliyoruz
            }
            
            # Azure OpenAI kullanarak toplu çeviri yapıyoruz.
            translated_fields = translate_fields(fields_to_translate)
            print(translated_fields)
            # İngilizce blog kaydını oluşturuyoruz (aynı cover_image ve categories kullanılarak).
            blog_en = Blogs.objects.create(
                title=translated_fields.get("title", title),
                url=translated_fields.get("url", url_field),
                cover_image=cover_image_url,
                content=translated_fields.get("content", content),
                seo_title=translated_fields.get("seo_title", seo_title),
                seo_description=translated_fields.get("seo_description", seo_description),
                seo_keywords=translated_fields.get("seo_keywords", seo_keywords),
                author=author,
                summary=translated_fields.get("summary", summary),
                language="en",  # Dil İngilizce
                categories=translated_fields.get("categories", categories)

            )

            return JsonResponse({
                "success": True,
                "msg": "Blog başarıyla oluşturuldu",
                "blog_tr_id": blog_tr.id,
                "blog_en_id": blog_en.id
            }, status=201)
        
        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    
    return JsonResponse({"success": False, "msg": "Geçersiz istek metodu"}, status=405)

@csrf_exempt
def get_blogs(request):
    if request.method == "GET":
        try:
            # Sayfalama parametreleri
            page = request.GET.get("page", 1)
            try:
                page = int(page)
                if page < 1:
                    page = 1
            except ValueError:
                page = 1

            limit = 6  # Sayfa başına 10 kayıt
            offset = (page - 1) * limit

            # Locale parametresi, varsayılan "en"
            locale = request.GET.get("locale")
            print(f"request {request},{locale}" )
            
            
            featuredBlog = None
            try:
                featuredBlog = Blogs.objects.filter(language=locale, id__in=[10, 11]).first()
            except:
                pass
            # İlgili locale'e göre filtreleme
            blogs_qs = Blogs.objects.filter(language=locale).exclude(id__in=[10, 11]).order_by("-created_at")
            total_blogs = blogs_qs.count()
            blogs = blogs_qs[offset:offset+limit]
            total_pages = (total_blogs + limit - 1) // limit  # Yukarı yuvarlama yapar

            blog_list = []
            
            blog_list.append({
                    "id": featuredBlog.id,
                    "title": featuredBlog.title,
                    "url": featuredBlog.url,
                    "cover_image": featuredBlog.cover_image,
                    "content": featuredBlog.content,
                    "seo_title": featuredBlog.seo_title,
                    "seo_description": featuredBlog.seo_description,
                    "seo_keywords": featuredBlog.seo_keywords,
                    "author": featuredBlog.author,
                    "summary": featuredBlog.summary,
                    "language": featuredBlog.language,
                    "categories": featuredBlog.categories,
                    "created_at": featuredBlog.created_at.isoformat() if featuredBlog.created_at else None,
                    "updated_at": featuredBlog.updated_at.isoformat() if featuredBlog.updated_at else None,
                })
            for blog in blogs:
                blog_list.append({
                    "id": blog.id,
                    "title": blog.title,
                    "url": blog.url,
                    "cover_image": blog.cover_image,
                    "content": blog.content,
                    "seo_title": blog.seo_title,
                    "seo_description": blog.seo_description,
                    "seo_keywords": blog.seo_keywords,
                    "author": blog.author,
                    "summary": blog.summary,
                    "language": blog.language,
                    "categories": blog.categories,
                    "created_at": blog.created_at.isoformat() if blog.created_at else None,
                    "updated_at": blog.updated_at.isoformat() if blog.updated_at else None,
                })

            # Sayfalama bilgilerini de döndürüyoruz.
            return JsonResponse({
                "success": True,
                "blogs": blog_list,
                "page": page,
                "limit": limit,
                "total_pages": total_pages,
            }, status=200)

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Geçersiz istek metodu"}, status=405)

@csrf_exempt
def get_blog_by(request):
    if request.method == "GET":
        # URL parametresini alıyoruz.
        url_slug = request.GET.get("url")
        if not url_slug:
            return JsonResponse({"success": False, "msg": "URL parametresi eksik."}, status=400)
        
        try:
            # URL alanına göre blog kaydını getiriyoruz.
            blog = Blogs.objects.get(url=url_slug)
            
            blog_data = {
                "id": blog.id,
                "title": blog.title,
                "url": blog.url,
                "cover_image": blog.cover_image,  # Kapak fotoğrafı URL'si veya adı
                "content": blog.content,
                "seo_title": blog.seo_title,
                "seo_description": blog.seo_description,
                "seo_keywords": blog.seo_keywords,
                "author": blog.author,
                "summary": blog.summary,
                "language": blog.language,
                "categories": blog.categories,  # PostgreSQL ArrayField olarak saklanıyor
                "created_at": blog.created_at.isoformat() if blog.created_at else None,
            }
            return JsonResponse({"success": True, "blog": blog_data}, status=200)
        
        except Blogs.DoesNotExist:
            return JsonResponse({"success": False, "msg": "Blog bulunamadı."}, status=404)
    
    return JsonResponse({"success": False, "msg": "Geçersiz istek metodu."}, status=405)


@csrf_exempt
def delete_blog(request):
    if request.method == "DELETE":
        blog_id = request.GET.get("id")
        user_id = request.GET.get("user_id")
        if not blog_id:
            return JsonResponse({"success": False, "msg": "id parametresi eksik."}, status=400)

        token_check = check_access_token(request, user_id)
        if token_check:  # Eğer token kontrolü başarısızsa
            return token_check
        
        try:
            blog = Blogs.objects.get(id=blog_id)
            blog.delete()
            return JsonResponse({"success": True, "msg": "Blog başarıyla silindi."}, status=200)
        except Blogs.DoesNotExist:
            return JsonResponse({"success": False, "msg": "Blog bulunamadı."}, status=404)
    
    return JsonResponse({"success": False, "msg": "Geçersiz istek metodu."}, status=405)


@csrf_exempt
def update_blog(request):
    if request.method == "POST":
        try:
            # Temel verileri alıyoruz
            user_id = request.POST.get("user_id")
            blog_id = request.POST.get("id")
            print(f"user_id: {user_id}, blog_id: {blog_id}")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik."}, status=400)
            if not blog_id:
                return JsonResponse({"success": False, "msg": "Blog ID eksik."}, status=400)
            
            # Token kontrolü (varsa)
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check
            
            try:
                blog = Blogs.objects.get(id=blog_id)
            except Blogs.DoesNotExist:
                return JsonResponse({"success": False, "msg": "Blog bulunamadı."}, status=404)
            
            # Güncellenecek alanları alıyoruz
            title = request.POST.get("title")
            if not title:
                return JsonResponse({"success": False, "msg": "Title eksik."}, status=400)
            
            url_field = request.POST.get("url")
            content = request.POST.get("content")
            seo_title = request.POST.get("seo_title")
            seo_description = request.POST.get("seo_description")
            seo_keywords = request.POST.get("seo_keywords")
            author = request.POST.get("author")
            summary = request.POST.get("summary")
            
            # 'categories' alanı: Birden fazla kategori gönderilebiliyorsa getlist kullanıyoruz.
            categories = request.POST.getlist("categories")
            if not categories:
                category = request.POST.get("categories")
                categories = [category] if category else []
            
            # cover_image: Yeni bir dosya gönderilmişse güncelliyoruz, yoksa mevcut değeri koruyoruz.
            cover_image_file = request.FILES.get("cover_image")
            cover_image_url = blog.cover_image
            if cover_image_file:
                blob_name = f"{uuid.uuid4()}_{cover_image_file.name}"
                image_data = cover_image_file.read()
                cover_image_url = upload_to_azure_blob(image_data, blob_name)
            
            # İsteğe bağlı: Eğer blog dili "tr" ise, çeviri yapılmasını sağlayabiliriz.
            # Bu örnekte, sadece gelen verilerle güncelleme yapıyoruz.
            blog.title = title
            blog.url = url_field
            blog.cover_image = cover_image_url
            blog.content = content
            blog.seo_title = seo_title
            blog.seo_description = seo_description
            blog.seo_keywords = seo_keywords
            blog.author = author
            blog.summary = summary
            blog.categories = categories
            blog.save()

            return JsonResponse({
                "success": True,
                "msg": "Blog başarıyla güncellendi.",
                "blog_id": blog.id
            }, status=200)
        
        except Exception as e:
            print("Update Blog Error:", e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    
    return JsonResponse({"success": False, "msg": "Geçersiz istek metodu."}, status=405)

@csrf_exempt
def get_sub_detail(request):
    if request.method == "GET":
        try:
            # URL query parametresinden user ID'yi alıyoruz
            user_id = request.GET.get("userId")
            print(f"User ID: {user_id}")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer None değilse, kontrol başarısızdır
                return token_check

            # SubscriberInfo tablosundan ilgili kullanıcıya ait abonelik bilgilerini alıyoruz
            subscriber = SubscriberInfo.objects.filter(user_id=user_id).first()
            user = Users.objects.filter(id=user_id).first()
            print(f"Subscriber: {subscriber}")
            if subscriber:     
                return JsonResponse({
                    "success": True,
                    "subscriber": {
                        "id": subscriber.id,
                        "full_name": subscriber.full_name,
                        "phone": subscriber.phone,
                        "subscription_plan_name": subscriber.subscription_plan_name,
                        "subscription_plan_price": str(subscriber.subscription_plan_price),
                        "subscription_type": subscriber.subscription_type,
                        "start_date": user.subscription_start_date,
                        "end_date": user.subscription_end_date,
                        "credit_reset_date": user.credit_reset_date,
                        "credits": user.credits,
                    }
                })
            else:
                return JsonResponse({"success": False, "msg": "Abonelik bilgisi bulunamadı"}, status=404)

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)

@csrf_exempt
def get_user_detail(request):
    if request.method == "GET":
        try:
            # URL query parametresinden user ID'yi alıyoruz
            user_id = request.GET.get("userId")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü
            token_check = check_access_token(request, user_id)
            if token_check:  # Eğer None değilse, kontrol başarısızdır
                return token_check

            # Kullanıcıyı çekiyoruz
            user = Users.objects.filter(id=user_id).first()
            if not user:
                return JsonResponse({"success": False, "msg": "Kullanıcı bulunamadı"}, status=404)

            # Abone bilgilerini çekiyoruz
            subscriber = SubscriberInfo.objects.filter(user_id=user_id).first()

            # Eğer subscriber bulunamazsa, Free Plan bilgilerini SubscriptionPlan tablosundan alıyoruz
            if not subscriber:
                from .models import SubscriptionPlan  # doğru import yolunu kontrol edin
                free_plan = SubscriptionPlan.objects.filter(plan_name__iexact="Free Plan").first()
                if free_plan:
                    # Dummy subscriber nesnesi oluşturuyoruz free plan bilgilerini taklit etmesi için
                    class DummySubscriber:
                        pass

                    subscriber = DummySubscriber()
                    # Free plan için aylık krediyi kullanıyoruz, eğer varsa, yoksa 0
                    subscriber.credits = free_plan.monthly_credits if free_plan.monthly_credits is not None else 0
                    subscriber.subscription_plan_price = free_plan.price if free_plan.price is not None else 0
                    subscriber.subscription_plan_name = free_plan.plan_name
                else:
                    # Free plan bilgileri bulunamadıysa varsayılan değerler
                    subscriber = type("DummySubscriber", (), {})()
                    subscriber.credits = 0
                    subscriber.subscription_plan_price = 0
                    subscriber.subscription_plan_name = "Free Plan"

            # Kullanıcının güncel kredisi
            current_credits = user.credits if user.credits is not None else 0
            # Aboneliğin başlangıç kredisi (subscriber.credits)
            initial_credits = subscriber.credits if subscriber.credits is not None else 0

            # Usage hesaplama
            if initial_credits > 0:
                used = initial_credits - current_credits
                usage_percent = round((used / initial_credits) * 100, 1)
            else:
                usage_percent = 0

            # Usage trend: basit bir örnek
            if usage_percent < 50:
                usage_trend = "Low usage"
            elif usage_percent < 80:
                usage_trend = "Normal usage"
            else:
                usage_trend = "High usage"

            # Credits trend (örnek olarak sabit)
            credits_trend = "+12% from last month"

            # Next Billing için user.credit_reset_date kullanılıyor
            if user.credit_reset_date:
                next_billing_str = user.credit_reset_date.strftime("%d %b")
            else:
                next_billing_str = "N/A"

            # Plan fiyatı
            plan_price = subscriber.subscription_plan_price if subscriber.subscription_plan_price is not None else 0
            subscription_type = getattr(subscriber, "subscription_type", "monthly")  # varsa al, yoksa 'monthly'
            plan_price_str = f"${plan_price}/{subscription_type}"

            # Plan ismi
            plan_name = user.subscription_plan 

            # Kullanıcı adı (örnek: user.first_name)
            username = user.first_name

            # Email
            email = user.email

            # Account Status
            account_status = "Active" if user.is_active else "Inactive"

            # Profil resmi: Users modelindeki user_image alanı
            user_image = user.user_image if user.user_image else ""

            return JsonResponse({
                "success": True,
                "detail": {
                    # Stat Kartları İçin
                    "credits": current_credits,
                    "credits_trend": credits_trend,
                    "usage": f"{usage_percent}%",
                    "usage_trend": usage_trend,
                    "next_billing": next_billing_str,
                    "plan_price": plan_price_str,

                    # Personal Information
                    "username": username,
                    "plan": plan_name,
                    "email": email,
                    "account_status": account_status,
                    "user_image": user_image,
                }
            }, status=200)

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)

    return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)




@csrf_exempt
def update_profile_image(request):
    if request.method == "POST":
        try:
            # URL query parametresinden user ID'yi alıyoruz
            user_id = request.GET.get("userId")
            if not user_id:
                return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

            # Token kontrolü (varsa)
            token_check = check_access_token(request, user_id)
            if token_check:
                return token_check

            # Dosya kontrolü: "image" anahtarı ile gönderilmesi bekleniyor
            if "image" not in request.FILES:
                return JsonResponse({"success": False, "msg": "Resim bulunamadı"}, status=400)

            image_file = request.FILES["image"]
            image_data = image_file.read()

            # Benzersiz bir blob adı oluşturuyoruz (örneğin: profile_images/{user_id}_{uuid}.{uzantı})
            ext = image_file.name.split('.')[-1]
            blob_name = f"profile_images/{user_id}_{uuid.uuid4().hex}.{ext}"

            # Azure Blob Storage'a yükle
            image_url = upload_to_azure_blob(image_data, blob_name)

            # Users tablosunda ilgili kullanıcının user_image alanını güncelle
            user_instance = Users.objects.filter(id=user_id).first()
            if not user_instance:
                return JsonResponse({"success": False, "msg": "Kullanıcı bulunamadı"}, status=404)
            
            user_instance.user_image = image_url
            user_instance.save()

            return JsonResponse({"success": True, "imageUrl": image_url}, status=200)

        except Exception as e:
            print(e)
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Invalid request method"}, status=405)
    
    
def get_prompts(request):
    prompts = ImagePrompts.objects.all()
    
    # Setleri grupla
    result = {}
    for prompt in prompts:
        if prompt.set_key not in result:
            result[prompt.set_key] = []
        result[prompt.set_key].append({
            'title_en': prompt.title_en,
            'description_en': prompt.description_en,
            'title_tr': prompt.title_tr,
            'description_tr': prompt.description_tr
        })
    
    return JsonResponse(result)    
    

####################### ADMIN PANEL #################

logger = logging.getLogger(__name__)

@csrf_exempt
def dashboard_stats(request):
    if request.method == "GET":
        try:
            parent_id = request.GET.get("parentId")
            if not parent_id:
                return JsonResponse({"success": False, "error": "parentId eksik"}, status=400)

            # Alt kullanıcılar
            sub_users_qs = Users.objects.filter(parent_id=parent_id)
            total_users = sub_users_qs.count()
            active_users = sub_users_qs.filter(is_active=True).count()
            inactive_users = total_users - active_users

            # Alt kullanıcıların ID'lerini listeleyelim (string'e çeviriyoruz)
            sub_user_ids = list(sub_users_qs.values_list('id', flat=True))
            sub_user_ids = [str(uid) for uid in sub_user_ids]

            # Queries tablosundan alt kullanıcıların toplam soru sayısını hesaplıyoruz
            total_questions = Queries.objects.filter(user_id__in=sub_user_ids).count()

            # --- KREDİ KULLANIM YÜZDESİ HESAPLAMA ---
            # Her kullanıcıya 3000 kredi verildi
            total_given_credits = total_users * 3000

            # Alt kullanıcıların kalan kredilerini topla
            from django.db.models import Sum
            total_remaining_credits = sub_users_qs.aggregate(total=Sum('credits'))['total'] or 0

            # Kullanılmış kredi
            used_credits = total_given_credits - total_remaining_credits

            # Yüzde hesaplama
            credits_used_percent = int((used_credits / total_given_credits) * 100) if total_given_credits else 0

            # Örnek: Ortalama yanıt süresi (dummy)
            avg_response_time = 8.2

            # stats yapısı: kartlarda gösterilecek veriler
            stats = [
                {
                    "label": "Total Users",
                    "value": total_users,
                    "change": "+2%",  # Örnek değişim yüzdesi
                    "icon": "UserIcon",  # Frontend'de bu değeri ikon veya metin olarak kullanabilirsiniz
                    "details": [
                        {"label": "Active", "value": active_users},
                        {"label": "Inactive", "value": inactive_users},
                    ],
                },
                {
                    "label": "Questions Asked",
                    "value": total_questions,
                    "change": "+5%",
                    "icon": "MessageCircle",
                    "details": [
                        {"label": "Today", "value": None},   # Sonra güncellenecek
                        {"label": "Last Week", "value": None}, # Sonra güncellenecek
                    ],
                },
                {
                    "label": "All Credits Used",
                    "value": f"{credits_used_percent}%",
                    "change": "-2%",
                    "icon": "Battery",
                    "details": [
                        {"label": "Used", "value": used_credits},
                        {"label": "Total", "value": total_given_credits},
                    ],
                },
                {
                    "label": "Response Time",
                    "value": f"{avg_response_time}s",
                    "change": "+1%",
                    "icon": "Activity",
                    "details": [
                        {"label": "Peak", "value": "2.0s"},
                        {"label": "Low", "value": "1.2s"},
                    ],
                },
            ]

            # Güncel tarih
            today = datetime.now().date()
            # Bugünkü soru sayısı
            today_questions = Queries.objects.filter(user_id__in=sub_user_ids, timestamp__date=today).count()
            # Son 7 gün (bugün hariç) için soru sayısı
            last_week_start = today - timedelta(days=7)
            last_week_questions = Queries.objects.filter(
                user_id__in=sub_user_ids,
                timestamp__date__gte=last_week_start,
                timestamp__date__lt=today
            ).count()

            # "Questions Asked" kartındaki detayları güncelliyoruz
            for stat in stats:
                if stat["label"] == "Questions Asked":
                    stat["details"][0]["value"] = today_questions
                    stat["details"][1]["value"] = last_week_questions

            # Günlük veri (dailyData): Son 30 gün için her günün soru sayısı
            daily_data = []
            for i in range(30):
                date_item = today - timedelta(days=29 - i)

                # O gün kaç farklı kullanıcı soru sormuş
                daily_active_users = Queries.objects.filter(
                    user_id__in=sub_user_ids,
                    timestamp__date=date_item
                ).values('user_id').distinct().count()

                # O gün toplam soru sayısı
                questions_count = Queries.objects.filter(
                    user_id__in=sub_user_ids,
                    timestamp__date=date_item
                ).count()

                daily_data.append({
                    "date": date_item.strftime("%Y-%m-%d"),
                    "users": daily_active_users,
                    "questions": questions_count,
                })

            return JsonResponse({
                "success": True,
                "stats": stats,
                "dailyData": daily_data
            }, status=200)

        except Exception as e:
            logger.exception("Dashboard verileri alınırken hata: %s", e)
            return JsonResponse({"success": False, "error": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "error": "Geçersiz istek yöntemi"}, status=405)

@csrf_exempt
def add_sub_user(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            username = data.get("username")
            password = data.get("password")
            email = data.get("email")
            department = data.get("department")
            role = data.get("role")
            parent_id = data.get("parentId")  # Parent kullanıcının ID'si

            # Gerekli alanların kontrolü
            if not all([username, password, email, department, role, parent_id]):
                logger.error("Gerekli alanlar eksik: %s", data)
                return JsonResponse({"error": "eksikAlan", "success": False}, status=201)

            # Kullanıcı adının (username) mevcut olup olmadığını kontrol edelim
            if Users.objects.filter(first_name=username).exists():
                logger.error("Kullanıcı adı zaten mevcut: %s", username)
                return JsonResponse({"error": "mevcutUser", "success": False}, status=201)

            # Email'in mevcut olup olmadığını kontrol et
            if Users.objects.filter(email=email).exists():
                logger.error("Email zaten kayıtlı: %s", email)
                return JsonResponse({"error": "mevcutMail", "success": False}, status=201)

            # Parent kullanıcıyı getir
            try:
                parent_user = Users.objects.get(id=parent_id)
            except Users.DoesNotExist:
                logger.error("Ana kullanıcı bulunamadı: %s", parent_id)
                return JsonResponse({"error": "notUser", "success": False}, status=201)

            # Parent kullanıcının alt kullanıcı limiti kontrolü
            current_sub_users_count = Users.objects.filter(parent_id=parent_id).count()
            if current_sub_users_count >= parent_user.max_sub_users:
                logger.error("Maksimum alt kullanıcı sayısına ulaşıldı. Parent ID: %s", parent_id)
                return JsonResponse({"error": "maxSubUser", "success": False}, status=201)

            # Şifre hash'leme
            hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

            plan_id = parent_user.subscription_plan  # burada plan id'si tutulduğunu varsaydım

            # Plan bilgisini bul
            try:
                plan = SubscriptionPlan.objects.get(plan_name=plan_id)  # Models'da Plans veya SubscriptionPlans olarak olabilir, senin modele göre uyarlayabilirsin.
            except SubscriptionPlan.DoesNotExist:
                logger.error("Plan bulunamadı: %s", plan_id)
                return JsonResponse({"error": "planNotFound", "success": False}, status=201)

            credits = plan.monthly_credits
            image_credits = plan.image_credits
            video_credits = plan.video_credits
            # Parent kullanıcının abonelik ve kredi bilgilerini alt kullanıcıya aktarıyoruz
            subscription_plan = parent_user.subscription_plan
            subscription_start_date = parent_user.subscription_start_date
            subscription_end_date = parent_user.subscription_end_date
            subscription_status = parent_user.subscription_status
            credit_reset_date = parent_user.credit_reset_date
            subscription_type = parent_user.subscription_type
            subscription_period = parent_user.subscription_period
            mobile_credits = parent_user.mobile_credits

            # Yeni alt kullanıcı oluşturma
            sub_user = Users.objects.create(
                first_name=username,  # username olarak saklanıyor
                email=email,
                password=hashed_password.decode('utf-8'),
                role=role.lower(),  # role değeri "user" veya "admin"
                subscription_plan=subscription_plan,
                subscription_start_date=subscription_start_date,
                subscription_end_date=subscription_end_date,
                subscription_status=subscription_status,
                credit_reset_date=credit_reset_date,
                credits=credits,
                subscription_type=subscription_type,
                subscription_period=subscription_period,
                mobile_credits=mobile_credits,
                is_active=True,
                parent_id=parent_id,
                max_sub_users=0,  # Alt kullanıcıların alt kullanıcı oluşturmasını istemiyorsak 0 atanabilir
                image_credits=image_credits,    # yeni eklendi
                video_credits=video_credits     # yeni eklendi
            )

            # Alt kullanıcıya giriş bilgilerini içeren hoşgeldin e-postasını gönder
            try:
                send_sub_user_email(email, password)
            except Exception as email_error:
                logger.exception("Hoşgeldin e-postası gönderilirken hata oluştu: %s", email_error)
                # E-posta gönderiminde hata olsa da kullanıcı oluşturulmuş sayılabilir.
            
            logger.info("Alt kullanıcı başarıyla oluşturuldu: %s", username)
            return JsonResponse({
                "message": "Alt kullanıcı başarıyla eklendi.",
                "username": username,
                "success": True
            }, status=201)

        except json.JSONDecodeError as jde:
            logger.exception("JSON decode hatası: %s", jde)
            return JsonResponse({"error": "Geçersiz veri formatı", "success": False}, status=400)
        except Exception as e:
            logger.exception("Alt kullanıcı oluşturulurken hata: %s", e)
            return JsonResponse({"error": str(e), "success": False}, status=500)
    else:
        logger.error("Geçersiz istek yöntemi: %s", request.method)
        return JsonResponse({"error": "Geçersiz istek yöntemi", "success": False}, status=405)
    


@csrf_exempt
def get_sub_users(request):
    if request.method == "GET":
        try:
            # GET parametrelerini alıyoruz
            parent_id = request.GET.get("parentId")
            page = request.GET.get("page", 1)

            if not parent_id:
                logger.error("Parent ID eksik.")
                return JsonResponse({"error": "Parent ID eksik", "success": False}, status=400)

            try:
                page = int(page)
            except ValueError:
                logger.error("Geçersiz sayfa numarası: %s", page)
                return JsonResponse({"error": "Geçersiz sayfa numarası", "success": False}, status=400)

            # Parent'a ait alt kullanıcıları getiriyoruz
            sub_users = Users.objects.filter(parent_id=parent_id).order_by("id")

            # Sayfa başına 9 kayıt gösterecek şekilde sayfalama yapıyoruz
            paginator = Paginator(sub_users, 9)
            try:
                sub_users_page = paginator.page(page)
            except (EmptyPage, PageNotAnInteger) as e:
                logger.error("Sayfa numarası geçersiz: %s", page)
                return JsonResponse({"error": "Sayfa numarası geçersiz", "success": False}, status=400)

            # Alt kullanıcıların verilerini serileştiriyoruz
            sub_users_data = []
            for user in sub_users_page.object_list:
                sub_users_data.append({
                    "id": user.id,
                    "username": user.first_name,  # Örnek: username first_name alanında saklanıyor
                    "email": user.email,
                    "role": user.role,
                    "credits": user.credits,
                    "subscription_plan": user.subscription_plan,
                    "subscription_status": user.subscription_status,
                    "user_image" : user.user_image,
                    "department": getattr(user, "department", None),
                })

            return JsonResponse({
                "success": True,
                "page": page,
                "total_pages": paginator.num_pages,
                "sub_users": sub_users_data,
            }, status=200)

        except Exception as e:
            logger.exception("Alt kullanıcılar getirilirken hata: %s", e)
            return JsonResponse({"error": str(e), "success": False}, status=500)
    else:
        logger.error("Geçersiz istek yöntemi: %s", request.method)
        return JsonResponse({"error": "Geçersiz istek yöntemi", "success": False}, status=405)
    
@csrf_exempt
def delete_user(request):
    if request.method == "DELETE":
        try:
            # Query string'den userId alınır
            user_id = request.GET.get("userId")
            if not user_id:
                logger.error("User ID eksik.")
                return JsonResponse({"error": "User ID eksik", "success": False}, status=400)
            
            try:
                user = Users.objects.get(id=user_id)
            except Users.DoesNotExist:
                logger.error("Kullanıcı bulunamadı: %s", user_id)
                return JsonResponse({"error": "Kullanıcı bulunamadı", "success": False}, status=404)
            
            user.delete()
            logger.info("Kullanıcı başarıyla silindi: %s", user_id)
            return JsonResponse({"success": True, "message": "Kullanıcı başarıyla silindi."}, status=200)
        
        except Exception as e:
            logger.exception("Kullanıcı silinirken hata: %s", e)
            return JsonResponse({"error": str(e), "success": False}, status=500)
    else:
        logger.error("Geçersiz istek yöntemi: %s", request.method)
        return JsonResponse({"error": "Geçersiz istek yöntemi", "success": False}, status=405)
    
@csrf_exempt
def check_username(request):
    # GET parametresinden userId kontrolü
    user_id = request.GET.get("userId")
    if not user_id:
        return JsonResponse({"success": False, "msg": "User ID eksik"}, status=400)

    # Token kontrolü (varsa)
    token_check = check_access_token(request, user_id)
    if token_check:
        return token_check

    if request.method == "POST":
        try:
            data = json.loads(request.body)
            username = data.get("username")
            if not username:
                return JsonResponse({"success": False, "msg": "Username eksik"}, status=400)

            # Kullanıcı adının mevcut olup olmadığını kontrol et
            exists = Users.objects.filter(first_name=username).exists()

            return JsonResponse({"success": True, "exists": exists}, status=200)
        except json.JSONDecodeError:
            return JsonResponse({"success": False, "msg": "Geçersiz JSON"}, status=400)
        except Exception as e:
            return JsonResponse({"success": False, "msg": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "msg": "Geçersiz istek yöntemi"}, status=405)
    
@csrf_exempt
def search_users(request):
    if request.method == "GET":
        try:
            # Arama sorgusunu alıyoruz
            query = request.GET.get("q", "").strip()
            if not query:
                logger.error("Arama sorgusu boş.")
                return JsonResponse({"success": False, "error": "Arama sorgusu boş"}, status=400)
            
            # parentId de zorunlu, sadece sub userlar üzerinde arama yapılacak
            parent_id = request.GET.get("parentId")
            if not parent_id:
                logger.error("Parent ID eksik.")
                return JsonResponse({"success": False, "error": "Parent ID eksik"}, status=400)
            
            # Sadece belirli parentId'ye ait alt kullanıcılar arasında arama yapıyoruz
            matching_users = Users.objects.filter(parent_id=parent_id).filter(
                Q(first_name__icontains=query) | Q(email__icontains=query)
            ).order_by("id")
            
            # Sayfalama: GET parametresinden page alıyoruz, varsayılan 1
            page = request.GET.get("page", 1)
            try:
                page = int(page)
            except ValueError:
                logger.error("Geçersiz sayfa numarası: %s", page)
                return JsonResponse({"success": False, "error": "Geçersiz sayfa numarası"}, status=400)
            
            paginator = Paginator(matching_users, 9)
            try:
                page_obj = paginator.page(page)
            except (EmptyPage, PageNotAnInteger) as e:
                logger.error("Geçersiz sayfa numarası: %s", page)
                return JsonResponse({"success": False, "error": "Geçersiz sayfa numarası"}, status=400)
            
            # Sonuçları serileştiriyoruz
            users_data = []
            for user in page_obj.object_list:
                users_data.append({
                    "id": user.id,
                    "username": user.first_name,  # username burada first_name olarak saklanıyor
                    "email": user.email,
                    "role": user.role,
                    "credits": user.credits,
                    "subscription_plan": user.subscription_plan,
                    "subscription_status": user.subscription_status,
                    "user_image": user.user_image,
                    "department": getattr(user, "department", None),
                })
            
            return JsonResponse({
                "success": True,
                "sub_users": users_data,
                "page": page,
                "total_pages": paginator.num_pages
            }, status=200)
        
        except Exception as e:
            logger.exception("Arama yapılırken hata: %s", e)
            return JsonResponse({"success": False, "error": str(e)}, status=500)
    else:
        logger.error("Geçersiz istek yöntemi: %s", request.method)
        return JsonResponse({"success": False, "error": "Geçersiz istek yöntemi"}, status=405)
    
    
""" def send_sub_user_email(email, password):
    subject = 'Hesabınız Aktif - Hoşgeldiniz!'
    message = (
        f"Merhaba,\n\n"
        "Hesabınız başarıyla oluşturuldu ve aktif hale getirildi.\n\n"
        "Giriş yapmak için lütfen aşağıdaki bilgileri kullanın:\n"
        f"Email: {email}\n"
        f"Password: {password}\n\n"
        "Güvenliğiniz için ilk girişinizde şifrenizi değiştirmenizi öneririz.\n\n"
        "Bizi tercih ettiğiniz için teşekkür ederiz."
    )
    from_email = 'noreply.llmwizard@llmwizard.com'  # settings.py'de tanımlı
    recipient_list = [email]
    
    send_mail(
        subject,
        message,
        from_email,
        recipient_list,
        fail_silently=False,
    ) """

def send_sub_user_email(email, password):
    subject = 'Hesabınız Aktif – Hoş Geldiniz!'
    message = (
        f"Merhaba,\n\n"
        "LLMWizard hesabınız başarıyla oluşturulmuş ve aktif hale getirilmiştir.\n\n"
        "Hesabınıza giriş yapmak için aşağıdaki bilgileri kullanabilirsiniz:\n"
        f"• E-posta: {email}\n"
        f"• Şifre: {password}\n\n"
        "🔒 Güvenliğiniz için ilk girişinizden sonra şifrenizi değiştirmenizi önemle tavsiye ederiz.\n\n"
        "Hesabınıza giriş yapmak için aşağıdaki bağlantıya tıklayın:\n"
        "https://llmwizard.com/tr/giris\n\n"
        "Bizi tercih ettiğiniz için teşekkür eder, keyifli kullanımlar dileriz.\n\n"
        "Saygılarımızla,\n"
        "LLMWizard Ekibi"
    )
    from_email = 'noreply.llmwizard@llmwizard.com'
    recipient_list = [email]
    
    send_mail(
        subject,
        message,
        from_email,
        recipient_list,
        fail_silently=False,
    )
    

from django.core.exceptions import ObjectDoesNotExist
@csrf_exempt
def limit_token(request):
    try:
        # Gelen isteği JSON olarak çözümle
        data = json.loads(request.body)
        userID = data.get("userID")

        if not userID:
            return JsonResponse({"status": "error", "message": "userID is required"}, status=400)

        # Users tablosundan kullanıcının planını al
        try:
            user = Users.objects.get(id=userID)  # first_name'i userID ile eşleştir
            subscription_plan_name = user.subscription_plan  # Kullanıcının plan adı
            print(subscription_plan_name)
        except ObjectDoesNotExist:
            return JsonResponse({"status": "error", "message": "User not found"}, status=404)

        # SubscriptionPlan tablosundan token (veya karakter sınırı) bilgisini al
        try:
            subscription_plan = SubscriptionPlan.objects.get(plan_name=subscription_plan_name)
            token = subscription_plan.token  # Token veya karakter sınırı
            print(token)
        except ObjectDoesNotExist:
            print("SubscriptionPlan not found")
            token = 3000

        
        # Başarılı yanıt
        return JsonResponse({"status": "success", "token": token})

    except json.JSONDecodeError:
        return JsonResponse({"status": "error", "message": "Invalid JSON format"}, status=400)
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=500)
    
@csrf_exempt
def build_agent(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            print(data)
            agent_name = data.get('agentName')
            agent_description = data.get('agentDescription')
            user_id = data.get('id')  # userId
            username = data.get('user_name')
            form_schema = data.get('steps')
            tags = data.get('tags')
            
            
            icon_url = data.get('iconUrl')
            share_option = data.get('shareOption')
            url_slug  = data.get('urlSlug')
            
        
            
            
            # 1) special_agents koleksiyonuna kayıt ekle
            new_agent_data = {
                "user_id": user_id,
                "title": agent_name,
                "developer": username,
                "downloads": 0,
                "icon": 'Star',
                "isPremium": False,
                "iconUrl":icon_url,
                "urlSlug":url_slug,
                "shareOption":share_option,
                "rating": 4.8,
                "tags" :tags,
                "description": agent_description,
                "form_schema": form_schema,  # JSON alanı stringe dönüştürülüyor
            }


            # insert_one dönen nesnenin inserted_id'si ObjectId tipindedir
            result = special_agents.insert_one(new_agent_data)
            new_agent_id = str(result.inserted_id)  # ObjectId -> str

            # 2) user_agents koleksiyonuna kaydet
            user_agents.insert_one({
                "user_id": str(user_id),
                "agent": new_agent_id
            })

            return JsonResponse({
                'status': 'success',
                'message': 'Agent başarıyla oluşturuldu',
                'agent_id': new_agent_id
            })

        except json.JSONDecodeError:
            return JsonResponse({
                'status': 'error',
                'message': 'Geçersiz JSON formatı'
            }, status=400)
        except Exception as e:
            print(e)
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)

    return JsonResponse({
        'status': 'error',
        'message': 'Sadece POST istekleri kabul edilir'
    }, status=405)

@csrf_exempt
def check_slug(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            print("Raw body:", data)
            slug = data.get('slug')  # Frontend'den gelen slug değeri

            if not slug:
                return JsonResponse({"success": False, "message": "Slug is required"}, status=400)

            existing_agent = special_agents.find_one({"urlSlug": slug})

            if existing_agent:
                return JsonResponse({"success": False, "message": "Slug already exists"})
            else:
                return JsonResponse({"success": True})
        except Exception as e:
            return JsonResponse({"success": False, "message": str(e)}, status=500)
    else:
        return JsonResponse({"success": False, "message": "Invalid request method"}, status=405)
# @csrf_exempt
# def get_user_agent(request): 
#     if request.method == 'GET':
#         try:
#             user_id = request.GET.get('user_id')
#             agent_id = request.GET.get('agent')

#             if not user_id or not agent_id:
#                 return JsonResponse({
#                     'status': 'error',
#                     'message': 'user_id ve agent_id gereklidir'
#                 }, status=400)

#             # Veritabanında `_id` ile eşleşen agent'ı bul
#             special_agent_doc = special_agents.find_one({"_id": ObjectId(agent_id)})

#             if not special_agent_doc:
#                 return JsonResponse({
#                     'status': 'error',
#                     'message': 'Agent bulunamadı'
#                 }, status=404)

#             # MongoDB'deki `_id` değerini string olarak döndür ve tüm dökümanı JSON olarak döndür
#             special_agent_doc['_id'] = str(special_agent_doc['_id'])

#             return JsonResponse({
#                 'status': 'success',
#                 'data': special_agent_doc  # Tüm dökümanı JSON olarak döndürüyoruz
#             })

#         except Exception as e:
#             print(e)
#             return JsonResponse({
#                 'status': 'error',
#                 'message': str(e)
#             }, status=500)

#     return JsonResponse({
#         'status': 'error',
#         'message': 'Sadece GET istekleri kabul edilir'
#     }, status=405)


@csrf_exempt
def get_user_agent(request): 
    if request.method == 'GET':
        try:
            user_id = request.GET.get('user_id')
            agent_id = request.GET.get('agent')

            if not user_id or not agent_id:
                return JsonResponse({
                    'status': 'error',
                    'message': 'user_id ve agent gereklidir'
                }, status=400)

            # Step 1: Check special_agents collection
            doc = special_agents.find_one({"_id": ObjectId(agent_id)})

            # Step 2: If not found in special_agents, check agent collection
            if not doc:
                doc = agent.find_one({"_id": ObjectId(agent_id)})

            # Step 3: If still not found, return 404
            if not doc:
                return JsonResponse({
                    'status': 'error',
                    'message': 'Agent bulunamadı'
                }, status=404)

            # Convert ObjectId to string and return the entire doc in JSON
            doc['_id'] = str(doc['_id'])

            return JsonResponse({
                'status': 'success',
                'data': doc
            })
        except Exception as e:
            print(e)
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)

    return JsonResponse({
        'status': 'error',
        'message': 'Sadece GET istekleri kabul edilir'
    }, status=405)

import logging
logger = logging.getLogger(__name__)

@csrf_exempt
def save_feedback(request):
    if request.method == 'POST':
        try:
            # Log the full request
            logger.info("----- Yeni Feedback İsteği -----")
            logger.info(f"Method: {request.method}")
            logger.info(f"Headers: {dict(request.headers)}")
            logger.info(f"Body (raw): {request.body.decode('utf-8')}")

            data = json.loads(request.body)

            # Required fields
            feedback_type = data.get('feedback_type')

            # Eğer normalize etmek istiyorsan
            feedback_type_map = {
                'thumbs_up': 'thumbsUp',
                'thumbs_down': 'thumbsDown',
                'Thumbs Up': 'thumbsUp',
                'Thumbs Down': 'thumbsDown'
            }
            feedback_type = feedback_type_map.get(feedback_type, feedback_type)


            bot_message = data.get('bot_message')
            user_message = data.get('user_messages')
            user_id = data.get('user_id')
            model = data.get('model')

            # Optional field
            comment = data.get('comment', '')

            # Validate required fields
            if not all([feedback_type, bot_message, user_message, user_id, model]):
                logger.warning("Eksik alanlar: ", data)
                return JsonResponse({
                    'status': 'error',
                    'message': 'feedback_type, bot_message, user_messages, user_id ve model zorunludur'
                }, status=400)

            # Save feedback
            feedback = Feedback.objects.create(
                feedback_type=feedback_type,
                comment=comment,
                bot_message=bot_message,
                user_message=user_message,
                user_id=user_id,
                model=model
            )

            logger.info(f"Feedback kaydedildi: ID={feedback.id}")

            return JsonResponse({
                'status': 'success',
                'message': 'Feedback başarıyla kaydedildi',
                'data': {
                    'id': feedback.id,
                    'submitted_at': feedback.submitted_at.isoformat()
                }
            })

        except json.JSONDecodeError:
            logger.exception("JSON decode hatası")
            return JsonResponse({
                'status': 'error',
                'message': 'Geçersiz JSON formatı'
            }, status=400)
        except Exception as e:
            logger.exception("Bilinmeyen bir hata oluştu")
            return JsonResponse({
                'status': 'error',
                'message': str(e)
            }, status=500)
    else:
        logger.warning("Geçersiz istek tipi: " + request.method)
        return JsonResponse({
            'status': 'error',
            'message': 'Sadece POST istekleri kabul edilir'
        }, status=405)


############################################## SLIDE ###########################################
SLIDE_CREDIT_COST = 10  # 1 slayt = 10 kredi

@csrf_exempt
def check_credits(request):
    if request.method != "POST":
        print("[check_credits] ❌ Method not POST")
        return JsonResponse({"success": False, "message": "Invalid request method"}, status=405)

    try:
        body_unicode = request.body.decode("utf-8")
        print(f"[check_credits] 📥 Raw body: {body_unicode}")
        body = json.loads(body_unicode)

        user_id     = body.get("user")
        slide_count = int(body.get("slide_count", 0))
        image_count = int(body.get("image_count", 0))

        print(f"[check_credits] ✅ Parsed body: user={user_id},  slide_count={slide_count}, image_count={image_count}")

        if not user_id or slide_count <= 0:
            print("[check_credits] ❌ Eksik parametre")
            return JsonResponse({"success": False, "message": "Eksik veya hatalı parametreler"}, status=400)

        # Token kontrolü
        token_check = check_access_token(request, user_id)
        if token_check:
            print("[check_credits] ❌ Token geçersiz")
            return token_check

        user = Users.objects.filter(id=user_id).first()
        if not user:
            print(f"[check_credits] ❌ Kullanıcı bulunamadı: {user_id}")
            return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)

        print(f"[check_credits] 👤 Kullanıcı bulundu: {user.email}, plan: {user.subscription_plan}, credits: {user.credits}")

        if user.subscription_plan == "Free Plan":
            print(f"[check_credits] ❌ Kullanıcı Free Plan'da")
            return JsonResponse({"success": False, "message": "Free Plan kullanıcıları kredi gerektiren işlemleri yapamaz"}, status=403)

        # Krediler
        required_credits = slide_count * SLIDE_CREDIT_COST
        has_enough_credits = user.credits >= required_credits

        print(f"[check_credits] 📊 Gerekli kredi: {required_credits}, Kullanıcı kredisi: {user.credits}, Yeterli mi? {has_enough_credits}")

        return JsonResponse({
            "success": True,
            "has_enough_credits": has_enough_credits,
            "credits": user.credits,
            "required_credits": required_credits,
            "message": "Kredi durumu kontrol edildi"
        })

    except (ValueError, TypeError) as ve:
        print(f"[check_credits] ❌ ValueError/TypeError: {ve}")
        return JsonResponse({"success": False, "message": "slide_count/image_count sayısal olmalı"}, status=400)
    except json.JSONDecodeError as je:
        print(f"[check_credits] ❌ JSON Decode Error: {je}")
        return JsonResponse({"success": False, "message": "Geçersiz JSON formatı"}, status=400)
    except Exception as e:
        print(f"[check_credits] ❌ Genel hata: {e}")
        return JsonResponse({"success": False, "message": "Bir hata oluştu"}, status=500)

@csrf_exempt
def deduct_credits(request):
    if request.method != "POST":
        return JsonResponse({"success": False, "message": "Invalid request method"}, status=405)

    try:
        body = json.loads(request.body)
        user_id     = body.get("user")
        slide_count = int(body.get("slide_count", 0))
        image_count = int(body.get("image_count", 0))  # Şimdilik kullanılmasa da alınır

        if not user_id or slide_count <= 0:
            return JsonResponse({"success": False, "message": "Eksik veya hatalı parametreler"}, status=400)

        # Token doğrulama
        token_check = check_access_token(request, user_id)
        if token_check:
            return token_check

        user = Users.objects.filter(id=user_id).first()
        if not user:
            return JsonResponse({"success": False, "message": "Kullanıcı bulunamadı"}, status=404)

        if user.subscription_plan == "Free Plan":
            return JsonResponse({"success": False, "message": "Free Plan kullanıcıları kredi kullanamaz"}, status=403)

        # Toplam gerekli kredi hesapla
        required_credits = slide_count * 10

        if user.credits < required_credits:
            return JsonResponse({
                "success": False,
                "message": "Yetersiz kredi. Lütfen kredi yükleyin.",
                "remaining_credits": user.credits
            }, status=403)

        # Krediden düş
        user.credits -= required_credits
        user.save()

        return JsonResponse({
            "success": True,
            "message": f"{required_credits} kredi düşüldü",
            "remaining_credits": user.credits
        })

    except (ValueError, TypeError):
        return JsonResponse({"success": False, "message": "slide_count sayısal olmalı"}, status=400)
    except json.JSONDecodeError:
        return JsonResponse({"success": False, "message": "Geçersiz JSON formatı"}, status=400)
    except Exception as e:
        print(f"[deduct_credits] error: {e}")
        return JsonResponse({"success": False, "message": "Bir hata oluştu"}, status=500)


##############################################################################CHATBOT KISMI############################################################################################3 


from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import ChatbotAccountType, Users

@api_view(["POST"])
def create_chatbot_account_type(request):
    data = request.data
    user_id = data.get("user_id")
    plan_name = data.get("name")

    if not user_id or not plan_name:
        return Response({"error": "user_id and name are required."}, status=status.HTTP_400_BAD_REQUEST)

    if plan_name not in ["starter", "plus", "scale"]:
        return Response({"error": "Plan name must be one of: starter, plus, scale."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        user = Users.objects.get(id=user_id)
    except Users.DoesNotExist:
        return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    if hasattr(user, 'account_type'):
        return Response({"error": "This user already has a chatbot account type."},
                        status=status.HTTP_400_BAD_REQUEST)

    # === Predefined plan settings ===
    plan_limits = {
        "starter": {
            "max_messages_per_month": 1000,
            "max_pages_scanned": 1000,
            "data_refetch_mode": "manual",
            "max_team_size": 1
        },
        "plus": {
            "max_messages_per_month": 5000,
            "max_pages_scanned": 10000,
            "data_refetch_mode": "automated",
            "max_team_size": 5
        },
        "scale": {
            "max_messages_per_month": 30000,
            "max_pages_scanned": 50000,
            "data_refetch_mode": "automated",
            "max_team_size": 9999  # pseudo "unlimited"
        }
    }

    plan_config = plan_limits[plan_name]

    account = ChatbotAccountType.objects.create(
        user=user,
        name=plan_name,
        max_messages_per_month=plan_config["max_messages_per_month"],
        max_pages_scanned=plan_config["max_pages_scanned"],
        data_refetch_mode=plan_config["data_refetch_mode"],
        max_team_size=plan_config["max_team_size"],
        chatbot_user_emails=[]
    )

    return Response({
        "message": "Chatbot account type created successfully.",
        "account_type_id": account.id,
        "plan": plan_name
    }, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def update_chatbot_account_type(request):
    print("📥 [POST] /api/chatbot-account-type/update/ endpoint çağrıldı.")

    try:
        user_id = request.data.get("user_id")
        updates = request.data.get("updates")
    except Exception as e:
        print("❌ request.data okuma hatası:", e)
        return Response({"error": "Geçersiz JSON veya istek yapısı."}, status=400)

    print(f"🔎 Gelen user_id: {user_id}")
    print(f"🛠️  Gelen updates: {updates}")

    if not user_id or not isinstance(updates, dict):
        print("❌ Hatalı istek: user_id eksik veya updates sözlüğü geçersiz.")
        return Response({"error": "user_id and updates dictionary are required."},
                        status=status.HTTP_400_BAD_REQUEST)

    from app.models import Users  # kullanıcı modeliniz buysa

    try:
        user = Users.objects.get(id=user_id)
        user_email = user.email
    except Users.DoesNotExist:
        print(f"❌ Kullanıcı bulunamadı: {user_id}")
        return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    # 1) Önce doğrudan kullanıcıya ait chatbot hesabını bul
    try:
        account = ChatbotAccountType.objects.get(user=user)
        print(f"✅ Kullanıcıya ait doğrudan hesap bulundu.")
    except ChatbotAccountType.DoesNotExist:
        # 2) Eğer doğrudan hesap yoksa, takım üyesi olduğu bir hesaba bak
        account = ChatbotAccountType.objects.filter(team_member_emails__contains=[user_email]).first()

        if not account:
            print(f"❌ Kullanıcıya ait ya da dahil olduğu hesap bulunamadı.")
            return Response({"error": "Account type not found."}, status=status.HTTP_404_NOT_FOUND)

        print(f"✅ Kullanıcı takım üyesi olarak bulunduğu bir hesap bulundu.")

    # 🔐 İstersen burada kontrol ekleyebilirsin:
    # if account.user.id != user.id:
    #     return Response({"error": "Sadece hesabın sahibi bu verileri güncelleyebilir."}, status=403)

    editable_fields = {
        "max_messages_per_month",
        "max_pages_scanned",
        "data_refetch_mode",
        "max_team_size",
        "chatbot_user_emails",
        "refresh_date",
        "team_member_emails"
    }

    updated_fields = []

    for key, value in updates.items():
        if key in editable_fields:
            print(f"✏️  Güncelleniyor: {key} = {value}")
            setattr(account, key, value)
            updated_fields.append(key)
        else:
            print(f"⛔ Geçersiz alan atlandı: {key}")

    if updated_fields:
        account.save(update_fields=updated_fields)
        print(f"💾 Güncellenen alanlar kaydedildi: {updated_fields}")
        return Response({
            "message": "Account type updated successfully.",
            "updated_fields": updated_fields
        }, status=status.HTTP_200_OK)
    else:
        print("⚠️ Güncellenecek geçerli alan yok.")
        return Response({"error": "No valid fields to update."}, status=status.HTTP_400_BAD_REQUEST)



import logging
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import ChatbotAccountType

logger = logging.getLogger(__name__)
@api_view(["GET"])
def get_chatbot_account_type(request):
    logger.info("GET /api/chatbot/account-type endpoint called.")

    user_id = request.query_params.get("user_id")
    logger.debug(f"Received user_id: {user_id}")

    if not user_id:
        logger.warning("user_id is missing in request.")
        return Response({"error": "user_id is required."}, status=status.HTTP_400_BAD_REQUEST)

    from app.models import Users  # kullanıcı modeli

    try:
        user = Users.objects.get(id=user_id)
        logger.debug(f"Found user: {user.email}")
    except Users.DoesNotExist:
        logger.warning(f"User not found with id: {user_id}")
        return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    try:
        # 1) Önce birebir hesabı al
        account = ChatbotAccountType.objects.get(user=user)
        logger.info(f"Account found for user_id: {user_id} (direct match)")
    except ChatbotAccountType.DoesNotExist:
        logger.info(f"No direct account found for user_id: {user_id}, checking team memberships...")

        # 2) E-posta takımı içinde var mı kontrol et
        account = ChatbotAccountType.objects.filter(team_member_emails__contains=[user.email]).first()

        if not account:
            logger.warning(f"No account found for user_id {user_id} via team membership either.")
            return Response({"error": "Account type not found."}, status=status.HTTP_404_NOT_FOUND)

        logger.info(f"Account found via team membership for user_id: {user_id}")

    except Exception as e:
        logger.error(f"Unexpected error while retrieving account type for user_id {user_id}: {e}")
        return Response({"error": "Internal server error."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    response_data = {
        "user_id": user.id,
        "plan": account.name,
        "max_messages_per_month": account.max_messages_per_month,
        "max_pages_scanned": account.max_pages_scanned,
        "data_refetch_mode": account.data_refetch_mode,
        "max_team_size": account.max_team_size,
        "refresh_date": account.refresh_date,
        "gmail_users": account.chatbot_user_emails or [],
        "team_member_emails": account.team_member_emails or [],
    }

    logger.debug(f"Response data for user_id {user_id}: {response_data}")
    return Response(response_data, status=status.HTTP_200_OK)


@api_view(["POST"])
def add_chatbot_user_email(request):
    print("📥 [POST] /api/add_chatbot_user_email/ endpoint çağrıldı.")

    user_id = request.query_params.get("user_id")
    try:
        email = request.data if isinstance(request.data, str) else request.data.get("email")
    except Exception as e:
        print("❌ request.data okuma hatası:", e)
        return Response({"error": "Geçersiz istek yapısı."}, status=400)

    if not user_id or not email:
        print("❌ user_id veya email eksik.")
        return Response({"error": "user_id ve email gereklidir."}, status=400)

    try:
        account = ChatbotAccountType.objects.get(user=user_id)
        print(f"✅ Kullanıcı hesabı bulundu: {account}")
    except ChatbotAccountType.DoesNotExist:
        print(f"❌ Hesap tipi bulunamadı: user_id = {user_id}")
        return Response({"error": "Account type not found."}, status=404)

    existing_emails = account.chatbot_user_emails or []
    if email in existing_emails:
        print(f"ℹ️ E-posta zaten kayıtlı: {email}")
        return Response({"message": "Email already exists."}, status=200)

    existing_emails.append(email)
    account.chatbot_user_emails = existing_emails
    account.save(update_fields=["chatbot_user_emails"])

    print(f"✅ E-posta başarıyla eklendi: {email}")
    return Response({"message": "Email added successfully."}, status=200)