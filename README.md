# AI-Automation E-Comm Platform
Automating working of  high-volume e-commerce platform that processes thousands of orders daily across major Indian cities. Eliminating these operations of manually generating daily order summary reports, which is time-consuming and error-prone. automating this reporting process using a workflow automation tool.

# Automated Daily Order Reports with n8n

This project deploys a Docker-based n8n workflow that fetches daily e-commerce order data, summarizes it, and emails a report every day at 8:00 AM IST.

The workflow uses a simulated orders API included in this repository, plus a local Mailpit inbox for safe email testing.

Automated Daily Order Reports with n8n

The report includes:

- Total paid orders
- Total revenue
- Top 3 cities by order count
  
## Architecture

This is the workflow as it appears conceptually in the n8n graphical editor:

```mermaid
flowchart LR
  A["Schedule Trigger<br/>8:00 AM IST"] --> B["Code<br/>Build Report Window"]
  B --> C["HTTP Request<br/>Fetch Orders"]
  C --> D["Code<br/>Summarize Orders"]
  D --> E["Email Send<br/>Email Report"]

  F["Error Trigger"] --> G["Code<br/>Build Failure Email"]
  G --> H["Email Send<br/>Email Failure Alert"]
```

Main workflow:

```text
[Schedule Trigger] -> [Code: Build Report Window] -> [HTTP Request: Fetch Orders] -> [Code: Summarize Orders] -> [Email Send: Email Report]
```

Error workflow:

```text
[Error Trigger] -> [Code: Build Failure Email] -> [Email Send: Email Failure Alert]
```

## n8n Graphical Workflow Setup

You can build the workflow manually in the n8n UI using these nodes.

### Main workflow nodes

| Step | n8n node | Node name | Purpose |
| --- | --- | --- | --- |
| 1 | Schedule Trigger | `8:00 AM IST Schedule` | Runs automatically every day at 8:00 AM IST |
| 2 | Code | `Build Report Window` | Calculates the previous day's date in IST |
| 3 | HTTP Request | `Fetch Orders` | Calls the local mock orders API |
| 4 | Code | `Summarize Orders` | Calculates total orders, revenue, and top 3 cities |
| 5 | Email Send | `Email Report` | Sends the daily summary email |

### Error workflow nodes

| Step | n8n node | Node name | Purpose |
| --- | --- | --- | --- |
| 1 | Error Trigger | `Workflow Error Trigger` | Starts when the main workflow fails |
| 2 | Code | `Build Failure Email` | Formats the failure details |
| 3 | Email Send | `Email Failure Alert` | Sends the alert email |

### Important node settings

Schedule Trigger:

```text
Mode: Cron
Expression: 0 8 * * *
Timezone: Asia/Kolkata
```

HTTP Request:

```text
Method: GET
URL: http://mock-orders-api:3000/orders
Query parameter:
  date = {{$json.reportDate}}
Retry on fail: enabled
Max tries: 3
```

Email Send:

```text
SMTP credential: select your SMTP account
From: {{$env.SMTP_FROM_EMAIL}}
To: {{$env.REPORT_RECIPIENT}}
Subject: {{$json.subject}}
Text: {{$json.text}}
HTML: {{$json.html}}
```

## Project Structure

```text
.
|-- .env.example
|-- docker-compose.yml
|-- mock-orders-api/
|   |-- Dockerfile
|   |-- package.json
|   |-- server.js
|   `-- data/orders.json
`-- workflows/
    |-- daily-order-report.workflow.json
    `-- error-handler.workflow.json
```

## How It Works

1. n8n runs the main workflow daily using a cron expression: `0 8 * * *`.
2. The workflow calculates the previous calendar date in `Asia/Kolkata`.
3. It calls the mock source:

   ```text
   GET http://mock-orders-api:3000/orders?date=YYYY-MM-DD
   ```

4. A Code node validates the response and computes:
   - total paid orders
   - total revenue
   - top 3 cities by paid order count
5. The Email Send node sends the report to `REPORT_RECIPIENT`.
6. If the API call, transformation, or email step fails, the error workflow sends a failure alert to `ALERT_RECIPIENT`.

## Deployment Steps

### 1. Create the environment file

Copy the example file:

```bash
cp .env.example .env
```

Update these values in `.env`:

```text
POSTGRES_PASSWORD=change-me
N8N_BASIC_AUTH_PASSWORD=change-me
N8N_ENCRYPTION_KEY=replace-with-a-long-random-string
REPORT_RECIPIENT=ops@example.com
ALERT_RECIPIENT=ops-alerts@example.com
SMTP_FROM_EMAIL=reports@example.com
```

For local testing, the included Mailpit service captures email without sending it to the internet.

### 2. Start the database and mock API

```bash
docker compose up -d postgres mock-orders-api mailpit
```

Optional API smoke test:

```bash
curl "http://localhost:3000/orders?date=2026-07-11"
```

### 3. Import the workflows

```bash
docker compose --profile import run --rm n8n-import
```

Run this import once per fresh database. Running it repeatedly may create duplicate workflows, depending on the n8n version.

### 4. Start n8n

```bash
docker compose up -d n8n
```

Open n8n:

```text
http://localhost:5678
```

Log in using `N8N_BASIC_AUTH_USER` and `N8N_BASIC_AUTH_PASSWORD`.

### 5. Configure SMTP credentials

Create an SMTP credential in n8n named:

```text
SMTP account
```

For local Mailpit testing:

```text
Host: mailpit
Port: 1025
Secure: false
User: leave blank
Password: leave blank
```

For production, replace this with the SMTP settings from the email provider.

After creating the credential, open both email nodes and select that SMTP credential:

- `Email Report`
- `Email Failure Alert`

### 6. Connect the error workflow

In the main workflow settings, set the error workflow to:

```text
Daily Order Report - Error Handler
```

Activate both workflows:

- `Daily Order Report - 8 AM IST`
- `Daily Order Report - Error Handler`

## Testing

### Manual workflow test

In n8n, open `Daily Order Report - 8 AM IST` and click `Execute Workflow`.

With the included sample data and a current run date of July 12, 2026, the workflow reports on July 11, 2026:

```text
Total paid orders: 12
Total revenue: INR 26,688.00
Top cities:
1. Bengaluru: 3 orders
2. Mumbai: 3 orders
3. Delhi: 2 orders
```

View captured emails here:

```text
http://localhost:8025
```

### Error handling test

Stop the mock API:

```bash
docker compose stop mock-orders-api
```

Run the main workflow manually. The workflow should retry the API request, fail gracefully, and trigger the error handler.

Start the mock API again:

```bash
docker compose start mock-orders-api
```

## Reliability Decisions

- **Previous-day reporting:** The workflow runs at 8:00 AM IST and summarizes the previous calendar day, so the report is complete and not affected by partial same-day orders.
- **Dockerized deployment:** n8n, Postgres, the mock API, and Mailpit all run in Docker for repeatable local and server deployment.
- **Postgres persistence:** n8n stores workflows and executions in Postgres instead of an ephemeral container filesystem.
- **Retries:** The HTTP request and email nodes retry transient failures before marking the workflow failed.
- **Validation before reporting:** The summarization step checks that the API returned an orders array and that every paid order has an ID, city, and valid non-negative amount.
- **Graceful failure alerts:** The separate error workflow sends the failing workflow name, execution ID, failed node, and error message.
- **Environment-driven configuration:** Recipients, API URL, auth, and encryption values are configured through `.env`, not hardcoded in the workflow.

## Production Notes

- Replace Mailpit with real SMTP credentials.
- Use a strong `N8N_ENCRYPTION_KEY` and keep it stable after first deployment.
- Put n8n behind HTTPS if exposing it outside a private network.
- Monitor failed executions in n8n and keep the error workflow active.
- Add retention rules for old executions if order volume is high.
