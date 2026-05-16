import smtplib
import logging
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
from email.mime.application import MIMEApplication
from typing import Optional, Dict, Any, List, Tuple
from fpdf import FPDF

from config.settings import settings

logger = logging.getLogger(__name__)

class EmailService:
    """
    Handles sending emails via SMTP using a clean, professional HTML template.
    """

    def __init__(self):
        self.smtp_server = settings.SMTP_SERVER
        self.smtp_port = settings.SMTP_PORT
        self.username = settings.SMTP_USERNAME
        self.password = settings.SMTP_PASSWORD
        self.sender_email = settings.SENDER_EMAIL

    def _get_html_template(self, session_id: str, summary: str) -> str:
        """
        Generates a clean, minimal HTML email template.
        """
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
                    line-height: 1.6;
                    color: #333333;
                    margin: 0;
                    padding: 0;
                    background-color: #f9f9f9;
                }}
                .container {{
                    max-width: 600px;
                    margin: 40px auto;
                    background-color: #ffffff;
                    border-radius: 8px;
                    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.05);
                    overflow: hidden;
                }}
                .header {{
                    background-color: #162568; /* Deep Navy */
                    color: #ffffff;
                    padding: 30px;
                    text-align: center;
                }}
                .header h1 {{
                    margin: 10px 0 0 0;
                    font-size: 24px;
                    font-weight: 600;
                    letter-spacing: -0.5px;
                }}
                 .header img {{
                    max-width: 150px;
                    height: auto;
                }}
                .content {{
                    padding: 40px 30px;
                }}
                .summary-box {{
                    background-color: #f4f4f5;
                    border-left: 4px solid #3FABF3; /* Vibrant Cyan */
                    padding: 20px;
                    margin: 20px 0;
                    border-radius: 4px;
                }}
                .meta {{
                    color: #666666;
                    font-size: 14px;
                    margin-bottom: 20px;
                }}
                .footer {{
                    background-color: #f9f9f9;
                    border-top: 1px solid #eeeeee;
                    padding: 20px;
                    text-align: center;
                    font-size: 12px;
                    color: #999999;
                }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <img src="cid:logo" alt="MeetNote Logo" />
                    <h1>Meeting Processed</h1>
                </div>
                <div class="content">
                    <p>Hello,</p>
                    <p>Your audio session has been successfully processed and analyzed.</p>
                    
                    <div class="meta">
                        <strong>Session ID:</strong> {session_id}
                    </div>

                    <h3>Summary</h3>
                    <div class="summary-box">
                        {summary}
                    </div>
                </div>
                <div class="footer">
                    &copy; {settings.APP_NAME}. All rights reserved.
                </div>
            </div>
        </body>
        </html>
        """

    def _generate_transcript_pdf(self, text: str) -> bytes:
        """
        Generates a PDF from the transcript text with cover page and formatting.
        """
        pdf = FPDF()
        
        # Colors
        # Deep Navy: #162568 -> (22, 37, 104)
        # Vibrant Cyan: #3FABF3 -> (63, 171, 243)
        
        # --- Cover Page ---
        pdf.add_page()
        
        # Logo
        logo_path = os.path.join(settings.BASE_DIR, "assets", "meetnote.png")
        if os.path.exists(logo_path):
             # Center logo roughly (A4 width is 210mm)
             # Image width 60mm
             pdf.image(logo_path, x=75, y=100, w=60)
        
        pdf.ln(120) # Move down below logo
        
        pdf.set_text_color(22, 37, 104) # Deep Navy
        pdf.set_font("Arial", 'B', 24)
        pdf.cell(0, 10, "Meeting Transcript", 0, 1, 'C')
        
        # --- Content Pages ---
        pdf.add_page()
        pdf.set_text_color(0, 0, 0) # Reset to black
        pdf.set_font("Arial", size=12)
        
        # Sanitize text
        sanitized_text = text.encode('latin-1', 'replace').decode('latin-1')
        
        # Simple parsing for speakers (Speaker X:)
        import re
        lines = sanitized_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            match = re.match(r'^(Speaker \d+:)(.*)', line)
            if match:
                speaker_label = match.group(1)
                content = match.group(2)
                
                # Bold Speaker
                pdf.set_font("Arial", 'B', 12)
                pdf.set_text_color(22, 37, 104) # Deep Navy for speaker name
                pdf.write(5, speaker_label)
                
                # Regular Content
                pdf.set_font("Arial", '', 12)
                pdf.set_text_color(0, 0, 0)
                pdf.write(5, content)
                pdf.ln(6) # New line with some spacing
            else:
                # Regular line
                pdf.set_font("Arial", '', 12)
                pdf.write(5, line)
                pdf.ln(6)
        
        return pdf.output(dest='S').encode('latin-1')

    def send_email(self, to_email: str, subject: str, html_content: str, attachments: List[Tuple[str, bytes]] = None):
        """
        Sends an email using the configured SMTP server.
        """
        if not self.username or not self.password:
            logger.warning("SMTP credentials not set. Email sending skipped.")
            return

        try:
            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = self.sender_email
            message["To"] = to_email

            # Create the HTML version of your message
            html_part = MIMEText(html_content, "html")
            message.attach(html_part)
            
            # Attach Inline Logo
            logo_path = os.path.join(settings.BASE_DIR, "assets", "meetnote.png")
            if os.path.exists(logo_path):
                with open(logo_path, 'rb') as f:
                    img_data = f.read()
                image = MIMEImage(img_data)
                image.add_header('Content-ID', '<logo>')
                message.attach(image)

            if attachments:
                for filename, content in attachments:
                    part = MIMEApplication(content, Name=filename)
                    part['Content-Disposition'] = f'attachment; filename="{filename}"'
                    message.attach(part)

            # Connect to SMTP server
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()  # Secure the connection
                server.login(self.username, self.password)
                server.sendmail(self.sender_email, to_email, message.as_string())
            
            logger.info(f"Email sent successfully to {to_email}")

        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {e}")

    def _format_summary_to_html(self, text: str) -> str:
        """
        Converts markdown-like summary text to simple HTML.
        """
        import re
        
        # Escape HTML first
        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        
        # Headers
        text = re.sub(r'^##\s+(.+)$', r'<h3>\1</h3>', text, flags=re.MULTILINE)
        text = re.sub(r'^###\s+(.+)$', r'<h4>\1</h4>', text, flags=re.MULTILINE)
        
        # Bold
        text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
        
        # Lists (simple dash)
        text = re.sub(r'^\-\s+(.+)$', r'<li>\1</li>', text, flags=re.MULTILINE)
        
        # Wrap lists (this is a bit tricky with regex alone, but let's try a simple approach)
        # Instead of wrapping <ul>, we'll just style the list items or use bullets
        text = text.replace("<li>", "<div style='margin-left: 20px;'>• ").replace("</li>", "</div>")

        # Newlines
        text = text.replace("\n", "<br>")
        
        # Clean up excessive breaks after headers
        text = text.replace("</h3><br>", "</h3>")
        text = text.replace("</h4><br>", "</h4>")
        
        return text

    def send_completion_email(self, user_email: str, session_id: str, analysis_result: Dict[str, Any], transcript: str = ""):
        """
        Constructs and sends the completion email with the summary.
        """
        if not user_email:
            logger.warning("No user email provided. Skipping email notification.")
            return

        # Prefer raw_analysis if available, otherwise use summary
        text_content = analysis_result.get("raw_analysis")
        if not text_content:
            text_content = analysis_result.get("summary", "No summary available.")
            
        if not isinstance(text_content, str):
             text_content = str(text_content)

        formatted_summary = self._format_summary_to_html(text_content)
        html_content = self._get_html_template(session_id, formatted_summary)
        subject = f"Meeting Summary Ready: {session_id}"
        
        attachments = []
        if transcript:
            try:
                pdf_bytes = self._generate_transcript_pdf(transcript)
                attachments.append(("transcript.pdf", pdf_bytes))
            except Exception as e:
                logger.error(f"Failed to generate PDF for {session_id}: {e}")
        
        self.send_email(user_email, subject, html_content, attachments=attachments)


email_service = EmailService()
