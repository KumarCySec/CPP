import flet as ft
from datetime import datetime
from ..database.models import PartConfig, Employee, Machine

# Colors
# Colors
COLOR_ACCEPT = "green100"
COLOR_REJECT = "red100"
COLOR_REWORK = "orange100"

class EnrichedPacket:
    def __init__(self, packet, item_name="-", customer_name="-", 
                 operator_name="-", machine_name="-"):
        self.packet = packet
        self.item_name = item_name
        self.customer_name = customer_name
        self.operator_name = operator_name
        self.machine_name = machine_name

class DashboardView(ft.Container):
    def __init__(self, db_manager, serial_manager):
        super().__init__()
        self.db_manager = db_manager
        self.serial_manager = serial_manager
        self.padding = 20
        self.expand = True
        
        # Cache
        self.part_cache = {}    # (gauge_id, ch) -> (item_name, cust_name)
        self.op_cache = {}      # operator_id -> name
        self.machine_cache = {} # machine_code -> name
        
        # State
        self.all_rows = [] # List[DataRow]
        self.filtered_rows = []
        self.search_term = ""
        self.status_filter = "ALL STATUS"
        
        self.setup_ui()
        self.refresh_cache()
        
    def did_mount(self):
        self.serial_manager.add_packet_listener(self.on_packet_received)

    def will_unmount(self):
        # self.serial_manager.remove_packet_listener(self.on_packet_received) # If API supports it
        pass

    def setup_ui(self):
        # Header
        self.title = ft.Text("Live Data Feed", size=24, weight=ft.FontWeight.BOLD)
        
        # Filters
        self.search_box = ft.TextField(
            hint_text="Search All Columns...", 
            width=300, 
            height=40,
            content_padding=10,

        )
        self.search_box.on_change = self.on_search_change
        
        self.status_dropdown = ft.Dropdown(
            options=[
                ft.dropdown.Option("ALL STATUS"),
                ft.dropdown.Option("ACCEPTED"),
                ft.dropdown.Option("REJECTED"),
                ft.dropdown.Option("REWORK"),
            ],
            value="ALL STATUS",
            width=150,
            height=40,

        )
        self.status_dropdown.on_change = self.on_status_change
        
        header_row = ft.Row(
            [self.title, ft.VerticalDivider(), self.search_box, self.status_dropdown],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN
        )
        
        # Table
        self.table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Date")),
                ft.DataColumn(ft.Text("Time")),
                ft.DataColumn(ft.Text("Reading")),
                ft.DataColumn(ft.Text("Offset")),
                ft.DataColumn(ft.Text("Status")),
                ft.DataColumn(ft.Text("Gauge")),
                ft.DataColumn(ft.Text("CH")),
                ft.DataColumn(ft.Text("Drawing")),
                ft.DataColumn(ft.Text("Operator")),
                ft.DataColumn(ft.Text("Comp ID")),
                ft.DataColumn(ft.Text("Item")),
                ft.DataColumn(ft.Text("Machine")),
                ft.DataColumn(ft.Text("Customer")),
            ],
            rows=[],
            border=ft.border.all(1, "grey300"),
            vertical_lines=ft.border.BorderSide(1, "grey200"),
            horizontal_lines=ft.border.BorderSide(1, "grey200"),
            heading_row_color="grey100",
        )
        
        # Table container with scrolling
        self.table_container = ft.Column(
            [self.table],
            scroll=ft.ScrollMode.AUTO,
            expand=True
        )
        
        self.content = ft.Column(
            [header_row, ft.Divider(), self.table_container],
            expand=True
        )

    def refresh_cache(self):
        session = self.db_manager.get_session()
        try:
            # 1. Part Configs
            configs = session.query(PartConfig).all()
            self.part_cache = {}
            for c in configs:
                key = (c.air_gauge_id, c.channel_no)
                p = c.part
                cust_name = p.customer.name if (p and p.customer) else "-"
                item_name = p.full_name if p else "-"
                self.part_cache[key] = (item_name, cust_name)
            
            # 2. Employees
            emps = session.query(Employee).all()
            self.op_cache = {e.operator_id: e.name for e in emps if e.operator_id}
            
            # 3. Machines
            machs = session.query(Machine).all()
            self.machine_cache = {m.machine_code: m.name for m in machs if m.machine_code}
            
        except Exception as e:
            print(f"Cache Error: {e}")
        finally:
            session.close()

    def on_packet_received(self, packet):
        # Called from Thread! Must use page.run_task or page.add in main thread context?
        # Flet is somewhat thread-safe for basic prop updates if page is locked, 
        # but technically we should schedule update.
        # But this method is called by the thread.
        # We process logic here.
        
        # 1. Enrich
        key = (packet.air_gauge_id, packet.channel_no)
        part_info = self.part_cache.get(key, ("Unknown Item", "Unknown Cust"))
        op_name = self.op_cache.get(packet.operator_id, "Unknown")
        mach_key = str(packet.machine_id).zfill(2)
        mach_name = self.machine_cache.get(mach_key, self.machine_cache.get(str(packet.machine_id), "Unknown"))
        
        enriched = EnrichedPacket(packet, part_info[0], part_info[1], op_name, mach_name)
        
        # 2. Create Row
        row = self._create_row(enriched)
        
        # 3. Update UI (Thread-Safe way? Flet doesn't have invokeOnGuiThread explicitly?)
        # We can just update a list and signal?
        # Flet page.update() is NOT thread safe if called from background thread? 
        # Actually it is mostly fine, but let's be safe.
        # self.all_rows.insert(0, row) 
        # self._apply_filter() 
        # self.table.rows = self.filtered_rows
        # self.table.update() 
        
        # Simulating UI update:
        self.all_rows.insert(0, row)
        if len(self.all_rows) > 500: # Limit memory
            self.all_rows.pop()
            
        self._apply_filter_local()
        # This update() call might need to be wrapped if Flet complains. 
        # Usually standard threading works fine in Flet for prop updates.
        if self.table.page:
            try:
                self.table.update()
            except Exception as e:
                print(f"Table update failed: {e}")
        else:
            print("Dashboard table not on page, skipping update")

    def _create_row(self, item):
        pkt = item.packet
        
        # Color
        color = ft.colors.TRANSPARENT
        if pkt.status == "ACCEPTED": color = COLOR_ACCEPT
        elif pkt.status == "REJECTED": color = COLOR_REJECT
        elif pkt.status == "REWORK": color = COLOR_REWORK
        elif pkt.status == "UNKNOWN": color = "grey100"
        
        cells = [
            ft.DataCell(ft.Text(pkt.timestamp.strftime("%Y-%m-%d"))),
            ft.DataCell(ft.Text(pkt.timestamp.strftime("%H:%M:%S"))),
            ft.DataCell(ft.Text(f"{pkt.measured_val:.4f}", weight=ft.FontWeight.BOLD)),
            ft.DataCell(ft.Text(str(pkt.offset))),
            ft.DataCell(ft.Text(pkt.status)),
            ft.DataCell(ft.Text(str(pkt.air_gauge_id))),
            ft.DataCell(ft.Text(str(pkt.channel_no))),
            ft.DataCell(ft.Text(f"{pkt.drawing_val:.4f}")),
            ft.DataCell(ft.Text(f"{pkt.operator_id}\n{item.operator_name}")),
            ft.DataCell(ft.Text(str(pkt.component_id))),
            ft.DataCell(ft.Text(item.item_name)),
            ft.DataCell(ft.Text(f"{pkt.machine_id}\n{item.machine_name}")),
            ft.DataCell(ft.Text(item.customer_name)),
        ]
        
        return ft.DataRow(cells=cells, color=color)

    def on_search_change(self, e):
        self.search_term = e.control.value.lower()
        self._apply_filter_local()
        self.table.update()

    def on_status_change(self, e):
        self.status_filter = e.control.value
        self._apply_filter_local()
        self.table.update()
        
    def _apply_filter_local(self):
        # Filtering logic
        res = []
        limit = 100 # Display limit
        count = 0
        for row in self.all_rows:
            if count >= limit: break
            
            # Row Cells: 0=Date, 1=Time, ...
            # 4 = Status
            
            # Status Filter
            status_cell_val = row.cells[4].content.value
            if self.status_filter != "ALL STATUS" and status_cell_val != self.status_filter:
                continue
            
            # Search Filter
            if self.search_term:
                match = False
                for cell in row.cells:
                    if self.search_term in str(cell.content.value).lower():
                        match = True
                        break
                if not match:
                    continue
            
            res.append(row)
            count += 1
            
        self.table.rows = res

