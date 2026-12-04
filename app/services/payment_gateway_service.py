"""Provider adapters, webhook processing and idempotent payment verification."""
from datetime import datetime
import hashlib
import hmac
import json
from app.db.models import (
    SessionLocal, PaymentGateway, PaymentTransaction, PaymentWebhookEvent,
    PaymentVerificationAttempt, AuditLog,
)


class PaymentProviderAdapter:
    name = "Generic"

    def create_request(self, gateway, payment):
        return {
            "authority": payment.authority,
            "payment_url": payment.payment_url,
            "amount": payment.amount,
            "currency": payment.currency,
        }

    def verify(self, gateway, payment, payload=None):
        payload = payload or {}
        ext = str(payload.get("external_transaction_id") or payment.external_transaction_id or "").strip()
        paid = str(payload.get("status") or "").lower() in {"paid", "success", "successful", "verified", "settled"}
        return {"success": bool(ext and paid), "external_transaction_id": ext, "message": "تأیید موفق" if ext and paid else "تأیید از سمت Provider قابل اثبات نیست."}

    def parse_webhook(self, payload):
        if isinstance(payload, str):
            data = json.loads(payload or "{}")
        else:
            data = dict(payload or {})
        return data

    def sign(self, secret, payload):
        raw = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hmac.new(secret.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).hexdigest()

    def verify_signature(self, secret, payload, signature):
        if not secret:
            return True
        expected = self.sign(secret, payload)
        return hmac.compare_digest(expected, str(signature or "").strip())


class PaymentGatewayService:
    def __init__(self):
        self.adapters = {"Generic": PaymentProviderAdapter()}

    def register_adapter(self, provider, adapter):
        self.adapters[str(provider or "Generic").strip()] = adapter

    def adapter_for(self, provider):
        return self.adapters.get(str(provider or "Generic").strip(), self.adapters["Generic"])

    def configure_security(self, gateway_id, webhook_secret="", verification_mode="Adapter", max_retry_attempts=3, actor="system"):
        try: retries = max(1, min(int(max_retry_attempts or 3), 10))
        except (TypeError, ValueError): return False, "تعداد تلاش مجدد معتبر نیست."
        with SessionLocal() as s:
            g=s.get(PaymentGateway,gateway_id)
            if not g: return False,"درگاه پیدا نشد."
            if verification_mode not in ("Adapter","Webhook","Hybrid"): return False,"حالت Verification نامعتبر است."
            g.webhook_secret=str(webhook_secret or "").strip(); g.verification_mode=verification_mode; g.max_retry_attempts=retries
            s.add(AuditLog(actor=actor,username=actor,action="CONFIGURE_PAYMENT_GATEWAY_SECURITY",entity="PaymentGateway",details=f"gateway={g.id};mode={g.verification_mode};retries={retries}")); s.commit()
            return True,"تنظیمات امنیت و Verification ذخیره شد."

    def verify_webhook_signature(self, gateway_id, payload, signature):
        with SessionLocal() as s:
            g=s.get(PaymentGateway,gateway_id)
            if not g: return False,"درگاه پیدا نشد."
            return self.adapter_for(g.provider).verify_signature(g.webhook_secret,payload,signature), "امضای Webhook معتبر است." if (not g.webhook_secret or self.adapter_for(g.provider).verify_signature(g.webhook_secret,payload,signature)) else "امضای Webhook نامعتبر است."

    def receive_webhook(self, gateway_id, event_id, payload, signature="", actor="system"):
        event_id=str(event_id or "").strip()
        if not event_id: return False,"event_id الزامی است."
        raw=payload if isinstance(payload,str) else json.dumps(payload,ensure_ascii=False,sort_keys=True)
        with SessionLocal() as s:
            g=s.get(PaymentGateway,gateway_id)
            if not g: return False,"درگاه پیدا نشد."
            existing=s.query(PaymentWebhookEvent).filter_by(gateway_id=g.id,event_id=event_id).first()
            if existing: return True,f"Webhook تکراری بود و قبلاً پردازش شده است: {existing.processing_status}"
            adapter=self.adapter_for(g.provider)
            valid=adapter.verify_signature(g.webhook_secret,raw,signature)
            event=PaymentWebhookEvent(gateway_id=g.id,event_id=event_id,payload=raw,signature=str(signature or ""),signature_valid=valid,processing_status="Rejected" if not valid else "Received",created_by=actor)
            s.add(event); s.flush()
            if not valid:
                event.processing_message="امضای Webhook نامعتبر است."; s.add(AuditLog(actor=actor,username=actor,action="PAYMENT_WEBHOOK_REJECTED",entity="PaymentWebhookEvent",details=f"event={event_id}")); s.commit(); return False,"امضای Webhook نامعتبر است."
            try: data=adapter.parse_webhook(raw)
            except Exception as exc:
                event.processing_status="Failed"; event.processing_message=f"Payload نامعتبر: {exc}"; s.commit(); return False,event.processing_message
            event.event_type=str(data.get("event_type") or data.get("type") or "payment.updated")
            reference=str(data.get("authority") or data.get("external_transaction_id") or data.get("order_reference") or "").strip(); event.payment_reference=reference
            payment=None
            if data.get("payment_id"):
                payment=s.get(PaymentTransaction,int(data["payment_id"]))
            if not payment and data.get("authority"):
                payment=s.query(PaymentTransaction).filter_by(authority=str(data["authority"])).first()
            if not payment and data.get("external_transaction_id"):
                payment=s.query(PaymentTransaction).filter_by(external_transaction_id=str(data["external_transaction_id"])).first()
            if not payment and data.get("order_reference"):
                payment=s.query(PaymentTransaction).filter_by(order_reference=str(data["order_reference"]),gateway_id=g.id).order_by(PaymentTransaction.id.desc()).first()
            if not payment:
                event.processing_status="Ignored"; event.processing_message="پرداخت متناظر پیدا نشد."; event.processed_at=datetime.utcnow(); s.commit(); return False,event.processing_message
            if str(data.get("status") or "").lower() in {"paid","success","successful","verified","settled"}:
                ext=str(data.get("external_transaction_id") or payment.external_transaction_id or "").strip()
                if ext:
                    dup=s.query(PaymentTransaction).filter(PaymentTransaction.external_transaction_id==ext,PaymentTransaction.id!=payment.id).first()
                    if dup: event.processing_status="Failed"; event.processing_message="شناسه تراکنش خارجی قبلاً برای پرداخت دیگری ثبت شده است."; s.commit(); return False,event.processing_message
                    payment.external_transaction_id=ext
                payment.status="Paid"; payment.paid_at=payment.paid_at or datetime.utcnow()
                gateway=g; fee=(int(payment.amount or 0)*int(gateway.fee_percent or 0))//100+int(gateway.fee_fixed or 0); payment.fee_amount=min(max(fee,0),int(payment.amount or 0)); payment.settlement_amount=int(payment.amount or 0)-payment.fee_amount
                payment.callback_payload=raw
                event.processing_status="Processed"; event.processing_message="پرداخت با Webhook تأیید شد."; event.processed_at=datetime.utcnow()
                s.add(AuditLog(actor=actor,username=actor,action="PAYMENT_WEBHOOK_PROCESSED",entity="PaymentTransaction",details=f"payment={payment.id};event={event_id}")); s.commit(); return True,"Webhook با موفقیت پردازش و پرداخت تأیید شد."
            payment.callback_payload=raw; event.processing_status="Processed"; event.processing_message="Webhook دریافت شد؛ وضعیت پرداخت نیازمند Verification است."; event.processed_at=datetime.utcnow(); s.commit(); return True,event.processing_message

    def verify_payment(self, payment_id, payload=None, actor="system"):
        with SessionLocal() as s:
            p=s.get(PaymentTransaction,payment_id)
            if not p: return False,"پرداخت پیدا نشد."
            g=s.get(PaymentGateway,p.gateway_id)
            if not g: return False,"درگاه پرداخت پیدا نشد."
            attempt_no=(s.query(PaymentVerificationAttempt).filter_by(payment_id=p.id).count()+1)
            if attempt_no>int(g.max_retry_attempts or 3): return False,"حداکثر تعداد تلاش Verification مصرف شده است."
            key=f"verify:{p.id}:{attempt_no}:{p.authority}"
            result=self.adapter_for(g.provider).verify(g,p,payload)
            attempt=PaymentVerificationAttempt(payment_id=p.id,attempt_no=attempt_no,provider=g.provider,request_reference=p.authority,response_status="Success" if result.get("success") else "Failed",response_message=result.get("message", ""),external_transaction_id=result.get("external_transaction_id", ""),idempotency_key=key,created_by=actor)
            s.add(attempt)
            if result.get("success"):
                ext=result.get("external_transaction_id")
                if ext:
                    dup=s.query(PaymentTransaction).filter(PaymentTransaction.external_transaction_id==ext,PaymentTransaction.id!=p.id).first()
                    if dup: s.rollback(); return False,"شناسه تراکنش خارجی تکراری است."
                    p.external_transaction_id=ext
                p.status="Paid"; p.paid_at=p.paid_at or datetime.utcnow(); fee=(int(p.amount or 0)*int(g.fee_percent or 0))//100+int(g.fee_fixed or 0); p.fee_amount=min(max(fee,0),int(p.amount or 0)); p.settlement_amount=int(p.amount or 0)-p.fee_amount
            s.add(AuditLog(actor=actor,username=actor,action="PAYMENT_VERIFICATION_ATTEMPT",entity="PaymentTransaction",details=f"payment={p.id};attempt={attempt_no};status={attempt.response_status}")); s.commit()
            return bool(result.get("success")), result.get("message", "Verification انجام شد.")

    def verification_attempts(self, payment_id=None, limit=200):
        with SessionLocal() as s:
            q=s.query(PaymentVerificationAttempt,PaymentTransaction).join(PaymentTransaction,PaymentVerificationAttempt.payment_id==PaymentTransaction.id)
            if payment_id: q=q.filter(PaymentVerificationAttempt.payment_id==payment_id)
            return q.order_by(PaymentVerificationAttempt.created_at.desc(),PaymentVerificationAttempt.id.desc()).limit(limit).all()

    def webhook_events(self, gateway_id=None, limit=200):
        with SessionLocal() as s:
            q=s.query(PaymentWebhookEvent,PaymentGateway).join(PaymentGateway,PaymentWebhookEvent.gateway_id==PaymentGateway.id)
            if gateway_id: q=q.filter(PaymentWebhookEvent.gateway_id==gateway_id)
            return q.order_by(PaymentWebhookEvent.created_at.desc(),PaymentWebhookEvent.id.desc()).limit(limit).all()

    def health_summary(self):
        with SessionLocal() as s:
            gateways=s.query(PaymentGateway).all(); events=s.query(PaymentWebhookEvent).all(); attempts=s.query(PaymentVerificationAttempt).all()
            return {"gateways":len(gateways),"active_gateways":sum(1 for g in gateways if g.is_active),"webhooks":len(events),"rejected_webhooks":sum(1 for e in events if e.processing_status=="Rejected"),"failed_verifications":sum(1 for a in attempts if a.response_status=="Failed")}
