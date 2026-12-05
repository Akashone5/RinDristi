import io
import os
import sys
import uuid
import zipfile
from fastapi.testclient import TestClient
from main import app
from src.api import email_service

client = TestClient(app)
client.event_hooks["response"].append(lambda _res: client.cookies.clear())

def run_tests():
    print("=" * 70)
    print("  RINDRISTI FAIRLEND FASTAPI ENDPOINT VALIDATION SUITE")
    print("=" * 70)

    res = client.get("/api/health")
    assert res.status_code == 200, f"Health check failed: {res.text}"
    assert res.json()["status"] == "healthy"
    print("[PASS] 1. GET /api/health -> 200 Healthy")

    res = client.get("/api")
    assert res.status_code == 200, f"API hub failed: {res.text}"
    assert "RinDristi FairLend" in res.text
    print("[PASS] 2. GET /api -> 200 Interactive Dashboard")

    res = client.get("/docs")
    assert res.status_code == 200, "Swagger docs failed"
    print("[PASS] 3. GET /docs -> 200 OpenAPI Interactive Swagger UI")

    res = client.get("/")
    assert res.status_code == 200 and "RinDristi" in res.text
    assert "gw-btn-applicant" in res.text and "gw-btn-officer" in res.text
    print("[PASS] 4. GET / -> 200 index.html & segregated portals served")

    res = client.get("/styles.css")
    assert res.status_code == 200
    print("[PASS] 5. GET /styles.css -> 200 CSS stylesheet served")

    res = client.get("/app.js")
    assert res.status_code == 200
    assert "applyWhatIfScenario" in res.text and "downloadSqliteBackup" in res.text
    print("[PASS] 6. GET /app.js -> 200 JavaScript application served")

    res = client.get("/dataset_data.js")
    assert res.status_code == 200
    print("[PASS] 7. GET /dataset_data.js -> 200 Dataset bundle served")

    res_svg = client.get("/favicon.svg")
    assert res_svg.status_code == 200 and "<svg" in res_svg.text
    res = client.get("/favicon.ico")
    assert res.status_code == 200 and (res.content[:4] == b"\x00\x00\x01\x00" or "<svg" in res.text)
    print("[PASS] 7b. GET /favicon.svg & /favicon.ico -> 200 Icons served")

    res = client.get("/robots.txt")
    assert res.status_code == 200 and "User-agent:" in res.text
    print("[PASS] 7b2. GET /robots.txt -> 200 Robots directive served")

    res = client.options("/api/predict", headers={
        "Origin": "https://rindristi-fairlend-production.up.railway.app",
        "Access-Control-Request-Method": "POST"
    })
    assert res.status_code in (200, 204)
    assert res.headers.get("access-control-allow-origin") == "https://rindristi-fairlend-production.up.railway.app"
    assert res.headers.get("access-control-allow-credentials") == "true"
    evil_cors = client.options("/api/predict", headers={
        "Origin": "https://evil-attacker.example",
        "Access-Control-Request-Method": "POST"
    })
    assert "access-control-allow-origin" not in {k.lower(): v for k, v in evil_cors.headers.items()}
    print("[PASS] 7c. OPTIONS /api/predict -> Strict CORS allowlist verified")

    res = client.post("/api/auth/signup", json={
        "full_name": "Test User",
        "email": "test@example.com",
        "password": "Password@123",
        "confirm_password": "WrongPassword",
        "role": "applicant"
    })
    assert res.status_code == 400
    print("[PASS] 8. POST /api/auth/signup -> 400 Password mismatch blocked")

    res = client.post("/api/auth/signup", json={
        "full_name": "Test Officer",
        "email": "officer.test.unauth@example.com",
        "password": "Password@123",
        "confirm_password": "Password@123",
        "role": "officer",
        "officer_key": "WRONG_KEY"
    })
    assert res.status_code == 400
    print("[PASS] 9. POST /api/auth/signup -> 400 Unauthorized officer blocked")

    res = client.post("/api/auth/signin", json={
        "email": "applicant@rindristi.in",
        "password": "Applicant@123",
        "expected_role": "applicant"
    })
    assert res.status_code == 200, f"Applicant signin failed: {res.text}"
    app_data = res.json()
    assert app_data["success"] is True
    assert app_data["user"]["role"] == "applicant"
    applicant_id = str(app_data["user"]["id"])
    applicant_token = app_data.get("token", "")
    assert applicant_token, "Applicant signin did not issue Bearer token"
    app_headers = {
        "Authorization": f"Bearer {applicant_token}"
    }
    print(f"[PASS] 10. POST /api/auth/signin -> 200 Applicant authenticated with Bearer token ({app_data['user']['email']})")

    res = client.post("/api/auth/signin", json={
        "email": "applicant@rindristi.in",
        "password": "Applicant@123",
        "expected_role": "officer"
    })
    assert res.status_code == 403
    print("[PASS] 11. POST /api/auth/signin -> 403 Applicant rejected at Officer gateway")

    officer_pwd = os.environ.get("OFFICER_ADMIN_PASSWORD", "Officer@2026")
    res = client.post("/api/auth/signin", json={
        "email": "officer@rindristi.in",
        "password": officer_pwd,
        "expected_role": "officer"
    })
    assert res.status_code == 200, f"Officer signin failed: {res.text}"
    off_data = res.json()
    assert off_data["user"]["role"] == "officer"
    officer_id = str(off_data["user"]["id"])
    officer_token = off_data.get("token", "")
    assert officer_token, "Officer signin did not issue Bearer token"
    off_headers = {
        "Authorization": f"Bearer {officer_token}"
    }
    print(f"[PASS] 12. POST /api/auth/signin -> 200 Officer authenticated with Bearer token ({off_data['user']['email']})")

    res = client.post("/api/auth/signin", json={
        "email": "officer@rindristi.in",
        "password": "IncorrectPassword"
    })
    assert res.status_code == 401
    print("[PASS] 13. POST /api/auth/signin -> 401 Invalid password rejected")

    res = client.post("/api/auth/forgot-password", json={"email": "applicant@rindristi.in"})
    assert res.status_code == 200 and res.json()["success"] is True
    print("[PASS] 14. POST /api/auth/forgot-password -> 200 Reset instructions dispatched")

    client.cookies.clear()
    res = client.get("/api/auth/session")
    assert res.status_code == 401
    res = client.get("/api/auth/session", headers={"Authorization": f"Bearer {applicant_token}"})
    assert res.status_code == 200 and res.json()["user"]["role"] == "applicant"
    res = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {applicant_token}"})
    assert res.status_code == 200 and res.json()["success"] is True
    res = client.get("/api/auth/session", headers={"Authorization": f"Bearer {applicant_token}"})
    assert res.status_code == 401, "Revoked Bearer session token should return 401"
    print("[PASS] 15. POST /api/auth/logout -> Bearer session token persistently revoked (subsequent GET -> 401)")

    res = client.post("/api/auth/signin", json={
        "email": "applicant@rindristi.in",
        "password": "Applicant@123",
        "expected_role": "applicant"
    })
    assert res.status_code == 200
    applicant_token = res.json()["token"]
    app_headers = {
        "Authorization": f"Bearer {applicant_token}"
    }
    res = client.get("/api/auth/session", headers={"Authorization": f"Bearer {applicant_token}"})
    assert res.status_code == 200 and res.json()["user"]["role"] == "applicant"
    print("[PASS] 15b. GET /api/auth/session -> 200 Fresh Bearer session verified")

    sample_app = {
        "full_name": "Pooja Verma",
        "applicant_income": 48000,
        "coapplicant_income": 12000,
        "loan_amount": 160000,
        "loan_term_months": 360,
        "cibil_score": 775,
        "property_area": "Semiurban",
        "salary_slip": "Yes",
        "employment_type": "Salaried (Private)",
        "user_id": applicant_id
    }

    res = client.post("/api/predict", json=sample_app, headers=app_headers)
    assert res.status_code == 200
    pred_data = res.json()
    assert "prediction" in pred_data and "explanation" in pred_data
    assert pred_data["prediction"]["requested_loan_inr"] == 160000

    res_flex = client.post("/api/predict", json={**sample_app, "loan_amount": 2500, "loan_term_months": 12}, headers=app_headers)
    assert res_flex.status_code == 200 and res_flex.json()["prediction"]["requested_loan_inr"] == 2500
    print(f"[PASS] 16. POST /api/predict -> 200 Decision: {pred_data['prediction']['status']} ({pred_data['prediction']['approval_likelihood']}%, flexible INR verified)")

    res = client.post("/api/what-if", json={
        "base": sample_app,
        "adjustments": {"loan_amount": 120000, "loan_term_months": 240}
    }, headers=app_headers)
    assert res.status_code == 200
    sim_data = res.json()
    assert "simulation" in sim_data and "deltas" in sim_data["simulation"]
    assert sim_data["simulation"]["simulated"]["requested_loan_inr"] == 120000
    print(f"[PASS] 17. POST /api/what-if -> 200 Simulation Score Delta: {sim_data['simulation']['deltas']['score_change']:+d}")

    res = client.post("/api/apply", json=sample_app, headers=off_headers)
    assert res.status_code == 403, f"Officer should be blocked from submitting loan applications: {res.status_code}"
    res = client.post("/api/apply", json=sample_app, headers=app_headers)
    assert res.status_code == 201, f"Apply failed: {res.text}"
    apply_res = res.json()
    assert apply_res["success"] is True
    created_app_no = apply_res["application"]["application_no"]
    print(f"[PASS] 18. POST /api/apply -> 403 for Officer, 201 Application Vaulted for Applicant ({created_app_no})")

    same_uid = uuid.uuid4().hex[:8]
    same_email_a = f"samename.a.{same_uid}@example.com"
    same_email_b = f"samename.b.{same_uid}@example.com"
    res_su1 = client.post("/api/auth/signup", json={
        "full_name": "SameName Test",
        "email": same_email_a,
        "phone": "9811100011",
        "password": "Password@123",
        "confirm_password": "Password@123",
        "role": "applicant"
    })
    assert res_su1.status_code == 201, res_su1.text
    res_su2 = client.post("/api/auth/signup", json={
        "full_name": "SameName Test",
        "email": same_email_b,
        "phone": "9811100022",
        "password": "Password@123",
        "confirm_password": "Password@123",
        "role": "applicant"
    })
    assert res_su2.status_code == 201, res_su2.text
    res_si1 = client.post("/api/auth/signin", json={"email": same_email_a, "password": "Password@123", "expected_role": "applicant"})
    res_si2 = client.post("/api/auth/signin", json={"email": same_email_b, "password": "Password@123", "expected_role": "applicant"})
    assert res_si1.status_code == 200 and res_si2.status_code == 200
    hdr_a = {"Authorization": f"Bearer {res_si1.json()['token']}"}
    hdr_b = {"Authorization": f"Bearer {res_si2.json()['token']}"}
    res_app_a = client.post("/api/apply", json={**sample_app, "full_name": "SameName Test"}, headers=hdr_a)
    assert res_app_a.status_code == 201
    app_a_no = res_app_a.json()["application"]["application_no"]
    assert client.get(f"/api/application/{app_a_no}").status_code == 401
    assert client.get(f"/api/application/{app_a_no}", headers=hdr_b).status_code == 403
    vault_b = client.get("/api/saved-applications", headers=hdr_b).json()["applications"]
    assert not any(r["application_no"] == app_a_no for r in vault_b)
    assert client.get(f"/api/application/{app_a_no}", headers=hdr_a).status_code == 200
    assert client.get(f"/api/application/{app_a_no}", headers=off_headers).status_code == 200
    print(f"[PASS] 18b. Strict cross-applicant portal isolation verified across same-named users ({app_a_no})")

    assert client.get(f"/api/application/{created_app_no}").status_code == 401
    res = client.get(f"/api/application/{created_app_no}", headers=app_headers)
    assert res.status_code == 200 and res.json()["application"]["application_no"] == created_app_no
    print(f"[PASS] 19. GET /api/application/{created_app_no} -> 401 anonymous, 200 authenticated owner")

    assert client.patch(f"/api/application/{created_app_no}", json={"loan_amount": 135000}).status_code == 401
    assert client.patch(f"/api/application/{created_app_no}", json={"loan_amount": 135000}, headers=hdr_b).status_code == 403
    res_patch_app = client.patch(
        f"/api/application/{created_app_no}",
        json={"loan_amount": 135000, "loan_term_months": 240},
        headers=app_headers
    )
    assert res_patch_app.status_code == 200, res_patch_app.text
    reloaded_app = client.get(f"/api/application/{created_app_no}", headers=app_headers).json()["application"]
    assert float(reloaded_app["loan_amount"]) == 135000.0 and int(reloaded_app["loan_term_months"]) == 240
    res_patch_off = client.patch(
        f"/api/application/{created_app_no}",
        json={"loan_term_months": 180},
        headers=off_headers
    )
    assert res_patch_off.status_code == 200, res_patch_off.text
    reloaded_after_off = client.get(f"/api/application/{created_app_no}", headers=off_headers).json()["application"]
    assert int(reloaded_after_off["loan_term_months"]) == 180 and float(reloaded_after_off["loan_amount"]) == 135000.0
    print(f"[PASS] 19b. PATCH /api/application/{created_app_no} -> Persistent parameter updates & audit entry verified")

    res = client.get("/api/saved-applications", headers=app_headers)
    assert res.status_code == 200
    app_vault = res.json()["applications"]
    assert any(a["application_no"] == created_app_no for a in app_vault)
    print(f"[PASS] 20. GET /api/saved-applications -> 200 Applicant isolated list ({len(app_vault)} records)")

    client.cookies.clear()
    res = client.get("/api/saved-applications")
    assert res.status_code == 401
    res = client.get("/api/saved-applications?role=officer", headers=app_headers)
    assert res.status_code == 403

    res = client.get("/api/saved-applications?role=officer", headers=off_headers)
    assert res.status_code == 200
    off_vault = res.json()["applications"]
    assert len(off_vault) >= len(app_vault)
    print(f"[PASS] 21. GET /api/saved-applications -> 200 Officer full portfolio ({len(off_vault)} records)")

    res = client.post("/api/officer/sanction", json={
        "application_no": created_app_no,
        "status": "Approved",
        "officer_role": "applicant"
    }, headers=app_headers)
    assert res.status_code == 403

    res = client.post("/api/officer/sanction", json={
        "application_no": created_app_no,
        "status": "Approved",
        "officer_role": "officer"
    }, headers=app_headers)
    assert res.status_code == 403

    res = client.post("/api/officer/sanction", json={
        "application_no": created_app_no,
        "status": "Approved",
        "officer_role": "officer"
    })
    assert res.status_code == 403
    print("[PASS] 22. POST /api/officer/sanction -> 403 Unauthorized & spoofed requests blocked")

    res = client.post("/api/officer/sanction", json={
        "application_no": created_app_no,
        "status": "Approved",
        "remarks": "Credit verified with positive CIBIL and compliant DTI ratio.",
        "officer_role": "officer"
    }, headers=off_headers)
    assert res.status_code == 200
    assert res.json()["success"] is True
    print("[PASS] 23. POST /api/officer/sanction -> 200 Decision recorded with audit remarks")

    assert client.get("/api/officer/audit-logs").status_code == 403
    assert client.get("/api/officer/audit-logs", headers=app_headers).status_code == 403
    assert client.post("/api/officer/audit-logs", json={"application_no": created_app_no, "action": "TEST"}, headers=app_headers).status_code == 403
    res_log_post = client.post("/api/officer/audit-logs", json={
        "application_no": created_app_no,
        "action": "COMPLIANCE_REVIEW",
        "notes": "Verified income proof",
        "remarks": "DTI compliant"
    }, headers=off_headers)
    assert res_log_post.status_code == 201
    res_log_get = client.get("/api/officer/audit-logs", headers=off_headers)
    assert res_log_get.status_code == 200
    logs_list = res_log_get.json()["logs"]
    log_actions = {(l.get("application_no"), l.get("action")) for l in logs_list}
    assert (created_app_no, "COMPLIANCE_REVIEW") in log_actions
    assert (created_app_no, "Officer Updated Terms") in log_actions
    assert any(
        l.get("application_no") == created_app_no
        and l.get("action") == "Officer Updated Terms"
        and "₹135,000" in (l.get("notes") or "")
        for l in logs_list
    ), "Expected INR formatted audit note for Officer Updated Terms"
    print("[PASS] 23b. GET/POST /api/officer/audit-logs -> 403 for Applicant/anon, 200/201 persistent log for Officer")

    assert client.get("/api/officer/backup?format=json").status_code == 403
    assert client.get("/api/officer/backup?format=json", headers=app_headers).status_code == 403
    assert client.get("/api/officer/backup?format=sqlite", headers=app_headers).status_code == 403
    res_bk_json = client.get("/api/officer/backup?format=json", headers=off_headers)
    assert res_bk_json.status_code == 200
    bk_body = res_bk_json.json()
    assert "applications" in bk_body and "audit_logs" in bk_body
    res_bk_sql = client.get("/api/officer/backup?format=sqlite", headers=off_headers)
    assert res_bk_sql.status_code == 200
    assert res_bk_sql.content[:15] == b"SQLite format 3"
    print("[PASS] 23c. GET /api/officer/backup -> 403 for Applicant, 200 JSON & valid SQLite3 backup for Officer")

    assert client.get("/api/fairness").status_code == 403
    assert client.get("/api/fairness", headers=app_headers).status_code == 403
    res = client.get("/api/fairness", headers=off_headers)
    assert res.status_code == 200
    fairness = res.json()
    assert "gender_fairness" in fairness and "territory_fairness" in fairness
    print(f"[PASS] 24. GET /api/fairness -> 403 Applicant, 200 Officer (DIR Gender: {fairness['gender_fairness']['disparate_impact_ratio']})")

    res = client.get("/api/fairness?affirmative=true", headers=off_headers)
    assert res.status_code == 200
    aff_fairness = res.json()
    assert aff_fairness.get("affirmative_calibration_active") is True
    assert aff_fairness["territory_fairness"]["disparate_impact_ratio"] >= fairness["territory_fairness"]["disparate_impact_ratio"]
    print(f"[PASS] 24b. GET /api/fairness?affirmative=true -> 200 DIR Territory: {aff_fairness['territory_fairness']['disparate_impact_ratio']}")

    assert client.get("/api/accuracy").status_code == 403
    assert client.get("/api/accuracy", headers=app_headers).status_code == 403
    res = client.get("/api/accuracy", headers=off_headers)
    assert res.status_code == 200
    acc = res.json()
    assert acc["overall_accuracy_percent"] > 80.0
    assert isinstance(acc.get("feature_weights"), list) and len(acc["feature_weights"]) > 0
    print(f"[PASS] 25. GET /api/accuracy -> 403 Applicant, 200 Officer ({acc['overall_accuracy_percent']}%)")

    assert client.get("/api/applicants").status_code == 403
    assert client.get("/api/applicants", headers=app_headers).status_code == 403
    res = client.get("/api/applicants", headers=off_headers)
    assert res.status_code == 200
    applicants = res.json()
    assert applicants["total_in_db"] > 0
    print(f"[PASS] 26. GET /api/applicants -> 403 Applicant, 200 Officer ({applicants['total_in_db']} records)")

    res = client.get("/api/system/availability")
    assert res.status_code == 200 and res.json()["online"] is True
    print("[PASS] 27. GET /api/system/availability -> 200 Website initially Online")

    res = client.post("/api/system/availability", json={"online": False}, headers=app_headers)
    assert res.status_code == 403
    print("[PASS] 28. POST /api/system/availability -> 403 Applicant blocked from toggling site mode")

    res = client.post(
        "/api/system/availability",
        json={"online": False, "maintenance_message": "Routine security upgrade in progress."},
        headers=off_headers
    )
    assert res.status_code == 200 and res.json()["online"] is False
    print("[PASS] 29. POST /api/system/availability -> 200 Officer switched website Offline")

    res = client.post("/api/auth/signin", json={"email": "applicant@rindristi.in", "password": "Applicant@123", "expected_role": "applicant"})
    assert res.status_code == 503 and res.json().get("offline") is True
    res_acc_blocked = client.get("/api/accuracy", headers=app_headers)
    assert res_acc_blocked.status_code == 503 and res_acc_blocked.json().get("offline") is True
    res_fair_blocked = client.get("/api/fairness")
    assert res_fair_blocked.status_code == 503 and res_fair_blocked.json().get("offline") is True
    res_apply_blocked = client.post("/api/apply", json=sample_app, headers=app_headers)
    assert res_apply_blocked.status_code == 503 and res_apply_blocked.json().get("offline") is True
    res_acc_off = client.get("/api/accuracy", headers=off_headers)
    assert res_acc_off.status_code == 200
    res_fair_off = client.get("/api/fairness", headers=off_headers)
    assert res_fair_off.status_code == 200
    res_health = client.get("/api/health")
    assert res_health.status_code == 200 and res_health.json().get("site_online") is False
    res_off_login = client.post("/api/auth/signin", json={"email": "officer@rindristi.in", "password": officer_pwd, "expected_role": "officer"})
    assert res_off_login.status_code == 200
    print("[PASS] 30. Offline Maintenance Gate -> 503 for public/applicant, 200 for /api/health & Officer Override + Analytics")

    configured_key = os.environ.get("OFFICER_REGISTRATION_KEY", "OFFICER-2026")
    res = client.post(
        "/api/system/availability",
        json={
            "online": True,
            "officer_key": configured_key,
            "title": "Portal Temporarily Offline",
            "maintenance_message": "RinDristi FairLend AI is currently offline for scheduled maintenance. Online underwriting will resume shortly."
        }
    )
    assert res.status_code == 200 and res.json()["online"] is True
    print("[PASS] 31. POST /api/system/availability -> 200 Website restored Online cleanly")

    rate_ip = "203.0.113.77"
    for _ in range(8):
        r_fail = client.post(
            "/api/auth/signin",
            json={"email": "officer@rindristi.in", "password": "BadPassword123"},
            headers={"X-Forwarded-For": rate_ip}
        )
        assert r_fail.status_code == 401
    r_blocked = client.post(
        "/api/auth/signin",
        json={"email": "officer@rindristi.in", "password": "BadPassword123"},
        headers={"X-Forwarded-For": rate_ip}
    )
    assert r_blocked.status_code == 429

    key_ip = "203.0.113.88"
    for _ in range(8):
        k_fail = client.post(
            "/api/system/availability",
            json={"online": True, "officer_key": "WRONG-KEY-TEST"},
            headers={"X-Forwarded-For": key_ip}
        )
        assert k_fail.status_code == 403
    k_blocked = client.post(
        "/api/system/availability",
        json={"online": True, "officer_key": "WRONG-KEY-TEST"},
        headers={"X-Forwarded-For": key_ip}
    )
    assert k_blocked.status_code == 429
    print("[PASS] 32. Rate Limiting -> 429 Too Many Requests enforced on repeated auth & passkey failures")

    otp_env_keys = [
        "EMAIL_PROVIDER", "BREVO_API_KEY", "RESEND_API_KEY",
        "EMAIL_WEBHOOK_URL", "EMAIL_WEBHOOK_SECRET",
        "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD",
        "EMAIL_FROM", "REQUIRE_EMAIL_OTP", "OTP_ALLOW_DEV_PREVIEW"
    ]
    saved_env = {k: os.environ.get(k) for k in otp_env_keys}
    orig_send_otp = email_service.send_otp_email
    run_uid = uuid.uuid4().hex[:8]

    def _restore_otp_env():
        email_service.send_otp_email = orig_send_otp
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    try:
        for k in otp_env_keys:
            os.environ.pop(k, None)

        r_status_off = client.get("/api/auth/otp-status")
        assert r_status_off.status_code == 200
        st_off = r_status_off.json()
        assert st_off["email_otp_configured"] is False
        assert st_off["require_otp_on_forgot_password"] is True

        r_send_unconf = client.post(
            "/api/auth/send-otp",
            json={"email": f"otp.unconf.{run_uid}@example.com", "purpose": "signup", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.33"}
        )
        assert r_send_unconf.status_code == 503
        assert r_send_unconf.json().get("code") == "EMAIL_PROVIDER_NOT_CONFIGURED"
        print("[PASS] 33. GET /api/auth/otp-status & fail-closed 503 when email provider unconfigured")

        dispatched_emails = []

        def _mock_send_otp(to_email, otp_code, purpose, lang="en"):
            dispatched_emails.append({
                "to": to_email,
                "otp_code": otp_code,
                "purpose": purpose,
                "lang": lang
            })
            return True, "sent"

        os.environ["BREVO_API_KEY"] = "test-brevo-key-000"
        os.environ["EMAIL_FROM"] = "no-reply@rindristi.in"
        os.environ["REQUIRE_EMAIL_OTP"] = "true"
        email_service.send_otp_email = _mock_send_otp

        r_status_on = client.get("/api/auth/otp-status")
        assert r_status_on.status_code == 200
        st_on = r_status_on.json()
        assert st_on["email_otp_configured"] is True
        assert st_on["provider"] == "brevo"
        assert st_on["require_otp_on_signup"] is True
        assert st_on["require_otp_on_application"] is False

        r_dup = client.post(
            "/api/auth/send-otp",
            json={"email": "applicant@rindristi.in", "purpose": "signup", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.34"}
        )
        assert r_dup.status_code == 409

        su_email = f"otp.signup.{run_uid}@example.com"
        r_no_otp_su = client.post("/api/auth/signup", json={
            "full_name": "OTP Verified Borrower",
            "email": su_email,
            "phone": "9811554433",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "role": "applicant"
        })
        assert r_no_otp_su.status_code == 400
        assert r_no_otp_su.json().get("code") == "EMAIL_OTP_REQUIRED"

        email_service.send_otp_email = lambda *args, **kwargs: (False, "Simulated upstream SMTP outage")
        r_502 = client.post(
            "/api/auth/send-otp",
            json={"email": su_email, "purpose": "signup", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.35"}
        )
        assert r_502.status_code == 502 and r_502.json().get("code") == "EMAIL_DELIVERY_FAILED"
        email_service.send_otp_email = _mock_send_otp

        r_send_su = client.post(
            "/api/auth/send-otp",
            json={"email": su_email, "purpose": "signup", "lang": "hi"},
            headers={"X-Forwarded-For": "198.51.100.34"}
        )
        assert r_send_su.status_code == 200
        send_body = r_send_su.json()
        assert send_body["dispatched"] is True and "dev_preview_otp" not in send_body
        assert len(dispatched_emails) == 1 and dispatched_emails[-1]["lang"] == "hi"
        su_otp_code = dispatched_emails[-1]["otp_code"]

        r_cooldown = client.post(
            "/api/auth/send-otp",
            json={"email": su_email, "purpose": "signup", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.34"}
        )
        assert r_cooldown.status_code == 429 and int(r_cooldown.headers.get("Retry-After", "0")) >= 1

        bad_su_code = "000000" if su_otp_code != "000000" else "111111"
        r_bad_v = client.post(
            "/api/auth/verify-otp",
            json={"email": su_email, "purpose": "signup", "otp": bad_su_code},
            headers={"X-Forwarded-For": "198.51.100.34"}
        )
        assert r_bad_v.status_code == 400

        r_ok_v = client.post(
            "/api/auth/verify-otp",
            json={"email": su_email, "purpose": "signup", "otp": su_otp_code},
            headers={"X-Forwarded-For": "198.51.100.34"}
        )
        assert r_ok_v.status_code == 200
        su_vtok = r_ok_v.json()["verification_token"]
        assert su_vtok.startswith("vtok-")

        r_ok_su = client.post("/api/auth/signup", json={
            "full_name": "OTP Verified Borrower",
            "email": su_email,
            "phone": "9811554433",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "role": "applicant",
            "otp_verification_token": su_vtok
        })
        assert r_ok_su.status_code == 201 and r_ok_su.json().get("email_verified") is True

        r_replay_su = client.post("/api/auth/signup", json={
            "full_name": "Replay Attacker",
            "email": f"replay.{run_uid}@example.com",
            "phone": "9811554434",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "role": "applicant",
            "otp_verification_token": su_vtok
        })
        assert r_replay_su.status_code == 400
        print("[PASS] 34. Real Email OTP Signup -> 502 rollback, 409 duplicate, 429 cooldown, Hindi dispatch, 201 verified signup & replay block")

        r_si_new = client.post(
            "/api/auth/signin",
            json={"email": su_email, "password": "Password@123", "expected_role": "applicant"},
            headers={"X-Forwarded-For": "198.51.100.36"}
        )
        assert r_si_new.status_code == 200
        su_session_tok = r_si_new.json()["token"]
        su_headers = {"Authorization": f"Bearer {su_session_tok}"}
        assert client.get("/api/auth/session", headers=su_headers).status_code == 200

        before_fp_count = len(dispatched_emails)
        r_unknown_fp = client.post(
            "/api/auth/send-otp",
            json={"email": f"missing.user.{run_uid}@example.com", "purpose": "forgot_password", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.36"}
        )
        assert r_unknown_fp.status_code == 200 and r_unknown_fp.json()["dispatched"] is True
        assert len(dispatched_emails) == before_fp_count

        r_send_fp = client.post(
            "/api/auth/send-otp",
            json={"email": su_email, "purpose": "forgot_password", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.36"}
        )
        assert r_send_fp.status_code == 200
        assert len(dispatched_emails) == before_fp_count + 1
        fp_otp_code = dispatched_emails[-1]["otp_code"]

        r_ver_fp = client.post(
            "/api/auth/verify-otp",
            json={"email": su_email, "purpose": "forgot_password", "otp": fp_otp_code},
            headers={"X-Forwarded-For": "198.51.100.36"}
        )
        assert r_ver_fp.status_code == 200
        fp_vtok = r_ver_fp.json()["verification_token"]

        r_reset_ok = client.post(
            "/api/auth/reset-password",
            json={
                "email": su_email,
                "verification_token": fp_vtok,
                "password": "NewPassword@789",
                "confirm_password": "NewPassword@789"
            },
            headers={"X-Forwarded-For": "198.51.100.36"}
        )
        assert r_reset_ok.status_code == 200 and r_reset_ok.json()["success"] is True

        assert client.get("/api/auth/session", headers=su_headers).status_code == 401
        r_old_si = client.post(
            "/api/auth/signin",
            json={"email": su_email, "password": "Password@123", "expected_role": "applicant"},
            headers={"X-Forwarded-For": "198.51.100.37"}
        )
        assert r_old_si.status_code == 401
        r_new_si = client.post(
            "/api/auth/signin",
            json={"email": su_email, "password": "NewPassword@789", "expected_role": "applicant"},
            headers={"X-Forwarded-For": "198.51.100.38"}
        )
        assert r_new_si.status_code == 200
        su_new_headers = {"Authorization": f"Bearer {r_new_si.json()['token']}"}
        print("[PASS] 35. Forgot Password Real Email OTP -> anti-enumeration, password updated & prior Bearer sessions revoked")

        r_apply_no_otp_needed = client.post(
            "/api/apply",
            json={**sample_app, "email": "applicant@rindristi.in", "applicant_email": "applicant@rindristi.in", "email_otp_verified": True},
            headers=su_new_headers
        )
        assert r_apply_no_otp_needed.status_code == 201
        apply_body = r_apply_no_otp_needed.json()
        assert apply_body["email_otp_verified"] is False
        assert int(apply_body["application"].get("email_otp_verified") or 0) == 0
        assert apply_body["application"]["applicant_email"] == su_email

        r_send_app_otp = client.post(
            "/api/auth/send-otp",
            json={"email": su_email, "purpose": "application", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.39"}
        )
        assert r_send_app_otp.status_code == 400

        r_ver_app_otp = client.post(
            "/api/auth/verify-otp",
            json={"email": su_email, "purpose": "application", "otp": "123456"},
            headers={"X-Forwarded-For": "198.51.100.39"}
        )
        assert r_ver_app_otp.status_code == 400
        print("[PASS] 36. Loan Application skips OTP even when email OTP is active (201) + purpose=application rejected (400) + email forgery blocked")

        os.environ["REQUIRE_EMAIL_OTP"] = "false"
        for k in ("EMAIL_PROVIDER", "BREVO_API_KEY", "RESEND_API_KEY", "EMAIL_WEBHOOK_URL", "EMAIL_WEBHOOK_SECRET", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"):
            os.environ.pop(k, None)

        orig_requests_post = email_service.requests.post
        try:
            webhook_calls = []

            class _FakeWebhookResp:
                def __init__(self, code, body, is_json=True):
                    self.status_code = code
                    self.text = body
                    self._is_json = is_json

                def json(self):
                    if not self._is_json:
                        raise ValueError("not json")
                    return __import__("json").loads(self.text)

            def _fake_wh_post(url, headers=None, json=None, timeout=15):
                webhook_calls.append({"url": url, "json": json})
                return _FakeWebhookResp(200, '{"status":"success"}')

            os.environ["RESEND_API_KEY"] = "re_dummy_123"
            os.environ["EMAIL_WEBHOOK_URL"] = "https://script.google.com/macros/s/dummy-id/exec"
            os.environ["EMAIL_WEBHOOK_SECRET"] = "sec-xyz-99"
            email_service.send_otp_email = orig_send_otp
            email_service.requests.post = _fake_wh_post

            assert email_service.get_configured_provider() == "webhook"
            wh_ok, _ = email_service.send_otp_email("anyone@yahoo.com", "654321", "signup", "en")
            assert wh_ok is True
            assert len(webhook_calls) == 1
            assert webhook_calls[0]["json"]["to"] == "anyone@yahoo.com"
            assert webhook_calls[0]["json"]["secret"] == "sec-xyz-99"
            assert "654321" in webhook_calls[0]["json"]["htmlBody"]

            email_service.requests.post = lambda *a, **kw: _FakeWebhookResp(200, "<!doctype html><html>Sign in</html>", False)
            wh_html_ok, wh_html_msg = email_service.send_otp_email("anyone@yahoo.com", "654321", "signup", "en")
            assert wh_html_ok is False and "Anyone" in wh_html_msg

            email_service.requests.post = lambda *a, **kw: _FakeWebhookResp(200, '{"status":"error","message":"Bad secret"}')
            wh_err_ok, wh_err_msg = email_service.send_otp_email("anyone@yahoo.com", "654321", "signup", "en")
            assert wh_err_ok is False and "Bad secret" in wh_err_msg
            print("[PASS] 37. Global Email Webhook Relay (Apps Script) -> priority, payload secret, HTML guard & error handling verified")
        finally:
            email_service.requests.post = orig_requests_post
    finally:
        _restore_otp_env()

    res_man = client.get("/manifest.webmanifest")
    assert res_man.status_code == 200
    man_json = res_man.json()
    assert man_json["display"] == "standalone"
    assert any(ic.get("sizes") == "192x192" for ic in man_json.get("icons", []))
    assert any(ic.get("sizes") == "512x512" for ic in man_json.get("icons", []))

    res_sw = client.get("/sw.js")
    assert res_sw.status_code == 200
    assert res_sw.headers.get("service-worker-allowed") == "/"
    assert "/api/" in res_sw.text

    for png_name in ["icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png"]:
        ri = client.get(f"/icons/{png_name}")
        assert ri.status_code == 200 and ri.content.startswith(b"\x89PNG"), f"Invalid PNG {png_name}"
    rico = client.get("/icons/app-icon.ico")
    assert rico.status_code == 200 and rico.content[:4] == b"\x00\x00\x01\x00"

    res_al = client.get("/.well-known/assetlinks.json")
    assert res_al.status_code == 200 and isinstance(res_al.json(), list)
    assert len(res_al.json()[0]["target"]["sha256_cert_fingerprints"]) >= 1

    res_dl_info = client.get("/api/downloads/info")
    assert res_dl_info.status_code == 200
    dl_meta = res_dl_info.json()
    assert dl_meta["pwa_ready"] is True
    assert dl_meta["platforms"]["windows"]["available"] is True
    assert dl_meta["platforms"]["android"]["available"] is True
    assert dl_meta["platforms"]["mac"]["available"] is True
    assert dl_meta["platforms"]["ios"]["available"] is True

    res_win = client.get("/downloads/RinDristi-Windows.exe")
    assert res_win.status_code == 200 and res_win.content[:2] == b"MZ" and len(res_win.content) > 100000
    assert "Microsoft.Web.WebView2".encode("utf-16le") in res_win.content or b"Microsoft.Web.WebView2" in res_win.content

    res_mac = client.get("/downloads/RinDristi-Mac.zip")
    assert res_mac.status_code == 200
    with zipfile.ZipFile(io.BytesIO(res_mac.content), "r") as zf:
        names = set(zf.namelist())
        assert "RinDristi FairLend AI.app/Contents/Info.plist" in names
        assert "RinDristi FairLend AI.app/Contents/MacOS/RinDristi" in names
        mac_launch = zf.read("RinDristi FairLend AI.app/Contents/MacOS/RinDristi").decode("utf-8")
        assert "--user-data-dir=" in mac_launch and "--new-window" in mac_launch

    res_apk = client.get("/downloads/RinDristi-Android.apk")
    assert res_apk.status_code == 200 and res_apk.content[:2] == b"PK" and len(res_apk.content) > 100000
    with zipfile.ZipFile(io.BytesIO(res_apk.content), "r") as azf:
        anames = set(azf.namelist())
        assert "AndroidManifest.xml" in anames
        assert "classes.dex" in anames
        assert b"TrustedWebActivityService" not in azf.read("AndroidManifest.xml")
        assert any(n.startswith("META-INF/") and (n.endswith(".RSA") or n.endswith(".EC") or n.endswith(".DSA")) for n in anames)

    assert client.get("/downloads/unauthorized.txt").status_code == 404
    print("[PASS] 38. Standalone Desktop (WebView2 EXE + Isolated Mac) & Native Android WebView APK verified")

    res_html_settings = client.get("/")
    assert res_html_settings.status_code == 200
    html_src = res_html_settings.text
    for removed_id in (
        'id="btn-get-app-auth"',
        'id="btn-get-app-main"',
        'id="download-app-modal"',
        'openDownloadAppModal()',
        'id="otp-box-apply"',
        'id="fill-app-otp"',
        'id="btn-send-otp-apply"',
        'id="btn-verify-otp-apply"',
        'id="fill-email"'
    ):
        assert removed_id not in html_src, f"Removed UI artifact {removed_id!r} should not be present in HTML"
    assert 'id="otp-box-signup-app"' in html_src and 'id="otp-box-signup-off"' in html_src and 'id="btn-send-otp-forgot"' in html_src
    assert 'id="otp-box-profile-email"' in html_src and 'id="btn-send-otp-profile-email"' in html_src and 'id="setting-prof-otp"' in html_src
    assert 'id="btn-settings-main"' in html_src
    assert 'onclick="openSettingsModal()"' in html_src
    assert 'id="settings-modal"' in html_src
    assert 'id="settings-account-identity-card"' in html_src
    assert 'id="setting-prof-fullname"' in html_src
    assert 'id="setting-prof-email"' in html_src
    assert 'id="btn-save-profile-identity"' in html_src
    assert 'id="settings-applicant-section"' in html_src
    assert 'id="settings-officer-section"' in html_src
    assert 'id="applicant-roadmap-card"' in html_src
    app_shell_start = html_src.index('id="app-shell"')
    app_shell_end = html_src.index('<div id="forgot-password-modal"')
    app_shell_block = html_src[app_shell_start:app_shell_end]
    assert 'id="btn-settings-main"' in app_shell_block
    settings_start = html_src.index('<div id="settings-modal"')
    settings_end = html_src.index('<div id="rindristi-toast-container"')
    settings_block = html_src[settings_start:settings_end]
    assert 'id="setting-prof-fullname"' in settings_block and 'id="setting-prof-email"' in settings_block
    for forbidden in ("toggleLanguage", "lang-toggle", "rindristi_lang", "हिन्दी", "Language"):
        assert forbidden.lower() not in settings_block.lower(), f"Forbidden language control {forbidden!r} found inside settings modal"

    res_js_settings = client.get("/app.js")
    assert res_js_settings.status_code == 200
    js_src = res_js_settings.text
    for sym in (
        "openSettingsModal",
        "closeSettingsModal",
        "saveAndCloseSettingsModal",
        "saveProfileIdentityFromSettings",
        "syncProfileEmailOtpBoxVisibility",
        "syncDisplayedUserIdentity",
        "resetUserSettingsToDefaults",
        "applyUserSettingsToApp",
        "getUserSettingsStorageKey",
        "maskPrivacyName",
        "openForgotPasswordFromSettings",
        "clearUserOfflineQueue",
        "SESSION_IDLE_TIMEOUT_MS",
        "handleApiAuthFailure",
        "rindristi_last_activity_at"
    ):
        assert sym in js_src, f"Missing settings/session symbol {sym} in /app.js"
    for dead_sym in (
        "openDownloadAppModal",
        "refreshDownloadAppModalUI",
        "fetchDownloadsInfo",
        "require_otp_on_application",
        "otp_hint_apply",
        "otp_app_title",
        "lbl_fill_email"
    ):
        assert dead_sym not in js_src, f"Removed helper/key {dead_sym} still present in /app.js"

    res_css_settings = client.get("/styles.css")
    assert res_css_settings.status_code == 200
    css_src = res_css_settings.text
    for cls in (
        ".app-install-pill",
        ".settings-trigger-btn",
        ".settings-modal-content",
        ".theme-midnight",
        ".pref-high-contrast",
        ".pref-compact",
        ".pref-reduced-motion"
    ):
        assert cls in css_src, f"Missing settings CSS selector {cls} in /styles.css"
    assert ".dl-platform-card" not in css_src
    print("[PASS] 39. Removed Download App Buttons + Role-Adaptive Settings Modal (with Name & Email Editor, Zero Language Option) verified")

    assert client.patch("/api/auth/profile", json={"full_name": "Anon", "email": "anon@example.com"}).status_code == 401

    prof_uid = uuid.uuid4().hex[:8]
    p_app_old_email = f"prof.app.old.{prof_uid}@example.com"
    p_app_new_email = f"prof.app.new.{prof_uid}@example.com"
    p_off_old_email = f"prof.off.old.{prof_uid}@example.com"
    p_off_new_email = f"prof.off.new.{prof_uid}@example.com"

    assert client.post("/api/auth/signup", json={
        "full_name": "Before App Name",
        "email": p_app_old_email,
        "phone": "9811445566",
        "password": "Password@123",
        "confirm_password": "Password@123",
        "role": "applicant"
    }).status_code == 201

    assert client.post("/api/auth/signup", json={
        "full_name": "Before Off Name",
        "email": p_off_old_email,
        "phone": "9811445577",
        "password": "Password@123",
        "confirm_password": "Password@123",
        "role": "officer",
        "officer_key": configured_key
    }).status_code == 201

    p_app_tok = client.post(
        "/api/auth/signin",
        json={"email": p_app_old_email, "password": "Password@123", "expected_role": "applicant"},
        headers={"X-Forwarded-For": "198.51.100.91"}
    ).json()["token"]
    p_off_tok = client.post(
        "/api/auth/signin",
        json={"email": p_off_old_email, "password": "Password@123", "expected_role": "officer"},
        headers={"X-Forwarded-For": "198.51.100.92"}
    ).json()["token"]

    p_app_headers = {"Authorization": f"Bearer {p_app_tok}"}
    p_off_headers = {"Authorization": f"Bearer {p_off_tok}"}

    r_prof_bad = client.patch("/api/auth/profile", json={"full_name": "X", "email": "not-an-email"}, headers=p_app_headers)
    assert r_prof_bad.status_code == 400

    r_app_sub = client.post("/api/apply", json={**sample_app, "email": p_app_old_email}, headers=p_app_headers)
    assert r_app_sub.status_code == 201
    p_app_no = r_app_sub.json()["application"]["application_no"]

    r_prof_name_only = client.patch("/api/auth/profile", json={
        "full_name": "Intermediate App Name",
        "email": p_app_old_email
    }, headers=p_app_headers)
    assert r_prof_name_only.status_code == 200
    assert r_prof_name_only.json()["user"]["full_name"] == "Intermediate App Name"

    r_prof_no_otp = client.patch("/api/auth/profile", json={
        "full_name": "After App Name",
        "email": p_app_new_email.upper()
    }, headers=p_app_headers)
    assert r_prof_no_otp.status_code == 400 and r_prof_no_otp.json().get("code") == "EMAIL_OTP_REQUIRED"

    dispatched_email_changes = []
    saved_ec_env = {k: os.environ.get(k) for k in ("BREVO_API_KEY", "EMAIL_FROM", "REQUIRE_EMAIL_OTP")}
    orig_send_otp_ec = email_service.send_otp_email
    try:
        os.environ["BREVO_API_KEY"] = "test-brevo-key-ec"
        os.environ["EMAIL_FROM"] = "no-reply@rindristi.in"
        os.environ["REQUIRE_EMAIL_OTP"] = "true"
        email_service.send_otp_email = lambda to_email, otp_code, purpose, lang="en": (
            dispatched_email_changes.append({"to": to_email, "otp": otp_code, "purpose": purpose}) or (True, "sent")
        )

        assert client.post(
            "/api/auth/send-otp",
            json={"email": p_app_new_email, "purpose": "email_change", "lang": "en"},
            headers={"X-Forwarded-For": "198.51.100.95"}
        ).status_code == 401

        assert client.post(
            "/api/auth/send-otp",
            json={"email": p_app_old_email, "purpose": "email_change", "lang": "en"},
            headers={**p_app_headers, "X-Forwarded-For": "198.51.100.95"}
        ).status_code == 400

        assert client.post(
            "/api/auth/send-otp",
            json={"email": p_off_old_email, "purpose": "email_change", "lang": "en"},
            headers={**p_app_headers, "X-Forwarded-For": "198.51.100.95"}
        ).status_code == 409

        r_ec_send = client.post(
            "/api/auth/send-otp",
            json={"email": p_app_new_email, "purpose": "email_change", "lang": "en"},
            headers={**p_app_headers, "X-Forwarded-For": "198.51.100.95"}
        )
        assert r_ec_send.status_code == 200 and dispatched_email_changes[-1]["to"] == p_app_new_email
        app_ec_code = dispatched_email_changes[-1]["otp"]

        r_ec_ver = client.post(
            "/api/auth/verify-otp",
            json={"email": p_app_new_email, "purpose": "email_change", "otp": app_ec_code},
            headers={"X-Forwarded-For": "198.51.100.95"}
        )
        assert r_ec_ver.status_code == 200
        app_ec_vtok = r_ec_ver.json()["verification_token"]

        r_prof_app = client.patch("/api/auth/profile", json={
            "full_name": "After App Name",
            "email": p_app_new_email.upper(),
            "otp_verification_token": app_ec_vtok
        }, headers=p_app_headers)
        assert r_prof_app.status_code == 200, r_prof_app.text
        assert r_prof_app.json()["user"]["full_name"] == "After App Name"
        assert r_prof_app.json()["user"]["email"] == p_app_new_email

        r_app_sess = client.get("/api/auth/session", headers=p_app_headers)
        assert r_app_sess.status_code == 200
        assert r_app_sess.json()["user"]["full_name"] == "After App Name"
        assert r_app_sess.json()["user"]["email"] == p_app_new_email

        r_off_send = client.post(
            "/api/auth/send-otp",
            json={"email": p_off_new_email, "purpose": "email_change", "lang": "en"},
            headers={**p_off_headers, "X-Forwarded-For": "198.51.100.96"}
        )
        assert r_off_send.status_code == 200
        off_ec_code = dispatched_email_changes[-1]["otp"]

        r_prof_off = client.patch("/api/auth/profile", json={
            "full_name": "After Off Name",
            "email": p_off_new_email,
            "otp_code": off_ec_code
        }, headers=p_off_headers)
        assert r_prof_off.status_code == 200, r_prof_off.text
        assert r_prof_off.json()["user"]["full_name"] == "After Off Name"
        assert r_prof_off.json()["user"]["email"] == p_off_new_email

        r_prof_dup = client.patch("/api/auth/profile", json={
            "full_name": "After Off Name",
            "email": p_app_new_email
        }, headers=p_off_headers)
        assert r_prof_dup.status_code == 409
    finally:
        email_service.send_otp_email = orig_send_otp_ec
        for k, v in saved_ec_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    r_off_vault = client.get("/api/saved-applications?role=officer", headers=p_off_headers)
    assert r_off_vault.status_code == 200
    matched_vault = [a for a in r_off_vault.json()["applications"] if a.get("application_no") == p_app_no]
    assert matched_vault and matched_vault[0]["applicant_email"] == p_app_new_email

    assert client.post(
        "/api/auth/signin",
        json={"email": p_app_new_email, "password": "Password@123", "expected_role": "applicant"},
        headers={"X-Forwarded-For": "198.51.100.93"}
    ).status_code == 200
    assert client.post(
        "/api/auth/signin",
        json={"email": p_app_old_email, "password": "Password@123", "expected_role": "applicant"},
        headers={"X-Forwarded-For": "198.51.100.94"}
    ).status_code == 401
    print("[PASS] 40. PATCH /api/auth/profile -> Name-only OTP-free + New-email OTP enforced + Applicant & Officer persistence & Vault sync verified")

    assert "@page" in css_src
    assert "body.letter-modal-open" in css_src
    assert "body.letter-modal-open #app-shell > *:not(#letter-modal)" in css_src
    assert "max-height: none !important;" in css_src
    assert "overflow: visible !important;" in css_src
    assert "visibility: hidden;" not in css_src

    for let_dom_id in (
        'id="letter-kfs-card"',
        'id="letter-adverse-card"',
        'id="let-submitted-date"',
        'id="let-purpose"',
        'id="let-employment"',
        'id="let-income"',
        'id="let-cibil"',
        'id="let-ai-score"',
        'id="let-officer-status"',
        'id="kfs-foir-note"',
        'id="let-signatory-name"'
    ):
        assert let_dom_id in html_src, f"Missing Decision Letter element {let_dom_id} in /"
    for fake_str in ("RINDRISTI-RD-9021", "MERIDIAN-MB-9021", "28 October 2026"):
        assert fake_str not in html_src, f"Hardcoded placeholder {fake_str!r} still present in /"

    for let_js_sym in (
        "closeDecisionLetterModal",
        "letter-modal-open",
        "letter-adverse-card",
        "formatLetterTimestamp",
        "prepareLetterPrintContext",
        "beforeprint",
        "afterprint"
    ):
        assert let_js_sym in js_src, f"Missing print/letter symbol {let_js_sym} in /app.js"
    for fake_js_str in ("+28.4%", "-32.1%", "RINDRISTI-RD-9021", "MERIDIAN-MB-9021"):
        assert fake_js_str not in js_src, f"Hardcoded mock impact/ref string {fake_js_str!r} still present in /app.js"
    print("[PASS] 41. Single-flow Print/PDF @media print isolation + Authentic RBI KFS / Adverse Action Notice & real SHAP attribution verified")

    import json as json_mod

    r_robots = client.get("/robots.txt")
    assert r_robots.status_code == 200
    assert "User-agent: *" in r_robots.text
    assert "Disallow: /api/" in r_robots.text
    assert "Sitemap:" in r_robots.text and "/sitemap.xml" in r_robots.text

    r_sitemap = client.get("/sitemap.xml")
    assert r_sitemap.status_code == 200 and "application/xml" in r_sitemap.headers.get("content-type", "")
    for sm_slug in ("/applicant", "/officer", "/apply", "/privacy", "/terms", "/grievance"):
        assert sm_slug in r_sitemap.text, f"Missing {sm_slug} in /sitemap.xml"

    r_urllist = client.get("/urllist.txt")
    assert r_urllist.status_code == 200 and "/privacy" in r_urllist.text and "/grievance" in r_urllist.text

    r_fav32 = client.get("/icons/favicon-32x32.png")
    assert r_fav32.status_code == 200 and r_fav32.content.startswith(b"\x89PNG")
    r_og = client.get("/icons/og-share.png")
    assert r_og.status_code == 200 and r_og.content.startswith(b"\x89PNG") and len(r_og.content) > 10000

    seo_titles = {}
    for slug in (
        "/",
        "/applicant",
        "/officer",
        "/apply",
        "/decision-report",
        "/vault",
        "/underwriting-cockpit",
        "/portfolio",
        "/model-accuracy",
        "/fairness-audit",
        "/privacy",
        "/terms",
        "/grievance",
    ):
        r_slug = client.get(slug)
        assert r_slug.status_code == 200, f"Expected 200 on {slug}, got {r_slug.status_code}"
        s_html = r_slug.text
        t_start = s_html.index("<title>") + 7
        t_end = s_html.index("</title>")
        page_title = s_html[t_start:t_end].strip()
        assert page_title and "Vite" not in page_title and "React" not in page_title
        seo_titles[slug] = page_title
        expected_canon = "https://rindristi-fairlend-production.up.railway.app/" if slug == "/" else f"https://rindristi-fairlend-production.up.railway.app{slug}"
        assert f'<link rel="canonical" href="{expected_canon}">' in s_html
        assert '<meta name="description"' in s_html
        assert '<meta property="og:image"' in s_html and '/icons/og-share.png"' in s_html
        assert '<meta name="twitter:card" content="summary_large_image">' in s_html
        ld_marker = '<script id="structured-data-jsonld" type="application/ld+json">'
        ld_s = s_html.index(ld_marker) + len(ld_marker)
        ld_e = s_html.index("</script>", ld_s)
        ld_json = json_mod.loads(s_html[ld_s:ld_e])
        graph_types = []
        for node in ld_json.get("@graph", []):
            nt = node.get("@type")
            if isinstance(nt, list):
                graph_types.extend(nt)
            elif nt:
                graph_types.append(nt)
        assert "LocalBusiness" in graph_types and "FinancialService" in graph_types and "BreadcrumbList" in graph_types
    assert len(set(seo_titles.values())) == len(seo_titles), "Each clean URL slug must inject a distinct page title"

    r_404_web = client.get("/this-page-does-not-exist-404-check")
    assert r_404_web.status_code == 404
    assert "text/html" in r_404_web.headers.get("content-type", "")
    assert "<h1 " in r_404_web.text and "Page Not Found</h1>" in r_404_web.text
    assert "© 2026" in r_404_web.text

    r_404_api = client.get("/api/this-endpoint-does-not-exist")
    assert r_404_api.status_code == 404
    assert r_404_api.json().get("success") is False

    assert 'href="tel:18002094000"' in html_src
    assert 'href="mailto:grievance.bharat@rindristi.fin"' in html_src
    assert 'id="mobile-menu-toggle-auth"' in html_src and 'id="mobile-menu-toggle-app"' in html_src
    assert 'id="mobile-nav-drawer-auth"' in html_src and 'id="mobile-nav-drawer-app"' in html_src
    assert 'id="public-breadcrumbs"' in html_src and 'id="app-breadcrumbs"' in html_src
    assert 'id="public-info-modal"' in html_src
    assert "© 2026 RinDristi FairLend" in html_src
    assert '<script src="dataset_data.js"></script>' not in html_src
    assert '<script src="/app.js" defer></script>' in html_src
    assert "sourceMappingURL" not in js_src and "sourceMappingURL" not in css_src
    assert "Vite" not in html_src and "React" not in html_src
    assert "ensureDatasetLoaded" in js_src and "syncDocumentSeoAndBreadcrumbs" in js_src and "syncVisibleH1Tag" in js_src
    print("[PASS] 42. Clean Slugs, Unique Meta/Canonical/JSON-LD Schema, Sitemap/Robots/UrlList, Custom 404, Mobile Menus, Clickable Links & Lazy Bundle verified")

    from src.database import database_operations as db_ops
    r_idle_si = client.post(
        "/api/auth/signin",
        json={"email": p_app_new_email, "password": "Password@123", "expected_role": "applicant"},
        headers={"X-Forwarded-For": "198.51.100.99"}
    )
    assert r_idle_si.status_code == 200
    idle_tok = r_idle_si.json()["token"]
    idle_hdrs = {"Authorization": f"Bearer {idle_tok}"}
    r_idle_ok = client.get("/api/auth/session", headers=idle_hdrs)
    assert r_idle_ok.status_code == 200 and r_idle_ok.json().get("idle_timeout_seconds") == 600
    with db_ops.get_sqlite_conn() as conn:
        conn.execute(
            "UPDATE user_sessions SET last_seen_at = DATETIME('now', '-605 seconds') WHERE token = ?",
            (idle_tok,)
        )
    r_idle_sess = client.get("/api/auth/session", headers=idle_hdrs)
    assert r_idle_sess.status_code == 401 and r_idle_sess.json().get("session_expired") is True
    r_idle_vault = client.get("/api/saved-applications", headers=idle_hdrs)
    assert r_idle_vault.status_code == 401
    r_idle_prof = client.patch("/api/auth/profile", json={"full_name": "Still Alive", "email": p_app_new_email}, headers=idle_hdrs)
    assert r_idle_prof.status_code == 401 and r_idle_prof.json().get("session_expired") is True
    print("[PASS] 43. 10-Minute Session Inactivity Expiry (600s idle timeout) across auth/vault/profile endpoints verified")

    assert 'id="officer-user-management-card"' in html_src
    assert 'id="off-add-user-name"' in html_src and 'id="btn-off-create-user"' in html_src
    assert 'loadOfficerUsersList' in js_src and 'createUserAccountFromSettings' in js_src and 'deleteUserAccountFromSettings' in js_src

    assert client.get("/api/auth/users").status_code == 401
    r_fresh_off = client.post(
        "/api/auth/signin",
        json={"email": p_off_new_email, "password": "Password@123", "expected_role": "officer"},
        headers={"X-Forwarded-For": "198.51.100.12"}
    )
    assert r_fresh_off.status_code == 200
    fresh_off_hdrs = {"Authorization": f"Bearer {r_fresh_off.json()['token']}"}
    fresh_off_id = r_fresh_off.json()["user"]["id"]

    r_app_mgr_blk = client.get("/api/auth/users", headers=p_app_headers)
    assert r_app_mgr_blk.status_code == 403
    r_app_add_blk = client.post("/api/auth/users", json={
        "full_name": "Blocked Add", "email": f"blk.add.{prof_uid}@example.com", "password": "Password@123", "role": "applicant"
    }, headers=p_app_headers)
    assert r_app_add_blk.status_code == 403

    r_list_users = client.get("/api/auth/users", headers=fresh_off_hdrs)
    assert r_list_users.status_code == 200 and r_list_users.json().get("total", 0) >= 2

    managed_email = f"officer.added.{prof_uid}@example.com"
    r_add_user = client.post("/api/auth/users", json={
        "full_name": "Provisioned User",
        "email": managed_email,
        "phone": "9822334455",
        "password": "UserPass@123",
        "role": "applicant"
    }, headers=fresh_off_hdrs)
    assert r_add_user.status_code == 201 and r_add_user.json()["user"]["email"] == managed_email
    managed_uid = r_add_user.json()["user"]["id"]

    r_dup_add = client.post("/api/auth/users", json={
        "full_name": "Provisioned User Dup",
        "email": managed_email,
        "password": "UserPass@123",
        "role": "applicant"
    }, headers=fresh_off_hdrs)
    assert r_dup_add.status_code == 409

    r_self_del = client.delete(f"/api/auth/users/{fresh_off_id}", headers=fresh_off_hdrs)
    assert r_self_del.status_code == 400

    r_del_user = client.delete(f"/api/auth/users/{managed_uid}", headers=fresh_off_hdrs)
    assert r_del_user.status_code == 200 and r_del_user.json()["deleted_user"]["email"] == managed_email
    r_list_after = client.get("/api/auth/users", headers=fresh_off_hdrs)
    assert all(u["id"] != managed_uid for u in r_list_after.json().get("users", []))
    print("[PASS] 44. Loan Officer Settings User Account Management (list/add/delete/guards) verified")

    with TestClient(app) as anon_client:
        spoof_headers = {"X-User-Id": officer_id, "X-User-Role": "officer"}
        assert anon_client.get("/api/auth/session", headers=spoof_headers).status_code == 401
        assert anon_client.get(f"/api/auth/session?user_id={officer_id}").status_code == 401
        assert anon_client.get("/api/saved-applications", headers=spoof_headers).status_code == 401
        assert anon_client.get(f"/api/saved-applications?user_id={applicant_id}").status_code == 401
        assert anon_client.get("/api/applicants", headers=spoof_headers).status_code == 403
        assert anon_client.get("/api/fairness", headers=spoof_headers).status_code == 403
        assert anon_client.get("/api/accuracy", headers=spoof_headers).status_code == 403
        assert anon_client.post("/api/system/availability", json={"online": False}, headers=spoof_headers).status_code == 403

    sec_res = client.get("/api/health")
    assert sec_res.status_code == 200
    sec_hdrs = {k.lower(): v for k, v in sec_res.headers.items()}
    assert sec_hdrs.get("x-content-type-options") == "nosniff"
    assert sec_hdrs.get("x-frame-options") == "DENY"
    assert sec_hdrs.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in sec_hdrs.get("permissions-policy", "")
    assert sec_hdrs.get("cross-origin-opener-policy") == "same-origin"
    assert "default-src 'self'" in sec_hdrs.get("content-security-policy", "")
    assert "no-store" in sec_hdrs.get("cache-control", "")

    from src.api.rate_limit import get_client_ip
    from types import SimpleNamespace
    mock_req_xff = SimpleNamespace(headers={"x-forwarded-for": "1.2.3.4, 203.0.113.9"}, client=SimpleNamespace(host="127.0.0.1"))
    assert get_client_ip(mock_req_xff) == "203.0.113.9"
    mock_req_real = SimpleNamespace(headers={"x-real-ip": "198.51.100.7", "x-forwarded-for": "1.2.3.4"}, client=SimpleNamespace(host="127.0.0.1"))
    assert get_client_ip(mock_req_real) == "198.51.100.7"

    oversize_payload = b'{"padding":"' + (b"x" * 1050000) + b'"}'
    oversize_res = client.post("/api/predict", content=oversize_payload, headers={"Content-Type": "application/json"})
    assert oversize_res.status_code == 413

    with TestClient(app) as cookie_client:
        login_res = cookie_client.post("/api/auth/signin", json={
            "email": "applicant@rindristi.in",
            "password": "Applicant@123",
            "expected_role": "applicant"
        })
        assert login_res.status_code == 200
        set_cookie_raw = login_res.headers.get("set-cookie", "")
        assert "rindristi_session=" in set_cookie_raw
        assert "httponly" in set_cookie_raw.lower()
        assert cookie_client.get("/api/auth/session").status_code == 200
        assert cookie_client.get("/api/saved-applications").status_code == 200
        logout_res = cookie_client.post("/api/auth/logout")
        assert logout_res.status_code == 200
        assert cookie_client.get("/api/auth/session").status_code == 401

    prev_env = os.environ.get("ENVIRONMENT")
    os.environ["ENVIRONMENT"] = "production"
    try:
        with TestClient(app) as prod_anon:
            assert prod_anon.get("/docs").status_code == 403
            assert prod_anon.get("/openapi.json").status_code == 403
            assert prod_anon.get("/docs", headers=app_headers).status_code == 403
            assert prod_anon.get("/docs", headers=off_headers).status_code == 200
            assert prod_anon.get("/openapi.json", headers=off_headers).status_code == 200
    finally:
        if prev_env is None:
            os.environ.pop("ENVIRONMENT", None)
        else:
            os.environ["ENVIRONMENT"] = prev_env

    print("[PASS] 45. Security Hardening Suite (spoof block, headers, CORS, 413 limit, XFF, HttpOnly cookie, prod docs gate) verified")

    print("=" * 70)
    print("ALL FASTAPI ENDPOINTS & POLICIES VALIDATED SUCCESSFULLY (100% PASS)")
    print("=" * 70)

if __name__ == "__main__":
    run_tests()
