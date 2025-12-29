import flet as ft

class AppLayout(ft.Column):
    def __init__(self, page: ft.Page, db_manager, serial_manager):
        super().__init__()
        self.app_page = page
        self.db_manager = db_manager
        self.serial_manager = serial_manager
        self.expand = True
        
        # UI Components (Placeholders for now)
        from .dashboard_view import DashboardView
        from .run_chart_view import RunChartView
        from .report_view import ReportView
        from .settings_view import SettingsView
        
        self.dashboard = DashboardView(self.db_manager, self.serial_manager)
        self.run_chart = RunChartView(self.serial_manager)
        self.report = ReportView(self.db_manager)
        self.settings = SettingsView(self.db_manager, self.serial_manager)
        
        # Views map
        self.views = [
            self.dashboard,
            self.run_chart,
            self.report,
            self.settings
        ]
        
        # Content Area
        self.content_area = ft.Container(content=self.views[0], expand=True)
        
        # Navigation Buttons
        self.nav_btns = [
            ft.TextButton("Live Dashboard", icon="dashboard", on_click=lambda e: self._on_nav_change(0), data=0),
            ft.TextButton("Run Charts", icon="show_chart", on_click=lambda e: self._on_nav_change(1), data=1),
            ft.TextButton("Reports", icon="assessment", on_click=lambda e: self._on_nav_change(2), data=2),
            ft.TextButton("Settings", icon="settings", on_click=lambda e: self._on_nav_change(3), data=3),
        ]
        
        self.nav_row = ft.Row(
            controls=self.nav_btns,
            alignment=ft.MainAxisAlignment.START,
            spacing=10
        )
        
        # Highlight first
        self._update_nav_state(0, should_update=False)
        
        self.controls = [self.nav_row, ft.Divider(height=1), self.content_area]

    def _on_nav_change(self, index):
        self.content_area.content = self.views[index]
        self._update_nav_state(index, should_update=True)
        self.update()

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
        


