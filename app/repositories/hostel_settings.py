"""Academic-year scope and transaction serialization."""
from sqlalchemy import func, select

from app.models import HostelSettings
from app.repositories.hostel_records import HostelRecords


def lock_hostel(records, hostel, context):
    if records.postgres:
        records.session.execute(select(func.pg_advisory_xact_lock(func.hashtext(context), func.hashtext(hostel))))


class AcademicYears(HostelRecords):
    def get(self, hostel):
        return self.session.get(HostelSettings, hostel)

    def years(self, hostels):
        return dict(self.session.execute(select(HostelSettings.hostel_code, HostelSettings.academic_year_start)
                                         .where(HostelSettings.hostel_code.in_(hostels))).all())
