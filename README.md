# INJAH Consulting - Version Resend finale

Structure Render :
- Root Directory : vide
- Build Command : pip install -r requirements.txt
- Start Command : gunicorn app:app

Variables Render :
- RESEND_API_KEY = clé API Resend
- MAIL_ADMIN = adresse qui reçoit les demandes
- SECRET_KEY = clé secrète Flask
- MAIL_FROM_EMAIL = onboarding@resend.dev ou une adresse de domaine vérifié Resend (optionnel)

Notes :
- Gmail SMTP a été retiré.
- Aucun MAIL_USER / MAIL_PASSWORD n'est utilisé.
- Le formulaire envoie uniquement un email au cabinet.
- Le client ne reçoit pas d'email automatique.
- Le mail reçu contient : nom, entreprise, email, téléphone, adresse/ville, besoin, urgence et message.
