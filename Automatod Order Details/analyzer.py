import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import logging

logger = logging.getLogger("DailyReports.Analyzer")

class OrderAnalyzer:
    def __init__(self, db_path, chunk_size=50000):
        self.db_path = db_path
        self.chunk_size = chunk_size

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def analyze_day(self, target_date_str):
        """
        Runs full aggregation queries for the target date.
        Uses optimized SQL aggregations to handle high volume efficiently on the DB side.
        """
        # Parse target date and setup start/end times
        target_date = datetime.strptime(target_date_str, "%Y-%m-%d")
        start_time = target_date.replace(hour=0, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
        end_time = target_date.replace(hour=23, minute=59, second=59).strftime("%Y-%m-%d %H:%M:%S")
        
        # Setup previous day times for trend comparison
        prev_date = target_date - timedelta(days=1)
        prev_start_time = prev_date.replace(hour=0, minute=0, second=0).strftime("%Y-%m-%d %H:%M:%S")
        prev_end_time = prev_date.replace(hour=23, minute=59, second=59).strftime("%Y-%m-%d %H:%M:%S")

        conn = self._get_connection()
        try:
            logger.info(f"Starting analytics pipeline for date: {target_date_str} ({start_time} to {end_time})")
            
            # 1. Core Summary Metrics
            summary = self._fetch_core_summary(conn, start_time, end_time)
            
            # 2. Previous Day comparison
            prev_summary = self._fetch_core_summary(conn, prev_start_time, prev_end_time)
            comparison = self._calculate_trends(summary, prev_summary)
            
            # 3. Category distribution
            categories = self._fetch_category_distribution(conn, start_time, end_time)
            
            # 4. Top selling products
            top_products = self._fetch_top_products(conn, start_time, end_time)
            
            # 5. Payment method breakdown
            payment_methods = self._fetch_payment_methods(conn, start_time, end_time)
            
            # 6. Country sales distribution
            countries = self._fetch_geographic_distribution(conn, start_time, end_time)
            
            # 7. Hourly distribution (useful for load monitoring)
            hourly = self._fetch_hourly_distribution(conn, start_time, end_time)
            
            report_data = {
                "date": target_date_str,
                "summary": summary,
                "comparison": comparison,
                "categories": categories,
                "top_products": top_products,
                "payment_methods": payment_methods,
                "countries": countries,
                "hourly": hourly
            }
            
            logger.info("Analytics pipeline complete.")
            return report_data
            
        finally:
            conn.close()

    def _fetch_core_summary(self, conn, start_time, end_time):
        """Fetches primary order metrics using DB indexes."""
        cursor = conn.cursor()
        
        # Multi-metric aggregation in a single optimized DB pass using conditional aggregation
        query = """
            SELECT 
                COUNT(*) as total_orders,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as completed_orders,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed_orders,
                SUM(CASE WHEN status = 'refunded' THEN 1 ELSE 0 END) as refunded_orders,
                SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) as cancelled_orders,
                SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending_orders,
                SUM(CASE WHEN status = 'completed' THEN total_amount ELSE 0 END) as gross_revenue,
                SUM(CASE WHEN status = 'refunded' THEN total_amount ELSE 0 END) as refunded_amount
            FROM orders
            WHERE created_at BETWEEN ? AND ?
        """
        cursor.execute(query, (start_time, end_time))
        row = cursor.fetchone()
        
        total_orders = row['total_orders'] or 0
        completed_orders = row['completed_orders'] or 0
        failed_orders = row['failed_orders'] or 0
        refunded_orders = row['refunded_orders'] or 0
        cancelled_orders = row['cancelled_orders'] or 0
        pending_orders = row['pending_orders'] or 0
        gross_revenue = row['gross_revenue'] or 0.0
        refunded_amount = row['refunded_amount'] or 0.0
        
        net_revenue = gross_revenue - refunded_amount
        aov = gross_revenue / completed_orders if completed_orders > 0 else 0.0
        failed_rate = (failed_orders / total_orders * 100) if total_orders > 0 else 0.0
        
        return {
            "total_orders": total_orders,
            "completed_orders": completed_orders,
            "failed_orders": failed_orders,
            "refunded_orders": refunded_orders,
            "cancelled_orders": cancelled_orders,
            "pending_orders": pending_orders,
            "gross_revenue": round(gross_revenue, 2),
            "refunded_amount": round(refunded_amount, 2),
            "net_revenue": round(net_revenue, 2),
            "aov": round(aov, 2),
            "failed_rate": round(failed_rate, 2)
        }

    def _calculate_trends(self, current, previous):
        """Calculates growth rate percentages compared to the previous day."""
        def pct_change(curr, prev):
            if not prev:
                return 0.0
            return round(((curr - prev) / prev) * 100, 2)

        return {
            "revenue_growth": pct_change(current["net_revenue"], previous["net_revenue"]),
            "orders_growth": pct_change(current["completed_orders"], previous["completed_orders"]),
            "aov_growth": pct_change(current["aov"], previous["aov"]),
            "failed_rate_diff": round(current["failed_rate"] - previous["failed_rate"], 2)
        }

    def _fetch_category_distribution(self, conn, start_time, end_time):
        """Fetches sales by product category."""
        # Join order_items and orders. Filters by orders created_at using indexes.
        query = """
            SELECT 
                oi.category,
                COUNT(DISTINCT o.id) as unique_orders,
                SUM(oi.quantity) as items_sold,
                SUM(oi.quantity * oi.unit_price) as category_revenue
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE o.created_at BETWEEN ? AND ? AND o.status = 'completed'
            GROUP BY oi.category
            ORDER BY category_revenue DESC
        """
        df = pd.read_sql_query(query, conn, params=(start_time, end_time))
        # Round revenue
        df['category_revenue'] = df['category_revenue'].round(2)
        return df.to_dict(orient="records")

    def _fetch_top_products(self, conn, start_time, end_time, limit=5):
        """Fetches top-selling products by revenue."""
        query = """
            SELECT 
                oi.product_name,
                oi.category,
                SUM(oi.quantity) as units_sold,
                SUM(oi.quantity * oi.unit_price) as revenue
            FROM order_items oi
            JOIN orders o ON oi.order_id = o.id
            WHERE o.created_at BETWEEN ? AND ? AND o.status = 'completed'
            GROUP BY oi.product_id, oi.product_name
            ORDER BY revenue DESC
            LIMIT ?
        """
        df = pd.read_sql_query(query, conn, params=(start_time, end_time, limit))
        df['revenue'] = df['revenue'].round(2)
        return df.to_dict(orient="records")

    def _fetch_payment_methods(self, conn, start_time, end_time):
        """Fetches transactions volume and value per payment processor."""
        query = """
            SELECT 
                payment_method,
                COUNT(*) as count,
                SUM(CASE WHEN status = 'completed' THEN total_amount ELSE 0 END) as revenue
            FROM orders
            WHERE created_at BETWEEN ? AND ?
            GROUP BY payment_method
            ORDER BY revenue DESC
        """
        df = pd.read_sql_query(query, conn, params=(start_time, end_time))
        df['revenue'] = df['revenue'].round(2)
        return df.to_dict(orient="records")

    def _fetch_geographic_distribution(self, conn, start_time, end_time):
        """Fetches sales distribution by country."""
        query = """
            SELECT 
                shipping_country as country,
                COUNT(*) as orders,
                SUM(CASE WHEN status = 'completed' THEN total_amount ELSE 0 END) as revenue
            FROM orders
            WHERE created_at BETWEEN ? AND ?
            GROUP BY shipping_country
            ORDER BY revenue DESC
        """
        df = pd.read_sql_query(query, conn, params=(start_time, end_time))
        df['revenue'] = df['revenue'].round(2)
        return df.to_dict(orient="records")

    def _fetch_hourly_distribution(self, conn, start_time, end_time):
        """Fetches order volume per hour to map busy periods."""
        query = """
            SELECT 
                strftime('%H', created_at) as hour,
                COUNT(*) as order_count,
                SUM(CASE WHEN status = 'completed' THEN total_amount ELSE 0 END) as revenue
            FROM orders
            WHERE created_at BETWEEN ? AND ?
            GROUP BY hour
            ORDER BY hour ASC
        """
        df = pd.read_sql_query(query, conn, params=(start_time, end_time))
        df['revenue'] = df['revenue'].round(2)
        
        # Ensure all 24 hours are represented
        all_hours = pd.DataFrame({'hour': [f"{h:02d}" for h in range(24)]})
        df = pd.merge(all_hours, df, on='hour', how='left').fillna({'order_count': 0, 'revenue': 0.0})
        df['order_count'] = df['order_count'].astype(int)
        
        return df.to_dict(orient="records")
