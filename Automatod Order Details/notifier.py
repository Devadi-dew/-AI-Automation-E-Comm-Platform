import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import urllib.request
import json
import yaml
import os
import logging

logger = logging.getLogger("DailyReports.Notifier")

class ReportNotifier:
    def __init__(self, config_path):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

    def notify(self, report_filepath, report_data, alerts):
        """Sends email and Slack notifications using the generated report."""
        # 1. Load HTML Content
        with open(report_filepath, 'r', encoding='utf-8') as f:
            html_content = f.read()

        # 2. Email Delivery
        email_sent = False
        if self.config['email'].get('enabled', False):
            email_sent = self._send_email(html_content, report_data["date"], alerts)
            # Write a simulated email file for local inspection
            email_sim_path = report_filepath.replace(".html", "_email_mock.html")
            with open(email_sim_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            logger.info(f"Simulated email body saved for inspection: {email_sim_path}")

        # 3. Slack Notification
        slack_sent = False
        if self.config['slack'].get('enabled', False):
            slack_sent = self._send_slack(report_data, alerts)

        return email_sent, slack_sent

    def _send_email(self, html_content, date_str, alerts):
        """Sends the HTML report via SMTP."""
        mail_conf = self.config['email']
        smtp_server = mail_conf.get('smtp_server', 'localhost')
        port = mail_conf.get('port', 1025)
        username = mail_conf.get('username')
        password = mail_conf.get('password')
        from_addr = mail_conf.get('from_address', 'reports@ecommerce.com')
        to_addrs = mail_conf.get('to_addresses', [])

        if not to_addrs:
            logger.warning("No recipient email addresses configured. Skipping email.")
            return False

        # Format Subject
        subject = f"Daily Order Report - {date_str}"
        if alerts:
            subject = f"⚠️ [ALERT] {subject} (Anomalies Detected)"

        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = from_addr
        msg['To'] = ", ".join(to_addrs)
        
        # Plain text fallback
        text_fallback = f"Daily Order Report for {date_str}.\n"
        if alerts:
            text_fallback += "\nWarnings:\n" + "\n".join(alerts)
        msg.attach(MIMEText(text_fallback, 'plain'))
        
        # HTML body (contains embedded charts)
        msg.attach(MIMEText(html_content, 'html'))

        try:
            logger.info(f"Attempting to send email via SMTP {smtp_server}:{port}...")
            # We use a short timeout so the pipeline doesn't hang if SMTP server isn't running
            with smtplib.SMTP(smtp_server, port, timeout=5) as server:
                if username and password and password != "mock_password":
                    server.starttls()
                    server.login(username, password)
                server.sendmail(from_addr, to_addrs, msg.as_string())
            logger.info("Email sent successfully!")
            return True
        except Exception as e:
            logger.error(f"Failed to send email via SMTP: {e}. (This is expected if no local mail server is running on port {port})")
            return False

    def _send_slack(self, data, alerts):
        """Sends a rich summary card using Slack Block Kit payload."""
        webhook_url = self.config['slack'].get('webhook_url')
        if not webhook_url or "XXXX" in webhook_url:
            logger.warning("Slack Webhook URL is not configured. Mocking Slack output.")
            self._write_mock_slack(data, alerts)
            return False

        summary = data["summary"]
        comp = data["comparison"]
        date_str = data["date"]

        # 1. Structure the Slack Block Kit Payload
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"📈 Daily E-Commerce Report Summary: {date_str}",
                    "emoji": True
                }
            },
            {
                "type": "divider"
            }
        ]

        # Add alerts block if present
        if alerts:
            alert_text = "\n".join([f"• {alert}" for alert in alerts])
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"⚠️ *Anomalous Activity Detected:*\n{alert_text}"
                }
            })

        # Add Core KPIs
        rev_trend = f"▲ {comp['revenue_growth']}%" if comp['revenue_growth'] > 0 else f"▼ {comp['revenue_growth']}%"
        ord_trend = f"▲ {comp['orders_growth']}%" if comp['orders_growth'] > 0 else f"▼ {comp['orders_growth']}%"
        
        blocks.append({
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": f"*Net Revenue:*\n${summary['net_revenue']:,.2f} ({rev_trend})"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Completed Orders:*\n{summary['completed_orders']:,} ({ord_trend})"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Average Order Value:*\n${summary['aov']:,.2f}"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Transaction Failure Rate:*\n{summary['failed_rate']}%"
                }
            ]
        })

        # Add footer/actions
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"Reports Engine Daemon | Time: {data.get('execution_time', 'N/A')}"
                }
            ]
        })

        payload = {"blocks": blocks}

        # Save simulated Slack payload for inspection
        self._write_mock_slack(data, alerts, payload)

        try:
            logger.info("Sending Slack webhook notification...")
            req_data = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(
                webhook_url, 
                data=req_data, 
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            # Short timeout to avoid hanging
            with urllib.request.urlopen(req, timeout=5) as response:
                res_body = response.read().decode('utf-8')
                if res_body == "ok":
                    logger.info("Slack notification posted successfully!")
                    return True
                else:
                    logger.warning(f"Slack returned unexpected response: {res_body}")
                    return False
        except Exception as e:
            logger.error(f"Failed to post Slack notification: {e}")
            return False

    def _write_mock_slack(self, data, alerts, payload=None):
        """Helper to output a simulated Slack JSON payload to exports folder."""
        export_dir = self.config['reporting'].get('export_dir', 'exports')
        os.makedirs(export_dir, exist_ok=True)
        slack_sim_path = os.path.join(export_dir, f"slack_payload_{data['date']}.json")
        
        if not payload:
            # Generate a default mock payload if not passed
            summary = data["summary"]
            payload = {
                "text": f"Daily E-Commerce Report Summary: {data['date']}",
                "net_revenue": summary["net_revenue"],
                "completed_orders": summary["completed_orders"],
                "alerts": alerts
            }
            
        with open(slack_sim_path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2)
        logger.info(f"Simulated Slack webhook payload saved for inspection: {slack_sim_path}")
