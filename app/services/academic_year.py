"""Current year settings, scoped to the account and independent of fee history."""
from app.core.institution import institutional_year
from app.models import HostelSettings
from app.models.base import utc_now
from app.repositories.hostel_settings import AcademicYears, lock_hostel
from app.services.hostel_operations import HostelOperations, OperationProblem


class AcademicYearService(HostelOperations):
    records_type = AcademicYears

    def __init__(self, sessions, key, hostels):
        super().__init__(sessions, key, b"academic-years")
        self.hostels = hostels

    def read(self, actor):
        from app.repositories.attendance import AttendanceRecords
        with self.sessions() as db:
            hostels = [actor.hostel_code] if actor.hostel_code else sorted(self.hostels)
            if actor.role == "hod":
                hostels = AttendanceRecords(db).department_hostels(actor.department_code)
            rows = AcademicYears(db).years(hostels)
        default = institutional_year(utc_now())
        return {hostel: rows.get(hostel, default) for hostel in hostels}

    def change(self, actor, year):
        if actor.role != "warden" or actor.admin_scope:
            raise OperationProblem(403, "WARDEN_REQUIRED", "Only the assigned warden can change the active year.")
        hostel = self.hostel(actor, "warden")
        def operation(records):
            lock_hostel(records, hostel, "academic-year")
            row = records.get(hostel)
            if row is None:
                row = HostelSettings(hostel_code=hostel)
            row.academic_year_start, row.updated_by, row.updated_at = year, actor.id, utc_now()
            records.save(row)
            return {hostel: year}
        return self.write(actor, operation)
