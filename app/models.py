from django.db import models
from django.contrib.postgres.fields import ArrayField
import uuid

class Users(models.Model):
    first_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    role = models.CharField(max_length=50)
    subscription_plan = models.CharField(max_length=50)
    subscription_start_date = models.DateTimeField()
    subscription_end_date = models.DateTimeField()
    subscription_status = models.CharField(max_length=20)
    credit_reset_date = models.DateTimeField(null=True, blank=True)
    credits = models.IntegerField()
    subscription_type = models.CharField(max_length=20)
    subscription_period = models.CharField(max_length=50)
    mobile_credits = models.IntegerField()
    is_active = models.BooleanField(default=True)
    activation_token = models.CharField(max_length=255, null=True, blank=True)
    favorite_assistans = ArrayField(models.IntegerField(), blank=True, null=True)
    last_login = models.DateTimeField(null=True, blank=True)
    parent_id = models.IntegerField(null=True, blank=True)
    max_sub_users = models.IntegerField()
    reference_code = models.CharField(max_length=255, null=True, blank=True)
    customer_reference_code = models.CharField(max_length=255, null=True, blank=True)
    sub_control_date = models.DateTimeField(null=True, blank=True)
    last_active = models.DateTimeField(null=True, blank=True)
    jwt_token = models.TextField(null=True, blank=True)
    password_reset_token = models.CharField(max_length=255, null=True, blank=True)
    password_reset_token_created_at = models.DateTimeField(null=True, blank=True)
    password_last_updated = models.DateTimeField(null=True, blank=True)
    user_image = models.TextField(null=True, blank=True)
    image_credits = models.IntegerField(default=0)
    video_credits = models.IntegerField(default=0)
    extra_package_end_date = models.DateTimeField(null=True, blank=True)
    customer_id = models.CharField(max_length=255, null=True, blank=True)
    last_fatura_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = 'Users'

class llmlist(models.Model):
    id = models.AutoField(primary_key = True)
    ids = models.CharField(max_length=50)
    apikey = models.CharField(max_length=50)
    modelname = models.CharField(max_length=50)
    platform = models.CharField(max_length = 50)
    image_url = models.CharField(max_length = 2048)
    group_name = models.CharField(max_length = 255)
    content = models.TextField()
    content_tr   = models.TextField(blank=True)
    thinking = models.BooleanField(default=False)  # Yeni eklenen sütun
    recommended = models.BooleanField(default=False)  # Yeni eklenen alan
    speed = models.IntegerField(default=3, null=True, blank=True)
    iq = models.IntegerField(default=3, null=True, blank=True)


    class Meta:
        db_table = 'llmlist'
        
class Report(models.Model):
    id = models.AutoField(primary_key=True)
    user_id = models.CharField(max_length=255)
    title = models.TextField()
    description = models.TextField()
    severity = models.CharField(max_length=50)
    category = models.CharField(max_length=50)
    status = models.CharField(max_length=50, default='queue')
    created_at = models.DateTimeField(auto_now_add=True)
    image_url = ArrayField(models.URLField(), blank=True, default=list, null=True)

    class Meta:
        db_table = 'reports'
class Queries(models.Model):
    id = models.AutoField(primary_key=True)
    user_id = models.CharField(max_length=255, null=True, blank=True)
    user_question = models.TextField(null=True, blank=True)
    llm_model = models.CharField(max_length=255, null=True, blank=True)
    full_answer = models.TextField(null=True, blank=True)
    prompt_tokens = models.IntegerField(null=True, blank=True)
    completion_tokens = models.IntegerField(null=True, blank=True)
    total_tokens = models.IntegerField(null=True, blank=True)
    timestamp = models.DateTimeField(null=True, blank=True)
    count = models.IntegerField(default=0)

    class Meta:
        db_table = 'queries'

class Imagelist(models.Model):
    id = models.AutoField(primary_key = True)
    ids = models.CharField(max_length=50)
    apikey = models.CharField(max_length=50)
    modelname = models.EmailField(max_length=50)
    platform = models.CharField(max_length = 50)
    image_url = models.CharField(max_length = 2048)
    group_name = models.CharField(max_length = 255)
    content = models.TextField()

    class Meta:
        db_table = 'imagelist'
        app_label = 'imagelist'
       
class Videolist(models.Model):
    id = models.AutoField(primary_key=True)  # 'integer' type ve otomatik artan birincil anahtar
    ids = models.IntegerField(null=True, blank=True)  # 'integer' type, nullable
    apikey = models.TextField(null=True, blank=True)  # 'text' type, nullable
    modelname = models.TextField(null=True, blank=True)  # 'text' type, nullable
    platform = models.TextField(null=True, blank=True)  # 'text' type, nullable
    verbose = models.TextField(null=True, blank=True)  # 'text' type, nullable
    model = models.TextField(null=True, blank=True)  # 'text' type, nullable
    temperature = models.IntegerField(null=True, blank=True)  # 'integer' type, nullable
    max_output_tokens = models.IntegerField(null=True, blank=True)  # 'integer' type, nullable
    azure_endpoint = models.TextField(null=True, blank=True)  # 'text' type, nullable
    openai_api_version = models.TextField(null=True, blank=True)  # 'text' type, nullable
    azure_deployment = models.TextField(null=True, blank=True)  # 'text' type, nullable
    aws_default_region = models.TextField(null=True, blank=True)  # 'text' type, nullable
    aws_access_key_id = models.TextField(null=True, blank=True)  # 'text' type, nullable
    aws_secret_access_key = models.TextField(null=True, blank=True)  # 'text' type, nullable
    image_url = models.TextField(null=True, blank=True)  # 'text' type, nullable
    group_name = models.TextField(null=True, blank=True)  # 'text' type, nullable
    content = models.TextField(null=True, blank=True)  # 'text' type, nullable
    video_duration = ArrayField(
        base_field=models.IntegerField(), null=True, blank=True
    )  # Liste: [5, 8, 10] gibi saniyeler

    aspect_ratio = ArrayField(
        base_field=models.CharField(max_length=10), null=True, blank=True
    ) 

    class Meta:
        db_table = 'videolist'  # Veritabanındaki tablo ismi
        app_label = 'videolist'  # Uygulama ismi

class Voicelist(models.Model):
    id = models.AutoField(primary_key=True)
    ids = models.IntegerField(null=True, blank=True)
    apikey = models.TextField(null=True, blank=True)
    modelname = models.TextField(null=True, blank=True)
    platform = models.TextField(null=True, blank=True)
    verbose = models.TextField(null=True, blank=True)
    model = models.TextField(null=True, blank=True)
    temperature = models.IntegerField(null=True, blank=True)
    max_output_tokens = models.IntegerField(null=True, blank=True)
    azure_endpoint = models.TextField(null=True, blank=True)
    openai_api_version = models.TextField(null=True, blank=True)
    azure_deployment = models.TextField(null=True, blank=True)
    aws_default_region = models.TextField(null=True, blank=True)
    aws_access_key_id = models.TextField(null=True, blank=True)
    aws_secret_access_key = models.TextField(null=True, blank=True)
    image_url = models.TextField(null=True, blank=True)
    group_name = models.TextField(null=True, blank=True)
    content = models.TextField(null=True, blank=True)
    # Voice specific fields:
    languages = ArrayField(
        base_field=models.CharField(max_length=20), null=True, blank=True
    )  # ['en', 'tr', ...]
    voice_types = ArrayField(
        base_field=models.CharField(max_length=50), null=True, blank=True
    )  # ['male', 'female', 'child', ...]
    sample_rate = models.IntegerField(null=True, blank=True)  # Ör: 16000, 44100
    speed = models.FloatField(null=True, blank=True)  # Konuşma hızı
    pitch = models.FloatField(null=True, blank=True)  # Tonlama
    gender = models.TextField(null=True, blank=True)
    voice_genders = ArrayField(
        base_field=models.CharField(max_length=10), null=True, blank=True
    )
    class Meta:
        db_table = 'voicelist'
        app_label = 'voicelist'
        
class ActiveLLM(models.Model):
    id = models.AutoField(primary_key=True)
    llm_model = models.CharField(max_length=250)
    user_id = models.CharField(max_length=250)
    userID = models.IntegerField(null=True, blank=True)  # Yeni sütun
    timestamp = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'activellm'

class ActiveImage(models.Model):
    id = models.AutoField(primary_key=True)
    llm_model = models.CharField(max_length=250)
    user_id = models.CharField(max_length=250)
    timestamp = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'activeimage'

class ActiveVideo(models.Model):
    id = models.AutoField(primary_key=True)
    llm_model = models.CharField(max_length=250)
    user_id = models.CharField(max_length=250)
    timestamp = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'activevideo'

class ActiveVoice(models.Model):
    id = models.AutoField(primary_key=True)
    llm_model = models.CharField(max_length=250)
    user_id = models.CharField(max_length=250)
    timestamp = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'activevoice'

class Projects(models.Model):
   id = models.AutoField(primary_key=True)
   user_id = models.IntegerField()
   name = models.CharField(max_length=255)
   instruction = models.TextField()
   uuid = models.UUIDField(default=uuid.uuid4, unique=True)
   file_blobs = ArrayField(models.CharField(max_length=255), blank=True, null=True)

   class Meta:
       db_table = 'projects'

class Assistants(models.Model):
    user_template_id = models.AutoField(primary_key=True)
    user_id = models.IntegerField()
    template_id = models.IntegerField()
    custom_name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_pending = models.BooleanField(default=True)
    image_url = models.CharField(max_length=255, blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'user_templates'
        
class ImagePrompts(models.Model):
    id = models.AutoField(primary_key=True)
    set_key = models.CharField(max_length=10)
    title_en = models.CharField(max_length=100)
    description_en = models.TextField()
    title_tr = models.CharField(max_length=100)
    description_tr = models.TextField()


    class Meta:
        db_table = 'image_prompts'
        ordering = ['set_key', 'id']

class SubscriptionPlan(models.Model):
    id = models.AutoField(primary_key=True)
    plan_name = models.CharField(max_length=50)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=10)
    billing_period = models.CharField(max_length=20)
    assistant_templates = models.IntegerField()
    llm_access = models.BooleanField(default=True)
    monthly_credits = models.IntegerField(blank=True, null=True)
    chat_history = models.CharField(max_length=50, blank=True, null=True)
    response_speed = models.CharField(max_length=50, blank=True, null=True)
    additional_features = models.TextField(blank=True, null=True)
    token = models.CharField(max_length=50, blank=True, null=True)
    image_credits = models.IntegerField(default=0)
    video_credits = models.IntegerField(default=0)

    class Meta:
        db_table = 'subscription_plans'


class Templates(models.Model):
    template_id = models.AutoField(primary_key=True)
    template_name = models.CharField(max_length=255)
    description = models.TextField()
    image_url = models.CharField(max_length=255, blank=True, null=True)
    template_url = models.CharField(max_length=255, blank=True, null=True)
    language = models.CharField(max_length=100)
    type = models.CharField(max_length=100)
    icon = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = 'templates'

class MergedTemplates(models.Model):
    id = models.AutoField(primary_key=True)
    user_id = models.IntegerField(null=True, blank=True)
    template_id = models.IntegerField(unique=True)  # Eğer template_id auto increment olmalıysa AutoField kullanılabilir.
    custom_name = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    instruction = models.TextField(blank=True, null=True)
    is_default = models.BooleanField(default=False)
    temperature = models.FloatField(default=0.7)
    language = models.CharField(max_length=10, default='en')
    type = models.CharField(max_length=100, blank=True, null=True)
    placeholder = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'merged_templates'

class SubscriberInfo(models.Model):
    id = models.AutoField(primary_key=True)
    user_id = models.IntegerField()  
    full_name = models.CharField(max_length=255)
    address = models.TextField()
    phone = models.CharField(max_length=50)
    dob = models.DateField(null=True, blank=True)  # Doğum tarihi isteğe bağlı olabilir
    subscription_plan_name = models.CharField(max_length=100)
    subscription_plan_price = models.DecimalField(max_digits=10, decimal_places=2)
    subscription_type = models.CharField(max_length=50)
    billing_info = models.TextField()  # Eğer JSON bilgisi saklanıyorsa; Django 3.1+'da JSONField de kullanabilirsiniz.
    tax_id = models.CharField(max_length=50, null=True, blank=True)
    coupon_code = models.CharField(max_length=50, null=True, blank=True)
    hear_about_us = models.CharField(max_length=100)
    agree_to_terms = models.BooleanField(default=False)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    credits = models.IntegerField()
    pending = models.BooleanField(default=False)
    uuid_id = models.UUIDField(default=uuid.uuid4, editable=False)
    tckn = models.CharField(max_length=20)
    reference_code = models.CharField(max_length=100)

    class Meta:
        db_table = 'subscriber_info'

class Blogs(models.Model):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=255, blank=True, null=True)          # Blog Başlığı
    url = models.CharField(max_length=255, blank=True, null=True)            # URL
    cover_image = models.CharField(max_length=255, blank=True, null=True)    # Kapak Fotoğrafı
    content = models.TextField(blank=True, null=True)                        # Blog İçeriği
    seo_title = models.CharField(max_length=255, blank=True, null=True)      # SEO Başlığı
    seo_description = models.TextField(blank=True, null=True)                # SEO Açıklaması
    seo_keywords = models.TextField(blank=True, null=True)                   # SEO Keywords
    author = models.CharField(max_length=255, blank=True, null=True)         # Yazar
    summary = models.TextField(blank=True, null=True)                        # Özet
    language = models.CharField(max_length=50, blank=True, null=True)        # Dil

    # PostgreSQL üzerinde array olarak saklamak için:
    categories = ArrayField(
        models.CharField(max_length=255, blank=True),
        blank=True,
        null=True,
        default=list
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'blogs'

class Feedback(models.Model):
    FEEDBACK_CHOICES = [
        ('thumbsUp', 'Thumbs Up'),
        ('thumbsDown', 'Thumbs Down'),
    ]

    id = models.AutoField(primary_key=True)
    feedback_type = models.CharField(max_length=20)
    comment = models.TextField(blank=True, null=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    bot_message = models.TextField()
    user_message = models.TextField()
    user_id =  models.IntegerField(null=True, blank=True)
    model = models.CharField(max_length=100)

    class Meta:
        db_table = 'feedback'
        ordering = ['-submitted_at']

    def _str_(self):
        return f'Feedback from user {self.user_id_id} ({self.feedback_type}) at {self.submitted_at}'


class ChatbotAccountType(models.Model):
    PLAN_CHOICES = [
        ('starter', 'Starter'),
        ('plus', 'Plus'),
        ('scale', 'Scale'),
    ]

    user = models.OneToOneField("Users", on_delete=models.CASCADE, related_name="account_type")

    name = models.CharField(
        max_length=50,
        choices=PLAN_CHOICES,
        help_text="Plan type: starter, plus, or scale"
    )

    max_messages_per_month = models.IntegerField()
    max_pages_scanned = models.IntegerField()
    data_refetch_mode = models.CharField(
        max_length=20,
        choices=[('manual', 'Manual'), ('automated', 'Automated')]
    )
    max_team_size = models.IntegerField()

    chatbot_user_emails = ArrayField(
        models.EmailField(),
        blank=True,
        null=True,
        help_text="GMail addresses of users who interacted with this user's chatbot"
    )

    team_member_emails = ArrayField(
        models.EmailField(),
        blank=True,
        null=True,
        help_text="Email addresses of the team members with access to this account"
    )

    refresh_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'chatbot_account_types'

    def __str__(self):
        return f"{self.name} plan for {self.user.email}"
