import datetime
import json
import os
from urllib.parse import quote
import urllib.request
import google.auth
from google.auth.transport.requests import Request
from google.oauth2 import service_account

PROJECT_ID = "russianlearningapp-4d08d"


def get_baku_today() -> str:
    baku_now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=4)))
    return baku_now.strftime("%Y-%m-%d")


def get_access_token() -> str:
    raw_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON")
    scopes = [
        "https://www.googleapis.com/auth/datastore",
        "https://www.googleapis.com/auth/firebase.messaging",
    ]
    if raw_json:
        info = json.loads(raw_json)
        creds = service_account.Credentials.from_service_account_info(info, scopes=scopes)
    else:
        creds, _ = google.auth.default(scopes=scopes)
    creds.refresh(Request())
    return creds.token


def list_testers(token: str) -> list[dict]:
    url = f"https://firestore.googleapis.com/v1/projects/{PROJECT_ID}/databases/(default)/documents/testers?pageSize=200"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data.get("documents", [])


def send_fcm_notification(token: str, fcm_token: str, title: str, body: str) -> None:
    url = f"https://fcm.googleapis.com/v1/projects/{PROJECT_ID}/messages:send"
    payload = {
        "message": {
            "token": fcm_token,
            "notification": {"title": title, "body": body},
            "android": {
                "priority": "high",
                "notification": {"channel_id": "daily_reminder_channel"},
            },
        }
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()


def main() -> None:
    today_baku = get_baku_today()
    token = get_access_token()
    docs = list_testers(token)

    sent_count = 0
    for doc in docs:
        fields = doc.get("fields", {})
        is_tester = fields.get("isTester", {}).get("booleanValue", False)
        last_active = fields.get("lastActiveDate", {}).get("stringValue", "")
        fcm_token = fields.get("fcmToken", {}).get("stringValue", "")

        if is_tester and last_active != today_baku and fcm_token:
            try:
                send_fcm_notification(
                    token=token,
                    fcm_token=fcm_token,
                    title="Kiçik bir xatırlatma",
                    body="Bu gün hələ tətbiqə girməmisən. Zəhmət olmasa daxil ol, 2-3 səhifəyə bax, çıx.",
                )
                sent_count += 1
            except Exception as ex:
                doc_name = doc.get("name", "unknown")
                print(f"Göndərilmədi ({quote(doc_name)}): {ex}")

    print(f"Tarix (Bakı): {today_baku}. Göndərilən bildiriş sayı: {sent_count}")


if __name__ == "__main__":
    main()
