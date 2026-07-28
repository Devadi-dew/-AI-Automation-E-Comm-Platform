# Logistics Automation: Failed Deliveries Alert

This repository contains an automated n8n workflow solution for a high-volume logistics platform to monitor failed deliveries and send instant summary alerts to the operations team.

## Problem Statement

The operations team needs to monitor failed deliveries in real time and receive instant alerts for quick resolution. The goal of this project is to automate the collection of failed delivery data from a PostgreSQL database, aggregate it by city, and send formatted email alerts to the operations team every hour.

## Deliverables Included

1. **`schema.sql`**: PostgreSQL database schema and sample insert statements to populate test data.
2. **`workflow.json`**: The n8n workflow export containing all nodes, logic, and configurations.
3. **`README.md`**: This document explaining workflow logic, setup steps, and how to test the solution.

## Workflow Logic

The n8n workflow automates the following steps:
1. **Schedule Trigger**: The workflow is triggered automatically every 1 hour.
2. **PostgreSQL Query**: Connects to the PostgreSQL database and executes a `SELECT` query to fetch failed orders. The query aggregates the failed deliveries by city (`GROUP BY city`) and counts them, while also returning the specific `order_id`s in an array (`ARRAY_AGG`).
3. **Format HTML Table (Code Node)**: Iterates over the items returned by the PostgreSQL node and formats the data into a clear, readable HTML summary table.
4. **Send Alert Email**: Sends the HTML summary table via email to the operations team using an SMTP or Email sending node.
5. **Error Trigger (Error Handling)**: The workflow includes an `Error Trigger` node that catches any failures (e.g., database connection issues, email failure) and sends an urgent error notification email with the error message and failing node to ensure rapid troubleshooting.

## Setup Instructions

### 1. Database Setup

1. Make sure you have a PostgreSQL database instance running.
2. Run the SQL statements found in `schema.sql` on your PostgreSQL database. This will create an `orders` table and populate it with sample data representing delivered and failed orders.

### 2. n8n Setup

1. Install and start n8n locally (e.g., using `npx n8n`) or use an n8n cloud instance.
2. Go to your n8n dashboard and create a new workflow.
3. Click on the options menu (top right) and select **Import from File**. Select the `workflow.json` file provided in this repository.
4. Set up your **Credentials**:
   - Update the **PostgreSQL Query** node with your PostgreSQL database credentials.
   - Update the **Send Alert Email** and **Send Error Email** nodes with your SMTP credentials or email provider of choice.

## Testing the Solution

1. Open the imported workflow in n8n.
2. Click **Execute Workflow** at the bottom to trigger a manual run.
3. **Verify PostgreSQL Output**: Check the output of the PostgreSQL node to ensure it successfully retrieved the aggregated failed delivery data.
4. **Verify Email Output**: Check the inbox of the destination email address (configured in the Send Email node). You should receive an email with the subject "Hourly Alert: Failed Deliveries Summary" and an HTML table detailing the failures by city.
5. **Test Error Handling**: Introduce an intentional error (e.g., provide wrong database credentials in the Postgres node) and execute the workflow. Ensure that the Error Trigger fires and sends an error notification email.
6. **Activate**: Once tested, toggle the workflow switch to **Active** so it runs automatically based on the schedule.
