from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base, Part, Machine, Customer, PartConfig, RawMeasurement, Employee
from sqlalchemy import or_, and_

class DatabaseManager:
    def __init__(self, db_path="sqlite:///spc_data.db"):
        self.engine = create_engine(db_path, echo=False)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

    def get_session(self):
        return self.Session()

    def get_all_parts(self):
        session = self.get_session()
        try:
            return session.query(Part).all()
        finally:
            session.close()

    def get_all_machines(self):
        session = self.get_session()
        try:
            return session.query(Machine).all()
        finally:
            session.close()

    def get_all_customers(self):
        session = self.get_session()
        try:
            return session.query(Customer).all()
        finally:
            session.close()

    def fetch_report_data(self, start_date, end_date, part_id=None, machine_id=None):
        """
        Fetches measurements based on filters.
        Logic: Part -> finds associated Air Gauge IDs from PartConfig.
        """
        session = self.get_session()
        try:
            query = session.query(RawMeasurement).filter(
                RawMeasurement.timestamp >= start_date,
                RawMeasurement.timestamp <= end_date
            )

            if part_id:
                # Find configs for this part
                configs = session.query(PartConfig).filter_by(part_id=part_id).all()
                if configs:
                    # Filter by air_gauge_id/channel combo
                    # For simplicity, let's filter by list of air_gauge_ids if uniqueness allows
                    # OR we construct a complex OR condition.
                    # safer: (air_gauge_id == c.air_gauge_id AND channel_no == c.channel_no)
                    from sqlalchemy import or_, and_
                    conditions = []
                    for c in configs:
                        conditions.append(and_(
                            RawMeasurement.air_gauge_id == c.air_gauge_id,
                            RawMeasurement.channel_no == c.channel_no
                        ))
                    if conditions:
                        query = query.filter(or_(*conditions))
                    else:
                        # Part has no config? Match nothing.
                        return []
                else:
                    return []

            if machine_id:
                # Assuming machine_id maps to machine_id_str or we lookup Machine
                # The model has machine_id_str.
                # Let's check if the passed machine_id is the ID or the Code.
                # Usually UI passes ID. We get the Machine object.
                machine = session.query(Machine).get(machine_id)
                if machine:
                    query = query.filter(RawMeasurement.machine_id_str == str(machine.machine_code)) # or machine.id?
                    # The raw table has 'machine_id_str'. The packet puts 'str(packet.machine_id)'.
                    # We'll assume strict matching on what's stored.
            
            return query.order_by(RawMeasurement.timestamp).all()
        finally:
            session.close()
