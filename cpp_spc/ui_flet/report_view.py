import flet as ft
import datetime
import matplotlib
import matplotlib.pyplot as plt
from .utils.chart_utils import MatplotlibChart

from ..core.spc_engine import SPCEngine
from ..reports.pdf_generator import generate_spc_pdf
from ..database.models import PartConfig, Part, Machine

# Ensure Agg backend for Flet to avoid Tkinter/Qt issues
matplotlib.use("svg") 

class ReportView(ft.Container):
    def __init__(self, db_manager):
        super().__init__()
        self.db_manager = db_manager
        self.expand = True
        self.padding = 20
        
        # Data State
        now = datetime.datetime.now().replace(microsecond=0)
        self.start_date = (now - datetime.timedelta(days=365)).replace(tzinfo=None)
        self.end_date = now.replace(tzinfo=None)
        self.current_measurements = []
        self.stats = {}
        self.selected_part_id = None
        self.selected_machine_id = None
        
        self.setup_ui()
        self.populate_dropdowns()

    def setup_ui(self):
        # --- Filters ---
        self.start_dp = ft.DatePicker(
            value=self.start_date,

        )
        self.start_dp.on_change = self.on_date_change_start
        self.end_dp = ft.DatePicker(
            value=self.end_date,

        )
        self.end_dp.on_change = self.on_date_change_end
        
        # We need to add DatePickers to page overlay later
        # We'll rely on did_mount to do that if possible, or assume self.page is set when clicked?
        # Actually, best to add them to a helper method that calls page.overlay.append once needed, 
        # but page needs to be accessible. 
        # Flet 0.21+ controls have self.page. We'll handle logic in buttons.
        
        self.btn_start_date = ft.ElevatedButton(
            f"From: {self.start_date.strftime('%Y-%m-%d')}",
            icon="calendar_today",
            on_click=lambda _: self.start_dp.pick_date()
        )
        self.btn_end_date = ft.ElevatedButton(
            f"To: {self.end_date.strftime('%Y-%m-%d')}",
            icon="calendar_today",
            on_click=lambda _: self.end_dp.pick_date()
        )

        self.part_dropdown = ft.Dropdown(
            label="Part / Item",
            width=250,
            options=[],

        )
        self.part_dropdown.on_change = self.on_part_change
        
        self.machine_dropdown = ft.Dropdown(
            label="Machine",
            width=200,
            options=[],

        )
        self.machine_dropdown.on_change = self.on_machine_change
        
        self.filter_row = ft.Row(
            [
                self.btn_start_date,
                self.btn_end_date,
                self.part_dropdown,
                self.machine_dropdown,
                ft.ElevatedButton("Load Data", on_click=self.load_data, bgcolor="blue", color="white")
            ],
            wrap=True
        )
        
        self.status_text = ft.Text("Ready.", color="grey")
        
        # --- Report Content (Hidden initially) ---
        self.report_container = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, visible=False)
        
        self.content = ft.Column(
            [
                ft.Text("Reports & Analysis", size=24, weight=ft.FontWeight.BOLD),
                self.filter_row,
                self.status_text,
                ft.Divider(),
                self.report_container
            ],
            expand=True
        )

    def did_mount(self):
        # Add DatePickers to overlay
        if self.page:
            self.page.overlay.append(self.start_dp)
            self.page.overlay.append(self.end_dp)
            try:
                self.page.update()
            except:
                pass

    def on_date_change_start(self, e):
        self.start_date = self.start_dp.value # is datetime
        self.btn_start_date.text = f"From: {self.start_date.strftime('%Y-%m-%d')}"
        self.btn_start_date.update()

    def on_date_change_end(self, e):
        self.end_date = self.end_dp.value # is datetime
        self.btn_end_date.text = f"To: {self.end_date.strftime('%Y-%m-%d')}"
        self.btn_end_date.update()
    
    def on_part_change(self, e):
        self.selected_part_id = int(e.control.value) if e.control.value else None

    def on_machine_change(self, e):
        self.selected_machine_id = int(e.control.value) if e.control.value and e.control.value != "None" else None

    def populate_dropdowns(self):
        session = self.db_manager.get_session()
        try:
            parts = session.query(Part).all()
            self.part_dropdown.options = [
                ft.dropdown.Option(str(p.id), text=f"{p.item_code} - {p.item_name}") for p in parts
            ]
            
            machines = session.query(Machine).all()
            self.machine_dropdown.options = [
                ft.dropdown.Option("None", "All Machines")
            ] + [
                ft.dropdown.Option(str(m.id), f"{m.machine_code} - {m.name}") for m in machines
            ]
        finally:
            session.close()

    def load_data(self, e):
        if not self.selected_part_id:
            self.status_text.value = "Please select a Part."
            self.status_text.color = "red"
            self.status_text.update()
            return
            
        self.status_text.value = "Loading..."
        self.status_text.color = "blue"
        self.status_text.update()
        
        start_dt = datetime.datetime.combine(self.start_date, datetime.time.min)
        end_dt = datetime.datetime.combine(self.end_date, datetime.time.max)
        
        try:
            data = self.db_manager.fetch_report_data(
                start_dt, end_dt, self.selected_part_id, self.selected_machine_id
            )
            self.current_measurements = data
            count = len(data)
            self.status_text.value = f"Loaded {count} measurements."
            self.status_text.color = "green"
            self.status_text.update()
            
            if count > 0:
                self.generate_report_view()
            else:
                self.report_container.visible = False
                self.report_container.update()
                
        except Exception as ex:
            self.status_text.value = f"Error: {ex}"
            self.status_text.color = "red"
            self.status_text.update()
            print(ex)

    def generate_report_view(self):
        # Calculate SPC
        values = [m.measured_val for m in self.current_measurements]
        
        # Get Config
        session = self.db_manager.get_session()
        part_config = session.query(PartConfig).filter_by(part_id=self.selected_part_id).first()
        part = session.query(Part).get(self.selected_part_id)
        session.close()
        
        utl = part_config.utl if part_config else 0.0
        ltl = part_config.ltl if part_config else 0.0
        
        self.engine = SPCEngine(values, us=utl, ls=ltl)
        self.stats = self.engine.get_results()
        
        # Build UI Components
        self.report_container.controls.clear()
        
        # 1. Header Grid
        self.report_container.controls.append(self._build_header_grid(part, self.selected_machine_id))
        
        # 2. Stats
        self.report_container.controls.append(self._build_stats_row())
        
        # 3. Conclusion
        self.report_container.controls.append(self._build_conclusion())
        
        # 4. Charts
        self.report_container.controls.append(self._build_charts(part_config))
        
        # 5. Raw Data Table (Summary)
        self.report_container.controls.append(ft.Text("Subgroup Data:", weight=ft.FontWeight.BOLD))
        self.report_container.controls.append(self._build_data_table())
        
        # 6. PDF Button
        pdf_btn = ft.ElevatedButton("Generate PDF Report", 
                                    on_click=lambda _: self.generate_pdf_click(part, part_config),
                                    bgcolor="orange", color="white")
        self.report_container.controls.append(ft.Container(pdf_btn, padding=20, alignment=ft.alignment.center))
        
        self.report_container.visible = True
        self.report_container.update()

    def _build_header_grid(self, part, machine_id):
        return ft.Container(
            content=ft.Column([
                ft.Text("SPC ANALYSIS SUMMARY", size=20, weight=ft.FontWeight.BOLD, text_align=ft.TextAlign.CENTER),
                ft.Row([
                    ft.Text(f"Part: {part.item_name if part else '-'}"),
                    ft.Text(f"Code: {part.item_code if part else '-'}"),
                    ft.Text(f"Samples: {len(self.current_measurements)}"),
                ], alignment=ft.MainAxisAlignment.SPACE_EVENLY)
            ]),
            padding=10,
            bgcolor="grey100",
            border_radius=5
        )

    def _build_stats_row(self):
        stats = self.stats
        
        def stat_box(label, val, highlight=False):
            color = "black"
            if highlight:
                if val < 1.33: color = "red"
                else: color = "green"
            return ft.Column([
                ft.Text(label, size=12, color="grey700"),
                ft.Text(f"{val:.3f}", size=16, weight=ft.FontWeight.BOLD, color=color)
            ], alignment=ft.MainAxisAlignment.CENTER)

        return ft.Container(
            content=ft.Row([
                stat_box("Cp", stats.get('cp', 0), True),
                stat_box("Cpk", stats.get('cpk', 0), True),
                stat_box("Pp", stats.get('pp', 0), True),
                stat_box("Ppk", stats.get('ppk', 0), True),
                stat_box("Sigma(In)", stats.get('sigma_within', 0)),
                stat_box("Limit High", stats.get('ucl_x', 0)),
                stat_box("Limit Low", stats.get('lcl_x', 0)),
            ], alignment=ft.MainAxisAlignment.SPACE_EVENLY),
            padding=10,
            border=ft.border.all(1, "grey300"),
            border_radius=5
        )

    def _build_conclusion(self):
        cpk = self.stats.get('cpk', 0)
        text = "PROCESS IS NOT CAPABLE"
        color = "red100"
        if cpk >= 1.67:
            text = "PROCESS IS VERY CAPABLE"
            color = "green100"
        elif cpk >= 1.33:
            text = "PROCESS IS CAPABLE"
            color = "green50"
        elif cpk >= 1.0:
            text = "PROCESS IS MARGINAL"
            color = "yellow100"
            
        return ft.Container(
            content=ft.Text(text, size=16, weight=ft.FontWeight.BOLD),
            bgcolor=color,
            padding=10,
            alignment=ft.alignment.center,
            border_radius=5,
            margin=ft.margin.only(top=10, bottom=10)
        )

    def _build_charts(self, config):
        # Matplotlib Figure
        fig, axes = plt.subplots(3, 1, figsize=(8, 10))
        ax_h, ax_x, ax_r = axes
        
        # Histogram
        data = self.stats.get('histogram_data', [])
        if data:
            ax_h.hist(data, bins=10, color='skyblue', edgecolor='black')
            ax_h.set_title("Histogram")
            if config:
                ax_h.axvline(config.utl, color='r', linestyle='--')
                ax_h.axvline(config.ltl, color='r', linestyle='--')
        
        # X-Bar
        xbars = self.stats.get('x_bars', [])
        ax_x.plot(xbars, 'o-b')
        ax_x.axhline(self.stats.get('ucl_x'), color='r', linestyle='--')
        ax_x.axhline(self.stats.get('lcl_x'), color='r', linestyle='--')
        ax_x.axhline(self.stats.get('x_double_bar'), color='g', linestyle='-')
        ax_x.set_title("X-Bar Chart")
        
        # R-Bar
        rs = self.stats.get('rs', [])
        ax_r.plot(rs, 'o-b')
        ax_r.axhline(self.stats.get('ucl_r'), color='r', linestyle='--')
        ax_r.axhline(self.stats.get('lcl_r'), color='r', linestyle='--')
        ax_r.axhline(self.stats.get('r_bar'), color='g', linestyle='-')
        ax_r.set_title("R-Bar Chart")
        
        plt.tight_layout()
        
        from .utils.chart_utils import fig_to_base64
        return ft.Container(
            content=ft.Image(src=fig_to_base64(fig), expand=True, fit="contain"),
            height=600, # Fixed height for scrollable report
        )

    def _build_data_table(self):
        subgroups = self.stats.get('subgroups', [])
        if not subgroups: return ft.Text("No Data")
        
        # Limit rows for display to 20
        display_subgroups = subgroups[:20] 
        n = len(subgroups[0])
        
        columns = [ft.DataColumn(ft.Text(f"R{i+1}", size=12)) for i in range(n)]
        rows = []
        for row_data in display_subgroups:
            cells = [ft.DataCell(ft.Text(f"{val:.4f}", size=12)) for val in row_data]
            rows.append(ft.DataRow(cells))
            
        return ft.DataTable(columns=columns, rows=rows, border=ft.border.all(1, "grey300"))

    def generate_pdf_click(self, part, config):
        path = generate_spc_pdf(self.stats, part, config, self.current_measurements)
        if path:
            self.page.snack_bar = ft.SnackBar(ft.Text(f"PDF Saved: {path}"))
            self.page.snack_bar.open = True
            
            # Try to open
            import os
            try:
                os.startfile(path)
            except:
                pass
            self.page.update()
        else:
             self.page.snack_bar = ft.SnackBar(ft.Text("Failed to generate PDF"))
             self.page.snack_bar.open = True
             self.page.update()

