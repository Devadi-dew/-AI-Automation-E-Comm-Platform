# Automated Daily Order Reports Workflow (n8n)

This repository contains the solution for the AI Automation Engineer assignment: **Automate Daily Order Reports for a High-Volume E-Commerce Platform**. 

It uses **n8n** running in Docker to automate the extraction, processing, and emailing of daily order summaries.

## Project Structure

- `docker-compose.yml`: Configuration to run n8n locally via Docker, including timezone settings and volume mounts.
- `workflow.json`: The exported n8n workflow containing all the nodes and automation logic.
- `sample_orders.csv`: A sample dataset simulating the e-commerce orders.

---

## 1. Setup Instructions

To run this automation locally, you need to have [Docker](https://docs.docker.com/get-docker/) and [Docker Compose](https://docs.docker.com/compose/install/) installed.

1. **Clone the repository** (or download the files into a single directory).
2. **Start n8n**: Open your terminal in the directory containing `docker-compose.yml` and run:
   ```bash
   docker-compose up -d
   ```
3. **Access n8n**: Open your browser and navigate to `http://localhost:5678`.
4. **Initial Setup**: If this is your first time starting n8n, you will be prompted to create an owner account.

---

## 2. Importing the Workflow

1. In the n8n UI, go to **Workflows** and click **Add Workflow**.
2. Click on the three dots (options menu) in the top right corner and select **Import from File**.
3. Select the `workflow.json` file provided in this repository.
4. The workflow will populate on your canvas.

---

## 3. Workflow Explanation

The workflow consists of 5 main nodes:

1. **Schedule Trigger**: 
   - Configured to run every day at exactly **8:00 AM IST**. 
   - *Note: The Docker container is configured with `GENERIC_TIMEZONE=Asia/Kolkata` to ensure the timezone is accurate.*
2. **Read Sample Orders (Read/Write File)**: 
   - Fetches the `sample_orders.csv` file. 
   - In production, this would connect to a live database or an external API. Here, it mounts a local file to `/data/sample_orders.csv` inside the Docker container.
3. **Extract CSV (Spreadsheet File)**: 
   - Parses the CSV binary data into JSON items so n8n can process it natively.
4. **Process Data (Code Node)**: 
   - Iterates over the items and calculates:
     - **Total Orders**: Count of orders with status 'Completed'.
     - **Total Revenue**: Sum of all completed order values.
     - **Top 3 Cities**: Groups by city, counts occurrences, sorts them, and slices the top 3.
   - Formats the results into a clean text summary.
5. **Send Email (Email Send)**: 
   - Configured to email the generated report to the operations team. *(Note: SMTP credentials need to be provided in the node settings for the email to successfully send).*

---

## 4. Sample Output

When the workflow runs, the Code node generates the following report which is subsequently sent via Email:

```text
Daily Order Summary
===================
Total Orders: 15
Total Revenue: ₹22003.50
Top 3 Cities:
1. Mumbai (4 orders)
2. Delhi (3 orders)
3. Bangalore (3 orders)
```

## Testing the Automation

1. Open the imported workflow in n8n.
2. If you want to test the email functionality, make sure to add your SMTP credentials to the **Send Email** node.
3. Click **Test Workflow** at the bottom of the screen.
4. Check the output of the final node to verify the generated report, and check your inbox if SMTP is configured!
