"""Alerts and messages: evaluated after each run, sent by e-mail, Slack, Teams or webhook, and tried again on failure.
A message can arrive twice if a worker stops between sending and noting it; its identifier lets the receiver notice."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from data_engine.acquisition.egress import EgressGuard
from data_engine.alerts import evaluate
from sentinelle_contracts import AlertSpec, AnalysisResult, ProcessedRecord

from .core.config import settings
from .core.crossing import organisations
from .credentials import open_secret
from .models import Alert, AlertRule, Channel, Delivery, Execution, Project
from .worker import celery_app

log = logging.getLogger("sentinelle.delivery")
RETRY_MINUTES = (1, 5, 30, 120)
SHOWN = 20


class SendError(Exception):
    """In words for the user. Never holds the address of a webhook: it is a secret."""


# --------------------------------------------------------------------------- after a run
def quiet_until(rule: AlertRule, zone: ZoneInfo, now: datetime) -> datetime:
    """`now`, or the end of the rule's quiet hours. They may cross midnight."""
    start, end = rule.quiet_from, rule.quiet_to
    if start is None or end is None or start == end:
        return now
    local = now.astimezone(zone)
    if not (start <= local.hour < end if start < end else local.hour >= start or local.hour < end):
        return now
    day = local.date() + timedelta(days=1 if local.hour >= end else 0)
    return datetime(day.year, day.month, day.day, end, tzinfo=zone).astimezone(timezone.utc)


def watch(db: Session, ex: Execution, zone: ZoneInfo, current: list[ProcessedRecord], previous: list[ProcessedRecord] | None,
          results: list[AnalysisResult]) -> list[Alert]:
    """At most one alert per rule and run, however many items it names."""
    project = db.get(Project, ex.project_id)
    out = []
    for rule in db.scalars(select(AlertRule).where(AlertRule.project_id == ex.project_id, AlertRule.enabled)):
        if db.scalar(select(Alert.id).where(Alert.rule_id == rule.id, Alert.execution_id == ex.id)):
            continue
        hits = evaluate(AlertSpec.model_validate(rule.spec), current, previous, results)
        if not hits:
            continue
        alert = Alert(project_id=ex.project_id, rule_id=rule.id, execution_id=ex.id, title=rule.name, hits=[h.model_dump(mode="json") for h in hits])
        db.add(alert)
        db.flush()
        lines = [h.text for h in hits[:SHOWN]] + ([f"… and {len(hits) - SHOWN} more"] if len(hits) > SHOWN else [])
        message = {"type": "alert", "id": str(alert.id), "project": project.name if project else "", "title": rule.name, "lines": lines,
                   "items": [h.model_dump(mode="json") for h in hits]}
        queue(db, message, [UUID(c) for c in rule.channel_ids], not_before=quiet_until(rule, zone, datetime.now(timezone.utc)), alert=alert)
        out.append(alert)
    return out


def queue(db: Session, message: dict[str, Any], channel_ids: list[UUID] | None, *, not_before: datetime | None = None, alert: Alert | None = None) -> int:
    wanted = select(Channel).where(Channel.enabled)
    if channel_ids is not None:
        wanted = wanted.where(Channel.id.in_(channel_ids))
    channels = db.scalars(wanted).all()
    for c in channels:
        db.add(Delivery(channel_id=c.id, alert_id=alert.id if alert else None, message=message, next_try_at=not_before or datetime.now(timezone.utc)))
    return len(channels)


# --------------------------------------------------------------------------- sending
def _slack(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def body_for(kind: str, m: dict[str, Any]) -> dict[str, Any]:
    head = f"{m['title']} · {m['project']}"
    if kind == "slack":
        return {"text": _slack("\n".join([f"*{head}*", *(f"• {x}" for x in m["lines"])]))}
    if kind == "teams":
        card = {"type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "version": "1.4",
                "body": [{"type": "TextBlock", "text": head, "weight": "Bolder", "wrap": True},
                         *({"type": "TextBlock", "text": x, "wrap": True} for x in m["lines"])]}
        return {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": card}]}
    return m


def signature(secret: str, stamp: str, body: bytes) -> str:
    return "v1=" + hmac.new(secret.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()


async def _post(url: str, body: bytes, headers: dict[str, str]) -> int:
    """Through the same guard as collection: a webhook cannot reach the internal network, and redirects are not followed."""
    async with EgressGuard() as guard, httpx.AsyncClient(timeout=20, proxy=guard.url, trust_env=False, follow_redirects=False) as c:
        return (await c.post(url, content=body, headers=headers)).status_code


def _email(to: str, m: dict[str, Any], ident: str) -> None:
    if not settings.smtp_host:
        raise SendError("E-mail is not set up on this server (SMTP_HOST).")
    mail = EmailMessage()
    mail["From"], mail["To"], mail["Message-ID"] = settings.smtp_from, to, f"<{ident}@sentinelle>"
    mail["Subject"] = " ".join(f"{m['title']} · {m['project']}".split())
    links = [h["source_url"] for h in m.get("items", []) if str(h.get("source_url", "")).startswith("http")][:SHOWN]
    mail.set_content("\n".join([*m["lines"], "", *dict.fromkeys(links)]))
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as s:
        if settings.smtp_tls:
            s.starttls(context=ssl.create_default_context())
        if settings.smtp_user:
            s.login(settings.smtp_user, settings.smtp_password)
        s.send_message(mail)


def send(channel: Channel, message: dict[str, Any], ident: str) -> None:
    target = open_secret(channel.target)
    if target is None:
        raise SendError("The address of this channel can no longer be read (CREDENTIALS_KEY changed). Enter it again.")
    if channel.kind == "email":
        try:
            _email(target, message, ident)
        except (OSError, smtplib.SMTPException) as e:
            raise SendError(f"The mail server refused or did not answer ({type(e).__name__}).") from e
        return
    body = json.dumps(body_for(channel.kind, message), ensure_ascii=False).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "Sentinelle"}
    if channel.kind == "webhook":
        stamp = str(int(datetime.now(timezone.utc).timestamp()))
        headers |= {"X-Sentinelle-Delivery": ident, "X-Sentinelle-Timestamp": stamp,
                    "X-Sentinelle-Signature": signature(open_secret(channel.secret or "") or "", stamp, body)}
    try:
        status = asyncio.run(_post(target, body, headers))
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise SendError(f"The address did not answer or is not allowed ({type(e).__name__}).") from e
    if not 200 <= status < 300:
        raise SendError(f"The address answered {status}.")


def send_due(db: Session, now: datetime) -> int:
    sent = 0
    for d in db.scalars(select(Delivery).where(Delivery.status == "pending", Delivery.next_try_at <= now).order_by(Delivery.next_try_at).limit(100)).all():
        # Claimed by moving the next attempt forward: another worker, or this one after a crash, only sees it later.
        wait = RETRY_MINUTES[min(d.attempts, len(RETRY_MINUTES) - 1)]
        mine = db.execute(update(Delivery).where(Delivery.id == d.id, Delivery.status == "pending", Delivery.next_try_at == d.next_try_at)
                          .values(next_try_at=now + timedelta(minutes=wait), attempts=Delivery.attempts + 1).execution_options(synchronize_session=False))
        db.commit()
        db.refresh(d)
        if mine.rowcount != 1:  # type: ignore[attr-defined]
            continue
        channel = db.get(Channel, d.channel_id)
        try:
            if channel is None or not channel.enabled:
                raise SendError("The channel is switched off.")
            send(channel, d.message, str(d.id))
            d.status, d.error, d.sent_at = "sent", None, datetime.now(timezone.utc)
            sent += 1
        except SendError as e:
            d.error = str(e)
            d.status = "failed" if d.attempts > len(RETRY_MINUTES) else "pending"
        db.commit()
    return sent


@celery_app.task(name="deliveries.tick")  # type: ignore[untyped-decorator]
def tick() -> int:
    from .pipeline import tenant_session
    now, count = datetime.now(timezone.utc), 0
    for org in organisations("deliveries", now):
        try:
            with tenant_session(org) as db:
                count += send_due(db, now)
        except Exception:
            log.exception("messages of organisation %s could not be sent", org)
    return count
