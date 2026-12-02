AI-Enabled Foreign Product Trading System

A Flask + SQLite web app for browsing international products. Prices are stored in each product's local currency and converted to INR using live exchange rates. The app also gives AI-based product recommendations and screens orders with an explainable fraud-risk score.

Demo project for learning. No real payments are taken.

Features
🛍️ Browse products from Japan, South Korea, Germany, Italy, France, UK, USA, China and Switzerland
💱 Live INR conversion (JPY, KRW, EUR, GBP, USD, CNY, CHF) using the Frankfurter API (ECB data, no API key)
🔎 Search by name, country or tag, and filter by category
🤖 Recommendations using TF-IDF + cosine similarity on product name, category, description and tags
🛡️ Fraud screening with transparent rules and a 0-100 risk score
👤 Register / login with hashed passwords
🧑‍💼 Admin page to approve or reject flagged orders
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
.gitignore
templates/   base.html  home.html  product.html  auth.html  orders.html  admin.html
static/      style.css
Run Locally
bash
git clone https://github.com/faizal-afk/Trading-Systems-.git
cd Trading-Systems-
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
python app.py

Open http://127.0.0.1:5000

The database (trading.db) is created automatically on the first run.

Make a user an admin

Option 1: set an environment variable before starting, then register with that email.

bash
set ADMIN_EMAIL=your-email@example.com        # Windows (cmd)
# export ADMIN_EMAIL=your-email@example.com   # macOS / Linux
python app.py

Option 2: register normally, then run in SQLite:

sql
UPDATE users SET role='admin' WHERE email='your-email@example.com';
Optional settings
Variable	Purpose
SECRET_KEY	Session secret. Set a strong value outside local testing
ADMIN_EMAIL	This email becomes admin when it registers
DB_PATH	Custom path for the SQLite file
FLASK_DEBUG=1	Turn on debug mode for development
Screenshots
<img width="925" height="467" alt="image" src="https://github.com/user-attachments/assets/e17b27d0-9138-4839-857a-dd6f4a8f2dd5" /><img width="563" height="251" alt="image" src="https://github.com/user-attachments/assets/916a3b3f-59ff-4629-b7b6-3c6552620983" /><img width="294" height="201" alt="image" src="https://github.com/user-attachments/assets/7b0f2e4c-7492-421c-8bde-ea04b22e217a" /><img width="281" height="267" alt="image" src="https://github.com/user-attachments/assets/895419d5-5c9c-48ce-b2b9-a8cf473b0032" /><img width="539" height="176" alt="image" src="https://github.com/user-attachments/assets/52c75542-6d1b-4a1a-b98d-2560e65c522f" />





Limitations
Local-currency prices are sample values.
ECB rates are reference rates, updated once per working day, not bank buy/sell rates.
No real payments, customs or shipping.
Before any public deployment: set a strong SECRET_KEY, keep debug mode off, and add CSRF protection and rate limiting.
