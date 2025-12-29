from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTabWidget, QLabel, QMessageBox, QPushButton)
from ..database.db_manager import DatabaseManager
from ..database.models import (Machine, Part, Customer, Employee, Process, 
                               MachineSetup, PartConfig)
from .crud_widget import GenericCrudWidget

class SettingsPage(QWidget):
    def __init__(self, serial_manager=None):
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.db = DatabaseManager()
        self.serial_manager = serial_manager
        
        self.tabs = QTabWidget()
        
        # 1. Machine Setup (MAC -> Air Gauge)
        # Wrapper to include Sync Button
        self.machine_tab = QWidget()
        mach_layout = QVBoxLayout(self.machine_tab)
        
        self.machine_setup = GenericCrudWidget(
            self.db, 
            MachineSetup, 
            [("MAC Address", "mac_address"), ("Air Gauge ID", "air_gauge_id")],
            explicit_fields=["mac_address", "air_gauge_id"]
        )
        mach_layout.addWidget(self.machine_setup)
        
        from PySide6.QtWidgets import QPushButton, QMessageBox # Ensure import
        self.sync_btn = QPushButton("Sync MACs to Serial Master")
        self.sync_btn.clicked.connect(self.sync_macs)
        mach_layout.addWidget(self.sync_btn)
        
        self.tabs.addTab(self.machine_tab, "Machine Setup")

        # 2. Item Master (Formerly Part)
        # "Options to add/modify/delete to map the Item Code, Item Name, Drawing no., Revision no."
        # No ID col.
        self.item_master = GenericCrudWidget(
            self.db, 
            Part, 
            [("Item Code", "item_code"), ("Item Name", "item_name"), 
             ("Drawing No", "drawing_no"), ("Revision No", "revision_no"), ("Customer", "customer_id")],
            explicit_fields=["item_code", "item_name", "drawing_no", "revision_no", "customer_id"],
            relation_map={"customer_id": (Customer, "name")}
        )
        self.tabs.addTab(self.item_master, "Item Master")

        # 3. Component Setup
        # "map the air guage id with item, customer." -> Item links to Customer.
        # "available air gauge id should be shown in the drop down option. Show the heading as Air gauge ID"
        # "show the part name with the part id (eg. Part ID - Part Name)" -> Use `full_name` property
        # Label: "Item", "Drawing Value"
        self.comp_setup = GenericCrudWidget(
            self.db,
            PartConfig,
            [("Air gauge ID", "air_gauge_id"), ("CH", "channel_no"), 
             ("Item Name", "item_display"), ("Drawing Value", "drawing_ref_val"), ("LTL", "ltl"), ("UTL", "utl")],
            explicit_fields=["air_gauge_id", "channel_no", "part_id", 
                             "drawing_ref_val", "ltl", "utl"],
            # AirGaugeID -> Dropdown from MachineSetup, stored as VALUE (air_gauge_id)
            # Item -> Dropdown from Part, display "Code - Name"
            relation_map={
                "part_id": (Part, "full_name"), 
                "air_gauge_id": (MachineSetup, "air_gauge_id", "air_gauge_id") 
            },
            labels={"part_id": "Item Name"},
            unique_keys=["air_gauge_id", "channel_no"]
        )
        self.tabs.addTab(self.comp_setup, "Component Setup")

        # 4. Customer Master
        # Add description field
        self.cust_master = GenericCrudWidget(
            self.db,
            Customer,
            [("Customer Code", "code"), ("Customer Name", "name"), ("Phone", "phone"), ("Email", "email"), ("Description", "description")],
            explicit_fields=["code", "name", "phone", "email", "description"]
        )
        self.tabs.addTab(self.cust_master, "Customer Master")

        # 5. Employee Master
        # "Instead of Op ID use Employee ID"
        self.emp_master = GenericCrudWidget(
            self.db,
            Employee,
            [("Employee ID", "operator_id"), ("Name", "name"), ("Phone", "phone"), ("Description", "description")],
            explicit_fields=["operator_id", "name", "phone", "description"]
        )
        self.tabs.addTab(self.emp_master, "Employee Master")

        # 6. Machine Master
        # "Instead of CNC Code use Machine Code"
        self.mach_master = GenericCrudWidget(
            self.db,
            Machine,
            [("Machine Code", "machine_code"), ("Name", "name"), ("Description", "description")],
            explicit_fields=["machine_code", "name", "description"]
        )
        self.tabs.addTab(self.mach_master, "Machine Master")
        
        # REMOVED Process Master as requested

        self.layout.addWidget(self.tabs)

    def sync_macs(self):
        if not self.serial_manager:
            QMessageBox.warning(self, "Error", "Serial Manager not initialized.")
            return
            
        # 1. Fetch all
        session = self.db.get_session()
        try:
            macs = session.query(MachineSetup).all()
            
            if not macs:
                QMessageBox.information(self, "Sync", "No MAC addresses found in database.")
                return

            count = 0
            for m in macs:
                if m.mac_address:
                    cmd = f"ADD_MAC {m.mac_address}"
                    self.serial_manager.send_command(cmd)
                    count += 1
            
            QMessageBox.information(self, "Sync", f"Sent ADD_MAC command for {count} devices.")
            
        except Exception as e:
            QMessageBox.critical(self, "Sync Error", str(e))
        finally:
            session.close()

