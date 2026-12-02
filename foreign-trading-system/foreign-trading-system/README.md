# AI-Enabled Foreign Product Trading System
Flask + SQLite demonstration: browse international products priced in local currencies (JPY, KRW, EUR, GBP, USD, CNY, CHF) and converted to INR with live exchange rates, get content-based recommendations, register/login, place demo orders, and review flagged transactions.

## Live INR exchange rates
Each product has a local-currency price. Rates come from the free Frankfurter API (European Central Bank data, no API key), are cached for 1 hour, and fall back to the last cached rate, then to built-in approximate rates if you are offline. Every order stores the currency and the rate used.

## AI product recommendations
TF-IDF vectorization + cosine similarity over product names, categories, descriptions and tags. This is content-based similarity, not deep learning.

## Fraud screening
An explainable rule-based demo checks:
- total >= ₹50,000: +40 points
- quantity >= 6: +25 points
- quantity >= 10: +15 points
- 3 or more previous orders by the account in the last 10 minutes: +30 points
A score >= 50 marks the order `Pending manual review`. Admin can approve/reject. This is NOT a trained ML model or bank-grade fraud detection.

## Run
python -m venv venv
Windows: venv\\Scripts\\activate
pip install -r requirements.txt
python app.py
Open http://127.0.0.1:5000

Register a user, then to make that user admin run in SQLite:
UPDATE users SET role='admin' WHERE email='your-email@example.com';

Limitations: local-currency prices are sample values; no real payments, customs or shipping. ECB rates are reference rates updated once per working day, not bank buy/sell rates. Set a strong SECRET_KEY, disable debug mode and add CSRF/rate limiting before deployment.

## Project structure
```
app.py
requirements.txt
templates/  base.html home.html product.html auth.html orders.html admin.html
static/     style.css
```
