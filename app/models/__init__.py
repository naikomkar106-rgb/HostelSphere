"""Load all model mappings for application and migration metadata."""

from app.models.base import Base
from app.models.room import Room
from app.models.user_account import UserAccount
from app.models.complaint import Complaint
from app.models.hostel_activity import HostelActivity
from app.models.fee_ledger import FeeLedger
from app.models.notice import Notice
from app.models.account_audit import AccountAudit
from app.models.hostel_settings import HostelSettings
from app.models.payment_order import PaymentOrder

__all__ = ["Base", "Room", "UserAccount", "Complaint", "HostelActivity", "FeeLedger", "Notice", "AccountAudit", "HostelSettings", "PaymentOrder"]
