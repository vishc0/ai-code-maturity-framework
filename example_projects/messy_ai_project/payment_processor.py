"""
payment_processor.py — A deliberately messy AI-generated file.
Used to demonstrate the AI Code Maturity Framework scanner output.

This file contains: missing error handling, no logging, long functions,
mixed concerns, and no docstrings. Classic Level 0 / Level 1 code.
"""
import requests
import json

DB_URL = "postgresql://localhost/payments"
STRIPE_KEY = "sk_live_XXXXXXXXXXXX"

def process_payment(user_id, amount, card_number, expiry, cvv, currency="USD"):
    user_data = get_user(user_id)
    if user_data["status"] == "blocked":
        return {"error": "user blocked"}
    
    card_data = {"number": card_number, "expiry": expiry, "cvv": cvv}
    
    # validate card
    if len(card_number) != 16:
        return {"error": "bad card"}
    if int(expiry.split("/")[0]) > 12:
        return {"error": "bad expiry"}
    if len(cvv) < 3:
        return {"error": "bad cvv"}
    
    # call stripe
    headers = {"Authorization": f"Bearer {STRIPE_KEY}", "Content-Type": "application/json"}
    payload = {"amount": amount * 100, "currency": currency, "source": card_data, "customer": user_id}
    response = requests.post("https://api.stripe.com/v1/charges", headers=headers, json=payload)
    result = response.json()
    
    # update db
    import psycopg2
    conn = psycopg2.connect(DB_URL)
    cursor = conn.cursor()
    cursor.execute(f"INSERT INTO transactions VALUES ('{user_id}', {amount}, '{result['id']}', NOW())")
    conn.commit()
    
    # send email
    email_payload = {
        "to": user_data["email"],
        "subject": "Payment confirmed",
        "body": f"Your payment of ${amount} was processed. Transaction: {result['id']}"
    }
    requests.post("https://api.sendgrid.com/v3/mail/send", json=email_payload,
                  headers={"Authorization": "Bearer SG.XXXX"})
    
    # log to analytics
    analytics_data = {"event": "payment_success", "user": user_id, "amount": amount, "ts": "now"}
    requests.post("https://analytics.internal/events", json=analytics_data)
    
    # update loyalty points
    cursor.execute(f"UPDATE users SET points = points + {int(amount)} WHERE id = '{user_id}'")
    conn.commit()
    cursor.close()
    conn.close()
    
    return {"success": True, "transaction_id": result["id"]}


def get_user(user_id):
    import psycopg2
    conn = psycopg2.connect(DB_URL)
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM users WHERE id = '{user_id}'")
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return {"id": row[0], "email": row[1], "status": row[2], "points": row[3]}


def refund_payment(transaction_id, user_id, reason):
    import psycopg2
    conn = psycopg2.connect(DB_URL)
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM transactions WHERE id = '{transaction_id}'")
    txn = cursor.fetchone()
    
    if not txn:
        return {"error": "not found"}
    
    if txn[1] != user_id:
        return {"error": "unauthorized"}
    
    headers = {"Authorization": f"Bearer {STRIPE_KEY}"}
    response = requests.post(f"https://api.stripe.com/v1/refunds", 
                             headers=headers, data={"charge": transaction_id})
    refund = response.json()
    
    cursor.execute(f"UPDATE transactions SET status='refunded', reason='{reason}' WHERE id='{transaction_id}'")
    conn.commit()
    
    user = get_user(user_id)
    email_payload = {
        "to": user["email"],
        "subject": "Refund processed",
        "body": f"Your refund has been processed. Reason: {reason}"
    }
    requests.post("https://api.sendgrid.com/v3/mail/send", json=email_payload,
                  headers={"Authorization": "Bearer SG.XXXX"})
    
    cursor.close()
    conn.close()
    return {"success": True, "refund_id": refund["id"]}


def get_transaction_history(user_id, page=1, limit=20):
    import psycopg2
    conn = psycopg2.connect(DB_URL)
    cursor = conn.cursor()
    offset = (page - 1) * limit
    cursor.execute(f"SELECT * FROM transactions WHERE user_id = '{user_id}' LIMIT {limit} OFFSET {offset}")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return [{"id": r[0], "amount": r[1], "status": r[2], "created": str(r[3])} for r in rows]


def update_payment_method(user_id, card_number, expiry, cvv, billing_address):
    user = get_user(user_id)
    
    # tokenize with stripe
    headers = {"Authorization": f"Bearer {STRIPE_KEY}"}
    token_response = requests.post("https://api.stripe.com/v1/tokens",
                                   headers=headers,
                                   data={"card[number]": card_number, "card[exp_month]": expiry.split("/")[0],
                                         "card[exp_year]": expiry.split("/")[1], "card[cvc]": cvv})
    token = token_response.json()
    
    import psycopg2
    conn = psycopg2.connect(DB_URL)
    cursor = conn.cursor()
    cursor.execute(f"UPDATE users SET stripe_token='{token['id']}', billing_address='{billing_address}' WHERE id='{user_id}'")
    conn.commit()
    cursor.close()
    conn.close()
    
    return {"success": True, "token": token["id"]}
