import os
import sys
import argparse
import logging
from datetime import datetime, timedelta
import yaml

from database import init_db, generate_mock_data
from analyzer import OrderAnalyzer
from generator import ReportGenerator
from notifier import ReportNotifier

def setup_logging():
    """Sets up a robust logging configuration targeting console and file outputs."""
    os.makedirs("logs", exist_ok=True)
    
    # Root logger
    root_logger = logging.getLogger("DailyReports")
    root_logger.setLevel(logging.INFO)
    
    # Clear existing handlers
    root_logger.handlers = []

    # File Handler
    log_format = logging.Formatter('%(asctime)s [%(levelname)s] %(name)s: %(message)s')
    file_handler = logging.FileHandler("logs/reporting.log", encoding='utf-8')
    file_handler.setFormatter(log_format)
    file_handler.setLevel(logging.INFO)
    root_logger.addHandler(file_handler)

    # Console Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_format = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s')
    console_handler.setFormatter(console_format)
    console_handler.setLevel(logging.INFO)
    root_logger.addHandler(console_handler)

    return root_logger

def main():
    logger = setup_logging()
    
    parser = argparse.ArgumentParser(description="Automate Daily Order Reports for E-Commerce Platforms")
    parser.add_argument(
        "--config", 
        default="config.yaml", 
        help="Path to configuration file"
    )
    parser.add_argument(
        "--date", 
        help="Target date for the report (format: YYYY-MM-DD). Defaults to yesterday."
    )
    parser.add_argument(
        "--gen-mock", 
        action="store_true", 
        help="Initialize database and pre-generate high-volume mock orders data."
    )
    parser.add_argument(
        "--mock-days", 
        type=int, 
        default=7, 
        help="Number of days of mock data to generate (used with --gen-mock)."
    )
    parser.add_argument(
        "--mock-volume", 
        type=int, 
        default=12000, 
        help="Number of orders to generate per day (used with --gen-mock)."
    )

    args = parser.parse_args()

    # 1. Load config
    if not os.path.exists(args.config):
        logger.error(f"Configuration file not found: {args.config}")
        sys.exit(1)
        
    with open(args.config, 'r') as f:
        config = yaml.safe_load(f)

    db_path = config['database'].get('sqlite_path', 'data/ecommerce.db')

    # 2. Database Initialization & Mocking
    if args.gen_mock or not os.path.exists(db_path):
        logger.info("Setting up database structure...")
        init_db(db_path)
        logger.info("Populating mock data pipeline...")
        generate_mock_data(db_path, num_days=args.mock_days, orders_per_day=args.mock_volume)
        if args.gen_mock:
            logger.info("Mock generation run complete. Exiting.")
            sys.exit(0)

    # 3. Calculate target date (defaults to yesterday)
    if args.date:
        target_date_str = args.date
    else:
        yesterday = datetime.now() - timedelta(days=1)
        target_date_str = yesterday.strftime("%Y-%m-%d")

    logger.info(f"Initiating report execution sequence for date: {target_date_str}")

    try:
        # 4. Perform database analytics
        analyzer = OrderAnalyzer(db_path, chunk_size=config['performance'].get('chunk_size', 50000))
        report_data = analyzer.analyze_day(target_date_str)
        
        # Add execution time details
        report_data["execution_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Check if we have order data for this date
        if report_data["summary"]["total_orders"] == 0:
            logger.warning(f"No order records found for {target_date_str}. Generating empty report.")

        # 5. Compile report layout (HTML + base64 charts)
        generator = ReportGenerator(args.config)
        report_filepath, alerts = generator.generate(report_data)

        # 6. Deliver notifications
        notifier = ReportNotifier(args.config)
        email_sent, slack_sent = notifier.notify(report_filepath, report_data, alerts)

        # Print final status recap
        logger.info("=========================================")
        logger.info("EXECUTION SUMMARY RECAP")
        logger.info(f"Target Date: {target_date_str}")
        logger.info(f"Orders Aggregated: {report_data['summary']['completed_orders']} completed, {report_data['summary']['failed_orders']} failed")
        logger.info(f"Total Revenue: {config['reporting']['currency']}{report_data['summary']['net_revenue']:,.2f}")
        logger.info(f"Report File: {report_filepath}")
        logger.info(f"Notifications: Email Sent={email_sent}, Slack Alert Sent={slack_sent}")
        if alerts:
            logger.warning(f"Alerts Triggered: {len(alerts)}")
            for idx, alert in enumerate(alerts, 1):
                logger.warning(f"  {idx}. {alert}")
        logger.info("=========================================")

    except Exception as e:
        logger.exception(f"Fatal error occurred during report generation: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
