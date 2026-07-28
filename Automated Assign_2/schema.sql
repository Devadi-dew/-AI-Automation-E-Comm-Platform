CREATE TABLE IF NOT EXISTS orders (
    order_id SERIAL PRIMARY KEY,
    customer_name VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    delivery_status VARCHAR(50) NOT NULL,
    delivery_time TIMESTAMP NOT NULL
);

-- Insert sample data
INSERT INTO orders (customer_name, city, delivery_status, delivery_time) VALUES
('Amit Sharma', 'Delhi', 'Delivered', '2023-10-26 10:00:00'),
('Priya Singh', 'Mumbai', 'Failed', '2023-10-26 11:30:00'),
('Rahul Verma', 'Bangalore', 'Failed', '2023-10-26 12:15:00'),
('Sneha Gupta', 'Delhi', 'Failed', '2023-10-26 14:00:00'),
('Vikram Patel', 'Mumbai', 'Delivered', '2023-10-26 15:45:00'),
('Anjali Desai', 'Chennai', 'Failed', '2023-10-26 16:30:00'),
('Rohan Kapoor', 'Delhi', 'Failed', '2023-10-26 17:00:00'),
('Kavita Joshi', 'Bangalore', 'Delivered', '2023-10-26 18:20:00'),
('Arjun Reddy', 'Hyderabad', 'Failed', '2023-10-26 19:00:00'),
('Neha Jain', 'Mumbai', 'Failed', '2023-10-26 19:45:00');
