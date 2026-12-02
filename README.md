AI-Enabled Foreign Product Trading System

A Flask + SQLite web app for browsing international products. Prices are stored in each product's local currency and converted to INR using live exchange rates. The app also gives AI-based product recommendations and screens orders with an explainable fraud-risk score.

Demo project for learning. No real payments are taken.

Features
 Browse products from Japan, South Korea, Germany, Italy, France, UK, USA, China and Switzerland
 Live INR conversion (JPY, KRW, EUR, GBP, USD, CNY, CHF) using the Frankfurter API (ECB data, no API key)
 Search by name, country or tag, and filter by category
 Recommendations using TF-IDF + cosine similarity on product name, category, description and tags
 Fraud screening with transparent rules and a 0-100 risk score
 Register / login with hashed passwords
 Admin page to approve or reject flagged orders
Tech Stack

Python · Flask · SQLite · scikit-learn · Jinja2 · HTML/CSS · REST API (Frankfurter)

How It Works
Live exchange rates

Each product has a local-currency price. The app fetches rates from the Frankfurter API and inverts them to get INR per 1 unit of each currency.

Rates are cached for 1 hour to avoid unnecessary API calls.
If the API fails, it uses the last cached rate, then built-in approximate rates, so the app never crashes.
Every order stores the currency and rate used.
AI product recommendations

Product text is converted to TF-IDF vectors, and cosine similarity finds the most similar products. This is content-based similarity, not deep learning.

Fraud screening (rule-based)
Rule	Points
Order total ≥ ₹50,000	+40
Quantity ≥ 6	+25
Quantity ≥ 10	+15
3+ orders by the same user in 10 minutes	+30

A score of 50 or more sets the order to Pending manual review, and an admin can approve or reject it. This is not a trained ML model or bank-grade fraud detection.

Project Structure
app.py
requirements.txt
README.md
templates/   base.html  home.html  product.html  auth.html  orders.html  admin.html
static/      style.css
Run Locally
bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
python app.py

Open http://127.0.0.1:5000

The database (trading.db) is created automatically on the first run.

Make a user an admin

Register an account, then run in SQLite:

sql
UPDATE users SET role='admin' WHERE email='your-email@example.com';
Screenshots
<img width="920" height="481" alt="image" src="https://github.com/user-attachments/assets/7852b25b-89f9-461d-a436-c58d5f609d22" />

Limitations
Local-currency prices are sample values.
ECB rates are reference rates, updated once per working day, not bank buy/sell rates.
No real payments, customs or shipping.
Before any public deployment: set a strong SECRET_KEY, turn off debug mode, and add CSRF protection and rate limiting.
