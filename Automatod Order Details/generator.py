import os
import io
import base64
import yaml
import logging
from datetime import datetime
from jinja2 import Environment, FileSystemLoader

# Set matplotlib backend to non-interactive 'Agg' before importing pyplot
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

logger = logging.getLogger("DailyReports.Generator")

class ReportGenerator:
    def __init__(self, config_path, templates_dir="templates"):
        self.templates_dir = templates_dir
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
            
        self.export_dir = self.config['reporting'].get('export_dir', 'exports')
        os.makedirs(self.export_dir, exist_ok=True)
        
        # Configure JINJA2 environment
        self.jinja_env = Environment(loader=FileSystemLoader(self.templates_dir))

    def generate(self, report_data):
        """Generates the HTML report with embedded base64 charts."""
        date_str = report_data["date"]
        logger.info(f"Generating report for {date_str}...")
        
        # 1. Check Alert Thresholds
        alerts = self._check_thresholds(report_data)
        
        # 2. Render Charts to Base64
        charts = self._generate_all_charts(report_data)
        
        # 3. Load Template & Render
        template = self.jinja_env.get_template("report_template.html")
        
        rendered_html = template.render(
            date=date_str,
            summary=report_data["summary"],
            comparison=report_data["comparison"],
            categories=report_data["categories"],
            top_products=report_data["top_products"],
            payment_methods=report_data["payment_methods"],
            countries=report_data["countries"],
            charts=charts,
            alerts=alerts,
            execution_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        
        # 4. Save HTML report
        report_filename = f"report_{date_str}.html"
        report_filepath = os.path.join(self.export_dir, report_filename)
        
        with open(report_filepath, 'w', encoding='utf-8') as f:
            f.write(rendered_html)
            
        logger.info(f"Report generated successfully: {report_filepath}")
        return report_filepath, alerts

    def _check_thresholds(self, data):
        """Checks metrics against thresholds defined in config.yaml."""
        alerts = []
        rep_conf = self.config['reporting']
        
        net_revenue = data["summary"]["net_revenue"]
        failed_rate = data["summary"]["failed_rate"]
        
        revenue_threshold = rep_conf.get("low_revenue_threshold", 0.0)
        failed_threshold = rep_conf.get("failed_order_percent_threshold", 100.0)
        
        if net_revenue < revenue_threshold:
            alerts.append(
                f"Low Revenue Alert: Net sales of ${net_revenue:,.2f} fell below the daily threshold of ${revenue_threshold:,.2f}."
            )
            
        if failed_rate > failed_threshold:
            alerts.append(
                f"High Failure Rate: {failed_rate}% of transactions failed today (Threshold: {failed_threshold}%)."
            )
            
        return alerts

    def _apply_chart_theme(self, fig, ax):
        """Applies a custom dark theme matching the dashboard styling."""
        dark_bg = '#131a30'  # --bg-secondary
        text_color = '#94a3b8'  # --text-secondary

        fig.patch.set_facecolor(dark_bg)
        ax.set_facecolor(dark_bg)
        
        # Text and label colors
        ax.title.set_color(text_color)
        ax.xaxis.label.set_color(text_color)
        ax.yaxis.label.set_color(text_color)
        ax.tick_params(colors=text_color, which='both', labelsize=8)
        
        # Spines
        for spine in ax.spines.values():
            spine.set_color('#1c2646')
            
        # Grid lines
        ax.grid(True, color=(1.0, 1.0, 1.0, 0.05), linestyle='--', linewidth=0.5)

    def _fig_to_base64(self, fig):
        """Converts a matplotlib figure to a base64 encoded PNG string."""
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', dpi=150, facecolor=fig.get_facecolor(), edgecolor='none')
        buf.seek(0)
        img_str = base64.b64encode(buf.read()).decode('utf-8')
        plt.close(fig)
        return img_str

    def _generate_all_charts(self, report_data):
        """Generates all matplotlib plots for the report and returns base64 strings."""
        return {
            "hourly": self._generate_hourly_chart(report_data["hourly"]),
            "payments": self._generate_payment_chart(report_data["payment_methods"]),
            "countries": self._generate_countries_chart(report_data["countries"])
        }

    def _generate_hourly_chart(self, hourly_data):
        """Generates a line chart showing order density over the hours of the day."""
        hours = [h["hour"] for h in hourly_data]
        counts = [h["order_count"] for h in hourly_data]
        revenues = [h["revenue"] for h in hourly_data]
        
        fig, ax1 = plt.subplots(figsize=(8, 3.2))
        self._apply_chart_theme(fig, ax1)
        
        color = '#6366f1'  # Indigo
        ax1.set_xlabel('Hour of Day (UTC)')
        ax1.set_ylabel('Completed Orders', color=color)
        
        # Smoothed line plot for orders
        x = np.arange(len(hours))
        ax1.plot(x, counts, color=color, linewidth=2, label='Orders Count')
        ax1.fill_between(x, counts, alpha=0.1, color=color)
        ax1.tick_params(axis='y', labelcolor=color)
        
        # Instantiate a second axes that shares the same x-axis for revenue
        ax2 = ax1.twinx()
        self._apply_chart_theme(fig, ax2)
        ax2.grid(False) # Turn off grid for second axes to avoid duplicate lines
        
        color_rev = '#14b8a6'  # Teal
        ax2.set_ylabel('Revenue ($)', color=color_rev)
        ax2.plot(x, revenues, color=color_rev, linewidth=1.5, linestyle='--', label='Revenue')
        ax2.tick_params(axis='y', labelcolor=color_rev)
        
        # Set x-ticks
        plt.xticks(x, hours)
        ax1.set_title("Hourly Distribution of Orders & Revenue", fontsize=10, fontweight='bold', pad=10)
        
        fig.tight_layout()
        return self._fig_to_base64(fig)

    def _generate_payment_chart(self, payment_data):
        """Generates a donut chart displaying payment method splits."""
        labels = [p["payment_method"] for p in payment_data]
        sizes = [p["count"] for p in payment_data]
        
        fig, ax = plt.subplots(figsize=(3.5, 3.2))
        self._apply_chart_theme(fig, ax)
        ax.grid(False)
        
        # Custom color scheme matching theme
        colors = ['#6366f1', '#14b8a6', '#3b82f6', '#f59e0b', '#ef4444']
        
        # Plot donut
        wedges, texts, autotexts = ax.pie(
            sizes, 
            labels=labels, 
            autopct='%1.0f%%', 
            startangle=90, 
            colors=colors[:len(labels)],
            wedgeprops=dict(width=0.4, edgecolor='#131a30', linewidth=2),
            textprops=dict(color='#94a3b8', fontsize=7.5)
        )
        
        # Style autopct text inside wedges
        for autotext in autotexts:
            autotext.set_color('#ffffff')
            autotext.set_fontsize(7.5)
            autotext.set_weight('bold')
            
        ax.set_title("Transaction Share", fontsize=9, fontweight='bold', pad=10)
        return self._fig_to_base64(fig)

    def _generate_countries_chart(self, country_data):
        """Generates a horizontal bar chart of top country performance."""
        # Limit to top 5 countries
        data = country_data[:5]
        countries = [c["country"] for c in data][::-1] # Reverse for horizontal bar layout
        revenues = [c["revenue"] for c in data][::-1]
        
        fig, ax = plt.subplots(figsize=(3.5, 3.2))
        self._apply_chart_theme(fig, ax)
        
        y_pos = np.arange(len(countries))
        bars = ax.barh(y_pos, revenues, color='#14b8a6', height=0.55, edgecolor='none')
        
        # Customizing axes
        ax.set_yticks(y_pos)
        ax.set_yticklabels(countries, fontsize=8)
        ax.set_xlabel('Revenue ($)', fontsize=8)
        
        # Add labels to the ends of the bars
        for bar in bars:
            width = bar.get_width()
            ax.text(
                width + (max(revenues or [1]) * 0.02),
                bar.get_y() + bar.get_height()/2,
                f"${width:,.0f}",
                va='center', 
                ha='left', 
                fontsize=7, 
                color='#94a3b8', 
                weight='semibold'
            )
            
        ax.set_title("Top Sales Regions", fontsize=9, fontweight='bold', pad=10)
        return self._fig_to_base64(fig)
