import flet as ft
from ..database.models import (Machine, Part, Customer, Employee, MachineSetup, PartConfig)
from .crud_view import CrudView

class SettingsView(ft.Container):
    def __init__(self, db_manager, serial_manager):
        super().__init__()
        self.db_manager = db_manager
        self.serial_manager = serial_manager
        self.expand = True
        
        self.views = [
            self._machine_setup_tab(),
            self._item_master_tab(),
            self._comp_setup_tab(),
            self._cust_master_tab(),
            self._emp_master_tab(),
            self._mach_master_tab(),
        ]
        
        self.content_area = ft.Container(content=self.views[0], expand=True)
        
        self.nav_btns = [
            ft.TextButton("Machine Setup", on_click=lambda e: self._on_nav_change(0), data=0),
            ft.TextButton("Item Master", on_click=lambda e: self._on_nav_change(1), data=1),
            ft.TextButton("Component Setup", on_click=lambda e: self._on_nav_change(2), data=2),
            ft.TextButton("Customer Master", on_click=lambda e: self._on_nav_change(3), data=3),
            ft.TextButton("Employee Master", on_click=lambda e: self._on_nav_change(4), data=4),
            ft.TextButton("Machine Master", on_click=lambda e: self._on_nav_change(5), data=5),
        ]
        
        self.nav_row = ft.Row(
            controls=self.nav_btns,
            scroll=ft.ScrollMode.ALWAYS, # Allow scrolling if many tabs
            spacing=10
        )
        
        self._update_nav_state(0, should_update=False)
        
        self.content = ft.Column([self.nav_row, ft.Divider(height=1), self.content_area], expand=True)

    def _on_nav_change(self, index):
        self.content_area.content = self.views[index]
        self._update_nav_state(index, should_update=True)
        self.content_area.update()

    def _update_nav_state(self, index, should_update=True):
        for i, btn in enumerate(self.nav_btns):
            if i == index:
                btn.style = ft.ButtonStyle(color="blue", bgcolor="blue50")
            else:
                btn.style = None
            if should_update and btn.page:
                try:
                    btn.update()
                except:
                    pass

    def _machine_setup_tab(self):
        crud = CrudView(
            self.db_manager,
            MachineSetup,
            [("MAC Address", "mac_address"), ("Air Gauge ID", "air_gauge_id")],
            explicit_fields=["mac_address", "air_gauge_id"]
        )
        # Add Sync Button logic?
        # Flet CrudView doesn't easily expose layout for injection.
        # But we can wrap CrudView in a Column with the button.
        sync_btn = ft.ElevatedButton("Sync MACs to Serial Master", on_click=self.sync_macs)
        return ft.Column([crud, ft.Container(sync_btn, padding=10)], expand=True)

    def _item_master_tab(self):
        return CrudView(
            self.db_manager,
            Part,
            [("Item Code", "item_code"), ("Item Name", "item_name"), 
             ("Drawing No", "drawing_no"), ("Revision No", "revision_no"), ("Customer", "customer_id")],
            explicit_fields=["item_code", "item_name", "drawing_no", "revision_no", "customer_id"],
            relation_map={"customer_id": (Customer, "name")}
        )

    def _comp_setup_tab(self):
        return CrudView(
            self.db_manager,
            PartConfig,
            [("Air gauge ID", "air_gauge_id"), ("CH", "channel_no"), 
             ("Item Name", "part_id"), # In Table, part_id is shown? Need relation mapping for Table disp? 
             # CrudView doesn't support complex table relation display yet (displaying Name instead of ID).
             # It shows str(getattr(rec, attr)). If attr=part_id, it shows ID.
             # We can improve CrudView later to lookup relations for Table Display.
             # For now, it will show ID.
             ("Drawing Value", "drawing_ref_val"), ("LTL", "ltl"), ("UTL", "utl")],
            explicit_fields=["air_gauge_id", "channel_no", "part_id", 
                             "drawing_ref_val", "ltl", "utl"],
            relation_map={
                "part_id": (Part, "full_name"),
                "air_gauge_id": (MachineSetup, "air_gauge_id", "air_gauge_id")
            },
            labels={"part_id": "Item Name"}
        )

    def _cust_master_tab(self):
        return CrudView(
            self.db_manager,
            Customer,
            [("Customer Code", "code"), ("Customer Name", "name"), ("Phone", "phone"), ("Email", "email"), ("Description", "description")],
            explicit_fields=["code", "name", "phone", "email", "description"]
        )

    def _emp_master_tab(self):
        return CrudView(
            self.db_manager,
            Employee,
            [("Employee ID", "operator_id"), ("Name", "name"), ("Phone", "phone"), ("Description", "description")],
            explicit_fields=["operator_id", "name", "phone", "description"]
        )

    def _mach_master_tab(self):
        return CrudView(
            self.db_manager,
            Machine,
            [("Machine Code", "machine_code"), ("Name", "name"), ("Description", "description")],
            explicit_fields=["machine_code", "name", "description"]
        )

    def sync_macs(self, e):
        if not self.serial_manager: return
        session = self.db_manager.get_session()
        try:
            macs = session.query(MachineSetup).all()
            count = 0
            for m in macs:
                if m.mac_address:
                    cmd = f"ADD_MAC {m.mac_address}"
                    self.serial_manager.send_command(cmd)
                    count += 1
            
            self.page.snack_bar = ft.SnackBar(ft.Text(f"Sent ADD_MAC for {count} devices."))
            self.page.snack_bar.open = True
            self.page.update()
        except Exception as ex:
            print(ex)
        finally:
            session.close()

