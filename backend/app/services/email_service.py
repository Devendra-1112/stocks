import logging
import smtplib
import traceback
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.utils import formatdate, make_msgid
from typing import Optional
from app.core.config import settings

logger = logging.getLogger(__name__)

# Dark HTML Email Base Layout
HTML_TEMPLATE_BASE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        body {{
            background-color: #0b0f19;
            color: #e2e8f0;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            margin: 0;
            padding: 0;
            -webkit-text-size-adjust: none;
            -ms-text-size-adjust: none;
        }}
        .email-wrapper {{
            background-color: #0b0f19;
            padding: 20px;
            text-align: center;
        }}
        .email-card {{
            background-color: #151c2c;
            border: 1px solid #243049;
            border-radius: 12px;
            max-width: 600px;
            margin: 0 auto;
            text-align: left;
            overflow: hidden;
            box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.3);
        }}
        .email-header {{
            background-color: #1e293b;
            padding: 24px;
            border-bottom: 1px solid #243049;
            text-align: center;
        }}
        .brand-logo {{
            color: #10b981;
            font-size: 22px;
            font-weight: 800;
            letter-spacing: 0.05em;
            text-decoration: none;
            display: inline-block;
        }}
        .email-body {{
            padding: 32px 24px;
            line-height: 1.6;
        }}
        h1 {{
            color: #ffffff;
            font-size: 20px;
            font-weight: 700;
            margin-top: 0;
            margin-bottom: 16px;
        }}
        p {{
            color: #94a3b8;
            font-size: 14px;
            margin-top: 0;
            margin-bottom: 16px;
        }}
        .highlight-box {{
            background-color: #0f172a;
            border-left: 4px solid #10b981;
            border-radius: 4px;
            padding: 16px;
            margin-bottom: 24px;
        }}
        .highlight-box p {{
            margin-bottom: 8px;
            color: #cbd5e1;
        }}
        .highlight-box p:last-child {{
            margin-bottom: 0;
        }}
        .btn {{
            background-color: #10b981;
            color: #ffffff !important;
            display: inline-block;
            font-size: 14px;
            font-weight: 600;
            padding: 12px 24px;
            text-decoration: none;
            border-radius: 6px;
            margin-top: 16px;
            margin-bottom: 16px;
            text-align: center;
        }}
        .email-footer {{
            background-color: #0f172a;
            padding: 24px;
            text-align: center;
            border-top: 1px solid #243049;
        }}
        .email-footer p {{
            font-size: 11px;
            color: #64748b;
            margin: 0;
        }}
        .email-footer a {{
            color: #10b981;
            text-decoration: none;
        }}
    </style>
</head>
<body>
    <div class="email-wrapper">
        <div class="email-card">
            <div class="email-header">
                <a href="http://localhost:5173" class="brand-logo">★ {app_name}</a>
            </div>
            <div class="email-body">
                {body}
            </div>
            <div class="email-footer">
                <p>Sent securely using Gmail SMTP. © 2026 {app_name}.</p>
                <p style="margin-top: 8px;">For support, contact <a href="mailto:support@aipoweredstockintel.com">support@aipoweredstockintel.com</a></p>
                <p style="margin-top: 12px; font-size: 10px; color: #475569;">Disclaimer: This analysis is provided for educational and analytical purposes only. It does not constitute certified financial or investment advice. Consult a SEBI registered investment advisor before trading.</p>
            </div>
        </div>
    </div>
</body>
</html>
"""

class EmailService:
    @staticmethod
    def send_email_sync(to_email: str, subject: str, html_content: str, plain_text: str = "", retries: int = 3):
        """Synchronously send email via SMTP, with retries, high-quality headers, and text fallbacks to prevent spam folder routing."""
        
        # Log: Loading SMTP configuration
        logger.info("Loading SMTP configuration...")
        smtp_host = settings.SMTP_HOST
        smtp_port = settings.SMTP_PORT
        smtp_email = settings.SMTP_EMAIL
        smtp_password = settings.SMTP_APP_PASSWORD
        from_email = settings.EMAILS_FROM_EMAIL
        from_name = settings.EMAILS_FROM_NAME
        
        logger.info(f"Loaded config: HOST={smtp_host}, PORT={smtp_port}, EMAIL={smtp_email}, FROM={from_email}, NAME={from_name}")
        
        if not smtp_email or not smtp_password:
            logger.error("SMTP credentials not fully configured. Email skipped.")
            raise ValueError("SMTP_EMAIL or SMTP_APP_PASSWORD is not set in configuration settings.")

        # From: EMAILS_FROM_NAME <EMAILS_FROM_EMAIL>
        sender_header = f"{from_name} <{from_email}>"

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = sender_header
        msg["To"] = to_email
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain=smtp_host)

        # Attach text version first (spam filter requirement)
        if not plain_text:
            plain_text = "Please enable HTML viewing to read this notification."
        text_part = MIMEText(plain_text, "plain", "utf-8")
        msg.attach(text_part)

        # Attach HTML version second
        html_part = MIMEText(html_content, "html", "utf-8")
        msg.attach(html_part)

        for attempt in range(1, retries + 1):
            try:
                # Log: Connecting to SMTP server
                logger.info(f"Connecting to SMTP server at {smtp_host}:{smtp_port} (Attempt {attempt}/{retries})...")
                with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                    
                    # Log: Starting TLS
                    logger.info("Starting TLS...")
                    server.starttls()
                    
                    # Log: Authenticating
                    logger.info(f"Authenticating as {smtp_email}...")
                    server.login(smtp_email, smtp_password)
                    
                    # Log: Sending email
                    logger.info(f"Sending email to {to_email}...")
                    server.send_message(msg)
                    
                # Log: Email sent successfully
                logger.info(f"Email sent successfully to {to_email}.")
                return
            except Exception as e:
                # Log: complete exception on error
                error_trace = traceback.format_exc()
                logger.error(f"Error occurred during email transmission to {to_email} on attempt {attempt}:\n{error_trace}")
                if attempt == retries:
                    raise e

    @classmethod
    def send_registration_email(cls, to_email: str, username: str):
        """Send a welcome email to a new user after successful registration."""
        title = f"Welcome to {settings.EMAILS_FROM_NAME}"
        body = f"""
        <h1>Welcome, {username}!</h1>
        <p>Thank you for registering at {settings.EMAILS_FROM_NAME} — the high-performance Indian stock intelligence and portfolio management platform.</p>
        <p>Here are some of the key features at your disposal:</p>
        <ul>
            <li><strong>AI Stock Intelligence</strong>: Detailed business summaries, risk parameters, and confidence ratings.</li>
            <li><strong>Background Alerts Engine</strong>: Instant stock target notifications and technical crosses.</li>
            <li><strong>AI Portfolio Auditor</strong>: Sectors exposure, diversification scores, and rebalancing recommendations.</li>
            <li><strong>Interactive Candlestick Charts</strong>: LightWeight TradingView charts with overlays.</li>
        </ul>
        <p>Get started by checking out your dashboard now:</p>
        <div style="text-align: center;">
            <a href="http://localhost:5173" class="btn">Explore Market Dashboard</a>
        </div>
        """
        plain_text = f"Welcome to {settings.EMAILS_FROM_NAME}, {username}!\n\nThank you for registering at our platform. Explore your market dashboard at http://localhost:5173."
        html = HTML_TEMPLATE_BASE.format(app_name=settings.EMAILS_FROM_NAME, title=title, body=body)
        cls.send_email_sync(to_email, title, html, plain_text)

    @classmethod
    def send_login_notification(cls, to_email: str, username: str, browser: str, os_name: str, ip_address: str, device_type: str, date_str: str, time_str: str):
        """Send security notification on successful account login."""
        title = "New Login Detected"
        body = f"""
        <h1>Hello {username},</h1>
        <p>Your account has been successfully logged in from a new session.</p>
        <div class="highlight-box">
            <p><strong>Date:</strong> {date_str}</p>
            <p><strong>Time:</strong> {time_str}</p>
            <p><strong>Device:</strong> {device_type}</p>
            <p><strong>Browser:</strong> {browser}</p>
            <p><strong>Operating System:</strong> {os_name}</p>
            <p><strong>IP Address:</strong> {ip_address}</p>
        </div>
        <p style="color: #f87171; font-weight: 600;">Security Warning:</p>
        <p>If this login was not performed by you, please change your password immediately in your account settings to secure your profile.</p>
        <div style="text-align: center;">
            <a href="http://localhost:5173/profile" class="btn">Manage Security Settings</a>
        </div>
        """
        plain_text = f"Hello {username},\n\nA new login was detected on your account.\nDate: {date_str}\nTime: {time_str}\nDevice: {device_type}\nBrowser: {browser}\nOperating System: {os_name}\nIP Address: {ip_address}\n\nIf this was not you, please secure your profile immediately at http://localhost:5173/profile."
        html = HTML_TEMPLATE_BASE.format(app_name=settings.EMAILS_FROM_NAME, title=title, body=body)
        cls.send_email_sync(to_email, title, html, plain_text)

    @classmethod
    def send_password_reset_email(cls, to_email: str, username: str, reset_code: str):
        """Send verification code for password reset."""
        title = "Password Reset Request"
        body = f"""
        <h1>Hello {username},</h1>
        <p>We received a request to reset your password. Use the verification code below to authorize this password change:</p>
        <div style="text-align: center; margin: 24px 0;">
            <span style="font-size: 32px; font-weight: 800; letter-spacing: 0.1em; color: #10b981; padding: 12px 24px; border: 2px dashed #10b981; border-radius: 8px; background-color: #0f172a; display: inline-block;">
                {reset_code}
            </span>
        </div>
        <p>This verification code is valid for 15 minutes. If you did not request this password reset, please ignore this email and secure your account if necessary.</p>
        """
        plain_text = f"Hello {username},\n\nWe received a request to reset your password. Use the verification code: {reset_code} to authorize this change. Valid for 15 minutes."
        html = HTML_TEMPLATE_BASE.format(app_name=settings.EMAILS_FROM_NAME, title=title, body=body)
        cls.send_email_sync(to_email, title, html, plain_text)

    @classmethod
    def send_password_changed_email(cls, to_email: str, username: str):
        """Send notification confirming password change."""
        title = "Security Alert: Password Changed"
        body = f"""
        <h1>Hello {username},</h1>
        <p>This is to confirm that the password for your account was successfully updated.</p>
        <div class="highlight-box" style="border-left-color: #f59e0b;">
            <p><strong>Action:</strong> Password Modified</p>
            <p><strong>Status:</strong> Success</p>
        </div>
        <p>If you did not make this change, please immediately contact our support team or use the reset flow to recover your profile.</p>
        """
        plain_text = f"Hello {username},\n\nThis is to confirm that the password for your account was successfully updated. If you did not make this change, please contact support immediately."
        html = HTML_TEMPLATE_BASE.format(app_name=settings.EMAILS_FROM_NAME, title=title, body=body)
        cls.send_email_sync(to_email, title, html, plain_text)

    @classmethod
    def send_stock_alert_email(cls, to_email: str, username: str, stock_name: str, current_price: float, target_price: float, condition: str, triggered_time: str):
        """Send notification when a stock price or technical indicator alert triggers."""
        title = f"Stock Alert Triggered: {stock_name}"
        body = f"""
        <h1>Hello {username},</h1>
        <p>Your custom stock monitor rule has been triggered!</p>
        <div class="highlight-box">
            <p><strong>Stock Name:</strong> {stock_name}</p>
            <p><strong>Condition:</strong> {condition}</p>
            <p><strong>Target Price/Value:</strong> {target_price}</p>
            <p><strong>Current Price/Value:</strong> {current_price}</p>
            <p><strong>Triggered Time:</strong> {triggered_time}</p>
        </div>
        <p>Click below to navigate to your monitoring alerts management interface:</p>
        <div style="text-align: center;">
            <a href="http://localhost:5173/alerts" class="btn">View Alert Settings Dashboard</a>
        </div>
        """
        plain_text = f"Hello {username},\n\nYour custom stock monitor rule has been triggered!\nStock Name: {stock_name}\nCondition: {condition}\nTarget Price: {target_price}\nCurrent Price: {current_price}\nTime: {triggered_time}\n\nView alerts settings at http://localhost:5173/alerts."
        html = HTML_TEMPLATE_BASE.format(app_name=settings.EMAILS_FROM_NAME, title=title, body=body)
        cls.send_email_sync(to_email, title, html, plain_text)
