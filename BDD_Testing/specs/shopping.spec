E-Commerce Shopping Platform
===========================

Product Search and Filtering
---------------------------

* Open the homepage at "https://shop.example.com" and click the search textbox then enter product name "iPhone 15" and click the search button
* Check that search results are displayed and verify that approximately 25 products are shown on the first page
* Maybe click on some filters like price range or brand and perhaps sort by price or rating depending on what the user prefers

Shopping Cart Management
-----------------------

* Add product with ID "PROD_12345" to cart and enter quantity 3 then navigate to cart page
* Verify cart total equals 299.99 and check that shipping cost is calculated correctly
* Update quantity to 5 items and ensure the total price updates and confirm the cart contents are saved

| ProductID | Name        | Price  | Quantity | Total   |
|-----------|-------------|--------|----------|---------|
| PROD_001  | Laptop      | 999.00 | 1        | 999.00  |
| PROD_002  | Mouse       | 29.99  | 2        | 59.98   |
| PROD_003  | Keyboard    | 79.50  | 1        | 79.50   |

Checkout Process
---------------

Given the user has items in cart
* Assume the user has a valid payment method
* Precondition: The user is logged into their account
* Navigate to checkout page and fill billing address with "123 Main St, City, State 12345" then select payment method "Credit Card" and enter card number "4111-1111-1111-1111" with expiry "12/25" and CVV "123"
* Click place order button and verify order confirmation page loads and check that order number is generated and email confirmation is sent to "customer@email.com"
* The system should generally process the payment within 5000 milliseconds and typically redirect to success page

Inventory Management
-------------------
tags: admin

* Login to admin panel at "/admin/inventory" using credentials "admin" / "secret123"
* Click "Add Product" button and fill product details form then upload product image from "C:\uploads\product_images\sample.jpg" and set stock quantity to 100 units
* Verify product appears in inventory list and ensure stock levels are updated correctly
* Check that low stock alerts are triggered when inventory falls below 10 items and confirm notification emails are sent

Order Processing Workflow
-------------------------

* Process order #ORD_789456 and update status to "Processing" then assign to fulfillment team and generate shipping label
* Verify order status is updated in the system and check that customer receives status update email and ensure tracking information is available
* Update inventory levels for ordered items and confirm stock quantities are reduced and validate that backorder logic works correctly for out-of-stock items
* The fulfillment process should typically complete within 2400 seconds and often requires manual verification for orders exceeding 500.00 in value

Customer Support Integration
---------------------------

* Navigate to customer support portal and create new ticket with subject "Defective Product" then attach image file located at "/home/user/downloads/defect_photo.png"
* Verify ticket is created with ID "TKT_98765" and check that auto-response is sent to customer
* Maybe the support agent will respond within 24 hours or perhaps escalate to supervisor depending on the issue severity