import os
import time
import yaml
import logging
import subprocess
import sys
from datetime import datetime, timedelta

# Set up logging for scheduler
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] Scheduler: %(message)s',
    handlers=[
        logging.FileHandler("logs/scheduler.log", encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("DailyReports.Scheduler")

def load_config(config_path="config.yaml"):
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

def run_report_job(config_path="config.yaml", target_date_str=None):
    """Executes the reporting script as a separate process."""
    cmd = [sys.executable, "main.py", "--config", config_path]
    if target_date_str:
        cmd.extend(["--date", target_date_str])
        
    logger.info(f"Running report command: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        logger.info("Report execution finished successfully.")
        # Log summary recap from stdout
        for line in result.stdout.splitlines():
            if "RECAP" in line or "Target Date:" in line or "Revenue:" in line or "Report File:" in line:
                logger.info(f"Job Output: {line}")
    except subprocess.CalledProcessError as e:
        logger.error(f"Report execution failed with exit code {e.returncode}!")
        logger.error(f"Error output:\n{e.stderr}")
    except Exception as ex:
        logger.exception(f"Unexpected error running report: {ex}")

def main():
    logger.info("Starting Daily Order Reports Scheduler Daemon...")
    config = load_config()
    target_hour = config['reporting'].get('target_hour', 0)
    logger.info(f"Scheduled hour configured to run daily at: {target_hour:02d}:05 (Local Time)")
    
    last_run_date = None

    # For testing, we can check if it's the right hour.
    # In production, we loop and sleep.
    try:
        while True:
            now = datetime.now()
            current_date_str = now.strftime("%Y-%m-%d")
            
            # Trigger report shortly after midnight (e.g. 5 minutes past target_hour)
            # We want to report on the PREVIOUS day's transactions
            if now.hour == target_hour and now.minute >= 5:
                if last_run_date != current_date_str:
                    yesterday = now - timedelta(days=1)
                    yesterday_str = yesterday.strftime("%Y-%m-%d")
                    logger.info(f"Target hour matched. Executing report for yesterday: {yesterday_str}")
                    
                    run_report_job(target_date_str=yesterday_str)
                    last_run_date = current_date_str
                    logger.info(f"Job logged complete. Next execution scheduled for tomorrow.")
            
            # Sleep for 1 minute before checking again
            time.sleep(60)
            
    except KeyboardInterrupt:
        logger.info("Scheduler daemon stopped by user keyboard interrupt.")
    except Exception as e:
        logger.exception(f"Scheduler daemon crashed due to unhandled exception: {e}")

if __name__ == "__main__":
    main()
